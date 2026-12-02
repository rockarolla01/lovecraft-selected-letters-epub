#!/usr/bin/env python3
"""List the places where the OCR engines agree with each other but differ from the EPUB (Phase 0, step 3a).

Run it with the OCR venv (it reuses compare_ocr.py, which needs rapidfuzz):
    .venv-ocr/Scripts/python -I pipeline/find_epub_diffs.py <epub_src> <ocr_dir> [--out report.md] [--context 6]

<ocr_dir> holds one folder per engine with a <page>.txt per page image (as written by ocr_pages.py).
Where independent engines read the same thing and the EPUB says something else, the difference is
most likely real: a correction made in the EPUB (silently or listed in the errata) or a transcription
error left in the EPUB. Where only one engine differs, it is an OCR error and is not listed.

Engine families: every engine whose name starts with "tess" counts as one family (tess_eng and
tess_eng_best are the same program), every other engine is its own family. A difference is listed as
  agreed     when engines of two or more families give the same reading, and
  disputed   when engines of two or more families differ from the EPUB but disagree with each other
             (often OCR trouble on both sides; worth a look, lower priority).
Comparison ignores case, punctuation, quotes, dashes, hyphens, spacing and diacritics (words reduced to
letters and digits, compared without spaces), so only word-level differences are found. Also ignored:
old-style numerals read as letters ('I2I.' for 121.), running heads (also misread ones), and words
hyphenated across a page break (the EPUB anchor puts the whole word on one page). Pages of the Contents
are listed separately: their printed layout (letter numbers, page column) differs from the EPUB.

Differences already explained by an entry in ErrataCorrected.xhtml / ErrataUncorrected.xhtml (same page,
and the entry's bold printed text appears in the OCR reading) are marked as known.
"""
import argparse
import collections
import difflib
import glob
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare_ocr  # noqa: E402  (epub_pages, clean_ocr, normalise, best_page)

sys.stdout.reconfigure(encoding="utf-8")


def numeral_key(bare):
    """Old-style numerals: OCR reads 1 as I/l and 0 as O ('I2I' for 121, 'II' for 11). A token made only
    of digits and I/l/O/o (at least two characters, or one digit) is compared with I/l -> 1, O/o -> 0.
    Both sides are mapped the same way, so words like 'ill' or 'oil' still match themselves; single
    letters ('I', 'o') are left alone."""
    if re.fullmatch(r"[0-9ilo]+", bare) and (len(bare) > 1 or bare.isdigit()):
        return bare.replace("i", "1").replace("l", "1").replace("o", "0")
    return bare


def tokens(text):
    """[(display, bare)] for every token with letters or digits; display keeps case and punctuation.
    Tokens are split at punctuation inside them ('strictly,voluntary.', 'a.m.'), except apostrophes and
    hyphens; bare = letters and digits only, lower-case, with old-style numerals normalised."""
    out = []
    for t in compare_ocr.normalise(text, lower=False).split():
        parts = [p for p in re.split(r"[^\w'\-]+", t) if p]
        if len(parts) <= 1:
            parts = [t]
        for p in parts:
            plain = "".join(c for c in unicodedata.normalize("NFKD", p) if not unicodedata.combining(c))
            bare = numeral_key(re.sub(r"[^\w]", "", plain).lower())  # 'Pegāna' -> 'pegana'
            if bare:
                out.append((p if len(parts) > 1 else t, bare))
    return out


def trim_page_break_fragments(ocr, ep):
    """A word hyphenated across a page break is a fragment in the OCR ('op-' at the end of one page,
    'portune' at the start of the next) but whole on the page where the EPUB's anchor puts it."""
    ocr = list(ocr)
    if ocr and ocr[-1][0].endswith("-"):
        ocr.pop()
    if ocr and ep and ocr[0][1] != ep[0][1] and len(ocr[0][1]) >= 2 and ep[0][1].endswith(ocr[0][1]):
        ocr[0] = (ocr[0][0], ep[0][1])
    return ocr


def family(engine):
    return "tesseract" if engine.startswith("tess") else engine


def diff_spans(ocr_bare, ep_bare):
    """Non-equal opcodes as EPUB index intervals, and the EPUB->OCR index map of equal tokens."""
    sm = difflib.SequenceMatcher(None, ocr_bare, ep_bare, autojunk=False)
    spans, anchor = [], {}
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(j2 - j1):
                anchor[j1 + k] = i1 + k
        else:
            spans.append((j1, j2))
    return spans, anchor


def merge(intervals):
    """Merge overlapping or touching [a, b) intervals (insertions are empty intervals [a, a))."""
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def ocr_range(anchor, c1, c2, n_ocr):
    """OCR token range that corresponds to EPUB tokens [c1, c2), from the nearest equal tokens around it."""
    before = [j for j in anchor if j < c1]
    after = [j for j in anchor if j >= c2]
    start = anchor[max(before)] + 1 if before else 0
    end = anchor[min(after)] if after else n_ocr
    return start, max(start, end)


def page_set(label):
    """'Page 81' -> {'81'}; 'Pages 54–55' -> {'54', '55'}; roman numerals kept as they are."""
    m = re.search(r"Pages?\s+(\w+)(?:\s*[–-]\s*(\w+))?", label)
    if not m:
        return None
    a, b = m.group(1), m.group(2)
    if b and a.isdigit() and b.isdigit():
        return {str(p) for p in range(int(a), int(b) + 1)}
    return {a} | ({b} if b else set())


def read_errata(src):
    """[(list name, pages or None for 'everywhere', [bold printed forms as bare token lists], entry text)]"""
    entries = []
    for name in ("ErrataCorrected", "ErrataUncorrected"):
        path = os.path.join(src, "OEBPS", "Text", name + ".xhtml")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            html = f.read()
        for li in re.findall(r"<li>(.*?)</li>", html, re.S):
            page_html = re.search(r'<span class="errataPage">(.*?)</span>', li, re.S)
            pages = page_set(re.sub("<[^>]+>", "", page_html.group(1))) if page_html else None
            bold = [[b for _, b in tokens(re.sub("<[^>]+>", "", x))] for x in re.findall(r"<b>(.*?)</b>", li, re.S)]
            text = re.sub(r"\s+", " ", re.sub("<[^>]+>", "", li)).strip()
            entries.append((name, pages, [b for b in bold if b], text))
    return entries


def page_files(src):
    """{page label: spine file it starts in}, from the <a id="pageN"> anchors."""
    out = {}
    for f in compare_ocr.merge_text.spine_files(src):
        with open(os.path.join(src, f), encoding="utf-8") as fh:
            for label in re.findall(r'id="page(\w+)"', fh.read()):
                out.setdefault(label, os.path.basename(f))
    return out


def contains(seq, sub):
    return any(seq[i:i + len(sub)] == sub for i in range(len(seq) - len(sub) + 1))


def known_errata(errata, label, reading):
    for name, pages, bolds, text in errata:
        if pages is not None and label not in pages:
            continue
        for b in bolds:
            if reading and (contains(reading, b) or contains(b, reading)):
                return f"{name}: {text}"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("epub_src")
    ap.add_argument("ocr_dir")
    ap.add_argument("--out", help="Markdown report (default: <ocr_dir>/epub_diffs.md)")
    ap.add_argument("--context", type=int, default=6, help="EPUB words shown on each side (default 6)")
    ap.add_argument("--min-match", type=float, default=0.5,
                    help="skip images whose words match no EPUB page this well (plates, blank pages)")
    args = ap.parse_args()
    out_path = args.out or os.path.join(args.ocr_dir, "epub_diffs.md")

    engines = sorted(d for d in os.listdir(args.ocr_dir)
                     if os.path.isdir(os.path.join(args.ocr_dir, d)) and glob.glob(os.path.join(args.ocr_dir, d, "*.txt")))
    if len({family(e) for e in engines}) < 2:
        sys.exit(f"need engines from at least two families (e.g. doctr and tess_*), found: {engines}")

    pages = compare_ocr.epub_pages(args.epub_src)
    page_toks = {k: tokens(v) for k, v in pages.items()}
    pages_bare = {k: collections.Counter(b for _, b in v) for k, v in page_toks.items()}
    errata = read_errata(args.epub_src)
    order = {label: n for n, label in enumerate(pages)}
    in_file = page_files(args.epub_src)
    layout_files = {"Contents.xhtml", "nav.xhtml"}  # printed layout differs (letter numbers, page columns)

    names = sorted({os.path.splitext(os.path.basename(p))[0]
                    for e in engines for p in glob.glob(os.path.join(args.ocr_dir, e, "*.txt"))})
    found, skipped = [], []
    for name in names:
        ocr = {}
        for e in engines:
            p = os.path.join(args.ocr_dir, e, name + ".txt")
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    ocr[e] = tokens(compare_ocr.clean_ocr(f.read()))
        ref = "doctr" if "doctr" in ocr else next(iter(ocr))
        label, score = compare_ocr.best_page([b for _, b in ocr[ref]], pages_bare)
        if label is None or score < args.min_match:
            skipped.append((name, label, score))
            continue
        ep = page_toks[label]
        ep_bare = [b for _, b in ep]
        aligned = {}
        intervals = []
        for e, toks in ocr.items():
            toks = trim_page_break_fragments(toks, ep)
            spans, anchor = diff_spans([b for _, b in toks], ep_bare)
            aligned[e] = (toks, anchor)
            intervals += spans
        for c1, c2 in merge(intervals):
            readings = {}
            for e, (toks, anchor) in aligned.items():
                s, t = ocr_range(anchor, c1, c2, len(toks))
                readings[e] = toks[s:t]
            # compare with spaces removed: 'Cavea' = 'Cave a', 'IO- 20-30' = '10-20-30' (spacing only)
            epub_here = "".join(ep_bare[c1:c2])
            differ = {e: r for e, r in readings.items() if "".join(b for _, b in r) != epub_here}
            fams = collections.defaultdict(set)  # reading without spaces -> families
            for e, r in differ.items():
                fams["".join(b for _, b in r)].add(family(e))
            agreed = [r for r, f in fams.items() if len(f) >= 2]
            if agreed:
                kind = "agreed"
                reading = next([b for _, b in r] for e, r in differ.items() if "".join(b for _, b in r) == agreed[0])
            elif len({family(e) for e in differ}) >= 2:
                kind, reading = "disputed", None
            else:
                continue  # only one engine family differs: an OCR error
            known = known_errata(errata, label, reading) if reading is not None else None
            found.append({
                "page": label, "image": name, "kind": kind, "known": known,
                "epub": " ".join(d for d, _ in ep[c1:c2]) or "(nothing)",
                "before": " ".join(d for d, _ in ep[max(0, c1 - args.context):c1]),
                "after": " ".join(d for d, _ in ep[c2:c2 + args.context]),
                "readings": {e: " ".join(d for d, _ in r) or "(nothing)" for e, r in readings.items()},
                "agreeing": sorted(e for e, r in differ.items()
                                   if reading is not None and "".join(b for _, b in r) == "".join(reading)),
            })

    found.sort(key=lambda x: (order.get(x["page"], 0), x["image"]))
    for x in found:
        x["layout"] = in_file.get(x["page"]) in layout_files
    text = [x for x in found if not x["layout"]]
    groups = [
        ("New: engines agree, EPUB differs", [x for x in text if x["kind"] == "agreed" and not x["known"]]),
        ("Already in the errata", [x for x in found if x["known"]]),
        ("Disputed: engines differ from the EPUB and from each other", [x for x in text if x["kind"] == "disputed"]),
        ("Contents pages (layout differs from the EPUB: letter numbers, page columns)",
         [x for x in found if x["layout"] and not x["known"]]),
    ]
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("# OCR vs EPUB: differences where the engines agree\n\n")
        f.write(f"Engines: {', '.join(engines)}. Images: {len(names)}, matched to pages: {len(names) - len(skipped)}.\n")
        f.write("Each item: the EPUB text with the differing words in **bold**, then what each engine read there.\n")
        f.write("Decide for each: correction (errata) / transcription error in the EPUB (revert) / OCR error (ignore).\n")
        for title, items in groups:
            f.write(f"\n## {title} ({len(items)})\n")
            for x in items:
                f.write(f"\n### p. {x['page']} ({x['image']})\n\n")
                f.write(f"- EPUB: {x['before']} **{x['epub']}** {x['after']}\n")
                for e in engines:
                    if e in x["readings"]:
                        mark = " (agrees)" if e in x["agreeing"] else ""
                        f.write(f"- {e}: `{x['readings'][e]}`{mark}\n")
                if x["known"]:
                    f.write(f"- known: {x['known']}\n")
        if skipped:
            f.write(f"\n## Images not matched to a page ({len(skipped)})\n\n")
            for name, label, score in skipped:
                f.write(f"- {name} (best: p. {label}, {score:.2f})\n")
    for title, items in groups:
        print(f"{title}: {len(items)}")
    if skipped:
        print(f"images not matched to a page: {len(skipped)}")
    print(f"report: {out_path}")


if __name__ == "__main__":
    main()
