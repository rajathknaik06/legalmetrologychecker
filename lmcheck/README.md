# Legal Metrology Label Compliance Checker (prototype)

Scans product-label photos and e-commerce listing text, extracts the mandatory declarations with OCR, and checks them against the
**Legal Metrology (Packaged Commodities) Rules, 2011** (text as amended up to 13 Feb 2026). Built for problem statement **T-11AB9349**.

**What it does:** image upload -> OCR (Tesseract, optional PaddleOCR) -> regex extraction -> JSON-driven rule engine (20 checks) ->
font-height / spacing / contrast analysis with OpenCV -> verdict + annotated image -> PDF & Word reports -> searchable repository,
product history and an enforcement dashboard, with role-based access (Admin / Inspector / Officer).

## Quick start (local, SQLite)
```bash
sudo apt install tesseract-ocr          # macOS: brew install tesseract ; Windows: UB-Mannheim installer
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo              # demo users + 6 sample scans (takes ~30 s: real OCR runs)
python manage.py runserver              # http://127.0.0.1:8000
```
| Role | Username | Password | Can |
|---|---|---|---|
| Administrator | `admin` | `Admin@12345` | everything, user management at `/admin/` |
| Inspector | `inspector` | `Inspector@123` | create scans, override checks, attach evidence |
| Officer | `officer` | `Officer@123` | read-only: dashboard, repository, reports |

**Change these passwords before any real use.** Bootstrap, icons and Chart.js load from a CDN (internet needed in the browser).

## Try it
Use the images in `samples/` (100 mm x 140 mm panels): upload one at *New scan*, enter panel width **100** and height **140** mm.
`sample_compliant.png` -> Compliant, `sample_noncompliant.png` -> many violations, `sample_imported.png` (tick "Imported") -> missing importer / country of origin.
Regenerate them with `python samples/make_samples.py`.

## Tests
```bash
python -m unittest tests.test_engine -v     # 25 engine tests incl. OCR on the sample labels
python manage.py test compliance            # 9 app tests: roles, upload validation, reports, overrides, search
```

## Docker (PostgreSQL + gunicorn)
```bash
cp .env.example .env     # edit secrets
docker compose up --build
```
(The Docker files were written but **not run** in the environment where this was built - see docs/DEPLOYMENT.md.)

## Documentation
`docs/REQUIREMENTS.md` - requirements & traceability to the problem statement - `docs/ARCHITECTURE.md` - design - `docs/RULES_COVERAGE.md` -
which rules are / are not automated - `docs/USER_GUIDE.md` - how to use - `docs/DEPLOYMENT.md` - deployment & configuration.

## Honest limitations
Pre-screening aid, not a legal authority. Font size needs the real panel size (entered by the inspector); accuracy is roughly +/-10 %.
OCR quality depends on photo quality (flat, sharp, well lit). No YOLOv8 model is trained or included. Hindi/Devanagari, QR/barcode decoding,
curved-surface correction and sticker detection are not implemented. See docs/RULES_COVERAGE.md.
