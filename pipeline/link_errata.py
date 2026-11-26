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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("volume_dir")
    ap.add_argument("--dry-run", action="store_true", help="report changes without writing")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    text_dir = os.path.join(args.volume_dir, "src", "OEBPS", "Text")
    anchors = page_anchors(text_dir)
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
            return f'{m.group(1)}<a href="{target}#page{lm.group(2)}">{lm.group(1)}</a>{lm.group(3)}{m.group(3)}'

        new = SPAN.sub(link, raw)
        changed = new != raw
        print(f"{fname}: {linked} labels linked{'' if changed else ' (no change)'}")
        if changed and not args.dry_run:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(new)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
