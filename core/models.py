"""Data models for S.D.PHONE CLEANER."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class FileCategory(str, Enum):
    PHOTOS = "Photos"
    VIDEOS = "Videos"
    APKS = "APKs"
    AUDIO = "Audio"
    FILES = "Files & Docs"


class BackendType(str, Enum):
    LOCAL = "local"
    MTP = "mtp"
    ADB = "adb"


@dataclass
class DeviceTarget:
    """Represents a scannable phone, SD card, or folder target."""

    id: str
    name: str
    backend_type: BackendType
    root_path: str
    subtitle: str = ""
    total_bytes: int = 0
    free_bytes: int = 0
    handle: Any = None  # Optional backend-specific handle (e.g., MTP identifier)


@dataclass
class FileItem:
    """Represents a single file discovered on the device."""

    path: str
    name: str
    size_bytes: int
    modified_ts: float
    category: FileCategory
    extension: str
    backend_type: BackendType
    sha256: str = ""
    dhash: int | None = None
    backend_ref: Any = None  # Optional reference for MTP/ADB operations
    preview_path: str = ""  # Local path (or cached temp path) for thumbnail preview
    social_source: str = ""  # "WhatsApp", "Messenger", "Instagram", "Facebook", or ""


@dataclass
class DuplicateGroup:
    """A group of exact or visually similar duplicate files."""

    group_id: str
    match_type: str  # "Exact Match" or "Similar Photo"
    category: FileCategory
    files: list[FileItem] = field(default_factory=list)
    similarity_pct: int = 100

    @property
    def total_size_bytes(self) -> int:
        return sum(f.size_bytes for f in self.files)

    @property
    def reclaimable_bytes(self) -> int:
        if len(self.files) <= 1:
            return 0
        # Keep the largest/newest file, rest is reclaimable
        ordered = sorted(self.files, key=lambda f: (f.size_bytes, f.modified_ts), reverse=True)
        return sum(f.size_bytes for f in ordered[1:])


@dataclass
class CategoryStats:
    category: FileCategory
    count: int = 0
    total_bytes: int = 0


@dataclass
class ScanResult:
    target: DeviceTarget
    files: list[FileItem] = field(default_factory=list)
    category_stats: dict[FileCategory, CategoryStats] = field(default_factory=dict)
    duplicate_photos: list[DuplicateGroup] = field(default_factory=list)
    duplicate_files: list[DuplicateGroup] = field(default_factory=list)
    total_bytes_scanned: int = 0
    errors: list[str] = field(default_factory=list)
    scan_duration_sec: float = 0.0

    @property
    def total_reclaimable_bytes(self) -> int:
        seen_paths: set[str] = set()
        total = 0
        for group in self.duplicate_photos + self.duplicate_files:
            ordered = sorted(group.files, key=lambda f: (f.size_bytes, f.modified_ts), reverse=True)
            for item in ordered[1:]:
                if item.path not in seen_paths:
                    seen_paths.add(item.path)
                    total += item.size_bytes
        return total


@dataclass
class DeleteResult:
    requested_count: int
    deleted_paths: list[str] = field(default_factory=list)
    failed_items: list[tuple[str, str]] = field(default_factory=list)
    freed_bytes: int = 0
    used_recycle_bin: bool = False
