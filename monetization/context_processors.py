"""Expose monetisation state and brand configuration to every template."""

from __future__ import annotations

from django.conf import settings

from . import services


def monetization(request):
    try:
        entitlement = services.entitlement_for(request)
    except Exception:  # pragma: no cover - templates must never break
        entitlement = None
    return {
        "entitlement": entitlement,
        "is_subscriber": bool(entitlement and entitlement.plan_code),
        "ad_provider": getattr(settings, "AD_PROVIDER", "house"),
        "ad_client": getattr(settings, "ADSENSE_CLIENT", ""),
        "ad_slot": getattr(settings, "ADSENSE_REWARDED_SLOT", ""),
        "payments_enabled": services.payments_enabled(),
        "brand_name": getattr(settings, "BRAND_NAME", "OpenLovePDF"),
        "brand_domain": getattr(settings, "SEO_SITE_DOMAIN", "idownloadpdf.com"),
        "support_email": getattr(settings, "SUPPORT_EMAIL", "support@idownloadpdf.com"),
    }
