"""Windows 11 automatic update checker and one-click updater for S.D.PHONE CLEANER."""

from __future__ import annotations

import io
import json
import os
import shutil
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

try:
    import requests as _requests
except ImportError:
    _requests = None

APP_VERSION = "4.3.10"
VERSION_JSON_URL = "https://raw.githubusercontent.com/soumajit279-ux/S.D.-PHONE-CLEANER/main/version.json"
REPO_ZIP_URL = "https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/archive/refs/heads/main.zip"


@dataclass
class WinUpdateInfo:
    latest_version: str
    title: str
    notes: str
    zip_url: str


def _parse_semver(v: str) -> tuple[int, ...]:
    nums = []
    for part in v.strip().lstrip("v").split("."):
        try:
            nums.append(int(part))
        except ValueError:
            nums.append(0)
    return tuple(nums)


def _http_get_bytes(url: str, timeout: int = 10) -> tuple[int, bytes]:
    headers = {"User-Agent": "SD-PHONE-CLEANER", "Cache-Control": "no-cache, no-store", "Pragma": "no-cache"}
    if _requests is not None:
        resp = _requests.get(url, timeout=timeout, headers=headers)
        return resp.status_code, resp.content
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(getattr(resp, "status", 200)), resp.read()


def check_windows_update(current_version: str = APP_VERSION, timeout: int = 6) -> WinUpdateInfo | None:
    """Return WinUpdateInfo if GitHub main has a newer version, else None."""
    try:
        cache_bust = f"{VERSION_JSON_URL}?cb={int(time.time())}"
        status, raw = _http_get_bytes(cache_bust, timeout=timeout)
        if status != 200:
            return None
        data = json.loads(raw.decode("utf-8"))
        latest = str(data.get("version", "")).strip()
        if not latest:
            return None
        if _parse_semver(latest) > _parse_semver(current_version):
            return WinUpdateInfo(
                latest_version=latest,
                title=str(data.get("title", f"S.D.PHONE CLEANER v{latest}")),
                notes=str(data.get("notes", "")),
                zip_url=str(data.get("zip_url", REPO_ZIP_URL)),
            )
        return None
    except Exception:
        return None


def download_and_apply_update(zip_url: str, app_root: str | Path) -> tuple[bool, str]:
    """Download latest Windows 11 archive from GitHub and update local files safely."""
    root = Path(app_root)
    try:
        status, raw_zip = _http_get_bytes(zip_url, timeout=45)
        if status != 200:
            return False, f"Download failed (HTTP {status})"

        updated_count = 0
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
            members = [m for m in zf.namelist() if m and not m.endswith("/")]
            if not members:
                return False, "Empty update archive"
            first_root = members[0].split("/", 1)[0]
            has_single_top_dir = "/" in members[0] and all(m.startswith(first_root + "/") for m in members)
            top_prefix = (first_root + "/") if has_single_top_dir else ""
            for member in members:
                rel = member[len(top_prefix) :] if top_prefix else member
                if not rel or rel.startswith(".git"):
                    continue
                dest = root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp_dest = dest.with_name(dest.name + ".upd_tmp")
                with zf.open(member) as src, open(tmp_dest, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                os.replace(tmp_dest, dest)
                updated_count += 1
        if updated_count == 0:
            return False, "Update archive contained no matching files."
        try:
            import subprocess
            import sys

            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--quiet", "--no-input", "edge-tts", "sounddevice", "SpeechRecognition"],
                timeout=90,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
        except Exception:
            pass
        return True, f"Updated {updated_count} files successfully! Click Yes to restart the updated app."
    except Exception as exc:
        return False, f"Update error: {exc}"
