"""End-to-end analysis: image -> OCR -> extraction -> rules -> verdict + annotated image."""
from . import extract, rules, vision
from .ocr import OCRResult, OCRUnavailable, run_ocr, build_text


def analyze(image_path=None, listing_text="", meta=None, words=None, ocr_text=None, annotated_path=None):
    """
    image_path   : label photo (optional if listing_text supplied)
    listing_text : pasted e-commerce listing / product information (optional)
    words/ocr_text : reuse previous OCR (for re-evaluation after the inspector corrects the text)
    meta         : category, imported, perishable, product_name, panel_width_mm, panel_height_mm, panel_shape, photo_width_mm
    """
    meta = dict(meta or {})
    meta["ecommerce"] = bool(listing_text and not image_path)
    img = None
    backend, conf = "none", 0.0
    if image_path:
        img = vision.to_working_image(vision.load_image(image_path))
        if words is None:
            try:
                res = run_ocr(vision.enhance_gray(img), img)
                words, ocr_text, conf, backend = res.words, res.text, res.confidence, res.backend
            except OCRUnavailable:
                if not listing_text:
                    raise
                words, ocr_text = [], ""
        else:
            conf = round(sum(w["c"] for w in words) / len(words), 1) if words else 0.0
            backend = "stored"
            ocr_text = ocr_text if ocr_text is not None else build_text(words)
    words = words or []
    ocr_text = ocr_text or ""
    full_text = (ocr_text + "\n" + listing_text).strip()
    ruleset = rules.load_ruleset()
    ex = extract.extract_all(full_text)
    ctx = rules.Ctx(text=full_text, words=words, ex=ex, meta=meta, ruleset=ruleset, image=img if words else None, ocr_conf=conf)
    if img is not None and not words:
        ctx.image = None
    checks = rules.evaluate(ctx)
    v, score, fails, warns = rules.verdict(checks)
    regions = [r for ch in checks for r in ch["regions"]]
    ann = None
    if img is not None and annotated_path:
        vision.save_jpeg(vision.annotate(img, regions), annotated_path)
        ann = str(annotated_path)
    for ch in checks:
        ch.pop("regions", None)
    return {"ocr_text": ocr_text, "words": words, "ocr_backend": backend, "ocr_confidence": conf, "extracted": ex,
            "checks": checks, "verdict": v, "score": score, "fails": fails, "warns": warns, "annotated": ann,
            "image_size": list(img.shape[1::-1]) if img is not None else None}
