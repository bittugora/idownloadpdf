"""Security middleware: hardened headers, upload validation, probe blocking."""

from __future__ import annotations

import logging
import os
import re

from django.conf import settings
from django.http import HttpResponse, JsonResponse

logger = logging.getLogger(__name__)

# Files that are never accepted for conversion. Executables, server scripts and
# disk images have no business in a PDF toolbox and are a common way to probe a
# converter for command execution.
BLOCKED_EXTENSIONS = {
    ".exe", ".dll", ".com", ".scr", ".msi", ".msp", ".cab", ".bat", ".cmd",
    ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta",
    ".jar", ".class", ".py", ".pyc", ".pyw", ".sh", ".bash", ".zsh", ".csh",
    ".php", ".php3", ".php4", ".php5", ".phtml", ".jsp", ".jspx", ".asp",
    ".aspx", ".ashx", ".cgi", ".pl", ".rb", ".lua", ".so", ".dylib", ".bin",
    ".img", ".iso", ".dmg", ".apk", ".deb", ".rpm", ".appimage", ".lnk",
    ".htaccess", ".htpasswd", ".env", ".ini", ".conf", ".sql",
}

# Extension => accepted signature families. "any" means the file is only checked
# for basic text safety (plain text, markdown, CSV, JSON, XML, base64, ...).
EXTENSION_FAMILIES = {
    ".pdf": {"pdf"},
    ".doc": {"ole"},
    ".docx": {"zip"},
    ".odt": {"zip"},
    ".rtf": {"rtf", "text"},
    ".xls": {"ole"},
    ".xlsx": {"zip"},
    ".ods": {"zip"},
    ".csv": {"text"},
    ".ppt": {"ole"},
    ".pptx": {"zip"},
    ".odp": {"zip"},
    ".jpg": {"jpeg"},
    ".jpeg": {"jpeg"},
    ".png": {"png"},
    ".gif": {"gif"},
    ".bmp": {"bmp"},
    ".tif": {"tiff"},
    ".tiff": {"tiff"},
    ".webp": {"webp"},
    ".heic": {"heic"},
    ".svg": {"svg", "xml", "text"},
    ".html": {"html", "text"},
    ".htm": {"html", "text"},
    ".json": {"json", "text"},
    ".xml": {"xml", "text"},
    ".md": {"text"},
    ".markdown": {"text"},
    ".txt": {"text"},
    ".epub": {"zip"},
    ".zip": {"zip"},
    ".mp3": {"audio"},
    ".wav": {"audio"},
    ".ogg": {"audio"},
    ".oga": {"audio"},
    ".m4a": {"audio"},
    ".flac": {"audio"},
    ".aac": {"audio"},
    ".mp4": {"audio"},
    ".mov": {"audio"},
    ".webm": {"audio"},
}

_SIGNATURES = {
    "pdf": (b"%PDF-",),
    "zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    "ole": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    "rtf": (b"{\\rtf",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "gif": (b"GIF87a", b"GIF89a"),
    "bmp": (b"BM",),
    "tiff": (b"II*\x00", b"MM\x00*"),
    "webp": (b"RIFF",),
    "heic": (),
    "html": (b"<!doctype", b"<html", b"<head", b"<body", b"<div", b"<?xml"),
    "svg": (b"<svg", b"<?xml"),
    "xml": (b"<?xml",),
    "json": (b"{", b"["),
    "audio": (b"ID3", b"RIFF", b"fLaC", b"OggS", b"\xff\xfb", b"\x00\x00\x00\x18ftyp"),
}

_TEXT_SAFE_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json", ".xml", ".html", ".htm", ".svg", ".rtf"}

_SUSPICIOUS_PATH = re.compile(
    r"(?:^|/)(?:\.git|\.svn|\.hg|\.env|wp-admin|wp-login\.php|xmlrpc\.php|phpmyadmin|"
    r"\.aws|\.ssh|config\.php|vendor/phpunit|actuator)",
    re.IGNORECASE,
)
_BAD_EXTENSION_PATH = re.compile(r"\.(?:php\d?|phtml|jsp|asp|aspx|ashx|cgi|pl|rb|env|sql|bak|old|swp)$", re.IGNORECASE)


class BlockProbeMiddleware:
    """Cheap 404 for automated vulnerability scanners.

    Keeps logs clean and avoids feeding framework error pages to bots probing
    for Git metadata, WordPress files, PHP endpoints or secrets.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if _SUSPICIOUS_PATH.search(path) or _BAD_EXTENSION_PATH.search(path):
            return HttpResponse("Not found", status=404, content_type="text/plain")
        return self.get_response(request)


class SessionBootstrapMiddleware:
    """Persist an anonymous session before transactional work begins.

    Quota accounting needs a stable session key for anonymous visitors. If the
    key is created inside the conversion transaction and that transaction rolls
    back (quota exceeded), the session row disappears and Django raises
    ``SessionInterrupted``. Creating it here keeps it outside any transaction.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.session.session_key:
            try:
                request.session.save()
            except Exception:  # pragma: no cover - DB outage
                logger.exception("Could not create an anonymous session")
        return self.get_response(request)


_NOINDEX_PREFIXES = (
    "/account/",
    "/login/",
    "/signup/",
    "/logout/",
    "/paywall/",
    "/ad/",
    "/api/",
    "/pricing/checkout/",
    "/admin/",
)
_NOINDEX_SUFFIXES = ("-file/", "-files/", "_include/", "/share/", "/go/")


def _should_noindex(path: str) -> bool:
    if path.startswith(_NOINDEX_PREFIXES):
        return True
    return path.endswith(_NOINDEX_SUFFIXES)


class SecurityHeadersMiddleware:
    """Adds CSP and modern browser hardening headers.

    ``script-src`` still allows inline scripts because the project's templates
    contain a lot of small inline initialisers. Tightening this to nonces is a
    follow-up tracked in SECURITY.md; the other directives are already strict.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.csp = getattr(settings, "CSP_POLICY", "") or (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' "
            "https://cdn.jsdelivr.net https://www.googletagmanager.com "
            "https://www.google-analytics.com https://pagead2.googlesyndication.com "
            "https://adservice.google.com https://cdn.adsterra.com https://js.stripe.com "
            "https://cdnjs.cloudflare.com https://unpkg.com "
            "https://ajax.googleapis.com https://code.jquery.com; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net "
            "https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
            "font-src 'self' data: https://fonts.gstatic.com https://cdn.jsdelivr.net "
            "https://cdnjs.cloudflare.com; "
            "img-src 'self' data: blob: https:; "
            "media-src 'self' blob:; "
            "connect-src 'self' https://api.stripe.com https://www.google-analytics.com "
            "https://region1.google-analytics.com https://cdnjs.cloudflare.com; "
            "frame-src 'self' https://js.stripe.com https://googleads.g.doubleclick.net "
            "https://tpc.googlesyndication.com https://www.youtube.com; "
            "worker-src 'self' blob: https://cdnjs.cloudflare.com; "
            "object-src 'none'; base-uri 'self'; form-action 'self' https://checkout.stripe.com; "
            "frame-ancestors 'self'; upgrade-insecure-requests"
        )

    def _csp_for_request(self) -> str:
        """Merge CSP origins declared by active admin ad creatives."""
        try:
            from monetization.services import active_csp_sources

            extra = active_csp_sources()
        except Exception:
            extra = []
        if not extra:
            return self.csp

        merge_into = {
            "script-src", "style-src", "img-src", "media-src",
            "connect-src", "frame-src", "font-src",
        }
        parts = []
        for directive in self.csp.split(";"):
            stripped = directive.strip()
            name = stripped.split(" ", 1)[0] if stripped else ""
            parts.append(
                f"{stripped} {' '.join(extra)}" if name in merge_into else directive
            )
        return ";".join(parts)

    def __call__(self, request):
        response = self.get_response(request)
        try:
            response["Content-Security-Policy"] = self._csp_for_request()
            response["X-Content-Type-Options"] = "nosniff"
            response["X-Frame-Options"] = "DENY"
            response["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response["Permissions-Policy"] = (
                "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
                "magnetometer=(), microphone=(), payment=(self), usb=()"
            )
            response["Cross-Origin-Opener-Policy"] = "same-origin"
            response["Cross-Origin-Resource-Policy"] = "same-site"
            response["X-Permitted-Cross-Domain-Policies"] = "none"
            if _should_noindex(request.path):
                response["X-Robots-Tag"] = "noindex, nofollow"
        except Exception:  # pragma: no cover - headers are best effort
            logger.exception("Could not attach security headers")
        return response


class UploadGuardMiddleware:
    """Reject abusive or dangerous uploads before any tool touches them.

    This runs for every POST with files. It enforces the global limits, blocks
    executable extensions and verifies that the file signature matches the
    declared extension, which stops ``shell.php.pdf`` style polyglots and
    extension-spoofed archives from reaching LibreOffice or Ghostscript.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        admin_path = os.getenv("DJANGO_ADMIN_PATH", "admin/").strip("/") or "admin"
        self.admin_prefix = f"/{admin_path}/"

    def __call__(self, request):
        # Admin uploads are authenticated staff actions (post images, ad
        # creatives, etc.). The public conversion limits below are deliberately
        # not applied there; otherwise a high-resolution ad image is rejected
        # with the tool upload message before the ad form can validate it.
        if request.path.startswith(self.admin_prefix):
            return self.get_response(request)

        if request.method == "POST":
            rejection = self._inspect(request)
            if rejection is not None:
                message, status = rejection
                if self._wants_json(request):
                    return JsonResponse(
                        {"ok": False, "code": "invalid_upload", "message": message},
                        status=status,
                    )
                return HttpResponse(message, status=status, content_type="text/plain; charset=utf-8")
        return self.get_response(request)

    @staticmethod
    def _wants_json(request):
        return (
            request.headers.get("x-requested-with") == "XMLHttpRequest"
            or request.headers.get("accept", "").startswith("application/json")
            or request.POST.get("is_ajax") == "1"
        )

    def _inspect(self, request):
        try:
            declared = request.META.get("CONTENT_LENGTH")
            limit = int(getattr(settings, "MAX_REQUEST_UPLOAD_BYTES", 160 * 1024 * 1024))
            if declared and declared.isdigit() and int(declared) > limit:
                return ("The upload is too large. Please split it into smaller files.", 413)

            files = [upload for key in request.FILES.keys() for upload in request.FILES.getlist(key)]
            if not files:
                return None

            max_files = int(getattr(settings, "MAX_FILES_PER_REQUEST", 10))
            if len(files) > max_files:
                return (f"Please upload at most {max_files} files at a time.", 400)

            total = 0
            for upload in files:
                total += int(getattr(upload, "size", 0) or 0)
                problem = self._check_file(upload)
                if problem:
                    return (problem, 400)
                if total > limit:
                    return ("The combined upload is too large. Please split it.", 413)
        except Exception:
            logger.exception("Upload guard failed closed")
            return ("The upload could not be validated.", 400)
        return None

    def _check_file(self, upload) -> str | None:
        name = upload.name or ""
        # Browsers may send Windows paths; Django normalises, but be defensive.
        name = os.path.basename(name.replace("\\", "/")).strip()
        if not name or name in {".", ".."}:
            return "A file is missing a valid name."
        if "\x00" in name:
            return "A file name contains an invalid character."

        ext = os.path.splitext(name)[1].lower()
        if ext in BLOCKED_EXTENSIONS:
            return f"{ext} files are not supported."
        if ext not in EXTENSION_FAMILIES:
            return f"The file type {ext or '(none)'} is not supported."

        expected = EXTENSION_FAMILIES[ext]
        if "text" in expected and ext not in _TEXT_SAFE_EXTENSIONS:
            return None
        if "text" in expected:
            # Text formats can also legitimately be binary-encoded CSVs, so only
            # reject files that begin with a known executable signature.
            head = self._head(upload, 8)
            if head.startswith(b"MZ") or head.startswith(b"\x7fELF"):
                return "This file does not match its extension."
            return None

        head = self._head(upload, 64)
        if not head:
            return "The file is empty."

        for family in expected:
            for signature in _SIGNATURES.get(family, ()):
                if head.startswith(signature):
                    problem = self._check_pdf_pages(upload) if family == "pdf" else None
                    return problem

        # HEIC/MP4-family detection needs a box type check at offset 4.
        if "heic" in expected or "audio" in expected:
            if len(head) >= 12 and head[4:8] in {b"ftyp", b"moov", b"mdat"}:
                return None

        return "This file does not match its extension. Please upload a valid file."

    @staticmethod
    def _check_pdf_pages(upload) -> str | None:
        """Reject pathological page counts before an engine starts work."""
        limit = int(getattr(settings, "MAX_PDF_PAGES", 2000))
        try:
            import pypdf

            upload.seek(0)
            reader = pypdf.PdfReader(upload, strict=False)
            pages = len(reader.pages)
            if pages > limit:
                return f"This PDF has {pages} pages; the limit is {limit}."
        except Exception:
            # A PDF we cannot parse is left to the tool, which returns a
            # friendly error; this guard is only a DoS ceiling.
            return None
        finally:
            try:
                upload.seek(0)
            except Exception:
                pass
        return None

    @staticmethod
    def _head(upload, length: int) -> bytes:
        try:
            position = upload.tell()
        except Exception:
            position = 0
        try:
            upload.seek(0)
            return upload.read(length) or b""
        finally:
            try:
                upload.seek(position)
            except Exception:
                pass
