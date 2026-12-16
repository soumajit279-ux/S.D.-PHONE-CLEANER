"""Exact SHA-256 and perceptual photo hashing (dHash) utilities."""

from __future__ import annotations

import hashlib
from pathlib import Path
from PIL import Image, ImageOps


CHUNK_SIZE = 1024 * 256  # 256 KB


def compute_partial_hash(file_path: str | Path, sample_bytes: int = 65536) -> str:
    """Fast partial fingerprint using first + last sample_bytes and file size."""
    path = Path(file_path)
    size = path.stat().st_size
    hasher = hashlib.sha256()
    hasher.update(str(size).encode("utf-8"))
    with path.open("rb") as f:
        head = f.read(sample_bytes)
        hasher.update(head)
        if size > sample_bytes:
            f.seek(max(0, size - sample_bytes))
            hasher.update(f.read(sample_bytes))
    return hasher.hexdigest()


def compute_sha256(file_path: str | Path) -> str:
    """Compute full SHA-256 hex digest of a local file."""
    path = Path(file_path)
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def compute_dhash(image_path: str | Path, hash_size: int = 8) -> int | None:
    """Compute 64-bit difference hash (dHash) for detecting visually similar photos."""
    try:
        with Image.open(image_path) as img:
            if (img.format or "").upper() == "JPEG":
                try:
                    img.draft("L", (64, 64))
                except Exception:
                    pass
            img = ImageOps.exif_transpose(img).convert("L")
            resized = img.resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
            pixels = list(
                resized.get_flattened_data()
                if hasattr(resized, "get_flattened_data")
                else resized.getdata()
            )
            diff_hash = 0
            bit_index = 0
            width = hash_size + 1
            for row in range(hash_size):
                row_start = row * width
                for col in range(hash_size):
                    left = pixels[row_start + col]
                    right = pixels[row_start + col + 1]
                    if left > right:
                        diff_hash |= 1 << bit_index
                    bit_index += 1
            return diff_hash
    except Exception:
        return None


def hamming_distance(hash_a: int, hash_b: int) -> int:
    """Return Hamming distance between two integer perceptual hashes."""
    return (hash_a ^ hash_b).bit_count()


def similarity_from_distance(distance: int, bits: int = 64) -> int:
    """Convert Hamming distance to percentage similarity (0-100)."""
    pct = round((1.0 - (distance / bits)) * 100)
    return max(0, min(100, pct))
