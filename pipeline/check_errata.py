#!/usr/bin/env python3
"""Verify a volume's errata pages (ErrataCorrected.xhtml, ErrataUncorrected.xhtml)
against the letter text and the page anchors.

Usage:
    python pipeline/check_errata.py <volume-dir> [--notes misprints.md]

<volume-dir> holds src/ and epub_files.txt (e.g. lovecraft-selected-letters-1).

Checks:
  * format: page span, arrow, bold on the misprint only, note style, whitespace,
    one list per group, headers ascending and unique, pages ascending in a group
  * header: the quoted text is found in the letter the header names
    ("Contents" = front matter, "Throughout the book" = whole book, no page)
  * corrected entries: the corrected form is in the text and the misprint is gone
  * uncorrected entries: the quoted text is in the text as printed
  * page: the quoted text lies on the page the entry gives (by <a id="pageN"> anchors)
  * duplicates within and across both lists
  * --notes: items in the working notes whose misprint appears in neither list

Entries with a note instead of a replacement ("comma removed") can't be applied
automatically; they are listed as INFO for a manual check.

Exit code 1 if any ERROR was reported.
"""
import argparse
import html
import os
import re
import sys
import xml.etree.ElementTree as ET

ARROW = "⇒"
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', " ": " "})
BLOCK_TAG = re.compile(r"</?(p|h\d|li|div|br|td|tr|aside|blockquote)\b")
ANCHOR = re.compile(r'<a id="page([0-9ivxlc]+)"')
FRONT_EXCLUDE = {"ErrataCorrected.xhtml", "ErrataUncorrected.xhtml", "nav.xhtml"}
WHOLE_BOOK = "Throughout the book"

counts = {"ERROR": 0, "WARN": 0, "INFO": 0}


def report(level, where, msg):
    counts[level] += 1
    print(f"{level:5} {where}: {msg}")


def norm(s):
    return re.sub(r"\s+", " ", s.translate(QUOTES)).strip()


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s))


class Book:
    """Plain text of every content file, with page anchors as offsets."""

    def __init__(self, text_dir, order):
        self.files = {}         # name -> (text, [(offset, page)])
        self.letters = {}       # "N" -> file name
        self.front = []         # front-matter files (Contents, Preface, ...)
        page = None
        for name in order:
            raw = open(os.path.join(text_dir, name), encoding="utf-8").read()
            m = re.search(r"<title>(\d+)\.", raw)
            if m:
                self.letters[m.group(1)] = name
            elif name not in FRONT_EXCLUDE:
                self.front.append(name)
            body = raw.split("<body", 1)[-1]
            buf, marks, space = [], [(0, page)], True
            for tok in re.split(r"(<[^>]+>)", body):
                if tok.startswith("<"):
                    a = ANCHOR.match(tok)
                    if a:
                        page = a.group(1)
                        marks.append((len(buf), page))
                    elif BLOCK_TAG.match(tok) and not space:
                        buf.append(" ")
                        space = True
                    continue
                for ch in html.unescape(tok).translate(QUOTES):
                    if ch.isspace():
                        if not space:
                            buf.append(" ")
                            space = True
                    else:
                        buf.append(ch)
                        space = False
            self.files[name] = ("".join(buf), marks)

    def page_at(self, name, off):
        page = None
        for o, p in self.files[name][1]:
            if o > off:
                break
            page = p
        return page

    def find(self, names, needle, any_case_first=False):
        """[(file, start_page, end_page)] for whole-word matches of needle.
        any_case_first: the quote may start mid-sentence ("we dined" matches "We dined")."""
        needle = norm(needle)
        if not needle:
            return []
        body = re.escape(needle)
        if any_case_first and needle[0].isalpha():
            body = f"[{needle[0].lower()}{needle[0].upper()}]" + re.escape(needle[1:])
        pre = r"(?<![\w])" if needle[0].isalnum() else ""
        post = r"(?![\w])" if needle[-1].isalnum() else ""
        pat = re.compile(pre + body + post)
        hits = []
        for n in names:
            for m in pat.finditer(self.files[n][0]):
                hits.append((n, self.page_at(n, m.start()), self.page_at(n, max(m.start(), m.end() - 1))))
        return hits


def parse_errata(path):
    raw = open(path, encoding="utf-8").read()
    groups = []
    for g in re.finditer(r'<div class="errataGroup">\s*<p class="errataHeader">(.*?)</p>(.*?)</div>', raw, re.S):
        header = strip_tags(g.group(1)).strip()
        items = []
        for li in re.finditer(r"<li>(.*?)</li>", g.group(2), re.S):
            line = raw.count("\n", 0, g.start(2) + li.start()) + 1
            items.append((line, li.group(1)))
        groups.append((header, raw.count("\n", 0, g.start()) + 1, g.group(2).count("<ul"), items))
    return raw, groups


def parse_item(body):
    """-> dict(pages, left_html, right_html, segments, misprint, replacement, note, note_only)"""
    d = {"pages": None}
    m = re.match(r'\s*<span class="errataPage">(.*?)</span>(.*)', body, re.S)
    if m:
        d["pages"], body = m.group(1), m.group(2)
    left, arrow, right = body.partition(ARROW)
    d["arrow"] = bool(arrow)
    d["left_html"], d["right_html"] = left, right
    d["segments"] = [(strip_tags(t), i % 2 == 1) for i, t in enumerate(re.split(r"</?b>", left))]
    d["misprint"] = norm("".join(t for t, _ in d["segments"]).replace(" / ", " "))
    note = re.search(r"<i>(.*?)</i>", right, re.S)
    d["note"] = strip_tags(note.group(1)) if note else None
    d["note_only"] = right.strip().startswith("<i>")
    rep = re.sub(r"\(\s*<i>.*", "", right, flags=re.S)        # drop "(<i>note</i>)" and what follows
    rep = re.sub(r"<p>.*", "", rep, flags=re.S)
    d["replacement"] = "" if d["note_only"] else norm(strip_tags(rep))
    return d


def page_list(label):
    """'Page 8' -> ['8'];  'Pages 54–55' -> ['54', '55'];  'Page x' -> ['x']"""
    label = re.sub(r"^Pages?\s*", "", label.strip()).rstrip(": ")
    m = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", label)
    if m:
        return [str(p) for p in range(int(m.group(1)), int(m.group(2)) + 1)]
    return re.findall(r"[0-9]+|[ivxlc]+", label)


def corrected_candidates(d):
    """Possible forms of the corrected passage, most specific first."""
    bolds = [t for t, b in d["segments"] if b]
    reps = [r.strip() for r in d["replacement"].split(";")] if d["replacement"] else []
    out = []
    if bolds and len(reps) == len(bolds):
        it = iter(reps)
        out.append("".join(next(it) if b else t for t, b in d["segments"]))
    if " " in d["replacement"] and not out:
        out.append(d["replacement"])            # replacement given as the full phrase ("N. Y. N. H. & H.")
    elif " " in d["replacement"] and len(d["replacement"]) > 8:
        out.append(d["replacement"])
    return [norm(c.replace(" / ", " ")) for c in out if norm(c)]


def check_format(fname, raw, groups, uncorrected):
    where = fname
    for i, line in enumerate(raw.split("\n"), 1):
        if line != line.rstrip():
            report("WARN", f"{where}:{i}", "trailing whitespace")
    prev = -1
    seen = set()
    for header, hline, nul, items in groups:
        w = f"{where}:{hline}"
        if header in seen:
            report("ERROR", w, f"duplicate header {header!r}")
        seen.add(header)
        if header.isdigit():
            if int(header) <= prev:
                report("WARN", w, f"header {header} out of order")
            prev = int(header)
        elif header not in ("Contents", WHOLE_BOOK):
            report("ERROR", w, f"unknown header {header!r} (letter number, 'Contents' or '{WHOLE_BOOK}')")
        if nul != 1:
            report("WARN", w, f"group {header} has {nul} <ul> lists (expected 1)")
        last_page = -1
        for line, body in items:
            w = f"{where}:{line}"
            d = parse_item(body)
            if d["pages"] is None:
                if header != WHOLE_BOOK:
                    report("ERROR", w, "missing <span class=\"errataPage\">")
            elif not re.fullmatch(r"(Page [0-9ivxlc]+|Pages \d+–\d+): ", d["pages"]):
                report("WARN", w, f"page label {d['pages']!r} (expected 'Page N: ' or 'Pages N–M: ')")
            if d["pages"] and re.match(r"Pages? (\d+)", d["pages"]):
                p = int(re.match(r"Pages? (\d+)", d["pages"]).group(1))
                if p < last_page:
                    report("WARN", w, "pages out of order within the letter")
                last_page = p
            if not d["arrow"]:
                report("WARN", w, f"no {ARROW}")
                continue
            if not any(b for _, b in d["segments"]) and not d["note_only"]:
                report("WARN", w, "misprint not in <b>")
            if "<b>" in d["right_html"]:
                report("WARN", w, "<b> after the arrow (bold belongs on the misprint)")
            if uncorrected and not d["note_only"]:
                report("WARN", w, f"uncorrected entry should be '{ARROW} <i>note</i>', not a replacement")
            if re.search(r"\S {2,}\S", body):
                report("WARN", w, "double space")
            if re.search(r"\.</i>\s*\)", body):
                report("WARN", w, "note ends with a period")
            if re.search(r"<i>[^<]*\)</i>", body) and not re.search(r"<i>[^<]*\([^<]*\)</i>", body):
                report("WARN", w, "closing parenthesis inside <i>")
            if body.count("(") != body.count(")"):
                report("WARN", w, "unbalanced parentheses")
            if d["note"] is not None and not d["note"].strip():
                report("WARN", w, "empty note")


def check_against_text(fname, groups, book, uncorrected, keys):
    for header, _, _, items in groups:
        if header == WHOLE_BOOK:
            names = list(book.files)
        elif header == "Contents":
            names = book.front
        elif header in book.letters:
            names = [book.letters[header]]
        else:
            if header.isdigit():
                report("ERROR", fname, f"no letter file with <title>{header}. ...</title>")
            continue
        for line, body in items:
            w = f"{fname}:{line} [{header}]"
            d = parse_item(body)
            key = (header, d["misprint"])
            if key in keys:
                report("ERROR", w, f"duplicate of {keys[key]}")
            else:
                keys[key] = f"{fname}:{line}"
            if not d["arrow"] or header == WHOLE_BOOK:
                continue
            want = page_list(d["pages"]) if d["pages"] else []
            if uncorrected:
                hits = book.find(names, d["misprint"], any_case_first=True)
                if not hits:
                    report("ERROR", w, f"quoted text not found in the letter: {d['misprint']!r}")
                    continue
            elif d["note_only"]:
                report("INFO", w, f"note-only entry ({d['note']}): check by hand")
                continue
            else:
                hits = []
                first_is_misprint = bool(d["segments"]) and d["segments"][0][1] or \
                    (len(d["segments"]) > 1 and not d["segments"][0][0])
                for c in corrected_candidates(d):
                    hits = book.find(names, c, any_case_first=not first_is_misprint)
                    if hits:
                        break
                still = [h for h in book.find(names, d["misprint"])]
                if still and d["misprint"] not in corrected_candidates(d):
                    report("ERROR", w, f"misprint still in the text: {d['misprint']!r}")
                if not hits:
                    if not still:
                        report("WARN", w, f"corrected form not found (check by hand): {corrected_candidates(d)}")
                    hits = still
                if not hits:
                    continue
            if want:
                pages = {p for _, a, b in hits for p in (a, b)}
                if not pages & set(want):
                    got = sorted({a for _, a, _ in hits}, key=lambda p: (len(p), p))
                    report("ERROR", w, f"page {', '.join(want)} in errata, text is on page {', '.join(map(str, got))}")


def check_notes(path, all_items):
    """Report working-note items whose misprint is in neither list (heuristic)."""
    skip = re.compile(r"shouldn't|should not|won't|not a misprint|exclude|no correction|not an error|"
                      r"doesn't seem|needs no|TODO", re.I)
    lefts = " \n ".join(norm(strip_tags(b.split(ARROW)[0])) for b in all_items)
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if "->" not in line or skip.search(line):
            continue
        left = re.sub(r"(?<!\*)\*[^*]+\*(?!\*)", "", line.split("->")[0]).strip(" -\t")  # drop *italic remarks*
        bold = re.findall(r"\*\*(.+?)\*\*", left)
        tokens = bold or [re.sub(r"[*\\]", "", left)]
        for t in tokens:
            t = norm(re.sub(r"\(.*?\)", "", t)).strip(" -")
            if t and t not in lefts:
                report("WARN", f"{os.path.basename(path)}:{i}", f"{t!r} is in neither errata list")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("volume_dir")
    ap.add_argument("--notes", help="working notes (misprints.md) to cross-check")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    text_dir = os.path.join(args.volume_dir, "src", "OEBPS", "Text")
    order = [os.path.basename(l.strip()) for l in open(os.path.join(args.volume_dir, "epub_files.txt"), encoding="utf-8")
             if l.strip().endswith(".xhtml") and "/Text/" in l.replace("\\", "/")]
    book = Book(text_dir, order)

    keys, all_items = {}, []
    for fname, uncorrected in (("ErrataCorrected.xhtml", False), ("ErrataUncorrected.xhtml", True)):
        path = os.path.join(text_dir, fname)
        if not os.path.exists(path):
            report("ERROR", fname, "missing")
            continue
        try:
            ET.parse(path)
        except ET.ParseError as e:
            report("ERROR", fname, f"not well-formed XML: {e}")
        raw, groups = parse_errata(path)
        check_format(fname, raw, groups, uncorrected)
        check_against_text(fname, groups, book, uncorrected, keys)
        all_items += [b for _, _, _, items in groups for _, b in items]

    if args.notes:
        check_notes(args.notes, all_items)

    print(f"\n{counts['ERROR']} errors, {counts['WARN']} warnings, {counts['INFO']} for manual check")
    sys.exit(1 if counts["ERROR"] else 0)


if __name__ == "__main__":
    main()
