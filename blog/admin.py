from django.contrib import admin, messages
from django.utils import timezone
from parler.admin import TranslatableAdmin

from monetization.models import AdPlacement

from .models import Category, Comment, Post, SocialShare
from .social import PLATFORMS, default_copy


class SocialShareInline(admin.TabularInline):
    model = SocialShare
    extra = 0
    fields = ("platform", "headline", "body", "hashtags", "image", "status", "posted_at")
    readonly_fields = ("posted_at",)


class AdPlacementInline(admin.StackedInline):
    """Post-specific ads managed alongside the article."""

    model = AdPlacement
    fk_name = "post"
    extra = 0
    max_num = 8
    fields = (
        "name", "slot", "media_type", "media_file", "html_code",
        "target_url", "min_watch_seconds", "is_active",
    )


@admin.register(Post)
class PostAdmin(TranslatableAdmin):
    list_display = ("title", "category", "author", "publish", "status", "featured", "toolattachment")
    list_filter = ("status", "featured", "category", "publish", "author")
    search_fields = ("title", "intro", "body")
    raw_id_fields = ("author", "toolattachment")
    date_hierarchy = "publish"
    inlines = [SocialShareInline, AdPlacementInline]
    actions = ("action_publish_now", "action_prepare_shares")

    fieldsets = (
        (None, {"fields": ("title", "slug", "category", "author", "featured")}),
        ("Content", {"fields": ("intro", "keywords", "body", "image")}),
        ("Promotion", {"fields": ("toolattachment",)}),
        ("Publishing", {"fields": ("status", "publish")}),
    )

    @admin.action(description="Publish selected posts now")
    def action_publish_now(self, request, queryset):
        updated = queryset.update(status=Post.Status.PUBLISHED, publish=timezone.now())
        self.message_user(request, f"Published {updated} post(s).", messages.SUCCESS)

    @admin.action(description="Prepare share copy for every network")
    def action_prepare_shares(self, request, queryset):
        created = 0
        for post in queryset:
            for key in PLATFORMS:
                defaults = default_copy(post, key)
                _, was_created = SocialShare.objects.get_or_create(
                    post=post, platform=key, defaults=defaults
                )
                created += int(was_created)
        self.message_user(
            request,
            f"Prepared {created} share draft(s). Edit them inline, then post through "
            "the share composer or your automation webhook.",
            messages.SUCCESS,
        )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "post", "created", "active")
    list_filter = ("active", "created")
    search_fields = ("name", "email", "body")
    actions = ("approve_comments", "hide_comments")

    @admin.action(description="Approve selected comments")
    def approve_comments(self, request, queryset):
        queryset.update(active=True)

    @admin.action(description="Hide selected comments")
    def hide_comments(self, request, queryset):
        queryset.update(active=False)


@admin.register(SocialShare)
class SocialShareAdmin(admin.ModelAdmin):
    list_display = ("post", "platform", "status", "clicks", "posted_at")
    list_filter = ("platform", "status")
    search_fields = ("post__translations__title", "body")
    raw_id_fields = ("post",)
