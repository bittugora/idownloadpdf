from django import forms
from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from . import services
from .models import (
    AdChallenge,
    AdPlacement,
    ConversionLog,
    Payment,
    Plan,
    Subscription,
    UsageDay,
    money,
)


class AdPlacementAdminForm(forms.ModelForm):
    tool_slug = forms.ChoiceField(required=False, label="Tool")

    class Meta:
        model = AdPlacement
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from tools.catalog import TOOLS

        self.fields["tool_slug"].choices = [("", "All tools")] + [
            (tool.slug, f"{tool.label} ({tool.slug})") for tool in TOOLS
        ]
        self.fields["html_code"].widget = forms.Textarea(
            attrs={"rows": 8, "class": "vLargeTextField", "dir": "ltr"}
        )
        self.fields["csp_sources"].widget = forms.Textarea(
            attrs={"rows": 3, "class": "vLargeTextField"}
        )
        self.fields["media_type"].help_text = (
            "Image, video or audio is auto-detected from the uploaded file; "
            "choose HTML/provider only when using the code field."
        )

    def clean(self):
        cleaned = super().clean()
        media_file = cleaned.get("media_file")
        media_type = cleaned.get("media_type")
        if media_file and media_type in {
            AdPlacement.MediaType.IMAGE,
            AdPlacement.MediaType.VIDEO,
            AdPlacement.MediaType.AUDIO,
        }:
            ext = str(media_file.name).rsplit(".", 1)[-1].lower()
            detected = {
                "png": AdPlacement.MediaType.IMAGE,
                "jpg": AdPlacement.MediaType.IMAGE,
                "jpeg": AdPlacement.MediaType.IMAGE,
                "webp": AdPlacement.MediaType.IMAGE,
                "gif": AdPlacement.MediaType.IMAGE,
                "mp4": AdPlacement.MediaType.VIDEO,
                "webm": AdPlacement.MediaType.VIDEO,
                "mov": AdPlacement.MediaType.VIDEO,
                "mp3": AdPlacement.MediaType.AUDIO,
                "wav": AdPlacement.MediaType.AUDIO,
                "ogg": AdPlacement.MediaType.AUDIO,
                "m4a": AdPlacement.MediaType.AUDIO,
            }.get(ext)
            if detected:
                # A video uploaded while the dropdown still said Image used to
                # fail with "Unsupported file type". Follow the actual file.
                cleaned["media_type"] = detected
                self.instance.media_type = detected
        return cleaned


@admin.register(AdPlacement)
class AdPlacementAdmin(admin.ModelAdmin):
    form = AdPlacementAdminForm
    list_display = (
        "name", "status_badge", "slot", "tool_slug", "post", "media_type",
        "priority", "start_at", "end_at",
    )
    list_filter = ("slot", "media_type", "is_active", "tool_slug")
    search_fields = ("name", "tool_slug", "html_code")
    raw_id_fields = ("post",)
    actions = ("action_activate", "action_deactivate")
    fieldsets = (
        (None, {"fields": ("name", "slot", "tool_slug", "post", "is_active", "priority")}),
        ("Creative", {"fields": ("media_type", "media_file", "html_code", "target_url")}),
        ("Delivery", {"fields": ("min_watch_seconds", "start_at", "end_at", "csp_sources")}),
    )
    help_text = (
        "Use the Tool filter for a tool-specific paywall ad, or leave it blank for "
        "all tools. Blog creatives can target one post. Provider/HTML snippets are "
        "trusted staff content; list any extra CSP origins they need."
    )

    @admin.display(description="Status", ordering="is_active")
    def status_badge(self, obj):
        if obj.is_live:
            return format_html('<strong style="color:#047857">{}</strong>', "● Live")
        if not obj.is_active:
            return format_html('<strong style="color:#b91c1c">{}</strong>', "● Inactive")
        return format_html('<strong style="color:#b45309">{}</strong>', "● Scheduled/expired")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not obj.is_active:
            self.message_user(
                request,
                "This ad creative is INACTIVE, so it will never be shown on the "
                "paywall. Tick “Is active” and save again when you are ready.",
                messages.WARNING,
            )

    @admin.action(description="Activate selected creatives")
    def action_activate(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description="Deactivate selected creatives")
    def action_deactivate(self, request, queryset):
        queryset.update(is_active=False)


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = (
        "name", "code", "price_display", "daily_file_limit", "billing_months",
        "is_active", "is_featured", "sort_order",
    )
    list_editable = ("is_active", "is_featured", "sort_order")
    list_filter = ("is_active", "is_featured")
    search_fields = ("name", "code")
    prepopulated_fields = {"code": ("name",)}
    fieldsets = (
        (None, {"fields": ("code", "name", "tagline", "sort_order", "is_active", "is_featured")}),
        ("Pricing", {"fields": ("price_cents", "billing_months", "daily_file_limit")}),
        ("Marketing", {"fields": ("features", "stripe_price_id")}),
    )
    help_text = (
        "daily_file_limit is the number of tool uses per day (one conversion counts "
        "once, however many files it contains). billing_months=3 marks a one-time "
        "three-month pass."
    )


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "provider", "current_period_end", "cancel_at_period_end")
    list_filter = ("status", "provider", "plan")
    search_fields = ("user__username", "user__email", "provider_subscription_id")
    raw_id_fields = ("user",)
    actions = ("action_activate_30_days", "action_cancel_now")

    @admin.action(description="Activate/extend each selected plan for its normal period")
    def action_activate_30_days(self, request, queryset):
        for sub in queryset.select_related("user", "plan"):
            services.activate_subscription(
                sub.user,
                sub.plan,
                provider=Subscription.Provider.MANUAL,
                months=sub.plan.billing_months or 1,
            )
        self.message_user(request, f"Extended {queryset.count()} subscriptions.", messages.SUCCESS)

    @admin.action(description="Cancel immediately")
    def action_cancel_now(self, request, queryset):
        for sub in queryset:
            services.cancel_subscription(sub, immediate=True)
        self.message_user(request, f"Canceled {queryset.count()} subscriptions.", messages.WARNING)


@admin.register(UsageDay)
class UsageDayAdmin(admin.ModelAdmin):
    list_display = ("subject", "day", "files_used", "ad_credits", "ads_watched")
    list_filter = ("day",)
    search_fields = ("subject",)
    date_hierarchy = "day"
    readonly_fields = ("created_at", "updated_at")


@admin.register(AdChallenge)
class AdChallengeAdmin(admin.ModelAdmin):
    list_display = ("token", "subject", "placement", "status", "created_at", "completed_at")
    list_filter = ("status",)
    search_fields = ("subject",)
    readonly_fields = ("token", "created_at", "completed_at", "consumes_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("reference", "user", "plan", "amount_display", "status", "provider", "created_at")
    list_filter = ("status", "provider", "billing_period")
    search_fields = ("reference", "user__email", "provider_checkout_id")
    readonly_fields = (
        "reference",
        "user",
        "plan",
        "provider",
        "provider_checkout_id",
        "provider_payment_id",
        "amount_cents",
        "currency",
        "billing_period",
        "status",
        "created_at",
        "paid_at",
        "raw_event",
    )

    @admin.display(description="Amount")
    def amount_display(self, obj):
        return money(obj.amount_cents)


@admin.register(ConversionLog)
class ConversionLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "tool", "units", "source", "user", "subject")
    list_filter = ("source", "created_at")
    search_fields = ("tool", "subject")
    date_hierarchy = "created_at"
    readonly_fields = [f.name for f in ConversionLog._meta.fields]
