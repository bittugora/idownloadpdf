"""Views for the Zero-Upload Client-Side Document & Form Studio."""

from __future__ import annotations

import json

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from meta.views import Meta

from .pseo import (
    TOOL_TYPES,
    featured_pseo_pages,
    get_pseo_page,
    load_pseo_pages,
    pseo_pages_by_type,
    related_pseo_pages,
)


def _meta(title: str, description: str, keywords=None) -> Meta:
    return Meta(
        title=title,
        description=description,
        keywords=keywords
        or [
            "idownloadpdf",
            "client-side pdf tools",
            "compress pdf under 100kb",
            "redact aadhaar pdf",
            "hra rent receipt pdf",
            "zero upload pdf",
        ],
        og_title=title,
        og_description=description,
        image=getattr(settings, "META_DEFAULT_IMAGE", "/static/img/brand/idownloadpdf-og.png"),
    )


def _software_schema(name: str, description: str, url: str) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": name,
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web Browser (100% Client-Side)",
        "offers": {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "USD",
        },
        "description": description,
        "url": url,
    }
    return json.dumps(data)


def _faq_schema(faqs) -> str:
    if not faqs:
        return ""
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
            }
            for item in faqs
        ],
    }
    return json.dumps(data)


def compress_studio(request):
    target_kb = request.GET.get("kb", "100")
    try:
        target_kb_int = max(20, min(5000, int(target_kb)))
    except (TypeError, ValueError):
        target_kb_int = 100

    title = "Exact-KB PDF Compressor — Compress PDF to 50KB, 100KB, 200KB Locally | iDownloadPDF"
    description = (
        "Compress any PDF under an exact KB limit (50KB, 100KB, 150KB, 200KB, 500KB) for SSC, "
        "Passport, EPFO, Visa and university portals — 100% locally in your browser with zero uploads."
    )
    presets = [p for p in load_pseo_pages() if p.tool_type == "compress"]
    context = {
        "meta": _meta(title, description),
        "active_nav": "compress",
        "default_target_kb": target_kb_int,
        "portal_presets": presets,
        "software_schema": _software_schema(
            "iDownloadPDF Exact-KB PDF Compressor",
            description,
            "https://idownloadpdf.com/studio/compress/",
        ),
    }
    return render(request, "studio/compress.html", context)


def redact_studio(request):
    default_mode = request.GET.get("mode", "aadhaar")
    title = "Privacy & KYC PDF Redactor — Mask Aadhaar, PAN & Bank Details Offline | iDownloadPDF"
    description = (
        "Auto-detect and permanently blackout Aadhaar numbers, PAN cards, phone numbers, emails "
        "and bank account numbers in PDFs inside your browser. Flattens pages so hidden text cannot be copied."
    )
    presets = [p for p in load_pseo_pages() if p.tool_type == "redact"]
    context = {
        "meta": _meta(title, description),
        "active_nav": "redact",
        "default_mode": default_mode,
        "portal_presets": presets,
        "software_schema": _software_schema(
            "iDownloadPDF Privacy & KYC Redactor",
            description,
            "https://idownloadpdf.com/studio/redact/",
        ),
    }
    return render(request, "studio/redact.html", context)


def generators_studio(request):
    template_key = request.GET.get("template", "hra")
    if template_key not in {"hra", "invoice", "resignation", "leave", "revision"}:
        template_key = "hra"
    title = "Instant Document PDF Generators — Rent Receipt, Invoice, Resignation & Study Sheets | iDownloadPDF"
    description = (
        "Fill a quick form and instantly download crisp vector PDFs for HRA rent receipts, "
        "freelance GST invoices, resignation letters, leave applications and 1-page exam revision sheets."
    )
    presets = [p for p in load_pseo_pages() if p.tool_type == "generator"]
    context = {
        "meta": _meta(title, description),
        "active_nav": "generators",
        "default_template": template_key,
        "portal_presets": presets,
        "software_schema": _software_schema(
            "iDownloadPDF Instant Document Generators",
            description,
            "https://idownloadpdf.com/studio/generators/",
        ),
    }
    return render(request, "studio/generators.html", context)


def bills_studio(request):
    default_tab = request.GET.get("tab", "grid")
    if default_tab not in {"grid", "extract"}:
        default_tab = "grid"
    title = "Bill Merger & Bank Statement CSV Extractor — 100% Browser-Side | iDownloadPDF"
    description = (
        "Combine utility bills and receipt photos into clean A4 PDF grids or extract tabular rows "
        "from PDF bank statements and invoices into Excel/CSV — processed privately on your device."
    )
    presets = [p for p in load_pseo_pages() if p.tool_type == "bills"]
    context = {
        "meta": _meta(title, description),
        "active_nav": "bills",
        "default_tab": default_tab,
        "portal_presets": presets,
        "software_schema": _software_schema(
            "iDownloadPDF Bill & Statement Studio",
            description,
            "https://idownloadpdf.com/studio/bills/",
        ),
    }
    return render(request, "studio/bills.html", context)


def guides_directory(request):
    title = "Portal Guides & Programmatic PDF Presets — iDownloadPDF"
    description = (
        "Browse ready-to-use browser PDF workflows for SSC, UPSC, Passport, EPFO, KYC redaction, "
        "HRA rent receipts, GST invoices and bank statement extraction."
    )
    all_pages = load_pseo_pages()
    context = {
        "meta": _meta(title, description),
        "active_nav": "guides",
        "pseo_groups": pseo_pages_by_type(),
        "pseo_count": len(all_pages),
        "featured_presets": featured_pseo_pages(8),
    }
    return render(request, "studio/guides.html", context)


def ai_roadmap(request):
    title = "Phase 2: AI OCR & Smart Document Studio Roadmap — iDownloadPDF"
    description = (
        "Our v1 runs 100% client-side with zero uploads. Explore upcoming Phase 2 AI Document Studio "
        "features: smart bank statement-to-Excel OCR and messy lecture notes to revision PDFs."
    )
    context = {
        "meta": _meta(title, description),
        "active_nav": "guides",
    }
    return render(request, "studio/ai_roadmap.html", context)


def pseo_detail(request, slug: str):
    page = get_pseo_page(slug)
    if page is None:
        raise Http404("Preset page not found")

    canonical = f"https://idownloadpdf.com/p/{page.slug}/"
    preset = page.preset or {}
    context = {
        "meta": _meta(page.title, page.meta_description, list(page.keywords) or None),
        "page": page,
        "tool_meta": TOOL_TYPES[page.tool_type],
        "active_nav": page.tool_type if page.tool_type != "generator" else "generators",
        "related_pages": related_pseo_pages(page, limit=6),
        "default_target_kb": int(preset.get("target_kb", 100)),
        "default_mode": str(preset.get("mode", "aadhaar")),
        "default_template": str(preset.get("template", "hra")),
        "default_tab": str(preset.get("tab", "grid")),
        "software_schema": _software_schema(page.h1, page.meta_description, canonical),
        "faq_schema": _faq_schema(page.faqs),
    }
    return render(request, "studio/pseo_detail.html", context)
