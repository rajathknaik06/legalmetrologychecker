import csv
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from accounts.decorators import admin_required, inspector_required
from engine.ocr import OCRUnavailable
from .forms import ScanForm
from .models import CATEGORIES, CheckResult, Evidence, Product, Scan
from .services import get_or_create_product, run_scan


@login_required
def home(request):
    return redirect("dashboard")


@inspector_required
def scan_new(request):
    form = ScanForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            with transaction.atomic():
                product = get_or_create_product(d["product_name"], d["brand"], d["category"])
                source = "BOTH" if d["image"] and d["listing_text"].strip() else "IMAGE" if d["image"] else "LISTING"
                scan = Scan.objects.create(
                    product=product, inspector=request.user, source_type=source, image=d["image"] or "", listing_text=d["listing_text"],
                    listing_url=d["listing_url"], location=d["location"], is_imported=d["is_imported"], perishable=d["perishable"],
                    panel_shape=d["panel_shape"], panel_width_mm=d["panel_width_mm"], panel_height_mm=d["panel_height_mm"],
                    photo_width_mm=d["photo_width_mm"], notes=d["notes"])
                for f in d["evidence"]:
                    Evidence.objects.create(scan=scan, image=f)
                run_scan(scan)
        except OCRUnavailable as e:
            form.add_error(None, f"OCR engine unavailable ({e}). Install Tesseract/PaddleOCR, or paste the label text in the listing box.")
        except ValueError as e:
            form.add_error("image", str(e))
        else:
            messages.success(request, f"Scan {scan.reference} completed: {scan.get_status_display()}.")
            return redirect("scan_detail", pk=scan.pk)
    return render(request, "compliance/scan_form.html", {"form": form})


@login_required
def scan_detail(request, pk):
    scan = get_object_or_404(Scan.objects.select_related("product", "inspector"), pk=pk)
    checks = list(scan.checks.all())
    groups = {"FAIL": [], "WARN": [], "REVIEW": [], "PASS": [], "NA": []}
    for c in checks:
        groups[c.effective_status].append(c)
    return render(request, "compliance/scan_detail.html", {"scan": scan, "checks": checks, "groups": groups, "ex": scan.extracted,
                                                          "history": scan.product.scans.exclude(pk=pk)[:5], "override_choices": CheckResult.OVERRIDES})


@inspector_required
@require_POST
def scan_rerun(request, pk):
    scan = get_object_or_404(Scan, pk=pk)
    text = request.POST.get("ocr_text")
    notes = request.POST.get("notes")
    if notes is not None:
        scan.notes = notes
        scan.save(update_fields=["notes"])
    try:
        run_scan(scan, rerun=True, corrected_text=text)
        messages.success(request, "Re-evaluated with the corrected text.")
    except OCRUnavailable as e:
        messages.error(request, f"OCR unavailable: {e}")
    return redirect("scan_detail", pk=pk)


@inspector_required
@require_POST
def check_override(request, pk, check_id):
    check = get_object_or_404(CheckResult, pk=check_id, scan_id=pk)
    val = request.POST.get("override_status", "")
    if val in dict(CheckResult.OVERRIDES):
        check.override_status, check.override_note = val, request.POST.get("override_note", "")[:300]
        check.save(update_fields=["override_status", "override_note"])
        check.scan.recompute()
        messages.success(request, f"{check.rule_id} updated.")
    return redirect("scan_detail", pk=pk)


@inspector_required
@require_POST
def add_evidence(request, pk):
    scan = get_object_or_404(Scan, pk=pk)
    from .forms import validate_image
    n = 0
    for f in request.FILES.getlist("evidence"):
        try:
            validate_image(f, 12)
        except Exception:
            continue
        Evidence.objects.create(scan=scan, image=f, caption=request.POST.get("caption", "")[:200])
        n += 1
    messages.success(request, f"{n} evidence photo(s) attached.")
    return redirect("scan_detail", pk=pk)


@admin_required
@require_POST
def scan_delete(request, pk):
    get_object_or_404(Scan, pk=pk).delete()
    messages.success(request, "Scan deleted.")
    return redirect("scan_list")


def _filtered(request):
    qs = Scan.objects.select_related("product", "inspector")
    g = request.GET
    if g.get("q"):
        q = g["q"]
        qs = qs.filter(Q(product__name__icontains=q) | Q(product__brand__icontains=q) | Q(location__icontains=q) | Q(ocr_text__icontains=q) | Q(listing_text__icontains=q))
    if g.get("status"):
        qs = qs.filter(status=g["status"])
    if g.get("category"):
        qs = qs.filter(product__category=g["category"])
    if g.get("date_from"):
        qs = qs.filter(created_at__date__gte=g["date_from"])
    if g.get("date_to"):
        qs = qs.filter(created_at__date__lte=g["date_to"])
    return qs


@login_required
def scan_list(request):
    qs = _filtered(request)
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    qd = request.GET.copy(); qd.pop("page", None)
    return render(request, "compliance/scan_list.html", {"page": page, "categories": CATEGORIES, "statuses": Scan.STATUSES, "qs": qd.urlencode(), "total": qs.count()})


@login_required
def scan_export_csv(request):
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="scan_repository.csv"'
    w = csv.writer(resp)
    w.writerow(["Reference", "Date", "Product", "Brand", "Category", "Location", "Inspector", "Verdict", "Score", "Violations", "Warnings/Review", "Violated rules"])
    for s in _filtered(request).prefetch_related("checks"):
        bad = "; ".join(f"{c.rule_id} {c.title}" for c in s.checks.all() if c.effective_status == "FAIL")
        w.writerow([s.reference, s.created_at.strftime("%Y-%m-%d %H:%M"), s.product.name, s.product.brand, s.product.category, s.location,
                    s.inspector.username if s.inspector else "", s.get_status_display(), s.score, s.fail_count, s.warn_count, bad])
    return resp


@login_required
def product_list(request):
    qs = Product.objects.annotate(n_scans=Count("scans")).order_by("name")
    if request.GET.get("q"):
        qs = qs.filter(Q(name__icontains=request.GET["q"]) | Q(brand__icontains=request.GET["q"]))
    return render(request, "compliance/product_list.html", {"page": Paginator(qs, 20).get_page(request.GET.get("page"))})


@login_required
def product_detail(request, pk):
    p = get_object_or_404(Product, pk=pk)
    return render(request, "compliance/product_detail.html", {"product": p, "scans": p.scans.select_related("inspector")})
