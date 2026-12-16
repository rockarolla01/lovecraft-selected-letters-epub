"""Put no-break spaces (U+00A0, written as &#160;) where a line break would split a unit.

    python -I pipeline/nbsp.py lovecraft-selected-letters-1/src [--report nbsp.md] [--write]

Without --write it only reports. Only text between tags inside <body> is changed; letter headings,
signatures, <h1>/<title>, nav.xhtml and the jacket/cover pages are skipped (short lines that never wrap).
Rules (each space found is reported under its rule):

  initials   between initials: "H. P.", "R. I.", "U. S. A."
  middle     a single initial -> the next capitalised word, in any case: "James F.&#160;Morton",
             "W.&#160;Paul Cook", "JAMES F.&#160;MORTON", "M.&#160;Tullius Cicero". The space before the
             initial and between full words stays ordinary (a whole word may end a line). Not when the next
             word starts a sentence (George V. In ...), not for "I." (the pronoun ends sentences), not
             inside a chain of initials (H. P.: the "surname" rule)
  forename   an abbreviated first name -> the surname or an initial: "Geo.&#160;Schilling",
             "Jas.&#160;T.&#160;Pyke"
  numeral    a name -> a Roman numeral after it: "George&#160;V", "Louis&#160;XVI", "Act&#160;II", "Leo&#160;VI.".
             Not "I" (Then I ...). A one-letter V/X followed by ". Surname" is a middle initial
             (Winifred V. Jackson, David V. and ...); only before a capitalised sentence word ("George V. In",
             "Class V. Div.") is it a numeral. Without a period it is one ("George V for", "Book V which")
  ampersand  around "&" between initials: "N. Y. N. H. & H.", "N. Y. C. & H. R."
  surname    last initial of a chain -> the next capitalised word: "H. P. Lovecraft", "C. A. Smith".
             Not after a place or degree abbreviation (R. I., N. Y., M. D., ...), which usually ends a sentence
  title      Mr. Mrs. Dr. Prof. ... (also MRS. etc.) -> the next capitalised word or initial
  saint      St. -> the next capitalised word, unless the word before is an ordinal (49th) or a
             capitalised street name (Angell St. Here ...: "Street" ending a sentence, listed as
             "street, kept"). NOT_STREET words (And, Bishop, ...) before St. don't count as street names.
             St. at the start of a text node (word before it unknown) is listed as "saint?" and kept
  number     No. / Nos. / Vol. / p. / pp. -> a number; a number -> a.m. / p.m.; inside "a. m."
  label      Div. / Sec. / Ch. / Art. / Pl. / Fig. -> a single letter or a number: "Class V. Div.&#160;G."
  date       a month (full, abbreviated, in capitals) -> the day: "July&#160;52nd", "Aug.&#160;20th",
             "FEBRUARY&#160;10, 1923". The space before the year stays ordinary
  dots       inside a dot run of up to MAX_DOTS dots (". . ."), and between a word and a dot run that
             follows it, so a line never starts with stray dots. Longer runs keep normal spaces: a long
             unbreakable run could not fit a narrow screen
  dots punct between a dot run (any length) and punctuation after it: ". . . ?", ". . . . ," (Chicago)
"""
import argparse
import glob
import os
import re
import sys
from collections import defaultdict

NBSP = " "
MAX_DOTS = 5
TOKEN = re.compile(r"(<[^>]*>)")
SKIP_FILES = {"nav.xhtml", "cover.xhtml", "BackCover.xhtml"}
SKIP_CLASS = re.compile(r'class="[^"]*\b(letterHeadingsBlock|signature|signatureDate|letterHeading|letterSignature\w*)\b')
SKIP_TAG = {"h1", "title", "head"}
# abbreviations that are not a person's initials, so the next capitalised word usually starts a new
# sentence or a new name: places, degrees, railways
PLACES = {"R. I.", "N. Y.", "N. J.", "N. H.", "N. C.", "S. C.", "D. C.", "U. S.", "U. S. A.", "B. C.",
          "A. D.", "P. O.", "R. R.", "N. E.", "M. D.", "A. B.", "H. R.", "S. D."}
TITLES = r"Mr|Mrs|Rt|Ld|Genl|Maj|Pres|Sig|Messrs|Dr|Prof|Rev|Capt|Col|Gen|Lieut|Gov|Sen|Hon|Mme|Mlle|Mons|Bros|St"
WORD = r"[A-Z][\w’-]"
# capitalised words that can stand before "St." meaning Saint (sentence starts, titles, prepositions)
NOT_STREET = {"And", "But", "Or", "The", "Old", "Our", "Of", "By", "From", "To", "In", "At", "On", "Near",
              "Bishop", "Father", "Brother", "Sister", "Saint", "Yes", "No", "O", "Oh", "A"}
PREV_WORD = re.compile(r"([\w’-]+)\W*$")

INITIAL_CHAIN = re.compile(r"(?<![\w’])((?:[A-Z]\. )+[A-Z]\.)(?:( )(?=" + WORD + "))?")
# a title in any case (MRS. in the Contents) -> a capitalised word or an initial (Mrs. F. C. Clark)
TITLE = re.compile(r"(?<![\w’])(" + TITLES + r"|" + TITLES.upper() + r")\.( )(?=" + WORD + r"|[A-Z]\.)")
NUMBER_BEFORE = re.compile(r"(?<![\w’])(No|Nos|Vol|Vols|p|pp)\.( )(?=[\dIVXLC]+\b)")
NUMBER_AFTER = re.compile(r"(\d)( )(?=[ap]\.\s?m\.)")
LABEL = re.compile(r"(?<![\w’])(Div|Sec|Ch|Art|Pl|Fig)\.( )(?=(?:[A-Z]|\d+)\.?(?![\w’]))")
MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December|"
          "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec|Janr|Febr|Septr|Octr|Novr|Decr|"
          # Lovecraft's own forms
          "Jany|Feby|Apl|Augt|Septbr|Octbr|Novbr|Decbr")
DATE = re.compile(r"(?<![\w’])(?:" + MONTHS + "|" + MONTHS.upper() + r")\.?( )(?=\d{1,2}(?:st|nd|rd|th|d)?(?![\w’]))")
AM_PM = re.compile(r"(?<![\w’])[ap]\.( )(?=m\.)")  # "a. m."
# words that start a sentence (or are Latin/function words), never a forename or surname
SENTENCE_WORDS = {"In", "However", "The", "It", "This", "That", "These", "Those", "There", "Then", "Thus",
                  "But", "And", "Or", "So", "If", "As", "At", "On", "Of", "To", "By", "For", "From", "With",
                  "Not", "No", "Yes", "Now", "He", "She", "We", "They", "You", "I", "My", "His", "Her", "Our",
                  "What", "When", "Where", "Which", "Who", "Why", "How", "Vivat", "Div", "Capital", "Class"}
MIDDLE = re.compile(r"(?<![\w’.])([A-HJ-Z])\.( )(?=([A-Z][\w’-]*))")
CHAIN_BEFORE = re.compile(r"(?<![\w’])[A-Z]\.(?: |&#160;)$")
FORENAMES = r"Geo|Wm|Chas|Thos|Tho|Jas|Jno|Saml|Benj|Robt|Edw|Jos|Danl|Richd|Fredk|Nathl|Alexr|Wilfd"
FORENAME = re.compile(r"(?<![\w’])(" + FORENAMES + r")\.( )(?=" + WORD + r"|[A-Z]\.)")
NUMERAL = re.compile(r"(?<![\w’])[A-Z][a-z’]+( )(X{0,3}(?:IX|IV|V?I{0,3}))(?![\w’])")
AFTER_PERIOD = re.compile(r"\.(?:\s|&#160;)+([A-Z][\w’-]*)")
AMPERSAND = re.compile(r"(?<![\w’])[A-Z]\.( )&amp;( )(?=[A-Z]\.)")
# dots separated by spaces or (after an earlier run of this script) by &#160;
DOT_RUN = re.compile(r"(?<!\.)\.(?:(?: |&#160;)\.)+(?!\.)")


def spaces(text):
    """(index of the space, rule) for each space in a text node that should become a no-break space."""
    hits = []
    for m in INITIAL_CHAIN.finditer(text):
        chain = m.group(1)
        start = m.start(1)
        for i, ch in enumerate(chain):
            if ch == " ":
                hits.append((start + i, "initials"))
        if m.group(2):
            if chain not in PLACES:
                hits.append((m.start(2), "surname"))
    for m in MIDDLE.finditer(text):
        nxt = m.group(3)
        if nxt.capitalize() in SENTENCE_WORDS or re.match(r"[A-Z]\.", text[m.end():m.end() + 2]):
            continue  # a sentence start, or the next initial of a chain
        if CHAIN_BEFORE.search(text[:m.start()]):
            continue  # the last initial of a chain: the "surname" rule decides
        hits.append((m.start(2), "middle"))
    for m in FORENAME.finditer(text):
        hits.append((m.start(2), "forename"))
    for m in NUMERAL.finditer(text):
        num = m.group(2)
        if not num or num == "I":
            continue
        if num in ("V", "X") and text[m.end():m.end() + 1] == ".":
            after = AFTER_PERIOD.match(text, m.end())
            if not (after and after.group(1).capitalize() in SENTENCE_WORDS):
                continue  # an initial: "Winifred V. Jackson", "David V. and", "David V. " before a tag
        hits.append((m.start(1), "numeral"))
    for m in AMPERSAND.finditer(text):
        hits += [(m.start(1), "ampersand"), (m.start(2), "ampersand")]
    for m in TITLE.finditer(text):
        if m.group(1) not in ("St", "ST"):
            hits.append((m.start(2), "title"))
            continue
        before = text[:m.start(1)]
        if not before.strip():
            hits.append((m.start(2), "saint?"))
            continue
        w = PREV_WORD.search(before) if before.endswith(" ") else None
        prev = w.group(1) if w else ""
        street = bool(re.fullmatch(r"\d+(st|nd|rd|th|d)", prev)) or (
            prev[:1].isupper() and prev not in NOT_STREET and before.endswith(prev + " "))
        hits.append((m.start(2), "street, kept" if street else "saint"))
    for m in NUMBER_BEFORE.finditer(text):
        hits.append((m.start(2), "number"))
    for m in NUMBER_AFTER.finditer(text):
        hits.append((m.start(2), "number"))
    for m in AM_PM.finditer(text):
        hits.append((m.start(1), "number"))
    for m in LABEL.finditer(text):
        hits.append((m.start(2), "label"))
    for m in DATE.finditer(text):
        hits.append((m.start(1), "date"))
    for m in DOT_RUN.finditer(text):
        run = m.group(0)
        # punctuation after the run stays with it (Chicago): ". . . ?", ". . . . ,"; not ” ) ] (no space there)
        if text[m.end():m.end() + 1] == " " and text[m.end() + 1:m.end() + 2] in tuple("?!;:,"):
            hits.append((m.end(), "dots punct"))
        if run.count(".") > MAX_DOTS:
            hits.append((m.start(), "dots (long run, kept)"))
            continue
        for i, ch in enumerate(run):
            if ch == " ":
                hits.append((m.start() + i, "dots"))
        if m.start() >= 2 and text[m.start() - 1] == " " and re.match(r"[\w’”!?,;:)]", text[m.start() - 2]):
            hits.append((m.start() - 1, "dots"))
    return hits


CHANGE = {"initials", "middle", "forename", "numeral", "ampersand", "surname", "title", "saint", "number", "label", "date", "dots", "dots punct"}


PAGE_ANCHOR_OPEN = re.compile(r'<a id="page\w+"\s*>$')
PAGE_ANCHOR_SELF = re.compile(r'<a id="page\w+"\s*/>$')


def page_anchor_after(parts, k):
    """If an empty page anchor follows the text part k, the index of the text part after it, else None.
    TOKEN.split alternates text (even) and tags (odd): text, <a id="pageN">, "", </a>, text."""
    if k + 3 < len(parts) and PAGE_ANCHOR_OPEN.match(parts[k + 1]) and parts[k + 2] == "" and parts[k + 3] == "</a>":
        return k + 4 if k + 4 < len(parts) else None
    if k + 1 < len(parts) and PAGE_ANCHOR_SELF.match(parts[k + 1]):
        return k + 2 if k + 2 < len(parts) else None
    return None


def process(html, name, report):
    parts = TOKEN.split(html)
    stack = []  # (tag, skip)
    in_body = False
    ok = [False] * len(parts)  # text parts to check: inside <body>, not in a skipped element
    for k, part in enumerate(parts):
        if k % 2:
            m = re.match(r"<(/?)([\w:]+)", part)
            if not m:
                continue
            closing, tag = m.group(1), m.group(2).lower()
            if tag == "body":
                in_body = not closing
            if part.endswith("/>"):
                continue
            if closing:
                while stack:
                    if stack.pop()[0] == tag:
                        break
            else:
                skip = tag in SKIP_TAG or bool(SKIP_CLASS.search(part)) or (bool(stack) and stack[-1][1])
                stack.append((tag, skip))
            continue
        ok[k] = in_body and not (stack and stack[-1][1])

    # Text parts separated only by empty page anchors are checked as one string ("H. R. <a id="page331"></a>H."),
    # so a space next to an anchor is seen; each no-break space is written back into the part it came from.
    chars = {}
    k = 0
    while k < len(parts):
        if k % 2 or not ok[k]:
            k += 1
            continue
        group = [k]
        nxt = page_anchor_after(parts, k)
        while nxt is not None and ok[nxt]:
            group.append(nxt)
            nxt = page_anchor_after(parts, nxt)
        k = group[-1] + 1
        joined = "".join(parts[g] for g in group)
        if not joined.strip():
            continue
        owner = [(g, off) for g in group for off in range(len(parts[g]))]
        for i, rule in sorted(set(spaces(joined))):
            a = joined[max(0, i - 30):i].replace("\n", " ")
            b = joined[i + 1:i + 31].replace("\n", " ")
            report[rule].append(f"{name}: {a}[_]{b}")
            if rule in CHANGE:
                g, off = owner[i]
                chars.setdefault(g, list(parts[g]))[off] = "&#160;"
    for g, cs in chars.items():
        parts[g] = "".join(cs)
    return "".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--report", help="write every hit to this Markdown file")
    ap.add_argument("--samples", type=int, default=8, help="hits shown per rule on the console")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    report, changed = defaultdict(list), 0
    for path in sorted(glob.glob(os.path.join(a.src, "OEBPS", "Text", "*.xhtml"))):
        name = os.path.basename(path)
        if name in SKIP_FILES:
            continue
        with open(path, encoding="utf-8", newline="") as f:
            html = f.read()
        new = process(html, name, report)
        if new != html:
            changed += 1
            if a.write:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
    order = ["initials", "middle", "forename", "numeral", "ampersand", "surname", "title", "saint", "saint?", "street, kept", "number", "label", "date", "dots", "dots punct", "dots (long run, kept)"]
    for rule in order:
        hits = report.get(rule, [])
        print(f"\n## {rule}: {len(hits)}")
        step = max(1, len(hits) // max(1, a.samples))
        for h in hits[::step][:a.samples]:
            print("  " + h)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            for rule in order:
                hits = report.get(rule, [])
                f.write(f"## {rule}: {len(hits)}\n\n" + "".join(f"- `{h}`\n" for h in hits) + "\n")
    total = sum(len(report[r]) for r in CHANGE)
    print(f"\n{total} spaces -> &#160; in {changed} files {'changed' if a.write else '(dry run, nothing written)'}")


if __name__ == "__main__":
    main()
