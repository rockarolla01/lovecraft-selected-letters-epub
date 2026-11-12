#!/usr/bin/env python3
"""Concatenate the text files of an EPUB source folder into one file, in reading order.

Usage:
    python pipeline/merge_epub.py <epub-src-dir> <out.txt> [--order epub_files.txt]

With --order, files follow that list (one path per line, directories end with '/');
without it, all files in sorted order. Images and fonts are skipped. Files are copied
as-is (markup included) with a blank line between them: handy for searching or
spell-checking the whole book at once.
"""
import argparse
import os

SKIP_DIRS = ("OEBPS/Images/", "OEBPS/Fonts/")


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
    if args.order:
        with open(args.order, encoding="utf-8") as f:
            entries = [line.strip() for line in f]
        files = []
        for e in entries:
            if not e:
                continue
            match = [f for f in all_files if f.startswith(e)] if e.endswith("/") else [f for f in all_files if f == e]
            if not match:
                print(f"WARNING: listed but not found: {e}")
            files += [f for f in match if f not in files]
    else:
        files = all_files
    files = [f for f in files if not f.startswith(SKIP_DIRS)]

    with open(args.out, "wb") as out:
        for f in files:
            with open(os.path.join(args.src, f), "rb") as inp:
                out.write(inp.read())
            out.write(b"\n")
    print(f"merged {len(files)} files into {args.out}")


if __name__ == "__main__":
    main()
