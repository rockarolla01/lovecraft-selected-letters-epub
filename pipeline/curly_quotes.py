"""Convert straight quotes (" and ') in an unpacked EPUB's xhtml text to curly ones.

Only text between tags is changed; tags, attributes and entities stay as they are. Each quote is
decided from the nearest visible characters before and after it (inline tags are skipped, block
tags and <br/> count as a line break). Cases the rules can't settle are listed for review and
converted by the default given in the report.

    python -I pipeline/curly_quotes.py lovecraft-selected-letters-1/src [--write]

Without --write it only reports.
"""
import argparse
import glob
import os
import re
import sys

BLOCK = re.compile(r"</?(p|li|h\d|div|blockquote|ol|ul|body|br|td|tr|table|title|head)\b", re.I)
TOKEN = re.compile(r"(<[^>]*>)")
OPENERS = set("([{—–‘“")  # an opening quote may follow these
# words that begin with an elision apostrophe ('tis, 'em, '90s)
ELISIONS = re.compile(r"(tis|twas|twere|twill|twould|twou|twixt|em|squire|neath|mid|midst|gainst|prentice|round|"
                      r"cause|ere|n|s|t|d|ll|re|ve|o|un|im|er|bout|tother|scape|ware|fore|till|"
                      r"\d+s?)\b", re.I)


def convert(html, name, report):
    parts = TOKEN.split(html)
    # visible character stream: (char, part index, offset) ; tags -> boundary marker
    stream = []
    in_body = False
    for i, part in enumerate(parts):
        if i % 2:  # tag
            if re.match(r"<body\b", part, re.I):
                in_body = True
            if BLOCK.match(part):
                stream.append(("\n", None, None))
            continue
        for j, ch in enumerate(part):
            stream.append((ch, i if in_body else None, j))
    chars = [c for c, _, _ in stream]
    out = [list(p) if k % 2 == 0 else p for k, p in enumerate(parts)]

    def ctx(n):
        a = "".join(chars[max(0, n - 40):n]).replace("\n", " / ")
        b = "".join(chars[n + 1:n + 40]).replace("\n", " / ")
        return f"{a}[{chars[n]}]{b}"

    for n, (ch, i, j) in enumerate(stream):
        if i is None or ch not in "\"'":
            continue
        prev = chars[n - 1] if n else "\n"
        nxt = chars[n + 1] if n + 1 < len(chars) else "\n"
        p_space = prev.isspace()
        n_space = nxt.isspace() or nxt in ".,;:!?)]—–…"
        p_word, n_word = prev.isalnum(), nxt.isalnum()
        doubt = None
        if ch == '"':
            if p_space or prev in OPENERS - set("—–"):
                new = "“"
                if n_space:
                    doubt = "space on both sides"
            elif n_space or nxt in "\"'":
                new = "”"
            elif prev in "—–":
                new = "“"
            else:
                new = "”"
                doubt = "word characters on both sides"
        else:
            if p_word and n_word:
                new = "’"  # don't, o'er
            elif p_space or prev in OPENERS:
                rest = "".join(chars[n + 1:n + 12])
                end = "".join(chars[n + 1:]).find("\n")
                para = "".join(chars[n + 1:n + 1 + end]) if end >= 0 else "".join(chars[n + 1:])
                # a later ' that can only close a quotation: after a word/punctuation, not before a letter
                closer = re.search(r"(?<=[\w.,;:!?—])'(?![\w])", para)
                if ELISIONS.match(rest) or not closer:
                    new = "’"  # 'tis, 'em, '96, 'phone, 'Lo
                    if closer:
                        doubt = "elision or opening quote? (a closing ' follows)"
                elif n_word or nxt in "“\"(":
                    new = "‘"
                    report.append(f"{name}: opening single quote -> ‘: {ctx(n)}")
                else:
                    new = "’"
                    doubt = "lone apostrophe"
            else:
                new = "’"  # closing quote or plural possessive (boys')
        out[i][j] = new
        chars[n] = new
        if doubt:
            report.append(f"{name}: {doubt} -> {new}: {ctx(n)}")
    return "".join("".join(p) if k % 2 == 0 else p for k, p in enumerate(out))


def balance(html, name, report):
    text = TOKEN.sub(lambda m: "\n" if BLOCK.match(m.group(1)) else "", html.split("<body", 1)[-1])
    for para in text.split("\n"):
        o, c = para.count("‘"), len(re.findall(r"’(?!\w)", para))
        if o > c:
            report.append(f"{name}: more ‘ than closing ’ ({o}/{c}): {' '.join(para.split())[:100]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    report, unbal, changed = [], [], 0
    for path in sorted(glob.glob(os.path.join(a.src, "**", "*.xhtml"), recursive=True)):
        with open(path, encoding="utf-8", newline="") as f:
            html = f.read()
        name = os.path.basename(path)
        new = convert(html, name, report)
        balance(new, name, unbal)
        if new != html:
            changed += 1
            if a.write:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
    print("\n".join(report))
    print("\n".join(unbal))
    print(f"\n{changed} files {'changed' if a.write else 'would change'}; "
          f"{len(report)} doubtful quotes, {len(unbal)} paragraphs with unmatched ‘")


if __name__ == "__main__":
    main()
