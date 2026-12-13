#!/bin/sh
set -e
python manage.py migrate --noinput
if [ "$SEED_DEMO" = "1" ]; then python manage.py seed_demo --no-scans; fi
# OCR runs inside the request, so allow a generous worker timeout
exec gunicorn lmcheck.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 180
