#!/usr/bin/env bash
# Idempotent deploy/update script for the Hostinger VPS.
# Usage: sudo bash deploy/deploy.sh
set -euo pipefail

APP_DIR="/var/www/idownloadpdf"
APP_USER="idownloadpdf"

echo "==> Pulling latest code"
sudo -u "$APP_USER" git -C "$APP_DIR" pull --ff-only

echo "==> Installing dependencies"
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"

echo "==> Applying migrations"
cd "$APP_DIR"
sudo -u "$APP_USER" env $(grep -v '^#' .env | xargs) \
  "$APP_DIR/.venv/bin/python" manage.py migrate --noinput

echo "==> Collecting static files"
sudo -u "$APP_USER" env $(grep -v '^#' .env | xargs) \
  "$APP_DIR/.venv/bin/python" manage.py collectstatic --noinput

echo "==> Seeding plans (idempotent)"
sudo -u "$APP_USER" env $(grep -v '^#' .env | xargs) \
  "$APP_DIR/.venv/bin/python" manage.py seed_plans || true

echo "==> Syncing site domain"
sudo -u "$APP_USER" env $(grep -v '^#' .env | xargs) \
  "$APP_DIR/.venv/bin/python" manage.py sync_site || true

echo "==> Restarting services"
systemctl restart idownloadpdf
systemctl restart idownloadpdf-celery idownloadpdf-celerybeat || true
systemctl reload nginx

echo "==> Health check"
curl -fsS https://idownloadpdf.com/healthz/ && echo
echo "Deployed."
