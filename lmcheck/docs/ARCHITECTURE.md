# Architecture

```
 Browser (Bootstrap 5, Chart.js)
        |  HTTPS
 Django 5 (gunicorn, WhiteNoise)
   accounts/    roles (Admin, Inspector, Officer), decorators, admin
   compliance/  Product, Scan, CheckResult, Evidence; scan workflow; repository; overrides
   reports/     PDF (ReportLab), DOCX (python-docx)
   dashboard/   aggregate queries + charts
        |
 engine/  (pure Python, no Django imports - unit-testable)
   vision.py    OpenCV: scaling, tight text height, contrast ratio, annotation
   ocr.py       Tesseract multi-pass (or PaddleOCR) -> word boxes + text
   extract.py   regex extraction of declarations
   rules.py     JSON-driven rule engine + evaluators + verdict
   pipeline.py  image -> OCR -> extract -> rules -> verdict + annotated image
        |
 SQLite (dev) / PostgreSQL (prod)      media/ (uploads, annotated images, evidence)
```

## Scan flow
1. Inspector submits a form (product, category, flags: imported / perishable, panel size, photo and/or listing text, evidence).
2. `vision.to_working_image` scales the photo to 1400-2600 px width. **All measurements use this one coordinate system.**
3. `ocr.run_ocr` - pass A: CLAHE + denoised grayscale (psm 6); pass B: adaptive threshold (finds pale text); pass C: sparse mode (finds very large brand text). Words from B/C are added only where A found nothing. Output: words with box, confidence, line id; reading-order text.
4. `extract.extract_all` - MRP, net quantity (+unit class), dates, manufacturer block + PIN, consumer care phone/e-mail, country of origin, unit sale price.
5. `rules.evaluate` - for each rule in the JSON file: check applicability (`imported`, `perishable`, `not_ecommerce`, `requires_image`), run the evaluator, return PASS / FAIL / WARN / REVIEW / NA with message, found text and image regions.
6. `rules.verdict` - any FAIL -> *Non-compliant*; else any WARN/REVIEW -> *Needs review*; else *Compliant*. Score = weighted share of applicable checks (major weight 2, minor 1; WARN/REVIEW count half).
7. Results persist as `CheckResult` rows; annotated JPEG saved; inspector may override checks - the verdict is recomputed from *effective* status.

## Font-height measurement (LM-16)
`mm_per_pixel = real photo width (mm) / working image width (px)`. Panel area comes from the entered panel size (flat = W x H; cylindrical/other = 40 %, Rule 7(4)).
Numeral height is measured on the *numerals* of net quantity, MRP and manufacture date: the OCR word box is cropped, Otsu-thresholded and the rows containing ink
(>= 15 % of the peak row) give the glyph height. Minimum height comes from Rule 7(2) Table I. A 10 % tolerance gives a WARN band instead of a hard FAIL.

## Data model
`Product(name, brand, category)` 1-N `Scan(inspector, source, image, annotated, panel_*, ocr_text, ocr_words, extracted, status, score, ...)`
1-N `CheckResult(rule_id, status, message, override_status, override_note)`; `Scan` 1-N `Evidence`. `UserProfile(role, office)` 1-1 `User`.

## Design decisions
* **Django instead of FastAPI + React:** server-rendered pages, built-in auth/admin/ORM, one deployable unit; the engine is framework-independent and can be exposed via FastAPI later.
* **Tesseract by default, PaddleOCR optional:** Tesseract installs everywhere and was testable offline; PaddleOCR (`OCR_BACKEND=paddle`) usually reads curved/glossy packs better but needs model downloads (adapter written, not tested here).
* **JSON rule file:** thresholds and keyword lists can change without code edits when the Rules are amended.
* **Why no YOLOv8:** field detection is solved here by OCR + regex. A trained YOLO model (panel / MRP-box detection) would need a labelled dataset; it is the natural next step to improve placement checks.
