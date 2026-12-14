"""Creates a realistic sample phone storage directory for instant testing & demo."""

from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw


def _make_sample_image(path: Path, bg_color: tuple[int, int, int], accent: tuple[int, int, int], label: str, size=(640, 480)) -> None:
    img = Image.new("RGB", size, bg_color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, size[0] - 40, size[1] - 40], outline=accent, width=10)
    draw.ellipse([180, 120, 460, 360], fill=accent)
    draw.text((210, 225), label, fill=(255, 255, 255))
    img.save(path, format="JPEG", quality=92)


def create_demo_phone_storage(base_dir: str | Path) -> str:
    """Populate a realistic phone storage tree (DCIM, Videos, Download APKs, Documents)."""
    root = Path(base_dir)
    dcim = root / "DCIM" / "Camera"
    whatsapp = root / "WhatsApp" / "Media" / "WhatsApp Images"
    videos = root / "Movies" / "ScreenRecordings"
    downloads = root / "Download"
    docs = root / "Documents"

    for folder in (dcim, whatsapp, videos, downloads, docs):
        folder.mkdir(parents=True, exist_ok=True)

    # 1. Original + Exact Duplicate Photo
    orig_photo = dcim / "IMG_20261214_101500.jpg"
    dup_photo = whatsapp / "IMG_20261214_101500_copy.jpg"
    _make_sample_image(orig_photo, (26, 115, 232), (255, 255, 255), "Beach Sunset")
    dup_photo.write_bytes(orig_photo.read_bytes())

    # 2. Visually Similar Photo (re-compressed / slightly resized)
    similar_photo = whatsapp / "IMG-WA-Sunset-Compressed.jpg"
    with Image.open(orig_photo) as im:
        im.resize((560, 420)).save(similar_photo, format="JPEG", quality=72)

    # 3. Distinct Photos (different visual patterns so perceptual dHash separates them)
    park_img = Image.new("RGB", (640, 480), (16, 185, 129))
    pdraw = ImageDraw.Draw(park_img)
    pdraw.polygon([(0, 480), (180, 200), (360, 480)], fill=(6, 95, 70))
    pdraw.polygon([(260, 480), (470, 150), (640, 480)], fill=(4, 120, 87))
    pdraw.ellipse([70, 60, 150, 140], fill=(254, 240, 138))
    park_img.save(dcim / "IMG_20261214_113000.jpg", format="JPEG", quality=92)

    city_img = Image.new("RGB", (640, 480), (30, 58, 138))
    cdraw = ImageDraw.Draw(city_img)
    for bx, bh in [(40, 280), (140, 360), (240, 210), (340, 400), (450, 300), (540, 240)]:
        cdraw.rectangle([bx, 480 - bh, bx + 75, 480], fill=(147, 197, 253))
    city_img.save(dcim / "IMG_20261214_142000.jpg", format="JPEG", quality=92)

    # 4. Videos (dummy binary payloads with distinct + duplicate content)
    vid1 = videos / "VID_Gameplay_Clip.mp4"
    vid2 = downloads / "VID_Gameplay_Clip_repost.mp4"
    vid_payload = (b"\x00\x00\x00\x18ftypmp42" + os.urandom(220_000))
    vid1.write_bytes(vid_payload)
    vid2.write_bytes(vid_payload)
    (videos / "VID_Family_Event.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + os.urandom(310_000))

    # 5. APKs (including duplicate old installer)
    apk_bytes = b"PK\x03\x04" + os.urandom(140_000)
    (downloads / "GameHelper_v2.1.apk").write_bytes(apk_bytes)
    (downloads / "GameHelper_v2.1 (1).apk").write_bytes(apk_bytes)
    (downloads / "PhotoEditor_Pro.apk").write_bytes(b"PK\x03\x04" + os.urandom(95_000))

    # 6. Documents & Audio
    pdf_bytes = b"%PDF-1.7\n" + (b"Sample bank statement & notes.\n" * 1500)
    (docs / "Invoice_Dec2026.pdf").write_bytes(pdf_bytes)
    (downloads / "Invoice_Dec2026_backup.pdf").write_bytes(pdf_bytes)
    (docs / "Study_Notes.txt").write_text("S.D.PHONE CLEANER sample notes.\n" * 40, encoding="utf-8")
    (root / "Music").mkdir(exist_ok=True)
    (root / "Music" / "Ringtone_BlueSky.mp3").write_bytes(b"ID3" + os.urandom(48_000))

    return str(root)
