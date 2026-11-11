#!/usr/bin/env python3
"""Zip an unpacked EPUB source folder into an .epub (no external `zip` needed).

Usage:
    python pipeline/build_epub.py <epub-src-dir> <out.epub> [--order epub_files.txt]

`mimetype` is written first and uncompressed. With --order, entries follow that list
(one path per line, directories end with '/'); any file not listed is appended after
them, so nothing in the source folder is silently dropped.
"""
import argparse
import os
import zipfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--order")
    args = ap.parse_args()

    all_files = sorted(
        os.path.relpath(os.path.join(d, f), args.src).replace(os.sep, "/")
        for d, _, fs in os.walk(args.src) for f in fs
    )
    ordered = []
    if args.order:
        with open(args.order, encoding="utf-8") as f:
            entries = [line.strip() for line in f]
        for e in entries:
            if not e or e == "mimetype":
                continue
            match = [f for f in all_files if f.startswith(e)] if e.endswith("/") else [f for f in all_files if f == e]
            if not match:
                print(f"WARNING: listed but not found: {e}")
            ordered += [f for f in match if f not in ordered]
    extra = [f for f in all_files if f != "mimetype" and f not in ordered]
    for f in extra:
        print(f"WARNING: not in order list, appended: {f}")

    if os.path.exists(args.out):
        os.remove(args.out)
    with zipfile.ZipFile(args.out, "w") as z:
        z.write(os.path.join(args.src, "mimetype"), "mimetype", compress_type=zipfile.ZIP_STORED)
        for f in ordered + extra:
            z.write(os.path.join(args.src, f), f, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(f"built {args.out}: {1 + len(ordered) + len(extra)} entries")


if __name__ == "__main__":
    main()
