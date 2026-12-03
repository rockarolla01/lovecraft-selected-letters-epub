#!/usr/bin/env python3
"""Score OCR output against the proof-read EPUB text, page by page (for volumes that have an EPUB).

Run it with the OCR venv (needs rapidfuzz):
    .venv-ocr/Scripts/python -I pipeline/compare_ocr.py <epub_src> <ocr_dir> [--pages pages.tsv] [--report out.md]

<ocr_dir> holds one folder per engine (as written by ocr_pages.py) with a <page>.txt per page image.
The EPUB text is cut into printed pages at the <a id="pageN"></a> anchors. Each OCR page is matched to the
EPUB page whose words it shares most (or taken from --pages, a TSV of `image<TAB>page`, e.g. `p035_1L	34`).

Before comparing, the OCR text loses its running head (a top line with "SELECTED LETTERS" or just a page
number) and line-end hyphens are joined ("ex-" + "perience"). Both sides are NFKC-normalised, quotes and
dashes unified, and lower-cased. Two measures per page:
    WER   word error rate on words with punctuation removed: the letter errors that matter for proof-reading
    CER   character error rate on the same text
Punctuation-only differences are counted separately (punct). With --report, every word-level difference
per page and engine is written out as `ocr -> epub`, so error types can be read through.
"""
import argparse
import collections
import difflib
import glob
import os
import re
import sys
import unicodedata

from rapidfuzz.distance import Levenshtein

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_text  # noqa: E402  (spine_files, TextExtractor)

sys.stdout.reconfigure(encoding="utf-8")

MARK = "\u0001"  # page marker delimiter inside the extracted text


class PageMarkExtractor(merge_text.TextExtractor):
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            pid = dict(attrs).get("id") or ""
            if pid.startswith("page"):
                self.cur.append(f" {MARK}{pid[4:]}{MARK} ")
        super().handle_starttag(tag, attrs)


def epub_pages(src):
    """{page label: text} from the EPUB, in reading order."""
    chunks = []
    for f in merge_text.spine_files(src):
        with open(os.path.join(src, f), encoding="utf-8") as fh:
            p = PageMarkExtractor()
            p.feed(fh.read())
            p.close()
            p.flush()
        chunks.append("\n".join(p.lines))
    parts = re.split(f"{MARK}([^{MARK}]+){MARK}", "\n".join(chunks))
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def normalise(text, lower=True):
    t = unicodedata.normalize("NFKC", text)
    t = re.sub("[‘’‚‛′`]", "'", t)
    t = re.sub("[“”„″]", '"', t)
    t = re.sub("[–—―]|--", " — ", t)  # dashes become separate tokens
    return t.lower() if lower else t


def is_running_head(line):
    """'246 SELECTED LETTERS', 'SBLECTED LETTERS 145', 'xiv', '35': short, and only a page number
    and/or something close to SELECTED LETTERS (OCR often misreads the letter-spaced small caps)."""
    if len(line) > 40:
        return False
    rest = re.sub(r"\b[0-9ivxlcIlO]{1,5}\b", " ", line)  # page number (arabic, roman, misread digits)
    letters = re.sub(r"[^A-Za-z]", "", rest).upper()
    return not letters or difflib.SequenceMatcher(None, letters, "SELECTEDLETTERS").ratio() >= 0.7


def clean_ocr(text):
    lines = [l.strip() for l in text.splitlines()]
    lines = [l for l in lines if l]
    # drop the running head: among the first two lines, ones that are only "SELECTED LETTERS" and/or a number
    for _ in range(2):
        if lines and is_running_head(lines[0]):
            lines.pop(0)
    out = []
    for l in lines:
        if out and re.search(r"[a-z]-$", out[-1]) and re.match(r"[a-z]", l):
            out[-1] = out[-1][:-1] + l  # join the hyphenated word; the rest of the line follows it
        else:
            out.append(l)
    return "\n".join(out)


def words(text):
    """Tokens with punctuation kept, and the same tokens reduced to letters/digits (empty ones dropped)."""
    toks = normalise(text).split()
    bare = [re.sub(r"[^\w]", "", t) for t in toks]
    return toks, [b for b in bare if b]


def best_page(bare, pages_bare):
    c = collections.Counter(bare)
    best, score = None, 0.0
    for label, pc in pages_bare.items():
        s = sum(min(n, pc[w]) for w, n in c.items())
        if s > score:
            best, score = label, s
    return best, score / max(1, len(bare))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("epub_src")
    ap.add_argument("ocr_dir")
    ap.add_argument("--pages", help="TSV: image name <TAB> printed page label")
    ap.add_argument("--report", help="write every word difference to this Markdown file")
    ap.add_argument("--min-match", type=float, default=0.5,
                    help="skip images whose words match no EPUB page this well (plates, blank pages)")
    ap.add_argument("--min-words", type=float, default=0.3,
                    help="skip images with fewer OCR words than this share of the matched page's words")
    args = ap.parse_args()

    pages = epub_pages(args.epub_src)
    pages_words = {k: words(v) for k, v in pages.items()}
    pages_bare = {k: collections.Counter(v[1]) for k, v in pages_words.items()}
    fixed = {}
    if args.pages:
        with open(args.pages, encoding="utf-8") as f:
            for line in f:
                if line.strip() and not line.startswith("#"):
                    img, label = line.rstrip("\n").split("\t")[:2]
                    fixed[img] = label

    engines = sorted(d for d in os.listdir(args.ocr_dir) if os.path.isdir(os.path.join(args.ocr_dir, d)))
    names = sorted({os.path.splitext(os.path.basename(p))[0]
                    for e in engines for p in glob.glob(os.path.join(args.ocr_dir, e, "*.txt"))})
    totals = {e: collections.Counter() for e in engines}
    report = []
    skipped = 0
    hdr = f"{'image':9} {'page':>5} {'match':>5} {'words':>5} | " + " | ".join(f"{e:^22}" for e in engines)
    print(hdr)
    print(f"{'':9} {'':>5} {'':>5} {'':>5} | " + " | ".join(f"{'WER%':>6} {'CER%':>6} {'punct':>6}  " for _ in engines))
    for name in names:
        texts = {}
        for e in engines:
            p = os.path.join(args.ocr_dir, e, name + ".txt")
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    texts[e] = clean_ocr(f.read())
        # page: fixed map, else best match using the first engine's text
        ref_engine = next(iter(texts))
        label, score = (fixed[name], 1.0) if name in fixed else best_page(words(texts[ref_engine])[1], pages_bare)
        if label is None or score < args.min_match:
            print(f"{name:9} {'-':>5} {score:5.2f}       | skipped: matches no EPUB page (blank page, plate?)")
            skipped += 1
            continue
        ep_toks, ep_bare = pages_words[label]
        # a few words (a plate caption, a title page) are all found on some long page: not that page
        n_ocr = len(words(texts[ref_engine])[1])
        if n_ocr < args.min_words * len(ep_bare):
            print(f"{name:9} {label:>5} {score:5.2f} {len(ep_bare):5d} | skipped: only {n_ocr} OCR words "
                  f"(plate, title page?)")
            skipped += 1
            continue
        row = f"{name:9} {label:>5} {score:5.2f} {len(ep_bare):5d} |"
        for e in engines:
            if e not in texts:
                row += f" {'-':^22} |"
                continue
            toks, bare = words(texts[e])
            sm = difflib.SequenceMatcher(None, bare, ep_bare, autojunk=False)
            werrs = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal")
            cer_d = Levenshtein.distance(" ".join(bare), " ".join(ep_bare))
            # punctuation: same letters, different token (e.g. "fact," vs "fact.")
            psm = difflib.SequenceMatcher(None, toks, ep_toks, autojunk=False)
            pdiffs = 0
            diffs = []
            for op, i1, i2, j1, j2 in psm.get_opcodes():
                if op == "equal":
                    continue
                a, b = " ".join(toks[i1:i2]), " ".join(ep_toks[j1:j2])
                if re.sub(r"[^\w]", "", a) == re.sub(r"[^\w]", "", b):
                    pdiffs += 1
                    kind = "punct"
                else:
                    kind = "word"
                diffs.append((kind, a, b))
            t = totals[e]
            t["words"] += len(ep_bare); t["werr"] += werrs
            t["chars"] += len(" ".join(ep_bare)); t["cerr"] += cer_d; t["punct"] += pdiffs
            row += f" {100 * werrs / max(1, len(ep_bare)):6.1f} {100 * cer_d / max(1, len(' '.join(ep_bare))):6.2f} {pdiffs:6d}   |"
            report.append((name, label, e, diffs))
        print(row)
    print("-" * len(hdr))
    row = f"{'TOTAL':9} {'':>5} {'':>5} {len(names) - skipped:5d} |"
    for e in engines:
        t = totals[e]
        row += f" {100 * t['werr'] / max(1, t['words']):6.1f} {100 * t['cerr'] / max(1, t['chars']):6.2f} {t['punct']:6d}   |"
    print(row)
    print("match = share of the OCR's words found on that EPUB page (low: wrong page or poor OCR)")
    if skipped:
        print(f"{skipped} image(s) skipped: no matching EPUB page, or too few words (see the rows above)")

    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("# OCR vs EPUB: word differences (`ocr` -> `epub`)\n")
            for name, label, e, diffs in report:
                f.write(f"\n## {name} (p. {label}) - {e}: {sum(1 for d in diffs if d[0] == 'word')} word, "
                        f"{sum(1 for d in diffs if d[0] == 'punct')} punctuation\n\n")
                for kind, a, b in diffs:
                    f.write(f"- {'.' if kind == 'punct' else '*'} `{a}` -> `{b}`\n")
        print(f"differences written to {args.report}")


if __name__ == "__main__":
    main()
