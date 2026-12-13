# Deployment and configuration

## Runtime requirements
Python 3.10+, the Tesseract OCR binary (`tesseract-ocr`, English data), ~1 GB RAM per gunicorn worker during OCR, PostgreSQL 14+ (production) or SQLite (demo).

## Option A - local / VM
```bash
sudo apt install tesseract-ocr
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_SECRET_KEY=...  DJANGO_DEBUG=0  DJANGO_ALLOWED_HOSTS=your.host
python manage.py migrate && python manage.py collectstatic --noinput
python manage.py createsuperuser           # or seed_demo for demo accounts
gunicorn lmcheck.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 180
```
Put nginx / Caddy in front for HTTPS; set `DJANGO_SECURE_COOKIES=1` once HTTPS is in place.

## Option B - Docker Compose (PostgreSQL + gunicorn)
`cp .env.example .env`, edit secrets, then `docker compose up --build`. App on http://localhost:8000. Volumes: `pgdata` (database), `media` (uploads).
`SEED_DEMO=1` creates the three demo users on first start - **set it to 0 and change passwords for real use.**
Status of this setup: the Dockerfile/compose files follow the standard pattern but were **not executed** in the build environment (no Docker available); expect to fix small issues on first run.

## Environment variables
| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_SECRET_KEY` | insecure dev key | **must** be set in production |
| `DJANGO_DEBUG` | `1` | set `0` in production |
| `DJANGO_ALLOWED_HOSTS` | `*` | comma list |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | - | e.g. `https://lm.example.gov.in` |
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | unset -> SQLite | enable PostgreSQL |
| `MEDIA_ROOT` | `./media` | uploads, annotated images, evidence - back this up |
| `OCR_BACKEND` | `auto` | `auto` (Paddle if installed, else Tesseract), `tesseract`, `paddle` |
| `OCR_PSM`, `TESS_LANG` | `6`, `eng` | Tesseract page-segmentation mode, language(s) |

## Production checklist
* Strong `DJANGO_SECRET_KEY`, `DEBUG=0`, HTTPS, secure cookies, restricted hosts.
* Change/delete demo users; create named accounts and assign roles in `/admin/`.
* Back up the database and the media volume; uploaded files are served only to logged-in users (`/media/` is login-gated).
* OCR is synchronous (a scan takes 5-30 s). For high volume move `run_scan` to a task queue (Celery/RQ) - the engine has no Django dependency.
* Container hosts (e.g. Azure App Service for Containers, AWS ECS) need a managed PostgreSQL and a persistent volume or object storage for media.
* Optional better OCR: `pip install -r requirements-paddle.txt` and `OCR_BACKEND=paddle` (downloads models on first use; adapter not tested here).

## Maintaining the rules
Edit `engine/rules_data/lm_pc_rules_2011.json` (titles, references, severity, parameters, Table I). Disable a check with `"enabled": false`.
New check types: add an `@evaluator("name")` function in `engine/rules.py` and reference it from the JSON; add a test in `tests/test_engine.py`.
