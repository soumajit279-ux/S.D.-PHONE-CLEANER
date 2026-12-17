"""Windows 11 Portable Device (MTP) backend via Shell.Application COM.

Connects to Android phones plugged in via USB 'File Transfer (MTP)' mode
without installing any APK on the phone, so phone security / Play Protect
never blocks it.
"""

from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path
import pythoncom
import win32com.client

from core.backends.base import CancelCheck, ProgressCallback, StorageBackend
from core.classifier import classify_extension, detect_social_source
from core.models import BackendType, DeleteResult, DeviceTarget, FileItem

DRIVE_LETTER_RE = re.compile(r"^[A-Za-z]:\\?$")
# Shell CopyHere flags: 4 (no progress dialog) | 16 (yes to all) | 512 (no mkdir confirm) | 1024 (no error UI) | 2048 (no sec)
SILENT_COPY_FLAGS = 4 | 16 | 512 | 1024 | 2048
_MTP_TRANSFER_LOCK = threading.Lock()


def _parse_size_string(raw: str) -> int:
    """Parse Windows Shell size detail string like '1,234 KB' or '4.5 MB' into bytes."""
    if not raw:
        return 0
    cleaned = raw.strip().replace(",", "").replace("\u00a0", " ")
    match = re.match(r"^([\d.]+)\s*(bytes|byte|B|KB|MB|GB|TB)?$", cleaned, re.IGNORECASE)
    if not match:
        return 0
    val = float(match.group(1))
    unit = (match.group(2) or "B").upper()
    multipliers = {
        "B": 1,
        "BYTE": 1,
        "BYTES": 1,
        "KB": 1024,
        "MB": 1024**2,
        "GB": 1024**3,
        "TB": 1024**4,
    }
    return int(val * multipliers.get(unit, 1))


class MTPStorageBackend(StorageBackend):
    """Windows 11 MTP backend using native Shell.Application COM."""

    def discover_targets(self) -> list[DeviceTarget]:
        targets: list[DeviceTarget] = []
        initialized = False
        try:
            pythoncom.CoInitialize()
            initialized = True
            shell = win32com.client.Dispatch("Shell.Application")
            my_computer = shell.NameSpace(17)  # ssfDRIVES (This PC)
            if not my_computer:
                return targets

            for item in my_computer.Items():
                try:
                    path = str(getattr(item, "Path", "") or "")
                    item_type = str(getattr(item, "Type", "") or "")
                    name = str(getattr(item, "Name", "") or "Phone")
                    is_fs = bool(getattr(item, "IsFileSystem", False))
                    is_folder = bool(getattr(item, "IsFolder", False))

                    if not is_folder:
                        continue
                    if is_fs and DRIVE_LETTER_RE.match(path):
                        continue
                    # Typical MTP devices have non-filesystem GUID paths (::{...})
                    # or Type containing Portable / Phone / Mobile
                    is_portable = (not is_fs) or any(
                        kw in item_type.lower() for kw in ("portable", "phone", "mobile", "mtp", "media")
                    )
                    if not is_portable:
                        continue

                    targets.append(
                        DeviceTarget(
                            id=f"mtp:{path}",
                            name=f"{name} (USB MTP)",
                            backend_type=BackendType.MTP,
                            root_path=path,
                            subtitle=f"Connected Phone via Windows MTP • {item_type or 'Portable Device'}",
                            handle=path,
                        )
                    )
                except Exception:
                    continue
        except Exception:
            pass
        finally:
            if initialized:
                pythoncom.CoUninitialize()
        return targets

    def _find_device_folder(self, shell, device_path: str):
        my_computer = shell.NameSpace(17)
        if not my_computer:
            return None
        for item in my_computer.Items():
            if str(getattr(item, "Path", "") or "") == device_path:
                return item.GetFolder
        return None

    def scan_files(
        self,
        target: DeviceTarget,
        progress_cb: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> tuple[list[FileItem], list[str]]:
        files: list[FileItem] = []
        errors: list[str] = []
        initialized = False

        try:
            pythoncom.CoInitialize()
            initialized = True
            shell = win32com.client.Dispatch("Shell.Application")
            root_folder = self._find_device_folder(shell, target.root_path)
            if root_folder is None:
                return [], [f"MTP device not found or disconnected: {target.name}"]

            # Stack entries: (ShellFolder, virtual_display_path)
            stack = [(root_folder, target.name)]
            scanned = 0

            while stack:
                if cancel_check and cancel_check():
                    break
                folder, rel_dir = stack.pop()
                try:
                    items = folder.Items()
                except Exception as exc:
                    errors.append(f"Cannot read {rel_dir}: {exc}")
                    continue

                for entry in items:
                    if cancel_check and cancel_check():
                        break
                    try:
                        name = str(getattr(entry, "Name", "") or "")
                        if not name:
                            continue
                        virtual_path = f"{rel_dir}/{name}"
                        if bool(getattr(entry, "IsFolder", False)):
                            low_dir = name.lower()
                            rel_low = virtual_path.lower()
                            if low_dir in {".thumbnails", ".cache", ".trash", ".trashed", "lost.dir", "cache", "code_cache", "gpucache"}:
                                continue
                            if "/android/data" in rel_low or "/android/obb" in rel_low:
                                continue
                            sub = entry.GetFolder
                            if sub is not None:
                                stack.append((sub, virtual_path))
                        else:
                            size_bytes = 0
                            try:
                                size_bytes = int(getattr(entry, "Size", 0) or 0)
                            except Exception:
                                size_bytes = 0
                            if size_bytes <= 0:
                                try:
                                    size_str = folder.GetDetailsOf(entry, 1)
                                    size_bytes = _parse_size_string(size_str)
                                except Exception:
                                    pass

                            mod_ts = 0.0
                            try:
                                mod_date = getattr(entry, "ModifyDate", None)
                                if mod_date:
                                    mod_ts = mod_date.timestamp()
                            except Exception:
                                pass

                            cat, ext = classify_extension(name)
                            shell_item_path = str(getattr(entry, "Path", "") or virtual_path)
                            files.append(
                                FileItem(
                                    path=virtual_path,
                                    name=name,
                                    size_bytes=size_bytes,
                                    modified_ts=mod_ts,
                                    category=cat,
                                    extension=ext,
                                    backend_type=BackendType.MTP,
                                    backend_ref=shell_item_path,
                                    social_source=detect_social_source(virtual_path),
                                )
                            )
                            scanned += 1
                            if progress_cb and scanned % 25 == 0:
                                progress_cb(f"Scanning MTP: {name}", scanned, 0)
                    except Exception as exc:
                        errors.append(f"MTP entry skipped in {rel_dir}: {exc}")
        except Exception as exc:
            errors.append(f"MTP scan error: {exc}")
        finally:
            if initialized:
                pythoncom.CoUninitialize()

        if progress_cb:
            progress_cb(f"Found {len(files)} MTP files", len(files), len(files))
        return files, errors

    def _resolve_shell_item(self, shell, device_root_path: str, virtual_path: str, target_shell_path: str):
        """Find a live ShellFolderItem on the MTP device by walking or matching Path."""
        root_folder = self._find_device_folder(shell, device_root_path)
        if root_folder is None:
            return None
        parts = virtual_path.split("/")[1:]  # strip device display name
        current = root_folder
        for idx, part in enumerate(parts):
            found = None
            for entry in current.Items():
                if str(getattr(entry, "Name", "")) == part:
                    if idx == len(parts) - 1:
                        return entry
                    if bool(getattr(entry, "IsFolder", False)):
                        found = entry.GetFolder
                        break
            if found is None:
                return None
            current = found
        return None

    def ensure_local_copy(self, item: FileItem, cache_dir: str) -> str | None:
        if item.preview_path and os.path.exists(item.preview_path):
            return item.preview_path
        # Skip huge (>50 MB) or 0-byte MTP auto-copies to avoid Explorer USB transfer stalls/popups
        if item.size_bytes <= 0 or item.size_bytes > 50 * 1024 * 1024:
            return None

        os.makedirs(cache_dir, exist_ok=True)
        dest_dir = os.path.join(cache_dir, str(abs(hash(item.path))))
        os.makedirs(dest_dir, exist_ok=True)
        expected_dest = os.path.join(dest_dir, item.name)
        if os.path.exists(expected_dest) and os.path.getsize(expected_dest) > 0:
            item.preview_path = expected_dest
            return expected_dest

        with _MTP_TRANSFER_LOCK:
            initialized = False
            try:
                pythoncom.CoInitialize()
                initialized = True
                shell = win32com.client.Dispatch("Shell.Application")
                dest_ns = shell.NameSpace(dest_dir)
                if dest_ns is None:
                    return None

                for target in self.discover_targets():
                    if item.path.startswith(target.name + "/"):
                        shell_item = self._resolve_shell_item(
                            shell, target.root_path, item.path, str(item.backend_ref or "")
                        )
                        if shell_item is not None:
                            dest_ns.CopyHere(shell_item, SILENT_COPY_FLAGS)
                            for _ in range(30):
                                if os.path.exists(expected_dest) and os.path.getsize(expected_dest) > 0:
                                    item.preview_path = expected_dest
                                    return expected_dest
                                written = [p for p in Path(dest_dir).iterdir() if p.is_file() and p.stat().st_size > 0]
                                if written:
                                    item.preview_path = str(written[0])
                                    return item.preview_path
                                time.sleep(0.1)
                return None
            except Exception:
                return None
            finally:
                if initialized:
                    pythoncom.CoUninitialize()

    def delete_files(
        self,
        items: list[FileItem],
        use_recycle_bin: bool = True,
        progress_cb: ProgressCallback | None = None,
    ) -> DeleteResult:
        deleted: list[str] = []
        failed: list[tuple[str, str]] = []
        freed = 0
        total = len(items)
        initialized = False

        try:
            pythoncom.CoInitialize()
            initialized = True
            shell = win32com.client.Dispatch("Shell.Application")
            targets = self.discover_targets()

            for idx, item in enumerate(items, start=1):
                if progress_cb:
                    progress_cb(f"Deleting from phone: {item.name}", idx, total)
                resolved = None
                for target in targets:
                    if item.path.startswith(target.name + "/"):
                        resolved = self._resolve_shell_item(
                            shell, target.root_path, item.path, str(item.backend_ref or "")
                        )
                        if resolved is not None:
                            break
                if resolved is None:
                    failed.append((item.path, "Item not found on connected MTP device"))
                    continue
                try:
                    resolved.InvokeVerb("delete")
                    deleted.append(item.path)
                    freed += item.size_bytes
                except Exception as exc:
                    failed.append((item.path, str(exc)))
        finally:
            if initialized:
                pythoncom.CoUninitialize()

        return DeleteResult(
            requested_count=total,
            deleted_paths=deleted,
            failed_items=failed,
            freed_bytes=freed,
            used_recycle_bin=False,  # MTP devices delete directly on phone storage
        )
