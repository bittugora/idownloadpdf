"""Programmatic SEO (pSEO) loader for Zero-Upload Studio landing pages.

Loads the curated baseline catalog from ``studio/content/pseo_pages.json`` and
merges any additional ``*.json`` files placed in ``studio/content/pages/`` so AI
content agents can publish hundreds of targeted landing pages without database
migrations.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CONTENT_DIR = Path(__file__).resolve().parent / "content"
BASELINE_FILE = CONTENT_DIR / "pseo_pages.json"
EXTRA_PAGES_DIR = CONTENT_DIR / "pages"

TOOL_TYPES = {
    "compress": {
        "label": "Exact-KB Compressor",
        "nav_label": "Compress KB",
        "route_name": "studio:compress",
        "accent": "emerald",
        "badge": "KB",
        "summary": "Hit strict portal KB limits (50KB, 100KB, 200KB) 100% locally in your browser.",
    },
    "redact": {
        "label": "KYC & Privacy Redactor",
        "nav_label": "KYC Redactor",
        "route_name": "studio:redact",
        "accent": "cobalt",
        "badge": "KYC",
        "summary": "Auto-mask Aadhaar, PAN, phone & bank details and flatten PDFs with zero uploads.",
    },
    "generator": {
        "label": "Instant Doc Generators",
        "nav_label": "Generators",
        "route_name": "studio:generators",
        "accent": "teal",
        "badge": "DOC",
        "summary": "Generate crisp HRA rent receipts, GST invoices, letters & study sheets as vector PDFs.",
    },
    "bills": {
        "label": "Bill & Statement Studio",
        "nav_label": "Bill Studio",
        "route_name": "studio:bills",
        "accent": "amber",
        "badge": "CSV",
        "summary": "Combine utility bills into A4 grids or extract PDF bank statements into clean CSV/Excel.",
    },
}


@dataclass(frozen=True)
class PseoPage:
    slug: str
    tool_type: str
    title: str
    h1: str
    meta_description: str
    eyebrow: str
    lead: str
    keywords: tuple[str, ...] = field(default_factory=tuple)
    preset: dict[str, Any] = field(default_factory=dict)
    guidelines: tuple[str, ...] = field(default_factory=tuple)
    steps: tuple[str, ...] = field(default_factory=tuple)
    faqs: tuple[dict[str, str], ...] = field(default_factory=tuple)
    badge_text: str = ""
    featured: bool = False

    @property
    def absolute_path(self) -> str:
        return f"/p/{self.slug}/"

    @property
    def tool_meta(self) -> dict[str, str]:
        return TOOL_TYPES.get(self.tool_type, TOOL_TYPES["compress"])


def _normalize_entry(raw: dict[str, Any]) -> PseoPage | None:
    slug = str(raw.get("slug", "")).strip().strip("/")
    tool_type = str(raw.get("tool_type", "")).strip().lower()
    if not slug or tool_type not in TOOL_TYPES:
        return None
    return PseoPage(
        slug=slug,
        tool_type=tool_type,
        title=str(raw.get("title", "")).strip() or slug.replace("-", " ").title(),
        h1=str(raw.get("h1", "")).strip() or str(raw.get("title", "")).strip(),
        meta_description=str(raw.get("meta_description", "")).strip(),
        eyebrow=str(raw.get("eyebrow", "")).strip() or TOOL_TYPES[tool_type]["label"],
        lead=str(raw.get("lead", "")).strip(),
        keywords=tuple(str(k).strip() for k in raw.get("keywords", []) if str(k).strip()),
        preset=dict(raw.get("preset") or {}),
        guidelines=tuple(str(g).strip() for g in raw.get("guidelines", []) if str(g).strip()),
        steps=tuple(str(s).strip() for s in raw.get("steps", []) if str(s).strip()),
        faqs=tuple(
            {"q": str(item.get("q", "")).strip(), "a": str(item.get("a", "")).strip()}
            for item in raw.get("faqs", [])
            if isinstance(item, dict) and item.get("q") and item.get("a")
        ),
        badge_text=str(raw.get("badge_text", "")).strip(),
        featured=bool(raw.get("featured", False)),
    )


@lru_cache(maxsize=1)
def load_pseo_pages() -> tuple[PseoPage, ...]:
    by_slug: dict[str, PseoPage] = {}

    if BASELINE_FILE.exists():
        try:
            payload = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
            items = payload if isinstance(payload, list) else payload.get("pages", [])
            for raw in items:
                if isinstance(raw, dict):
                    page = _normalize_entry(raw)
                    if page:
                        by_slug[page.slug] = page
        except Exception:
            logger.exception("Failed loading baseline pSEO file: %s", BASELINE_FILE)

    if EXTRA_PAGES_DIR.exists():
        for path in sorted(EXTRA_PAGES_DIR.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                items = payload if isinstance(payload, list) else [payload]
                for raw in items:
                    if isinstance(raw, dict):
                        page = _normalize_entry(raw)
                        if page:
                            by_slug[page.slug] = page
            except Exception:
                logger.exception("Failed loading extra pSEO page file: %s", path)

    return tuple(by_slug.values())


def get_pseo_page(slug: str) -> PseoPage | None:
    target = (slug or "").strip().strip("/")
    for page in load_pseo_pages():
        if page.slug == target:
            return page
    return None


def featured_pseo_pages(limit: int = 8) -> list[PseoPage]:
    pages = load_pseo_pages()
    featured = [p for p in pages if p.featured]
    return (featured or list(pages))[:limit]


def related_pseo_pages(current: PseoPage, limit: int = 6) -> list[PseoPage]:
    same = [p for p in load_pseo_pages() if p.tool_type == current.tool_type and p.slug != current.slug]
    other = [p for p in load_pseo_pages() if p.tool_type != current.tool_type and p.featured]
    return (same + other)[:limit]


def pseo_pages_by_type() -> list[tuple[str, dict[str, str], list[PseoPage]]]:
    pages = load_pseo_pages()
    grouped: list[tuple[str, dict[str, str], list[PseoPage]]] = []
    for key, meta in TOOL_TYPES.items():
        items = [p for p in pages if p.tool_type == key]
        if items:
            grouped.append((key, meta, items))
    return grouped
