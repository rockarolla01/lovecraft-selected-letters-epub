---
paths:
  - "lovecraft-selected-letters-*/src/OEBPS/Text/Errata*.xhtml"
  - "lovecraft-selected-letters-*/misprints.md"
---
# Verifying errata lists (all volumes)

Applies whenever `ErrataCorrected.xhtml` / `ErrataUncorrected.xhtml` of any volume are written,
edited or reviewed, and before a volume's errata are called finished. Entry format: the "Errata pages"
section of `docs/epub-conventions.md`. Who decides what: `proofreading.md`.

## 1. Link the page labels, then run the checker

```bash
.venv/Scripts/python -I pipeline/link_errata.py lovecraft-selected-letters-<N>
.venv/Scripts/python -I pipeline/check_errata.py lovecraft-selected-letters-<N> [--notes lovecraft-selected-letters-<N>/misprints.md]
```

`misprints.md` is **optional**: a volume's draft of future errata (suspects not yet decided or not yet
written up). The errata pages are the record; the draft may be missing, incomplete or deleted once its
items are in the lists. Pass `--notes` only when the file exists.

It must report **0 errors**. It checks, per entry: the header names the letter the quoted text is in;
corrected entries are applied in `src/` (corrected form present, misprint gone); uncorrected entries
quote the text as printed; the page matches the `<a id="pageN">` anchors; the page label links to that anchor in the file
that holds it, or to the start of the entry's own letter when the anchor is in an earlier file; no duplicates within or
across the two lists; the format (page label, `⇒`, bold on the misprint only, note style, one `<ul>`
per letter, headers and pages ascending, whitespace, well-formed XML); and, with `--notes`, items in
the working notes that are in neither list.

- **ERROR**: fix it, or show the user. A page mismatch may be a wrong anchor in the text rather than a
  wrong errata page: decide by the scan (`pdf_source/`; find the line with pymupdf) before changing either.
- **WARN "corrected form not found"**: the quote in the entry doesn't match the text: a typo in the
  quote ("on the hil"), a wrong quote, or a different fix in the text. Compare and report.
- **INFO note-only entries** ("comma removed", "closing quote added"): check each by hand in the text.
- **`--notes` warnings** are heuristic. Notes written as "correct form -> misprint", or with Latin
  look-alikes for Cyrillic/Greek letters, show up as false alarms; check each, then move on.

## 2. Check by hand (the script can't)

- **Entries are in order**: the script checks letters and pages ascending, but not the order of entries
  on the **same page**. They must follow the text (e.g. page 171: *millifluous* before *colleqgues*).
  When adding an entry to a page that already has one, find where its text stands relative to the
  others; don't just append it after them.
- **Notes are grammatical and consistent**: inline notes have a lower-case start, no final period, and
  `(<i>note</i>)` with the parentheses outside the `<i>`. Use the right term: spelling is not grammar
  ("Correct spellings", not "Grammatically correct spellings"); "gived" is a verb form (baby talk), not a
  spelling. Inline notes are one short clause; anything longer goes into an `errataNote` block of full
  sentences (capital letter, final period), as in `docs/epub-conventions.md`.
- **The comment matches what was done**: e.g. "comma removed" must not describe a comma *replaced* by a period.
- **Uncorrected entries** are `misprint-in-context ⇒ <i>note</i>`, with the suggested reading inside the
  note ("perhaps "gave"; …"), and the text in `src/` left exactly as printed.
- **Moving an entry between lists** changes the text too: Corrected → Uncorrected means restoring the printed
  form in `Section*.xhtml`; Uncorrected → Corrected means applying the fix. Update `misprints.md` to match, if it exists.
- **Archaisms** (*situate*, *develope*, *millenium*, …) belong in Uncorrected or nowhere, never silently
  "corrected" (`proofreading.md`).
- **Book-wide normalisations** that change printed text (e.g. *a. m. → a.m.*) get one entry in a
  `Throughout the book` group at the top of `ErrataCorrected.xhtml`, with no page span.
- **`misprints.md`, if present, agrees with the lists**: printed forms checked against the scan (*"Brown, Rhythms"*, not
  "Rhythm"); items deliberately excluded are marked so ("shouldn't be mentioned", "won't fix").
- **Doubtful quotes or pages**: confirm against the scan's text layer, not from memory.

## 3. Report

Give the user a list of the findings (file:line, what's wrong, the proposed fix) and wait for their
decision before changing book text. Only formatting and markup fixes in the errata pages themselves may be
applied without asking when the user has asked for the lists to be fixed.
