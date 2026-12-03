#!/usr/bin/env python3
"""Combine page images (e.g. ScanTailor's dewarped TIFFs) into one PDF, one image per page.

Images are taken in file-name order (p002.tif, p004_1L.tif, p004_2R.tif, ...), converted to
grayscale, downsampled by an integer factor and stored as JPEG. The page size follows the image's
DPI, so the PDF keeps the physical size of the scanned page.

Usage:
    python pipeline/images_to_pdf.py <image_dir> <out.pdf> [--scale 2] [--quality 85] [--glob "*.tif"]

--scale 2 turns 600 dpi ScanTailor output into 300 dpi (Vol. 1: 9.8 GB of TIFFs -> ~300 MB PDF);
--scale 1 keeps the full resolution (about 2.5x bigger).
"""
import argparse
import io
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import pymupdf
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")


def encode(path, scale, quality):
    """Image file -> (JPEG bytes, width, height, dpi) after grayscale + downsampling."""
    im = Image.open(path)
    dpi = float(im.info.get("dpi", (600, 600))[0]) / scale
    im = im.convert("L")
    if scale != 1:
        im = im.resize((im.width // scale, im.height // scale), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, dpi=(dpi, dpi))
    return buf.getvalue(), im.width, im.height, dpi


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("image_dir")
    ap.add_argument("out_pdf")
    ap.add_argument("--scale", type=int, default=2, help="downsampling factor (default 2)")
    ap.add_argument("--quality", type=int, default=85, help="JPEG quality (default 85)")
    ap.add_argument("--glob", default="*.tif", help='image file pattern (default "*.tif")')
    args = ap.parse_args()

    files = sorted(Path(args.image_dir).glob(args.glob))
    if not files:
        sys.exit(f"no {args.glob} files in {args.image_dir}")

    doc = pymupdf.open()
    job = partial(encode, scale=args.scale, quality=args.quality)
    with ProcessPoolExecutor() as ex:
        for i, (data, w, h, dpi) in enumerate(ex.map(job, files, chunksize=2), 1):
            page = doc.new_page(width=w * 72 / dpi, height=h * 72 / dpi)
            page.insert_image(page.rect, stream=data)
            if i % 50 == 0:
                print(f"{i} / {len(files)}", flush=True)
    doc.save(args.out_pdf, garbage=3, deflate=True)
    print(f"pages: {len(doc)} -> {args.out_pdf}")


if __name__ == "__main__":
    main()
