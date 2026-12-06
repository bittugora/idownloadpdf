"""Template tags for admin-managed ad placements."""

from django import template

from monetization.models import AdPlacement
from monetization.services import select_ad

register = template.Library()


@register.inclusion_tag("monetization/includes/ad_creative.html", takes_context=True)
def ad_slot(context, slot: str = AdPlacement.Slot.BLOG_INLINE, post=None):
    """Render the best active creative for a slot, if any."""
    request = context.get("request")
    try:
        ad = select_ad(slot, post=post)
    except Exception:
        ad = None
    return {"ad": ad, "slot": slot, "request": request}
