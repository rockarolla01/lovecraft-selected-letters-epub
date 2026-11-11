#!/usr/bin/env python3
"""Structural checks for an unpacked EPUB source folder (the folder that holds
META-INF/ and OEBPS/).  Complements epubcheck with book-specific rules.

Usage:
    python pipeline/check_epub.py <epub-src-dir> [--first-letter N]

Exit code 1 if any ERROR was reported.
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from urllib.parse import unquote

NS = {
    "x": "http://www.w3.org/1999/xhtml",
    "opf": "http://www.idpf.org/2007/opf",
    "ncx": "http://www.daisy.org/z3986/2005/ncx/",
    "epub": "http://www.idpf.org/2007/ops",
}
EPUB_TYPE = "{%s}type" % NS["epub"]

# classes used purely as semantic hooks; allowed to have no CSS rule
SEMANTIC_CLASSES = {"footnoteAnchor", "footnoteLink"}

KNOWN_CSS_PROPS = set("""
background background-color border border-collapse border-bottom border-top
color display float font font-family font-feature-settings font-size font-style
font-variant font-variant-numeric font-weight height left letter-spacing line-height
list-style list-style-position list-style-type margin margin-bottom margin-left
margin-right margin-top max-height max-width min-height orphans padding padding-bottom
padding-left padding-right padding-top page-break-after page-break-before
page-break-inside position right src text-align text-decoration text-indent
text-transform top vertical-align white-space widows width word-spacing
""".split())

ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def roman_to_int(s):
    total, prev = 0, 0
    for ch in reversed(s.lower()):
        v = ROMAN[ch]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total


class Report:
    def __init__(self):
        self.counts = Counter()

    def __call__(self, level, msg):
        self.counts[level] += 1
        print(f"{level:5} {msg}")


def parse_css(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    classes, props = set(), []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        if sel.strip().startswith("@"):
            continue
        sel = re.sub(r"\([^)]*\)", "", sel)
        classes |= set(re.findall(r"\.([A-Za-z_][\w-]*)", sel))
        for decl in body.split(";"):
            if ":" in decl:
                props.append((sel.strip(), decl.split(":", 1)[0].strip()))
    fonts = re.findall(r"url\(['\"]?([^'\")]+)['\"]?\)", text)
    return classes, props, fonts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--first-letter", type=int, default=1)
    args = ap.parse_args()
    rep = Report()
    root = args.src

    container = ET.parse(os.path.join(root, "META-INF", "container.xml"))
    opf_rel = container.find(".//{*}rootfile").get("full-path")
    opf_path = os.path.join(root, opf_rel)
    opf_dir = os.path.dirname(opf_path)
    opf = ET.parse(opf_path).getroot()

    # ---- manifest vs files on disk
    manifest = {}
    for it in opf.find("opf:manifest", NS):
        manifest[it.get("id")] = it.attrib
    hrefs = {os.path.normpath(unquote(a["href"])) for a in manifest.values()}
    for h in sorted(hrefs):
        if not os.path.exists(os.path.join(opf_dir, h)):
            rep("ERROR", f"manifest item missing on disk: {h}")
    for dp, _, fns in os.walk(opf_dir):
        for fn in fns:
            rel = os.path.normpath(os.path.relpath(os.path.join(dp, fn), opf_dir))
            if rel != os.path.basename(opf_path) and rel not in hrefs:
                rep("ERROR", f"file not in manifest: {rel}")

    spine = opf.find("opf:spine", NS)
    if spine.get("toc") and spine.get("toc") not in manifest:
        rep("ERROR", f"spine toc id '{spine.get('toc')}' not in manifest")
    spine_files = [os.path.normpath(unquote(manifest[i.get("idref")]["href"])) for i in spine]

    # ---- parse all xhtml
    docs = {}
    for h in sorted(hrefs):
        if h.endswith(".xhtml"):
            try:
                docs[h] = ET.parse(os.path.join(opf_dir, h)).getroot()
            except ET.ParseError as e:
                rep("ERROR", f"not well-formed: {h}: {e}")
    ids = {h: {e.get("id") for e in d.iter() if e.get("id")} for h, d in docs.items()}
    for h, d in docs.items():
        dup = [k for k, v in Counter(e.get("id") for e in d.iter() if e.get("id")).items() if v > 1]
        if dup:
            rep("ERROR", f"duplicate ids in {h}: {dup}")

    # ---- internal links
    for h, d in docs.items():
        for a in d.iter("{%s}a" % NS["x"]):
            href = a.get("href")
            if not href or re.match(r"^[a-z]+:", href):
                continue
            path, _, frag = href.partition("#")
            target = os.path.normpath(os.path.join(os.path.dirname(h), unquote(path))) if path else h
            if target not in docs:
                rep("ERROR", f"{h}: broken link {href}")
            elif frag and frag not in ids[target]:
                rep("ERROR", f"{h}: broken fragment {href}")

    # ---- CSS: classes, properties, fonts
    css_classes, fonts_used = set(), set()
    for h in hrefs:
        if h.endswith(".css"):
            cls, props, fonts = parse_css(os.path.join(opf_dir, h))
            css_classes |= cls
            for sel, p in props:
                if p not in KNOWN_CSS_PROPS:
                    rep("WARN", f"{h}: unknown/invalid CSS property '{p}' in '{sel}'")
            fonts_used |= {os.path.normpath(os.path.join(os.path.dirname(h), f)) for f in fonts}
    used = defaultdict(set)
    inline = Counter()
    for h, d in docs.items():
        for e in d.iter():
            for c in (e.get("class") or "").split():
                used[c].add(h)
            if e.get("style"):
                inline[h] += 1
    for c in sorted(set(used) - css_classes - SEMANTIC_CLASSES):
        rep("ERROR", f"class used but not defined: '{c}' in {sorted(used[c])}")
    for c in sorted(css_classes - set(used)):
        rep("WARN", f"CSS class defined but never used: '{c}'")
    for h in sorted(hrefs):
        if h.startswith("Fonts") and h not in fonts_used:
            rep("WARN", f"font in manifest but not referenced by CSS: {h}")
    if inline:
        rep("INFO", f"inline style attributes: {sum(inline.values())} in {len(inline)} files")

    # ---- nav vs ncx vs spine
    nav_id = next((i for i, a in manifest.items() if "nav" in (a.get("properties") or "").split()), None)
    nav_targets = []
    if nav_id:
        nav_h = os.path.normpath(manifest[nav_id]["href"])
        for nav in docs[nav_h].iter("{%s}nav" % NS["x"]):
            if nav.get(EPUB_TYPE) == "toc":
                for a in nav.iter("{%s}a" % NS["x"]):
                    nav_targets.append((os.path.normpath(os.path.join(os.path.dirname(nav_h), a.get("href"))), "".join(a.itertext()).strip()))
    ncx_id = spine.get("toc")
    if ncx_id in manifest and os.path.exists(os.path.join(opf_dir, manifest[ncx_id]["href"])):
        ncx_h = os.path.normpath(manifest[ncx_id]["href"])
        ncx = ET.parse(os.path.join(opf_dir, ncx_h)).getroot()
        ncx_targets = [(os.path.normpath(os.path.join(os.path.dirname(ncx_h), np.find("ncx:content", NS).get("src"))),
                        np.find("ncx:navLabel/ncx:text", NS).text.strip())
                       for np in ncx.iter("{%s}navPoint" % NS["ncx"])]
        if ncx_targets != nav_targets:
            rep("ERROR", "toc.ncx navMap differs from nav.xhtml toc (regenerate with gen_ncx.py)")
    for t, _ in nav_targets:
        if t.split("#")[0] not in spine_files:
            rep("ERROR", f"nav target not in spine: {t}")

    # ---- letters: numbering, <title> == <h1>, nav label
    letters = []
    for h in spine_files:
        d = docs.get(h)
        if d is None:
            continue
        h1 = d.find(".//x:h1[@class='letterTitle']", NS)
        if h1 is None:
            continue
        text = " ".join("".join(h1.itertext()).split())
        m = re.match(r"(\d+)\.\s", text)
        if not m:
            rep("ERROR", f"{h}: letter title without number: {text}")
            continue
        letters.append((int(m.group(1)), h, text))
        title = d.find("x:head/x:title", NS)
        if title is None or " ".join(title.text.split()) != text:
            rep("WARN", f"{h}: <title> '{title.text if title is not None else None}' != h1 '{text}'")
    nums = [n for n, _, _ in letters]
    expected = list(range(args.first_letter, args.first_letter + len(nums)))
    if nums != expected:
        bad = [(n, e, h) for (n, h, _), e in zip(letters, expected) if n != e][:10]
        rep("ERROR", f"letter numbering not sequential from {args.first_letter}: first mismatches {bad}")
    nav_labels = dict(nav_targets)
    for n, h, text in letters:
        if nav_labels.get(h) not in (None, text):
            rep("WARN", f"nav label for {h} '{nav_labels.get(h)}' != h1 '{text}'")

    # ---- page anchors in reading order
    pages = []
    for h in spine_files:
        if h in docs:
            for e in docs[h].iter():
                m = re.fullmatch(r"page([ivxlc]+|\d+)", e.get("id") or "")
                if m:
                    pages.append(m.group(1))
    roman = [roman_to_int(p) for p in pages if not p.isdigit()]
    arabic = [int(p) for p in pages if p.isdigit()]
    for name, seq in (("roman", roman), ("arabic", arabic)):
        dupes = [k for k, v in Counter(seq).items() if v > 1]
        if dupes:
            rep("ERROR", f"duplicate {name} page anchors: {dupes}")
        back = [(a, b) for a, b in zip(seq, seq[1:]) if b <= a]
        if back:
            rep("ERROR", f"{name} page anchors out of order: {back[:10]}")
        gaps = [(a, b) for a, b in zip(seq, seq[1:]) if b - a > 1]
        if gaps:
            rep("WARN", f"{name} page anchor gaps (may be blank/illustration pages): {gaps}")

    print(f"\nletters: {len(letters)} ({nums[0] if nums else '-'}..{nums[-1] if nums else '-'}), "
          f"page anchors: {len(roman)} roman + {len(arabic)} arabic")
    print("summary:", dict(rep.counts) or "clean")
    sys.exit(1 if rep.counts["ERROR"] else 0)


if __name__ == "__main__":
    main()
