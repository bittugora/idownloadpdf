"""URL helpers used by the shared head/footer templates."""

from django import template
from django.templatetags.static import static

register = template.Library()


@register.filter
def absolute_url(value, request=None):
    """Return an absolute URL for a relative path or pass through http(s) URLs."""
    if not value:
        return ""
    value = str(value)
    if value.startswith(("http://", "https://")):
        return value
    if value.startswith("//"):
        return f"https:{value}"
    if request is not None:
        try:
            return request.build_absolute_uri(value)
        except Exception:
            pass
    return value


@register.filter
def static_url(path):
    try:
        return static(path)
    except Exception:
        return path
