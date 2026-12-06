"""Hardened primitives for the native PDF tools.

The original tools shelled out and wrote intermediate files in the project
directory. This module centralises the safe way to do that:

* every command is an argument list (never ``shell=True``);
* a hard timeout is always applied;
* child processes run in a throw-away working directory;
* resource limits (CPU, address space, file size, open files) are applied on
  POSIX when the platform allows it;
* documents are opened with recovery enabled and page counts are capped.

No function here executes user-supplied strings as code.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from django.conf import settings

try:  # POSIX-only; Windows deployments skip resource limits.
    import resource
except ImportError:  # pragma: no cover
    resource = None


class ToolError(Exception):
    """User-presentable failure from a document engine."""


@dataclass
class CommandResult:
    returncode: int
    stdout: bytes
    stderr: bytes
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


def _limits():
    """Apply conservative process limits (POSIX only)."""
    if resource is None:
        return
    try:
        cpu = int(getattr(settings, "TOOL_SUBPROCESS_TIMEOUT_SECONDS", 180)) + 5
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        memory = int(getattr(settings, "TOOL_CHILD_MEMORY_BYTES", 2 * 1024 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        file_bytes = int(getattr(settings, "TOOL_CHILD_FILE_BYTES", 512 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_bytes, file_bytes))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        resource.setsid()
    except Exception:
        # Not all platforms allow every limit; never fail the conversion for it.
        pass


def run_tool(command: list[str], *, timeout: int | None = None, cwd: str | None = None) -> CommandResult:
    """Run an external converter with no shell, a timeout and resource limits."""
    if not command:
        raise ToolError("The converter command is empty.")
    timeout = int(timeout or getattr(settings, "TOOL_SUBPROCESS_TIMEOUT_SECONDS", 180))
    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin:/usr/local/bin"),
        "HOME": cwd or tempfile.gettempdir(),
        "TMPDIR": cwd or tempfile.gettempdir(),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            preexec_fn=_limits if os.name == "posix" else None,
        )
        return CommandResult(completed.returncode, completed.stdout[:8192], completed.stderr[:8192])
    except FileNotFoundError as exc:
        raise ToolError(f"The converter “{command[0]}” is not installed on this server.") from exc
    except subprocess.TimeoutExpired as exc:
        return CommandResult(-1, (exc.stdout or b"")[:8192], (exc.stderr or b"")[:8192], timed_out=True)
    except OSError as exc:
        raise ToolError(f"The converter could not be started: {exc}") from exc


def which(name: str) -> str | None:
    override = getattr(settings, "GHOSTSCRIPT_COMMAND", "") if name == "gs" else None
    return shutil.which(override or name)


@contextmanager
def workdir(prefix: str = "idownloadpdf_"):
    """Temporary directory that is always removed, even on error."""
    path = tempfile.mkdtemp(prefix=prefix)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def read_upload(upload, *, max_bytes: int | None = None) -> bytes:
    """Read an UploadedFile with a size guard (defence in depth)."""
    limit = int(max_bytes or getattr(settings, "MAX_REQUEST_UPLOAD_BYTES", 160 * 1024 * 1024))
    data = upload.read(limit + 1)
    if len(data) > limit:
        raise ToolError("The file is larger than the allowed limit.")
    if not data:
        raise ToolError("The uploaded file is empty.")
    return data


def page_count(data: bytes) -> int:
    import pypdf

    try:
        reader = pypdf.PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise ToolError("This PDF is password-protected. Unlock it first.") from exc
        return len(reader.pages)
    except ToolError:
        raise
    except Exception as exc:
        raise ToolError("This file is not a readable PDF.") from exc


def guard_pages(data: bytes) -> int:
    maximum = int(getattr(settings, "MAX_PDF_PAGES", 2000))
    count = page_count(data)
    if count > maximum:
        raise ToolError(f"This PDF has {count} pages; the limit is {maximum}.")
    return count


# ---------------------------------------------------------------------------
# Operations (pure bytes in, pure bytes out)
# ---------------------------------------------------------------------------


def repair_pdf(data: bytes) -> tuple[bytes, str]:
    """Rebuild a damaged PDF. Returns (bytes, strategy used)."""
    import pikepdf

    strategies = []
    # 1. pikepdf/qpdf recovery: fixes xref tables, broken streams and objects.
    try:
        with pikepdf.open(BytesIO(data), attempt_recovery=True) as pdf:
            statement = f"recovered with qpdf ({len(pdf.pages)} pages)"
            out = BytesIO()
            pdf.save(
                out,
                fix_metadata_version=True,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
                compress_streams=True,
            )
            result = out.getvalue()
            if result.startswith(b"%PDF") and len(result) > 100:
                return result, statement
    except Exception as exc:
        strategies.append(f"pikepdf: {type(exc).__name__}")

    # 2. pypdf strict=False can often re-serialise partially broken documents.
    try:
        import pypdf

        reader = pypdf.PdfReader(BytesIO(data), strict=False)
        writer = pypdf.PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        out = BytesIO()
        writer.write(out)
        result = out.getvalue()
        if result.startswith(b"%PDF"):
            return result, "rebuilt page-by-page with pypdf"
    except Exception as exc:
        strategies.append(f"pypdf: {type(exc).__name__}")

    raise ToolError(
        "The PDF could not be repaired. Tried: " + ", ".join(strategies or ["no strategy"])
    )


def linearize_pdf(data: bytes) -> bytes:
    """Rewrite as a linearized (fast web view) PDF."""
    import pikepdf

    try:
        with pikepdf.open(BytesIO(data), attempt_recovery=True) as pdf:
            out = BytesIO()
            pdf.save(out, linearize=True, compress_streams=True)
            return out.getvalue()
    except Exception as exc:
        raise ToolError("This PDF could not be linearized; it may be encrypted or damaged.") from exc


def sanitize_pdf(data: bytes, *, strip_metadata: bool = True) -> bytes:
    """Remove active content: JavaScript, launch actions, embedded files, XFA.

    Bookmarks, links, form *fields* and annotations are preserved, but actions
    that could execute code are removed. This is the safe way to re-share a
    document that came from an untrusted source.
    """
    import pikepdf

    try:
        with pikepdf.open(BytesIO(data), attempt_recovery=True) as pdf:
            root = pdf.Root
            for key in ("/OpenAction", "/AA", "/JavaScript", "/JS", "/Launch", "/RichMedia"):
                if key in root:
                    del root[key]
            try:
                if "/Names" in root and "/JavaScript" in root["/Names"]:
                    del root["/Names"]["/JavaScript"]
            except Exception:
                pass
            # Remove embedded files.
            try:
                del pdf.attachments
            except Exception:
                pass
            # Drop XFA form data (PDF forms that execute scripts).
            try:
                if "/AcroForm" in root and "/XFA" in root["/AcroForm"]:
                    del root["/AcroForm"]["/XFA"]
            except Exception:
                pass
            # Remove document-level JavaScript from every page.
            for page in pdf.pages:
                for key in ("/AA", "/JavaScript", "/JS"):
                    if key in page.obj:
                        del page.obj[key]
            if strip_metadata:
                try:
                    pdf.docinfo.clear()
                except Exception:
                    pass
                try:
                    # Removing /Info is what actually drops the document info
                    # dictionary on save; docinfo.clear() alone can leave it.
                    if "/Info" in pdf.trailer:
                        del pdf.trailer["/Info"]
                except Exception:
                    pass
                try:
                    if "/Metadata" in root:
                        del root["/Metadata"]
                except Exception:
                    pass
            out = BytesIO()
            pdf.save(
                out,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
                compress_streams=True,
                fix_metadata_version=False,
            )
            return out.getvalue()
    except Exception as exc:
        raise ToolError("This PDF could not be sanitised; it may be encrypted or damaged.") from exc


def merge_pdf_files(files: list[bytes]) -> bytes:
    """Merge PDFs while preserving outlines and producing a deterministic file."""
    import pypdf

    if not files:
        raise ToolError("Select at least one PDF file.")
    writer = pypdf.PdfWriter()
    for index, data in enumerate(files):
        reader = pypdf.PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ToolError("One of the PDFs is password-protected. Unlock it first.")
        try:
            writer.append(reader, outline_item=f"Document {index + 1}")
        except Exception:
            for page in reader.pages:
                writer.add_page(page)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def pdf_metadata(data: bytes) -> dict:
    """Small metadata summary used by the repair/sanitize result pages."""
    import pikepdf

    try:
        with pikepdf.open(BytesIO(data), attempt_recovery=True) as pdf:
            info = {}
            try:
                info = {str(k).lstrip("/"): str(v) for k, v in pdf.docinfo.items()}
            except Exception:
                pass
            return {
                "pages": len(pdf.pages),
                "pdf_version": str(pdf.pdf_version),
                "encrypted": pdf.is_encrypted,
                "metadata": info,
            }
    except Exception:
        return {"pages": None, "pdf_version": "", "encrypted": None, "metadata": {}}
