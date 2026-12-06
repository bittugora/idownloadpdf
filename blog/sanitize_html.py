"""Small, dependency-free HTML sanitiser for editor content.

CKEditor output is rendered with ``|safe``; if an editor account is ever
compromised, that becomes stored XSS. This allow-list sanitiser keeps normal
article markup (headings, lists, tables, images, links, code) and removes
scripts, event handlers, ``javascript:`` URLs and embedded objects.
"""

from __future__ import annotations

from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = {
    "p", "br", "hr", "div", "span", "strong", "b", "em", "i", "u", "s", "del",
    "ins", "mark", "small", "sub", "sup", "blockquote", "pre", "code", "kbd",
    "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "dl", "dt", "dd",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption", "colgroup",
    "col", "a", "img", "figure", "figcaption", "picture", "source", "video",
    "audio", "iframe", "abbr", "address", "time",
}

ALLOWED_ATTRS = {
    "class", "id", "title", "href", "src", "alt", "width", "height", "loading",
    "decoding", "target", "rel", "colspan", "rowspan", "style", "datetime",
    "controls", "allow", "allowfullscreen", "frameborder", "referrerpolicy",
    "srcset", "sizes", "type", "start", "reversed", "value",
}

VOID_TAGS = {"br", "hr", "img", "source", "col"}

# Only embed players from trusted origins.
ALLOWED_IFRAME_HOSTS = {
    "www.youtube.com", "youtube.com", "www.youtube-nocookie.com",
    "player.vimeo.com", "www.dailymotion.com", "open.spotify.com",
}

SAFE_STYLE_PROPERTIES = {
    "text-align", "float", "margin", "margin-left", "margin-right", "padding",
    "width", "height", "max-width", "font-weight", "font-style", "text-decoration",
    "color", "background-color", "border", "border-collapse", "vertical-align",
}


def _safe_url(value: str, *, allow_data_image: bool = False) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    lowered = value.lower()
    if lowered.startswith(("javascript:", "vbscript:", "data:text/html", "data:application")):
        return ""
    if allow_data_image and lowered.startswith("data:image/"):
        return value
    parsed = urlparse(value)
    if parsed.scheme and parsed.scheme not in {"http", "https", "mailto", "tel"}:
        return ""
    return value


def _clean_style(value: str) -> str:
    kept = []
    for declaration in (value or "").split(";"):
        if ":" not in declaration:
            continue
        prop, _, val = declaration.partition(":")
        prop = prop.strip().lower()
        val = val.strip()
        if prop in SAFE_STYLE_PROPERTIES and "expression(" not in val.lower() and "url(" not in val.lower():
            kept.append(f"{prop}: {val}")
    return "; ".join(kept)


class _Sanitizer(HTMLParser):
    def __init__(self, allow_iframes: bool = True):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[str] = []
        self.allow_iframes = allow_iframes
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in {"script", "style", "object", "embed", "form", "input", "button", "link", "meta", "base"}:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag not in ALLOWED_TAGS:
            return
        if tag == "iframe" and not self.allow_iframes:
            return
        clean = []
        for key, value in attrs:
            key = (key or "").lower()
            if key not in ALLOWED_ATTRS or key.startswith("on"):
                continue
            if key in {"href", "src"}:
                value = _safe_url(value or "", allow_data_image=(key == "src" and tag == "img"))
                if not value:
                    continue
            if key == "style":
                value = _clean_style(value or "")
                if not value:
                    continue
            if tag == "iframe" and key == "src":
                host = (urlparse(value).hostname or "").lower()
                if host not in ALLOWED_IFRAME_HOSTS:
                    continue
            clean.append(f'{key}="{escape(str(value), quote=True)}"')
        if tag == "a":
            clean.append('rel="noopener nofollow ugc"')
        attr_text = (" " + " ".join(clean)) if clean else ""
        self.out.append(f"<{tag}{attr_text}>")
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        tag = tag.lower()
        if tag in ALLOWED_TAGS and tag not in VOID_TAGS and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"script", "style", "object", "embed", "form", "input", "button", "link", "meta", "base"}:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag not in ALLOWED_TAGS:
            return
        if tag in self.stack:
            while self.stack:
                open_tag = self.stack.pop()
                self.out.append(f"</{open_tag}>")
                if open_tag == tag:
                    break

    def handle_data(self, data):
        if self._skip_depth:
            return
        self.out.append(escape(data, quote=False))

    def handle_entityref(self, name):
        if not self._skip_depth:
            self.out.append(f"&{name};")

    def handle_charref(self, name):
        if not self._skip_depth:
            self.out.append(f"&#{name};")

    def get_html(self) -> str:
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize_html(html: str, *, allow_iframes: bool = True) -> str:
    if not html:
        return ""
    parser = _Sanitizer(allow_iframes=allow_iframes)
    try:
        parser.feed(html)
        parser.close()
        return parser.get_html()
    except Exception:
        return escape(html)
