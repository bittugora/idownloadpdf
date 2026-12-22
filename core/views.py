"""Public marketing pages, contact form and error handlers."""

from __future__ import annotations

import logging

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from meta.views import Meta

from monetization.forms import ContactForm
from studio.pseo import featured_pseo_pages, load_pseo_pages
from tools.catalog import POPULAR_TOOLS, TOOLS, tools_by_category

logger = logging.getLogger(__name__)


def _meta(title: str, description: str, keywords=None) -> Meta:
    return Meta(
        title=title,
        description=description,
        keywords=keywords or ["pdf", "idownloadpdf", "convert pdf", "merge pdf", "compress pdf"],
        og_title=title,
        og_description=description,
        image=getattr(settings, "META_DEFAULT_IMAGE", "/static/img/brand/idownloadpdf-og.png"),
    )


def home(request):
    meta = _meta(
        "iDownloadPDF — Zero-Upload Document & Form Studio | Free Browser PDF Tools",
        "Compress PDFs under 50KB/100KB/200KB, auto-redact Aadhaar & PAN locally, generate "
        "HRA rent receipts & GST invoices, combine bills and use 60+ PDF tools — 100% private in your browser.",
    )
    pseo_pages = load_pseo_pages()
    context = {
        "meta": meta,
        "popular_tools": POPULAR_TOOLS,
        "tool_groups": tools_by_category(),
        "tool_count": len(TOOLS),
        "featured_presets": featured_pseo_pages(8),
        "pseo_count": len(pseo_pages),
        "page_title": "iDownloadPDF",
        "hide_page_hero": True,
    }
    return render(request, "core/home.html", context)


def tools_index(request):
    meta = _meta(
        "All PDF Tools — iDownloadPDF",
        "Browse all 60+ classic iDownloadPDF tools: merge, split, compress, rotate, protect, "
        "edit, OCR and convert PDFs to and from Word, Excel, PowerPoint, images and Markdown.",
    )
    context = {
        "meta": meta,
        "tool_groups": tools_by_category(),
        "popular_tools": POPULAR_TOOLS,
        "tool_count": len(TOOLS),
        "active_nav": "all_tools",
        "page_title": "All Tools",
    }
    return render(request, "core/tools_index.html", context)


def about(request):
    meta = _meta(
        "About OpenLovePDF",
        "OpenLovePDF is an independent, privacy-first online PDF toolkit built for speed, "
        "accessibility and fair pricing.",
        ["about idownloadpdf", "idownloadpdf team"],
    )
    return render(request, "core/about_us.html", {"meta": meta, "page_title": "About us"})


def contactus(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data.get("website"):  # honeypot filled → silently accept
            return redirect("core:contact_us")
        try:
            send_mail(
                subject=f"[OpenLovePDF] {form.cleaned_data['subject']}",
                message=(
                    f"From: {form.cleaned_data['name']} <{form.cleaned_data['email']}>\n\n"
                    f"{form.cleaned_data['message']}"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.CONTACT_EMAIL],
                fail_silently=False,
            )
            messages.success(request, _("Thanks! Your message is on its way."))
        except Exception:
            logger.exception("Contact form delivery failed")
            messages.error(
                request,
                _("We could not send your message right now. Please email us directly."),
            )
        return redirect("core:contact_us")
    meta = _meta(
        "Contact OpenLovePDF",
        "Questions, bug reports or partnership ideas? Contact the OpenLovePDF team.",
    )
    return render(
        request,
        "core/contact_us.html",
        {"meta": meta, "form": form, "page_title": "Contact us"},
    )


def termscondition(request):
    meta = _meta(
        "Terms & Conditions — OpenLovePDF",
        "The terms that govern your use of OpenLovePDF online PDF tools.",
    )
    return render(
        request,
        "core/terms_and_condition.html",
        {"meta": meta, "page_title": "Terms & Conditions"},
    )


def privacypolicy(request):
    meta = _meta(
        "Privacy Policy — OpenLovePDF",
        "How OpenLovePDF handles your files, account data and ads. Uploads are deleted "
        "automatically and never used to train models.",
    )
    return render(
        request, "core/privacy_policy.html", {"meta": meta, "page_title": "Privacy Policy"}
    )


def offline(request):
    return render(request, "offline.html")


def handler404(request, exception=None):
    return render(request, "404.html", status=404)


def handler500(request):
    return render(request, "500.html", status=500)


def health(request):
    return HttpResponse("ok", content_type="text/plain")
