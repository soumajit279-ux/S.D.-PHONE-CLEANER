"""File categorization and human-readable formatting helpers."""

from __future__ import annotations

import os
from datetime import datetime
from core.models import FileCategory

PHOTO_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif",
    ".bmp", ".gif", ".tif", ".tiff", ".raw", ".dng", ".avif",
}

VIDEO_EXTS = {
    ".mp4", ".mkv", ".mov", ".avi", ".3gp", ".webm",
    ".m4v", ".flv", ".wmv", ".ts", ".mts",
}

APK_EXTS = {
    ".apk", ".xapk", ".apks", ".apkm", ".aab",
}

AUDIO_EXTS = {
    ".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg",
    ".opus", ".wma", ".amr",
}


def classify_extension(filename: str) -> tuple[FileCategory, str]:
    """Return (FileCategory, lowercase extension) for a filename."""
    _, ext = os.path.splitext(filename)
    ext_lower = ext.lower()
    if ext_lower in PHOTO_EXTS:
        return FileCategory.PHOTOS, ext_lower
    if ext_lower in VIDEO_EXTS:
        return FileCategory.VIDEOS, ext_lower
    if ext_lower in APK_EXTS:
        return FileCategory.APKS, ext_lower
    if ext_lower in AUDIO_EXTS:
        return FileCategory.AUDIO, ext_lower
    return FileCategory.FILES, ext_lower


def detect_social_source(path_or_name: str) -> str:
    """Detect whether a photo/video/file originated from WhatsApp, Messenger, Instagram, or Facebook."""
    low = path_or_name.lower()
    if "whatsapp" in low or "-wa" in low or "wa0" in low:
        return "WhatsApp"
    if "messenger" in low or "orca" in low:
        return "Messenger"
    if "instagram" in low or "insta" in low:
        return "Instagram"
    if "facebook" in low or "fb_img" in low or "\\fb" in low or "/fb" in low:
        return "Facebook"
    return ""


def format_bytes(size_bytes: int) -> str:
    """Format byte count into a clean human-readable string."""
    if size_bytes < 0:
        size_bytes = 0
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size_bytes)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{size_bytes} B"


def format_timestamp(ts: float) -> str:
    """Format a POSIX timestamp cleanly for Windows 11 UI tables."""
    if not ts or ts <= 0:
        return "—"
    try:
        return datetime.fromtimestamp(ts).strftime("%d %b %Y, %I:%M %p")
    except (OSError, ValueError, OverflowError):
        return "—"
