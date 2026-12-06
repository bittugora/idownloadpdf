from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from django.db import models

from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from taggit.managers import TaggableManager
from ckeditor.fields import RichTextField
from ckeditor_uploader.fields import RichTextUploadingField
from parler.models import TranslatableModel, TranslatedFields, TranslatableManager

from meta.models import ModelMeta
from tools.catalog import tool_for_template
from tools.models import ToolAttachment


class Category(models.Model):
    name = models.CharField(max_length=50, blank=True, null=True, default=None)

    class Meta:
        verbose_name = "category"
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name or "Category"


def validate_comma_separated_words(value):
    words = [word.strip() for word in value.split(",") if word.strip()]
    if not words:
        raise ValidationError("Enter at least one keyword.")


def image_upload_path(instance, filename):
    """Renames uploaded image with the instance's slug."""
    extension = (filename.rsplit(".", 1)[-1] if "." in filename else "jpg").lower()
    return f"blog/images/{instance.slug}.{extension}"


class PublishedManager(TranslatableManager):
    """Manager for published posts only (used by the public site)."""

    def get_queryset(self):
        return super().get_queryset().filter(status=Post.Status.PUBLISHED)


class Post(ModelMeta, TranslatableModel):
    class Status(models.TextChoices):
        DRAFT = "DF", "Draft"
        PUBLISHED = "PB", "Published"

    toolattachment = models.ForeignKey(
        ToolAttachment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text=(
            "Tool promoted by this article. The article links to the tool with a "
            "floating button; the tool page itself is never embedded (avoids "
            "duplicate content and unreadable overlays)."
        ),
    )

    category = models.ForeignKey(
        Category,
        related_name="posts",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    translations = TranslatedFields(
        title=models.CharField(_("title"), max_length=120),
        slug=models.SlugField(_("slug"), max_length=250),
        intro=models.TextField(_("intro"), blank=False, max_length=320),
        keywords=models.TextField(_("keywords")),
        body=RichTextField(_("body"), config_name="awesome_ckeditor"),
    )

    image = models.ImageField(upload_to=image_upload_path, blank=True, null=True)
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blog_posts")
    publish = models.DateTimeField(default=timezone.now)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=2, choices=Status.choices, default=Status.DRAFT)
    featured = models.BooleanField(default=False)

    # ``objects`` must stay unfiltered so the admin can see drafts; the public
    # site uses the filtered ``published`` manager.
    objects = TranslatableManager()
    published = PublishedManager()

    tags = TaggableManager()

    class Meta:
        ordering = ["-publish"]
        indexes = [
            models.Index(fields=["-publish"]),
            models.Index(fields=["status", "-publish"]),
        ]
        verbose_name = "post"
        verbose_name_plural = "posts"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:post_detail", args=[self.slug])

    def save(self, *args, **kwargs):
        if not self.slug and getattr(self, "title", None):
            self.slug = slugify(self.title)[:250]
        super().save(*args, **kwargs)

    # -- tool promotion ---------------------------------------------------
    def get_tool(self):
        """Return the catalogue entry for the attached tool, if any."""
        attachment = self.toolattachment
        if not attachment:
            return None
        tool = tool_for_template(attachment.template_name or "")
        if tool is None and attachment.function_name:
            tool = tool_for_template(attachment.function_name)
        return tool

    def get_tool_url(self):
        from django.urls import NoReverseMatch

        tool = self.get_tool()
        if tool is None:
            return None
        try:
            return reverse(tool.url_name)
        except NoReverseMatch:
            return None

    def get_tool_label(self):
        tool = self.get_tool()
        if tool is not None:
            return tool.label
        if self.toolattachment:
            return self.toolattachment.function_name.replace("_", " ").title()
        return ""

    # -- meta -------------------------------------------------------------
    _metadata = {
        "title": "get_meta_title",
        "description": "get_meta_description",
        "image": "get_meta_image",
        "keywords": "get_meta_keywords",
        "author": "get_meta_author",
        "og:title": "get_meta_title",
        "og:description": "get_meta_description",
        "og:image": "get_meta_image",
        "og:type": "article",
        "og:url": "get_absolute_url",
        "og:site_name": "OpenLovePDF",
        "twitter:card": "summary_large_image",
    }

    def safe_text(self, field: str) -> str:
        lang_code = self.get_current_language()
        try:
            value = self.safe_translation_getter(field, language_code=lang_code)
            if value:
                return value
        except Exception:
            pass
        return ""

    def get_meta_title(self):
        return self.safe_text("title") or None

    def get_meta_description(self):
        return self.safe_text("intro")[:160] or None

    def get_meta_keywords(self):
        keywords = self.safe_text("keywords")
        if not keywords:
            return None
        return ", ".join(
            dict.fromkeys(word.strip() for word in keywords.split(",") if word.strip())
        )

    def get_meta_image(self):
        if self.image:
            return self.image.url
        return None

    def get_meta_author(self):
        if self.author:
            return self.author.get_full_name() or self.author.get_username()
        return None

    _schema = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "name": "get_meta_title",
        "keywords": "get_meta_keywords",
        "description": "get_meta_description",
        "image": "get_meta_image",
        "author": "get_meta_author",
        "url": "get_absolute_url",
    }


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    name = models.CharField(max_length=80)
    email = models.EmailField()
    body = models.TextField(max_length=4000)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["created"]
        indexes = [
            models.Index(fields=["created"]),
        ]

    def __str__(self):
        return f"Comment by {self.name} on {self.post}"


class SocialShare(models.Model):
    """Per-platform, per-post share copy.

    Each network gets its own headline, body, hashtags and (optionally) its own
    image so the share can be adapted instead of blasting identical text
    everywhere. Rows are created by the admin action or on demand by the share
    composer, and can be pushed to an automation webhook (Make/Zapier/Buffer)
    when one is configured.
    """

    class Platform(models.TextChoices):
        FACEBOOK = "facebook", "Facebook"
        X = "x", "X (Twitter)"
        LINKEDIN = "linkedin", "LinkedIn"
        PINTEREST = "pinterest", "Pinterest"
        REDDIT = "reddit", "Reddit"
        TELEGRAM = "telegram", "Telegram"
        WHATSAPP = "whatsapp", "WhatsApp"
        THREADS = "threads", "Threads"
        TUMBLR = "tumblr", "Tumblr"
        MASTODON = "mastodon", "Mastodon"
        BLUESKY = "bluesky", "Bluesky"
        EMAIL = "email", "Email"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        QUEUED = "queued", "Queued"
        POSTED = "posted", "Posted"
        FAILED = "failed", "Failed"

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="social_shares")
    platform = models.CharField(max_length=20, choices=Platform.choices)
    headline = models.CharField(max_length=200, blank=True)
    body = models.TextField(max_length=4000, blank=True)
    hashtags = models.CharField(max_length=300, blank=True)
    image = models.ImageField(upload_to="blog/social/", blank=True, null=True)
    image_alt = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    external_url = models.URLField(blank=True)
    clicks = models.PositiveIntegerField(default=0)
    posted_at = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("platform",)
        constraints = [
            models.UniqueConstraint(fields=["post", "platform"], name="unique_share_per_platform")
        ]
        verbose_name = "social share"
        verbose_name_plural = "social shares"

    def __str__(self):
        return f"{self.post_id} → {self.get_platform_display()}"

    def clean(self):
        super().clean()
        if self.headline and len(self.headline) > 200:
            raise ValidationError({"headline": "Keep headlines under 200 characters."})
