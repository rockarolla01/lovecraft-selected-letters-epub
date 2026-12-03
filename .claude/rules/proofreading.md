# Proof-reading policy (applies to all text work)

- **The user decides every correction.** Tools only *flag* suspects and *suggest* fixes. Never
  silently change book text, except for unambiguous technical artifacts: ligatures, quote/dash
  normalisation, digits inside words, stray symbols, broken markup.
- **Never "fix" Lovecraft's spelling.** Archaic and British forms are deliberate: *shew, compleat,
  connexion, favour, recognise, technic, 'tis*, 18th-century affectations,
  Latinisms, and coined names (Cthulhu, Yog-Sothoth, Kadath, Celephaïs, Kalem Club, Theobaldus, …).
  `lexicon/custom.dic` and the Vol. 1 text are the trusted vocabulary.
- Distinguish **OCR errors** (the scan says X, OCR read Y: fix silently) from **printer's
  misprints** (the book itself says X). A misprint is either corrected *and* listed in
  `ErrataCorrected.xhtml`, or left as printed and listed in `ErrataUncorrected.xhtml`.
  Every correction of the original goes into one of the two lists.
- Real-word misprints are the hard case and the most valuable to catch (Vol. 1 examples from
  `ErrataCorrected.xhtml`: *is→in, use→us, by→be, has→hast, 1887→1897*).
- Old-style numerals in the scans: `1` looks like `I` (e.g. "I 7 29", "1 o Barnes St.", "Octr. 1 5").
  Repair digits in dates and addresses only.
- Web lookups for doubtful words send **only the word** (plus "Lovecraft"), never book passages.

## Claude as the third vote (OCR engines disagree)

Bulk OCR stays with the engines (Tesseract, docTR). Where they disagree with each other on a passage
(e.g. the "Disputed" section of `find_epub_diffs.py`'s report), Claude reads the scan crop itself and
gives an independent reading. It is a vote, not a decision: the user decides every item.

- **Read the crop before looking at the engines' readings** (and before the EPUB form, where possible),
  so they don't bias the reading. Zoom in (2×) on doubtful letters, accents and Greek.
- **Transcribe exactly what is printed**: archaic spellings, misprints, accents and breathings as they
  are. Never "fix" anything in the reading.
- Give a **confidence**: clear / likely / can't tell. Say "can't tell" rather than guess.
- Check the errata lists before reporting a misprint: many are already listed.
- Report each batch as a table with the columns **# · Letter · Page (image) · EPUB · Engines · Printed
  (Claude's reading) · Confidence · Note**. The Letter column is the letter number (or Contents,
  Preface, plate, …), as the errata are grouped by letter. Flag likely misprints for ErrataCorrected /
  ErrataUncorrected and EPUB transcription slips separately.
- Most disputed items are noise: show-through from the back of the page, page numbers, plate
  captions, symbols the comparison drops (fractions, dashes, `?&%$`). Say so briefly and move on.
- Never write a reading into the book text; corrections follow the user's decision and the rules above.
