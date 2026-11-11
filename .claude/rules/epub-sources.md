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
  Both must report 0 errors.
- The user also edits these files in Sigil. Expect Sigil-style formatting and don't reformat whole files.
