---
paths:
  - "lovecraft-selected-letters-*/lovecraft_selected_letters_*/**"
  - "lovecraft-selected-letters-*/epub_files.txt"
---
# Editing unpacked EPUB sources

- Follow `docs/epub-conventions.md`: file naming, letter template, CSS classes, page anchors, errata format.
- **CSS cleanup is "code-only" for now.** Fix broken or unused things, but do not merge or restyle
  similar classes (e.g. the `letterSignature*` family). The user decides that after testing on
  PocketBook and Onyx readers.
- Per-line `style="margin-right: Nem"` on signature lines is intentional positioning; leave it inline.
- Do not invent CSS classes. Every class used must be defined in `stylesheet.css` (except the semantic
  hooks `footnoteAnchor`, `footnoteLink`).
- `toc.ncx` is generated: after changing `nav.xhtml`, run `pipeline/gen_ncx.py`. Never hand-edit it.
- New files must be added to `content.opf` (manifest, plus spine if readable) **and** to `epub_files.txt`.
- After any change, run `check_epub.py` and the epubcheck build (the `/epub-check-build` skill).
  Both must report 0 errors. Read every WARN: each one is either fixed or known and accepted
  (the accepted ones are listed in `docs/plan.md`, open questions).

## Source hygiene (checked by `check_epub.py`)

- Letter template: `SectionNNNN.xhtml` = letter NNNN; one `<h1 class="letterTitle">` with plain text;
  `<title>` = h1; `div.textBody` directly in `<body>`, holding `div.letterHeadingsBlock`.
- Contents entries (`ol.contentLettersList`) in letter order; each links to its letter's file;
  recipient = h1 (group letters: up to the parenthesis); date year/day in the letter heading;
  page number = the page where the h1 stands. A mismatch is a printer's or a transcription error:
  check the scan, then fix (and errata if the book is wrong).
- No `<!-- -->` comments in xhtml/opf/ncx. No empty template elements (an empty
  `letterSalutation` or a spacer `<p>` with only a margin): leave the element out instead.
  No empty `<i>`/`<b>`/`<span>`, no `</i><i>` splits.
- Characters: no look-alike letters from another alphabet inside a word (Cyrillic `о р у` in
  "copy"; an ERROR), no combining marks, no NBSP, soft hyphen, zero-width or replacement characters.
  Other non-letter symbols must be in `ALLOWED_SYMBOLS`; add a new one there only when the book
  really prints it. Errata pages are exempt from the mixed-alphabet check (they quote misprints).
- Spacing: no space before `, ; : ? !`, no double spaces, no `--`, ellipses spaced `. . .` as the
  book prints them. Lovecraft's own `! ! !` or `?&%$:()` are accepted WARNs.
- Curly quotes only (`“ ” ‘ ’`); a straight `"` or `'` in text is a WARN.
- Balanced `()`, `[]` and `“”` per paragraph outside verse; quotations running over several
  paragraphs are accepted WARNs.
- Letter headings: digits must not be split or mixed with `I`/`l`/`O` (old-style numerals, see
  the proof-reading rules).
- The user also edits these files in Sigil. Expect Sigil-style formatting and don't reformat whole files.
