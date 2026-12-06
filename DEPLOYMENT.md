# Deploying OpenLovePDF on a Hostinger VPS

Target: Ubuntu 22.04/24.04 VPS, `idownloadpdf.com` + `www`, nginx + gunicorn +
systemd, Redis, optional PostgreSQL. Commands assume `sudo` and a fresh server.

---

## 1. DNS and Hostinger panel

1. Point `A` records for `@` and `www` at the VPS IPv4 address; add `AAAA` for
   IPv6 if available.
2. In the Hostinger firewall allow `22`, `80`, `443` only.
3. Do **not** install a second web panel (CyberPanel/aaPanel) on the same box
   unless you know how to avoid port 80/443 conflicts. This guide uses nginx.

## 2. Base packages

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-dev build-essential git nginx redis-server \
  libreoffice ghostscript tesseract-ocr poppler-utils qpdf \
  libpango-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 libffi-dev libjpeg-dev zlib1g-dev \
  certbot python3-certbot-nginx ufw fail2ban
sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw --force enable
sudo systemctl enable --now redis-server
```

Add swap on small VPS instances (LibreOffice is memory-hungry):

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 3. Application user and code

```bash
sudo adduser --system --group --home /var/www/idownloadpdf idownloadpdf
sudo usermod -aG www-data idownloadpdf
sudo -u idownloadpdf git clone <your-repo-url> /var/www/idownloadpdf
cd /var/www/idownloadpdf
sudo -u idownloadpdf python3 -m venv .venv
sudo -u idownloadpdf .venv/bin/pip install --upgrade pip
sudo -u idownloadpdf .venv/bin/pip install -r requirements.txt
sudo -u idownloadpdf .venv/bin/python -m playwright install chromium
```

Create the runtime directories:

```bash
sudo -u idownloadpdf mkdir -p media logs staticfiles
sudo chown -R idownloadpdf:www-data /var/www/idownloadpdf
sudo chmod -R 750 /var/www/idownloadpdf
```

## 4. Environment

```bash
sudo -u idownloadpdf cp .env.production.example .env
sudo -u idownloadpdf nano .env
sudo chmod 600 .env && sudo chown idownloadpdf:www-data .env
```

Required values:

```env
DJANGO_ENV=production
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=<64 random chars>
DJANGO_ALLOWED_HOSTS=idownloadpdf.com,www.idownloadpdf.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://idownloadpdf.com,https://www.idownloadpdf.com
SEO_SITE_DOMAIN=idownloadpdf.com
DJANGO_STATIC_ROOT=/var/www/idownloadpdf/staticfiles
DJANGO_MEDIA_ROOT=/var/www/idownloadpdf/media
DJANGO_LOG_DIR=/var/www/idownloadpdf/logs
REDIS_URL=redis://127.0.0.1:6379/0
```

Generate the key:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

For PostgreSQL (recommended above ~5 concurrent users):

```bash
sudo apt install -y postgresql postgresql-contrib
sudo -u postgres createuser --pwprompt idownloadpdf
sudo -u postgres createdb -O idownloadpdf idownloadpdf
```
Then set `DB_ENGINE=django.db.backends.postgresql`, `DB_NAME`, `DB_USER`,
`DB_PASSWORD`, `DB_HOST=127.0.0.1`, `DB_PORT=5432` and
`pip install "psycopg[binary]"`.

## 5. Database, plans and static files

```bash
cd /var/www/idownloadpdf
set -a; source .env; set +a
export DJANGO_SETTINGS_MODULE=idownloadpdf.production
sudo -u idownloadpdf env $(grep -v '^#' .env | xargs) .venv/bin/python manage.py migrate --noinput
sudo -u idownloadpdf env $(grep -v '^#' .env | xargs) .venv/bin/python manage.py seed_plans
sudo -u idownloadpdf env $(grep -v '^#' .env | xargs) .venv/bin/python manage.py collectstatic --noinput
sudo -u idownloadpdf env $(grep -v '^#' .env | xargs) .venv/bin/python manage.py createsuperuser
```

`seed_plans` creates the five plans: Free, `$0.25/30`, `$0.50/60`, `$0.75/90`, and the `$1/100` three-month pass. It deactivates legacy `tier-*` plans without deleting payment history.

## 6. Gunicorn + systemd

Copy the unit files and enable them:

```bash
sudo cp deploy/idownloadpdf.service /etc/systemd/system/
sudo cp deploy/idownloadpdf-celery.service /etc/systemd/system/
sudo cp deploy/idownloadpdf-celerybeat.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now idownloadpdf idownloadpdf-celery idownloadpdf-celerybeat
sudo systemctl status idownloadpdf --no-pager
```

Check the socket:

```bash
curl -I http://127.0.0.1:8000/healthz/
```

## 7. nginx + TLS

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/idownloadpdf
sudo ln -sf /etc/nginx/sites-available/idownloadpdf /etc/nginx/sites-enabled/idownloadpdf
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
sudo certbot --nginx -d idownloadpdf.com -d www.idownloadpdf.com --redirect
```

Verify:

```bash
curl -I https://idownloadpdf.com
curl https://idownloadpdf.com/robots.txt
curl https://idownloadpdf.com/sitemap.xml | head
curl -I https://idownloadpdf.com/static/css/brand.css
```

The nginx config serves `/static/` directly and keeps `/media/` internal, so
user uploads are only delivered through Django download responses. Blog images
under `/media/blog/` are deliberately public; adjust the `location` block if
you want them private too.

## 8. Email (Hostinger SMTP)

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.hostinger.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=support@idownloadpdf.com
EMAIL_HOST_PASSWORD=<mailbox password>
```

Send a test from the contact form and check `logs/idownloadpdf.log` on failure.

## 9. Payments and ads

Stripe:

1. Create a monthly price for each paid tier **or** let the app use inline
   `price_data` (default — no dashboard setup needed). The `$1/100` plan is a
   one-time payment covering 3 months. Note: Stripe's card minimum is $0.50, so
   the `$0.25` Starter plan should be handled as a manual invoice (the checkout
   page explains this) unless you use a provider that supports micro-payments.
2. Add the webhook endpoint `https://idownloadpdf.com/pricing/webhook/stripe/`
   for `checkout.session.completed`, `customer.subscription.deleted`,
   `customer.subscription.canceled` and `invoice.payment_failed`.
3. Put the signing secret in `STRIPE_WEBHOOK_SECRET`, the API key in
   `STRIPE_SECRET_KEY`, and set `PAYMENTS_MODE=stripe`.
4. Make one real test purchase and confirm `/account/` shows the plan.

Ads:

- AdSense: set `AD_PROVIDER=adsense`, `ADSENSE_CLIENT=ca-pub-…`,
  `ADSENSE_REWARDED_SLOT=…`, and fill `templates/ads.txt` with the seller line
  Google gives you.
- Adsterra or another rewarded network: set `AD_PROVIDER=adsterra` and point its
  postback at `/ad/postback/?token={token}&secret=…`.

## 9b. Admin-managed ads

Open **Admin → Ad creatives → Add** to create a creative without deploying code:

- **Slot:** Tool paywall, Inside blog posts, or Everywhere.
- **Tool:** leave blank for all tools, or pick a catalog tool (e.g. `merge_pdf`).
- **Post:** target one blog post (or leave blank for all posts).
- **Media type:**
  - Image / Video / Audio: upload a file (MP4, WebM, MP3, WAV, OGG, PNG, JPG).
  - HTML snippet: paste markup.
  - Ad provider script: paste the provider's `<script>`/`<ins>` code.
- **Min watch seconds:** how long the unlock countdown runs.
- **CSP origins:** if the provider loads scripts/images from extra domains, list
  them here (space-separated); the security middleware merges them into the CSP
  automatically.
- **Priority:** higher wins; an exact tool/post creative beats a global one.

Admin uploads bypass the public conversion upload guard and the nginx `/admin/`
location allows up to 300 MB, so a print-resolution image or short video can be
saved directly. Still prefer compressed WebP/JPEG images (under ~2 MB) and
short, web-optimised videos for fast ad loading.

The paywall uses the selected creative for the tool, and blog posts render their
`blog_inline` creative (or a global fallback) after the article body. Global
creatives also render at the end of every non-post page.

## 10. SEO launch checklist

- Submit `https://idownloadpdf.com/sitemap.xml` in Google Search Console and Bing.
- Add verification tokens: `GOOGLE_SITE_VERIFICATION`, `BING_SITE_VERIFICATION`.
- Confirm every tool page has a unique title and one canonical URL:
  `curl -s https://idownloadpdf.com/tools/merge-pdf/ | grep canonical`.
- Confirm blog posts no longer contain the tool's upload form:
  `curl -s https://idownloadpdf.com/<slug>/ | grep -c 'name="pdf_files"'` → `0`.
- Add `GA_MEASUREMENT_ID` only after the cookie notice is verified.
- Set the social handles in `.env` so the footer and Organization schema match.
- Keep `/blog/` content distinct from tool pages; the floating button is a link,
  not embedded content.

## 11. Backups and monitoring

```bash
# nightly database + media backup (adjust paths)
sudo mkdir -p /var/backups/idownloadpdf
sudo crontab -e
```
```cron
15 2 * * * cd /var/www/idownloadpdf && set -a && . ./.env && set +a && .venv/bin/python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.Permission -e sessions -e admin.logentry > /var/backups/idownloadpdf/db-$(date +\%F).json
30 2 * * * tar czf /var/backups/idownloadpdf/media-$(date +\%F).tgz /var/www/idownloadpdf/media
45 3 * * * find /var/backups/idownloadpdf -type f -mtime +14 -delete
```

- Copy backups off-server (Hostinger snapshot or object storage).
- `journalctl -u idownloadpdf -f` for app logs; `logs/idownloadpdf.log` for app-level.
- Uptime monitor: `https://idownloadpdf.com/healthz/` (returns `ok`).
- Alert on disk usage: conversion temp files are cleaned every 30 minutes by
  Celery beat, but keep at least 20% free.

## 12. Updating

```bash
sudo bash /var/www/idownloadpdf/deploy/deploy.sh
```

The script pulls, installs, migrates, collects static, re-seeds plans and
restarts services. Run `python manage.py test` before deploying.

## 13. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `DisallowedHost` | Add the host to `DJANGO_ALLOWED_HOSTS`. |
| CSRF failure on checkout | Add the exact origin to `DJANGO_CSRF_TRUSTED_ORIGINS` (scheme included). |
| 502 from nginx | `sudo systemctl status idownloadpdf`; check `journalctl`. |
| `You're accessing the development server over HTTPS, but it only supports HTTP` | You opened `https://localhost:8000`, or a copied production `.env` set `DJANGO_SSL_REDIRECT=true` / `DJANGO_SECURE_COOKIES=true`. Use `http://localhost:8000`. `runserver`/`test` now force dev-safe values automatically; use `.env.production.example` only on the server. |
| Browser keeps upgrading localhost to HTTPS | Clear the HSTS entry for `localhost` (Chrome: `chrome://net-internals/#hsts` → Delete domain security policies), then open `http://127.0.0.1:8000`. |
| Word/Excel conversions fail | `soffice --version`; ensure `HOME` is writable (systemd `ProtectHome=true` is fine because the app uses per-job profiles under media). |
| Ghostscript missing | `gs --version`; set `GHOSTSCRIPT_COMMAND` if installed elsewhere. |
| Uploads rejected as wrong type | Verify the file really is what its extension says; the signature guard blocks polyglots by design. |
| Ads never unlock | Check `AD_MIN_WATCH_SECONDS`, browser console for the completion call, and that `/ad/complete/` returns 200. |
| Static files 404 after deploy | Re-run `collectstatic`; check `STATIC_ROOT` and nginx alias. |
