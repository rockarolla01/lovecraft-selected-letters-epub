#!/usr/bin/env python3
"""Derive the NoCorrection edition of a volume from its src/ (docs/editions.md).

Usage:
    python pipeline/make_edition.py <volume-dir> [--out DIR]

<volume-dir> holds src/, epub_files.txt, errata_overrides.toml and release.toml (e.g.
lovecraft-selected-letters-1).
The edition is written to <volume-dir>/build/NoCorrection/ (src/ + epub_files.txt), ready for
build_epub.py; that folder is deleted and rebuilt on every run. src/ itself is never changed.

  1. every entry of ErrataCorrected.xhtml is reverted in the text: from the entry's own text, or
     from its record in errata_overrides.toml (check_errata.py validates both on src/);
  2. the corrected entries move, unchanged, to a section "Misprints not corrected in this
     edition" at the top of ErrataUncorrected.xhtml; ErrataCorrected.xhtml keeps only a remark;
  3. content.opf: schema:bookEdition, an edition sentence before dc:description, and the
     edition's own BookId ([editions.NoCorrection] book_id in release.toml), also in toc.ncx;
  4. Text/EbookInfo.xhtml (if present): the edition's name and note.

Then the result is checked: every reverted entry's printed phrase is in its file, and no
corrected form of a book-wide override is left outside the errata pages.

Exit code 1 (and nothing written) if any entry can't be reverted.
"""
import argparse
import os
import re
import shutil
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_errata as ce  # noqa: E402
import errata_lib  # noqa: E402

EDITION = "NoCorrection"
CORRECTED, UNCORRECTED = "ErrataCorrected.xhtml", "ErrataUncorrected.xhtml"
SECTION_ID = "not-corrected"
SECTION_TITLE = "Misprints not corrected in this edition"
REMARK = (f'This is the {EDITION} edition: its text keeps the wording of the printed book, misprints '
          f'included. The misprints corrected in the default edition are listed under '
          f'<a href="{UNCORRECTED}#{SECTION_ID}">{SECTION_TITLE}</a>.')
INTRO = ("The text of this edition keeps these misprints as printed. "
         "⇒ shows the reading of the default edition, where they are corrected.")
SUSPECTED_TITLE = "Suspected errata"
DESCRIPTION = (f"{EDITION} edition: the text keeps the wording of the printed book, misprints included; "
               "they are listed with their corrections on the errata pages.")
INFO_PAGE = "EbookInfo.xhtml"
EDITION_NOTE = (f"In this edition the text keeps the wording of the printed book, misprints included. "
                f'The misprints corrected in the default edition are listed, with their corrections, under '
                f'<a href="{UNCORRECTED}#{SECTION_ID}">{SECTION_TITLE}</a>; other suspected errors under '
                f'<a href="{UNCORRECTED}">Suspected errata (uncorrected)</a>.')


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def split_errata_page(raw):
    """-> (head up to and including <h1>…</h1>, groups/sections after it, tail from the container's
    closing </div>)."""
    m = re.search(r"<h1>.*?</h1>\n?", raw, re.S)
    end = raw.rindex("</div>", 0, raw.rindex("</body>"))
    return raw[:m.end()], raw[m.end():end], raw[end:]


def errata_pages(corr_raw, unc_raw):
    """The two errata pages of the edition."""
    c_head, c_body, c_tail = split_errata_page(corr_raw)
    u_head, u_body, u_tail = split_errata_page(unc_raw)
    nl = "\r\n" if "\r\n" in corr_raw else "\n"
    corrected = c_head + f"    <p>{REMARK}</p>{nl}  " + c_tail
    groups = c_body.strip("\r\n").rstrip()
    suspected = u_body.strip("\r\n").rstrip()
    uncorrected = (u_head
                   + f'    <h2 id="{SECTION_ID}">{SECTION_TITLE}</h2>{nl}'
                   + f"    <p>{INTRO}</p>{nl}"
                   + groups + nl
                   + f"    <h2>{SUSPECTED_TITLE}</h2>{nl}"
                   + suspected + nl + "  " + u_tail)
    return corrected, uncorrected


def edition_book_id(volume_dir):
    """The edition's BookId from release.toml ([editions.NoCorrection] book_id)."""
    path = os.path.join(volume_dir, "release.toml")
    with open(path, "rb") as f:
        rel = tomllib.load(f)
    book_id = rel.get("editions", {}).get(EDITION, {}).get("book_id")
    if not book_id or not re.fullmatch(r"urn:uuid:[0-9a-f-]{36}", book_id):
        raise ValueError(f'{path}: no [editions.{EDITION}] book_id = "urn:uuid:…"')
    return book_id


def edition_metadata(opf, new_id):
    """schema:bookEdition, the edition sentence before dc:description, the edition's BookId.
    -> (opf, old id, new id)"""
    m = re.search(r'(<dc:identifier id="BookId">)(urn:uuid:[0-9a-f-]+)(</dc:identifier>)', opf)
    if not m:
        raise ValueError("content.opf: no <dc:identifier id=\"BookId\">urn:uuid:…")
    old_id = m.group(2)
    if old_id == new_id:
        raise ValueError(f"release.toml: the {EDITION} book_id is the default edition's BookId")
    opf = opf[:m.start(2)] + new_id + opf[m.end(2):]
    if "<dc:description>" in opf:
        opf = opf.replace("<dc:description>", f"<dc:description>{DESCRIPTION}\n\n", 1)
    else:
        opf = re.sub(r"(\s*)(<dc:title>)", rf"\1<dc:description>{DESCRIPTION}</dc:description>\1\2", opf, count=1)
    opf = re.sub(r"(<dc:title>.*?</dc:title>)(\s*)",
                 rf'\1\2<meta property="schema:bookEdition">{EDITION}</meta>\2', opf, count=1)
    return opf, old_id, new_id


def edition_info(page):
    """The edition's name and note on the "About this e-book" page."""
    for elem_id, inner in (("ebook-edition", EDITION), ("ebook-edition-note", EDITION_NOTE)):
        pat = re.compile(rf'(<(\w+)\b[^>]*\bid="{elem_id}"[^>]*>)(.*?)(</\2>)', re.S)
        if len(pat.findall(page)) != 1:
            raise ValueError(f'{INFO_PAGE}: needs exactly one element with id="{elem_id}"')
        page = pat.sub(lambda m: m.group(1) + inner + m.group(4), page, count=1)
    return page


def verify(volume_dir, out_text_dir, order, groups, book):
    """Problems in the written edition: printed phrases missing, corrected forms left over."""
    problems = []
    overrides = errata_lib.load_overrides(volume_dir)
    texts = {}
    for name in order:
        if name not in (CORRECTED, UNCORRECTED):
            texts[name] = errata_lib.XText(read(os.path.join(out_text_dir, name)))
    for header, _, _, items, _ in groups:
        num = ce.letter_number(header)
        own = book.letters.get(num) if num else ce.FRONT_HEADERS.get(header)
        for line, body, attrs in items:
            if attrs.get("id") in overrides:
                continue
            d = ce.parse_item(body)
            phrases = errata_lib.entry_phrases(d["left_html"], d["right_html"])
            if phrases and not texts[own].find(errata_lib.norm(phrases[1]), any_case_first=True):
                problems.append(f"{CORRECTED}:{line} [{header}]: printed phrase {phrases[1]!r} not in {own}")
    oebps = os.path.dirname(out_text_dir)
    others = {}
    for d, _, fs in os.walk(oebps):
        for f in fs:
            if f.endswith((".xhtml", ".ncx", ".opf")) and f not in (CORRECTED, UNCORRECTED):
                others[os.path.relpath(os.path.join(d, f), oebps).replace(os.sep, "/")] = read(os.path.join(d, f))
    for eid, rec in overrides.items():
        for corrected, _ in rec.get("replace", []):
            left = [n for n, raw in sorted(others.items()) if corrected in raw]
            if left:
                problems.append(f"{eid}: {corrected!r} still in {', '.join(left)}")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("volume_dir")
    ap.add_argument("--out", help=f"output folder (default: <volume-dir>/build/{EDITION})")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    vol = args.volume_dir
    src = os.path.join(vol, "src")
    text_dir = os.path.join(src, "OEBPS", "Text")
    order_file = os.path.join(vol, "epub_files.txt")
    out = args.out or os.path.join(vol, "build", EDITION)
    order = [os.path.basename(l.strip()) for l in open(order_file, encoding="utf-8")
             if l.strip().endswith(".xhtml") and "/Text/" in l.replace("\\", "/")]

    try:
        new_id = edition_book_id(vol)
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        sys.exit(1)
    book = ce.Book(text_dir, order)
    _, _, groups = ce.parse_errata(os.path.join(text_dir, CORRECTED))
    edits, problems, planned = ce.revert_plan(vol, text_dir, order, groups, book)
    for level, where, msg in problems:
        print(f"{level:5} {where}: {msg}")
    if any(level == "ERROR" for level, _, _ in problems):
        print("Nothing written: fix the errors (run pipeline/check_errata.py).")
        sys.exit(1)

    oebps = os.path.join(src, "OEBPS")
    new_files = {}
    for rel, es in sorted(edits.items()):
        try:
            new_files[rel] = errata_lib.apply_edits(read(os.path.join(oebps, rel)), es)
        except ValueError as e:
            print(f"ERROR {rel}: {e}")
            sys.exit(1)
    corr, unc = errata_pages(read(os.path.join(text_dir, CORRECTED)), read(os.path.join(text_dir, UNCORRECTED)))
    new_files["Text/" + CORRECTED], new_files["Text/" + UNCORRECTED] = corr, unc
    opf_rel = "content.opf"
    new_files[opf_rel], old_id, new_id = edition_metadata(new_files.get(opf_rel)
                                                          or read(os.path.join(oebps, opf_rel)), new_id)
    if os.path.exists(os.path.join(text_dir, INFO_PAGE)):
        new_files["Text/" + INFO_PAGE] = edition_info(read(os.path.join(text_dir, INFO_PAGE)))
    for d, _, fs in os.walk(oebps):         # the NCX's dtb:uid must match the BookId
        for f in fs:
            if f.endswith(".ncx"):
                rel = os.path.relpath(os.path.join(d, f), oebps).replace(os.sep, "/")
                ncx = new_files.get(rel) or read(os.path.join(oebps, rel))
                if old_id in ncx:
                    new_files[rel] = ncx.replace(old_id, new_id)

    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(src, os.path.join(out, "src"))
    shutil.copy2(order_file, os.path.join(out, "epub_files.txt"))
    out_oebps = os.path.join(out, "src", "OEBPS")
    for rel, text in new_files.items():
        write(os.path.join(out_oebps, rel), text)

    n_edits = sum(len(es) for es in edits.values())
    print(f"{EDITION}: {planned} entries reverted, {n_edits} places in {len(edits)} files -> {out}")
    bad = verify(vol, os.path.join(out_oebps, "Text"), order, groups, book)
    for p in bad:
        print(f"ERROR {p}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
