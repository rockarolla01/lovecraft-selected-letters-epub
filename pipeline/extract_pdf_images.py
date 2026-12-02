#!/usr/bin/env python3
"""Extract the page photos embedded in a scanned PDF, losslessly, one file per PDF page.

The image bytes are copied as stored (a JPEG stays the same JPEG, no re-encoding). Formats that
ScanTailor can't read (JPEG 2000, JBIG2, ...) are decoded and written as PNG, which is also lossless.
Files are named after the PDF page, `p001.jpg`, `p002.jpg`, ..., so a file always maps back to its
page. A `manifest.tsv` in the output folder lists page, file, pixel size, format and any warning.

Usage:
    python pipeline/extract_pdf_images.py <file.pdf> <out_dir> [--pages 1-10,66,191-193] [--force]

Only the largest image on each page is taken (the photo; anything else is a thumbnail or mask).
Warnings: pages with no image, more than one large image, a soft mask, or an image placed rotated
or mirrored (the stored pixels then differ from what a PDF viewer shows).
"""
import argparse
import os
import sys

import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
pymupdf.TOOLS.mupdf_display_errors(False)  # these scans trigger harmless font errors (HiddenHorzOCR)

KEEP_AS_IS = {"jpeg", "jpg", "png", "tiff", "tif"}  # formats ScanTailor reads directly


def parse_pages(spec, count):
    """'1-10,66,191-193' -> sorted 0-based page indices (1-based in the spec)."""
    if not spec:
        return list(range(count))
    pages = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            pages.update(range(int(a), int(b) + 1))
        elif part:
            pages.add(int(part))
    bad = [p for p in pages if not 1 <= p <= count]
    if bad:
        sys.exit(f"pages out of range 1-{count}: {sorted(bad)}")
    return sorted(p - 1 for p in pages)


def placement_warning(transform):
    """The image is drawn with matrix (a, b, c, d, e, f): upright and unmirrored means
    b == c == 0, a > 0 and d > 0 (PyMuPDF reports it in top-down page coordinates)."""
    a, b, c, d = transform[:4]
    if abs(b) > 1e-6 or abs(c) > 1e-6:
        return "placed rotated"
    if a < 0 or d < 0:
        return "placed mirrored"
    return ""


def extract(pdf, out_dir, spec, force):
    os.makedirs(out_dir, exist_ok=True)
    rows, warned, written, skipped = [], 0, 0, 0
    with pymupdf.open(pdf) as doc:
        for i in parse_pages(spec, doc.page_count):
            page = doc[i]
            name = f"p{i + 1:03d}"
            infos = [x for x in page.get_image_info(xrefs=True) if x["xref"]]
            if not infos:
                rows.append((i + 1, "", 0, 0, "", "no image"))
                print(f"  page {i + 1}: no image, skipped")
                warned += 1
                continue
            infos.sort(key=lambda x: x["width"] * x["height"], reverse=True)
            big = infos[0]
            notes = []
            if len(infos) > 1 and infos[1]["width"] * infos[1]["height"] > 0.1 * big["width"] * big["height"]:
                notes.append(f"{len(infos)} large images, took the largest")
            pw = placement_warning(big["transform"])
            if pw:
                notes.append(pw)

            img = doc.extract_image(big["xref"])
            ext = img["ext"].lower()
            if img.get("smask"):
                notes.append("has soft mask (ignored)")
            if ext in KEEP_AS_IS:
                data, fmt = img["image"], ext
            else:
                pix = pymupdf.Pixmap(doc, big["xref"])
                if pix.alpha:
                    pix = pymupdf.Pixmap(pix, 0)
                if pix.colorspace and pix.colorspace.n > 3:  # CMYK -> RGB
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                data, fmt = pix.tobytes("png"), "png"
                notes.append(f"{ext} decoded to png")
            fname = f"{name}.{'jpg' if fmt == 'jpeg' else fmt}"
            path = os.path.join(out_dir, fname)
            if os.path.exists(path) and not force:
                skipped += 1
            else:
                with open(path, "wb") as f:
                    f.write(data)
                written += 1
            note = "; ".join(notes)
            if note:
                warned += 1
                print(f"  page {i + 1}: {note}")
            rows.append((i + 1, fname, img["width"], img["height"], ext, note))

    with open(os.path.join(out_dir, "manifest.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("pdf_page\tfile\twidth\theight\tformat\tnote\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print(f"{pdf}\n  -> {out_dir}: {written} written, {skipped} already there (use --force to overwrite), "
          f"{warned} with warnings; manifest.tsv")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf")
    ap.add_argument("out_dir")
    ap.add_argument("--pages", help="1-based PDF pages, e.g. 1-10,66,191-193 (default: all)")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()
    extract(args.pdf, args.out_dir, args.pages, args.force)


if __name__ == "__main__":
    main()
