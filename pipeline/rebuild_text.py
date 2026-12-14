#!/usr/bin/env python3
"""Rebuild a volume's letter text from per-page OCR (Phase 3 of docs/plan.md).

Reads Tesseract hOCR pages (word boxes) plus the page images, and writes one lightly marked-up text
file that a person can edit by hand before it is turned into XHTML:

    .venv/Scripts/python -I pipeline/rebuild_text.py <hocr_dir> <image_dir> <out.txt>
        [--report report.md] [--first-letter 179] [--vocab-src lovecraft-selected-letters-1/src]

What it does, page by page (pages in file-name order, e.g. p006_2R before p007_1L):
- drops the running head and folios; reads the printed folio and puts a page marker {{N}} where
  each printed page starts (the folio sequence is checked and repaired: see the report);
- pages with (almost) no text are plates: `%% plate <page>`;
- classifies each line by its position: paragraph start (first-line indent), continuation (flush
  left), right-aligned (heading, signature), indented (verse, quotation), centered;
- builds letters: `## N. TO ...` title, `>>` heading lines, `::` salutation, paragraphs, `<<`
  signature lines;
- joins the lines of a paragraph, removing line-end hyphens where the joined word is known
  (book vocabulary, Vol. 1 text, Hunspell dictionaries, lexicon/words.txt);
- finds blank rules (printed ______ for suppressed words, which OCR drops) in the image: {___};
- turns runs of tiny glyphs (spaced dots, which OCR reads as junk) into ". . . .".

Output format (one block per line; blank lines between blocks; `??` lines are comments):
    %% plate p010_1L            a plate page (illustration)
    ## 179. TO JAMES F. MORTON  letter title
    >> Via Clintonia            heading line (address/date), one per printed line
    :: Dear Sir:—               salutation (one block; printed lines joined)
    Text of a paragraph...      paragraph with a first-line indent
    |  Text...                  paragraph without first-line indent (e.g. after a quotation)
    ~~ 2.0 | line               indented line (verse/quotation), indent in em
    << 1.5/0.0 | H. P. L.       signature or other right-aligned line: left indent / right gap in em
    ^^ text                     footnote (small print at a page bottom)
Inline: {{N}} printed page N starts here; {___} a blank rule; ". . . ." dot run.
"""
import argparse
import collections
import glob
import html
import os
import re
import statistics
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


# ---------------------------------------------------------------- hOCR parsing

class Word:
    __slots__ = ("text", "x0", "y0", "x1", "y1", "conf", "doubt", "voted", "slant")

    def __init__(self, text, x0, y0, x1, y1, conf):
        self.text, self.x0, self.y0, self.x1, self.y1, self.conf = text, x0, y0, x1, y1, conf
        self.doubt, self.voted, self.slant = None, False, None


class Line:
    def __init__(self, x0, y0, x1, y1, size, words):
        self.x0, self.y0, self.x1, self.y1, self.size, self.words = x0, y0, x1, y1, size, words
        self.kind = None
        self.indent = 0.0   # in em, from the page's left margin
        self.rgap = 0.0     # in em, from the page's right margin

    @property
    def text(self):
        return " ".join(w.text for w in self.words)


LINE_RE = re.compile(r"<span class='ocr_(?:line|header|caption|textfloat)' id='[^']*' title=\"bbox (\d+) (\d+) (\d+) (\d+);[^\"]*?x_size ([\d.]+)[^\"]*\">")
WORD_RE = re.compile(r"<span class='ocrx_word' id='[^']*' title='bbox (\d+) (\d+) (\d+) (\d+); x_wconf (\d+)'[^>]*>(.*?)</span>", re.S)


def read_hocr(path):
    t = open(path, encoding="utf-8").read()
    starts = list(LINE_RE.finditer(t))
    lines = []
    for i, m in enumerate(starts):
        body = t[m.end(): starts[i + 1].start() if i + 1 < len(starts) else len(t)]
        words = []
        for w in WORD_RE.finditer(body):
            txt = html.unescape(re.sub(r"<[^>]+>", "", w.group(6))).strip()
            if txt:
                words.append(Word(txt, *map(int, w.groups()[:4]), int(w.group(5))))
        if words:
            x0, y0, x1, y1 = map(int, m.groups()[:4])
            lines.append(Line(x0, y0, x1, y1, float(m.group(5)), words))
    lines.sort(key=lambda l: l.y0)
    # Tesseract sometimes splits one printed line in two (a list label, a wide gap): merge lines that
    # overlap vertically by more than half and don't overlap horizontally
    merged = []
    for l in lines:
        for m in merged[-3:]:
            ov = min(l.y1, m.y1) - max(l.y0, m.y0)
            if ov > 0.5 * min(l.y1 - l.y0, m.y1 - m.y0) and (l.x0 >= m.x1 or l.x1 <= m.x0):
                m.words = sorted(m.words + l.words, key=lambda w: w.x0)
                m.x0, m.x1 = min(m.x0, l.x0), max(m.x1, l.x1)
                m.y0, m.y1 = min(m.y0, l.y0), max(m.y1, l.y1)
                m.size = max(m.size, l.size)
                break
        else:
            merged.append(l)
    return merged


# ---------------------------------------------------------------- folios

def parse_arabic(s):
    """Old-style figures: 1 is read as I, l, i, r, t, T; 0 as o, O."""
    s = s.strip(".,:;'‘’\"|")
    if not s or len(s) > 4:
        return None
    m = s.translate(str.maketrans({"I": "1", "l": "1", "i": "1", "r": "1", "t": "1", "T": "1", "o": "0", "O": "0",
                                   "z": "2", "Z": "2", "S": "5", "s": "5", "g": "9", "B": "8"}))
    return int(m) if m.isdigit() and re.search(r"\d", s) or (m.isdigit() and len(s) >= 2) else None


def parse_roman(s):
    s = s.strip(".,:;'").lower().replace("1", "i").replace("l", "i")
    if not s or not re.fullmatch(r"[ivxlc]+", s):
        return None
    total = 0
    for i, ch in enumerate(s):
        v = ROMAN[ch]
        total += -v if i + 1 < len(s) and ROMAN[s[i + 1]] > v else v
    return total


def strip_furniture(lines, width):
    """Remove running head (top) and folio (bottom); return (lines, folio or None, head_kind)."""
    folio = None
    kind = None
    if lines:
        top = lines[0]
        t = top.text
        if re.search(r"S\s*E\s*L\s*E\s*C\s*T\s*E\s*D|LETTERS", t, re.I) and len(top.words) <= 5:
            for w in top.words:
                if not re.search(r"[A-Za-z]{3}", w.text) or re.fullmatch(r"[xvilXVIL1]+", w.text):
                    n = parse_arabic(w.text)
                    if n is not None:
                        folio, kind = n, "arabic"
                    elif parse_roman(w.text):
                        folio, kind = parse_roman(w.text), "roman"
            lines = lines[1:]
    if lines:
        bot = lines[-1]
        if len(bot.words) == 1 and len(bot.text) <= 4 and (bot.x1 - bot.x0) < width * 0.1:
            n = parse_arabic(bot.text)
            if n is not None:
                folio, kind = n, "arabic"
                lines = lines[:-1]
    return lines, folio, kind


def assign_pages(pages, report):
    """Give each text page a printed page number. The folio sequence is +1 per text page (plates are
    not numbered); take the offset (folio - text-page index) that most pages agree on within runs."""
    text_pages = [p for p in pages if not p["plate"]]
    offsets = collections.Counter()
    for i, p in enumerate(text_pages):
        if p["folio"] is not None:
            offsets[p["folio"] - i] += 1
    if not offsets:
        return
    # one offset for the whole book: misread folios are scattered, so the most common offset wins.
    # If a volume has unnumbered text pages the offset changes there; the report then shows a run of
    # disagreeing folios, and the image list has to be fixed by hand.
    known = [i for i, p in enumerate(text_pages) if p["folio"] is not None]
    off, n_off = offsets.most_common(1)[0]
    report.append(f"Offset folio − text-page index = {off} on {n_off} of {len(known)} pages read.")
    mismatches = []
    for i, p in enumerate(text_pages):
        p["number"] = i + off
        if p["folio"] is not None and p["folio"] != p["number"]:
            mismatches.append((p["name"], p["folio"], p["number"]))
    report.append(f"Folios read on {len(known)} of {len(text_pages)} text pages; "
                  f"{len(mismatches)} disagree with the sequence (OCR misreads, repaired).")
    if mismatches:
        report.append("")
        report.append("| Image | Folio read | Page assigned |")
        report.append("|---|---|---|")
        for n, f, a in mismatches:
            report.append(f"| {n} | {f} | {a} |")
    report.append("")


# ---------------------------------------------------------------- geometry

def page_margins(lines):
    """Left margin as a function of y (pages are slightly skewed) and the right margin, from full lines."""
    if not lines:
        return (lambda y: 0), (lambda y: 0), 85.0
    maxw = max(l.x1 - l.x0 for l in lines)
    full = [l for l in lines if (l.x1 - l.x0) > 0.8 * maxw]
    em = statistics.median([l.size for l in lines]) if lines else 85.0
    if len(full) < 3:
        x0 = min(l.x0 for l in lines)
        x1 = max(l.x1 for l in lines)
        return (lambda y: x0), (lambda y: x1), em
    # full lines that start flush left: x0 within ~0.5 em of the lowest values
    xs = sorted(l.x0 for l in full)
    base = xs[len(xs) // 5]
    flush = [l for l in full if l.x0 < base + 0.5 * em]
    right = [l for l in full]

    def fit(pts):
        if len(pts) < 3:
            c = statistics.median(v for _, v in pts)
            return lambda y: c
        ys = [y for y, _ in pts]
        vs = [v for _, v in pts]
        my, mv = statistics.mean(ys), statistics.mean(vs)
        var = sum((y - my) ** 2 for y in ys)
        b = sum((y - my) * (v - mv) for y, v in pts) / var if var else 0.0
        if abs(b) > 0.02:
            b = 0.0
        a = mv - b * my
        # robust: drop points far from the fit, refit once
        res = [abs(v - (a + b * y)) for y, v in pts]
        lim = max(10, 3 * statistics.median(res))
        pts2 = [p for p, r in zip(pts, res) if r <= lim]
        if len(pts2) >= 3 and len(pts2) < len(pts):
            return fit(pts2)
        return lambda y: a + b * y

    left = fit([(l.y0, l.x0) for l in flush])
    # right edge: justified lines; ignore lines ending early
    xr = sorted(l.x1 for l in right)
    rbase = xr[len(xr) * 4 // 5]
    rpts = [(l.y0, l.x1) for l in right if l.x1 > rbase - 0.6 * em]
    rightf = fit(rpts) if rpts else (lambda y: rbase)
    return left, rightf, em


# ---------------------------------------------------------------- image checks

class PageImage:
    def __init__(self, path):
        from PIL import Image
        import numpy as np
        self.np = np
        im = Image.open(path).convert("L")
        self.a = np.asarray(im)
        self.h, self.w = self.a.shape

    def leading_dots(self, xs, xe, y0, y1, em):
        """Dots (small ink blobs on the baseline) at the start of a line, scanning from xs up to the first
        glyph that is not a dot (or xe). Returns the list of (x0, x1) of the dots, [] if fewer than 2."""
        np = self.np
        xs, xe = max(0, int(xs)), min(self.w, int(xe))
        y0, y1 = max(0, int(y0 - 0.1 * em)), min(self.h, int(y1 + 0.1 * em))
        if xe - xs < 0.3 * em:
            return []
        box = self.a[y0:y1, xs:xe] < 120
        cols = box.any(axis=0)
        d = np.diff(np.concatenate(([0], cols.astype(np.int8), [0])))
        st, en = np.where(d == 1)[0], np.where(d == -1)[0]
        # baseline: the lowest row with substantial ink in the line box
        rows = box.sum(axis=1)
        dots = []
        nxt = None
        for s, e in zip(st, en):
            seg = box[:, s:e]
            r = np.where(seg.any(axis=1))[0]
            h = r[-1] - r[0] + 1
            w = e - s
            if w <= 0.22 * em and h <= 0.22 * em and r[0] > 0.45 * box.shape[0]:
                if dots and (xs + s) - dots[-1][1] > 0.7 * em:
                    dots = []           # isolated specks, not a run of spaced dots
                dots.append((xs + s, xs + e))
            elif w < 3 or h < 3:
                continue    # specks
            else:
                nxt = xs + s
                break
        if len(dots) < 2:
            return []
        if nxt is not None and nxt - dots[-1][1] > 1.2 * em:
            return []
        return dots

    def slant(self, w):
        """Italic score of a word: how much better its ink lines up after a +14° shear than after a -14°
        one, relative to no shear (italics lean one way; the diagonals of v, w, A lean both ways)."""
        np = self.np
        box = self.a[max(0, w.y0):w.y1, max(0, w.x0):w.x1] < 128
        h = box.shape[0]
        if h < 10 or box.shape[1] < 10 or box.sum() < 30:
            return None
        ys, xs = np.nonzero(box)
        yc = ys - h * 0.6
        sc = []
        for tg in (-0.2493, 0.0, 0.2493):         # tan 14°
            sx = np.round(xs + yc * tg).astype(int)
            col = np.bincount(sx - sx.min()).astype(float)
            sc.append((col ** 2).sum())
        return 100 * (sc[2] - sc[0]) / sc[1]

    def rules(self, x0, x1, y0, y1, em):
        """Blank rules (long thin horizontal strokes) between x0 and x1 in the line box: list of (start, end)."""
        np = self.np
        if x1 - x0 < 0.9 * em:
            return []
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1 + 0.15 * em))
        box = self.a[y0:y1, x0:x1] < 120
        if box.size == 0:
            return []
        rows = box.mean(axis=1)
        out = []
        # a rule: some row mostly dark; strokes of letters never fill a row over a long span
        for r in np.where(rows > 0.25)[0]:
            row = box[r]
            # runs of dark pixels in this row
            d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
            st, en = np.where(d == 1)[0], np.where(d == -1)[0]
            for s, e in zip(st, en):
                if e - s > 1.2 * em:
                    # thin: the column above and below the run (± 0.15 em) mostly light
                    out.append((x0 + s, x0 + e))
        # merge overlapping runs found on several rows
        out.sort()
        merged = []
        for s, e in out:
            if merged and s <= merged[-1][1] + 5:
                merged[-1] = (merged[-1][0], max(merged[-1][1], e))
            else:
                merged.append((s, e))
        # check thinness: the dark band must be under ~0.12 em tall
        res = []
        for s, e in merged:
            seg = box[:, s - x0:e - x0]
            dark_rows = (seg.mean(axis=1) > 0.5).sum()
            if dark_rows <= max(3, 0.15 * em):
                res.append((s, e))
        return res


# ---------------------------------------------------------------- vocabulary / dehyphenation

WORD_CH = r"A-Za-zÀ-ÿ’'"


def build_vocab(pages, vocab_src):
    """Counts of word forms seen inside lines (not at a line-end break) in this volume and in Vol. 1."""
    cnt = collections.Counter()
    tok = re.compile(rf"[{WORD_CH}]+(?:-[{WORD_CH}]+)*")
    for p in pages:
        for l in p["lines"]:
            ws = l.words
            for k, w in enumerate(ws):
                if k == len(ws) - 1 and w.text.endswith("-"):
                    continue
                for t in tok.findall(w.text):
                    cnt[t.lower().replace("'", "’")] += 1
    if vocab_src:
        import merge_text
        for f in merge_text.spine_files(vocab_src):
            for t in tok.findall("\n".join(merge_text.extract(os.path.join(vocab_src, f)))):
                cnt[t.lower().replace("'", "’")] += 1
    return cnt


def load_dictionary():
    words = set()
    try:
        from hunspell_words import load_words
        words |= {w.lower() for w in load_words()}
    except Exception as e:  # dictionaries missing: rely on the book vocabulary
        print("warning: no Hunspell dictionaries:", e, file=sys.stderr)
    lex = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lexicon", "words.txt")
    if os.path.exists(lex):
        words |= {w.strip().lower() for w in open(lex, encoding="utf-8") if w.strip()}
    return words


MARK_RE = re.compile(r"\{/?i\}|\{\?|\?\}")


def dehyphen(a, b, vocab, dic, log, where):
    """a ends with '-', b is the next line's first word. Return the joined token.
    The decision ignores the inline markers ({i}, {?...?}); the raw strings are joined."""
    ca, cb = MARK_RE.sub("", a), MARK_RE.sub("", b)
    head = re.sub(rf"^.*?([{WORD_CH}]+(?:-[{WORD_CH}]+)*)-$", r"\1", ca)
    tailm = re.match(rf"^([{WORD_CH}]+)", cb)
    if not tailm or not re.search(rf"[{WORD_CH}]$", ca[:-1]):
        return a + b  # e.g. a dash
    tail = tailm.group(1)
    last = head.split("-")[-1]
    joined = (last + tail).lower()
    hyph = (last + "-" + tail).lower()
    cj, ch = vocab.get(joined, 0), vocab.get(hyph, 0)
    if tail[0].isupper() and last[0].isupper():
        keep = True            # Anglo-Saxon, New-England
        why = "capitals"
    elif ch > cj:
        keep, why = True, f"hyphenated {ch}× vs joined {cj}×"
    elif cj > ch:
        keep, why = False, f"joined {cj}× vs hyphenated {ch}×"
    elif joined in dic:
        keep, why = False, "joined form in dictionary"
    elif last.lower() in dic and tail.lower() in dic and len(last) > 1 and len(tail) > 1:
        keep, why = True, "two words, joined form unknown"
    else:
        keep, why = False, "unknown either way"
    if why not in ("joined form in dictionary",) and not why.startswith("joined") :
        log.append((where, f"{last}-|{tail}", ("keep hyphen" if keep else "join"), why))
    elif cj and ch:
        log.append((where, f"{last}-|{tail}", ("keep hyphen" if keep else "join"), why))
    return (a if keep else a[:-1]) + b


# ---------------------------------------------------------------- text clean-up

def clean_word(t):
    t = t.replace("‘‘", "“").replace("’’", "”").replace(",,", "„")
    t = t.replace("—", "—")
    return t


def fix_digits(t):
    """Old-style figures inside numbers: 'I8I.' -> '181.', '1o' -> '10' (only tokens holding a real digit)."""
    m = re.fullmatch(r"([(\[]?)([0-9IlOo]{2,})([.,;:)\]]*)", t)
    if m and re.search(r"\d", m.group(2)) and not m.group(2).isdigit():
        return m.group(1) + m.group(2).translate(str.maketrans("IlOo", "1100")) + m.group(3)
    return t


def normalize_spacing(s):
    """The book sets a space before ; : ! ? and OCR adds spaces around em dashes; Vol. 1 has neither."""
    s = re.sub(r"\s*—\s*", "—", s)
    s = re.sub(r"(?<=[A-Za-z0-9’”)\]}])\s+([;:!?])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s


def dots_for(width, em):
    n = max(3, round(width / (0.42 * em)))
    return " ".join(["."] * n)


def line_text(line, em, img, left, right, mark_doubts=True):
    """Words of a line with dot runs and blank rules restored; returns text."""
    ws = line.words
    # a speck read as a symbol far to the left of the line's text ('§ 10 Barnes St.'): drop it
    while len(ws) > 1 and len(ws[0].text) <= 2 and not re.search(r"[A-Za-z0-9“‘\"'(\[—]", ws[0].text) \
            and ws[1].x0 - ws[0].x1 > 2 * em:
        ws = ws[1:]
    if ws is not line.words:
        line.words = ws
        line.x0 = ws[0].x0
    out = []
    pending_dots = None
    lx = left(line.y0)
    rx = right(line.y0)
    lead = None
    if img is not None:
        dots = img.leading_dots(lx - 0.3 * em, min(line.x1, lx + 20 * em), line.y0, line.y1, em)
        if dots:
            end = dots[-1][1] + 0.12 * em
            rest = [w for w in ws if w.x0 >= end - 2 or (w.x1 > end + 0.3 * em and re.search(r"[A-Za-z]{2}", w.text) and (w.y1 - w.y0) > 0.4 * em)]
            if rest and len(rest) < len(ws) or not rest:
                lead = (dots[0][0], len(dots))
                ws = rest
            elif rest and rest[0].x0 > dots[0][0]:
                lead = (dots[0][0], len(dots))
    if not ws:
        line.first_x = lead[0] if lead else line.x0
        line.last_x = line.x1
        line.dots_only = True
        return ". . . . ."
    # blank rules: check the gaps, including before the first word and after the last
    gaps = []
    prev_end = lx
    for w in ws:
        gaps.append((prev_end, w.x0))
        prev_end = w.x1
    gaps.append((prev_end, rx + 0.2 * em))
    rules_in_gap = []
    for g0, g1 in gaps:
        if img is not None and g1 - g0 > 1.2 * em:
            rules_in_gap.append(img.rules(g0, g1, line.y0, line.y1, em))
        else:
            rules_in_gap.append([])
    first_x = ws[0].x0
    if rules_in_gap[0]:
        first_x = rules_in_gap[0][0][0]
    if lead:
        first_x = lead[0]
        rules_in_gap[0] = []
        out.append(" ".join(["."] * lead[1]))
    line.first_x = first_x
    last_x = ws[-1].x1
    if rules_in_gap[-1]:
        last_x = rules_in_gap[-1][-1][1]
    line.last_x = last_x
    def tiny_word(w):
        return (w.y1 - w.y0) < 0.33 * em and not re.search(r"[A-Za-z]{3}", w.text) or (w.y1 - w.y0) < 0.25 * em

    # a line made (almost) only of tiny glyphs is a row of dots (an omission)
    n_tiny = sum(1 for w in ws if tiny_word(w))
    line.dots_only = n_tiny >= max(1, 0.7 * len(ws)) and not rules_in_gap[0]
    if line.dots_only:
        return dots_for(ws[-1].x1 - ws[0].x0, em)

    def end_dots():
        nonlocal pending_dots
        s, e, txt = pending_dots
        if e - s < 0.5 * em:
            # a lone comma or period (e.g. after a blank rule), not a dot run
            p = re.sub(r"[^.,;:]", "", txt)[:1] or "."
            if out:
                out[-1] += p
            else:
                out.append(p)
        else:
            out.append(dots_for(e - s, em))
        pending_dots = None

    for k, w in enumerate(ws):
        if rules_in_gap[k] and pending_dots:
            end_dots()
        for _ in rules_in_gap[k]:
            out.append("{___}")
        if tiny_word(w):
            if pending_dots is None:
                pending_dots = [w.x0, w.x1, w.text]
            else:
                pending_dots[1] = w.x1
                pending_dots[2] += w.text
            continue
        if pending_dots:
            end_dots()
        t = fix_digits(clean_word(w.text))
        if TITLE_RE.match(line.text):
            # letter titles carry no inline marks (gen_epub upper-cases them into <h1>, <title> and the nav)
            out.append(t)
            continue
        if isinstance(w.slant, tuple) and w.slant[0] == "parts":
            # em-dash-joined word: wrap the italic parts (the OCR text may differ from the measured parts)
            subs = w.slant[1]
            pieces = re.split(r"(—+)", t)
            if len([x for x in pieces if x and not x.startswith("—")]) == len(subs):
                it = iter(subs)
                t = "".join(x if (not x or x.startswith("—")) else
                            (italic_wrap(x) if (lambda s: isinstance(s.slant, tuple) and s.slant[1])(next(it)) else x)
                            for x in pieces)
            if w.doubt and mark_doubts:
                t = "{?" + t + "?}"
        else:
            if w.doubt and mark_doubts:
                # engines disagree: highlighted in the proof-reading EPUB (a line-end hyphen stays outside;
                # the marker goes inside the italics so that italic neighbours still merge into one run)
                t = "{?" + t[:-1] + "?}-" if t.endswith("-") and len(t) > 1 else "{?" + t + "?}"
            if isinstance(w.slant, tuple) and w.slant[1]:
                t = italic_wrap(t)
        # a word like 'before.' followed by junk dots stays as read
        out.append(t)
    if pending_dots:
        end_dots()
    for _ in rules_in_gap[-1]:
        out.append("{___}")
    s = " ".join(out)
    s = re.sub(r"(?<=[A-Za-z!?;:,])(\s?\.){3,}", lambda m: " " + " ".join("." * len(re.findall(r"\.", m.group(0)))), s)
    return s



# ---------------------------------------------------------------- engine voting

def load_alt_words(engine_dir, name):
    """Words of another engine's reading of the same page image: list of Word (image coordinates)."""
    hocr = os.path.join(engine_dir, name + ".hocr")
    js = os.path.join(engine_dir, name + ".json")
    if os.path.exists(hocr):
        return [w for l in read_hocr(hocr) for w in l.words]
    if os.path.exists(js):
        import json
        d = json.load(open(js, encoding="utf-8"))["pages"][0]
        h, w = d["dimensions"]
        out = []
        for b in d["blocks"]:
            for l in b["lines"]:
                for x in l["words"]:
                    (x0, y0), (x1, y1) = x["geometry"]
                    out.append(Word(x["value"], int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h),
                                    int(round(x["confidence"] * 100))))
        return out
    return None


def vnorm(t):
    for a, b in (("‘‘", '"'), ("’’", '"'), ("''", '"'), ("„", '"'), ("“", '"'), ("”", '"'), ("‘", "'"), ("’", "'")):
        t = t.replace(a, b)
    return t


def match_word(w, buckets):
    """The other engine's word at the same place, or None (no word, or a different word split)."""
    cy = (w.y0 + w.y1) // 2
    cands = []
    for k in (cy // 60 - 1, cy // 60, cy // 60 + 1):
        for a in buckets.get(k, ()):
            ox = min(w.x1, a.x1) - max(w.x0, a.x0)
            oy = min(w.y1, a.y1) - max(w.y0, a.y0)
            if ox > 0 and oy > 0.3 * min(w.y1 - w.y0, a.y1 - a.y0):
                cands.append((a, ox))
    if not cands:
        return None
    # one word covering the same span: both overlaps cover most of each width
    good = [a for a, ox in cands if ox > 0.6 * (w.x1 - w.x0) and ox > 0.6 * (a.x1 - a.x0)]
    if len(good) == 1 and len(cands) == 1:
        return good[0]
    return None


def letters(t):
    return re.sub(r"[^A-Za-zÀ-ÿ]", "", t).lower()


def doctr_quirk(t):
    """Fold docTR's systematic confusions on these scans: em dash read as hyphen, old-style 1/0 read as
    I/O, italic h read as b, small caps read as capitals, straight quotes, dropped dashes and apostrophes."""
    t = vnorm(t).replace("—", "-").replace("-", "").replace("'", "").replace('"', "")
    t = re.sub(r"(?<=[0-9IO])[IO]|[IO](?=[0-9IO])|^[IO](?=st|nd|rd|th)", lambda m: "1" if m.group(0) == "I" else "0", t)
    return t.lower().replace("b", "h")


def vote_pages(pages, alt_dirs, vocab, dic, report):
    """Replace a main-engine word when both other engines agree on another reading; list disagreements."""
    fixed, doubtful = [], []
    n_words = 0
    for p in pages:
        if p["plate"]:
            continue
        alts = []
        for d in alt_dirs:
            ws = load_alt_words(d, p["name"])
            if ws is None:
                continue
            b = collections.defaultdict(list)
            for a in ws:
                b[((a.y0 + a.y1) // 2) // 60].append(a)
            alts.append(b)
        if len(alts) < 2:
            continue
        for li, line in enumerate(p["lines"]):
            for w in line.words:
                if (w.y1 - w.y0) < 25:     # dots
                    continue
                n_words += 1
                others = [match_word(w, b) for b in alts]
                if any(o is None for o in others):
                    continue
                o1, o2 = (vnorm(o.text) for o in others)
                n0 = vnorm(w.text)
                where = f"{p['name']} l.{li + 1}"
                if o1 == o2 and o1 != n0:
                    l0, l1 = letters(w.text), letters(o1)
                    known1 = not l1 or l1 in dic or l1 in vocab
                    known0 = not l0 or l0 in dic or vocab.get(l0, 0) > 2
                    if known1 or not known0:
                        fixed.append((where, w.text, others[0].text))
                        w.text = others[0].text
                        w.voted = True
                        continue
                if o1 == n0 + "—" and n0.endswith(":"):
                    # the main model drops the dash of ':—' (salutations); the other Tesseract model keeps it
                    fixed.append((where, w.text, others[0].text))
                    w.text = others[0].text
                    w.voted = True
                    continue
                if o1 != n0 or o2 != n0:
                    if letters(o1) == letters(n0) == letters(o2) and n0.lower() == o1.lower() == o2.lower():
                        continue
                    if o1 == n0 and doctr_quirk(n0) == doctr_quirk(o2):
                        continue     # both Tesseract models agree; docTR differs only by its usual confusions
                    if o2 == n0 and "—" not in o1.replace(n0, "", 1):
                        continue     # the main engine and docTR (independent) agree; docTR only drops dashes
                    w.doubt = (others[0].text, others[1].text)
                    doubtful.append((where, w.text, others[0].text, others[1].text))
    report.append("## Engine voting")
    report.append("")
    report.append(f"{n_words} words; {len(fixed)} replaced (the two other engines agree), "
                  f"{len(doubtful)} doubtful (engines disagree).")
    report.append("")
    report.append("| Where | Main | Now (both others) |")
    report.append("|---|---|---|")
    for wh, a, b in fixed:
        report.append(f"| {wh} | {a} | {b} |")
    report.append("")
    report.append("### Doubtful words")
    report.append("")
    report.append("| Where | Main | Engine 2 | Engine 3 |")
    report.append("|---|---|---|---|")
    for wh, a, b, c in doubtful:
        report.append(f"| {wh} | {a} | {b} | {c} |")
    report.append("")
    return fixed, doubtful

# ---------------------------------------------------------------- italics

ITALIC_SURE = 24      # slant score of a clearly italic word (roman words: about -16..+10)
ITALIC_WEAK = 12      # a short word next to an italic one


def mark_italics(lines, img):
    """Set w.slant and decide italics for the words of a page, in reading order. A word is italic if it
    scores ITALIC_SURE and is a 'reliable' word (4+ letters, no f: the roman f's hook and digits lean too);
    short words, f-words and numbers are italic only when next to a reliable italic word and above ITALIC_WEAK."""
    # words joined by em dashes ('complete—Zanoni') are measured part by part: each part gets a box
    # proportional to its number of characters
    seq = []
    for l in lines:
        for w in l.words:
            if (w.y1 - w.y0) < 25:
                continue
            parts = re.split(r"(—+)", w.text)
            if len(parts) == 1:
                seq.append(w)
                continue
            n = len(w.text)
            x = w.x0
            subs = []
            for part in parts:
                wd = (w.x1 - w.x0) * len(part) / n
                if part and not part.startswith("—"):
                    subs.append(Word(part, int(x), w.y0, int(x + wd), w.y1, w.conf))
                x += wd
            w.slant = ("parts", subs)
            seq.extend(subs)
    for w in seq:
        w.slant = img.slant(w)
    def reliable(w):
        core = re.sub(r"[^A-Za-z]", "", w.text)
        return len(core) >= 4 and "f" not in core
    ital = [False] * len(seq)
    for i, w in enumerate(seq):
        if w.slant is not None and w.slant >= ITALIC_SURE and reliable(w):
            ital[i] = True
    changed = True
    while changed:
        changed = False
        for i, w in enumerate(seq):
            if ital[i] or w.slant is None or w.slant < ITALIC_WEAK:
                continue
            if (i > 0 and ital[i - 1]) or (i + 1 < len(seq) and ital[i + 1]):
                ital[i] = changed = True
    for w, it in zip(seq, ital):
        w.slant = (w.slant, it)     # (score, italic?)
    return sum(ital)


def italic_wrap(t):
    """'{i}' + word + '{/i}', with leading/trailing punctuation outside the italics."""
    m = re.match(r"^([“‘\"'(\[]*)(.*?)([.,;:!?)\]”’\"']*)$", t)
    pre, core, post = m.group(1), m.group(2), m.group(3)
    if core.endswith("-"):
        core, post = core[:-1], "-" + post
    if not core:
        return t
    return f"{pre}{{i}}{core}{{/i}}{post}"


# ---------------------------------------------------------------- line classes

LABEL_RE = re.compile(r"^\(([a-zA-Z]|[0-9]{1,2}|[ivx]{1,4})\)$")
TITLE_RE = re.compile(r"^([0-9IlOoSs]{2,4})[.,:]?\s+T[O0]\s+(.*)$")


def classify(line, em, left, right, width):
    lx, rx = left(line.y0), right(line.y0)
    x0 = getattr(line, "first_x", line.x0)
    x1 = getattr(line, "last_x", line.x1)
    line.indent = (x0 - lx) / em
    line.rgap = (rx - x1) / em
    if line.size < 0.0:
        pass
    if line.indent < 0.45:
        return "flush"
    if line.indent < 1.7 and line.rgap < 0.6:
        return "para"
    if line.indent < 1.7:
        return "para_short"     # indented first line that also ends early: one-line paragraph
    if line.rgap < 0.6 and line.indent > 6:
        return "right"
    center = abs(line.indent - line.rgap) < 1.0
    return "center" if center else "indent"


# ---------------------------------------------------------------- main assembly

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hocr_dir")
    ap.add_argument("image_dir")
    ap.add_argument("out")
    ap.add_argument("--report")
    ap.add_argument("--first-letter", type=int, default=179)
    ap.add_argument("--vocab-src", help="unpacked EPUB of another volume (word list for de-hyphenation)")
    ap.add_argument("--no-images", action="store_true", help="skip the blank-rule search in the images")
    ap.add_argument("--pages", help="only these image names (comma list), for testing")
    ap.add_argument("--vote", help="other engines' output folders (comma list, hOCR or docTR JSON) for word voting")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.hocr_dir, "*.hocr")))
    if args.pages:
        keep = set(args.pages.split(","))
        files = [f for f in files if os.path.basename(f)[:-5] in keep]
    report = ["# Text rebuild report", ""]

    pages = []
    for f in files:
        name = os.path.basename(f)[:-5]
        lines = read_hocr(f)
        nwords = sum(len(l.words) for l in lines)
        img_path = None
        for ext in (".tif", ".tiff", ".png", ".jpg"):
            pth = os.path.join(args.image_dir, name + ext)
            if os.path.exists(pth):
                img_path = pth
                break
        width = 3000
        if img_path:
            from PIL import Image
            with Image.open(img_path) as im:
                width = im.size[0]
        lines, folio, fkind = strip_furniture(lines, width)
        pages.append({"name": name, "lines": lines, "folio": folio if fkind == "arabic" else None,
                      "roman": folio if fkind == "roman" else None,
                      "plate": nwords < 25, "img": img_path, "width": width})

    # front matter: everything before the first letter title
    first = None
    for i, p in enumerate(pages):
        if any(TITLE_RE.match(l.text) for l in p["lines"]):
            first = i
            break
    if first is None:
        if not args.pages:
            sys.exit("no letter title found")
        first = 0
    front = pages[:first]
    pages = pages[first:]
    report.append(f"Front matter skipped: {', '.join(p['name'] for p in front)} (Contents and Preface are in draft.txt).")
    report.append("")
    report.append("## Page numbers")
    report.append("")
    assign_pages(pages, report)

    vocab = build_vocab(pages, args.vocab_src)
    dic = load_dictionary()
    hyph_log = []
    doubtful = []
    if args.vote:
        _, doubtful = vote_pages(pages, args.vote.split(","), vocab, dic, report)

    n_italic = 0
    blocks = []          # list of (kind, payload) in reading order
    expected = args.first_letter
    title_issues = []
    flags = []

    cur = None           # current paragraph: dict(kind, parts:list[str])
    state = "body"       # in a letter: title -> heading -> salutation -> body -> signature

    def flush_par():
        nonlocal cur
        if cur:
            blocks.append(cur)
            cur = None

    pending_page = None

    def add_text(par, text, where):
        """Append a printed line to a paragraph, joining a line-end hyphen."""
        nonlocal pending_page
        if pending_page is not None:
            text = f"{{{{{pending_page}}}}}" + text
            pending_page = None
        if not par["parts"]:
            par["parts"].append(text)
            return
        prev = par["parts"][-1]
        if prev.endswith("-") and not prev.endswith("--") and text and not text.startswith("{{"):
            first_tok, _, rest = text.partition(" ")
            joined = dehyphen(prev.rsplit(" ", 1)[-1], first_tok, vocab, dic, hyph_log, where)
            par["parts"][-1] = (prev.rsplit(" ", 1)[0] + " " if " " in prev else "") + joined + (" " + rest if rest else "")
        elif prev.endswith("-") and text.startswith("{{"):
            # page break inside a hyphenated word: move the page marker before the word
            m = re.match(r"(\{\{[^}]+\}\})(\S*)(.*)", text)
            marker, tok, rest = m.group(1), m.group(2), m.group(3)
            head_words = prev.rsplit(" ", 1)
            joined = dehyphen(head_words[-1], tok, vocab, dic, hyph_log, where)
            par["parts"][-1] = (head_words[0] + " " if len(head_words) > 1 else "") + marker + joined + rest
        elif prev.endswith("—") or text.startswith("—"):
            par["parts"][-1] = prev + text
        else:
            par["parts"][-1] = prev + " " + text

    for p in pages:
        if p["plate"]:
            flush_par()
            blocks.append({"kind": "plate", "parts": [p["name"]]})
            continue
        lines = p["lines"]
        if not lines:
            continue
        left, right, em = page_margins(lines)
        img = None
        if p["img"] and not args.no_images:
            img = PageImage(p["img"])
            n_italic += mark_italics(lines, img)
        page_no = p.get("number")
        pending_page = page_no
        body_size = statistics.median([l.size for l in lines])
        steps = [b.y0 - a.y0 for a, b in zip(lines, lines[1:]) if b.y0 > a.y0]
        leading = statistics.median(steps) if steps else em * 1.2
        for li, line in enumerate(lines):
            where = f"{p['name']} p.{page_no} l.{li + 1}"
            line.gap_before = li > 0 and (line.y0 - lines[li - 1].y0) > 1.3 * leading
            text = line_text(line, em, img, left, right)
            kind = classify(line, em, left, right, p["width"])
            line.kind = kind
            if getattr(line, "dots_only", False):
                if state in ("heading", "salutation"):
                    state = "body"
                flush_par()
                blocks.append({"kind": "dots", "parts": [], "ind": line.indent})
                add_text(blocks[-1], ". . . . .", where)
                continue
            # footnote: small print in the last lines of a page
            if line.size < 0.8 * body_size and li >= len(lines) - 4 and kind in ("flush", "para", "para_short") and len(line.words) > 3:
                flush_par()
                cur = {"kind": "foot", "parts": []}
                add_text(cur, text, where)
                flags.append(f"{where}: small print at the page bottom, marked as a footnote: check")
                continue
            tm = TITLE_RE.match(text)
            if tm and kind in ("flush", "para", "para_short", "indent") and line.indent < 2.5 and text.upper() == text.replace("{___}", "").upper():
                flush_par()
                num_txt = fix_digits(tm.group(1))
                try:
                    num = int(num_txt)
                except ValueError:
                    num = None
                if num != expected:
                    title_issues.append(f"{where}: title number read as '{tm.group(1)}', expected {expected}")
                blocks.append({"kind": "title", "parts": [f"{expected}. TO {tm.group(2)}"], "page": page_no,
                               "pending": pending_page})
                if pending_page is not None:
                    blocks[-1]["parts"][0] = f"{{{{{pending_page}}}}}" + blocks[-1]["parts"][0]
                    pending_page = None
                expected += 1
                state = "heading"
                continue
            if state == "heading":
                if kind in ("right", "indent", "center") and line.indent > 2.0:
                    blocks.append({"kind": "heading", "parts": [], })
                    add_text(blocks[-1], text, where)
                    continue
                state = "salutation"
            if state == "salutation":
                if kind == "flush":
                    if not cur or cur["kind"] != "salutation":
                        flush_par()
                        cur = {"kind": "salutation", "parts": []}
                        add_text(cur, text, where)
                    else:
                        add_text(cur, text, where)
                    if re.search(r"[:,]\s*[—-]*$|—$", text) or line.rgap > 2:
                        flush_par()
                        state = "body"
                    continue
                flush_par()
                state = "body"
            # body / signature
            hang_at = (line.words[1].x0 - left(line.y0)) / em if len(line.words) > 1 else None
            label = bool(LABEL_RE.match(line.words[0].text)) and hang_at is not None and hang_at > 1.2
            if kind in ("para", "para_short") or (kind == "flush" and label):
                flush_par()
                cur = {"kind": "hang" if label else ("par" if kind != "flush" else "nopar"),
                       "parts": [], "hang_at": hang_at, "ind": hang_at}
                add_text(cur, text, where)
                state = "body"
            elif kind == "flush":
                if cur and cur["kind"] in ("par", "nopar", "foot") and not cur.get("closed"):
                    add_text(cur, text, where)
                    cur["hang_at"] = None
                else:
                    flush_par()
                    cur = {"kind": "nopar", "parts": [], "hang_at": hang_at}
                    add_text(cur, text, where)
                    if blocks and blocks[-1]["kind"] == "sig":
                        flags.append(f"{where}: flush-left text after a signature line")
            elif kind == "indent" and cur and cur["kind"] in ("par", "nopar", "hang") \
                    and (not cur.get("closed") or cur["kind"] == "hang") \
                    and cur.get("hang_at") and abs(line.indent - cur["hang_at"]) < 0.5:
                # hanging indent: a label at the margin, the item's text and its continuation lines aligned
                cur["kind"] = "hang"
                cur["ind"] = cur["hang_at"]
                add_text(cur, text, where)
                if line.rgap > 1.5:
                    cur["closed"] = True
            elif kind == "right" or (kind in ("indent", "center") and line.rgap < 3 and line.indent > 3):
                # right-aligned: signature (if near the end of a letter) or an indented closing line
                flush_par()
                b = {"kind": "sig", "parts": [], "ind": line.indent, "rgap": max(0.0, line.rgap), "gap": line.gap_before}
                add_text(b, text, where)
                blocks.append(b)
            else:
                flush_par()
                if line.gap_before and blocks and blocks[-1]["kind"] == "indent":
                    blocks.append({"kind": "stanza", "parts": []})
                b = {"kind": "indent", "parts": [], "ind": line.indent, "rgap": line.rgap, "gap": line.gap_before}
                add_text(b, text, where)
                blocks.append(b)
            # a paragraph line that ends early closes the paragraph
            if cur and kind in ("flush", "para", "para_short") and line.rgap > 1.5:
                cur["closed"] = True
        # page end
    flush_par()

    # ------------------------------------------------------------ signatures
    # indented lines after the last paragraph of a letter are its signature (closing formula, name)
    bounds = [i for i, b in enumerate(blocks) if b["kind"] == "title"] + [len(blocks)]
    for s, e in zip(bounds, bounds[1:]):
        tail = []
        for i in range(e - 1, s, -1):
            k = blocks[i]["kind"]
            if k in ("plate", "foot"):
                continue
            if k in ("indent", "sig"):
                tail.append(i)
                if blocks[i].get("gap"):
                    break       # the signature starts after a vertical gap; anything above it is verse
            else:
                break
        if 0 < len(tail) <= 8:
            for i in tail:
                blocks[i]["kind"] = "sig"
        elif len(tail) > 8:
            flags.append(f"letter {blocks[s]['parts'][0][:40]}: {len(tail)} indented lines at the end (verse?), not made a signature")

    # ------------------------------------------------------------ output
    out = []
    prev_kind = None
    for b in blocks:
        k = b["kind"]
        txt = normalize_spacing(" ".join(b["parts"]).strip())
        same_group = (k == prev_kind and k in ("heading", "sig", "indent")) or \
            (k == "stanza" and prev_kind == "indent") or (k == "indent" and prev_kind == "stanza")
        if out and not same_group:
            out.append("")
        if k == "plate":
            out.append(f"%% plate {txt}")
        elif k == "title":
            out.append(f"## {txt}")
        elif k == "heading":
            out.append(f">> {txt}")
        elif k == "salutation":
            out.append(f":: {txt}")
        elif k == "par":
            out.append(txt)
        elif k == "dots":
            out.append(txt)
        elif k == "nopar":
            out.append(f"|  {txt}")
        elif k == "foot":
            out.append(f"^^ {txt}")
        elif k == "sig":
            out.append(f"<< {b['ind']:.1f}/{b['rgap']:.1f} | {txt}")
        elif k == "hang":
            out.append(f"~h {b['ind']:.1f} | {txt}")
        elif k == "stanza":
            out.append("~~")
        elif k == "indent":
            out.append(f"~~ {b['ind']:.1f} | {txt}")
        prev_kind = k
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")

    report.append("## Letters")
    report.append("")
    report.append(f"{expected - args.first_letter} letter titles found ({args.first_letter}–{expected - 1}).")
    if title_issues:
        report.append("")
        report += [f"- {t}" for t in title_issues]
    report.append("")
    report.append("## Flags")
    report.append("")
    report += [f"- {f}" for f in flags] or ["(none)"]
    report.append("")
    report.append("## Hyphens at line ends (decided without a clear majority in the vocabulary)")
    report.append("")
    report.append("| Where | Break | Decision | Why |")
    report.append("|---|---|---|---|")
    for w, br, d, why in hyph_log:
        report.append(f"| {w} | {br} | {d} | {why} |")
    nr = sum(t.count("{___}") for t in out)
    report.insert(2, f"Blank rules found: {nr}. Output: {args.out}")
    report.insert(3, "")
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(report) + "\n")
    print(f"{n_italic} italic words")
    print(f"{len(pages)} pages, {expected - args.first_letter} letters, {len(hyph_log)} hyphen notes, "
          f"{len(flags)} flags, {nr} blank rules -> {args.out}")


if __name__ == "__main__":
    main()
