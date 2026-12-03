#!/usr/bin/env python3
"""Render each PDF page to a grayscale PNG, for ScanTailor and OCR.

For scans that hold no page photo to extract (Vol. 2: many pages were vectorised into traced glyph
fonts, the rest carry only small bitmap fragments), so `extract_pdf_images.py` can't be used.
Files are named after the PDF page, `p001.png`, `p002.png`, ..., and the DPI is written into each
file, so ScanTailor picks it up. A `manifest.tsv` lists page, file, pixel size and page contents.

Usage:
    python pipeline/render_pdf_pages.py <file.pdf> <out_dir> [--dpi 400] [--pages 1-10,66] [--force]

The DPI is relative to the PDF's own page size, which need not match the printed book's.
"""
import argparse
import os
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_pdf_images import parse_pages  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
pymupdf.TOOLS.mupdf_display_errors(False)  # these scans trigger harmless font errors (HiddenHorzOCR)


def contents(page):
    """Short description of what the page is made of: images, vector glyphs, or both."""
    infos = page.get_image_info()
    has_text = bool(page.get_text("rawdict", flags=0)["blocks"])
    if not infos:
        return "vector" if has_text else "empty"
    big = max(infos, key=lambda x: x["width"] * x["height"])
    kind = f"{len(infos)} image(s), largest {big['width']}x{big['height']}"
    return kind + (" + vector" if has_text else "")


def render(pdf, out_dir, dpi, spec, force):
    os.makedirs(out_dir, exist_ok=True)
    rows, written, skipped = [], 0, 0
    with pymupdf.open(pdf) as doc:
        for i in parse_pages(spec, doc.page_count):
            page = doc[i]
            fname = f"p{i + 1:03d}.png"
            path = os.path.join(out_dir, fname)
            note = contents(page)
            if os.path.exists(path) and not force:
                skipped += 1
                w = h = ""
            else:
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
                pix.set_dpi(dpi, dpi)
                pix.save(path)
                w, h = pix.width, pix.height
                written += 1
            rows.append((i + 1, fname, w, h, dpi, note))
            if (i + 1) % 25 == 0:
                print(f"  page {i + 1}/{doc.page_count}")

    with open(os.path.join(out_dir, "manifest.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("pdf_page\tfile\twidth\theight\tdpi\tcontents\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print(f"{pdf}\n  -> {out_dir}: {written} written, {skipped} already there "
          f"(use --force to overwrite); manifest.tsv")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf")
    ap.add_argument("out_dir")
    ap.add_argument("--dpi", type=int, default=400, help="render resolution (default: 400)")
    ap.add_argument("--pages", help="1-based PDF pages, e.g. 1-10,66 (default: all)")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()
    render(args.pdf, args.out_dir, args.dpi, args.pages, args.force)


if __name__ == "__main__":
    main()
