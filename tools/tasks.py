"""Scheduled maintenance: delete temporary conversion files.

The previous implementation walked ``settings.BASE_DIR`` (the whole project),
deleted ``.pyc`` files and assumed every folder existed. One missing folder made
the task crash, and the project-wide walk was a foot-gun. This version only ever
touches known temporary locations under ``MEDIA_ROOT`` and never follows
symlinks out of it.
"""

from __future__ import annotations

import logging
import os
import shutil
import time

from django.conf import settings
from django.utils import timezone

from celer import app

logger = logging.getLogger(__name__)

TEMP_DIRS = (
    "uploads",
    "temporary",
    "word_to_pdf",
    "excel_to_pdf",
    "powerpoint_to_pdf",
    "images",
    "image-to-pdf",
    "pdf_to_jpg",
    "pdf_to_tiff",
    "pdf_to_ppt_pptx",
)

CARD_DIR = "social/cards"
CARD_TTL_SECONDS = 7 * 24 * 60 * 60


def _safe_remove(path: str) -> None:
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            os.remove(path)
    except OSError:
        logger.debug("Could not remove %s", path, exc_info=True)


def _inside_media(path: str) -> bool:
    media_root = os.path.realpath(str(settings.MEDIA_ROOT))
    real = os.path.realpath(path)
    return real == media_root or real.startswith(media_root + os.sep)


def purge_directory(folder: str, ttl_seconds: int) -> int:
    removed = 0
    if not os.path.isdir(folder) or not _inside_media(folder):
        return 0
    now = time.time()
    for entry in os.scandir(folder):
        try:
            if entry.is_symlink():
                _safe_remove(entry.path)
                removed += 1
                continue
            if entry.is_dir(follow_symlinks=False):
                # LibreOffice profiles and other per-job folders.
                age = now - entry.stat(follow_symlinks=False).st_mtime
                if age > ttl_seconds:
                    shutil.rmtree(entry.path, ignore_errors=True)
                    removed += 1
                continue
            age = now - entry.stat(follow_symlinks=False).st_mtime
            if age > ttl_seconds:
                _safe_remove(entry.path)
                removed += 1
        except OSError:
            continue
    return removed


@app.task
def delete_old_pdfs():
    """Delete conversion artifacts older than ``TOOL_TEMP_TTL_MINUTES``."""
    ttl_minutes = int(getattr(settings, "TOOL_TEMP_TTL_MINUTES", 60))
    ttl_seconds = max(ttl_minutes, 5) * 60
    media_root = str(settings.MEDIA_ROOT)
    removed = 0

    for relative in TEMP_DIRS:
        removed += purge_directory(os.path.join(media_root, relative), ttl_seconds)

    # Social share cards are public assets but should not accumulate forever.
    removed += purge_directory(os.path.join(media_root, CARD_DIR), CARD_TTL_SECONDS)

    # Keep quota/audit tables bounded as well.
    try:
        from datetime import timedelta

        from monetization.models import AdChallenge, ConversionLog, UsageDay

        UsageDay.objects.filter(day__lt=timezone.localdate() - timedelta(days=400)).delete()
        AdChallenge.objects.filter(
            created_at__lt=timezone.now() - timedelta(days=7)
        ).delete()
        ConversionLog.objects.filter(
            created_at__lt=timezone.now() - timedelta(days=400)
        ).delete()
    except Exception:
        logger.exception("Usage-history cleanup failed")

    logger.info(
        "Cleanup finished: removed %s item(s) older than %s minutes",
        removed,
        ttl_minutes,
    )
    return {"removed": removed, "at": timezone.now().isoformat()}


@app.task
def delete_expired_files():
    """Backwards-compatible alias for old beat schedules."""
    return delete_old_pdfs()
