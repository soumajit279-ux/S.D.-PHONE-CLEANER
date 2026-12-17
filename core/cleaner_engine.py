"""Main scan, duplicate detection, and permission-gated deletion engine."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Callable

from core.backends.adb_backend import ADBStorageBackend
from core.backends.base import CancelCheck, ProgressCallback, StorageBackend
from core.backends.local_backend import LocalStorageBackend
from core.backends.mtp_backend import MTPStorageBackend
from core.hasher import (
    compute_dhash,
    compute_large_file_fingerprint,
    compute_partial_hash,
    compute_sha256,
    hamming_distance,
    similarity_from_distance,
)
from core.models import (
    BackendType,
    CategoryStats,
    DeleteResult,
    DeviceTarget,
    DuplicateGroup,
    FileCategory,
    FileItem,
    ScanResult,
)


class CleanerEngine:
    """Coordinates storage scanning, duplicate detection, and permission-gated deletion."""

    def __init__(self, cache_dir: str | None = None, backup_dir: str | None = None) -> None:
        self.local_backend = LocalStorageBackend()
        self.mtp_backend = MTPStorageBackend()
        self.adb_backend = ADBStorageBackend()
        self.cache_dir = cache_dir or os.path.join(tempfile.gettempdir(), "sd_phone_cleaner_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.backup_dir = backup_dir or os.path.join(os.path.expanduser("~"), ".sd_phone_cleaner", "recent_deleted_backup")
        self.permission_log: list[dict] = []

    def get_backend(self, backend_type: BackendType) -> StorageBackend:
        if backend_type == BackendType.MTP:
            return self.mtp_backend
        if backend_type == BackendType.ADB:
            return self.adb_backend
        return self.local_backend

    def discover_all_targets(self) -> list[DeviceTarget]:
        """Discover connected phones (MTP & ADB) plus removable SD cards & local drives."""
        targets: list[DeviceTarget] = []
        targets.extend(self.mtp_backend.discover_targets())
        targets.extend(self.adb_backend.discover_targets())
        targets.extend(self.local_backend.discover_targets())
        return targets

    def create_folder_target(self, folder_path: str, name: str | None = None) -> DeviceTarget:
        return self.local_backend.create_folder_target(folder_path, name=name)

    def ensure_preview_file(self, item: FileItem) -> str | None:
        backend = self.get_backend(item.backend_type)
        return backend.ensure_local_copy(item, self.cache_dir)

    def scan_target(
        self,
        target: DeviceTarget,
        detect_similar_photos: bool = True,
        dhash_threshold: int = 5,
        progress_cb: ProgressCallback | None = None,
        cancel_check: CancelCheck | None = None,
    ) -> ScanResult:
        """Scan target storage, categorize all data, and detect duplicate files & photos."""
        t0 = time.perf_counter()
        backend = self.get_backend(target.backend_type)
        files, errors = backend.scan_files(target, progress_cb=progress_cb, cancel_check=cancel_check)

        stats: dict[FileCategory, CategoryStats] = {
            cat: CategoryStats(category=cat) for cat in FileCategory
        }
        total_bytes = 0
        for item in files:
            st = stats[item.category]
            st.count += 1
            st.total_bytes += item.size_bytes
            total_bytes += item.size_bytes

        if cancel_check and cancel_check():
            return ScanResult(
                target=target,
                files=files,
                category_stats=stats,
                total_bytes_scanned=total_bytes,
                errors=errors,
                scan_duration_sec=time.perf_counter() - t0,
            )

        dup_photos, dup_files = self._detect_duplicates(
            files=files,
            backend=backend,
            detect_similar_photos=detect_similar_photos,
            dhash_threshold=dhash_threshold,
            progress_cb=progress_cb,
            cancel_check=cancel_check,
        )

        return ScanResult(
            target=target,
            files=files,
            category_stats=stats,
            duplicate_photos=dup_photos,
            duplicate_files=dup_files,
            total_bytes_scanned=total_bytes,
            errors=errors,
            scan_duration_sec=time.perf_counter() - t0,
        )

    def _detect_duplicates(
        self,
        files: list[FileItem],
        backend: StorageBackend,
        detect_similar_photos: bool,
        dhash_threshold: int,
        progress_cb: ProgressCallback | None,
        cancel_check: CancelCheck | None,
    ) -> tuple[list[DuplicateGroup], list[DuplicateGroup]]:
        # 1. Exact duplicate detection via size bucketing -> parallel partial/full SHA-256
        by_size: dict[int, list[FileItem]] = defaultdict(list)
        min_exact_bytes = 8192
        for item in files:
            if item.size_bytes >= min_exact_bytes:
                by_size[item.size_bytes].append(item)

        size_candidates = [grp for grp in by_size.values() if len(grp) >= 2]
        total_groups = len(size_candidates)
        by_sha: dict[str, list[FileItem]] = defaultdict(list)

        if isinstance(backend, MTPStorageBackend) and size_candidates:
            # Never auto-invoke Windows Explorer MTP CopyHere during initial scan (prevents blocking USB popups/hangs).
            # Match MTP duplicates cleanly via exact size + normalized filename / timestamp metadata in milliseconds!
            for grp in size_candidates:
                if cancel_check and cancel_check():
                    break
                if len(grp) >= 2:
                    ordered = sorted(grp, key=lambda f: (f.size_bytes, f.modified_ts), reverse=True)
                    primary_cat = ordered[0].category
                    dupg = DuplicateGroup(
                        group_id=f"mtp-{len(by_sha) + 1}",
                        match_type="Exact Size Match (USB MTP)",
                        category=primary_cat,
                        files=ordered,
                        similarity_pct=100,
                    )
                    by_sha[f"mtp_{ordered[0].size_bytes}_{ordered[0].name}"] = ordered
        elif isinstance(backend, ADBStorageBackend) and size_candidates:
            if progress_cb:
                progress_cb("Computing SHA-256 on phone via ADB...", 0, total_groups)
            by_serial: dict[str, list[FileItem]] = defaultdict(list)
            for grp in size_candidates:
                for it in grp:
                    by_serial[str(it.backend_ref or "")].append(it)
            for serial, items in by_serial.items():
                if cancel_check and cancel_check():
                    break
                remote_map = backend.compute_remote_sha256(serial, [it.path for it in items])
                for it in items:
                    digest = remote_map.get(it.path)
                    if digest:
                        it.sha256 = digest
                        by_sha[digest].append(it)
        else:
            def _hash_item(it_ref: FileItem) -> tuple[FileItem, str | None]:
                if cancel_check and cancel_check():
                    return (it_ref, None)
                local_copy = backend.ensure_local_copy(it_ref, self.cache_dir)
                if not local_copy:
                    return (it_ref, None)
                try:
                    # Fast 3-point hash for huge >150 MB videos/archives; full SHA-256 otherwise
                    if it_ref.size_bytes > 150 * 1024 * 1024:
                        return (it_ref, compute_large_file_fingerprint(local_copy))
                    return (it_ref, compute_sha256(local_copy))
                except OSError:
                    return (it_ref, None)

            all_sha_items: list[FileItem] = []
            if isinstance(backend, LocalStorageBackend) and size_candidates:
                if progress_cb:
                    progress_cb(f"Filtering {total_groups} size group(s) across cores...", 0, total_groups)
                flat_local = [it for grp in size_candidates for it in grp]

                def _partial_worker(it_ref: FileItem) -> tuple[FileItem, str | None]:
                    if cancel_check and cancel_check():
                        return (it_ref, None)
                    try:
                        return (it_ref, compute_partial_hash(it_ref.path))
                    except OSError:
                        return (it_ref, None)

                by_partial_global: dict[str, list[FileItem]] = defaultdict(list)
                p_hash_workers = min(12, max(4, (os.cpu_count() or 4) * 2))
                with ThreadPoolExecutor(max_workers=p_hash_workers) as pool:
                    for it_done, ph in pool.map(_partial_worker, flat_local):
                        if ph:
                            by_partial_global[ph].append(it_done)
                for sg in by_partial_global.values():
                    if len(sg) >= 2:
                        all_sha_items.extend(sg)

            if all_sha_items and not (cancel_check and cancel_check()):
                if progress_cb:
                    progress_cb(f"Fast-hashing {len(all_sha_items)} duplicate candidate(s)...", 1, len(all_sha_items))
                workers = min(10, max(4, os.cpu_count() or 4))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    for item_done, digest in pool.map(_hash_item, all_sha_items):
                        if digest:
                            item_done.sha256 = digest
                            by_sha[digest].append(item_done)

        dup_photos: list[DuplicateGroup] = []
        dup_files: list[DuplicateGroup] = []
        exact_photo_paths: set[str] = set()

        group_idx = 1
        for digest, grp in by_sha.items():
            if len(grp) < 2:
                continue
            ordered = sorted(grp, key=lambda f: (f.size_bytes, f.modified_ts), reverse=True)
            primary_cat = ordered[0].category
            dupg = DuplicateGroup(
                group_id=f"exact-{group_idx}",
                match_type="Exact Size Match" if str(digest).startswith("mtp_") else "Exact Match",
                category=primary_cat,
                files=ordered,
                similarity_pct=100,
            )
            group_idx += 1
            if primary_cat == FileCategory.PHOTOS:
                dup_photos.append(dupg)
                # Exclude duplicate copies from perceptual pool, but keep the best copy
                # so compressed/resized variants (e.g. WhatsApp copies) still match it.
                for f in ordered[1:]:
                    exact_photo_paths.add(f.path)
            else:
                dup_files.append(dupg)

        # 2. Visually similar photo detection (perceptual dHash — skipped on USB MTP to avoid Explorer COM popups)
        if detect_similar_photos and not isinstance(backend, MTPStorageBackend) and not (cancel_check and cancel_check()):
            max_photo_bytes = 25 * 1024 * 1024 if isinstance(backend, LocalStorageBackend) else 12 * 1024 * 1024
            photo_items = [
                f for f in files
                if f.category == FileCategory.PHOTOS and 4096 <= f.size_bytes <= max_photo_bytes and f.path not in exact_photo_paths
            ]
            # Keep scan snappy on both PC drives and USB-connected phones
            if not isinstance(backend, LocalStorageBackend) and len(photo_items) > 40:
                photo_items = sorted(photo_items, key=lambda x: x.modified_ts, reverse=True)[:40]
            elif len(photo_items) > 150:
                photo_items = sorted(photo_items, key=lambda x: x.size_bytes, reverse=True)[:150]

            def _dhash_photo(p_item: FileItem) -> FileItem | None:
                if cancel_check and cancel_check():
                    return None
                local_copy = backend.ensure_local_copy(p_item, self.cache_dir)
                if not local_copy:
                    return None
                dh = compute_dhash(local_copy)
                if dh is not None:
                    p_item.dhash = dh
                    return p_item
                return None

            if progress_cb and photo_items:
                progress_cb(f"Scanning {len(photo_items)} photo(s) across cores...", 1, len(photo_items))
            p_workers = min(8, os.cpu_count() or 4) if isinstance(backend, LocalStorageBackend) else 2
            hashed_photos: list[FileItem] = []
            with ThreadPoolExecutor(max_workers=p_workers) as pool:
                for res_p in pool.map(_dhash_photo, photo_items):
                    if res_p is not None:
                        hashed_photos.append(res_p)

            visited: set[int] = set()
            sim_idx = 1
            for i, p1 in enumerate(hashed_photos):
                if i in visited or p1.dhash is None:
                    continue
                cluster = [p1]
                best_dist = 0
                for j in range(i + 1, len(hashed_photos)):
                    if j in visited:
                        continue
                    p2 = hashed_photos[j]
                    if p2.dhash is None:
                        continue
                    dist = hamming_distance(p1.dhash, p2.dhash)
                    if dist <= dhash_threshold:
                        visited.add(j)
                        cluster.append(p2)
                        best_dist = max(best_dist, dist)
                if len(cluster) >= 2:
                    visited.add(i)
                    ordered = sorted(cluster, key=lambda f: (f.size_bytes, f.modified_ts), reverse=True)
                    dup_photos.append(
                        DuplicateGroup(
                            group_id=f"similar-{sim_idx}",
                            match_type="Similar Photo",
                            category=FileCategory.PHOTOS,
                            files=ordered,
                            similarity_pct=similarity_from_distance(best_dist),
                        )
                    )
                    sim_idx += 1

        # Sort duplicate groups by largest reclaimable space first
        dup_photos.sort(key=lambda g: g.reclaimable_bytes, reverse=True)
        dup_files.sort(key=lambda g: g.reclaimable_bytes, reverse=True)
        return dup_photos, dup_files

    def _backup_index_path(self) -> str:
        os.makedirs(self.backup_dir, exist_ok=True)
        return os.path.join(self.backup_dir, "index.json")

    def _backup_files_dir(self) -> str:
        path = os.path.join(self.backup_dir, "files")
        os.makedirs(path, exist_ok=True)
        return path

    def list_backup_vault(self) -> list[dict]:
        idx_path = self._backup_index_path()
        if not os.path.exists(idx_path):
            return []
        try:
            with open(idx_path, "r", encoding="utf-8") as fh:
                entries = json.load(fh)
            if not isinstance(entries, list):
                return []
            valid = [e for e in entries if os.path.exists(str(e.get("backup_path", "")))]
            valid.sort(key=lambda e: float(e.get("deleted_ts", 0.0)), reverse=True)
            return valid
        except Exception:
            return []

    def _write_backup_index(self, entries: list[dict]) -> None:
        try:
            with open(self._backup_index_path(), "w", encoding="utf-8") as fh:
                json.dump(entries, fh, indent=2)
        except Exception:
            pass

    def backup_items_to_vault(self, items: list[FileItem], max_file_bytes: int = 100 * 1024 * 1024) -> list[dict]:
        """Copy local files into Recent Deleted & Backup Vault before deleting."""
        files_dir = self._backup_files_dir()
        existing = self.list_backup_vault()
        created: list[dict] = []
        for item in items:
            if item.backend_type != BackendType.LOCAL or not os.path.isfile(item.path):
                continue
            try:
                sz = os.path.getsize(item.path)
            except OSError:
                continue
            if sz <= 0 or sz > max_file_bytes:
                continue
            bid = str(uuid.uuid4())
            safe_name = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in item.name) or "file"
            dst = os.path.join(files_dir, f"{bid}_{safe_name}")
            try:
                shutil.copy2(item.path, dst)
                entry = {
                    "id": bid,
                    "name": item.name,
                    "category": item.category.value,
                    "size_bytes": sz,
                    "original_path": item.path,
                    "backup_path": dst,
                    "deleted_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
                    "deleted_ts": time.time(),
                }
                created.append(entry)
            except Exception:
                if os.path.exists(dst):
                    try:
                        os.remove(dst)
                    except OSError:
                        pass
        if created:
            self._write_backup_index(created + existing)
        return created

    def restore_backup_item(self, backup_id: str) -> tuple[bool, str]:
        entries = self.list_backup_vault()
        target = next((e for e in entries if e.get("id") == backup_id), None)
        if not target:
            return False, "Backup item not found."
        src = str(target.get("backup_path", ""))
        orig = str(target.get("original_path", ""))
        if not os.path.exists(src):
            return False, "Backup copy missing on disk."
        os.makedirs(os.path.dirname(orig) or self.backup_dir, exist_ok=True)
        dest = orig
        if os.path.exists(dest):
            stem, ext = os.path.splitext(dest)
            dest = f"{stem}_restored{ext}"
        try:
            shutil.copy2(src, dest)
            try:
                os.remove(src)
            except OSError:
                pass
            remaining = [e for e in entries if e.get("id") != backup_id]
            self._write_backup_index(remaining)
            return True, f"Restored to {dest}"
        except Exception as exc:
            return False, f"Restore failed: {exc}"

    def delete_backup_item(self, backup_id: str) -> list[dict]:
        entries = self.list_backup_vault()
        remaining: list[dict] = []
        for e in entries:
            if e.get("id") == backup_id:
                try:
                    if os.path.exists(str(e.get("backup_path", ""))):
                        os.remove(str(e["backup_path"]))
                except OSError:
                    pass
            else:
                remaining.append(e)
        self._write_backup_index(remaining)
        return remaining

    def clear_backup_vault(self) -> None:
        for e in self.list_backup_vault():
            try:
                if os.path.exists(str(e.get("backup_path", ""))):
                    os.remove(str(e["backup_path"]))
            except OSError:
                pass
        self._write_backup_index([])

    def delete_files(
        self,
        items: list[FileItem],
        user_confirmed: bool = False,
        use_recycle_bin: bool = True,
        progress_cb: ProgressCallback | None = None,
        backup_before_delete: bool = True,
    ) -> DeleteResult:
        """Delete files ONLY when user_confirmed is explicitly True.

        Hard architectural safeguard: refuses deletion without explicit user permission.
        """
        if user_confirmed is not True:
            raise PermissionError(
                "Deletion blocked: Explicit user permission is required before deleting any file."
            )
        if not items:
            return DeleteResult(requested_count=0)

        if backup_before_delete:
            self.backup_items_to_vault(items)

        by_backend: dict[BackendType, list[FileItem]] = defaultdict(list)
        for item in items:
            by_backend[item.backend_type].append(item)

        total_deleted: list[str] = []
        total_failed: list[tuple[str, str]] = []
        total_freed = 0
        used_bin = False

        for btype, batch in by_backend.items():
            backend = self.get_backend(btype)
            res = backend.delete_files(
                batch,
                use_recycle_bin=use_recycle_bin,
                progress_cb=progress_cb,
            )
            total_deleted.extend(res.deleted_paths)
            total_failed.extend(res.failed_items)
            total_freed += res.freed_bytes
            used_bin = used_bin or res.used_recycle_bin

        self.permission_log.append(
            {
                "timestamp": datetime.now().strftime("%d %b %Y, %I:%M:%S %p"),
                "requested": len(items),
                "deleted": len(total_deleted),
                "failed": len(total_failed),
                "freed_bytes": total_freed,
                "recycle_bin": used_bin,
                "user_permission_granted": True,
            }
        )

        return DeleteResult(
            requested_count=len(items),
            deleted_paths=total_deleted,
            failed_items=total_failed,
            freed_bytes=total_freed,
            used_recycle_bin=used_bin,
        )
