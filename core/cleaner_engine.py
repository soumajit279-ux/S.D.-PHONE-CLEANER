"""Main scan, duplicate detection, and permission-gated deletion engine."""

from __future__ import annotations

import os
import tempfile
import time
from collections import defaultdict
from datetime import datetime
from typing import Callable

from core.backends.adb_backend import ADBStorageBackend
from core.backends.base import CancelCheck, ProgressCallback, StorageBackend
from core.backends.local_backend import LocalStorageBackend
from core.backends.mtp_backend import MTPStorageBackend
from core.hasher import (
    compute_dhash,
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

    def __init__(self, cache_dir: str | None = None) -> None:
        self.local_backend = LocalStorageBackend()
        self.mtp_backend = MTPStorageBackend()
        self.adb_backend = ADBStorageBackend()
        self.cache_dir = cache_dir or os.path.join(tempfile.gettempdir(), "sd_phone_cleaner_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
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
        # 1. Exact duplicate detection via size bucketing -> partial/full SHA-256
        by_size: dict[int, list[FileItem]] = defaultdict(list)
        for item in files:
            if item.size_bytes > 0:
                by_size[item.size_bytes].append(item)

        size_candidates = [grp for grp in by_size.values() if len(grp) >= 2]
        total_candidates = sum(len(g) for g in size_candidates)
        processed = 0

        by_sha: dict[str, list[FileItem]] = defaultdict(list)

        if isinstance(backend, ADBStorageBackend) and size_candidates:
            if progress_cb:
                progress_cb("Computing SHA-256 on phone via ADB...", 0, total_candidates)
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
            for grp in size_candidates:
                if cancel_check and cancel_check():
                    break
                # Fast pre-filter with partial hash for local files
                if isinstance(backend, LocalStorageBackend):
                    by_partial: dict[str, list[FileItem]] = defaultdict(list)
                    for it in grp:
                        try:
                            ph = compute_partial_hash(it.path)
                            by_partial[ph].append(it)
                        except OSError:
                            continue
                    subgroups = [sg for sg in by_partial.values() if len(sg) >= 2]
                else:
                    subgroups = [grp]

                for sg in subgroups:
                    for it in sg:
                        if cancel_check and cancel_check():
                            break
                        processed += 1
                        if progress_cb and (processed == 1 or processed % 5 == 0 or processed == total_candidates):
                            progress_cb(f"Checking duplicate hash ({processed}/{total_candidates}): {it.name}", processed, max(1, total_candidates))
                        local_copy = backend.ensure_local_copy(it, self.cache_dir)
                        if not local_copy:
                            continue
                        try:
                            digest = compute_sha256(local_copy)
                            it.sha256 = digest
                            by_sha[digest].append(it)
                        except OSError:
                            continue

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
                match_type="Exact Match",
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

        # 2. Visually similar photo detection (perceptual dHash)
        if detect_similar_photos and not (cancel_check and cancel_check()):
            photo_items = [
                f for f in files
                if f.category == FileCategory.PHOTOS and f.size_bytes >= 4096 and f.path not in exact_photo_paths
            ]
            # Keep scan responsive on huge drives
            if not isinstance(backend, LocalStorageBackend) and len(photo_items) > 150:
                photo_items = photo_items[:150]
            elif len(photo_items) > 1200:
                photo_items = sorted(photo_items, key=lambda x: x.size_bytes, reverse=True)[:1200]

            hashed_photos: list[FileItem] = []
            for idx, p in enumerate(photo_items, start=1):
                if cancel_check and cancel_check():
                    break
                if progress_cb and (idx == 1 or idx % 5 == 0 or idx == len(photo_items)):
                    progress_cb(f"Analyzing photo similarity ({idx}/{len(photo_items)}): {p.name}", idx, len(photo_items))
                local_copy = backend.ensure_local_copy(p, self.cache_dir)
                if not local_copy:
                    continue
                dh = compute_dhash(local_copy)
                if dh is not None:
                    p.dhash = dh
                    hashed_photos.append(p)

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

    def delete_files(
        self,
        items: list[FileItem],
        user_confirmed: bool = False,
        use_recycle_bin: bool = True,
        progress_cb: ProgressCallback | None = None,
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
