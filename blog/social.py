"""Social sharing: platform rules, share-intent URLs, card images and webhooks.

Publishing is intentionally two-step. OpenLovePDF prepares platform-specific
copy and a correctly sized card image, the editor tweaks the text/image for that
network, and then either:

* opens the network's own share dialog (works with no API keys), or
* is sent to an automation endpoint (``SOCIAL_WEBHOOK_URL``, e.g. Make,
  Zapier or Buffer) for fully automated posting.
"""

from __future__ import annotations

import io
import logging
import textwrap
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus, urlencode

import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.urls import reverse

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Platform:
    key: str
    label: str
    color: str
    char_limit: int
    image_size: tuple[int, int]
    tip: str
    supports_text: bool = True
    intent: str = ""

    @property
    def slug(self) -> str:
        return self.key


PLATFORMS: dict[str, Platform] = {
    "facebook": Platform(
        "facebook", "Facebook", "#1877F2", 63206, (1200, 630),
        "Friendly, story-first copy. First two lines show before “See more”.",
    ),
    "x": Platform(
        "x", "X (Twitter)", "#0F172A", 280, (1200, 675),
        "Short and punchy: one idea, one benefit, 1–2 hashtags.",
    ),
    "linkedin": Platform(
        "linkedin", "LinkedIn", "#0A66C2", 3000, (1200, 627),
        "Lead with a professional pain point and a concrete outcome.",
    ),
    "pinterest": Platform(
        "pinterest", "Pinterest", "#E60023", 500, (1000, 1500),
        "Vertical image, keyword-rich description — great for how-to content.",
    ),
    "reddit": Platform(
        "reddit", "Reddit", "#FF4500", 300, (1200, 630),
        "Title only. Be genuinely useful; avoid marketing tone.",
    ),
    "telegram": Platform(
        "telegram", "Telegram", "#229ED9", 4096, (1200, 630),
        "Channels like a clear hook plus the link.",
    ),
    "whatsapp": Platform(
        "whatsapp", "WhatsApp", "#25D366", 1000, (1200, 630),
        "Conversational and short; one link.",
    ),
    "threads": Platform(
        "threads", "Threads", "#000000", 500, (1080, 1350),
        "Casual, personal, question-led.",
    ),
    "tumblr": Platform(
        "tumblr", "Tumblr", "#35465C", 4096, (1200, 630),
        "Give context and let the visual do the work.",
    ),
    "mastodon": Platform(
        "mastodon", "Mastodon", "#6364FF", 500, (1200, 675),
        "Add alt text and relevant hashtags (CamelCase for accessibility).",
    ),
    "bluesky": Platform(
        "bluesky", "Bluesky", "#0085FF", 300, (1200, 675),
        "Conversational and concise; link previews come from OpenGraph tags.",
    ),
    "email": Platform(
        "email", "Email", "#64748B", 4000, (1200, 630),
        "Subject line sells the click; body should be skimmable.",
    ),
}


def platform_specs() -> dict[str, dict]:
    """Serialisable platform metadata for templates and JavaScript."""
    return {
        key: {
            "label": p.label,
            "color": p.color,
            "char_limit": p.char_limit,
            "image_size": list(p.image_size),
            "tip": p.tip,
        }
        for key, p in PLATFORMS.items()
    }


def share_url(post) -> str:
    site = getattr(settings, "SEO_SITE_DOMAIN", "idownloadpdf.com")
    scheme = getattr(settings, "SEO_SITE_PROTOCOL", "https")
    return f"{scheme}://{site}{post.get_absolute_url()}"


def absolute_media(url: str) -> str:
    if not url:
        return ""
    if url.startswith("http://") or url.startswith("https://"):
        return url
    site = getattr(settings, "SEO_SITE_DOMAIN", "idownloadpdf.com")
    scheme = getattr(settings, "SEO_SITE_PROTOCOL", "https")
    return f"{scheme}://{site}{url}"


def default_copy(post, platform_key: str) -> dict[str, str]:
    """Compose sensible, editable defaults for a platform."""
    platform = PLATFORMS.get(platform_key)
    title = post.safe_text("title") or (post.title if hasattr(post, "title") else "")
    intro = post.safe_text("intro")
    keywords = post.safe_text("keywords")
    url = share_url(post)

    tags = []
    for tag in (keywords or "").split(","):
        cleaned = "".join(ch for ch in tag.strip() if ch.isalnum() or ch in "-_")
        if cleaned:
            tags.append(cleaned)
    tags = tags[:3]
    hashtags = " ".join(f"#{tag}" for tag in tags)

    if platform_key == "x":
        body = f"{title}\n\n{intro[:140]}".strip()
        body = body[:240]
        body = f"{body}\n\n{url}"
        headline = title[:100]
    elif platform_key == "linkedin":
        body = (
            f"{title}\n\n{intro}\n\nWhat used to take an app and a subscription now takes "
            f"one free browser tab. Try it: {url}"
        )
        headline = title
    elif platform_key == "reddit":
        body = url
        headline = title[:300]
    elif platform_key == "pinterest":
        body = f"{intro}\n\n{hashtags}".strip()
        headline = title[:100]
    elif platform_key == "email":
        body = f"{intro}\n\nRead the full guide: {url}\n\n— The OpenLovePDF team"
        headline = title
    else:
        body = f"{title}\n\n{intro}\n\n{url}"
        headline = title

    return {
        "headline": headline,
        "body": body[: platform.char_limit if platform else 5000],
        "hashtags": hashtags,
    }


def build_intent(post, platform_key: str, text: str, image_url: str = "") -> str:
    """Return a share-dialog URL for the platform (empty when unsupported)."""
    url = share_url(post)
    text = (text or "").strip()
    p = platform_key
    if p == "facebook":
        return "https://www.facebook.com/sharer/sharer.php?" + urlencode({"u": url, "quote": text})
    if p == "x":
        params = {"url": url}
        if text:
            params["text"] = text[:280]
        return "https://twitter.com/intent/tweet?" + urlencode(params)
    if p == "linkedin":
        return "https://www.linkedin.com/sharing/share-offsite/?" + urlencode({"url": url})
    if p == "pinterest":
        return "https://pinterest.com/pin/create/button/?" + urlencode(
            {"url": url, "media": image_url or absolute_media(post.get_meta_image() or ""), "description": text[:500]}
        )
    if p == "reddit":
        return "https://www.reddit.com/submit?" + urlencode({"url": url, "title": text[:300]})
    if p == "telegram":
        return "https://t.me/share/url?" + urlencode({"url": url, "text": text[:4096]})
    if p == "whatsapp":
        return "https://wa.me/?" + urlencode({"text": f"{text}\n{url}"[:1000]})
    if p == "threads":
        return "https://threads.net/intent/post?" + urlencode({"text": f"{text}\n{url}"[:500]})
    if p == "tumblr":
        return "https://www.tumblr.com/widgets/share/tool?" + urlencode(
            {"canonicalUrl": url, "caption": text, "posttype": "link"}
        )
    if p == "mastodon":
        instance = getattr(settings, "MASTODON_INSTANCE", "https://mastodon.social")
        return f"{instance.rstrip('/')}/share?" + urlencode({"text": f"{text}\n{url}"[:500]})
    if p == "bluesky":
        return "https://bsky.app/intent/compose?" + urlencode({"text": f"{text}\n{url}"[:300]})
    if p == "email":
        subject = (post.safe_text("title") or "OpenLovePDF")[:150]
        return "mailto:?" + urlencode({"subject": subject, "body": text})
    return ""


def social_card(post, platform_key: str) -> tuple[bytes, str]:
    """Render a branded PNG card sized for the platform.

    Cards are deterministic from the post title, so they can be regenerated at
    any time and cached on disk.
    """
    from PIL import Image, ImageDraw, ImageFont

    platform = PLATFORMS.get(platform_key) or PLATFORMS["facebook"]
    width, height = platform.image_size
    scale = 1
    W, H = width * scale, height * scale

    brand_rose = (244, 63, 94)
    brand_violet = (124, 58, 237)
    # Build the gradient small and upscale it: visually identical, far cheaper
    # than a per-pixel Python loop on a 1200x630 canvas.
    small = Image.new("RGB", (64, 64))
    small_px = small.load()
    for y in range(64):
        for x in range(64):
            t = (x / 64) * 0.55 + (y / 64) * 0.45
            small_px[x, y] = (
                int(brand_rose[0] + (brand_violet[0] - brand_rose[0]) * t),
                int(brand_rose[1] + (brand_violet[1] - brand_rose[1]) * t),
                int(brand_rose[2] + (brand_violet[2] - brand_rose[2]) * t),
            )
    image = small.resize((W, H), Image.BICUBIC)

    draw = ImageDraw.Draw(image, "RGBA")
    # Decorative circles
    draw.ellipse([-W * 0.25, -H * 0.45, W * 0.55, H * 0.55], fill=(255, 255, 255, 26))
    draw.ellipse([W * 0.72, H * 0.55, W * 1.3, H * 1.4], fill=(255, 255, 255, 18))

    def font(size: int, bold: bool = True):
        candidates = (
            "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"
            if bold
            else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        )
        for path in candidates:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
        return ImageFont.load_default()

    pad = int(W * 0.075)
    # Brand row (pill sized to the measured text so it never clips)
    logo_size = int(H * 0.055)
    brand_font = font(int(logo_size * 0.52))
    brand_text = "OpenLovePDF"
    text_width = draw.textlength(brand_text, font=brand_font)
    pill_width = int(text_width + logo_size * 1.25)
    draw.rounded_rectangle(
        [pad, pad, pad + pill_width, pad + logo_size],
        radius=int(logo_size / 2),
        fill=(255, 255, 255, 238),
    )
    draw.text(
        (pad + logo_size * 0.62, pad + logo_size * 0.22),
        brand_text,
        font=brand_font,
        fill=(159, 18, 57, 255),
    )

    title = post.safe_text("title") or "OpenLovePDF"
    intro = post.safe_text("intro")

    # Title
    title_size = int(H * (0.095 if len(title) < 70 else 0.075))
    title_font = font(title_size)
    max_chars = max(18, int(W / (title_size * 0.56)))
    lines = []
    for paragraph in textwrap.wrap(title, width=max_chars):
        lines.append(paragraph)
    lines = lines[:4]
    y = int(H * 0.24)
    for line in lines:
        draw.text((pad, y), line, font=title_font, fill=(255, 255, 255, 255))
        y += int(title_size * 1.18)

    # Intro
    if intro:
        intro_font = font(int(H * 0.042), bold=False)
        max_chars2 = max(30, int(W / (H * 0.042 * 0.52)))
        body_lines = textwrap.wrap(intro, width=max_chars2)[:3]
        y += int(H * 0.02)
        for line in body_lines:
            draw.text((pad, y), line, font=intro_font, fill=(255, 236, 240, 235))
            y += int(H * 0.058)

    # Footer domain
    site = getattr(settings, "SEO_SITE_DOMAIN", "idownloadpdf.com")
    footer = font(int(H * 0.038))
    draw.text(
        (pad, H - pad - int(H * 0.038)),
        site,
        font=footer,
        fill=(255, 255, 255, 225),
    )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    filename = f"social/{getattr(post, 'pk', 'post')}-{platform_key}.png"
    return buffer.getvalue(), filename


def card_url(post, platform_key: str) -> str:
    try:
        return reverse("blog:social_card", args=[post.slug, platform_key])
    except Exception:
        return ""


def dispatch_webhook(post, platform_key: str, text: str, image_url: str = "") -> dict:
    """Send a share payload to the configured automation endpoint.

    This is what makes "publish once, post everywhere" possible without
    embedding every network's OAuth flow. The endpoint receives a signed JSON
    body and is responsible for calling the network APIs.
    """
    endpoint = getattr(settings, "SOCIAL_WEBHOOK_URL", "")
    if not endpoint:
        return {"ok": False, "reason": "not_configured"}
    payload = {
        "platform": platform_key,
        "url": share_url(post),
        "title": post.safe_text("title"),
        "text": text,
        "image_url": image_url,
        "hashtags": "",
    }
    headers = {"Content-Type": "application/json"}
    secret = getattr(settings, "SOCIAL_WEBHOOK_SECRET", "")
    if secret:
        headers["X-OpenLovePDF-Secret"] = secret
    try:
        response = requests.post(
            endpoint, json=payload, headers=headers, timeout=15
        )
        return {"ok": response.ok, "status": response.status_code}
    except requests.RequestException as exc:
        logger.warning("Social webhook failed: %s", exc)
        return {"ok": False, "reason": "network_error"}


def ensure_share(post, platform_key: str) -> "object":
    """Get or create the editable share record for a platform."""
    from .models import SocialShare

    platform_key = platform_key if platform_key in PLATFORMS else "facebook"
    share, _ = SocialShare.objects.get_or_create(
        post=post,
        platform=platform_key,
        defaults=default_copy(post, platform_key),
    )
    if not share.body:
        for key, value in default_copy(post, platform_key).items():
            setattr(share, key, value)
        share.save()
    return share


def save_card_to_storage(post, platform_key: str) -> str:
    """Persist a generated card in MEDIA and return its public URL."""
    content, name = social_card(post, platform_key)
    from django.core.files.storage import default_storage

    if default_storage.exists(name):
        default_storage.delete(name)
    saved = default_storage.save(name, ContentFile(content))
    return default_storage.url(saved)
