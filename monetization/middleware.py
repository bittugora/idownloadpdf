"""Enforcement middleware: server-side conversion gate.

The browser shows an attractive paywall and the visitor can either subscribe
or watch an ad. This middleware is the part that actually protects revenue:
even if somebody deletes the JavaScript or POSTs the form directly, a
conversion without a paid slot or an ad credit is refused before the file is
processed.
"""

from __future__ import annotations

import logging
import time
from urllib.parse import urlparse

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import Resolver404, resolve

from . import services

logger = logging.getLogger(__name__)

# Paths under these prefixes may perform a file conversion.
TOOL_PREFIXES = tuple(getattr(settings, "CONVERSION_PATH_PREFIXES", ("/tools/",)))

# POSTs to these URL names never convert a file (plain text utilities, API
# status endpoints, ...). Everything else with an uploaded file is gated.
EXEMPT_URL_NAMES = frozenset(
    getattr(
        settings,
        "CONVERSION_EXEMPT_URL_NAMES",
        (
            "tools:string_to_base64",
            "tools:word_counter_text",
            "tools:lorem_ipsum_generator",
        ),
    )
)


def _wants_json(request) -> bool:
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return True
    if request.headers.get("accept", "").startswith("application/json"):
        return True
    # fetch() sends Sec-Fetch-Mode: cors/same-origin; a normal form navigation
    # sends "navigate". This lets the fetch interceptor receive JSON instead of
    # an HTML page when a tool converts via fetch().
    if request.headers.get("sec-fetch-mode") in {"cors", "same-origin"}:
        return True
    return request.POST.get("is_ajax") == "1"


def _url_name(path: str) -> str:
    try:
        match = resolve(path)
    except Resolver404:
        return ""
    if not match.namespace:
        return match.url_name or ""
    return f"{match.namespace}:{match.url_name}"


def _tool_slug(path: str) -> str:
    name = _url_name(path)
    return name.split(":")[-1] if name else path.strip("/")[:80]


class ConversionQuotaMiddleware:
    """Spend a conversion credit for every file-processing POST under /tools/."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        reserved = None
        path = request.path

        should_gate = (
            request.method == "POST"
            and path.startswith(TOOL_PREFIXES)
            and bool(request.FILES)
            and _url_name(path) not in EXEMPT_URL_NAMES
        )

        if should_gate:
            try:
                # One tool run = one credit, regardless of file count.
                reserved = services.consume_conversion(
                    request, tool=_tool_slug(path), units=1
                )
                request._conversion_log = reserved  # used by views that want to log
            except services.QuotaError:
                return self._paywall(request)

        response = self.get_response(request)

        # If the conversion failed, the visitor should not lose a credit.
        if reserved is not None and getattr(response, "status_code", 200) >= 400:
            try:
                services.refund_conversion(reserved)
            except Exception:  # pragma: no cover - never break the error response
                logger.exception("Failed to refund conversion credit")

        return response

    def _paywall(self, request):
        entitlement = services.entitlement_for(request)
        payload = {
            "ok": False,
            "code": "quota_exceeded",
            "message": (
                "One tool, one unlock: watch a short ad to unlock this "
                "conversion, or choose a plan."
            ),
            "entitlement": entitlement.as_dict(),
        }
        if _wants_json(request):
            return JsonResponse(payload, status=402)

        context = {
            "entitlement": entitlement,
            "paywall_message": payload["message"],
            "next_url": request.get_full_path(),
            "plans": services.plans(),
            "meta": None,
        }
        return render(request, "monetization/paywall.html", context, status=402)


class RateLimitMiddleware:
    """Small cache-backed rate limiter for abusive endpoints.

    Uses Django's cache framework (locmem by default, Redis in production) and
    a sliding window keyed by client IP + path group. Login and ad-completion
    endpoints get tighter limits.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        limits = getattr(settings, "RATE_LIMITS", {})
        for prefix, (limit, window) in limits.items():
            if request.path.startswith(prefix) and request.method in {"POST", "PUT", "PATCH"}:
                if not self._allow(request, prefix, limit, window):
                    if _wants_json(request) or request.path.startswith("/api/"):
                        return JsonResponse(
                            {"ok": False, "code": "rate_limited", "message": "Too many requests. Please wait a moment."},
                            status=429,
                        )
                    from django.http import HttpResponse

                    response = HttpResponse(
                        "Too many requests. Please wait a minute and try again.",
                        status=429,
                        content_type="text/plain; charset=utf-8",
                    )
                    response["Retry-After"] = str(window)
                    return response
                break

        response = self.get_response(request)
        return response

    @staticmethod
    def _allow(request, prefix: str, limit: int, window: int) -> bool:
        from django.core.cache import cache

        ip = services.client_ip(request) or "unknown"
        bucket = int(time.time() // max(window, 1))
        key = f"rl:{prefix}:{services.hash_value(ip)}:{bucket}"
        try:
            if cache.add(key, 1, timeout=window + 5):
                return True
            count = cache.incr(key)
            return count <= limit
        except Exception:
            # Never let a cache outage take the site down.
            return True
