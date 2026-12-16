This is an ambitious project to create EPUB editions of Lovecraft's *Selected Letters*, volumes 1–5.

It started around 2024 as a manual effort (it took over a year to produce the EPUB for Volume 1), and I hope to give it a boost with the power of AI tools.

This repository contains both the book generation automation scripts and the source files used to create the EPUB editions.

## Downloads

The current release of each volume. Every release lists the corrected misprints and the suspected,
uncorrected ones on its errata pages; all releases are on the [Releases](https://github.com/rockarolla01/lovecraft-selected-letters-epub/releases) page.

| Volume | Letters | Version | Released | EPUB |
|---|---|---|---|---|
| I (1911–1924) | 1–178 | 1.0.0 | 2026-12-16 | [lovecraft_selected_letters_1_v1.0.0.epub](https://github.com/rockarolla01/lovecraft-selected-letters-epub/releases/download/vol1-v1.0.0/lovecraft_selected_letters_1_v1.0.0.epub) |
| II (1925–1929) | 179–359 | — | — | in progress |
| III–V | | | | planned |
<!-- On release, fill in the row (docs/editions.md, "Making a release"), e.g.:
| I (1911–1924) | 1–178 | 1.0.0 | 2026-12-13 | [lovecraft_selected_letters_1_v1.0.0.epub](https://github.com/rockarolla01/lovecraft-selected-letters-epub/releases/download/vol1-v1.0.0/lovecraft_selected_letters_1_v1.0.0.epub) |
-->

The released EPUBs correct the misprints of the printed books. A *NoCorrection* edition, with the
printed text misprints included, can be built from the sources with Python 3.11+: see [Building the NoCorrection edition](docs/editions.md#building-the-nocorrection-edition).

Below is the AI-generated summary of the project.

---

# Lovecraft — Selected Letters: scans → EPUB

A semi-automatic procedure that turns scanned PDFs of H. P. Lovecraft's *Selected Letters*
(Arkham House, vols. 1–5) into proof-read EPUBs. Every doubtful spot — OCR error, original
misprint, or just an unusual word — is decided by a human reviewer.

## Pipeline

1. **Prepare pages:** extract the scans, split spreads, de-warp and deskew (ScanTailor Advanced).
2. **OCR:** two engines (Tesseract + docTR/Surya), keeping each word's position and confidence.
3. **Rebuild text:** paragraphs, rejoined hyphenated words, page anchors, letter structure.
4. **Detect suspects:** engine/scan disagreement, dictionaries plus Lovecraft vocabulary,
   a context language model, a local LLM, consistency across volumes, web lookups (SearXNG).
5. **Review:** a local web page shows the scan crop and suggestions. You choose: fix the
   OCR error, list the misprint as corrected or uncorrected errata, keep it (and add the
   word to the dictionary), or make a custom edit.
6. **Build:** XHTML from Vol. 1 templates, errata pages, nav/NCX, then `epubcheck`.

Vol. 1 (built by hand) is the reference for layout and vocabulary, and the test set for the pipeline.

## Layout (planned)

```
pipeline/     shared scripts (check, build, OCR, review UI, templates)
lexicon/      shared word lists, growing with each volume
volumes/volN/ config.yaml, unpacked EPUB source, OCR text, decisions.yaml
```

PDFs, page images and OCR caches are kept out of git.

## Tools

Python 3.13 with PyMuPDF, Java and epubcheck 5.3.0. Optional: Docker for SearXNG and Ollama.
All tools are free or self-hosted. The full list of tools, fonts and open-source projects used,
with links and licenses, is in [docs/credits.md](docs/credits.md).

## Notes

- Letter numbering runs on across volumes (vol. 2 starts at letter 179).
- Archaic and Lovecraftian spellings are never corrected automatically.
