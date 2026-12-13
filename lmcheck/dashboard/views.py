from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import render
from compliance.models import CATEGORIES, CheckResult, Product, Scan


@login_required
def dashboard(request):
    g = request.GET
    scans = Scan.objects.all()
    if g.get("date_from"):
        scans = scans.filter(created_at__date__gte=g["date_from"])
    if g.get("date_to"):
        scans = scans.filter(created_at__date__lte=g["date_to"])
    if g.get("category"):
        scans = scans.filter(product__category=g["category"])
    total = scans.count()
    by_status = {r["status"]: r["n"] for r in scans.values("status").annotate(n=Count("id"))}
    comp = by_status.get("COMPLIANT", 0)

    days = {}
    for r in scans.annotate(d=TruncDate("created_at")).values("d", "status").annotate(n=Count("id")).order_by("d"):
        days.setdefault(r["d"].strftime("%d %b"), {})[r["status"]] = r["n"]
    day_labels = list(days.keys())[-30:]

    viol = (CheckResult.objects.filter(scan__in=scans).filter(Q(status="FAIL", override_status="") | Q(override_status="FAIL"))
            .values("rule_id", "title").annotate(n=Count("id")).order_by("-n")[:8])
    cat_names = dict(CATEGORIES)
    cats = [{"label": cat_names.get(r["product__category"], r["product__category"]), "total": r["n"], "bad": r["bad"]}
            for r in scans.values("product__category").annotate(n=Count("id"), bad=Count("id", filter=Q(status="NON_COMPLIANT")))]
    brands = (scans.filter(status="NON_COMPLIANT").values("product__id", "product__name", "product__brand").annotate(n=Count("id")).order_by("-n")[:6])
    inspectors = scans.values("inspector__username").annotate(n=Count("id")).order_by("-n")[:6]

    ctx = {
        "total": total, "compliant": comp, "non_compliant": by_status.get("NON_COMPLIANT", 0), "needs_review": by_status.get("NEEDS_REVIEW", 0),
        "rate": round(100 * comp / total) if total else 0, "products": Product.objects.count(),
        "chart": {"status": [comp, by_status.get("NON_COMPLIANT", 0), by_status.get("NEEDS_REVIEW", 0)],
                  "day_labels": day_labels,
                  "day_c": [days[d].get("COMPLIANT", 0) for d in day_labels], "day_n": [days[d].get("NON_COMPLIANT", 0) for d in day_labels],
                  "day_r": [days[d].get("NEEDS_REVIEW", 0) for d in day_labels],
                  "viol_labels": [f'{v["rule_id"]} {v["title"][:38]}' for v in viol], "viol_vals": [v["n"] for v in viol],
                  "cat_labels": [c["label"] for c in cats], "cat_total": [c["total"] for c in cats], "cat_bad": [c["bad"] for c in cats]},
        "brands": brands, "inspectors": inspectors, "recent": scans.select_related("product", "inspector")[:8],
        "categories": CATEGORIES, "filters": g,
    }
    return render(request, "dashboard/dashboard.html", ctx)
