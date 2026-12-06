"""Template filters/tags for the blog."""

import markdown
from django import template
from django.db.models import Count
from django.utils.safestring import mark_safe

from ..models import Post
from ..sanitize_html import sanitize_html

register = template.Library()

MARKDOWN_EXTENSIONS = ["extra", "sane_lists", "nl2br", "toc"]


@register.simple_tag
def total_posts():
    return Post.published.count()


@register.inclusion_tag("blog/latest_posts.html")
def show_latest_posts(count=5):
    latest_posts = Post.published.order_by("-publish")[:count]
    return {"latest_posts": latest_posts}


@register.simple_tag
def get_most_commented_posts(count=5):
    return (
        Post.published.annotate(total_comments=Count("comments"))
        .order_by("-total_comments")[:count]
    )


@register.filter(name="markdown")
def markdown_format(text):
    """Render editor Markdown/HTML through the sanitiser (never raw |safe)."""
    raw = markdown.markdown(text or "", extensions=MARKDOWN_EXTENSIONS, output_format="html5")
    return mark_safe(sanitize_html(raw))


@register.filter
def reading_time(value, words_per_minute=220):
    words = len(str(value or "").split())
    return max(1, round(words / max(words_per_minute, 1)))
