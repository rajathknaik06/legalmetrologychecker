"""Glue between Django models and the analysis engine."""
from pathlib import Path
from django.conf import settings
from engine.pipeline import analyze
from .models import CheckResult, Product


def get_or_create_product(name, brand, category):
    p, created = Product.objects.get_or_create(name=name.strip(), brand=brand.strip(), defaults={"category": category})
    if not created and p.category != category:
        p.category = category
        p.save(update_fields=["category"])
    return p


def run_scan(scan, rerun=False, corrected_text=None):
    """Analyse a Scan (new or existing) and persist results. Inspector overrides survive a re-run."""
    annotated_rel = f"annotated/scan_{scan.pk}.jpg"
    out = Path(settings.MEDIA_ROOT) / annotated_rel
    out.parent.mkdir(parents=True, exist_ok=True)
    use_old_ocr = rerun and bool(scan.ocr_words)
    res = analyze(
        image_path=scan.image.path if scan.image else None, listing_text=scan.listing_text, meta=scan.meta(),
        words=scan.ocr_words if use_old_ocr else None,
        ocr_text=(corrected_text if corrected_text is not None else scan.ocr_text) if use_old_ocr else None,
        annotated_path=out if scan.image else None)
    old = {c.rule_id: (c.override_status, c.override_note) for c in scan.checks.all()} if rerun else {}
    scan.checks.all().delete()
    CheckResult.objects.bulk_create([
        CheckResult(scan=scan, order=i, rule_id=c["rule_id"], title=c["title"], ref=c["ref"], severity=c["severity"], status=c["status"],
                    message=c["message"], found=(c["found"] or "")[:250], override_status=old.get(c["rule_id"], ("", ""))[0],
                    override_note=old.get(c["rule_id"], ("", ""))[1]) for i, c in enumerate(res["checks"])])
    scan.ocr_text, scan.ocr_words, scan.ocr_backend, scan.ocr_confidence = res["ocr_text"], res["words"], res["ocr_backend"], res["ocr_confidence"]
    scan.extracted = res["extracted"]
    if res["annotated"]:
        scan.annotated.name = annotated_rel
    scan.save()
    scan.recompute()
    return res
