#!/usr/bin/env python3
"""Masked-language-model check (suspect detection, layer 2): real-word misprints.

Layer 1 (lexicon_check.py) finds words no dictionary knows. It can't see a misprint that is itself a
real word: "is" for "in", "by" for "be", "use" for "us", "then" for "than". This layer masks each
word in turn and asks a masked language model (RoBERTa) which word fits the gap. A word is a suspect
when a known word one edit away (delete, insert, replace, transpose a letter) is much more likely there.

Usage (OCR venv, which has torch with CUDA and transformers):
    .venv-ocr/Scripts/python -I pipeline/mlm_check.py <epub_src> [--report mlm.md] [--tsv scores.tsv [--reuse]]
                                [--errata] [--threshold 5] [--model roberta-large] [--files Section0016.xhtml ...]

The whole of Vol. 1 (104,000 words with candidates) takes ~50 min on the GTX 1660 Ti. --tsv saves every
score; --reuse reads them back, so filters and threshold can be changed without scoring again.
Vol. 1 result: at 5, 31 of the 46 real-word misprints of the errata are found, with 143 suspects in the book.

score = ln P(best candidate) - ln P(printed word), in the masked gap. 4.6 means the candidate is 100
times likelier. A printed word of several tokens gets a pseudo-log-likelihood (its tokens masked and
predicted left to right), which favours the one-token candidate, so MULTI_MARGIN (4) is taken off its score.
Also left out: words flagged in most of their occurrences (habitual(): shew, sate, the closing "Yr.") and
"an" before an h-word ("an hundred").

What is checked: words the dictionaries know (lexicon_check's Hunspell + lexicon/words.txt), two letters
or more, not all capitals. Skipped: unknown words (layer 1's job), Lovecraft-specific words from
lexicon/words.txt that no dictionary has (compleat), and archaic forms. A candidate must be a
dictionary word, a single token of the model, and not a spelling variant of the printed word
(colour/color, realise/realize, centre/center, grey/gray, travelled/traveled), as Lovecraft's British
and archaic spellings are deliberate.

--errata measures recall on the volume's own errata pages (the labelled data): each one-word entry is
put back into the text as printed (ErrataCorrected entries are corrected in the EPUB) and scored.
The report shows recall and the number of suspects in the whole book at several thresholds.
Book suspects are flags, not corrections: the user decides each one (.claude/rules/proofreading.md).
"""
import argparse
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_errata import Book, corrected_candidates, norm, parse_errata, parse_item  # noqa: E402
from hunspell_words import DEFAULT_DICTS  # noqa: E402
from lexicon_check import Lexicon, book_files  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

WORD = re.compile(r"[A-Za-zÀ-ɏ](?:[A-Za-zÀ-ɏ']*[A-Za-zÀ-ɏ])?")
LETTERS = "abcdefghijklmnopqrstuvwxyz'"
SKIP_FILES = {"Contents.xhtml", "Illustrations.xhtml"}     # lists of names and dates, no running prose
THRESHOLDS = (3, 4, 5, 6, 8, 10)
HABIT_BASE, HABIT_MIN, HABIT_SHARE = 4.0, 2, 0.5   # see habitual()
# A printed word of several tokens is scored by pseudo-likelihood, which favours the one-token candidate:
# in Vol. 1 such words made 60 % of the flags but 2 of the 31 errata found (hideout 13.1, situate 17.4).
MULTI_MARGIN = 4.0


def edits1(w):
    splits = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    return set([a + b[1:] for a, b in splits if b]
               + [a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1]
               + [a + c + b[1:] for a, b in splits if b for c in LETTERS]
               + [a + c + b for a, b in splits for c in LETTERS])


def spelling_variant(a, b):
    """True if a and b are British/American or old/new spellings of one word (one edit apart)."""
    a, b = a.lower(), b.lower()
    if len(a) > len(b):
        a, b = b, a
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            pair = {a[diff[0]], b[diff[0]]}
            return pair in ({"s", "z"}, {"c", "s"}) or {a, b} == {"grey", "gray"}
        if len(diff) == 2 and diff[1] == diff[0] + 1:       # centre/center, theatre/theater
            return {a[diff[0]:diff[1] + 1], b[diff[0]:diff[1] + 1]} == {"re", "er"}
        return False
    for i in range(len(b)):                                  # b is a with one letter inserted
        if b[:i] + b[i + 1:] == a:
            ins = b[i]
            if ins == "u" and b[i + 1:i + 2] == "r" and b[i - 1:i] == "o":   # colour, honour
                return True
            if ins == "e" and b[i:].startswith(("ement", "eable")):      # judgement, loveable
                return True
            if ins in "lmpt" and (b[i - 1:i] == ins or b[i + 1:i + 2] == ins):   # travelled, programme
                return True
    return False


class Scorer:
    def __init__(self, model_name, batch, ctx):
        import torch
        from transformers import AutoModelForMaskedLM, AutoTokenizer
        from transformers.utils import logging as hf_logging
        hf_logging.set_verbosity_error()               # "sequence longer than 512": we cut windows ourselves
        self.torch = torch
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(model_name)
        # float32: on a GTX 16xx (no tensor cores) float16 is four times slower
        self.model = AutoModelForMaskedLM.from_pretrained(model_name, dtype=torch.float32).to(self.dev).eval()
        self.head = getattr(self.model, "lm_head", None) or self.model.cls     # RoBERTa / BERT
        self.batch, self.ctx = batch, ctx
        self.vocab = self.tok.get_vocab()
        self.space = "Ġ" if any(k.startswith("Ġ") for k in list(self.vocab)[:2000]) else "▁"

    def token_id(self, word, spaced):
        return self.vocab.get((self.space if spaced else "") + word)

    def encode(self, text):
        enc = self.tok(text, add_special_tokens=False, return_offsets_mapping=True)
        return enc["input_ids"], enc["offset_mapping"]

    def word_tokens(self, offsets, start, end, hint=0):
        """Token index range [a, b) covering exactly text[start:end], or None."""
        a = hint
        while a < len(offsets) and offsets[a][1] <= start:
            a += 1
        b = a
        while b < len(offsets) and offsets[b][0] < end:
            b += 1
        if a == b or offsets[a][0] != start or offsets[b - 1][1] != end:
            return None, a
        return (a, b), a

    def _window(self, ids, a, b, middle):
        left = ids[max(0, a - self.ctx):a]
        right = ids[b:b + self.ctx]
        seq = [self.tok.cls_token_id] + left + middle + right + [self.tok.sep_token_id]
        return seq, 1 + len(left)

    def run(self, jobs):
        """jobs: [(seq, mask_pos, [token ids to read])] -> [[logp, ...]]"""
        torch = self.torch
        order = sorted(range(len(jobs)), key=lambda i: len(jobs[i][0]))
        res = [None] * len(jobs)
        for k in range(0, len(order), self.batch):
            idx = order[k:k + self.batch]
            n = max(len(jobs[i][0]) for i in idx)
            ids = torch.full((len(idx), n), self.tok.pad_token_id, dtype=torch.long)
            att = torch.zeros((len(idx), n), dtype=torch.long)
            for r, i in enumerate(idx):
                s = jobs[i][0]
                ids[r, :len(s)] = torch.tensor(s)
                att[r, :len(s)] = 1
            pos = torch.tensor([jobs[i][1] for i in idx], device=self.dev)
            with torch.no_grad():       # the output layer (vocabulary-wide) only at the gap
                hidden = self.model.base_model(input_ids=ids.to(self.dev), attention_mask=att.to(self.dev))[0]
                logits = self.head(hidden[torch.arange(len(idx), device=self.dev), pos])
            lp = torch.log_softmax(logits.float(), dim=-1).cpu()
            for r, i in enumerate(idx):
                res[i] = [lp[r, t].item() for t in jobs[i][2]]
        return res

    def score(self, text, spans, candidates_of):
        """spans: [(start, end)] of words in text. candidates_of(word, spaced) -> [(cand, token_id)].
        -> {(start, end): dict(word, best, cands{cand: logp}, logp_orig, multi, score)}"""
        ids, offsets = self.encode(text)
        mask = self.tok.mask_token_id
        items, jobs, hint = [], [], 0
        for start, end in spans:
            rng, hint = self.word_tokens(offsets, start, end, hint)
            if not rng:
                continue
            a, b = rng
            first = self.tok.convert_ids_to_tokens(ids[a])
            spaced = first.startswith(self.space)
            word = text[start:end]
            cands = candidates_of(word, spaced)
            if not cands:
                continue
            seq, mpos = self._window(ids, a, b, [mask])
            read = [t for _, t in cands] + ([ids[a]] if b - a == 1 else [])
            items.append(dict(span=(start, end), word=word, a=a, b=b, cands=cands, spaced=spaced))
            jobs.append((seq, mpos, read))
        res = self.run(jobs)
        out, pll_jobs, pll_items = {}, [], []
        for it, r in zip(items, res):
            n = len(it["cands"])
            cl = dict(zip((c for c, _ in it["cands"]), r[:n]))
            best = max(cl, key=cl.get)
            d = dict(word=it["word"], best=best, cands=cl, multi=it["b"] - it["a"] > 1,
                     logp_orig=r[n] if it["b"] - it["a"] == 1 else None)
            out[it["span"]] = d
            if d["multi"] and cl[best] > -9:          # the printed word's own probability is needed
                a, b = it["a"], it["b"]
                for i in range(a, b):
                    seq, mpos = self._window(ids, a, b, ids[a:i] + [mask] * (b - i))
                    pll_jobs.append((seq, mpos + (i - a), [ids[i]]))
                    pll_items.append(it["span"])
        for span, r in zip(pll_items, self.run(pll_jobs)):
            d = out[span]
            d["logp_orig"] = (d["logp_orig"] or 0.0) + r[0]
        for d in out.values():
            d["logp_best"] = d["cands"][d["best"]]
            d["score"] = adjusted(d["logp_best"] - d["logp_orig"], d["multi"]) if d["logp_orig"] is not None else None
        return out


def adjusted(raw, multi):
    return raw - MULTI_MARGIN if multi else raw


class Candidates:
    def __init__(self, lex, scorer):
        self.lex, self.scorer, self.cache = lex, scorer, {}

    def checkable(self, w):
        lex = self.lex
        if len(w) < 2 or w.isupper() or not lex._plain(w):
            return False
        lw = w.lower()
        in_dict = w in lex.words or lw in lex.words
        return in_dict                               # words.txt-only words are Lovecraft's own: skip

    def __call__(self, w, spaced):
        key = (w, spaced)
        if key in self.cache:
            return self.cache[key]
        out = []
        if self.checkable(w):
            cap = w[0].isupper()
            for c in edits1(w.lower()):
                if cap:
                    c = c[:1].upper() + c[1:]
                if not c or c == w or c.strip("'") != c or not self.lex._plain(c) or spelling_variant(w, c):
                    continue
                t = self.scorer.token_id(c, spaced)
                if t is not None:
                    out.append((c, t))
        self.cache[key] = out
        return out


def word_spans(text):
    return [(m.start(), m.end()) for m in WORD.finditer(text)]


def context(text, start, end, width=60):
    a, b = max(0, start - width), min(len(text), end + width)
    s = text[a:start] + "**" + text[start:end] + "**" + text[end:b]
    return ("…" if a else "") + s.replace("|", "\\|").strip() + ("…" if b < len(text) else "")


def errata_cases(src, book):
    """One-word errata entries, each as (list, header, misprint, expected, file, text-as-printed, span)."""
    text_dir = os.path.join(src, "OEBPS", "Text")
    cases, skipped = [], []
    for fname in ("ErrataCorrected.xhtml", "ErrataUncorrected.xhtml"):
        path = os.path.join(text_dir, fname)
        if not os.path.exists(path):
            continue
        corrected = fname.startswith("ErrataCorrected")
        _, _, groups, = parse_errata(path)[:3]
        for header, _, _, items, _ in groups:
            if header == "Throughout the book":
                continue
            for _, body in items:
                d = parse_item(body)
                bolds = [i for i, (t, b) in enumerate(d["segments"]) if b]
                label = f"{header}: " + " / ".join(d["segments"][i][0] for i in bolds)
                if len(bolds) != 1 or not WORD.fullmatch(norm(d["segments"][bolds[0]][0])):
                    skipped.append(label)
                    continue
                k = bolds[0]
                mis = norm(d["segments"][k][0])
                left = "".join(t for t, _ in d["segments"][:k])
                right = "".join(t for t, _ in d["segments"][k + 1:])
                if corrected:
                    rep = norm(d["replacement"]) if d["replacement"] else ""
                    if not WORD.fullmatch(rep) or not corrected_candidates(d):
                        skipped.append(label)
                        continue
                    word_in_text = rep
                else:
                    word_in_text = mis
                marked = norm(left + "\x07" + word_in_text + "\x07" + right)
                s0 = marked.index("\x07")
                needle = marked.replace("\x07", "")
                s1 = marked.index("\x07", s0 + 1) - 1
                files = [d["href"].split("#")[0]] if d["href"] else []
                files += [n for n in book.files if n not in files]
                hit = None
                pat = re.compile(r"(?<!\w)" + re.escape(needle) + r"(?!\w)")
                for n in files:
                    if n not in book.files:
                        continue
                    m = pat.search(book.files[n][0])
                    if m:
                        hit = (n, m.start())
                        break
                if not hit:
                    skipped.append(label + " (not found in text)")
                    continue
                n, at = hit
                text = book.files[n][0]
                start, end = at + s0, at + s1
                printed = text[:start] + mis + text[end:]
                cases.append(dict(list="Corrected" if corrected else "Uncorrected", header=header, misprint=mis,
                                  expected=word_in_text if corrected else (d["note"] or ""), file=n,
                                  text=printed, span=(start, start + len(mis))))
    return cases, skipped


def habitual(rows):
    """Words flagged (score >= HABIT_BASE) at least HABIT_MIN times and in at least HABIT_SHARE of their
    occurrences: Lovecraft's habits (shew, sate, especial, mediaeval, the closing "Yr."), not misprints,
    which are one-offs. -> {word: (flags, occurrences, most frequent suggestion)}"""
    occ, flags = {}, {}
    for r in rows:
        d = r[4]
        occ[d["word"]] = occ.get(d["word"], 0) + 1
        if d["score"] is not None and d["score"] + (MULTI_MARGIN if d["multi"] else 0) >= HABIT_BASE:   # raw score
            flags.setdefault(d["word"], []).append(d["best"])
    return {w: (len(b), occ[w], max(set(b), key=b.count)) for w, b in flags.items()
            if len(b) >= HABIT_MIN and len(b) / occ[w] >= HABIT_SHARE}


def excuse(d, text, end, habits):
    """Why a flag is not a suspect, or None."""
    if d["word"] in habits:
        return "habitual"
    if spelling_variant(d["word"], d["best"]):
        return "variant"
    if d["word"].lower() == "an" and d["best"].lower() == "a" and re.match(r"\W*[hH]", text[end:end + 4]):
        return "an h-"                                    # "an hundred", "an historical": 18th-century usage
    return None


def load_tsv(path, book):
    rows = []
    with open(path, encoding="utf-8") as f:
        next(f)
        for line in f:
            n, page, start, end, word, best, sc, lb, lo, multi = line.rstrip("\n").split("\t")
            start, end = int(start), int(end)
            text = book.files[n][0]
            if text[start:end] != word:
                sys.exit(f"{path}: {n} has changed since the scores were written ({word!r} at {start}); "
                         "run again without --reuse")
            lb, lo, multi = float(lb), float(lo) if lo else None, multi == "1"
            d = dict(word=word, best=best, score=adjusted(lb - lo, multi) if lo is not None else None,
                     logp_best=lb, logp_orig=lo, multi=multi)
            rows.append((n, page or None, start, end, d, text))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("epub_src")
    ap.add_argument("--report", help="Markdown report of suspects (and errata recall with --errata)")
    ap.add_argument("--tsv", help="every scored word, for tuning the threshold (and for --reuse)")
    ap.add_argument("--reuse", action="store_true", help="read the book's scores from --tsv instead of scoring "
                    "again (the full book takes ~50 min on a GTX 1660 Ti); errata are always scored")
    ap.add_argument("--errata", action="store_true", help="recall on the book's own errata pages")
    ap.add_argument("--threshold", type=float, default=5.0, help="report suspects with score >= this (default 5)")
    ap.add_argument("--model", default="roberta-large")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--ctx", type=int, default=48, help="context tokens on each side of the gap (default 48)")
    ap.add_argument("--files", nargs="*", help="only these content files (e.g. Section0016.xhtml)")
    ap.add_argument("--dict", action="append", help=f"Hunspell base path (default: {', '.join(DEFAULT_DICTS)})")
    ap.add_argument("--words", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lexicon", "words.txt"))
    args = ap.parse_args()

    lex = Lexicon(args.dict, args.words, [])
    names = [n for n, _ in book_files(args.epub_src) if n not in SKIP_FILES]
    book = Book(os.path.join(args.epub_src, "OEBPS", "Text"), [n for n, _ in book_files(args.epub_src)])
    t0 = time.time()
    scorer = Scorer(args.model, args.batch, args.ctx)
    cands = Candidates(lex, scorer)
    print(f"model {args.model} on {scorer.dev}, loaded in {time.time() - t0:.0f} s")

    if args.reuse:
        if not args.tsv or not os.path.exists(args.tsv):
            sys.exit("--reuse needs an existing --tsv file")
        rows = load_tsv(args.tsv, book)
        print(f"book scores read from {args.tsv}")
    else:
        rows = []                       # (file, page, start, end, d, text)
        scan = [n for n in names if not args.files or n in args.files]
        t0 = time.time()
        for i, n in enumerate(scan, 1):
            text = book.files[n][0]
            res = scorer.score(text, word_spans(text), cands)
            for (st, en), d in res.items():
                rows.append((n, book.page_at(n, st), st, en, d, text))
            if i % 20 == 0 or i == len(scan):
                print(f"  {i}/{len(scan)} files, {len(rows)} words scored, {time.time() - t0:.0f} s")

    habits = habitual(rows)
    scored = [r for r in rows if r[4]["score"] is not None and not excuse(r[4], r[5], r[3], habits)]
    flagged = sorted((r for r in scored if r[4]["score"] >= args.threshold), key=lambda r: -r[4]["score"])
    print(f"book: {len(rows)} words with candidates; {len(flagged)} suspects at score >= {args.threshold} "
          f"({len(habits)} habitual words and 'an' before h- left out)")

    ecases, eskipped, erows, real, table = [], [], [], [], []
    if args.errata:
        ecases, eskipped = errata_cases(args.epub_src, book)
        for c in ecases:
            res = scorer.score(c["text"], [c["span"]], cands)
            d = res.get(c["span"])
            if d and d["score"] is not None and excuse(d, c["text"], c["span"][1], habits):
                d["score"] = None                         # the same filter as for the book
            erows.append((c, d))
        # real-word misprints ("is" for "in") are this layer's job; non-words ("nonsenical") are layer 1's
        real = [r for r in erows if cands.checkable(r[0]["misprint"])]
        for t in THRESHOLDS:
            hit = sum(1 for _, d in real if d and d["score"] is not None and d["score"] >= t)
            table.append((t, hit, sum(1 for r in scored if r[4]["score"] >= t)))
        print(f"errata: {len(ecases)} one-word entries ({len(eskipped)} others skipped); "
              f"{len(real)} are real-word misprints, {len(ecases) - len(real)} non-words (layer 1)")
        print("threshold | real-word errata found | book suspects")
        for t, hit, nb in table:
            print(f"  {t:>5} | {hit}/{len(real)} ({100 * hit / max(1, len(real)):.0f} %) | {nb}")

    if args.tsv and not args.reuse:
        with open(args.tsv, "w", encoding="utf-8", newline="\n") as f:
            f.write("file\tpage\tstart\tend\tword\tbest\tscore\tlogp_best\tlogp_word\tmulti\n")
            for n, p, st, en, d, _ in rows:
                sc = "" if d["score"] is None else f"{d['score']:.2f}"
                lo = "" if d["logp_orig"] is None else f"{d['logp_orig']:.2f}"
                f.write(f"{n}\t{p or ''}\t{st}\t{en}\t{d['word']}\t{d['best']}\t{sc}\t{d['logp_best']:.2f}\t{lo}\t{int(d['multi'])}\n")
        print(f"tsv: {args.tsv}")

    if args.report:
        labels = {}
        for n, _ in book_files(args.epub_src):
            m = re.search(r"<title>(\d+)\.", open(os.path.join(args.epub_src, "OEBPS", "Text", n), encoding="utf-8").read())
            labels[n] = f"L{m.group(1)}" if m else n.replace(".xhtml", "")
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# Masked-LM check ({args.model}): {len(flagged)} suspects at score ≥ {args.threshold}\n\n"
                    "score = ln P(candidate) − ln P(printed word) in the masked gap (4.6 = 100× likelier). "
                    "Flags only: the user decides every correction. `multi`: the printed word is several "
                    f"model tokens (scored by pseudo-likelihood, which favours the candidate; {MULTI_MARGIN:g} is "
                    "taken off its score).\n")
            if args.errata:
                f.write(f"\n## Errata recall: {len(real)} real-word misprints\n\n"
                        f"One-word entries of the errata pages whose misprint is a dictionary word, put back into the "
                        f"text as printed. Not counted: {len(ecases) - len(real)} non-word misprints (layer 1 finds "
                        f"those) and {len(eskipped)} entries that are not one-word substitutions.\n\n"
                        "| Threshold | Errata found | Suspects in the book |\n|---|---|---|\n")
                for t, hit, nb in table:
                    f.write(f"| {t} | {hit} ({100 * hit / max(1, len(real)):.0f} %) | {nb} |\n")
                f.write("\n| List | Where | Printed | Expected | Model's best | Score | multi | Context |\n|---|---|---|---|---|---|---|---|\n")
                for c, d in sorted(real, key=lambda r: -(r[1]["score"] if r[1] and r[1]["score"] is not None else -99)):
                    sc = "–" if not d or d["score"] is None else f"{d['score']:.1f}"
                    best = d["best"] if d else "(no candidate)"
                    multi = "yes" if d and d["multi"] else ""
                    f.write(f"| {c['list']} | {c['header']} | {c['misprint']} | {c['expected']} | {best} | {sc} | "
                            f"{multi} | {context(c['text'], *c['span'])} |\n")
                if eskipped:
                    f.write("\nSkipped (not a one-word substitution, or not found): " + "; ".join(eskipped) + "\n")
            f.write(f"\n## Left out as habitual ({len(habits)} words)\n\nFlagged (score ≥ {HABIT_BASE}) in at least "
                    f"half of their occurrences, so Lovecraft's own usage rather than misprints: "
                    + ", ".join(f"{w} → {b} ({k}/{o})" for w, (k, o, b) in sorted(habits.items(), key=lambda x: -x[1][0]))
                    + ". Also left out: *an* → *a* before an h-word (*an hundred*).\n")
            f.write(f"\n## Suspects in the book (score ≥ {args.threshold})\n\n"
                    "| # | Letter | Page | Printed | Suggestion | Score | multi | Context |\n|---|---|---|---|---|---|---|---|\n")
            for k, (n, p, s, e, d, text) in enumerate(flagged, 1):
                f.write(f"| {k} | {labels.get(n, n)} | {p or ''} | {d['word']} | {d['best']} | {d['score']:.1f} | "
                        f"{'yes' if d['multi'] else ''} | {context(text, s, e)} |\n")
        print(f"report: {args.report}")


if __name__ == "__main__":
    main()
