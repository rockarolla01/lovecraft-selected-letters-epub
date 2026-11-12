#!/usr/bin/env python3
"""Unpack an .epub (e.g. one saved by Sigil) into an EPUB source folder, replacing its contents.

Usage:
    python pipeline/extract_epub.py <in.epub> <epub-src-dir>

The archive is first unpacked into a temporary folder next to the destination and checked
(it must contain `mimetype` and `META-INF/container.xml`, and no entry may point outside
the folder). Only then is the old source folder deleted and the new one moved into place,
so a bad or truncated .epub never leaves you with a half-deleted source. Review the result
with `git diff` / `git status` (files Sigil dropped show as deleted, new ones as untracked).
"""
import argparse
import os
import shutil
import sys
import tempfile
import zipfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epub")
    ap.add_argument("dest")
    args = ap.parse_args()

    dest = os.path.abspath(args.dest)
    parent = os.path.dirname(dest)
    if not zipfile.is_zipfile(args.epub):
        sys.exit(f"ERROR: {args.epub} is not a zip/EPUB file. Nothing changed.")
    with zipfile.ZipFile(args.epub) as z:
        names = z.namelist()
        for required in ("mimetype", "META-INF/container.xml"):
            if required not in names:
                sys.exit(f"ERROR: {args.epub} has no {required}; not an EPUB? Nothing changed.")
        tmp = tempfile.mkdtemp(prefix=".extract-", dir=parent)
        try:
            for n in names:
                target = os.path.abspath(os.path.join(tmp, n))
                if os.path.commonpath([tmp, target]) != tmp:
                    sys.exit(f"ERROR: unsafe path in archive: {n}. Nothing changed.")
            z.extractall(tmp)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise

    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.rename(tmp, dest)
    files = sum(len(fs) for _, _, fs in os.walk(dest))
    print(f"extracted {args.epub} -> {args.dest}: {files} files")


if __name__ == "__main__":
    main()
