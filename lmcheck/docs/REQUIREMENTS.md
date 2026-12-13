# Requirements and traceability (T-11AB9349)

**Users:** enforcement officials (Legal Metrology Officers/Inspectors) who check packaged commodities in shops, markets and online listings; supervisors who monitor results.
**Problem:** manual checking of declarations (MRP, net quantity, manufacturer address, date, consumer care, font size...) is slow and inconsistent.

## Functional requirements -> where implemented
| # | Requirement from the problem statement | Implementation | Status |
|---|---|---|---|
| F1 | Image upload and product scanning | `compliance/forms.py`, `scan_new` view, validated uploads (type, size, real image) | Done |
| F2 | Extract declarations from labels; detect mandatory declarations | `engine/ocr.py` (3-pass Tesseract / PaddleOCR), `engine/extract.py` (regex) | Done |
| F3 | Check correctness, completeness, placement | `engine/rules.py` LM-01..LM-15 (completeness/correctness); LM-17 (space around net quantity). Placement on the *principal display panel* is **not** verified | Partial |
| F4 | Identify missing / misleading / non-standard declarations | LM-08, LM-12, LM-13 (qualifiers, "taxes extra", non-SI units, wrong unit band) | Done |
| F5 | Font size and readability analysis | LM-16 (Rule 7 Table I via OpenCV measurement + inspector-entered panel size), LM-18 contrast, LM-19 OCR confidence | Done (+/-10 %) |
| F6 | Compliance / violation reports (PDF + editable) | `reports/builders.py`: PDF (ReportLab), DOCX (python-docx); CSV export of repository | Done |
| F7 | Photographs and supporting evidence | `Evidence` model, upload at scan time or later | Done |
| F8 | Repository of scanned products + history | `Product`, `Scan`, search/filter/pagination, product history page | Done |
| F9 | Role-based access, secure authentication | Admin / Inspector / Officer roles, login-required everywhere, protected media | Done |
| F10 | Dashboard for monitoring | `dashboard/` - totals, rate, trend, top violations, categories, inspectors, repeat offenders | Done |
| F11 | E-commerce listing check | listing text scan (Rule 6(10): date of manufacture not required online) | Text only |
| F12 | Web and/or mobile application | Responsive Bootstrap web app; phone camera capture via `capture` attribute | Done (web) |
| F13 | Technical documentation | `docs/` | Done |

## Non-functional requirements
* **Explainability:** every verdict lists the rule, legal reference, finding and the text found; annotated image shows measured regions.
* **Human in the loop:** inspectors can override any check (with reason) and correct OCR text; overrides survive a re-run and appear in reports.
* **Configurability:** rules, thresholds, keyword lists and the Table I values are in `engine/rules_data/lm_pc_rules_2011.json`.
* **Security:** CSRF, session auth, upload validation, login-gated media, role checks (tested), env-based secrets.
* **Portability:** SQLite for development, PostgreSQL via environment variables, Docker files provided.

## Out of scope for this prototype
Offline mobile app, live e-commerce scraping, barcode/QR decoding, Hindi OCR, trained YOLOv8 detector, digital signatures on reports, e-mail/notification workflow, audit-log export.
