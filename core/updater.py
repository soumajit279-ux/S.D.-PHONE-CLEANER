"""Windows 11 automatic update checker, standalone Desktop App installer, and 1-click updater."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Callable

try:
    import requests as _requests
except ImportError:
    _requests = None

APP_VERSION = "4.3.21"
VERSION_JSON_URL = "https://raw.githubusercontent.com/soumajit279-ux/S.D.-PHONE-CLEANER/main/version.json"
REPO_ZIP_URL = "https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/archive/refs/heads/main.zip"
WIN_EXE_URL = "https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/download/v1.0/S.D.PHONE_CLEANER_Windows11_App.exe"


@dataclass
class WinUpdateInfo:
    latest_version: str
    title: str
    notes: str
    zip_url: str
    exe_url: str = WIN_EXE_URL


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
                exe_url=str(data.get("win_exe_url", WIN_EXE_URL)),
            )
        return None
    except Exception:
        return None


def _create_windows_shortcuts(target_exe_or_bat: Path, icon_path: Path, args: str = "") -> bool:
    """Create Start Menu and Desktop .lnk shortcuts for S.D.PHONE CLEANER on Windows."""
    if os.name != "nt":
        return False
    desktop = Path.home() / "Desktop"
    start_programs = Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    links = [desktop / "S.D.PHONE CLEANER.lnk", start_programs / "S.D.PHONE CLEANER.lnk"]
    ps_lines = ["$ws = New-Object -ComObject WScript.Shell;"]
    for lnk in links:
        lnk.parent.mkdir(parents=True, exist_ok=True)
        ps_lines.append(
            f'$s = $ws.CreateShortcut("{str(lnk)}"); '
            f'$s.TargetPath = "{str(target_exe_or_bat)}"; '
            f'$s.Arguments = "{args}"; '
            f'$s.WorkingDirectory = "{str(target_exe_or_bat.parent)}"; '
            f'$s.IconLocation = "{str(icon_path)},0"; '
            '$s.Description = "S.D.PHONE CLEANER — Smart Storage & AI Security Manager"; '
            '$s.Save();'
        )
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", " ".join(ps_lines)],
            timeout=15,
            capture_output=True,
            creationflags=flags,
        )
        return res.returncode == 0
    except Exception:
        return False


def _register_windows_app_entry(target_exe: Path, icon_path: Path) -> None:
    """Register HKCU Uninstall metadata so S.D.PHONE CLEANER appears in Control Panel, Installed Apps & Search."""
    if os.name != "nt":
        return
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SDPhoneCleaner"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, "S.D.PHONE CLEANER")
            winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
            winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, "S.D.PHONE CLEANER")
            winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, f"{str(icon_path)},0")
            winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, str(target_exe.parent))
            winreg.SetValueEx(
                k,
                "UninstallString",
                0,
                winreg.REG_SZ,
                f'powershell -NoProfile -Command "Remove-Item -Force -ErrorAction SilentlyContinue \'{str(target_exe)}\'; Remove-Item -Recurse -Force -ErrorAction SilentlyContinue \'{str(target_exe.parent)}\'; Remove-Item -Path \'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\SDPhoneCleaner\' -ErrorAction SilentlyContinue"',
            )
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
    except Exception:
        pass


def _http_download_to_file(
    url: str,
    dest_path: Path,
    timeout: int = 180,
    progress_cb: Callable[[int, int, int], None] | None = None,
    attempts: int = 2,
) -> tuple[bool, int, str]:
    """Stream a large asset to disk using 4x parallel HTTP Range workers (when supported) with 512 KB chunk fallback."""
    headers = {
        "User-Agent": "SD-PHONE-CLEANER",
        "Accept-Encoding": "identity",
        "Cache-Control": "no-cache, no-store",
        "Pragma": "no-cache",
    }
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest_path.with_name(dest_path.name + ".part")
    last_err = "Download failed"
    chunk_bytes = 524288  # 512 KB buffers for high-throughput disk writes

    for attempt in range(max(1, attempts)):
        downloaded = 0
        total = 0
        last_pct = -1
        last_emit_bytes = 0
        try:
            if part_path.exists():
                part_path.unlink()

            if _requests is not None:
                sess = _requests.Session()
                sess.headers.update(headers)
                try:
                    # Probe final URL, total bytes, and HTTP Range support for multi-connection speedup
                    head_total = 0
                    accept_ranges = ""
                    final_url = url
                    try:
                        hr = sess.head(url, timeout=12, allow_redirects=True)
                        final_url = hr.url or url
                        if hr.status_code < 400:
                            accept_ranges = str(hr.headers.get("Accept-Ranges", "")).lower()
                            try:
                                head_total = int(hr.headers.get("Content-Length") or 0)
                            except (TypeError, ValueError):
                                head_total = 0
                    except Exception:
                        pass

                    if "bytes" in accept_ranges and head_total >= 2_000_000:
                        total = head_total
                        with open(part_path, "wb") as pre_f:
                            pre_f.truncate(total)
                        prog_lock = threading.Lock()
                        workers = 4
                        part_sz = (total + workers - 1) // workers
                        ranges = [
                            (i * part_sz, min(total - 1, (i + 1) * part_sz - 1))
                            for i in range(workers)
                            if i * part_sz <= total - 1
                        ]

                        def _fetch_range(r_start: int, r_end: int) -> None:
                            nonlocal downloaded, last_pct, last_emit_bytes
                            r_hdrs = {**headers, "Range": f"bytes={r_start}-{r_end}"}
                            local_s = _requests.Session()
                            local_s.headers.update(r_hdrs)
                            try:
                                with local_s.get(final_url, timeout=(15, timeout), stream=True) as resp:
                                    if resp.status_code not in (200, 206):
                                        raise RuntimeError(f"Range HTTP {resp.status_code}")
                                    pos = r_start
                                    with open(part_path, "r+b") as wf:
                                        wf.seek(pos)
                                        for chunk in resp.iter_content(chunk_size=chunk_bytes):
                                            if not chunk:
                                                continue
                                            wf.write(chunk)
                                            clen = len(chunk)
                                            pos += clen
                                            with prog_lock:
                                                downloaded += clen
                                                if progress_cb is not None:
                                                    pct = min(100, int((downloaded * 100) / total))
                                                    if pct != last_pct or (downloaded - last_emit_bytes >= 524288):
                                                        last_pct = pct
                                                        last_emit_bytes = downloaded
                                                        progress_cb(pct, downloaded, total)
                            finally:
                                local_s.close()

                        try:
                            with ThreadPoolExecutor(max_workers=len(ranges)) as pool:
                                futs = [pool.submit(_fetch_range, rs, re_) for rs, re_ in ranges]
                                for f in futs:
                                    f.result()
                            if downloaded >= total and part_path.stat().st_size == total:
                                if progress_cb is not None:
                                    progress_cb(100, total, total)
                                os.replace(part_path, dest_path)
                                return True, total, ""
                        except Exception:
                            # Reset & fall back seamlessly to single-stream download below
                            downloaded = 0
                            last_pct = -1
                            last_emit_bytes = 0
                            if part_path.exists():
                                part_path.unlink()

                    with sess.get(url, timeout=(15, timeout), stream=True) as resp:
                        if resp.status_code != 200:
                            last_err = f"HTTP {resp.status_code}"
                            continue
                        try:
                            total = int(resp.headers.get("Content-Length") or 0)
                        except (TypeError, ValueError):
                            total = 0
                        with open(part_path, "wb") as fh:
                            for chunk in resp.iter_content(chunk_size=chunk_bytes):
                                if not chunk:
                                    continue
                                fh.write(chunk)
                                downloaded += len(chunk)
                                if progress_cb is not None:
                                    pct = min(100, int((downloaded * 100) / total)) if total > 0 else 0
                                    if (total > 0 and pct != last_pct) or (downloaded - last_emit_bytes >= 262144):
                                        last_pct = pct
                                        last_emit_bytes = downloaded
                                        progress_cb(pct, downloaded, total)
                finally:
                    sess.close()
            else:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    status = int(getattr(resp, "status", 200))
                    if status != 200:
                        last_err = f"HTTP {status}"
                        continue
                    try:
                        total = int(resp.headers.get("Content-Length") or 0)
                    except (TypeError, ValueError):
                        total = 0
                    with open(part_path, "wb") as fh:
                        while True:
                            chunk = resp.read(chunk_bytes)
                            if not chunk:
                                break
                            fh.write(chunk)
                            downloaded += len(chunk)
                            if progress_cb is not None:
                                pct = min(100, int((downloaded * 100) / total)) if total > 0 else 0
                                if (total > 0 and pct != last_pct) or (downloaded - last_emit_bytes >= 262144):
                                    last_pct = pct
                                    last_emit_bytes = downloaded
                                    progress_cb(pct, downloaded, total)
            if downloaded <= 0 or (total > 0 and downloaded < total):
                last_err = f"Incomplete download ({downloaded}/{total} bytes)"
                continue
            if progress_cb is not None:
                progress_cb(100, downloaded, total or downloaded)
            os.replace(part_path, dest_path)
            return True, downloaded, ""
        except Exception as exc:
            last_err = str(exc) or f"Attempt {attempt + 1} failed"
            time.sleep(0.6)
        finally:
            try:
                if part_path.exists():
                    part_path.unlink()
            except OSError:
                pass
    return False, 0, last_err


def install_as_windows_app(
    app_root: str | Path,
    icon_path: str | Path | None = None,
    progress_cb: Callable[[int, int, int], None] | None = None,
) -> tuple[bool, str, Path | None]:
    """Download standalone Windows .exe (or pin current launcher) to %LOCALAPPDATA% + Desktop, Start Menu & Apps."""
    install_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "S.D.PHONE CLEANER"
    install_dir.mkdir(parents=True, exist_ok=True)
    exe_dest = install_dir / "S.D.PHONE_CLEANER.exe"

    from assets.generate_icon import generate_app_icons

    _, gen_ico = generate_app_icons(install_dir)
    ico_path = Path(icon_path) if (icon_path and Path(icon_path).exists()) else Path(gen_ico)

    # Copy running frozen exe OR fetch latest official Windows 11 App .exe from GitHub
    if getattr(sys, "frozen", False):
        cur_exe = Path(sys.executable)
        if cur_exe.resolve() != exe_dest.resolve():
            shutil.copy2(cur_exe, exe_dest)
        _create_windows_shortcuts(exe_dest, ico_path)
        _register_windows_app_entry(exe_dest, ico_path)
        return True, f"Installed Windows App cleanly to Desktop, Start Menu & Installed Apps!\nPath: {exe_dest}", exe_dest

    try:
        dl_src = WIN_EXE_URL
        try:
            st_v, raw_v = _http_get_bytes(f"{VERSION_JSON_URL}?cb={int(time.time())}", timeout=8)
            if st_v == 200:
                vj = json.loads(raw_v.decode("utf-8"))
                if vj.get("win_exe_url"):
                    dl_src = str(vj["win_exe_url"])
        except Exception:
            pass
        tmp = exe_dest.with_name("S.D.PHONE_CLEANER_new.exe")
        ok_dl, dl_bytes, _err = _http_download_to_file(dl_src, tmp, timeout=180, progress_cb=progress_cb)
        if ok_dl and dl_bytes > 5_000_000 and tmp.exists():
            with open(tmp, "rb") as chk:
                hdr = chk.read(2)
            if hdr == b"MZ":
                os.replace(tmp, exe_dest)
                _create_windows_shortcuts(exe_dest, ico_path)
                _register_windows_app_entry(exe_dest, ico_path)
                return (
                    True,
                    f"Converted & Installed standalone Windows 11 App!\nDesktop, Start Menu & Control Panel entries created.\nLocation: {exe_dest}",
                    exe_dest,
                )
        if tmp.exists():
            tmp.unlink()
    except Exception:
        pass

    # Fallback: pin current portable installation directly via pythonw.exe as Desktop/Start Menu App!
    root = Path(app_root)
    pyw = Path(sys.executable).with_name("pythonw.exe")
    target_bin = pyw if pyw.exists() else Path(sys.executable)
    app_py = root / "app.py"
    if app_py.exists():
        _create_windows_shortcuts(target_bin, ico_path, args=f'"{app_py}"')
        _register_windows_app_entry(target_bin, ico_path)
        return (
            True,
            f"Pinned S.D.PHONE CLEANER App shortcut cleanly to Windows Desktop & Start Menu!\nApp location: {app_py}",
            None,
        )
    return False, "Could not locate app launcher.", None


def download_and_apply_update(
    zip_url: str,
    app_root: str | Path,
    exe_url: str | None = None,
    progress_cb: Callable[[int, int, int], None] | None = None,
) -> tuple[bool, str]:
    """Download latest Windows 11 update (streaming chunked download + lock-safe .exe self-replace or portable ZIP)."""
    if getattr(sys, "frozen", False):
        cur_exe = Path(sys.executable)
        dl_url = exe_url or WIN_EXE_URL
        try:
            new_exe = cur_exe.with_name("S.D.PHONE_CLEANER_upd.exe")
            ok_dl, dl_bytes, dl_err = _http_download_to_file(dl_url, new_exe, timeout=180, progress_cb=progress_cb)
            if not ok_dl or dl_bytes < 5_000_000 or not new_exe.exists():
                return False, f"Incomplete app update download ({dl_err}, {dl_bytes} bytes)."
            with open(new_exe, "rb") as chk:
                hdr = chk.read(2)
            if hdr != b"MZ":
                try:
                    new_exe.unlink()
                except OSError:
                    pass
                return False, "Downloaded Windows update package failed signature header validation."
            old_pid = os.getpid()
            bat = Path(tempfile.gettempdir()) / f"sd_swap_{old_pid}.bat"
            bat.write_text(
                "@echo off\n"
                "setlocal\n"
                f'attrib -r "{cur_exe}" >nul 2>&1\n'
                "for /l %%i in (1,1,45) do (\n"
                "  if %%i==12 taskkill /F /PID " + str(old_pid) + " >nul 2>&1\n"
                f'  move /y "{new_exe}" "{cur_exe}" >nul 2>&1 && goto :replaced\n'
                "  timeout /t 1 /nobreak >nul\n"
                ")\n"
                f'if exist "{new_exe}" start "" "{new_exe}"\n'
                "goto :cleanup\n"
                ":replaced\n"
                f'start "" "{cur_exe}"\n'
                ":cleanup\n"
                'del "%~f0"\n',
                encoding="utf-8",
            )
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(["cmd", "/c", str(bat)], creationflags=flags)
            return True, "__RESTARTING_FROZEN_EXE__"
        except Exception as exc:
            return False, f"Update error: {exc}"

    root = Path(app_root)
    tmp_zip = Path(tempfile.gettempdir()) / f"sd_update_{os.getpid()}.zip"
    try:
        ok_dl, dl_bytes, dl_err = _http_download_to_file(zip_url, tmp_zip, timeout=90, progress_cb=progress_cb)
        if not ok_dl or dl_bytes < 10_000 or not tmp_zip.exists():
            return False, f"Download failed ({dl_err})"

        updated_count = 0
        with zipfile.ZipFile(tmp_zip, "r") as zf:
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
    finally:
        try:
            if tmp_zip.exists():
                tmp_zip.unlink()
        except OSError:
            pass
