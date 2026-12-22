"""Template context for SEO, branding and navigation."""

from __future__ import annotations

import os
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.urls import reverse
from django.utils.translation import get_language

from tools.catalog import POPULAR_TOOLS, tools_by_category


def seo(request):
    """Expose stable, host-independent canonical URLs to shared templates.

    The canonical host is always the configured production domain, never the
    value of the Host header, so staging hosts and ``www`` variants collapse on
    the correct URL and cannot create duplicate-content signals.
    """
    scheme = getattr(settings, "SEO_SITE_PROTOCOL", "https")
    host = getattr(settings, "SEO_SITE_DOMAIN", "idownloadpdf.com")
    path = urlsplit(request.get_full_path()).path or "/"
    if not path.startswith("/"):
        path = f"/{path}"
    if path != "/" and not path.endswith("/"):
        path += "/"

    canonical = urlunsplit((scheme, host, path, "", ""))
    return {
        "seo_canonical": canonical,
        "seo_site_name": getattr(settings, "BRAND_NAME", "iDownloadPDF"),
        "seo_site_domain": host,
        "seo_default_description": getattr(
            settings,
            "SEO_DEFAULT_DESCRIPTION",
            "Zero-upload client-side PDF studio: compress to exact KB, redact Aadhaar/PAN, generate instant PDFs and access 60+ PDF tools.",
        ),
        "seo_default_image": f"{scheme}://{host}{getattr(settings, 'META_DEFAULT_IMAGE', '/static/img/brand/idownloadpdf-og.png')}",
        "seo_language": get_language() or "en",
    }


def brand(request):
    """Brand assets, navigation groups and account links."""
    return {
        "nav_tool_groups": tools_by_category(),
        "nav_popular_tools": POPULAR_TOOLS,
        "BRAND_NAME": getattr(settings, "BRAND_NAME", "iDownloadPDF"),
        "BRAND_TAGLINE": getattr(settings, "BRAND_TAGLINE", "Zero-Upload Document & Form Studio."),
        "BRAND_ICON": "/static/img/brand/idownloadpdf-icon.svg",
        "BRAND_LOGO": "/static/img/brand/idownloadpdf-logo.svg",
        "BRAND_OG_IMAGE": getattr(
            settings, "META_DEFAULT_IMAGE", "/static/img/brand/idownloadpdf-og.png"
        ),
        "SUPPORT_EMAIL": getattr(settings, "SUPPORT_EMAIL", "support@idownloadpdf.com"),
        "GOOGLE_SITE_VERIFICATION": os.getenv("GOOGLE_SITE_VERIFICATION", ""),
        "BING_SITE_VERIFICATION": os.getenv("BING_SITE_VERIFICATION", ""),
        "ANALYTICS_ID": os.getenv("GA_MEASUREMENT_ID", ""),
        "social_links": {
            "facebook": os.getenv("SOCIAL_FACEBOOK", "https://facebook.com/idownloadpdf"),
            "x": os.getenv("SOCIAL_X", "https://x.com/idownloadpdf"),
            "linkedin": os.getenv("SOCIAL_LINKEDIN", "https://linkedin.com/company/idownloadpdf"),
            "instagram": os.getenv("SOCIAL_INSTAGRAM", "https://instagram.com/idownloadpdf"),
            "youtube": os.getenv("SOCIAL_YOUTUBE", "https://youtube.com/@idownloadpdf"),
            "pinterest": os.getenv("SOCIAL_PINTEREST", "https://pinterest.com/idownloadpdf"),
            "reddit": os.getenv("SOCIAL_REDDIT", "https://reddit.com/r/idownloadpdf"),
        },
        "account_urls": {
            "login": reverse("monetization:login"),
            "signup": reverse("monetization:signup"),
            "account": reverse("monetization:account"),
            "pricing": reverse("monetization:pricing"),
        },
    }
