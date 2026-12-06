# Security model

OpenLovePDF processes hostile documents for anonymous users. The design assumes
that every upload is malicious until validated, and that the browser cannot be
trusted for anything that affects money.

## Controls in the codebase

### Transport and headers

- `SECURE_SSL_REDIRECT`, HSTS (1 year, subdomains, preload) and secure cookies
  in `idownloadpdf/production.py`.
- `core.middleware.SecurityHeadersMiddleware` adds CSP, `X-Content-Type-Options`,
  `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`,
  `Cross-Origin-Opener-Policy` and `Cross-Origin-Resource-Policy`.
- `X-Robots-Tag: noindex` on account, auth, payment, ad, API and embedded
  `*-file/` endpoints.
- `core.middleware.BlockProbeMiddleware` returns a cheap 404 for scanner paths
  (`.git`, `.env`, WordPress, PHP, actuator, …).

### Uploads

`core.middleware.UploadGuardMiddleware` runs before any view:

- caps `CONTENT_LENGTH`, number of files and total bytes;
- blocks executable, script, installer and database extensions;
- verifies magic bytes against the declared extension (PDF, ZIP/OOXML, OLE,
  RTF, JPEG, PNG, GIF, BMP, TIFF, WebP, SVG, HTML, XML, JSON, audio, HEIC);
- rejects dangerous filenames and empty files;
- fails closed on unexpected errors.

Tool views additionally check PDF signatures and page counts, and read via the
storage API rather than user-supplied paths.

### Document engines

- No `shell=True` anywhere; every external command is an argument list.
- `tools/services/pdf_ops.run_tool()` applies a timeout, a throw-away working
  directory, a minimal environment and (on POSIX) CPU/memory/file-size/open-file
  limits.
- Ghostscript always runs with `-dSAFER`.
- LibreOffice uses a unique `HOME`/profile per conversion, so concurrent jobs
  cannot collide or leak recent-document lists.
- Temporary artefacts live under `MEDIA_ROOT` and are deleted by
  `tools.tasks.delete_old_pdfs` (Celery beat) and the response cleanup
  middleware.

### Web/application

- `SECRET_KEY` is required in production; the production module refuses to boot
  without it.
- Rosetta and django-check-seo are only loaded in development.
- CSRF is enforced everywhere except the Stripe webhook (which uses an HMAC
  signature) and the ad postback (shared secret).
- Login/signup/ad/checkout/contact endpoints are rate limited through the cache.
- Editor HTML is sanitised with an allow-list parser before `|safe` rendering.
- Uploaded images for social cards are verified with Pillow before storage.
- No uploaded file is ever served as active HTML/SVG; downloads use
  `Content-Disposition: attachment` and `nosniff`.

### Monetisation integrity

- Quotas live in the database (`UsageDay`), keyed by user or a hashed session,
  and are consumed atomically with `select_for_update`.
- A conversion consumes **one credit per tool run**, regardless of how many
  files are uploaded to it; refunds happen when the view returns an error
  status.
- Ad challenges are server-issued UUIDs: single-use, expire after
  `AD_CHALLENGE_TTL_MINUTES`, require `AD_MIN_WATCH_SECONDS`, are capped per
  hour and per day, and cannot be completed by another session.
- Subscriptions activate only from a verified Stripe webhook, never from the
  browser redirect.
- Staff bypass is explicit (`ConversionLog.Source.STAFF`) and auditable.

## Operational requirements (do these on the server)

1. `DJANGO_DEBUG=false` and a unique `DJANGO_SECRET_KEY` of 64+ characters.
2. `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` limited to the real
   domains.
3. Keep `PAYMENTS_MODE=manual` until Stripe webhooks are verified end-to-end.
4. Run the app as an unprivileged user (see `deploy/idownloadpdf.service`).
5. Serve `/media/` as `internal` in nginx except the public blog images.
6. Rotate `DJANGO_SECRET_KEY`, `STRIPE_SECRET_KEY`, `AD_POSTBACK_SECRET` and
   `SOCIAL_WEBHOOK_SECRET` if a device is lost or a repo is exposed.
7. Keep the OS, LibreOffice, Ghostscript, pikepdf and Django patched; subscribe
   to security advisories for each.
8. Back up the database and media; test a restore.
9. Monitor `logs/idownloadpdf.log`, `journalctl -u idownloadpdf`, disk space and
   conversion latency.

## Known limitations / residual risk

- **CSP allows `'unsafe-inline'`** because the legacy tool templates contain
  inline handlers. Moving them to external files and a nonce is the next step.
  The policy still restricts sources, frames, objects and form actions.
- **LibreOffice is not sandboxed at the OS level.** Malicious office documents
  can attempt parser exploits. For high-risk traffic, run conversions in a
  container/VM or a dedicated worker host with no secrets and limited network.
- **DNS rebinding** is mitigated by resolving and checking the host before and
  after navigation, plus a per-request route guard for subresources, but a
  determined attacker with control of DNS could race the check. Disable
  HTML-from-URL if that threat model matters.
- **Ghostscript and PyMuPDF are AGPL-licensed** (see `LICENSE_NOTES.md`).
  Review the licence before offering a closed-source commercial service.
- **Ad completion is ultimately a client signal.** The server enforces elapsed
  time, single use and caps, which stops casual bypass; for fraud-resistant
  rewarded ads configure a server-to-server postback with `AD_POSTBACK_SECRET`.

## Reporting a vulnerability

Email `security@idownloadpdf.com` with reproduction steps and the affected URL.
Please do not run destructive tests against production; use a test deployment
and give us a reasonable window to fix before disclosure.
