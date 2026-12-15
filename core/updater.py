"""Windows 11 automatic update checker and one-click updater for S.D.PHONE CLEANER."""

from __future__ import annotations

import io
import os
import shutil
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
import requests

APP_VERSION = "4.3.7"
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


def check_windows_update(current_version: str = APP_VERSION, timeout: int = 6) -> WinUpdateInfo | None:
    """Return WinUpdateInfo if GitHub main has a newer version, else None."""
    try:
        cache_bust = f"{VERSION_JSON_URL}?cb={int(time.time())}"
        resp = requests.get(
            cache_bust,
            timeout=timeout,
            headers={"User-Agent": "SD-PHONE-CLEANER", "Cache-Control": "no-cache, no-store", "Pragma": "no-cache"},
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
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
        resp = requests.get(zip_url, timeout=45, headers={"User-Agent": "SD-PHONE-CLEANER"})
        if resp.status_code != 200:
            return False, f"Download failed (HTTP {resp.status_code})"

        updated_count = 0
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            members = zf.namelist()
            if not members:
                return False, "Empty update archive"
            top_prefix = members[0].split("/")[0] + "/"
            for member in members:
                if member.endswith("/") or not member.startswith(top_prefix):
                    continue
                rel = member[len(top_prefix) :]
                if not rel or rel.startswith(".git"):
                    continue
                dest = root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                updated_count += 1
        return True, f"Updated {updated_count} files successfully! Please restart the app to use the new features."
    except Exception as exc:
        return False, f"Update error: {exc}"
