"""Views for pricing, checkout, ad unlocks and the account dashboard."""

from __future__ import annotations

import logging
from urllib.parse import urlparse

from django.urls import Resolver404, resolve

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import services
from .forms import EmailAuthenticationForm, SignupForm
from .models import (
    AdChallenge,
    AdPlacement,
    ConversionLog,
    Payment,
    Plan,
    Subscription,
    UsageDay,
)

logger = logging.getLogger(__name__)


def _tool_slug_from_request(request) -> str:
    """Resolve the catalog tool that requested an ad unlock."""
    from tools.catalog import TOOLS_BY_SLUG

    candidate = (request.POST.get("tool") or "").strip()
    if candidate in TOOLS_BY_SLUG:
        return candidate

    referer = request.META.get("HTTP_REFERER", "")
    if referer:
        try:
            match = resolve(urlparse(referer).path)
        except Resolver404:
            match = None
        if match and match.namespace == "tools" and match.url_name:
            name = match.url_name
            for suffix in ("_include", "_view"):
                if name.endswith(suffix):
                    name = name[: -len(suffix)]
            if name in TOOLS_BY_SLUG:
                return name
    return ""


def _safe_next(request, default="/account/"):
    """Only allow same-site redirect targets after login/premium checkout."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if not target:
        return default
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith("/"):
        return default
    return target


# ---------------------------------------------------------------------------
# Pricing & checkout
# ---------------------------------------------------------------------------


def pricing(request):
    plan_list = list(services.plans())
    cheapest = next((p for p in plan_list if p.price_cents), None)
    context = {
        "plans": plan_list,
        "cheapest": cheapest,
        "entitlement": services.entitlement_for(request),
        "payments_enabled": services.payments_enabled(),
        "meta": None,
        "page_title": "Plans & pricing",
        "page_description": (
            "OpenLovePDF plans start at $0.25 per month for 25 tool uses per day. "
            "One ad unlocks one full conversion for free. Paid plans remove ads "
            "and include 30–100 uses per day, with a $1 three-month pass."
        ),
    }
    return render(request, "monetization/pricing.html", context)


@login_required
def checkout(request, code: str):
    plan = get_object_or_404(Plan, code=code, is_active=True)
    if not plan.price_cents:
        messages.info(request, "The ad-supported access is free. Start a conversion to watch an ad.")
        return redirect("monetization:pricing")

    if not services.payments_enabled():
        # Manual mode: record a pending payment and tell the customer what to do.
        Payment.objects.create(
            user=request.user,
            plan=plan,
            provider="manual",
            amount_cents=plan.price_cents,
            billing_period=f"{plan.billing_months}m",
            status=Payment.Status.CREATED,
        )
        return render(
            request,
            "monetization/checkout_manual.html",
            {"plan": plan, "entitlement": services.entitlement_for(request)},
        )

    try:
        url = services.create_checkout_session(request, plan)
    except services.PaymentError as exc:
        messages.error(request, str(exc))
        return redirect("monetization:pricing")
    return redirect(url)


@require_POST
@login_required
def activate_free(request):
    plan = Plan.objects.filter(code="free", is_active=True).first()
    if plan is None:
        messages.error(request, "The free plan is not available right now.")
        return redirect("monetization:pricing")
    services.activate_subscription(
        request.user, plan, provider=Subscription.Provider.MANUAL
    )
    messages.success(
        request,
        "You are on the free plan: one short ad unlocks one full conversion.",
    )
    return redirect("monetization:account")


def checkout_success(request):
    """Friendly landing page after Stripe redirects back.

    Entitlement is granted by the verified webhook, not by this page, so the
    page simply reports the current state (and polls once while Stripe settles).
    """
    plan_code = request.GET.get("plan", "")
    plan = Plan.objects.filter(code=plan_code).first()
    return render(
        request,
        "monetization/checkout_success.html",
        {
            "plan": plan,
            "entitlement": services.entitlement_for(request),
            "session_id": request.GET.get("session_id", ""),
        },
    )


def checkout_cancel(request):
    messages.info(request, "Checkout was cancelled. You can subscribe any time.")
    return redirect("monetization:pricing")


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Stripe webhook endpoint with manual signature verification."""
    try:
        event = services.verify_stripe_webhook(
            request.body, request.headers.get("stripe-signature", "")
        )
    except services.PaymentError as exc:
        logger.warning("Rejected Stripe webhook: %s", exc)
        return HttpResponseBadRequest("invalid signature")
    try:
        services.handle_stripe_event(event)
    except Exception:
        logger.exception("Failed to process Stripe webhook %s", event.get("id"))
        return HttpResponse("retry", status=500)
    return HttpResponse("ok")


# ---------------------------------------------------------------------------
# Ad unlock API
# ---------------------------------------------------------------------------


@require_GET
def api_status(request):
    entitlement = services.entitlement_for(request)
    return JsonResponse({"ok": True, "entitlement": entitlement.as_dict()})


@require_POST
def ad_request(request):
    tool_slug = _tool_slug_from_request(request)
    placement = services.select_ad(
        AdPlacement.Slot.TOOL_PAYWALL, tool_slug=tool_slug
    )
    required = (
        int(placement.min_watch_seconds)
        if placement is not None
        else int(getattr(settings, "AD_MIN_WATCH_SECONDS", 10))
    )
    try:
        challenge = services.create_ad_challenge(
            request, placement=placement, required_seconds=required
        )
    except services.AdError as exc:
        return JsonResponse({"ok": False, "code": "ad_unavailable", "message": str(exc)}, status=429)
    entitlement = services.entitlement_for(request)
    return JsonResponse(
        {
            "ok": True,
            "token": str(challenge.token),
            "expires_at": challenge.expires_at.isoformat(),
            "min_watch_seconds": required,
            "provider": getattr(settings, "AD_PROVIDER", "house"),
            "adsense_client": getattr(settings, "ADSENSE_CLIENT", ""),
            "adsense_slot": getattr(settings, "ADSENSE_REWARDED_SLOT", ""),
            "creative": services.creative_payload(placement, request) if placement else None,
            "tool": tool_slug,
            "entitlement": entitlement.as_dict(),
        }
    )


@require_POST
def ad_complete(request):
    token = request.POST.get("token") or ""
    if not token:
        return JsonResponse(
            {"ok": False, "code": "missing_token", "message": "Missing ad token."}, status=400
        )
    try:
        usage = services.complete_ad_challenge(request, token)
    except services.AdError as exc:
        return JsonResponse({"ok": False, "code": "ad_error", "message": str(exc)}, status=400)
    except (ValueError, TypeError):
        return JsonResponse(
            {"ok": False, "code": "ad_error", "message": "Invalid ad token."}, status=400
        )
    return JsonResponse(
        {
            "ok": True,
            "ad_credits": usage.ad_credits,
            "entitlement": services.entitlement_for(request).as_dict(),
        }
    )


@require_GET
def ad_postback(request):
    """Optional server-to-server rewarded-ad callback.

    Configure your ad network to call
    ``/monetization/ad/postback/?token=...&secret=...&txid=...`` after a
    verified view. The shared secret comes from ``AD_POSTBACK_SECRET``.
    """
    secret = getattr(settings, "AD_POSTBACK_SECRET", "")
    if not secret or request.GET.get("secret") != secret:
        return HttpResponse("forbidden", status=403)
    token = request.GET.get("token", "")
    try:
        challenge = AdChallenge.objects.get(token=token)
    except (AdChallenge.DoesNotExist, ValueError, TypeError, ValidationError):
        return HttpResponse("unknown token", status=404)
    if challenge.status != AdChallenge.Status.PENDING:
        return HttpResponse("already used", status=409)
    challenge.status = AdChallenge.Status.COMPLETED
    challenge.completed_at = timezone.now()
    challenge.provider_event_id = request.GET.get("txid", "")[:120]
    challenge.save(update_fields=["status", "completed_at", "provider_event_id"])
    usage, _ = UsageDay.objects.get_or_create(
        subject=challenge.subject, day=timezone.localdate(), defaults={"user": challenge.user}
    )
    usage.ad_credits += 1
    usage.ads_watched += 1
    usage.save(update_fields=["ad_credits", "ads_watched", "updated_at"])
    return HttpResponse("ok")


# ---------------------------------------------------------------------------
# Paywall fallback page (rendered by middleware when JS is disabled)
# ---------------------------------------------------------------------------


def paywall(request):
    context = {
        "entitlement": services.entitlement_for(request),
        "paywall_message": "Choose how you would like to continue.",
        "next_url": request.GET.get("next", "/"),
        "plans": services.plans(),
    }
    return render(request, "monetization/paywall.html", context, status=402)


# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------


@login_required
def account(request):
    now = timezone.now()
    usage = services.usage_for(request)
    sub = services.active_subscription(request.user)
    payments = Payment.objects.filter(user=request.user)[:10]
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    totals = ConversionLog.objects.filter(user=request.user, created_at__gte=month_start).aggregate(
        total=Sum("id")
    )
    context = {
        "subscription": sub,
        "usage": usage,
        "entitlement": services.entitlement_for(request),
        "payments": payments,
        "month_conversions": ConversionLog.objects.filter(
            user=request.user, created_at__gte=month_start
        ).count(),
        "plans": services.plans(),
        "meta": None,
        "page_title": "Your account",
    }
    return render(request, "monetization/account.html", context)


@require_POST
@login_required
def cancel_subscription(request):
    sub = services.active_subscription(request.user)
    if sub is None:
        messages.info(request, "You do not have an active subscription.")
        return redirect("monetization:account")
    if sub.provider == Subscription.Provider.STRIPE:
        messages.info(
            request,
            "Your subscription will stop at the end of the current billing period. "
            "Use the billing portal to change payment details.",
        )
    else:
        services.cancel_subscription(sub, immediate=False)
    return redirect("monetization:account")


@login_required
def billing_portal(request):
    try:
        url = services.create_billing_portal_url(request)
    except services.PaymentError as exc:
        messages.error(request, str(exc))
        return redirect("monetization:account")
    return redirect(url)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def signup(request):
    if request.user.is_authenticated:
        return redirect("monetization:account")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        free_plan = Plan.objects.filter(code="free", is_active=True).first()
        if free_plan is not None:
            services.activate_subscription(
                user, free_plan, provider=Subscription.Provider.MANUAL
            )
        auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Welcome to OpenLovePDF. Your account is ready.")
        next_url = _safe_next(request)
        if next_url != "/account/":
            return redirect(next_url)
        return redirect("monetization:pricing")
    return render(request, "monetization/signup.html", {"form": form, "next": _safe_next(request)})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("monetization:account")

    from django.core.cache import cache

    ip_hash = services.hash_value(services.client_ip(request))
    email_key = services.hash_value((request.POST.get("username") or "").lower())
    failure_key = f"loginfail:{email_key}:{ip_hash}"
    failures = 0
    if request.method == "POST":
        try:
            failures = cache.get(failure_key, 0)
        except Exception:
            failures = 0

    form = EmailAuthenticationForm(request, data=request.POST or None)
    if request.method == "POST":
        if failures >= 8:
            form.add_error(
                None,
                "Too many failed attempts for this account. Wait 15 minutes or reset your password.",
            )
        elif form.is_valid():
            cache.delete(failure_key)
            auth_login(request, form.get_user())
            return redirect(_safe_next(request))
        else:
            try:
                cache.set(failure_key, failures + 1, timeout=900)
            except Exception:
                pass
    return render(request, "monetization/login.html", {"form": form, "next": _safe_next(request)})


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("/")
