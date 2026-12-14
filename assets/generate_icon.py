"""Generates a crisp Blue & White Windows 11 .ico and .png logo for S.D.PHONE CLEANER."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def generate_app_icons(assets_dir: str | Path | None = None) -> tuple[str, str]:
    target_dir = Path(assets_dir) if assets_dir else Path(__file__).resolve().parent
    target_dir.mkdir(parents=True, exist_ok=True)
    png_path = target_dir / "sd_phone_cleaner.png"
    ico_path = target_dir / "sd_phone_cleaner.ico"

    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Blue rounded badge background
    draw.rounded_rectangle([12, 12, 244, 244], radius=54, fill=(26, 115, 232, 255))
    # Subtle inner border
    draw.rounded_rectangle([20, 20, 236, 236], radius=46, outline=(255, 255, 255, 90), width=4)

    # White phone body
    draw.rounded_rectangle([74, 42, 182, 214], radius=22, fill=(255, 255, 255, 255))
    # Blue phone screen
    draw.rounded_rectangle([86, 62, 170, 186], radius=10, fill=(232, 240, 254, 255))
    # Speaker notch
    draw.rounded_rectangle([112, 50, 144, 56], radius=3, fill=(26, 115, 232, 255))
    # Home bar
    draw.rounded_rectangle([114, 197, 142, 203], radius=3, fill=(26, 115, 232, 255))

    # Blue sparkle / shield check inside screen
    draw.polygon(
        [(128, 86), (154, 98), (150, 134), (128, 156), (106, 134), (102, 98)],
        fill=(26, 115, 232, 255),
    )
    draw.line([(116, 122), (125, 132), (142, 110)], fill=(255, 255, 255, 255), width=7, joint="curve")

    img.save(png_path, format="PNG")
    img.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
    return str(png_path), str(ico_path)


if __name__ == "__main__":
    p, i = generate_app_icons()
    print(f"Generated icons:\n  PNG: {p}\n  ICO: {i}")
