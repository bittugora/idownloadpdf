# iDownloadPDF

**Every PDF tool. One open place.** · https://idownloadpdf.com

iDownloadPDF is a Django 6 document toolbox: merge, split, compress, rotate,
organize, protect, unlock, repair, sanitize, linearize and convert PDFs to and
from Word, Excel, PowerPoint, OpenDocument, images, HTML, JSON, XML, Base64 and
Markdown — plus OCR-style image/audio-to-Markdown helpers.

The product has two honest ways to fund a conversion:

| Path | What the visitor gets |
| --- | --- |
| **One short sponsored ad per conversion** | Unlocks one complete tool run, however many files it contains. No account required. |
| **Plans** | Free ad-supported; `$0.25` → 30 uses/day, `$0.50` → 60, `$0.75` → 90, `$1` → 100 uses/day for 3 months. |

There is no hidden “unlimited free” tier. Quotas are enforced server-side, not
by JavaScript, so deleting the client script does not create free conversions.

---

## Highlights

- **Branding** — one `BRAND_NAME` / `SEO_SITE_DOMAIN` configuration drives the
  navbar, footer, metadata, PWA manifest, structured data and downloadable file
  names. New logo, icon set, favicon, OG image and a rose/violet design system.
- **Blog that does not duplicate tool pages** — articles link to the attached
  tool through a fixed, eye-catching button (top-right on desktop, bottom bar on
  phones) that opens the tool in a new tab. The tool template is *never* injected
  into the article, fixing the unreadable overlay and the Search Console
  duplicate-content report.
- **Per-platform social sharing** — every post has editable copy and a
  correctly sized card image for Facebook, X, LinkedIn, Pinterest, Reddit,
  Telegram, WhatsApp, Threads, Tumblr, Mastodon, Bluesky and email. Optional
  automation webhook for scheduled posting.
- **Two-door monetisation** — Free ad-supported access plus four paid plans,
  daily tool-use usage, one-time ad challenges, Stripe Checkout + verified
  webhooks, manual invoicing, receipts and an account dashboard. One ad unlocks
  one whole conversion, no matter how many files it contains.
- **Admin-managed ads** — image, video, audio, HTML or provider scripts, targeted
  at a tool, a blog post or globally, with CSP origins managed from the admin.
- **Security in depth** — strict upload signature checks, executable blacklist,
  request size/count caps, CSP and hardening headers, scanner-probe blocking,
  rate limits, isolated LibreOffice profiles, subprocess timeouts and resource
  limits, an HTML sanitiser for editor content, and a hardened production
  settings module.
- **Hardened document engines** — repair, sanitize and linearize tools built on
  pikepdf/qpdf, with clear errors instead of tracebacks.

## Requirements

- Python 3.11+ (3.14 tested)
- Django 6 and the packages in `requirements.txt`
- System tools for conversions (all optional; the related tool degrades with a
  clear message if missing):
  - LibreOffice / `soffice`
  - Ghostscript (`gs`)
  - Tesseract (image OCR)
  - Playwright Chromium (`python -m playwright install chromium`) for HTML → PDF
- Redis (recommended for Celery cleanup and shared cache)

See `INSTALL_DEPENDENCIES.md` for platform-specific installation.

## Quick start (development)

```bash
cp .env.example .env                 # dev-safe values (HTTP, localhost, console email)
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_plans          # creates Free, $0.25/30, $0.50/60, $0.75/90, $1/100 (3 months)
python manage.py createsuperuser
python manage.py runserver
```

Open **http://127.0.0.1:8000/** (not HTTPS — `runserver` speaks plain HTTP). The dev settings (`idownloadpdf/settings.py`) allow
an insecure key and `DEBUG=True`; production uses `idownloadpdf/production.py`
and refuses to start without `DJANGO_SECRET_KEY`.

### Payment modes

- `PAYMENTS_MODE=manual` — checkout records a pending payment and shows invoice
  instructions. Activate with `python manage.py grant_subscription user@example.com plus-60`.
- `PAYMENTS_MODE=stripe` — set `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`.
  Webhook endpoint: `POST /pricing/webhook/stripe/` (verified with the
  `Stripe-Signature` header; no SDK required).

### Ads

One ad unlocks **one full conversion** (any number of files in that run).
Admins can create creatives in **Admin → Ad creatives**: image, video, audio,
HTML or provider script, targeted at one tool, one blog post or globally.
Provider scripts can declare extra CSP origins in the `csp_sources` field.

`AD_PROVIDER` can be `house` (promotes your own plans), `adsense` (set
`ADSENSE_CLIENT` and `ADSENSE_REWARDED_SLOT`) or `adsterra`. Rewarded network
postbacks can call:

```
GET /ad/postback/?token=<challenge>&secret=<AD_POSTBACK_SECRET>&txid=<id>
```

Server-side rules: challenges expire, are single-use, must be at least
`AD_MIN_WATCH_SECONDS` old, are capped per hour, and credits are capped per day.

## Tests

```bash
python manage.py test
python manage.py check
DJANGO_SETTINGS_MODULE=idownloadpdf.production DJANGO_SECRET_KEY=test-only \
  python manage.py check --deploy
```

The suite covers quotas, ad replay/early-claim, refunds on failed conversions,
subscriptions, Stripe signature handling, upload spoofing, security headers,
scanner probes, the HTML sanitiser, the blog template regression (no embedded
tool), social cards and the hardened PDF utilities.

## Project layout

```
idownloadpdf/          settings.py, production.py, urls.py, wsgi/asgi
core/                 home, all-tools directory, legal pages, security middleware
blog/                 posts, comments, per-platform social sharing, sanitiser
tools/                ~60 tools, catalogue.py (single source of truth), services/
monetization/         plans, subscriptions, usage, ads, payments, auth, dashboard
templates/            shared shell (base, navbar, footer, paywall, cookie notice)
static/css/brand.css  design system
static/js/            monetization.js, share.js, service worker
deploy/               gunicorn, systemd, nginx, deploy.sh
```

### Adding a tool

1. Implement the view in `tools/views.py` (or `tools/services/`).
2. Add the URL to `tools/urls.py`.
3. Add a `Tool` entry to `tools/catalog.py` — the navbar, home page, all-tools
   directory and sitemap pick it up automatically.
4. Attach it to a blog post in the admin; the floating button resolves through
   the catalogue (no template embedding).

## Documentation

- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Hostinger VPS, nginx, TLS, backups, go-live checklist
- [`SECURITY.md`](SECURITY.md) — controls, operational requirements, known limits
- [`LICENSE_NOTES.md`](LICENSE_NOTES.md) — Ghostscript/PyMuPDF licensing for commercial use
- [`BENTOPDF_COMPARISON.md`](BENTOPDF_COMPARISON.md) — feature comparison and roadmap
- [`INSTALL_DEPENDENCIES.md`](INSTALL_DEPENDENCIES.md) — system packages

## License

The application code is proprietary to the iDownloadPDF project. Third-party
libraries keep their own licenses; see `LICENSE_NOTES.md` before commercial
deployment.
