"""Business rules for quotas, ad unlocks, subscriptions and Stripe checkout.

All state-changing helpers are intentionally small and transactional so the
same code can be used from views, middleware, Celery tasks and management
commands. Nothing here trusts the browser: ad credits are only granted for a
server-issued, unexpired, single-use challenge, and every conversion consumes
a credit atomically with ``select_for_update``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Optional

import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import (
    AdChallenge,
    AdPlacement,
    ConversionLog,
    Payment,
    Plan,
    Subscription,
    UsageDay,
    add_months,
    money,
)

logger = logging.getLogger(__name__)

AD_CREDIT_CAP = int(getattr(settings, "AD_MAX_STORED_CREDITS", 10))


class QuotaError(Exception):
    """Raised when a conversion is attempted without an available credit."""


class AdError(Exception):
    """Raised for invalid, expired or replayed ad challenges."""


@dataclass
class Entitlement:
    """Serialisable snapshot shown in the navbar and returned by the API."""

    subject: str
    authenticated: bool
    plan_code: str = ""
    plan_name: str = ""
    daily_limit: int = 0
    used_today: int = 0
    remaining_today: int = 0
    ad_credits: int = 0
    can_convert: bool = False
    requires_ad: bool = True
    price_display: str = ""
    period_end: Optional[str] = None
    cancel_at_period_end: bool = False
    staff: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def as_json(self) -> str:
        import json

        return json.dumps(self.as_dict())

    def as_dict(self) -> dict:
        return {
            "authenticated": self.authenticated,
            "plan_code": self.plan_code,
            "plan_name": self.plan_name,
            "daily_limit": self.daily_limit,
            "used_today": self.used_today,
            "remaining_today": self.remaining_today,
            "ad_credits": self.ad_credits,
            "can_convert": self.can_convert,
            "requires_ad": self.requires_ad,
            "price_display": self.price_display,
            "period_end": self.period_end,
            "cancel_at_period_end": self.cancel_at_period_end,
            "staff": self.staff,
            **self.extra,
        }


# ---------------------------------------------------------------------------
# Subject helpers
# ---------------------------------------------------------------------------


def _session_key(request) -> str:
    if not request.session.session_key:
        # ``create()`` only generates a key; ``save()`` persists it so the
        # session middleware does not fail the request with SessionInterrupted.
        request.session.save()
    return request.session.session_key or ""


def subject_for(request) -> str:
    """Stable daily-quota subject for the current request."""
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False):
        return f"u:{user.pk}"
    raw = _session_key(request)
    digest = hashlib.sha256(f"{settings.SECRET_KEY}:{raw}".encode()).hexdigest()
    return f"s:{digest[:48]}"


def hash_value(value: str) -> str:
    """One-way hash used for IP/user-agent audit fields (never raw values)."""
    if not value:
        return ""
    pepper = getattr(settings, "SECRET_KEY", "")
    return hmac.new(pepper.encode(), value.encode(), hashlib.sha256).hexdigest()[:48]


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


# ---------------------------------------------------------------------------
# Plans / subscriptions
# ---------------------------------------------------------------------------


def plans():
    return Plan.objects.filter(is_active=True)


def active_subscription(user) -> Optional[Subscription]:
    if not user or not getattr(user, "is_authenticated", False):
        return None
    now = timezone.now()
    return (
        Subscription.objects.select_related("plan")
        .filter(user=user, status__in=[Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE])
        .filter(models_q_period_valid(now))
        .order_by("-created_at")
        .first()
    )


def models_q_period_valid(now):
    from django.db.models import Q

    return Q(current_period_end__isnull=True) | Q(current_period_end__gte=now)


def activate_subscription(
    user,
    plan: Plan,
    *,
    provider: str = Subscription.Provider.MANUAL,
    provider_customer_id: str = "",
    provider_subscription_id: str = "",
    months: int | None = None,
    period_end=None,
) -> Subscription:
    """Create or extend the user's single live subscription atomically.

    The free plan is a real subscription with ``current_period_end=None``: it
    never expires and grants zero included uses, so the visitor still unlocks
    each conversion with an ad until they upgrade.
    """
    now = timezone.now()
    is_free = (plan.price_cents or 0) == 0
    if is_free:
        period_end = None
    elif period_end is None:
        months = months or plan.billing_months or 1
        period_end = add_months(now, months)
    with transaction.atomic():
        current = (
            Subscription.objects.select_for_update()
            .filter(user=user, status__in=[Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE])
            .first()
        )
        if current is not None:
            current.plan = plan
            current.status = Subscription.Status.ACTIVE
            current.provider = provider
            current.provider_customer_id = provider_customer_id or current.provider_customer_id
            current.provider_subscription_id = (
                provider_subscription_id or current.provider_subscription_id
            )
            current.cancel_at_period_end = False
            current.canceled_at = None
            if is_free:
                current.current_period_end = None
            else:
                # Extend rather than shorten an existing paid period.
                base = (
                    current.current_period_end
                    if current.current_period_end and current.current_period_end > now
                    else now
                )
                current.current_period_end = max(period_end, base)
            current.current_period_start = now
            current.save()
            return current
        return Subscription.objects.create(
            user=user,
            plan=plan,
            status=Subscription.Status.ACTIVE,
            provider=provider,
            provider_customer_id=provider_customer_id,
            provider_subscription_id=provider_subscription_id,
            started_at=now,
            current_period_start=now,
            current_period_end=period_end,
        )


def cancel_subscription(subscription: Subscription, *, immediate: bool = False) -> Subscription:
    subscription.cancel_at_period_end = not immediate
    subscription.canceled_at = timezone.now()
    if immediate:
        subscription.status = Subscription.Status.CANCELED
        subscription.current_period_end = timezone.now()
    subscription.save(
        update_fields=[
            "cancel_at_period_end",
            "canceled_at",
            "status",
            "current_period_end",
            "updated_at",
        ]
    )
    return subscription


# ---------------------------------------------------------------------------
# Usage / entitlement
# ---------------------------------------------------------------------------


def usage_for(request, *, subject: str | None = None) -> UsageDay:
    subject = subject or subject_for(request)
    user = getattr(request, "user", None)
    user_obj = user if user is not None and getattr(user, "is_authenticated", False) else None
    try:
        usage, _ = UsageDay.objects.get_or_create(
            subject=subject,
            day=timezone.localdate(),
            defaults={"user": user_obj},
        )
    except IntegrityError:
        # Two concurrent first requests can race the unique constraint.
        usage = UsageDay.objects.get(subject=subject, day=timezone.localdate())
    if user_obj is not None and usage.user_id != user_obj.pk:
        usage.user = user_obj
        usage.save(update_fields=["user"])
    return usage


def entitlement_for(request) -> Entitlement:
    user = getattr(request, "user", None)
    is_auth = bool(user is not None and getattr(user, "is_authenticated", False))
    is_staff = bool(user is not None and getattr(user, "is_staff", False))
    subject = subject_for(request)
    usage = usage_for(request, subject=subject)
    sub = active_subscription(user) if is_auth else None

    if sub is not None:
        daily_limit = sub.plan.daily_file_limit
        remaining = max(daily_limit - usage.files_used, 0)
        plan = sub.plan
        period_end = sub.current_period_end.isoformat() if sub.current_period_end else None
        cancel_flag = sub.cancel_at_period_end
    else:
        daily_limit = 0
        remaining = 0
        plan = None
        period_end = None
        cancel_flag = False

    can_convert = bool(is_staff or remaining > 0 or usage.ad_credits > 0)
    return Entitlement(
        subject=subject,
        authenticated=is_auth,
        plan_code=plan.code if plan else "",
        plan_name=plan.name if plan else "",
        daily_limit=daily_limit,
        used_today=usage.files_used,
        remaining_today=remaining,
        ad_credits=usage.ad_credits,
        can_convert=can_convert,
        requires_ad=not can_convert,
        price_display=money(plan.price_cents) if plan else "",
        period_end=period_end,
        cancel_at_period_end=cancel_flag,
        staff=is_staff,
        extra={
            "ad_max_credits": AD_CREDIT_CAP,
            "ad_min_watch_seconds": int(getattr(settings, "AD_MIN_WATCH_SECONDS", 10)),
            "ad_provider": getattr(settings, "AD_PROVIDER", "house"),
        },
    )


@transaction.atomic
def consume_conversion(
    request,
    *,
    tool: str = "",
    units: int = 1,
) -> ConversionLog:
    """Atomically spend one subscription slot or one ad credit.

    Raises :class:`QuotaError` when the visitor has nothing left today. The
    returned log row is used to refund the credit if the conversion itself
    fails (see :func:`refund_conversion`).
    """
    user = getattr(request, "user", None)
    is_auth = bool(user is not None and getattr(user, "is_authenticated", False))
    is_staff = bool(user is not None and getattr(user, "is_staff", False))
    subject = subject_for(request)

    # One tool use = one conversion, no matter how many files it uploads.
    units = 1

    if is_staff:
        return ConversionLog.objects.create(
            subject=subject,
            user=user if is_auth else None,
            tool=tool,
            units=units,
            source=ConversionLog.Source.STAFF,
            ip_hash=hash_value(client_ip(request)),
            user_agent_hash=hash_value(request.META.get("HTTP_USER_AGENT", "")),
        )

    usage = (
        UsageDay.objects.select_for_update()
        .filter(subject=subject, day=timezone.localdate())
        .first()
    )
    if usage is None:
        usage = UsageDay.objects.create(
            subject=subject,
            day=timezone.localdate(),
            user=user if is_auth else None,
        )

    sub = active_subscription(user) if is_auth else None
    source = None
    plan_remaining = max(sub.plan.daily_file_limit - usage.files_used, 0) if sub else 0
    if sub is not None and plan_remaining >= units:
        usage.files_used = F("files_used") + units
        source = ConversionLog.Source.PLAN
    elif usage.ad_credits >= units:
        usage.ad_credits = F("ad_credits") - units
        usage.files_used = F("files_used") + units
        source = ConversionLog.Source.AD

    if source is None:
        raise QuotaError(
            "One tool, one unlock: this conversion needs one credit and none "
            "are available. Watch an ad or choose a plan."
        )

    usage.save(update_fields=["files_used", "ad_credits", "updated_at"])
    return ConversionLog.objects.create(
        subject=subject,
        user=user if is_auth else None,
        tool=tool,
        units=units,
        source=source,
        ip_hash=hash_value(client_ip(request)),
        user_agent_hash=hash_value(request.META.get("HTTP_USER_AGENT", "")),
    )


@transaction.atomic
def refund_conversion(log: ConversionLog) -> None:
    """Return a credit when the conversion failed after it was reserved."""
    if not log or log.source == ConversionLog.Source.STAFF:
        return
    usage = (
        UsageDay.objects.select_for_update()
        .filter(subject=log.subject, day=timezone.localdate())
        .first()
    )
    if usage is None:
        return
    units = max(1, int(log.units or 1))
    if usage.files_used > 0:
        usage.files_used = F("files_used") - min(units, usage.files_used)
    if log.source == ConversionLog.Source.AD:
        usage.ad_credits = F("ad_credits") + units
    usage.save(update_fields=["files_used", "ad_credits", "updated_at"])



# ---------------------------------------------------------------------------
# Admin-managed ad creatives
# ---------------------------------------------------------------------------


def select_ad(slot: str, *, tool_slug: str = "", post=None):
    """Pick the best active creative for a slot.

    Priority wins, then an exact tool/post match beats a global one. Returns
    ``None`` when no admin creative exists so the caller can fall back to the
    configured ad provider (or the house ad).
    """
    now = timezone.now()
    qs = AdPlacement.objects.filter(
        is_active=True,
        slot__in=[slot, AdPlacement.Slot.GLOBAL],
    ).filter(Q(start_at__isnull=True) | Q(start_at__lte=now)).filter(
        Q(end_at__isnull=True) | Q(end_at__gte=now)
    )
    if slot == AdPlacement.Slot.TOOL_PAYWALL and tool_slug:
        qs = qs.filter(post__isnull=True).filter(
            Q(tool_slug="") | Q(tool_slug=tool_slug)
        )
    elif slot == AdPlacement.Slot.BLOG_INLINE:
        qs = qs.filter(tool_slug="").filter(
            Q(post__isnull=True) | (Q(post=post) if post is not None else Q(pk__in=[]))
        )
    else:
        qs = qs.filter(post__isnull=True)
    candidates = list(qs.order_by("-priority", "-updated_at")[:20])
    if not candidates:
        return None
    exact = [
        ad
        for ad in candidates
        if (tool_slug and ad.tool_slug == tool_slug)
        or (post is not None and ad.post_id == getattr(post, "pk", None))
    ]
    return (exact or candidates)[0]


def creative_payload(ad: AdPlacement, request) -> dict:
    """Serialisable creative for the client-side ad player."""
    url = ad.media_url
    if url and request is not None:
        url = request.build_absolute_uri(url)
    return {
        "id": ad.pk,
        "name": ad.name,
        "type": ad.media_type,
        "url": url,
        "html": ad.html_code if ad.media_type in {
            AdPlacement.MediaType.HTML,
            AdPlacement.MediaType.PROVIDER,
        } else "",
        "target": ad.target_url,
        "min_watch_seconds": int(ad.min_watch_seconds or 0),
    }


def _parse_csp_sources(raw: str) -> list[str]:
    sources = []
    for token in re.split(r"[\s,]+", raw or ""):
        token = token.strip()
        if token.startswith(("https://", "http://")):
            sources.append(token.rstrip("/"))
    return sources


def active_csp_sources() -> list[str]:
    """CSP origins required by active admin creatives (cached briefly)."""
    from django.core.cache import cache

    try:
        cached = cache.get("ad:csp-sources")
        if cached is not None:
            return cached
    except Exception:
        pass

    sources: list[str] = []
    try:
        rows = AdPlacement.objects.filter(is_active=True).exclude(csp_sources="").values_list(
            "csp_sources", flat=True
        )
        for row in rows:
            sources.extend(_parse_csp_sources(row))
    except Exception:
        sources = []
    sources.extend(_parse_csp_sources(getattr(settings, "AD_EXTRA_CSP_SOURCES", "")))
    sources = list(dict.fromkeys(sources))
    try:
        cache.set("ad:csp-sources", sources, timeout=120)
    except Exception:
        pass
    return sources


# ---------------------------------------------------------------------------
# Ad unlock flow
# ---------------------------------------------------------------------------


def _recent_challenges(subject: str, horizon_minutes: int = 60) -> int:
    since = timezone.now() - timedelta(minutes=horizon_minutes)
    return AdChallenge.objects.filter(subject=subject, created_at__gte=since).count()


def create_ad_challenge(
    request, *, placement=None, required_seconds: int = 0
) -> AdChallenge:
    subject = subject_for(request)
    hourly_cap = int(getattr(settings, "AD_MAX_CHALLENGES_PER_HOUR", 30))
    if _recent_challenges(subject) >= hourly_cap:
        raise AdError("Too many ad requests. Please try again later.")
    usage = usage_for(request, subject=subject)
    if usage.ad_credits >= AD_CREDIT_CAP:
        raise AdError("You already have enough ad credits for today.")
    user = getattr(request, "user", None)
    return AdChallenge.objects.create(
        subject=subject,
        user=user if user is not None and getattr(user, "is_authenticated", False) else None,
        ip_hash=hash_value(client_ip(request)),
        placement=placement,
        required_seconds=max(0, int(required_seconds or 0)),
    )


@transaction.atomic
def complete_ad_challenge(request, token: str, *, provider_event_id: str = "") -> UsageDay:
    """Grant one ad credit for a valid challenge.

    Both the browser completion call and an optional server-to-server rewarded
    postback land here. The minimum watch time is enforced server-side so a
    forged ``complete`` call cannot be used instantly.
    """
    try:
        challenge = AdChallenge.objects.select_for_update().get(token=token)
    except (AdChallenge.DoesNotExist, ValueError, TypeError, ValidationError) as exc:
        raise AdError("This ad session is invalid.") from exc

    if challenge.subject != subject_for(request) and not provider_event_id:
        raise AdError("This ad session belongs to another visitor.")
    if challenge.status != AdChallenge.Status.PENDING:
        raise AdError("This ad session was already used.")
    if challenge.is_expired:
        challenge.status = AdChallenge.Status.EXPIRED
        challenge.save(update_fields=["status"])
        raise AdError("This ad session expired. Please start again.")

    minimum = int(challenge.required_seconds)
    if minimum == 0 and challenge.placement_id is None:
        # Older challenges predate the per-creative watch time.
        minimum = int(getattr(settings, "AD_MIN_WATCH_SECONDS", 10))
    elapsed = (timezone.now() - challenge.created_at).total_seconds()
    if elapsed < minimum:
        # The countdown is client-visible too; this only blocks scripted calls.
        raise AdError("Keep the ad open for a few more seconds.")

    challenge.status = AdChallenge.Status.COMPLETED
    challenge.completed_at = timezone.now()
    challenge.provider_event_id = provider_event_id[:120]
    challenge.save(update_fields=["status", "completed_at", "provider_event_id"])

    usage = usage_for(request, subject=challenge.subject)
    usage.ad_watched = F("ads_watched") + 1
    usage.ad_credits = F("ad_credits") + 1
    usage.save(update_fields=["ads_watched", "ad_credits", "updated_at"])
    usage.refresh_from_db()
    return usage


def consume_ad_challenge_for_postback(token: str) -> AdChallenge:
    """Mark a challenge consumed (used by rewarded-ad postbacks)."""
    challenge = AdChallenge.objects.get(token=token)
    if challenge.status != AdChallenge.Status.COMPLETED:
        raise AdError("Ad challenge is not completed.")
    challenge.status = AdChallenge.Status.CONSUMED
    challenge.consumes_at = timezone.now()
    challenge.save(update_fields=["status", "consumes_at"])
    return challenge


# ---------------------------------------------------------------------------
# Stripe
# ---------------------------------------------------------------------------


class PaymentError(Exception):
    pass


def payments_enabled() -> bool:
    return bool(getattr(settings, "STRIPE_SECRET_KEY", "")) and getattr(
        settings, "PAYMENTS_MODE", "manual"
    ) == "stripe"


def _stripe_post(path: str, data: list[tuple[str, str]]) -> dict:
    secret = settings.STRIPE_SECRET_KEY
    if not secret:
        raise PaymentError("Payments are not configured yet.")
    try:
        response = requests.post(
            f"https://api.stripe.com/v1/{path}",
            data=data,
            auth=(secret, ""),
            timeout=float(getattr(settings, "STRIPE_TIMEOUT_SECONDS", 20)),
        )
    except requests.RequestException as exc:
        logger.warning("Stripe request failed: %s", exc)
        raise PaymentError("The payment provider is unreachable. Please try again.") from exc
    if response.status_code >= 400:
        logger.warning("Stripe error %s: %s", response.status_code, response.text[:500])
        raise PaymentError("The payment provider rejected the request.")
    return response.json()


def create_checkout_session(request, plan: Plan) -> str:
    """Create a Stripe Checkout session and return its redirect URL.

    One-month plans use a recurring subscription. The three-month pass is a
    single payment that grants 3 months of access (``billing_months=3``), which
    keeps the "$1 for 100 uses/day for 3 months" offer simple for customers.
    """
    if not payments_enabled():
        raise PaymentError("Payments are not configured yet.")
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        raise PaymentError("Please sign in before subscribing.")

    amount = plan.price_cents
    if not amount:
        raise PaymentError("The free plan does not need a checkout.")
    minimum = int(getattr(settings, "STRIPE_MIN_CHARGE_CENTS", 50))
    if amount < minimum:
        raise PaymentError(
            f"Card checkout for this plan is below the ${minimum / 100:.2f} "
            "provider minimum. Choose Plus or contact support for a $0.25 invoice."
        )
    months = max(1, int(plan.billing_months or 1))
    recurring = months == 1
    metadata = {
        "user_id": str(user.pk),
        "plan_code": plan.code,
        "billing_months": str(months),
    }
    success = (
        request.build_absolute_uri(f"/pricing/checkout/success/?plan={plan.code}")
        + "&session_id={CHECKOUT_SESSION_ID}"
    )
    cancel = request.build_absolute_uri("/pricing/")
    data: list[tuple[str, str]] = [
        ("mode", "subscription" if recurring else "payment"),
        ("success_url", success),
        ("cancel_url", cancel),
        ("client_reference_id", f"{user.pk}:{plan.code}"),
        ("line_items[0][quantity]", "1"),
        ("line_items[0][price_data][currency]", "usd"),
        ("line_items[0][price_data][unit_amount]", str(amount)),
        ("line_items[0][price_data][product_data][name]", f"OpenLovePDF {plan.name}"),
        (
            "line_items[0][price_data][product_data][description]",
            f"{plan.daily_file_limit} tool uses per day"
            + (" for 3 months" if months == 3 else ""),
        ),
        ("allow_promotion_codes", "true"),
        ("billing_address_collection", "auto"),
    ]
    if recurring:
        data.append(("line_items[0][price_data][recurring][interval]", "month"))
        data.append(("subscription_data[metadata][user_id]", str(user.pk)))
        data.append(("subscription_data[metadata][plan_code]", plan.code))
        data.append(("subscription_data[metadata][billing_months]", str(months)))
    for key, value in metadata.items():
        data.append((f"metadata[{key}]", value))

    event = _stripe_post("checkout/sessions", data)
    payment = Payment.objects.create(
        user=user,
        plan=plan,
        provider="stripe",
        provider_checkout_id=event.get("id", ""),
        amount_cents=amount,
        currency="USD",
        billing_period=f"{months}m",
        status=Payment.Status.CREATED,
    )
    logger.info("Created checkout %s for user %s plan %s", payment.reference, user.pk, plan.code)
    url = event.get("url")
    if not url:
        raise PaymentError("The payment provider did not return a checkout URL.")
    return url


def verify_stripe_webhook(payload: bytes, signature_header: str) -> dict:
    """Verify a Stripe-Signature header and return the parsed event."""
    secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "")
    if not secret:
        raise PaymentError("Webhook secret is not configured.")
    if not signature_header:
        raise PaymentError("Missing Stripe-Signature header.")
    parts = dict(item.split("=", 1) for item in signature_header.split(",") if "=" in item)
    timestamp = parts.get("t", "")
    expected = parts.get("v1", "")
    if not timestamp or not expected:
        raise PaymentError("Malformed Stripe-Signature header.")
    tolerance = int(getattr(settings, "STRIPE_WEBHOOK_TOLERANCE_SECONDS", 300))
    if abs(time.time() - int(timestamp)) > tolerance:
        raise PaymentError("Webhook timestamp is outside the tolerance window.")
    signed = f"{timestamp}.".encode() + payload
    computed = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed, expected):
        raise PaymentError("Webhook signature verification failed.")
    return json.loads(payload.decode("utf-8"))


def handle_stripe_event(event: dict) -> None:
    """Apply the subscription lifecycle events we care about."""
    event_type = event.get("type", "")
    event_id = str(event.get("id") or "")
    if event_id:
        from django.core.cache import cache

        # Stripe retries; process each event id at most once. A cache outage
        # must not block payments, so fall through if the cache is unavailable.
        try:
            if not cache.add(f"stripe:event:{event_id}", 1, timeout=7 * 24 * 60 * 60):
                logger.info("Duplicate Stripe event ignored: %s", event_id)
                return
        except Exception:
            logger.warning("Stripe event dedupe cache unavailable", exc_info=True)
    data = (event.get("data") or {}).get("object") or {}

    if event_type == "checkout.session.completed":
        metadata = data.get("metadata") or {}
        user_id = metadata.get("user_id") or (data.get("client_reference_id") or ":").split(":")[0]
        plan_code = metadata.get("plan_code")
        if not user_id or not plan_code:
            logger.warning("Stripe checkout without metadata: %s", data.get("id"))
            return
        from django.contrib.auth import get_user_model

        User = get_user_model()
        try:
            user = User.objects.get(pk=user_id)
            plan = Plan.objects.get(code=plan_code)
        except (User.DoesNotExist, Plan.DoesNotExist, ValueError):
            logger.warning("Stripe checkout references missing user/plan: %s", user_id)
            return
        # Idempotency: Stripe retries webhooks. A checkout that is already
        # marked paid must not extend the period again.
        existing = Payment.objects.filter(
            provider_checkout_id=str(data.get("id") or "")
        ).first()
        if existing is not None and existing.status == Payment.Status.PAID:
            logger.info("Duplicate checkout webhook ignored: %s", data.get("id"))
            return

        try:
            months = max(1, int(metadata.get("billing_months") or 1))
        except (TypeError, ValueError):
            months = 1
        activate_subscription(
            user,
            plan,
            provider=Subscription.Provider.STRIPE,
            provider_customer_id=str(data.get("customer") or ""),
            provider_subscription_id=str(data.get("subscription") or ""),
            months=months,
        )
        Payment.objects.filter(provider_checkout_id=data.get("id")).update(
            status=Payment.Status.PAID, paid_at=timezone.now(), raw_event=event
        )
        return

    if event_type in {"customer.subscription.deleted", "customer.subscription.canceled"}:
        subscription_id = str(data.get("id") or "")
        if subscription_id:
            for sub in Subscription.objects.filter(provider_subscription_id=subscription_id):
                cancel_subscription(sub, immediate=True)
        return

    if event_type == "invoice.payment_failed":
        subscription_id = str(data.get("subscription") or "")
        if subscription_id:
            Subscription.objects.filter(provider_subscription_id=subscription_id).update(
                status=Subscription.Status.PAST_DUE
            )
        return


def create_billing_portal_url(request) -> str:
    user = request.user
    sub = active_subscription(user)
    customer_id = sub.provider_customer_id if sub and sub.provider_customer_id else ""
    if not customer_id:
        raise PaymentError("No billing profile is available yet.")
    event = _stripe_post(
        "billing_portal/sessions",
        [("customer", customer_id), ("return_url", request.build_absolute_uri("/account/"))],
    )
    url = event.get("url")
    if not url:
        raise PaymentError("The billing portal is unavailable.")
    return url


def grant_manual_subscription(
    email: str, plan_code: str, months: int | None = None
) -> Subscription:
    """Used by admins / management commands for bank transfers and comps."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    user, _ = User.objects.get_or_create(
        username=email, defaults={"email": email, "is_active": True}
    )
    plan = Plan.objects.get(code=plan_code)
    return activate_subscription(user, plan, provider=Subscription.Provider.MANUAL, months=months)


def random_reference() -> str:
    return secrets.token_hex(16)
