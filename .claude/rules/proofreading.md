# Proof-reading policy (applies to all text work)

- **The user decides every correction.** Tools only *flag* suspects and *suggest* fixes. Never
  silently change book text, except for unambiguous technical artifacts: ligatures, quote/dash
  normalisation, digits inside words, stray symbols, broken markup.
- **Never "fix" Lovecraft's spelling.** Archaic and British forms are deliberate: *shew, compleat,
  connexion, favour, recognise, technic, 'tis, millenium/milenniums*, 18th-century affectations,
  Latinisms, and coined names (Cthulhu, Yog-Sothoth, Kadath, Celephaïs, Kalem Club, Theobaldus, …).
  `lexicon/custom.dic` and the Vol. 1 text are the trusted vocabulary.
- Distinguish **OCR errors** (the scan says X, OCR read Y: fix silently) from **printer's
  misprints** (the book itself says X). A misprint is either corrected *and* listed in
  `ErrataCorrected.xhtml`, or left as printed and listed in `ErrataUncorrected.xhtml`.
  Every correction of the original goes into one of the two lists.
- Real-word misprints are the hard case and the most valuable to catch (Vol. 1 examples from
  `misprints.md`: *is→in, use→us, by→be, has→hast, 1887→1897*).
- Old-style numerals in the scans: `1` looks like `I` (e.g. "I 7 29", "1 o Barnes St.", "Octr. 1 5").
  Repair digits in dates and addresses only.
- Web lookups for doubtful words send **only the word** (plus "Lovecraft"), never book passages.
