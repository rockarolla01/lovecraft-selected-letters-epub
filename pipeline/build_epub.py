#!/usr/bin/env python3
"""Zip an unpacked EPUB source folder into an .epub (no external `zip` needed).

Usage:
    python pipeline/build_epub.py <epub-src-dir> <out.epub> [--order epub_files.txt]
    python pipeline/build_epub.py <epub-src-dir> <out-dir>/ --order epub_files.txt --release release.toml

`mimetype` is written first and uncompressed. With --order, entries follow that list
(one path per line, directories end with '/'); any file not listed is appended after
them, so nothing in the source folder is silently dropped.

--release <release.toml> makes a release build (docs/editions.md). The copy that is zipped,
not the source folder, gets:
  - content.opf: dc:date = the release date, dcterms:modified = that date at 00:00:00Z, and
    <meta property="schema:version">;
  - Text/EbookInfo.xhtml (if present): the version and the date;
  - every zip entry: the release date as its timestamp, so two builds are byte-identical.
If <out> is a folder (an existing one, or ending in '/'), the file is named
lovecraft_selected_letters_<N>_v<version>[_<edition>].epub, with N from the OPF's
group-position and the edition from its schema:bookEdition (none for the default edition).
Never unpack a release build into src/ (extract_epub.py): its stamps would end up in git.
"""
import argparse
import datetime
import html
import os
import re
import sys
import tomllib
import zipfile

INFO_PAGE = "EbookInfo.xhtml"


def load_release(path):
    with open(path, "rb") as f:
        rel = tomllib.load(f)
    for key in ("version", "date"):
        if key not in rel:
            sys.exit(f"ERROR {path}: no {key!r}")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(rel["version"])):
        sys.exit(f"ERROR {path}: version {rel['version']!r} is not X.Y.Z")
    rel["date"] = datetime.date.fromisoformat(str(rel["date"]))
    return rel


def set_meta(opf, pattern, element, anchor):
    """Replace the element matching `pattern`, or insert `element` on its own line after `anchor`."""
    if re.search(pattern, opf):
        return re.sub(pattern, lambda m: element, opf, count=1)
    m = re.search(rf"([ \t]*){anchor}[^\n]*\n", opf)
    if not m:
        sys.exit(f"ERROR content.opf: no {anchor} to insert {element} after")
    return opf[:m.end()] + m.group(1) + element + "\n" + opf[m.end():]


def stamp_opf(opf, rel):
    day = rel["date"].isoformat()
    opf = set_meta(opf, r'<meta property="dcterms:modified">[^<]*</meta>',
                   f'<meta property="dcterms:modified">{day}T00:00:00Z</meta>', r"<dc:language>")
    opf = set_meta(opf, r"<dc:date>[^<]*</dc:date>", f"<dc:date>{day}</dc:date>", r"<dc:language>")
    opf = set_meta(opf, r'<meta property="schema:version">[^<]*</meta>',
                   f'<meta property="schema:version">{rel["version"]}</meta>',
                   r'<meta property="dcterms:modified">')
    return opf


def long_date(d):
    return f"{d:%B} {d.day}, {d.year}"


def fill(page, elem_id, inner):
    pat = re.compile(rf'(<(\w+)\b[^>]*\bid="{elem_id}"[^>]*>)(.*?)(</\2>)', re.S)
    if len(pat.findall(page)) != 1:
        sys.exit(f'ERROR {INFO_PAGE}: needs exactly one element with id="{elem_id}"')
    return pat.sub(lambda m: m.group(1) + inner + m.group(4), page, count=1)


def stamp_info(page, rel):
    page = fill(page, "ebook-version", html.escape(rel["version"]))
    return fill(page, "ebook-date", long_date(rel["date"]))


def release_name(opf, version):
    m = re.search(r'<meta refines="#\w+" property="group-position">(\d+)</meta>', opf)
    if not m:
        sys.exit("ERROR content.opf: no group-position, so no volume number for the file name")
    e = re.search(r'<meta property="schema:bookEdition">([^<]+)</meta>', opf)
    return f"lovecraft_selected_letters_{m.group(1)}_v{version}" + (f"_{e.group(1)}" if e else "") + ".epub"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--order")
    ap.add_argument("--release", help="release.toml: stamp version and date (a release build)")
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

    rel = load_release(args.release) if args.release else None
    stamped = {}
    if rel:
        opfs = [f for f in all_files if f.endswith(".opf")]
        if len(opfs) != 1:
            sys.exit(f"ERROR: expected one .opf in {args.src}, found {len(opfs)}")
        with open(os.path.join(args.src, opfs[0]), encoding="utf-8", newline="") as f:
            stamped[opfs[0]] = stamp_opf(f.read(), rel)
        for f in all_files:
            if os.path.basename(f) == INFO_PAGE:
                with open(os.path.join(args.src, f), encoding="utf-8", newline="") as fh:
                    stamped[f] = stamp_info(fh.read(), rel)

    out = args.out
    if rel and (out.endswith(("/", "\\")) or os.path.isdir(out)):
        os.makedirs(out, exist_ok=True)
        out = os.path.join(out, release_name(stamped[opfs[0]], rel["version"]))
    elif not rel and os.path.isdir(out):
        sys.exit(f"ERROR: {out} is a folder; give a file name (or --release)")

    def entry(name, compress):
        zi = zipfile.ZipInfo(name, date_time=rel["date"].timetuple()[:6])
        zi.compress_type = compress
        zi.create_system = 3                     # same bytes whatever system builds it
        zi.external_attr = 0o100644 << 16
        return zi

    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w") as z:
        if rel:
            with open(os.path.join(args.src, "mimetype"), "rb") as f:
                z.writestr(entry("mimetype", zipfile.ZIP_STORED), f.read())
            for f in ordered + extra:
                if f in stamped:
                    data = stamped[f].encode("utf-8")
                else:
                    with open(os.path.join(args.src, f), "rb") as fh:
                        data = fh.read()
                z.writestr(entry(f, zipfile.ZIP_DEFLATED), data, compresslevel=9)
        else:
            z.write(os.path.join(args.src, "mimetype"), "mimetype", compress_type=zipfile.ZIP_STORED)
            for f in ordered + extra:
                z.write(os.path.join(args.src, f), f, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    what = f"release {rel['version']} ({rel['date']})" if rel else "development build"
    print(f"built {out}: {1 + len(ordered) + len(extra)} entries, {what}")


if __name__ == "__main__":
    main()
