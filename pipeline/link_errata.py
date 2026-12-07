#!/usr/bin/env python3
"""Turn the page labels of a volume's errata pages into links to the page anchors.

Usage:
    python pipeline/link_errata.py <volume-dir> [--dry-run]

<volume-dir> holds src/ (e.g. lovecraft-selected-letters-1).

  <span class="errataPage">Page 37: </span>
    -> <span class="errataPage"><a href="Section0019.xhtml#page37">Page 37</a>: </span>
  <span class="errataPage">Pages 54–55: </span>
    -> <span class="errataPage"><a href="Section0024.xhtml#page54">Pages 54–55</a>: </span>

A range links to its first page. Existing links are recomputed, so the script can be
re-run after entries are added or anchors move. The target is the file holding
<a id="pageN">; nothing else in the errata files changes. Labels whose page has no
anchor are left unlinked and reported (exit code 1).

A letter that starts partway down a page has no anchor for that page: it sits in the
previous letter's file. Such a label links to the start of the entry's own file instead
(the group header names it: "Letter 4" -> the file titled "4. ...", "Preface" ->
Preface.xhtml), so the reader lands in the right letter:
  Letter 4, <span class="errataPage">Page 10: </span>   (page10 is in Section0003.xhtml)
    -> <span class="errataPage"><a href="Section0004.xhtml">Page 10</a>: </span>
"""
import argparse
import glob
import os
import re
import sys

ERRATA = ("ErrataCorrected.xhtml", "ErrataUncorrected.xhtml")
SKIP = set(ERRATA) | {"nav.xhtml"}
ANCHOR = re.compile(r'<a id="page([0-9ivxlc]+)"')
SPAN = re.compile(r'(<span class="errataPage">)(.*?)(</span>)', re.S)
HEADER = re.compile(r'<p class="errataHeader">(.*?)</p>', re.S)
# front-matter groups and their files (as in check_errata.py)
FRONT_HEADERS = {"Contents": "Contents.xhtml", "Illustrations": "Illustrations.xhtml", "Preface": "Preface.xhtml"}
LABEL = re.compile(r"(Pages? ([0-9ivxlc]+)(?:–\d+)?)(: )")


def page_anchors(text_dir):
    """page -> file name holding <a id="pageN">"""
    anchors = {}
    for path in sorted(glob.glob(os.path.join(text_dir, "*.xhtml"))):
        name = os.path.basename(path)
        if name in SKIP:
            continue
        for p in ANCHOR.findall(open(path, encoding="utf-8").read()):
            anchors.setdefault(p, name)
    return anchors


def group_files(text_dir):
    """errata group header -> the file its entries are in ("Letter 4" -> file titled "4. ...")"""
    files = dict(FRONT_HEADERS)
    for path in sorted(glob.glob(os.path.join(text_dir, "*.xhtml"))):
        m = re.search(r"<title>(\d+)\.", open(path, encoding="utf-8").read())
        if m:
            files[f"Letter {m.group(1)}"] = os.path.basename(path)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("volume_dir")
    ap.add_argument("--dry-run", action="store_true", help="report changes without writing")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    text_dir = os.path.join(args.volume_dir, "src", "OEBPS", "Text")
    anchors = page_anchors(text_dir)
    own_file = group_files(text_dir)
    problems = 0
    for fname in ERRATA:
        path = os.path.join(text_dir, fname)
        with open(path, encoding="utf-8", newline="") as f:
            raw = f.read()
        linked = 0

        def link(m):
            nonlocal linked, problems
            inner = re.sub(r"</?a\b[^>]*>", "", m.group(2))
            lm = LABEL.fullmatch(inner)
            if not lm:
                problems += 1
                line = raw.count("\n", 0, m.start()) + 1
                print(f"WARN  {fname}:{line}: unrecognised page label {inner!r}, left as is")
                return m.group(0)
            target = anchors.get(lm.group(2))
            if not target:
                problems += 1
                line = raw.count("\n", 0, m.start()) + 1
                print(f"WARN  {fname}:{line}: no <a id=\"page{lm.group(2)}\"> anchor, label left unlinked")
                return m.group(1) + inner + m.group(3)
            linked += 1
            headers = HEADER.findall(raw, 0, m.start())
            own = own_file.get(re.sub(r"<[^>]+>", "", headers[-1]).strip()) if headers else None
            href = own if own and own != target else f"{target}#page{lm.group(2)}"
            return f'{m.group(1)}<a href="{href}">{lm.group(1)}</a>{lm.group(3)}{m.group(3)}'

        new = SPAN.sub(link, raw)
        changed = new != raw
        print(f"{fname}: {linked} labels linked{'' if changed else ' (no change)'}")
        if changed and not args.dry_run:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(new)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
