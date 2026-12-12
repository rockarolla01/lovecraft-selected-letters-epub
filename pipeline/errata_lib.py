"""Shared code for errata-driven editions (check_errata.py, make_edition.py).

* XText: the plain text of one XHTML file, with a map from every text character back to its
  place in the source, so a correction found in the text can be reverted in the source without
  touching the markup.
* entry_phrases(): the corrected and the printed phrase of an ErrataCorrected entry.
* Overrides: lovecraft-selected-letters-<N>/errata_overrides.toml, for entries whose revert can't
  be derived from their own text (see docs/editions.md).

Text normalisation is the one check_errata.py uses: entities unescaped, curly quotes and no-break
spaces compared as straight quotes and spaces, runs of white space and block-tag boundaries as one
space. Matching is on whole words.
"""
import difflib
import html
import os
import re
import tomllib

QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', " ": " "})
BLOCK_TAG = re.compile(r"</?(p|h\d|li|div|br|td|tr|aside|blockquote|figcaption|title)\b")
ANCHOR = re.compile(r'<a id="page([0-9ivxlc]+)"')
UNIT = re.compile(r"&[#\w]+;|.", re.S)
ARROW = "⇒"
OVERRIDES = "errata_overrides.toml"


def collapse(s):
    """White space runs -> one space, trimmed (keeps curly quotes: the display form)."""
    return re.sub(r"\s+", " ", s.replace(" ", " ")).strip()


def norm(s):
    return collapse(s).translate(QUOTES)


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s))


class XText:
    """Plain text of an XHTML <body> (or the whole file, for nav/ncx-like files without one).

    text[i] came from raw[src[i][0]:src[i][1]]; src[i][2] is the index of the text token it is in,
    or -1 for a space made from a tag or from collapsed white space spanning several tokens.
    page[i] is the page anchor in force at text[i]."""

    def __init__(self, raw, page=None):
        """page: the page in force at the start of the file (the last anchor of the previous file)."""
        self.raw = raw
        start = raw.find("<body")
        start = 0 if start < 0 else start
        chars, src, pages = [], [], []
        cur_page, space = page, True
        pos, tok_i = start, 0
        for tok in re.split(r"(<[^>]+>)", raw[start:]):
            tok_i += 1
            if tok.startswith("<"):
                a = ANCHOR.match(tok)
                if a:
                    cur_page = a.group(1)
                elif BLOCK_TAG.match(tok) and not space:
                    chars.append(" "); src.append((pos, pos, -1)); pages.append(cur_page)
                    space = True
                pos += len(tok)
                continue
            for u in UNIT.finditer(tok):
                ch = html.unescape(u.group(0)) if u.group(0).startswith("&") else u.group(0)
                a, b = pos + u.start(), pos + u.end()
                if ch.isspace() or ch == " ":
                    if not space:
                        chars.append(" "); src.append((a, b, tok_i)); pages.append(cur_page)
                        space = True
                    continue
                for c in ch:
                    chars.append(c.translate(QUOTES)); src.append((a, b, tok_i)); pages.append(cur_page)
                space = False
            pos += len(tok)
        self.text, self.src, self.page = "".join(chars), src, pages
        self.last_page = cur_page

    def find(self, needle, any_case_first=False):
        """Start/end offsets (in self.text) of whole-word matches of a normalised needle."""
        if not needle:
            return []
        body = re.escape(needle)
        if any_case_first and needle[0].isalpha():
            body = f"[{needle[0].lower()}{needle[0].upper()}]" + re.escape(needle[1:])
        pre = r"(?<![\w])" if needle[0].isalnum() else ""
        post = r"(?![\w])" if needle[-1].isalnum() else ""
        return [(m.start(), m.end()) for m in re.finditer(pre + body + post, self.text)]

    def pages_of(self, a, b):
        return {self.page[a], self.page[max(a, b - 1)]}


def first_anchor_file(xtexts):
    """page -> name of the file holding its anchor (for 'letter starts partway down the page')."""
    out = {}
    for name, x in xtexts.items():
        for p in ANCHOR.findall(x.raw):
            out.setdefault(p, name)
    return out


def _replacement_display(right_html):
    """The replacement after the arrow, display form (curly quotes kept): '' for a note-only entry."""
    if right_html.strip().startswith("<i>"):
        return ""
    rep = re.sub(r"\(\s*<i>.*", "", right_html, flags=re.S)
    rep = re.sub(r"<p>.*", "", rep, flags=re.S)
    return collapse(strip_tags(rep))


def entry_phrases(left_html, right_html):
    """-> (corrected, printed) display-form phrases, or None when they can't be derived
    (note-only entry, no bold, or the number of fixes differs from the number of bold words).
    Several fixes are separated by '; ' after the arrow, one per bold word, in order."""
    parts = re.split(r"(</?b>)", left_html)
    segs, bold = [], False
    for p in parts:
        if p == "<b>":
            bold = True
        elif p == "</b>":
            bold = False
        elif p:
            segs.append((strip_tags(p), bold))
    bolds = [t for t, b in segs if b]
    rep = _replacement_display(right_html)
    if not bolds or not rep:
        return None
    reps = [r.strip() for r in rep.split(";")]
    before = collapse("".join(t for t, _ in segs[:[b for _, b in segs].index(True)]))
    if len(reps) == 1 and before and reps[0].startswith(before) and len(reps[0]) > len(before):
        corrected = reps[0]                 # the whole corrected phrase after the arrow ("N. Y. N. H. & H.")
        printed = collapse("".join(t for t, _ in segs).replace(" / ", " "))
        return collapse(corrected), printed
    if len(reps) != len(bolds):
        return None
    it = iter(reps)
    corrected = collapse("".join(next(it) if b else t for t, b in segs).replace(" / ", " "))
    printed = collapse("".join(t for t, _ in segs).replace(" / ", " "))
    return corrected, printed


def _word_ops(a, b):
    """Differences between two strings, word by word: [(a1, a2, b1, b2)] character ranges."""
    tok = re.compile(r"\w+|\s+|[^\w\s]")
    ta, tb = list(tok.finditer(a)), list(tok.finditer(b))
    sm = difflib.SequenceMatcher(None, [m.group(0) for m in ta], [m.group(0) for m in tb], autojunk=False)
    ops = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        a1 = ta[i1].start() if i1 < len(ta) else len(a)
        a2 = ta[i2 - 1].end() if i2 > i1 else a1
        b1 = tb[j1].start() if j1 < len(tb) else len(b)
        b2 = tb[j2 - 1].end() if j2 > j1 else b1
        ops.append((a1, a2, b1, b2))
    return ops


def escape_text(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def revert_edits(x, start, end, corrected, printed):
    """Raw-source edits [(raw_a, raw_b, new_raw)] turning the match text[start:end] (the corrected
    phrase) into the printed phrase. Only the differing words are replaced, each inside one text
    token, so the markup around them stays. Raises ValueError otherwise."""
    corrected, printed = collapse(corrected), collapse(printed)
    found = x.text[start:end]
    cn, pn = norm(corrected), norm(printed)
    if found != cn and found[1:] == cn[1:]:             # first letter's case differs (any_case_first)
        if pn[:1].lower() == cn[:1].lower():
            printed = found[0] + printed[1:]
            pn = norm(printed)
        cn = found
    edits = []
    for c1, c2, p1, p2 in _word_ops(cn, pn):
        new = escape_text(printed[p1:p2])
        if c2 > c1:
            toks = {x.src[k][2] for k in range(start + c1, start + c2)}
            if -1 in toks or len(toks) != 1:
                raise ValueError("the change crosses markup")
            edits.append((x.src[start + c1][0], x.src[start + c2 - 1][1], new))
            continue
        k = start + c1                                  # insertion before text[k]
        if k < start + len(cn) and x.src[k][2] != -1 and (k == start or x.src[k - 1][2] == x.src[k][2]):
            edits.append((x.src[k][0], x.src[k][0], new))
        elif k > 0 and x.src[k - 1][2] != -1:
            edits.append((x.src[k - 1][1], x.src[k - 1][1], new))
        else:
            raise ValueError("the insertion point is at markup")
    return edits


def apply_edits(raw, edits):
    """Apply non-overlapping (a, b, new) edits to raw."""
    out, last = [], 0
    for a, b, new in sorted(edits):
        if a < last:
            raise ValueError("overlapping edits")
        out += [raw[last:a], new]
        last = b
    return "".join(out + [raw[last:]])


def load_overrides(volume_dir):
    path = os.path.join(volume_dir, OVERRIDES)
    if not os.path.exists(path):
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def override_edits(entry_id, rec, xtexts, raws):
    """Edits for one override record -> {file: [(a, b, new)]} and a list of problems.

    Record forms (all in display text, curly quotes as in the book):
      places = [{file, corrected, printed}]  corrected occurs exactly once in file (whole words);
                                             printed is a string, or a list with one printed form per
                                             occurrence of corrected in file, in reading order;
                                             optional pages = [...] (one per occurrence) cross-checks
      replace = [[corrected, printed], ...]  raw replacement in every file of the book except the
        expected = N                         errata pages (text, attributes, nav, ncx), N places in all
    """
    edits, problems = {}, []
    for pl in rec.get("places", []):
        name = pl["file"]
        if name not in xtexts:
            problems.append(f"{entry_id}: no file {name}")
            continue
        x = xtexts[name]
        corrected = pl["corrected"]
        hits = x.find(norm(corrected))
        printed = pl["printed"]
        forms = printed if isinstance(printed, list) else [printed]
        if len(hits) != len(forms):
            problems.append(f"{entry_id}: {name}: {corrected!r} occurs {len(hits)} times, "
                            f"{len(forms)} printed form(s) given")
            continue
        pages = pl.get("pages")
        if pages is not None:
            got = [x.page[a] for a, _ in hits]
            if [str(p) for p in pages] != got:
                problems.append(f"{entry_id}: {name}: pages {got}, override says {pages}")
        for (a, b), form in zip(hits, forms):
            if norm(form) == norm(corrected):
                continue
            try:
                edits.setdefault(name, []).extend(revert_edits(x, a, b, corrected, form))
            except ValueError as e:
                problems.append(f"{entry_id}: {name}: {corrected!r}: {e}")
    if "replace" in rec:
        total = 0
        for name, raw in raws.items():
            for corrected, printed in rec["replace"]:
                for m in re.finditer(re.escape(corrected), raw):
                    edits.setdefault(name, []).append((m.start(), m.end(), printed))
                    total += 1
        if total != rec.get("expected"):
            problems.append(f"{entry_id}: {total} places to replace, expected {rec.get('expected')}")
    return edits, problems
