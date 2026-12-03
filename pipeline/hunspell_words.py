#!/usr/bin/env python3
"""Expand Hunspell dictionaries (.dic + .aff) into a plain set of word forms.

A small reader for the subset of the Hunspell format used by the English dictionaries that ship
with Calibre (`FLAG num`, PFX/SFX rules with conditions, cross products, continuation classes);
compound rules (only used there for ordinals such as "21st") are not expanded: numbers are
handled by the caller. No dependencies.

    from hunspell_words import load_words
    words = load_words(["C:/Program Files/Calibre2/app/resources/dictionaries/en-GB/en-GB"])

Run directly to look words up:
    python pipeline/hunspell_words.py <dict-base>... -- word1 word2 ...
"""
import os
import re
import sys

CALIBRE_DICTS = r"C:\Program Files\Calibre2\app\resources\dictionaries"
DEFAULT_DICTS = [os.path.join(CALIBRE_DICTS, "en-GB", "en-GB"), os.path.join(CALIBRE_DICTS, "en-US", "en-US")]


class Affix:
    __slots__ = ("strip", "add", "cond", "cont")

    def __init__(self, strip, add, cond, cont):
        self.strip, self.add, self.cond, self.cont = strip, add, cond, cont


def parse_flags(s, flag_type):
    if not s:
        return set()
    if flag_type == "num":
        return {f for f in s.split(",") if f}
    if flag_type == "long":
        return {s[i:i + 2] for i in range(0, len(s), 2)}
    return set(s)


def read_aff(path):
    """Returns (flags_of, special, rules). flags_of(s) turns a flag field (or an AF alias number) into a set."""
    flag_type, special, rules = "char", {}, {}   # rules: flag -> (kind, cross, [Affix])
    aliases = []                                  # AF table: alias n (1-based) -> flag set
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [ln.rstrip("\n") for ln in f]

    def flags_of(s):
        if aliases and s.isdigit():
            n = int(s)
            return aliases[n - 1] if 0 < n <= len(aliases) else set()
        return parse_flags(s, flag_type)

    i = 0
    while i < len(lines):
        parts = lines[i].split()
        i += 1
        if not parts or parts[0].startswith("#"):
            continue
        key = parts[0]
        if key == "FLAG":
            flag_type = parts[1]
        elif key == "AF" and len(parts) >= 2 and parts[1].isdigit() and not aliases:
            for _ in range(int(parts[1])):
                aliases.append(parse_flags(lines[i].split()[1], flag_type))
                i += 1
        elif key in ("ONLYINCOMPOUND", "NEEDAFFIX", "FORBIDDENWORD", "NOSUGGEST") and len(parts) > 1:
            special[key] = parts[1]
        elif key in ("PFX", "SFX") and len(parts) >= 4 and parts[2] in ("Y", "N"):
            flag, cross, n = parts[1], parts[2] == "Y", int(parts[3])
            entries = []
            for _ in range(n):
                p = lines[i].split()
                i += 1
                strip = "" if p[2] == "0" else p[2]
                add, _, cont = p[3].partition("/")
                add = "" if add == "0" else add
                cond = p[4] if len(p) > 4 else "."
                rx = re.compile((cond + "$") if key == "SFX" else ("^" + cond)) if cond != "." else None
                entries.append(Affix(strip, add, rx, flags_of(cont) if cont else set()))
            rules[flag] = (key, cross, entries)
    return flags_of, special, rules


def apply(word, kind, a):
    if a.cond is not None and not a.cond.search(word):
        return None
    if kind == "SFX":
        if a.strip and not word.endswith(a.strip):
            return None
        return (word[: len(word) - len(a.strip)] if a.strip else word) + a.add
    if a.strip and not word.startswith(a.strip):
        return None
    return a.add + (word[len(a.strip):] if a.strip else word)


def expand(word, flags, rules, special, out):
    if special.get("ONLYINCOMPOUND") in flags:
        return
    if special.get("NEEDAFFIX") not in flags:
        out.add(word)
    sfx_forms = []   # (form, cross) for prefix cross products
    for fl in flags:
        r = rules.get(fl)
        if not r or r[0] != "SFX":
            continue
        for a in r[2]:
            w = apply(word, "SFX", a)
            if w is None:
                continue
            out.add(w)
            sfx_forms.append((w, r[1]))
            for fl2 in a.cont:   # twofold suffixes
                r2 = rules.get(fl2)
                if r2 and r2[0] == "SFX":
                    for a2 in r2[2]:
                        w2 = apply(w, "SFX", a2)
                        if w2:
                            out.add(w2)
    for fl in flags:
        r = rules.get(fl)
        if not r or r[0] != "PFX":
            continue
        for a in r[2]:
            w = apply(word, "PFX", a)
            if w is None:
                continue
            out.add(w)
            if r[1]:
                for sw, cross in sfx_forms:
                    if cross:
                        w2 = apply(sw, "PFX", a)
                        if w2:
                            out.add(w2)


def load_words(bases=None):
    """bases: paths without extension (…/en-GB/en-GB). Returns a set of word forms."""
    words = set()
    for base in bases or DEFAULT_DICTS:
        flags_of, special, rules = read_aff(base + ".aff")
        with open(base + ".dic", encoding="utf-8", errors="replace") as f:
            next(f)  # entry count
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                entry = line.split()[0]
                word, _, fl = entry.partition("/")
                expand(word, flags_of(fl) if fl else set(), rules, special, words)
    return words


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    bases, words_to_check = (args[:args.index("--")], args[args.index("--") + 1:]) if "--" in args else (None, args)
    ws = load_words(bases or None)
    print(f"{len(ws)} word forms")
    for w in words_to_check:
        print(w, w in ws or w.lower() in ws)
