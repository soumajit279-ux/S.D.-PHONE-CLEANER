"""Optional Android Debug Bridge (ADB) backend.

Uses official Google ADB commands without installing any APK on the phone,
so Google Play Protect and OEM security systems will not block it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from core.backends.base import CancelCheck, ProgressCallback, StorageBackend
from core.classifier import classify_extension, detect_social_source
from core.models import BackendType, DeleteResult, DeviceTarget, FileItem


def find_adb_executable() -> str | None:
    """Locate adb.exe on PATH or standard Android SDK locations."""
    found = shutil.which("adb")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe",
        Path(__file__).resolve().parents[2] / "platform-tools" / "adb.exe",
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


class ADBStorageBackend(StorageBackend):
    """Scans /sdcard on ADB-authorized Android devices."""

    def __init__(self) -> None:
        self.adb_path = find_adb_executable()

    def _run_adb(self, args: list[str], timeout: int = 15) -> subprocess.CompletedProcess[str] | None:
        if not self.adb_path:
            return None
        try:
            return subprocess.run(
                [self.adb_path, *args],
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            return None

    def discover_targets(self) -> list[DeviceTarget]:
        self.adb_path = find_adb_executable()
        if not self.adb_path:
            return []
        res = self._run_adb(["devices", "-l"], timeout=5)
        if not res or res.returncode != 0:
            return []

        targets: list[DeviceTarget] = []
        for line in res.stdout.splitlines()[1:]:
            line = line.strip()
            if not line or "\t" not in line and " " not in line:
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                serial = parts[0]
                model = serial
                for token in parts[2:]:
                    if token.startswith("model:"):
                        model = token.split(":", 1)[1].replace("_", " ")
                        break
                total_b, free_b = self._query_storage_space(serial)
                targets.append(
                    DeviceTarget(
                        id=f"adb:{serial}",
                        name=f"{model} (ADB USB)",
                        backend_type=BackendType.ADB,
                        root_path="/sdcard",
                        subtitle=f"Authorized Android ADB • Serial {serial}",
                        total_bytes=total_b,
                        free_bytes=free_b,
                        handle=serial,
                    )
                )
        return targets

    def _query_storage_space(self, serial: str) -> tuple[int, int]:
        res = self._run_adb(["-s", serial, "shell", "df", "-k", "/sdcard"], timeout=5)
        if not res or res.returncode != 0:
            return 0, 0
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if len(lines) >= 2:
            cols = lines[-1].split()
            if len(cols) >= 4 and cols[1].isdigit() and cols[3].isdigit():
                return int(cols[1]) * 1024, int(cols[3]) * 1024
        return 0, 0

    def scan_files(
        self,
        target: DeviceTarget,
        progress_cb: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> tuple[list[FileItem], list[str]]:
        serial = str(target.handle or "")
        if not serial or not self.adb_path:
            return [], ["ADB device unavailable"]

        if progress_cb:
            progress_cb("Listing phone files via ADB...", 0, 0)

        # Toybox stat/find on modern Android skips slow Android/data, Android/obb, and .thumbnails while keeping Android/media (WhatsApp/Insta)
        cmd = [
            "-s",
            serial,
            "shell",
            "find /sdcard \\( -path '/sdcard/Android/data' -o -path '/sdcard/Android/obb' -o -path '*/.thumbnails' -o -path '*/.cache' -o -path '*/.Trash' \\) -prune -o -type f -exec stat -c '%s|%Y|%n' {} + 2>/dev/null",
        ]
        res = self._run_adb(cmd, timeout=120)
        if not res:
            return [], ["ADB command timed out or failed"]

        files: list[FileItem] = []
        errors: list[str] = []
        for idx, line in enumerate(res.stdout.splitlines(), start=1):
            if cancel_check and cancel_check():
                break
            parts = line.split("|", 2)
            if len(parts) != 3:
                continue
            try:
                size_b = int(parts[0])
                mtime = float(parts[1])
                remote_path = parts[2].strip()
                name = remote_path.rsplit("/", 1)[-1]
                cat, ext = classify_extension(name)
                files.append(
                    FileItem(
                        path=remote_path,
                        name=name,
                        size_bytes=size_b,
                        modified_ts=mtime,
                        category=cat,
                        extension=ext,
                        backend_type=BackendType.ADB,
                        backend_ref=serial,
                        social_source=detect_social_source(remote_path),
                    )
                )
                if progress_cb and idx % 100 == 0:
                    progress_cb(f"Scanning ADB: {name}", idx, 0)
            except ValueError:
                continue

        if progress_cb:
            progress_cb(f"Found {len(files)} phone files", len(files), len(files))
        return files, errors

    def compute_remote_sha256(self, serial: str, remote_paths: list[str]) -> dict[str, str]:
        """Compute SHA-256 directly on the Android phone via adb shell sha256sum."""
        hashes: dict[str, str] = {}
        if not self.adb_path or not remote_paths:
            return hashes
        batch_size = 25
        for i in range(0, len(remote_paths), batch_size):
            batch = remote_paths[i : i + batch_size]
            quoted = " ".join(f'"{p.replace(chr(34), chr(92) + chr(34))}"' for p in batch)
            res = self._run_adb(["-s", serial, "shell", f"sha256sum {quoted}"], timeout=60)
            if res and res.stdout:
                for line in res.stdout.splitlines():
                    parts = line.strip().split(None, 1)
                    if len(parts) == 2 and len(parts[0]) == 64:
                        hashes[parts[1].strip()] = parts[0].lower()
        return hashes

    def ensure_local_copy(self, item: FileItem, cache_dir: str) -> str | None:
        if item.preview_path and os.path.exists(item.preview_path):
            return item.preview_path
        if not self.adb_path or not item.backend_ref:
            return None
        os.makedirs(cache_dir, exist_ok=True)
        local_path = os.path.join(cache_dir, f"{abs(hash(item.path))}_{item.name}")
        if os.path.exists(local_path):
            item.preview_path = local_path
            return local_path
        res = self._run_adb(["-s", str(item.backend_ref), "pull", item.path, local_path], timeout=30)
        if res and res.returncode == 0 and os.path.exists(local_path):
            item.preview_path = local_path
            return local_path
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
                progress_cb(f"Deleting via ADB: {item.name}", idx, total)
            serial = str(item.backend_ref or "")
            if not serial:
                failed.append((item.path, "Missing ADB device serial"))
                continue
            escaped = item.path.replace('"', '\\"')
            res = self._run_adb(["-s", serial, "shell", f'rm -f "{escaped}"'], timeout=15)
            if res and res.returncode == 0:
                deleted.append(item.path)
                freed += item.size_bytes
            else:
                err = res.stderr.strip() if res and res.stderr else "ADB delete failed"
                failed.append((item.path, err))

        return DeleteResult(
            requested_count=total,
            deleted_paths=deleted,
            failed_items=failed,
            freed_bytes=freed,
            used_recycle_bin=False,
        )
