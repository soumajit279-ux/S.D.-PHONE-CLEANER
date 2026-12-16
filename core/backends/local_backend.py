"""Local folder, SD card, and USB drive storage backend."""

from __future__ import annotations

import os
from pathlib import Path
import psutil
from send2trash import send2trash

from core.backends.base import CancelCheck, ProgressCallback, StorageBackend
from core.classifier import classify_extension, detect_social_source
from core.models import BackendType, DeleteResult, DeviceTarget, FileItem


SKIP_DIRS = {
    "$recycle.bin",
    "$sysreset",
    "system volume information",
    "windows",
    "windows.old",
    "windowsapps",
    "$windows.~bt",
    "$winreagent",
    "config.msi",
    "recovery",
    "program files",
    "program files (x86)",
    "programdata",
    "appdata",
    "android",
    "scoop",
    "miniconda3",
    "anaconda3",
    "node_modules",
    "site-packages",
    ".venv",
    "venv",
    ".gradle",
    ".npm",
    ".cache",
    ".git",
    "__pycache__",
    "__macosx",
    "msocache",
    "perflogs",
    "dist",
    "build",
    "target",
}

PERSONAL_SUBFOLDERS = ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music")


class LocalStorageBackend(StorageBackend):
    """Scans local folders, removable SD cards, and USB drives on Windows 11."""

    def discover_targets(self) -> list[DeviceTarget]:
        targets: list[DeviceTarget] = []
        # Add User Home personal folder first so default scan is fast & safe
        home_dir = str(Path.home())
        if os.path.isdir(home_dir):
            try:
                usage = psutil.disk_usage(home_dir)
                targets.append(
                    DeviceTarget(
                        id=f"local_personal:{home_dir}",
                        name="My Personal Folders (Downloads, Photos, Videos)",
                        backend_type=BackendType.LOCAL,
                        root_path=home_dir,
                        subtitle=f"Fast Smart Scan • {home_dir}",
                        total_bytes=usage.total,
                        free_bytes=usage.free,
                    )
                )
            except OSError:
                pass

        removable_targets: list[DeviceTarget] = []
        disk_targets: list[DeviceTarget] = []
        try:
            for part in psutil.disk_partitions(all=False):
                opts_lower = (part.opts or "").lower()
                is_removable = "removable" in opts_lower
                mount = part.mountpoint
                try:
                    usage = psutil.disk_usage(mount)
                except OSError:
                    continue

                if is_removable:
                    label = f"Removable Drive ({mount.rstrip('\\')})"
                    subtitle = f"SD Card / USB Storage • {part.fstype or 'Storage'}"
                    removable_targets.append(
                        DeviceTarget(
                            id=f"local:{mount}",
                            name=label,
                            backend_type=BackendType.LOCAL,
                            root_path=mount,
                            subtitle=subtitle,
                            total_bytes=usage.total,
                            free_bytes=usage.free,
                        )
                    )
                else:
                    label = f"PC Drive ({mount.rstrip('\\')})"
                    subtitle = f"Local Disk ({part.fstype or 'NTFS'}) • Skips OS/AppData"
                    disk_targets.append(
                        DeviceTarget(
                            id=f"local:{mount}",
                            name=label,
                            backend_type=BackendType.LOCAL,
                            root_path=mount,
                            subtitle=subtitle,
                            total_bytes=usage.total,
                            free_bytes=usage.free,
                        )
                    )
        except Exception:
            pass
        return removable_targets + targets + disk_targets

    @staticmethod
    def create_folder_target(folder_path: str, name: str | None = None) -> DeviceTarget:
        """Create a DeviceTarget pointing to any user-selected folder or phone backup."""
        norm = os.path.abspath(folder_path)
        total_b = 0
        free_b = 0
        try:
            usage = psutil.disk_usage(norm)
            total_b = usage.total
            free_b = usage.free
        except OSError:
            pass
        display = name or f"Folder: {Path(norm).name or norm}"
        return DeviceTarget(
            id=f"local:{norm}",
            name=display,
            backend_type=BackendType.LOCAL,
            root_path=norm,
            subtitle=f"Local / SD Folder • {norm}",
            total_bytes=total_b,
            free_bytes=free_b,
        )

    def scan_files(
        self,
        target: DeviceTarget,
        progress_cb: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> tuple[list[FileItem], list[str]]:
        files: list[FileItem] = []
        errors: list[str] = []
        root = target.root_path

        if not os.path.exists(root):
            return [], [f"Path not found: {root}"]

        scanned_count = 0
        if target.id.startswith("local_personal:"):
            sub_roots = [os.path.join(root, d) for d in PERSONAL_SUBFOLDERS if os.path.isdir(os.path.join(root, d))]
            stack = sub_roots if sub_roots else [root]
            # Include direct media/files in root without recursing into hidden/dev trees
            if sub_roots:
                try:
                    with os.scandir(root) as top_entries:
                        for entry in top_entries:
                            if entry.is_file(follow_symlinks=False):
                                st = entry.stat(follow_symlinks=False)
                                cat, ext = classify_extension(entry.name)
                                files.append(
                                    FileItem(
                                        path=entry.path,
                                        name=entry.name,
                                        size_bytes=st.st_size,
                                        modified_ts=st.st_mtime,
                                        category=cat,
                                        extension=ext,
                                        backend_type=BackendType.LOCAL,
                                        preview_path=entry.path,
                                        social_source=detect_social_source(entry.path),
                                    )
                                )
                                scanned_count += 1
                except (PermissionError, OSError):
                    pass
        else:
            stack = [root]

        while stack:
            if cancel_check and cancel_check():
                break
            current_dir = stack.pop()
            try:
                with os.scandir(current_dir) as entries:
                    for entry in entries:
                        if cancel_check and cancel_check():
                            break
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                if entry.name.startswith(".") or entry.name.lower() in SKIP_DIRS:
                                    continue
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False):
                                st = entry.stat(follow_symlinks=False)
                                cat, ext = classify_extension(entry.name)
                                item = FileItem(
                                    path=entry.path,
                                    name=entry.name,
                                    size_bytes=st.st_size,
                                    modified_ts=st.st_mtime,
                                    category=cat,
                                    extension=ext,
                                    backend_type=BackendType.LOCAL,
                                    preview_path=entry.path,
                                    social_source=detect_social_source(entry.path),
                                )
                                files.append(item)
                                scanned_count += 1
                                if progress_cb and scanned_count % 50 == 0:
                                    progress_cb(f"Scanning: {entry.name}", scanned_count, 0)
                        except (PermissionError, OSError) as exc:
                            errors.append(f"Skipped {entry.path}: {exc}")
            except (PermissionError, OSError) as exc:
                errors.append(f"Cannot open {current_dir}: {exc}")

        if progress_cb:
            progress_cb(f"Found {len(files)} files", len(files), len(files))
        return files, errors

    def ensure_local_copy(self, item: FileItem, cache_dir: str) -> str | None:
        if os.path.exists(item.path):
            return item.path
        return None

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

        for idx, item in enumerate(items, start=1):
            if progress_cb:
                progress_cb(f"Deleting {item.name}...", idx, total)
            try:
                norm_path = os.path.normpath(item.path)
                if not os.path.exists(norm_path):
                    failed.append((item.path, "File no longer exists"))
                    continue
                if use_recycle_bin:
                    send2trash(norm_path)
                else:
                    os.remove(norm_path)
                deleted.append(item.path)
                freed += item.size_bytes
            except Exception as exc:
                failed.append((item.path, str(exc)))

        return DeleteResult(
            requested_count=total,
            deleted_paths=deleted,
            failed_items=failed,
            freed_bytes=freed,
            used_recycle_bin=use_recycle_bin,
        )
