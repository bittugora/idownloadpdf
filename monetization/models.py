"""Data model for OpenLovePDF plans, subscriptions, ad unlocks and payments.

The monetisation model has two doors and *no* free unlimited door:

* a monthly plan that grants N **tool uses** per day
  (Free = 0 included uses, $0.25 = 30/day, $0.50 = 60/day,
  $0.75 = 90/day, $1 = 100/day for three months),
* or watching **one short sponsored ad per tool use**, regardless of how many
  files that single conversion uploads.

Usage is counted per conversion (one POST/tool run), not per uploaded file.
Every use is recorded in :class:`UsageDay` so quotas survive restarts, multiple
workers and load-balanced deployments. Nothing is stored about the uploaded
documents themselves.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def default_expiry():
    minutes = int(getattr(settings, "AD_CHALLENGE_TTL_MINUTES", 30))
    return timezone.now() + timedelta(minutes=minutes)


def new_reference() -> str:
    """Opaque, unique payment reference (not a card or customer identifier)."""
    return f"olp_{uuid.uuid4().hex[:24]}"


def money(cents: int) -> str:
    """Render integer US cents as a compact price string ($1, $1.99)."""
    value = (cents or 0) / 100
    if value == int(value):
        return f"${int(value)}"
    return f"${value:.2f}"


class Plan(models.Model):
    """A monthly subscription tier."""

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=60)
    tagline = models.CharField(max_length=160, blank=True)
    price_cents = models.PositiveIntegerField(
        default=0, help_text=_("Monthly price in US cents (100 = $1).")
    )
    billing_months = models.PositiveSmallIntegerField(
        default=1,
        help_text=_("1 = monthly subscription, 3 = one-time three-month pass."),
    )
    annual_price_cents = models.PositiveIntegerField(
        default=0,
        help_text=_("Deprecated: retained for older rows. Not shown in the UI."),
    )
    daily_file_limit = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        help_text=_(
            "Tool uses (conversions) allowed per day. One use may contain any "
            "number of uploaded files. 0 means ad-only."
        ),
    )
    features = models.JSONField(
        default=list,
        blank=True,
        help_text=_('JSON list of short feature strings, e.g. ["100 tool uses/day"].'),
    )
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    stripe_price_id = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "price_cents", "code")
        verbose_name = _("plan")
        verbose_name_plural = _("plans")

    def __str__(self) -> str:
        return f"{self.name} ({self.price_display})"

    @property
    def price_display(self) -> str:
        return money(self.price_cents)

    @property
    def price_amount(self) -> str:
        """Plain decimal amount for schema.org/Stripe display."""
        return f"{(self.price_cents or 0) / 100:.2f}"

    @property
    def annual_price_display(self) -> str:
        return money(self.annual_price_cents)

    @property
    def monthly_uses(self) -> int:
        """Approximate monthly allowance used in marketing copy."""
        return int(self.daily_file_limit or 0) * 30

    @property
    def is_paid(self) -> bool:
        return (self.price_cents or 0) > 0

    @property
    def is_free(self) -> bool:
        return (self.price_cents or 0) == 0

    @property
    def period_label(self) -> str:
        return "3 months" if self.billing_months == 3 else "month"

    def clean(self):
        super().clean()
        if self.billing_months not in (1, 3):
            self.billing_months = 1


class Subscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        PAST_DUE = "past_due", _("Past due")
        CANCELED = "canceled", _("Canceled")
        EXPIRED = "expired", _("Expired")

    class Provider(models.TextChoices):
        STRIPE = "stripe", _("Stripe")
        MANUAL = "manual", _("Manual / offline")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions"
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    provider = models.CharField(max_length=12, choices=Provider.choices, default=Provider.MANUAL)
    provider_customer_id = models.CharField(max_length=120, blank=True)
    provider_subscription_id = models.CharField(max_length=120, blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    current_period_start = models.DateTimeField(default=timezone.now)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = _("subscription")
        verbose_name_plural = _("subscriptions")
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status__in=["active", "past_due"]),
                name="one_live_subscription_per_user",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} -> {self.plan} ({self.status})"

    def save(self, *args, **kwargs):
        # Activation always supplies an explicit period end. A null value is
        # meaningful for the free plan: it never expires.
        super().save(*args, **kwargs)

    @property
    def is_live(self) -> bool:
        if self.status not in {self.Status.ACTIVE, self.Status.PAST_DUE}:
            return False
        if self.current_period_end and self.current_period_end < timezone.now():
            return False
        return True


def add_months(value, months: int):
    """Add calendar months without pulling in dateutil at import time."""
    try:
        from dateutil.relativedelta import relativedelta

        return value + relativedelta(months=months)
    except Exception:  # pragma: no cover - dateutil is a hard dependency normally
        return value + timedelta(days=30 * months)


class UsageDay(models.Model):
    """Per-day counter for plan quota and ad credits.

    ``subject`` is either ``u:<user id>`` for signed-in users or
    ``s:<sha256 session key>`` for anonymous visitors. This keeps the table
    small, index-friendly and free of raw session identifiers.
    """

    subject = models.CharField(max_length=80)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="usage_days",
    )
    day = models.DateField(default=timezone.localdate)
    files_used = models.PositiveIntegerField(default=0)
    ads_watched = models.PositiveIntegerField(default=0)
    ad_credits = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-day",)
        verbose_name = _("daily usage")
        verbose_name_plural = _("daily usage")
        constraints = [
            models.UniqueConstraint(fields=["subject", "day"], name="unique_subject_day_usage")
        ]
        indexes = [models.Index(fields=["day"])]

    def __str__(self) -> str:
        return f"{self.subject} {self.day}: {self.files_used} files"


class AdPlacement(models.Model):
    """An admin-managed ad creative for tools, posts or every page.

    Advertisers/providers can be configured without a code deploy: upload an
    image/video/audio file, paste HTML, or paste a provider's script snippet.
    ``csp_sources`` lets the security middleware allow the provider's domains
    automatically. Provider snippets are staff-authored content and are treated
    as trusted markup.
    """

    class Slot(models.TextChoices):
        TOOL_PAYWALL = "tool_paywall", _("Tool paywall (before a conversion)")
        BLOG_INLINE = "blog_inline", _("Inside blog posts")
        GLOBAL = "global", _("Everywhere")

    class MediaType(models.TextChoices):
        IMAGE = "image", _("Image")
        VIDEO = "video", _("Video")
        AUDIO = "audio", _("Audio")
        HTML = "html", _("HTML snippet")
        PROVIDER = "provider", _("Ad provider script")

    name = models.CharField(max_length=120)
    slot = models.CharField(max_length=20, choices=Slot.choices, default=Slot.TOOL_PAYWALL)
    tool_slug = models.CharField(
        max_length=80,
        blank=True,
        help_text=_("Catalog slug (e.g. merge_pdf). Blank = all tools."),
    )
    post = models.ForeignKey(
        "blog.Post",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="ads",
        help_text=_("Optional: show this creative only on one blog post."),
    )
    media_type = models.CharField(max_length=10, choices=MediaType.choices, default=MediaType.IMAGE)
    media_file = models.FileField(
        upload_to="ads/%Y/%m/",
        blank=True,
        help_text=_("Image, video (MP4/WebM) or audio (MP3/WAV/OGG) creative."),
    )
    html_code = models.TextField(
        blank=True,
        help_text=_("HTML or provider script code. Rendered only for staff-authored ads."),
    )
    target_url = models.URLField(blank=True, help_text=_("Optional click-through URL."))
    csp_sources = models.TextField(
        blank=True,
        help_text=_(
            "Optional space-separated CSP origins this creative needs, e.g. "
            "https://ads.example.com https://cdn.example.com"
        ),
    )
    min_watch_seconds = models.PositiveSmallIntegerField(
        default=10, help_text=_("Seconds the visitor must keep the ad open.")
    )
    priority = models.SmallIntegerField(default=0, help_text=_("Higher wins."))
    is_active = models.BooleanField(default=True)
    start_at = models.DateTimeField(null=True, blank=True)
    end_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-priority", "-updated_at")
        verbose_name = _("ad creative")
        verbose_name_plural = _("ad creatives")

    def __str__(self) -> str:
        return f"{self.name} ({self.get_slot_display()})"

    @property
    def is_live(self) -> bool:
        now = timezone.now()
        if not self.is_active:
            return False
        if self.start_at and self.start_at > now:
            return False
        if self.end_at and self.end_at < now:
            return False
        return True

    @property
    def media_url(self) -> str:
        try:
            return self.media_file.url if self.media_file else ""
        except ValueError:
            return ""

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from django.core.cache import cache

        try:
            cache.delete("ad:csp-sources")
        except Exception:
            pass

    def delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        from django.core.cache import cache

        try:
            cache.delete("ad:csp-sources")
        except Exception:
            pass

    def clean(self):
        super().clean()
        if self.media_type in {self.MediaType.IMAGE, self.MediaType.VIDEO, self.MediaType.AUDIO}:
            if not self.media_file:
                raise ValidationError({"media_file": _("Upload a media file for this ad type.")})
            extension = str(self.media_file.name).rsplit(".", 1)[-1].lower()
            detected = {
                "png": self.MediaType.IMAGE,
                "jpg": self.MediaType.IMAGE,
                "jpeg": self.MediaType.IMAGE,
                "webp": self.MediaType.IMAGE,
                "gif": self.MediaType.IMAGE,
                "mp4": self.MediaType.VIDEO,
                "webm": self.MediaType.VIDEO,
                "mov": self.MediaType.VIDEO,
                "mp3": self.MediaType.AUDIO,
                "wav": self.MediaType.AUDIO,
                "ogg": self.MediaType.AUDIO,
                "m4a": self.MediaType.AUDIO,
            }.get(extension)
            if detected:
                # Follow the actual file even if the form dropdown still says
                # Image (common when a video is selected after an earlier try).
                self.media_type = detected
            allowed = {
                self.MediaType.IMAGE: {"png", "jpg", "jpeg", "webp", "gif"},
                self.MediaType.VIDEO: {"mp4", "webm", "mov"},
                self.MediaType.AUDIO: {"mp3", "wav", "ogg", "m4a"},
            }[self.media_type]
            if extension not in allowed:
                raise ValidationError(
                    {"media_file": _(f"Unsupported file type .{extension} for this ad.")}
                )
        if self.media_type in {self.MediaType.HTML, self.MediaType.PROVIDER}:
            if self.media_file:
                raise ValidationError(
                    {"media_file": _("HTML/provider creatives use the code field, not a file.")}
                )
            if not self.html_code:
                raise ValidationError({"html_code": _("Paste the HTML or provider code.")})
        if self.tool_slug:
            from tools.catalog import TOOLS_BY_SLUG

            if self.tool_slug not in TOOLS_BY_SLUG:
                raise ValidationError({"tool_slug": _("Unknown catalog tool slug.")})


class AdChallenge(models.Model):
    """Short-lived, single-use proof that an ad slot was shown.

    Created when the player requests an ad and completed by the browser (or by
    a server-to-server rewarded postback). Completion is only accepted after
    ``AD_MIN_WATCH_SECONDS`` have elapsed and is capped per day so the flow
    cannot be scripted into unlimited free conversions.
    """

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        COMPLETED = "completed", _("Completed")
        CONSUMED = "consumed", _("Consumed")
        EXPIRED = "expired", _("Expired")

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    subject = models.CharField(max_length=80)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    ip_hash = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    consumes_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(default=default_expiry)
    provider_event_id = models.CharField(max_length=120, blank=True)
    placement = models.ForeignKey(
        AdPlacement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="challenges",
    )
    required_seconds = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["subject", "status"])]

    def __str__(self) -> str:
        return f"ad {self.token} {self.status}"

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at


class Payment(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", _("Created")
        PAID = "paid", _("Paid")
        FAILED = "failed", _("Failed")
        REFUNDED = "refunded", _("Refunded")

    reference = models.CharField(max_length=64, unique=True, default=new_reference)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=20, default="stripe")
    provider_checkout_id = models.CharField(max_length=190, blank=True, db_index=True)
    provider_payment_id = models.CharField(max_length=190, blank=True)
    amount_cents = models.PositiveIntegerField(default=0)
    currency = models.CharField(max_length=3, default="USD")
    billing_period = models.CharField(max_length=10, default="month")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CREATED)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    raw_event = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = _("payment")
        verbose_name_plural = _("payments")

    def __str__(self) -> str:
        return f"{self.reference} {self.status} {money(self.amount_cents)}"

    @property
    def amount_display(self) -> str:
        return money(self.amount_cents)


class ConversionLog(models.Model):
    """Lightweight, privacy-preserving conversion audit trail.

    No file names, content or user-identifying data beyond a soft subject are
    kept. Used for abuse detection and revenue reporting (ads vs. paid).
    """

    class Source(models.TextChoices):
        PLAN = "plan", _("Subscription quota")
        AD = "ad", _("Ad unlock")
        STAFF = "staff", _("Staff bypass")

    subject = models.CharField(max_length=80, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    tool = models.CharField(max_length=80, blank=True)
    units = models.PositiveIntegerField(default=1)
    source = models.CharField(max_length=10, choices=Source.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    ip_hash = models.CharField(max_length=64, blank=True)
    user_agent_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["created_at"]), models.Index(fields=["source"])]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.tool} {self.source}"
