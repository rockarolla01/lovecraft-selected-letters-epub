#!/usr/bin/env python3
"""Lexicon check (suspect detection, layer 1): words of the book text that no dictionary knows.

Usage:
    python pipeline/lexicon_check.py <epub_src> [--report unknown.md] [--errata] [--known-from <other_src>]...
                                     [--dict <hunspell-base>]... [--words lexicon/words.txt]

Known words: the English Hunspell dictionaries (default: en-GB + en-US shipped with Calibre, read by
pipeline/hunspell_words.py), lexicon/words.txt, and the words of any --known-from book (e.g. Vol. 1's
proof-read text when checking Vol. 2). Also accepted: numbers and ordinals (1st, 22d), roman numerals,
possessives ('s, s'), and Lovecraft's 18th-century elisions (chang'd -> changed, tho' -> though).
Greek and other non-Latin words are skipped.

--report writes every unknown word with its count, the letters it occurs in, and a short context; words
in italics are marked (foreign phrases and titles are italic, but so are some misprints).

--errata measures recall on the volume's own errata pages: for every entry, are the misprinted words
(in <b>) unknown? Entries whose bold words are all real words ("is" for "in") can't be found by a
lexicon; they are counted separately as the job of later layers.
"""
import argparse
import collections
import html
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hunspell_words import DEFAULT_DICTS, load_words  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

APOS = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})
WORD = re.compile(r"[A-Za-zÀ-ɏ](?:[A-Za-zÀ-ɏ']*[A-Za-zÀ-ɏ])?'?")
SKIP_FILES = {"nav.xhtml", "ErrataCorrected.xhtml", "ErrataUncorrected.xhtml"}
ROMAN = re.compile(r"(?i)^m{0,4}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$")
ELISIONS = {"tho'": "though", "thro'": "through", "o'": "of", "'tis": "it is", "'twas": "it was",
            "'twill": "it will", "'twere": "it were", "e'en": "even", "e'er": "ever", "ne'er": "never",
            "o'er": "over", "'em": "them", "an'": "and", "'s": ""}


def book_files(src):
    text_dir = os.path.join(src, "OEBPS", "Text")
    order_file = os.path.join(os.path.dirname(os.path.abspath(src)), "epub_files.txt")
    if os.path.exists(order_file):
        names = [os.path.basename(l.strip()) for l in open(order_file, encoding="utf-8")
                 if l.strip().endswith(".xhtml") and "/Text/" in l.replace("\\", "/")]
    else:
        names = sorted(os.listdir(text_dir))
    return [(n, os.path.join(text_dir, n)) for n in names
            if n.endswith(".xhtml") and n not in SKIP_FILES and os.path.exists(os.path.join(text_dir, n))]


def file_label(raw, name):
    m = re.search(r"<title>(.*?)</title>", raw, re.S)
    title = html.unescape(m.group(1)).strip() if m else name
    m = re.match(r"(\d+)\.", title)
    return f"L{m.group(1)}" if m else title.title()


def tokens(raw):
    """(word, italic, context) for every word of an XHTML file's body."""
    body = raw.split("<body", 1)[-1]
    body = re.sub(r"<(title|style|script)\b.*?</\1>", " ", body, flags=re.S)
    # mark italics with control characters, then drop the other tags
    body = re.sub(r"<(i|em)\b[^>]*>", "\x01", body)
    body = re.sub(r"</(i|em)>", "\x02", body)
    body = re.sub(r"<br\s*/?>|</(p|div|h\d|li|td)>", " ", body)
    text = html.unescape(re.sub(r"<[^>]+>", "", body)).translate(APOS)
    italic, out = False, []
    pos = 0
    for m in re.finditer(r"[\x01\x02]|" + WORD.pattern, text):
        t = m.group(0)
        if t == "\x01":
            italic = True
            continue
        if t == "\x02":
            italic = False
            continue
        ctx = re.sub(r"[\x01\x02]", "", text[max(0, m.start() - 40):m.end() + 40]).replace("\n", " ")
        out.append((t, italic, re.sub(r"\s+", " ", ctx).strip()))
        pos = m.end()
    return out


class Lexicon:
    def __init__(self, dicts, whitelist, known_from):
        self.words = load_words(dicts)
        self.extra = set()
        if whitelist and os.path.exists(whitelist):
            for line in open(whitelist, encoding="utf-8"):
                w = line.strip().split("/")[0]
                if w and not w.isdigit():
                    self.extra.add(w.translate(APOS))
        for src in known_from:
            for _, path in book_files(src):
                for w, _, _ in tokens(open(path, encoding="utf-8").read()):
                    self.extra.add(w)

    def _plain(self, w):
        return (w in self.words or w in self.extra
                or (w[:1].isupper() and (w.lower() in self.words or w.lower() in self.extra))
                or (w.isupper() and (w.capitalize() in self.words or w.capitalize() in self.extra)))

    def known(self, w):
        w = w.translate(APOS)
        lw = w.lower()
        if self._plain(w) or ROMAN.match(w) or lw in ELISIONS:
            return True
        core = w.strip("'")
        if core != w and (self._plain(core) or core.lower() in ELISIONS):
            return True
        for suf in ("'s", "s'", "'"):            # possessives
            base = w[:-len(suf)]
            if suf == "'s" and base.endswith("s") and base.islower():
                continue                          # "evenings's": a plural takes a bare apostrophe
            if w.endswith(suf) and len(w) > len(suf) + 1 and self._plain(base + ("s" if suf == "s'" else "")):
                return True
        if lw.endswith("'d") and len(w) > 3:      # chang'd, oblig'd, rov'd, stopp'd, cry'd
            stem = w[:-2]
            if any(self._plain(c) for c in (stem + "ed", stem + "d", stem[:-1] + "ied" if stem.endswith("y") else "")):
                return True
            if len(stem) > 2 and stem[-1] == stem[-2] and self._plain(stem + "ed"):
                return True
        if lw.endswith("'st") and self._plain(w[:-3]):  # know'st
            return True
        if "-" in w:
            return all(self.known(p) for p in w.split("-") if p)
        return self.archaic(w) is not None

    def archaic(self, w):
        """The modern form an 18th-century spelling stands for, if it is known: publick -> public,
        exprest -> expressed, announceth -> announces, couldst -> could, coöperation -> cooperation."""
        lw = w.lower()
        cands = []
        nod = unicodedata.normalize("NFD", w)
        if any(unicodedata.combining(c) for c in nod):          # diaeresis, accents
            cands.append("".join(c for c in nod if not unicodedata.combining(c)))
        for end, repl in (("icks", "ics"), ("ick", "ic"), ("ical", "ic")):
            if lw.endswith(end) and len(w) > len(end) + 2:
                cands.append(w[: -len(end)] + repl)
        if lw.endswith("t") and len(w) > 3 and not lw.endswith("st") or lw.endswith(("st", "sht", "cht", "kt", "pt", "xt")):
            b = w[:-1]                                           # exprest, drest, stept, finisht, markt
            cands += [b + "ed", b + b[-1] + "ed", b + "sed", b + "d"]
        if lw.endswith("in'") and len(w) > 4:                     # beginnin', dyin' (dialect)
            cands.append(w[:-1] + "g")
        if "'" in w.strip("'"):                                  # mem'ry, reg'lar, heav'n, bow'r: a dropped vowel
            k = w.index("'", 1)
            cands += [w[:k] + v + w[k + 1:] for v in "aeiou"]
        if lw.endswith("eth") and len(w) > 5:                    # announceth, disturbeth, closeth
            b = w[:-3]
            cands += [b, b + "e", b + "s", b + "es"]
        if lw.endswith(("est", "st")) and len(w) > 4:            # sayest, couldst, hast
            b = w[:-3] if lw.endswith("est") else w[:-2]
            cands += [b, b + "e"]
        for c in cands:
            if c and c != w and self._plain(c):
                return c
        return None

    def suggest(self, w):
        """Known words one edit away (delete, transpose, replace, insert), best first."""
        lw = w.lower()
        letters = "abcdefghijklmnopqrstuvwxyz'"
        splits = [(lw[:i], lw[i:]) for i in range(len(lw) + 1)]
        edits = ([a + b[1:] for a, b in splits if b]
                 + [a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1]
                 + [a + c + b[1:] for a, b in splits if b for c in letters]
                 + [a + c + b for a, b in splits for c in letters])
        out = []
        for e in edits:
            if e != lw and e not in out and (e in self.words or e in self.extra):
                out.append(e)
        return out


def check_text(src, lex):
    found = collections.OrderedDict()  # word -> {count, labels, italic, ctx}
    for name, path in book_files(src):
        raw = open(path, encoding="utf-8").read()
        label = file_label(raw, name)
        for w, italic, ctx in tokens(raw):
            for part in ([w] if "-" not in w else [p for p in w.split("-") if p]):
                if lex.known(part):
                    continue
                d = found.setdefault(part, {"count": 0, "labels": [], "italic": 0, "ctx": ctx})
                d["count"] += 1
                d["italic"] += italic
                if label not in d["labels"]:
                    d["labels"].append(label)
    return found


def errata_entries(src):
    text_dir = os.path.join(src, "OEBPS", "Text")
    for fname in ("ErrataCorrected.xhtml", "ErrataUncorrected.xhtml"):
        path = os.path.join(text_dir, fname)
        if not os.path.exists(path):
            continue
        raw = open(path, encoding="utf-8").read()
        for g in re.finditer(r'<p class="errataHeader">(.*?)</p>(.*?)</div>\s*(?=<div class="errataGroup">|</div>|</body>)', raw, re.S):
            header = html.unescape(re.sub(r"<[^>]+>", "", g.group(1))).strip()
            for li in re.findall(r"<li>(.*?)</li>", g.group(2), re.S):
                left = li.split("⇒")[0]
                left = re.sub(r'<span class="errataPage">.*?</span>', "", left, flags=re.S)
                bold = [html.unescape(re.sub(r"<[^>]+>", "", b)) for b in re.findall(r"<b>(.*?)</b>", left, re.S)]
                quote = html.unescape(re.sub(r"<[^>]+>", "", left)).strip()
                yield fname.replace(".xhtml", ""), header, quote, bold


def errata_recall(src, lex):
    rows = []
    for lst, header, quote, bold in errata_entries(src):
        if header == "Throughout the book" or not bold:
            continue
        words = [w for b in bold for w in WORD.findall(b.translate(APOS))]
        if not words:
            continue   # punctuation-only misprints
        greek = any(re.search(r"[Ͱ-Ͽἀ-῿Ѐ-ӿ]", b) for b in bold)
        unknown = [w for w in words if not lex.known(w)]
        rows.append((lst, header, quote, " ".join(bold), unknown, greek))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("epub_src")
    ap.add_argument("--report", help="write the unknown words to this Markdown file")
    ap.add_argument("--errata", action="store_true", help="measure recall on the book's own errata pages")
    ap.add_argument("--known-from", action="append", default=[], help="another book's src/ whose words count as known")
    ap.add_argument("--dict", action="append", help=f"Hunspell base path (default: {', '.join(DEFAULT_DICTS)})")
    ap.add_argument("--words", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lexicon", "words.txt"))
    args = ap.parse_args()

    lex = Lexicon(args.dict, args.words, args.known_from)
    print(f"lexicon: {len(lex.words)} dictionary forms + {len(lex.extra)} whitelist/known words")

    found = check_text(args.epub_src, lex)
    total = sum(d["count"] for d in found.values())
    print(f"unknown in the text: {len(found)} distinct words, {total} occurrences "
          f"({sum(1 for d in found.values() if d['count'] == 1)} occurring once)")
    if args.report:
        groups = {"A": [], "B": [], "C": [], "D": []}
        for w, d in found.items():
            sug = lex.suggest(w) if len(w) > 3 else []
            d["sug"] = sug
            italic = d["italic"] == d["count"]
            if w[:1].isupper():
                groups["D"].append(w)      # names, places, titles, Latin in capitals
            elif italic:
                groups["C"].append(w)      # foreign phrases, titles
            elif sug:
                groups["A"].append(w)      # one edit from a known word
            else:
                groups["B"].append(w)
        titles = {
            "A": "Lower case, one edit from a known word (likeliest misprints)",
            "B": "Lower case, no close known word (dialect, coinages, Latin, or misprints)",
            "C": "In italics (foreign words and titles; misprints are possible here too)",
            "D": "Capitalised or in capitals (names, places, titles, Latin inscriptions)",
        }
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# Lexicon check: {len(found)} unknown words ({total} occurrences)\n\n"
                    "Within each group: rare words first (one-off forms are the likeliest misprints), then alphabetically. "
                    "Suggestions are known words one edit away; they are hints, not corrections.\n")
            for g in "ABCD":
                f.write(f"\n## {g}. {titles[g]} ({len(groups[g])})\n\n| Word | Count | Where | Suggestion | Context |\n"
                        "|---|---|---|---|---|\n")
                for w in sorted(groups[g], key=lambda x: (found[x]["count"], x.lower())):
                    d = found[w]
                    where = ", ".join(d["labels"][:6]) + (" …" if len(d["labels"]) > 6 else "")
                    sug = ", ".join(d["sug"][:4])
                    ctx = d["ctx"].replace("|", "\\|")
                    f.write(f"| {w} | {d['count']} | {where} | {sug} | {ctx} |\n")
        print(f"report: {args.report} (" + ", ".join(f"{g}: {len(groups[g])}" for g in "ABCD") + ")")

    if args.errata:
        rows = errata_recall(args.epub_src, lex)
        latin = [r for r in rows if not r[5]]
        hit = [r for r in latin if r[4]]
        real = [r for r in latin if not r[4]]
        print(f"\nerrata recall: {len(hit)}/{len(latin)} entries flagged ({100 * len(hit) / max(1, len(latin)):.0f} %)"
              f"; {len(rows) - len(latin)} Greek/Cyrillic entries skipped")
        print(f"not flagged (real words or known forms: for later layers): {len(real)}")
        for lst, header, quote, bold, _, _ in real:
            print(f"  [{lst[6:]}] {header}: {bold!r}  in  {quote[:70]!r}")


if __name__ == "__main__":
    main()
