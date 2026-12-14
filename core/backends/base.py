"""Abstract storage backend interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable
from core.models import DeleteResult, DeviceTarget, FileItem

ProgressCallback = Callable[[str, int, int], None]
CancelCheck = Callable[[], bool]


class StorageBackend(ABC):
    """Common interface for Local/SD Card, Windows MTP, and ADB backends."""

    @abstractmethod
    def discover_targets(self) -> list[DeviceTarget]:
        """Return currently available targets for this backend."""

    @abstractmethod
    def scan_files(
        self,
        target: DeviceTarget,
        progress_cb: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> tuple[list[FileItem], list[str]]:
        """Enumerate all files under target. Returns (files, errors)."""

    @abstractmethod
    def ensure_local_copy(self, item: FileItem, cache_dir: str) -> str | None:
        """Return a local readable path for hashing or thumbnail preview."""

    @abstractmethod
    def delete_files(
        self,
        items: list[FileItem],
        use_recycle_bin: bool = True,
        progress_cb: ProgressCallback | None = None,
    ) -> DeleteResult:
        """Delete files after explicit user confirmation."""
