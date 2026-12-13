#!/usr/bin/env python3
"""Structural checks for an unpacked EPUB source folder (the folder that holds
META-INF/ and OEBPS/).  Complements epubcheck with book-specific rules:
structure (manifest, links, CSS classes, nav/ncx, letter template and numbering,
Contents entries, page anchors) and text hygiene (comments, invisible or
unexpected characters, mixed-alphabet words, empty elements, unbalanced
quotes/brackets, suspicious spacing, OCR-style digits in letter headings), and a count of
the span.ocrCheck marks a generated volume still carries (OCR words to check on the scan).

Usage:
    python pipeline/check_epub.py <epub-src-dir> [--first-letter N]

Exit code 1 if any ERROR was reported.
"""
import argparse
import os
import re
import sys
import unicodedata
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

# classes of blocks that are empty on purpose (drawn with CSS only, e.g. a border bracket)
DECORATIVE_CLASSES = {"tripletBracket"}

KNOWN_CSS_PROPS = set("""
background background-color border border-collapse border-bottom border-left border-radius border-right border-top
break-after break-before break-inside color display float font font-family font-feature-settings font-size font-style
font-variant font-variant-numeric font-weight height left letter-spacing line-height
list-style list-style-position list-style-type margin margin-bottom margin-left
margin-right margin-top max-height max-width min-height orphans padding padding-bottom
padding-left padding-right padding-top page-break-after page-break-before
page-break-inside position right src text-align text-anchor text-decoration text-indent
text-transform top vertical-align white-space widows width word-spacing
""".split())

ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}

# non-letter, non-ASCII characters the books legitimately use; anything else is reported
ALLOWED_SYMBOLS = set(
    "¢°¼½¾×⅛"  # cent, degree, fractions, multiplication
    "–—″⇒"               # en/em dash, double prime, errata arrow
    "“”‘’"               # curly quotes (’ is also the apostrophe)
    " "                                      # figure space (aligning tabular numbers)
)
# invisible or corrupting characters: always worth a look
SUSPECT_CHARS = {" ": "no-break space", "­": "soft hyphen", "​": "zero-width space",
                 "﻿": "BOM / zero-width no-break space", "�": "replacement character"}
# pages that quote misprints verbatim (mixed alphabets etc. are deliberate there)
ERRATA_RE = re.compile(r"Errata\w*\.xhtml$")
# block elements that must not be empty
BLOCK_TAGS = {"p", "li", "h1", "h2", "h3", "div", "blockquote"}
# containers of verse, where brackets and quotes routinely span lines
POEM_CLASS_RE = re.compile(r"^poem")
SPACING = [
    (r"\s[,;:?!]", "space before punctuation"),
    (r"\S {2,}\S", "double space"),
    (r"--", "double hyphen instead of a dash"),
    (r"(?<![. ])\.{2,}|\.{2,}(?![. ])", "unspaced ellipsis (book style is '. . .')"),
]


def text_with_breaks(e):
    """itertext() with <br/> as a newline, so lines joined by <br/> don't run together,
    and an inline <img/> as U+FFFC, so the spaces around it don't look like a double space."""
    parts = [e.text or ""]
    for c in e:
        if c.tag.endswith("}br"):
            parts.append("\n")
        elif c.tag.endswith("}img"):
            parts.append("￼")
        else:
            parts.append(text_with_breaks(c))
        parts.append(c.tail or "")
    return "".join(parts)


def snippet(text, m, width=25):
    return " ".join(text[max(0, m.start() - width):m.end() + width].split())


def script_of(ch):
    name = unicodedata.name(ch, "")
    return name.split()[0] if name else "?"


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
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")  # book text, not cp1251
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
        if h.startswith("Fonts") and h.lower().endswith((".otf", ".ttf", ".woff", ".woff2")) and h not in fonts_used:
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
        if title is None or " ".join((title.text or "").split()) != text:
            rep("WARN", f"{h}: <title> '{title.text if title is not None else None}' != h1 '{text}'")
        # letter template
        fm = re.fullmatch(r"Section(\d{4})\.xhtml", os.path.basename(h))
        if fm and int(fm.group(1)) != int(m.group(1)):
            rep("ERROR", f"{h}: file number {fm.group(1)} != letter number {m.group(1)}")
        if len(d.findall(".//x:h1", NS)) != 1:
            rep("ERROR", f"{h}: letter file must have exactly one <h1>")
        if list(h1):
            rep("WARN", f"{h}: markup inside the letter <h1>: {[c.tag.split('}')[1] for c in h1]}")
        body_divs = d.findall("x:body/x:div", NS)
        if not any(e.get("class") == "textBody" for e in body_divs):
            rep("ERROR", f"{h}: no <div class=\"textBody\"> directly in <body>")
        if d.find(".//x:div[@class='letterHeadingsBlock']", NS) is None:
            rep("ERROR", f"{h}: no <div class=\"letterHeadingsBlock\">")
        # OCR-style digits in dates/addresses (old-style 1 read as I or l, split numbers)
        for hp in d.iterfind(".//x:div[@class='letterHeadingsBlock']/x:p", NS):
            if not (hp.get("class") or "").startswith("letterHeading"):
                continue
            ht = text_with_breaks(hp)
            for mm in re.finditer(r"\b[Il]\d|\d[Il]\b|\b[Il] \d|\bO\d|\dO\b|\d \d", ht):
                rep("WARN", f"{h}: letter heading digits? '{snippet(ht, mm, 12)}'")
    nums = [n for n, _, _ in letters]
    expected = list(range(args.first_letter, args.first_letter + len(nums)))
    if nums != expected:
        bad = [(n, e, h) for (n, h, _), e in zip(letters, expected) if n != e][:10]
        rep("ERROR", f"letter numbering not sequential from {args.first_letter}: first mismatches {bad}")
    nav_labels = dict(nav_targets)
    for n, h, text in letters:
        if nav_labels.get(h) not in (None, text):
            rep("WARN", f"nav label for {h} '{nav_labels.get(h)}' != h1 '{text}'")

    # ---- Contents entries vs letters: order, link target, recipient, start page
    start_page, last_page = {}, None
    for h in spine_files:
        if h not in docs:
            continue
        start = None  # page in effect where the <h1> is
        for e in docs[h].iter():
            if e.tag == "{%s}h1" % NS["x"] and start is None:
                start = last_page
            pm = re.fullmatch(r"page(\d+)", e.get("id") or "")
            if pm:
                last_page = int(pm.group(1))
        start_page[h] = start
    letter_files = {h for _, h, _ in letters}
    for ch, cd in docs.items():
        ol = cd.find(".//x:ol[@class='contentLettersList']", NS)
        if ol is None:
            continue
        items = ol.findall("x:li", NS)
        if len(items) != len(letters):
            rep("ERROR", f"{ch}: {len(items)} Contents entries but {len(letters)} letters")
        for i, (li, (n, h, text)) in enumerate(zip(items, letters), 1):
            t = li.find("x:p[@class='contentLetterTitle']", NS)
            a = li.find(".//x:p[@class='contentLetterDescrPage']/x:a", NS)
            if t is None or a is None:
                rep("ERROR", f"{ch}: Contents entry {i} lacks contentLetterTitle or page link")
                continue
            target = os.path.normpath(os.path.join(os.path.dirname(ch), unquote(a.get("href", "").split("#")[0])))
            if target != h:
                rep("ERROR", f"{ch}: Contents entry {i} links to {target}, letter {n} is {h}")
            recip = " ".join("".join(t.itertext()).split()).split(" / ")[0]
            h1_recip = re.sub(r"^\d+\.\s+(TO\s+)?", "", text)
            # group letters: Contents "THE GALLOMO" vs h1 "THE GALLOMO (TO GALPIN, ...)"
            if recip.upper() not in (h1_recip.upper(), h1_recip.split(" (")[0].upper()):
                rep("WARN", f"{ch}: Contents entry {i} '{recip}' != h1 '{text}'")
            # date: Contents year and day must appear among the numbers of the letter heading
            cdate = " ".join("".join(t.itertext()).split()).partition(" / ")[2]
            head_nums = set()
            for hp in docs[h].iterfind(".//x:div[@class='letterHeadingsBlock']/x:p", NS):
                if (hp.get("class") or "").startswith("letterHeading"):
                    head_nums |= {int(x) for x in re.findall(r"\d+", text_with_breaks(hp))}
            cyear = re.findall(r"\b1[89]\d\d\b", cdate)
            cday = re.findall(r"\b\d{1,2}\b", cdate)
            if head_nums and any(y > 1800 for y in head_nums) and cyear and int(cyear[0]) not in head_nums:
                rep("WARN", f"{ch}: Contents entry {i} date '{cdate}': year not in letter {n} heading")
            elif head_nums and cday and int(cday[0]) not in head_nums:
                rep("WARN", f"{ch}: Contents entry {i} date '{cdate}': day not in letter {n} heading")
            page = "".join(a.itertext()).strip()
            if page.isdigit() and target in letter_files and start_page.get(target) != int(page):
                rep("WARN", f"{ch}: Contents entry {i} says page {page}, letter starts on page {start_page.get(target)}")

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

    # ---- text hygiene (raw files: comments, odd characters)
    for h in sorted(hrefs):
        if not h.endswith((".xhtml", ".css", ".opf", ".ncx")):
            continue
        with open(os.path.join(opf_dir, h), encoding="utf-8") as f:
            raw = f.read()
        if h.endswith(".css"):
            raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)  # CSS comments are fine
        elif "<!--" in raw:
            rep("WARN", f"{h}: contains <!-- comment --> ({raw.count('<!--')}x)")
        for ch, name in SUSPECT_CHARS.items():
            if ch in raw:
                rep("WARN", f"{h}: {name} U+{ord(ch):04X} ({raw.count(ch)}x)")
        odd = Counter(ch for ch in raw if ord(ch) > 127 and ch not in SUSPECT_CHARS
                      and not unicodedata.category(ch).startswith("L") and ch not in ALLOWED_SYMBOLS)
        for ch, k in sorted(odd.items()):
            kind = "combining mark" if unicodedata.category(ch).startswith("M") else "unexpected character"
            m = re.search(re.escape(ch), raw)
            rep("WARN", f"{h}: {kind} U+{ord(ch):04X} {unicodedata.name(ch, '?')} ({k}x), e.g. '{snippet(raw, m, 15)}'")

    # ---- text hygiene (parsed body text)
    X = "{%s}" % NS["x"]
    for h in spine_files:
        d = docs.get(h)
        body = d.find("x:body", NS) if d is not None else None
        if body is None:
            continue
        errata = bool(ERRATA_RE.search(h))
        parent = {c: p for p in body.iter() for c in p}
        for e in body.iter():
            tag = e.tag.replace(X, "")
            has_content = "".join(e.itertext()).strip() or e.find(".//x:img", NS) is not None
            decorative = bool(DECORATIVE_CLASSES & set((e.get("class") or "").split()))
            if tag in BLOCK_TAGS and not has_content and not len(e) and not decorative:
                rep("WARN", f"{h}: empty <{tag} class=\"{e.get('class') or ''}\">")
            elif tag in ("i", "b", "span") and not has_content:
                rep("WARN", f"{h}: empty <{tag}>")
            if tag in ("i", "b") and not (e.tail or "").strip() and e in parent:
                sib = list(parent[e])
                k = sib.index(e)
                if k + 1 < len(sib) and sib[k + 1].tag == e.tag:
                    rep("WARN", f"{h}: adjacent <{tag}>…</{tag}><{tag}> (merge?): '{''.join(e.itertext())[-20:]}'")
        # words, spacing, balance per paragraph / list item
        for p in body.iter():
            if p.tag not in (X + "p", X + "li"):
                continue
            t = text_with_breaks(p)
            if not errata:
                for w in re.findall(r"\w+", t):
                    scripts = {script_of(c) for c in w if c.isalpha()}
                    if len(scripts) > 1:
                        rep("ERROR", f"{h}: mixed-alphabet word '{w}' {sorted(scripts)} (look-alike letters?)")
                for m in re.finditer("[\"']", t):
                    rep("WARN", f"{h}: straight quote (book style is curly, see pipeline/curly_quotes.py): "
                                f"'{snippet(t, m)}'")
                for pat, what in SPACING:
                    for m in re.finditer(pat, t):
                        rep("WARN", f"{h}: {what}: '{snippet(t, m)}'")
            in_poem = False
            q = parent.get(p)
            while q is not None:
                if POEM_CLASS_RE.match(q.get("class") or ""):
                    in_poem = True
                    break
                q = parent.get(q)
            if in_poem or errata:
                continue
            for o, c in ("()", "[]", ("“", "”")):
                if t.count(o) != t.count(c):
                    rep("WARN", f"{h}: unbalanced {o}{c} in '{' '.join(t.split())[:60]}…'")

    # ---- proof-reading marks left by the generator (pipeline/gen_epub.py): words the OCR engines
    # read differently, to be checked on the scan and then unwrapped
    ocr_check = Counter()
    for h, d in docs.items():
        n = sum(1 for e in d.iter() if "ocrCheck" in (e.get("class") or "").split())
        if n:
            ocr_check[h] = n
    if ocr_check:
        worst = ", ".join(f"{os.path.basename(h)} {n}" for h, n in ocr_check.most_common(5))
        rep("INFO", f"OCR words still to check (span.ocrCheck): {sum(ocr_check.values())} in "
                    f"{len(ocr_check)} files (most: {worst})")

    print(f"\nletters: {len(letters)} ({nums[0] if nums else '-'}..{nums[-1] if nums else '-'}), "
          f"page anchors: {len(roman)} roman + {len(arabic)} arabic")
    print("summary:", dict(rep.counts) or "clean")
    sys.exit(1 if rep.counts["ERROR"] else 0)


if __name__ == "__main__":
    main()
