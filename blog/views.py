"""Blog views.

The article page intentionally does **not** render the attached tool template.
Doing that used to inject a whole second page inside the article: unreadable
markup, broken navigation and — worse — near-duplicate content that Google
Search Console reports against the tool URL. The article now links to the tool
with a fixed, high-contrast floating button that opens the tool in a new tab,
which keeps each URL's content distinct and sends engaged readers to the tool.
"""

from __future__ import annotations

import json
import logging

from django.conf import settings
from django.contrib import messages
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Count, F
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.core.files.base import ContentFile
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.vary import vary_on_headers
from taggit.models import Tag

from . import social
from .forms import CommentForm
from .models import Post, SocialShare


def _published_queryset():
    return Post.published.all().prefetch_related("translations", "tags")


@vary_on_headers("Accept-Language")
def post_list(request, tag_slug=None):
    posts = _published_queryset()
    tag = None
    if tag_slug:
        tag = get_object_or_404(Tag, slug=tag_slug)
        posts = posts.filter(tags__in=[tag])

    posts = posts.order_by("-publish")
    paginator = Paginator(posts, 9)
    page_number = request.GET.get("page", 1)
    try:
        page = paginator.page(page_number)
    except PageNotAnInteger:
        page = paginator.page(1)
    except EmptyPage:
        page = paginator.page(paginator.num_pages)

    context = {
        "posts": page,
        "page_obj": page,
        "tag": tag,
        "count": paginator.count,
        "popular_tags": Tag.objects.order_by("name")[:12],
        "page_title": f"Articles tagged “{tag.name}”" if tag else "PDF guides & tutorials",
        "page_description": (
            "Practical guides about PDFs, document conversion, privacy and productivity "
            "from the OpenLovePDF team."
        ),
    }
    return render(request, "blog/post_list.html", context)


@vary_on_headers("Accept-Language")
def post_detail(request, post):
    language_code = getattr(request, "LANGUAGE_CODE", "en")
    article = (
        Post.published.translated(language_code).filter(translations__slug=post).first()
        or Post.published.filter(translations__slug=post).first()
    )
    if article is None:
        raise Http404("Post does not exist")

    meta = article.as_meta()
    meta.url = request.build_absolute_uri(article.get_absolute_url())
    if not article.image:
        # Use the generated branded card as the social/OG image so every post
        # has a unique preview even without an uploaded hero image.
        meta.image = reverse("blog:social_card", args=[article.slug, "facebook"])

    comments = article.comments.filter(active=True)
    post_tags_ids = article.tags.values_list("id", flat=True)
    similar_posts = (
        Post.published.filter(tags__in=post_tags_ids)
        .exclude(pk=article.pk)
        .annotate(same_tags=Count("tags"))
        .order_by("-same_tags", "-publish")[:3]
    )

    tool = article.get_tool()
    tool_url = article.get_tool_url()

    context = {
        "post": article,
        "meta": meta,
        "comments": comments,
        "form": CommentForm(),
        "similar_posts": similar_posts,
        "tool": tool,
        "tool_url": tool_url,
        "tool_label": article.get_tool_label(),
        "share_platforms": social.platform_specs(),
        "share_defaults": {
            key: social.default_copy(article, key) for key in social.PLATFORMS
        },
        "share_page_url": request.build_absolute_uri(
            reverse("blog:post_share", args=[article.slug])
        ),
        "share_image": request.build_absolute_uri(
            reverse("blog:social_card", args=[article.slug, "facebook"])
        ),
        "reading_minutes": max(1, len(article.safe_text("body").split()) // 220),
        "page_title": article.safe_text("title"),
        "post_schema": {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": article.safe_text("title"),
            "description": article.get_meta_description(),
            "image": request.build_absolute_uri(
                reverse("blog:social_card", args=[article.slug, "facebook"])
            ),
            "datePublished": article.publish.isoformat() if article.publish else "",
            "dateModified": article.updated.isoformat() if article.updated else "",
            "author": {"@type": "Person", "name": article.get_meta_author() or "OpenLovePDF"},
            "publisher": {
                "@type": "Organization",
                "name": "OpenLovePDF",
                "logo": {
                    "@type": "ImageObject",
                    "url": request.build_absolute_uri("/static/img/brand/idownloadpdf-512.png"),
                },
            },
            "mainEntityOfPage": {
                "@type": "WebPage",
                "@id": request.build_absolute_uri(article.get_absolute_url()),
            },
            "keywords": article.get_meta_keywords() or "",
        },
    }
    return render(request, "blog/post_detail.html", context)


@require_POST
def post_comment(request, post):
    article = get_object_or_404(
        Post.published, translations__slug=post, status=Post.Status.PUBLISHED
    )
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = article
        comment.save()
        messages.success(request, "Thanks — your comment is published.")
    else:
        messages.error(request, "Please fill in your name, a valid email and a comment.")
    return redirect(article.get_absolute_url() + "#comments")


@require_GET
def post_share(request, post):
    """Share composer: per-platform copy and image, editable before sending."""
    article = get_object_or_404(Post.published, translations__slug=post)
    shares = {share.platform: share for share in article.social_shares.all()}

    data = {}
    for key in social.PLATFORMS:
        share = shares.get(key)
        defaults = social.default_copy(article, key)
        data[key] = {
            "headline": share.headline if share and share.headline else defaults["headline"],
            "body": share.body if share and share.body else defaults["body"],
            "hashtags": share.hashtags if share and share.hashtags else defaults["hashtags"],
            "image_url": request.build_absolute_uri(
                reverse("blog:social_card", args=[article.slug, key])
            ),
        }

    return render(
        request,
        "blog/share.html",
        {
            "post": article,
            "platforms": social.PLATFORMS,
            "platform_specs_json": json.dumps(social.platform_specs()),
            "share_data_json": json.dumps(data),
            "share_data": data,
            "can_save": request.user.is_staff,
            "page_title": f"Share “{article.safe_text('title')}”",
        },
    )


@require_POST
def share_save(request, post):
    """Persist an edited share copy (editors only)."""
    if not request.user.is_staff:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)
    article = get_object_or_404(Post.published, translations__slug=post)
    platform = request.POST.get("platform", "")
    if platform not in social.PLATFORMS:
        return JsonResponse({"ok": False, "error": "unknown platform"}, status=400)
    share = social.ensure_share(article, platform)
    share.headline = (request.POST.get("headline") or "")[:200]
    share.body = (request.POST.get("body") or "")[:4000]
    share.hashtags = (request.POST.get("hashtags") or "")[:300]
    image = request.FILES.get("image")
    if image:
        if image.size > 8 * 1024 * 1024:
            return JsonResponse({"ok": False, "error": "image too large"}, status=400)
        try:
            from PIL import Image, UnidentifiedImageError

            probe = Image.open(image)
            probe.verify()
            if probe.format not in {"PNG", "JPEG", "WEBP"}:
                return JsonResponse({"ok": False, "error": "unsupported image type"}, status=400)
        except (UnidentifiedImageError, OSError, ValueError):
            return JsonResponse({"ok": False, "error": "invalid image"}, status=400)
        finally:
            image.seek(0)
        share.image = image
    share.save()
    return JsonResponse({"ok": True, "image_url": share.image.url if share.image else ""})


@require_GET
def social_card(request, post, platform):
    """Serve a branded PNG sized for the requested network (cached on disk)."""
    if platform not in social.PLATFORMS:
        raise Http404("Unknown platform")
    article = get_object_or_404(Post.published, translations__slug=post)

    from django.core.files.storage import default_storage

    stamp = int(article.updated.timestamp()) if article.updated else 0
    cache_name = f"social/cards/{article.pk}-{platform}-{stamp}.png"
    content = None
    try:
        if default_storage.exists(cache_name):
            with default_storage.open(cache_name, "rb") as handle:
                content = handle.read()
    except Exception:
        content = None
    if content is None:
        content, _name = social.social_card(article, platform)
        try:
            default_storage.save(cache_name, ContentFile(content))
        except Exception:
            logger.debug("Could not cache social card %s", cache_name)

    response = HttpResponse(content, content_type="image/png")
    response["Cache-Control"] = "public, max-age=604800"
    response["Content-Disposition"] = f'inline; filename="{article.slug}-{platform}.png"'
    return response


@require_GET
def share_go(request, post, platform):
    """Count the click, then redirect to the platform's share dialog."""
    if platform not in social.PLATFORMS:
        raise Http404("Unknown platform")
    article = get_object_or_404(Post.published, translations__slug=post)
    text = request.GET.get("text", "")
    image_url = request.GET.get("image", "")
    intent = social.build_intent(article, platform, text, image_url)
    if not intent:
        return HttpResponseBadRequest("Unsupported platform")
    social.ensure_share(article, platform)
    SocialShare.objects.filter(post=article, platform=platform).update(
        clicks=F("clicks") + 1
    )
    return redirect(intent)


@require_POST
def share_webhook(request, post):
    """Send an edited share to the configured automation endpoint (staff)."""
    if not request.user.is_staff:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)
    article = get_object_or_404(Post.published, translations__slug=post)
    platform = request.POST.get("platform", "")
    if platform not in social.PLATFORMS:
        return JsonResponse({"ok": False, "error": "unknown platform"}, status=400)
    text = request.POST.get("body", "")
    image_url = request.POST.get("image_url", "")
    result = social.dispatch_webhook(article, platform, text, image_url)
    if result.get("ok"):
        share = social.ensure_share(article, platform)
        share.status = SocialShare.Status.POSTED
        share.posted_at = timezone.now()
        share.save(update_fields=["status", "posted_at", "updated_at"])
    return JsonResponse(result)
