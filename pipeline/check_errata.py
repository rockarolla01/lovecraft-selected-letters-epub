#!/usr/bin/env python3
"""Verify a volume's errata pages (ErrataCorrected.xhtml, ErrataUncorrected.xhtml)
against the letter text and the page anchors.

Usage:
    python pipeline/check_errata.py <volume-dir> [--notes misprints.md]

<volume-dir> holds src/ and epub_files.txt (e.g. lovecraft-selected-letters-1).

Checks:
  * format: page span, arrow, bold on the misprint only, note style, whitespace,
    one list per group, headers ascending and unique, pages ascending in a group
    (each <h2> section of a page is ordered on its own)
  * notes: short inline notes "(<i>lower case, no period</i>)"; long ones in a
    <p|div class="errataNote"> block at the end of the entry, written as sentences
    (capital letter, final period)
  * header: the quoted text is found in the letter the header names ("Letter N";
    front matter: "Contents", "Illustrations", "Preface", each its own file, in that
    order before the letters; "Throughout the book" = whole book, no page)
  * corrected entries: the corrected form is in the text and the misprint is gone
  * uncorrected entries: the quoted text is in the text as printed
  * page: the quoted text lies on the page the entry gives (by <a id="pageN"> anchors)
  * page link: the label is <a href="File.xhtml#pageN">, N is the (first) page of the
    label, and File.xhtml holds that anchor (pipeline/link_errata.py adds the links);
    if the anchor is in another file (the letter starts partway down page N), the label
    links to the start of the entry's own file instead: <a href="Section0004.xhtml">
  * duplicates within and across both lists
  * NoCorrection edition (docs/editions.md): every corrected entry can be reverted, i.e. its
    corrected phrase is found exactly once on its page (or in its file) and the change stays inside
    one text node; or the <li> has an id with a valid record in <volume-dir>/errata_overrides.toml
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errata_lib  # noqa: E402

ARROW = "⇒"
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', " ": " "})
BLOCK_TAG = re.compile(r"</?(p|h\d|li|div|br|td|tr|aside|blockquote)\b")
ANCHOR = re.compile(r'<a id="page([0-9ivxlc]+)"')
FRONT_EXCLUDE = {"ErrataCorrected.xhtml", "ErrataUncorrected.xhtml", "nav.xhtml"}
WHOLE_BOOK = "Throughout the book"
# front-matter groups, in book order (before the letters), each checked against its own file
FRONT_HEADERS = {"Contents": "Contents.xhtml", "Illustrations": "Illustrations.xhtml", "Preface": "Preface.xhtml"}
NOTE_BLOCK = re.compile(r'\s*<(p|div) class="errataNote">(.*?)</\1>', re.S)
NOTE_MARK = re.compile(r"\x00(\d+)\x00")
INLINE_NOTE_MAX = 70      # longer inline notes belong in an errataNote block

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
        self.anchors = {}       # page -> file name holding <a id="pageN">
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
                        self.anchors.setdefault(page, name)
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
    """-> raw, notes, groups. Note blocks (which hold their own <p>, <ul>, <li>) are cut out
    of the entries and replaced by a NUL-delimited index mark, keeping the line count."""
    raw = open(path, encoding="utf-8").read()
    notes = []

    def cut(m):
        notes.append(m.group(2))
        return f"\x00{len(notes) - 1}\x00" + "\n" * m.group(0).count("\n")

    text = NOTE_BLOCK.sub(cut, raw)
    sections = [m.start() for m in re.finditer(r"<h2\b", text)]
    groups = []
    for g in re.finditer(r'<div class="errataGroup">\s*<p class="errataHeader">(.*?)</p>(.*?)</div>', text, re.S):
        header = strip_tags(g.group(1)).strip()
        section = sum(1 for pos in sections if pos < g.start())
        items = []
        for li in re.finditer(r"<li\b([^>]*)>(.*?)</li>", g.group(2), re.S):
            line = text.count("\n", 0, g.start(2) + li.start()) + 1
            attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', li.group(1)))
            items.append((line, li.group(2), attrs))
        groups.append((header, text.count("\n", 0, g.start()) + 1, g.group(2).count("<ul"), items, section))
    return raw, notes, groups


def letter_number(header):
    """'Letter 12' -> '12'; anything else -> None"""
    m = re.fullmatch(r"Letter (\d+)", header)
    return m.group(1) if m else None


def parse_item(body):
    """-> dict(pages, left_html, right_html, segments, misprint, replacement, note, note_only)"""
    d = {"pages": None, "blocks": [int(n) for n in NOTE_MARK.findall(body)]}
    d["block_last"] = not d["blocks"] or not NOTE_MARK.split(body)[-1].strip()
    body = NOTE_MARK.sub("", body)
    m = re.match(r'\s*<span class="errataPage">(.*?)</span>(.*)', body, re.S)
    d["href"] = None
    if m:
        d["pages"], body = m.group(1), m.group(2)
        a = re.fullmatch(r'<a href="([^"]*)">([^<]*)</a>(.*)', d["pages"], re.S)
        if a:
            d["href"], d["pages"] = a.group(1), a.group(2) + a.group(3)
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


def check_note_block(w, note):
    text = norm(strip_tags(note))
    if not text:
        report("WARN", w, "empty errataNote block")
        return
    first = re.sub(r"^\W+", "", text)
    if first and not (first[0].isupper() or first[0].isdigit()):
        report("WARN", w, "errataNote should start with a capital letter")
    if not text.endswith("."):
        report("WARN", w, "errataNote should end with a period")
    for li in re.findall(r"<li>(.*?)</li>", note, re.S):
        if not re.search(r"[.;]$", norm(strip_tags(li))):
            report("WARN", w, "list item in errataNote should end with ';' or '.'")


def check_format(fname, raw, notes, groups, uncorrected):
    where = fname
    for i, line in enumerate(raw.split("\n"), 1):
        if line != line.rstrip():
            report("WARN", f"{where}:{i}", "trailing whitespace")
    front_order = list(FRONT_HEADERS)
    prev, prev_front, cur_section = -1, -1, 0
    seen = set()
    for header, hline, nul, items, section in groups:
        w = f"{where}:{hline}"
        if section != cur_section:
            prev, prev_front, cur_section, seen = -1, -1, section, set()
        if header in seen:
            report("ERROR", w, f"duplicate header {header!r}")
        seen.add(header)
        num = letter_number(header)
        if num:
            if int(num) <= prev:
                report("WARN", w, f"header {header} out of order")
            prev = int(num)
        elif header in FRONT_HEADERS:
            k = front_order.index(header)
            if prev >= 0 or k <= prev_front:
                report("WARN", w, f"header {header} out of order (front matter: {', '.join(front_order)}, "
                       "before the letters)")
            prev_front = k
        elif header != WHOLE_BOOK:
            report("ERROR", w, f"unknown header {header!r} ('Letter N', {', '.join(map(repr, FRONT_HEADERS))} "
                   f"or '{WHOLE_BOOK}')")
        if nul != 1:
            report("WARN", w, f"group {header} has {nul} <ul> lists (expected 1)")
        last_page = -1
        for line, body, attrs in items:
            w = f"{where}:{line}"
            d = parse_item(body)
            if d["pages"] is None:
                if header != WHOLE_BOOK:
                    report("ERROR", w, "missing <span class=\"errataPage\">")
            elif not re.fullmatch(r"(Page [0-9ivxlc]+|Pages \d+–\d+): ", d["pages"]):
                report("WARN", w, f"page label {d['pages']!r} (expected 'Page N: ' or 'Pages N–M: ')")
            if d["pages"] is not None and d["href"] is None:
                report("WARN", w, "page label is not a link (run pipeline/link_errata.py)")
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
            inline = re.search(r"<i>((?:(?!<i>).)*?)</i>\s*\)?\s*$", d["right_html"], re.S)
            if inline and (d["note_only"] or re.search(r"\(\s*<i>", d["right_html"])):
                t = norm(strip_tags(inline.group(1)))
                if len(t) > INLINE_NOTE_MAX:
                    report("WARN", w, f"inline note is {len(t)} chars: move it into an errataNote block")
                if d["note_only"] and t.endswith("."):
                    report("WARN", w, "inline note ends with a period")
            if not d["block_last"]:
                report("WARN", w, "errataNote block must come last in the entry")
            for n in d["blocks"]:
                check_note_block(w, notes[n])


def check_against_text(fname, groups, book, uncorrected, keys):
    for header, _, _, items, _ in groups:
        num = letter_number(header)
        if header == WHOLE_BOOK:
            names = list(book.files)
        elif header in FRONT_HEADERS:
            names = [n for n in book.front if n == FRONT_HEADERS[header]]
            if not names:
                report("ERROR", fname, f"header {header!r}: no {FRONT_HEADERS[header]} in the book")
                continue
        elif num in book.letters:
            names = [book.letters[num]]
        else:
            if num:
                report("ERROR", fname, f"no letter file with <title>{num}. ...</title>")
            continue
        for line, body, attrs in items:
            w = f"{fname}:{line} [{header}]"
            d = parse_item(body)
            key = (header, d["misprint"])
            if key in keys:
                report("ERROR", w, f"duplicate of {keys[key]}")
            else:
                keys[key] = f"{fname}:{line}"
            want = page_list(d["pages"]) if d["pages"] else []
            if d["href"] is not None:
                target, _, frag = d["href"].partition("#")
                own = names[0] if len(names) == 1 else None
                if not frag and want:
                    where = book.anchors.get(want[0])
                    if target != own:
                        report("ERROR", w, f"page link {d['href']!r}: expected the entry's own file {own}")
                    elif where == own:
                        report("ERROR", w, f"page link {d['href']!r}: page{want[0]} is in this file, "
                               f"link to {own}#page{want[0]}")
                elif want and frag != f"page{want[0]}":
                    report("ERROR", w, f"page link {d['href']!r} doesn't match the label (page{want[0]})")
                elif frag.startswith("page") and book.anchors.get(frag[4:]) == target != own and own:
                    report("ERROR", w, f"page link {d['href']!r} leads out of {own}: link to {own} instead")
                elif frag.startswith("page") and book.anchors.get(frag[4:]) != target:
                    where = book.anchors.get(frag[4:])
                    report("ERROR", w, f"page link {d['href']!r}: anchor "
                           + (f"is in {where}" if where else "not found"))
            if not d["arrow"] or header == WHOLE_BOOK:
                continue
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


def revert_plan(volume_dir, text_dir, order, groups, book):
    """How to revert every corrected entry for the NoCorrection edition (docs/editions.md).

    -> edits {path relative to OEBPS: [(raw_a, raw_b, new_raw)]} on the files as they are now,
       problems [(level, where, message)], count of entries planned.
    An entry is reverted from its own text when its corrected phrase is found exactly once (on its
    page, else in its file), or by its override record (<li id> + errata_overrides.toml)."""
    fname = "ErrataCorrected.xhtml"
    problems, edits, planned = [], {}, 0
    xtexts, page = {}, None
    for name in order:
        if name in FRONT_EXCLUDE - {"nav.xhtml"}:
            continue
        # newline="": the edits' offsets must match the files as make_edition.py reads them (CRLF kept)
        x = errata_lib.XText(open(os.path.join(text_dir, name), encoding="utf-8", newline="").read(), page)
        xtexts[name], page = x, x.last_page
    raws = {}
    oebps = os.path.dirname(text_dir)
    for d, _, fs in os.walk(oebps):
        for f in sorted(fs):
            if f.endswith((".xhtml", ".ncx", ".opf")) and f not in FRONT_EXCLUDE - {"nav.xhtml"}:
                rel = os.path.relpath(os.path.join(d, f), oebps).replace(os.sep, "/")
                raws[rel] = open(os.path.join(d, f), encoding="utf-8", newline="").read()
    try:
        overrides = errata_lib.load_overrides(volume_dir)
    except Exception as e:          # noqa: BLE001 (a TOML syntax error is reported, not raised)
        problems.append(("ERROR", errata_lib.OVERRIDES, f"can't read: {e}"))
        overrides = {}

    def add(file_edits):
        for name, es in file_edits.items():
            edits.setdefault(name if "/" in name else "Text/" + name, []).extend(es)

    used = set()
    for header, _, _, items, _ in groups:
        num = letter_number(header)
        own = book.letters.get(num) if num else FRONT_HEADERS.get(header)
        for line, body, attrs in items:
            w = f"{fname}:{line} [{header}]"
            d = parse_item(body)
            eid = attrs.get("id")
            if eid in overrides:
                used.add(eid)
                es, probs = errata_lib.override_edits(eid, overrides[eid], xtexts, raws)
                problems += [("ERROR", w, f"override {p}") for p in probs]
                if not probs:
                    add(es)
                    planned += 1
                continue
            if eid:
                problems.append(("ERROR", w, f"id={eid!r} has no record in {errata_lib.OVERRIDES}"))
                continue
            phrases = None if header == WHOLE_BOOK or not d["arrow"] else                 errata_lib.entry_phrases(d["left_html"], d["right_html"])
            if phrases is None:
                problems.append(("ERROR", w, "can't be reverted from the entry's text: give the <li> an id "
                                 f"and a record in {errata_lib.OVERRIDES}"))
                continue
            corrected, printed = phrases
            x = xtexts.get(own)
            if x is None:
                problems.append(("ERROR", w, f"no file for group {header!r}"))
                continue
            hits = x.find(errata_lib.norm(corrected), any_case_first=True)
            want = set(page_list(d["pages"])) if d["pages"] else set()
            on_page = [h for h in hits if x.pages_of(*h) & want]
            cand = on_page or hits
            if len(cand) != 1:
                where = f"on page {', '.join(sorted(want))}" if on_page else f"in {own}"
                problems.append(("ERROR", w, f"corrected phrase {corrected!r} found {len(cand)} times {where}: "
                                 "widen the context so the entry can be reverted"))
                continue
            try:
                add({own: errata_lib.revert_edits(x, *cand[0], corrected, printed)})
                planned += 1
            except ValueError as e:
                problems.append(("ERROR", w, f"can't revert {corrected!r}: {e}"))
    for eid in sorted(set(overrides) - used):
        problems.append(("WARN", errata_lib.OVERRIDES, f"record {eid!r} matches no <li id> in {fname}"))
    return edits, problems, planned


def check_editions(volume_dir, text_dir, order, groups, book):
    """Every corrected entry can be reverted for the NoCorrection edition."""
    _, problems, _ = revert_plan(volume_dir, text_dir, order, groups, book)
    for level, where, msg in problems:
        report(level, where, msg)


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
    ap.add_argument("--notes", help="optional draft of future errata (misprints.md) to cross-check")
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
        raw, notes, groups = parse_errata(path)
        check_format(fname, raw, notes, groups, uncorrected)
        check_against_text(fname, groups, book, uncorrected, keys)
        if not uncorrected:
            check_editions(args.volume_dir, text_dir, order, groups, book)
        all_items += [NOTE_MARK.sub("", b) for _, _, _, items, _ in groups for _, b, _ in items]

    if args.notes and not os.path.exists(args.notes):
        print(f"(no draft notes at {args.notes}: skipped, the file is optional)")
    elif args.notes:
        check_notes(args.notes, all_items)

    print(f"\n{counts['ERROR']} errors, {counts['WARN']} warnings, {counts['INFO']} for manual check")
    sys.exit(1 if counts["ERROR"] else 0)


if __name__ == "__main__":
    main()
