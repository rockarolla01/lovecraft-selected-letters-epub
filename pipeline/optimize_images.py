"""Downscale and recompress the JPEG/PNG images of an unpacked EPUB source.

Usage:
    python -I pipeline/optimize_images.py <src_dir> [--max-side 1600] [--quality 85]
                                          [--min-kb 20] [--dry-run]

Policy (agreed for all volumes):
- JPEGs whose long side exceeds --max-side are downscaled (Lanczos) to that size;
  1600 px keeps the handwriting of full-page letter specimens legible.
- JPEGs are re-saved at --quality with optimised Huffman tables, baseline (not
  progressive), without EXIF/ICC metadata. A file is only replaced when the result is
  at least 10% smaller, so re-running the script is a no-op.
- Files smaller than --min-kb are left alone (inline glyph images, where the
  saving is negligible and recompression would blur them).
- PNGs are only re-saved losslessly (optimize=True), never resized.
- Images are never upscaled and never converted to greyscale.

Requires Pillow (`.venv/Scripts/python -m pip install pillow`).
"""

import argparse
import io
import sys
from pathlib import Path

from PIL import Image


def optimise_jpeg(path: Path, max_side: int, quality: int) -> tuple[bytes, tuple[int, int]]:
    with Image.open(path) as im:
        im.load()
        im = im.convert("RGB") if im.mode not in ("RGB", "L") else im
        longest = max(im.size)
        if longest > max_side:
            scale = max_side / longest
            im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality, optimize=True, progressive=False)
        return buf.getvalue(), im.size


def optimise_png(path: Path) -> tuple[bytes, tuple[int, int]]:
    with Image.open(path) as im:
        im.load()
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        return buf.getvalue(), im.size


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, help="unpacked EPUB source (contains OEBPS/Images)")
    ap.add_argument("--max-side", type=int, default=1600)
    ap.add_argument("--quality", type=int, default=85)
    ap.add_argument("--min-kb", type=int, default=20)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    images = args.src / "OEBPS" / "Images"
    if not images.is_dir():
        print(f"error: {images} not found", file=sys.stderr)
        return 2

    total_before = total_after = 0
    for path in sorted(images.iterdir()):
        ext = path.suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png"):
            continue
        before = path.stat().st_size
        with Image.open(path) as im:
            old_size = im.size
        if before < args.min_kb * 1024:
            status, data, new_size = "skip (small)", None, old_size
        else:
            if ext == ".png":
                data, new_size = optimise_png(path)
            else:
                data, new_size = optimise_jpeg(path, args.max_side, args.quality)
            if len(data) <= before * 0.9 or new_size != old_size:
                status = "dry-run" if args.dry_run else "written"
            else:
                status, data = "keep (no gain)", None
        after = len(data) if data else before
        if data and not args.dry_run:
            path.write_bytes(data)
        total_before += before
        total_after += after
        dims = f"{old_size[0]}x{old_size[1]}" + (f" -> {new_size[0]}x{new_size[1]}" if new_size != old_size else "")
        print(f"{path.name:36s} {before // 1024:6d} KB -> {after // 1024:6d} KB  {dims:24s} {status}")
    print(f"{'total':36s} {total_before // 1024:6d} KB -> {total_after // 1024:6d} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
