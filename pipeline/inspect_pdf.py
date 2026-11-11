#!/usr/bin/env python3
"""Summarise scanned PDFs: page count, page size, per-page image resolution, how many pages
have a text layer or no image at all (vectorised glyphs), and samples of the existing text layer.

Usage:
    python pipeline/inspect_pdf.py <file.pdf> [...] [--samples 0,5,12,40] [--render DIR --dpi 200]

--render writes PNGs of the sampled pages to DIR for a visual check.
"""
import argparse
import collections
import os
import sys

import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
pymupdf.TOOLS.mupdf_display_errors(False)  # these scans trigger harmless font errors (HiddenHorzOCR)


def inspect(path, samples, render_dir, dpi):
    with pymupdf.open(path) as doc:
        print("=" * 100)
        print(path)
        r = doc[0].rect
        print(f"pages: {doc.page_count} | first page {r.width:.0f}x{r.height:.0f} pt | toc entries: {len(doc.get_toc())}")
        formats = collections.Counter()
        imgs_per_page = collections.Counter()
        text_pages = 0
        for page in doc:
            infos = page.get_image_info()
            imgs_per_page[min(len(infos), 3)] += 1
            if infos:
                big = max(infos, key=lambda i: i["width"] * i["height"])
                bw = big["bbox"][2] - big["bbox"][0]
                eff_dpi = round(big["width"] / (bw / 72)) if bw else 0
                formats[(big["width"], big["height"], big["bpc"], eff_dpi)] += 1
            if page.get_text().strip():
                text_pages += 1
        print(f"pages with text layer: {text_pages}")
        print("pages by image count (3 = 3+):", dict(sorted(imgs_per_page.items())),
              "| 0 images = vector-only page, render it instead of extracting")
        print("largest image per page (w, h, bits, dpi as placed) - top 5:")
        for k, v in formats.most_common(5):
            print(f"    {k} x{v}")
        for i in samples:
            if i < doc.page_count:
                t = " | ".join(doc[i].get_text().split("\n"))
                print(f"  page {i + 1}: {t[:240]}")
                if render_dir:
                    os.makedirs(render_dir, exist_ok=True)
                    name = f"{os.path.splitext(os.path.basename(path))[0]}_p{i + 1}.png"
                    doc[i].get_pixmap(dpi=dpi).save(os.path.join(render_dir, name))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdfs", nargs="+")
    ap.add_argument("--samples", default="0,5,12,20,40")
    ap.add_argument("--render")
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()
    samples = [int(s) for s in args.samples.split(",")]
    for p in args.pdfs:
        inspect(p, samples, args.render, args.dpi)


if __name__ == "__main__":
    main()
