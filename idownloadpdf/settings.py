"""
Django settings for OpenLovePDF (idownloadpdf.com).

Everything environment-specific is read from the environment (optionally from a
`.env` file next to manage.py). The defaults are safe for local development;
`idownloadpdf.production` layers on the values a public VPS needs.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# .env loading (python-dotenv is in requirements.txt)
# ---------------------------------------------------------------------------
try:  # pragma: no cover - optional in minimal installs
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except Exception:
    pass


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "y"}


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core identity
# ---------------------------------------------------------------------------
BRAND_NAME = os.getenv("BRAND_NAME", "iDownloadPDF")
BRAND_TAGLINE = os.getenv(
    "BRAND_TAGLINE", "Zero-Upload Document & Form Studio."
)
SEO_SITE_PROTOCOL = os.getenv("SEO_SITE_PROTOCOL", "https")
SEO_SITE_DOMAIN = os.getenv("SEO_SITE_DOMAIN", "idownloadpdf.com")
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "support@idownloadpdf.com")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", SUPPORT_EMAIL)
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", f"iDownloadPDF <{SUPPORT_EMAIL}>")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if os.getenv("OPENLOVEPDF_ALLOW_INSECURE_DEV_KEY", "1") == "1" and os.getenv(
        "DJANGO_ENV", "development"
    ) == "development":
        # Development only. Production settings refuse to start without a key.
        SECRET_KEY = "dev-only-insecure-key-change-me-idownloadpdf-000000000000"
    else:
        raise RuntimeError(
            "DJANGO_SECRET_KEY is not set. Generate one with: "
            "python -c \"import secrets; print(secrets.token_urlsafe(64))\""
        )

DEBUG = env_bool("DJANGO_DEBUG", True)
DJANGO_ENV = os.getenv("DJANGO_ENV", "development")

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,127.0.0.1:8000,testserver,idownloadpdf.com,www.idownloadpdf.com",
)
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS", "https://idownloadpdf.com,https://www.idownloadpdf.com"
)
SITE_ID = env_int("DJANGO_SITE_ID", 1)

# Hostinger/VPS sits behind a reverse proxy. Trust its scheme header only when
# explicitly enabled, otherwise a direct client could spoof HTTPS.
if env_bool("DJANGO_BEHIND_PROXY", True):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.sites",
    "django.contrib.sitemaps",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "core.apps.CoreConfig",
    "studio.apps.StudioConfig",
    "blog.apps.BlogConfig",
    "tools.apps.ToolsConfig",
    "monetization.apps.MonetizationConfig",
    "taggit",
    "ckeditor",
    "ckeditor_uploader",
    "django_ckeditor_5",
    "parler",
    "django_celery_beat",
    "django_celery_results",
    "meta",
    "pwa",
]

# Translation/SEO assistants are extremely useful while writing but must never
# be exposed on a public host: Rosetta can translate and check-seo crawls.
if DEBUG and env_bool("ENABLE_DEV_TOOLING", True):
    INSTALLED_APPS += ["rosetta", "django_check_seo"]

MIDDLEWARE = [
    "core.middleware.BlockProbeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "core.middleware.SessionBootstrapMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
    "core.middleware.UploadGuardMiddleware",
    "monetization.middleware.RateLimitMiddleware",
    "monetization.middleware.ConversionQuotaMiddleware",
    "tools.middleware.CleanupFilesMiddleware",
]

ROOT_URLCONF = "idownloadpdf.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.seo",
                "core.context_processors.brand",
                "monetization.context_processors.monetization",
            ],
        },
    },
]

WSGI_APPLICATION = "idownloadpdf.wsgi.application"
ASGI_APPLICATION = "idownloadpdf.asgi.application"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": os.getenv("DB_ENGINE", "django.db.backends.sqlite3"),
        "NAME": os.getenv("DB_NAME", str(BASE_DIR / "db.sqlite3")),
        "USER": os.getenv("DB_USER", ""),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", ""),
        "PORT": os.getenv("DB_PORT", ""),
        "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
        "OPTIONS": {},
    }
}
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    DATABASES["default"]["OPTIONS"] = {
        "timeout": env_int("SQLITE_TIMEOUT", 20),
        "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
    }
    DATABASES["default"]["CONN_MAX_AGE"] = 0

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/account/"
LOGOUT_REDIRECT_URL = "/"
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24

# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en"
TIME_ZONE = os.getenv("DJANGO_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True
LOCALE_PATHS = [BASE_DIR / "locale"]

LANGUAGES = [
    ("en", _("English")),
    ("ar", _("Arabic")),
    ("de", _("German")),
    ("es", _("Spanish")),
    ("fr", _("French")),
    ("hi", _("Hindi")),
    ("id", _("Indonesian")),
    ("it", _("Italian")),
    ("ja", _("Japanese")),
    ("ko", _("Korean")),
    ("nl", _("Dutch")),
    ("pl", _("Polish")),
    ("pt", _("Portuguese")),
    ("pt-br", _("Brazilian Portuguese")),
    ("ru", _("Russian")),
    ("tr", _("Turkish")),
    ("uk", _("Ukrainian")),
    ("vi", _("Vietnamese")),
    ("zh-cn", _("Simplified Chinese")),
    ("zh-tw", _("Traditional Chinese")),
]
PARLER_DEFAULT_LANGUAGE_CODE = "en"
PARLER_LANGUAGES = {
    SITE_ID: tuple({"code": code} for code, _label in LANGUAGES),
    "default": {"fallbacks": ["en"], "hide_untranslated": False},
}

# ---------------------------------------------------------------------------
# Static & media
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(os.getenv("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles"))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.getenv("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": os.getenv(
            "DJANGO_STATICFILES_BACKEND",
            "django.contrib.staticfiles.storage.StaticFilesStorage",
        )
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Upload limits (defence in depth; UploadGuardMiddleware enforces these)
# ---------------------------------------------------------------------------
MAX_PDF_UPLOAD_SIZE = env_int("MAX_PDF_UPLOAD_SIZE", 30 * 1024 * 1024)
MAX_REQUEST_UPLOAD_BYTES = env_int("MAX_REQUEST_UPLOAD_BYTES", 160 * 1024 * 1024)
MAX_FILES_PER_REQUEST = env_int("MAX_FILES_PER_REQUEST", 10)
FILE_UPLOAD_MAX_MEMORY_SIZE = env_int("FILE_UPLOAD_MAX_MEMORY_SIZE", 2 * 1024 * 1024)
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_REQUEST_UPLOAD_BYTES
DATA_UPLOAD_MAX_NUMBER_FIELDS = env_int("DATA_UPLOAD_MAX_NUMBER_FIELDS", 2000)
DATA_UPLOAD_MAX_NUMBER_FILES = MAX_FILES_PER_REQUEST
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750

# ---------------------------------------------------------------------------
# Security headers & cookies
# ---------------------------------------------------------------------------
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = env_int("SESSION_COOKIE_AGE", 60 * 60 * 24 * 14)
SESSION_SAVE_EVERY_REQUEST = False
CSRF_COOKIE_HTTPONLY = False  # read by fetch() in monetization.js
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_USE_SESSIONS = False
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", False)
SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", False)
CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", False)

# Content-Security-Policy is emitted by core.middleware.SecurityHeadersMiddleware.
CSP_POLICY = os.getenv("CSP_POLICY", "")  # override from env if needed
CSP_REPORT_ONLY = env_bool("CSP_REPORT_ONLY", False)

# ---------------------------------------------------------------------------
# Brand / SEO metadata
# ---------------------------------------------------------------------------
META_SITE_PROTOCOL = SEO_SITE_PROTOCOL
META_SITE_DOMAIN = SEO_SITE_DOMAIN
META_SITE_NAME = (
    f"{BRAND_NAME} | Free Online PDF Tools to Merge, Split, Compress, Convert & Edit PDFs"
)
META_INCLUDE_KEYWORDS = ["pdf", "idownloadpdf", "converter", "convert", "online", "free pdf tools"]
META_SITE_TYPE = "website"
META_USE_OG_PROPERTIES = True
META_USE_TWITTER_PROPERTIES = True
META_USE_SCHEMAORG_PROPERTIES = True
META_USE_TITLE_TAG = True
META_NAMESPACES = {"og": "https://ogp.me/ns#"}
META_DEFAULT_IMAGE = os.getenv("META_DEFAULT_IMAGE", "/static/img/brand/idownloadpdf-og.png")
SEO_DEFAULT_DESCRIPTION = (
    "iDownloadPDF is a zero-upload, browser-based document & form studio. Compress PDFs "
    "under 50KB/100KB/200KB, auto-redact Aadhaar & PAN locally, generate HRA rent receipts "
    "& GST invoices, and access 60+ classic PDF tools — 3 free daily tasks, no signup."
)

DJANGO_CHECK_SEO_SETTINGS = {
    "internal_links": 25,
    "meta_title_length": [15, 60],
}

# ---------------------------------------------------------------------------
# PWA
# ---------------------------------------------------------------------------
PWA_SERVICE_WORKER_PATH = BASE_DIR / "static/js/serviceworker.js"
PWA_APP_DEBUG_MODE = DEBUG
PWA_APP_NAME = BRAND_NAME
PWA_APP_DESCRIPTION = f"{BRAND_NAME} — Zero-Upload Document & Form Studio"
PWA_APP_THEME_COLOR = "#00B894"
PWA_APP_BACKGROUND_COLOR = "#050811"
PWA_APP_DISPLAY = "standalone"
PWA_APP_SCOPE = "/"
PWA_APP_ORIENTATION = "any"
PWA_APP_START_URL = "/"
PWA_APP_STATUS_BAR_COLOR = "default"
PWA_APP_DIR = "ltr"
PWA_APP_LANG = "en"
PWA_APP_ICONS = [
    {"src": "/static/img/brand/idownloadpdf-192.png", "sizes": "192x192"},
    {"src": "/static/img/brand/idownloadpdf-512.png", "sizes": "512x512"},
    {"src": "/static/img/brand/idownloadpdf-maskable-192.png", "sizes": "192x192", "purpose": "maskable"},
    {"src": "/static/img/brand/idownloadpdf-maskable-512.png", "sizes": "512x512", "purpose": "maskable"},
]
PWA_APP_ICONS_APPLE = [{"src": "/static/img/apple-touch-icon.png", "sizes": "180x180"}]
PWA_APP_SPLASH_SCREEN = [
    {"src": "/static/img/brand/idownloadpdf-512.png", "sizes": "512x512"}
]
PWA_APP_SCREENSHOTS = [
    {
        "src": "/static/img/brand/idownloadpdf-og.png",
        "sizes": "1200x630",
        "type": "image/png",
        "form_factor": "wide",
    }
]
PWA_APP_SHORTCUTS = [
    {"name": "Exact-KB Compress", "url": "/studio/compress/", "description": "Compress PDF under 50KB/100KB/200KB locally"},
    {"name": "KYC Redactor", "url": "/studio/redact/", "description": "Mask Aadhaar & PAN locally in browser"},
    {"name": "Doc Generators", "url": "/studio/generators/", "description": "HRA Rent Receipt, Invoice & Study PDFs"},
    {"name": "All 60+ Tools", "url": "/tools/", "description": "Browse all classic PDF & Office converters"},
]

# ---------------------------------------------------------------------------
# Editors
# ---------------------------------------------------------------------------
CKEDITOR_BASEPATH = "/static/ckeditor/ckeditor/"
CKEDITOR_UPLOAD_PATH = "uploads/"
CKEDITOR_CONFIGS = {
    "awesome_ckeditor": {
        "toolbar": "full",
        "height": 300,
        "width": "100%",
        "versionCheck": False,
    },
    "default": {"removePlugins": "stylesheetparser"},
}
SILENCED_SYSTEM_CHECKS = ["ckeditor.W001"]

# ---------------------------------------------------------------------------
# Cache, Celery & email
# ---------------------------------------------------------------------------
REDIS_URL = os.getenv("REDIS_URL", "")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "idownloadpdf",
        }
    }

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL or "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", CELERY_BROKER_URL)
CELERY_ACCEPT_CONTENT = ["application/json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_BEAT_SCHEDULE = {
    "delete_expired_pdfs": {
        "task": "tools.tasks.delete_old_pdfs",
        "schedule": env_int("CLEANUP_INTERVAL_SECONDS", 1800),
    },
}

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 15

# ---------------------------------------------------------------------------
# Monetisation
# ---------------------------------------------------------------------------
# $N per month = N * 10 file conversions per day. The seeded catalogue lives
# in the database; these constants are the fallback marketing numbers.
PLAN_PRICE_PER_DOLLAR_FILES = env_int("PLAN_PRICE_PER_DOLLAR_FILES", 10)

AD_PROVIDER = os.getenv("AD_PROVIDER", "house")  # house | adsense | adsterra | custom
AD_MIN_WATCH_SECONDS = env_int("AD_MIN_WATCH_SECONDS", 10)
AD_MAX_STORED_CREDITS = env_int("AD_MAX_STORED_CREDITS", 10)
AD_MAX_CHALLENGES_PER_HOUR = env_int("AD_MAX_CHALLENGES_PER_HOUR", 30)
AD_CHALLENGE_TTL_MINUTES = env_int("AD_CHALLENGE_TTL_MINUTES", 30)
AD_POSTBACK_SECRET = os.getenv("AD_POSTBACK_SECRET", "")
AD_EXTRA_CSP_SOURCES = os.getenv("AD_EXTRA_CSP_SOURCES", "")
ADSENSE_CLIENT = os.getenv("ADSENSE_CLIENT", "")  # ca-pub-...
ADSENSE_REWARDED_SLOT = os.getenv("ADSENSE_REWARDED_SLOT", "")
ADSTERRA_KEY = os.getenv("ADSTERRA_KEY", "")
HOUSE_AD_URL = os.getenv("HOUSE_AD_URL", "/pricing/")

PAYMENTS_MODE = os.getenv("PAYMENTS_MODE", "manual")  # stripe | manual
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
STRIPE_WEBHOOK_TOLERANCE_SECONDS = env_int("STRIPE_WEBHOOK_TOLERANCE_SECONDS", 300)
STRIPE_TIMEOUT_SECONDS = env_int("STRIPE_TIMEOUT_SECONDS", 20)
# Stripe card charges below this amount are rejected by Stripe for USD.
STRIPE_MIN_CHARGE_CENTS = env_int("STRIPE_MIN_CHARGE_CENTS", 50)

CONVERSION_PATH_PREFIXES = tuple(env_list("CONVERSION_PATH_PREFIXES", "/tools/"))
CONVERSION_EXEMPT_URL_NAMES = frozenset(
    env_list(
        "CONVERSION_EXEMPT_URL_NAMES",
        "tools:string_to_base64,tools:word_counter_text,tools:lorem_ipsum_generator",
    )
)
RATE_LIMITS = {
    "/login/": (10, 300),
    "/signup/": (8, 600),
    "/password-reset/": (6, 600),
    "/ad/": (30, 300),
    "/pricing/checkout/": (20, 600),
    "/contact-us/": (5, 600),
    "/blog/": (20, 600),
    "/tools/": (120, 300),
}

# ---------------------------------------------------------------------------
# Tool engine configuration
# ---------------------------------------------------------------------------
GHOSTSCRIPT_COMMAND = os.getenv("GHOSTSCRIPT_COMMAND", "gs")
LIBREOFFICE_COMMAND = os.getenv("LIBREOFFICE_COMMAND", "libreoffice")
TESSERACT_COMMAND = os.getenv("TESSERACT_COMMAND", "tesseract")
QPDF_COMMAND = os.getenv("QPDF_COMMAND", "qpdf")
PDF_COMPRESSION_TIMEOUT_SECONDS = env_int("PDF_COMPRESSION_TIMEOUT_SECONDS", 180)
TOOL_SUBPROCESS_TIMEOUT_SECONDS = env_int("TOOL_SUBPROCESS_TIMEOUT_SECONDS", 180)
TOOL_TEMP_TTL_MINUTES = env_int("TOOL_TEMP_TTL_MINUTES", 60)
MAX_PDF_PAGES = env_int("MAX_PDF_PAGES", 2000)

HTML_TO_PDF_MAX_UPLOAD_BYTES = env_int("HTML_TO_PDF_MAX_UPLOAD_BYTES", 5 * 1024 * 1024)
HTML_TO_PDF_NAVIGATION_TIMEOUT_MS = env_int("HTML_TO_PDF_NAVIGATION_TIMEOUT_MS", 45_000)
HTML_TO_PDF_ALLOWED_SCHEMES = {"http", "https"}
HTML_TO_PDF_OUTPUT_FILENAME = os.getenv(
    "HTML_TO_PDF_OUTPUT_FILENAME", "HTML2PDF_idownloadpdf.com.pdf"
)
HTML_TO_PDF_PLAYWRIGHT_HEADLESS = env_bool("HTML_TO_PDF_HEADLESS", True)

PDF_TO_EXCEL_MAX_UPLOAD_BYTES = env_int("PDF_TO_EXCEL_MAX_UPLOAD_BYTES", 25 * 1024 * 1024)
PDF_TO_EXCEL_USE_CAMELOT_FALLBACK = env_bool("PDF_TO_EXCEL_USE_CAMELOT_FALLBACK", False)
PDF_TO_EXCEL_COLUMN_GAP = env_int("PDF_TO_EXCEL_COLUMN_GAP", 14)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL = os.getenv("DJANGO_LOG_LEVEL", "INFO")
LOG_DIR = Path(os.getenv("DJANGO_LOG_DIR", BASE_DIR / "logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = BASE_DIR

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "idownloadpdf.log"),
            "maxBytes": 10 * 1024 * 1024,
            "backupCount": 5,
            "formatter": "verbose",
        },
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "idownloadpdf": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
        "monetization": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
    },
}
if os.getenv("DJANGO_LOG_TO_FILE", "0") == "1":
    LOGGING["root"]["handlers"] = ["console", "file"]


# ---------------------------------------------------------------------------
# Development-server safety net
# ---------------------------------------------------------------------------
# A production .env must never make `manage.py runserver` redirect HTTP to
# HTTPS: the built-in server speaks plain HTTP, so the browser's TLS handshake
# arrives as binary garbage and Django logs:
#   "You're accessing the development server over HTTPS, but it only supports HTTP."
# When the command is runserver/test, force development-safe values even if a
# copied production .env sets redirect/cookies/HSTS/paths. Real servers
# (gunicorn, uwsgi, ASGI) never match this branch.
RUNNING_DEV_SERVER = any(
    command in sys.argv for command in ("runserver", "testserver")
) or (len(sys.argv) > 1 and sys.argv[1] == "test")

if RUNNING_DEV_SERVER and not env_bool("OPENLOVEPDF_FORCE_PRODUCTION", False):
    DEBUG = True
    ALLOWED_HOSTS = list(
        dict.fromkeys(
            [
                *ALLOWED_HOSTS,
                "localhost",
                "127.0.0.1",
                "[::1]",
                "testserver",
            ]
        )
    )
    CSRF_TRUSTED_ORIGINS = list(
        dict.fromkeys(
            [
                *CSRF_TRUSTED_ORIGINS,
                "http://localhost:8000",
                "http://127.0.0.1:8000",
                "http://localhost:8765",
                "http://127.0.0.1:8765",
            ]
        )
    )
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    STATIC_ROOT = BASE_DIR / "staticfiles"
    MEDIA_ROOT = BASE_DIR / "media"
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    PWA_APP_DEBUG_MODE = True
    # Tests and local runs must not depend on a Redis daemon.
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "idownloadpdf-dev",
        }
    }
    CELERY_TASK_ALWAYS_EAGER = True
