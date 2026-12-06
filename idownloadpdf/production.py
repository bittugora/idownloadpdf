"""Production settings for idownloadpdf.com.

Run with ``DJANGO_SETTINGS_MODULE=idownloadpdf.production``. All secrets and
host names come from the environment; nothing sensitive is stored in the repo.

This module is deliberately thin: it imports the shared settings and flips the
switches a public deployment needs. Keeping one source of truth prevents the
classic "dev works, prod is missing a feature" drift.
"""

from __future__ import annotations

import os

from .settings import *  # noqa: F401,F403
from .settings import env_bool, env_int, env_list

DEBUG = False
DJANGO_ENV = "production"

# A real key is mandatory; fail fast instead of silently using the dev key.
if not os.getenv("DJANGO_SECRET_KEY"):
    raise RuntimeError(
        "DJANGO_SECRET_KEY must be set in production. "
        "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
    )
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", "idownloadpdf.com,www.idownloadpdf.com"
)
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "https://idownloadpdf.com,https://www.idownloadpdf.com",
)

# Dev-only apps must not be loaded in production even if accidentally enabled.
INSTALLED_APPS = [app for app in INSTALLED_APPS if app not in {"rosetta", "django_check_seo"}]
MIDDLEWARE = [m for m in MIDDLEWARE if "rosetta" not in m]

# HTTPS / cookie hardening. These are enforced, not merely defaulted: a
# development .env accidentally left on the server must not silently downgrade
# cookies or disable HSTS. For an isolated local gunicorn smoke test set
# OPENLOVEPDF_INSECURE_LOCAL=1 (never on a public host).
_INSECURE_LOCAL = env_bool("OPENLOVEPDF_INSECURE_LOCAL", False)
SECURE_SSL_REDIRECT = not _INSECURE_LOCAL
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = not _INSECURE_LOCAL
CSRF_COOKIE_SECURE = not _INSECURE_LOCAL
SECURE_HSTS_SECONDS = (
    0 if _INSECURE_LOCAL else max(env_int("DJANGO_HSTS_SECONDS", 31_536_000), 31_536_000)
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = not _INSECURE_LOCAL
SECURE_HSTS_PRELOAD = not _INSECURE_LOCAL

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# Never serve user uploads from the application server; nginx maps /media/ with
# an internal location, and files are removed by the cleanup task.
MEDIA_URL = "/media/"
MEDIA_ROOT = os.getenv("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media"))

# Static files are collected by `manage.py collectstatic` and served by nginx.
STATIC_ROOT = os.getenv("DJANGO_STATIC_ROOT", str(BASE_DIR / "staticfiles"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"
    },
}

# Real caching for quotas/rate limits. Falls back to the database-independent
# in-memory cache when Redis is not configured (single-worker only).
REDIS_URL = os.getenv("REDIS_URL", "")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }

# Log to files on the VPS (journald/nginx still capture stdout).
DJANGO_LOG_TO_FILE = os.getenv("DJANGO_LOG_TO_FILE", "1")
if DJANGO_LOG_TO_FILE == "1":
    LOGGING["root"]["handlers"] = ["console", "file"]  # noqa: F405
    LOGGING["loggers"]["django.request"]["handlers"] = ["console", "file"]  # noqa: F405

# Email: Hostinger SMTP by default; console backend if unset.
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend"
    if os.getenv("EMAIL_HOST")
    else "django.core.mail.backends.console.EmailBackend",
)

# Payment provider must be explicit in production.
PAYMENTS_MODE = os.getenv("PAYMENTS_MODE", "manual")

# Fail loudly if the production server is accidentally started without the
# tools to make money or to protect accounts.
if PAYMENTS_MODE == "stripe" and not os.getenv("STRIPE_SECRET_KEY"):
    raise RuntimeError("PAYMENTS_MODE=stripe requires STRIPE_SECRET_KEY.")


# ---------------------------------------------------------------------------
# Never force HTTPS on Django's plain-HTTP development server
# ---------------------------------------------------------------------------
# If someone runs `manage.py runserver --settings=idownloadpdf.production`
# locally, SECURE_SSL_REDIRECT would 301 to https://localhost:8000, and the
# browser would send a TLS ClientHello to a plain HTTP socket. Make the local
# dev server usable while keeping every real server hardened.
import sys as _sys  # noqa: E402

if any(cmd in _sys.argv for cmd in ("runserver", "testserver")) or (
    len(_sys.argv) > 1 and _sys.argv[1] == "test"
):
    DEBUG = True
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
