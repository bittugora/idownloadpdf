#!/usr/bin/env bash
# Update idownloadpdf.com on the OpenLiteSpeed VPS.
# Usage (root): bash /usr/local/lsws/idownloadpdf.com/app/deploy/openlitespeed/deploy.sh
set -euo pipefail

V=/usr/local/lsws/idownloadpdf.com
A=$V/app
P=$V/venv/bin/python
export DJANGO_SETTINGS_MODULE=idownloadpdf.production

cd "$A"
echo "==> Pulling latest code (keeps .env, db.sqlite3 and uploaded media)"
git -c safe.directory="$A" pull --ff-only origin main

echo "==> Dependencies"
$V/venv/bin/pip install -q -r requirements.txt

echo "==> Migrate / static / plans"
$P manage.py migrate --noinput
$P manage.py collectstatic --noinput
$P manage.py seed_plans || true
$P manage.py sync_site || true

chown -R nobody:nogroup "$V"

echo "==> Restarting app (lswsgi) and Celery"
pkill -f "[l]swsgi.*idownloadpdf.com" || true
/usr/local/lsws/bin/lswsctrl restart
systemctl restart idownloadpdf-celery idownloadpdf-celerybeat || true

sleep 3
curl -fsS https://idownloadpdf.com/healthz/ && echo && echo "Deployed."
