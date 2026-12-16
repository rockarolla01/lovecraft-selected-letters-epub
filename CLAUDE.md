# Lovecraft — Selected Letters → EPUB

Builds proof-read EPUBs of H. P. Lovecraft, *Selected Letters* (Arkham House, vols. 1–5) from
scanned PDFs. Vol. 1 was made by hand (Sigil) and is the **reference** for layout, CSS, structure
and vocabulary. Vols. 2–5 are to be produced by a semi-automatic pipeline
(OCR → suspect detection → human review → EPUB), still under development.

Read before starting work:
- @docs/plan.md: the agreed procedure, phases, and **current status / next steps**
- @docs/sources.md: what each source PDF actually contains (resolution, curvature, quirks)
- @docs/epub-conventions.md: the Vol. 1 EPUB structure every generated volume must follow
- docs/fonts.md: why Vollkorn, how its files are built, font pitfalls (read before touching fonts)
- docs/howto.md: build the EPUB, unpack a Sigil-edited EPUB back into `src/`, merge the text into one file

## Repository layout

```
lovecraft-selected-letters-1/        Vol. 1 (letters 1–178)
  src/                               unpacked EPUB source (mimetype, META-INF/, OEBPS/), tracked in git
  epub_files.txt                     zip order for the build
  release.toml                       version, date, changelog, NoCorrection BookId (docs/editions.md)
  errata_overrides.toml              errata entries the NoCorrection edition can't revert from their own text
  build/                             NoCorrection edition source (make_edition.py), NOT in git (ignored)
  misprints.md                       OPTIONAL draft of future errata (may be absent; the Errata*.xhtml pages are the record)
  pdf_source/, *.epub                NOT in git (ignored)
lovecraft-selected-letters-2/        Vol. 2 (letters start at 179)
  draft.txt                          hand-typed start of the Vol. 2 text
  pdf_source/                        NOT in git
pipeline/                            Python tools shared by all volumes (see below)
scripts/                             PowerShell wrappers for the pipeline tools, per volume number
                                     (build, check_epub, extract_epub, merge_epub, merge_text; see docs/howto.md)
lexicon/words.txt                    Lovecraft-specific words (spell-check whitelist), shared by all
                                     volumes; one word per line; master copy, import into Sigil's user dictionary
tools/epubcheck-5.3.0/               EPUB validator shared by all volumes, NOT in git (ignored)
fonts_cache/                         font sources downloaded by pipeline/make_fonts.py, NOT in git (ignored)
assets/                              Sigil/epub tips (epub_tips.txt), Sigil section template
```

The README's "volumes/volN" layout is *planned*, not done. Don't restructure without asking.

## Commands (run from the repo root; Windows, Git Bash)

```bash
.venv/Scripts/python -I pipeline/check_epub.py lovecraft-selected-letters-1/src [--first-letter 179]
.venv/Scripts/python -I pipeline/check_errata.py lovecraft-selected-letters-1 [--notes lovecraft-selected-letters-1/misprints.md]
.venv/Scripts/python -I pipeline/link_errata.py lovecraft-selected-letters-1   # errata page labels -> links to page anchors (or to the letter's start)
.venv/Scripts/python -I pipeline/gen_ncx.py   lovecraft-selected-letters-1/src   # after nav.xhtml changes
cd lovecraft-selected-letters-1 && ../.venv/Scripts/python -I ../pipeline/build_epub.py \
    src lovecraft_selected_letters_1.epub --order epub_files.txt
java -jar ../tools/epubcheck-5.3.0/epubcheck.jar lovecraft_selected_letters_1.epub
../.venv/Scripts/python -I ../pipeline/make_edition.py .   # NoCorrection edition (errata reverted) -> build/NoCorrection/; docs/editions.md
../.venv/Scripts/python -I ../pipeline/build_epub.py src . --order epub_files.txt --release release.toml   # release build: version/date stamped, lovecraft_selected_letters_1_v<ver>.epub
../.venv/Scripts/python -I ../pipeline/extract_pdf_images.py "pdf_source/<file>.pdf" work/scan01/raw [--pages 1-10] [--force]   # page photos out losslessly, for ScanTailor
../.venv/Scripts/python -I ../pipeline/render_pdf_pages.py "pdf_source/<file>.pdf" work/scan01/raw [--dpi 400] [--pages 1-10] [--force]   # render whole pages to grayscale PNG (Vol. 2: vector glyphs, no photos)
../.venv/Scripts/python -I ../pipeline/images_to_pdf.py work/scan01/full_processing/src/out "pdf_source/<name> dewarped.pdf" [--scale 1]   # ScanTailor TIFFs -> one grayscale PDF (default 300 dpi)
../.venv-ocr/Scripts/python -I ../pipeline/ocr_pages.py work/scan01/test/out work/scan01/test/ocr [--engines tess_eng,tess_eng_best,doctr]   # OCR venv: see docs/ocr-setup.md
../.venv-ocr/Scripts/python -I ../pipeline/compare_ocr.py src work/scan01/test/ocr [--report diffs.md]   # WER/CER per page vs the EPUB text
../.venv-ocr/Scripts/python -I ../pipeline/find_epub_diffs.py src work/scan01/test/ocr   # engines agree, EPUB differs -> epub_diffs.md
../.venv/Scripts/python -I ../pipeline/extract_epub.py lovecraft_selected_letters_1.epub src   # after Sigil; REPLACES src/
../.venv/Scripts/python -I ../pipeline/merge_epub.py src merged_output.txt --order epub_files.txt
../.venv/Scripts/python -I ../pipeline/merge_text.py src merged_text.txt [--markers]   # plain text, no tags
.venv/Scripts/python -I pipeline/curly_quotes.py lovecraft-selected-letters-1/src [--write]   # straight -> curly quotes; reports doubtful ones
.venv/Scripts/python -I pipeline/nbsp.py lovecraft-selected-letters-1/src [--report nbsp.md] [--write]   # no-break spaces (initials, titles, St., dot runs); dry run without --write
.venv/Scripts/python -I -m unittest discover -s pipeline/tests -v   # unit tests (stdlib unittest; pipeline/tests/)
.venv/Scripts/python -I pipeline/lexicon_check.py lovecraft-selected-letters-1/src [--report unknown.md] [--errata] [--known-from <other src>]   # unknown words (Calibre's en-GB/en-US Hunspell + lexicon/words.txt); --errata: recall on the errata
.venv-ocr/Scripts/python -I pipeline/mlm_check.py lovecraft-selected-letters-1/src [--report mlm.md] [--tsv scores.tsv [--reuse]] [--errata] [--threshold 5]   # real-word misprints: masked LM (RoBERTa, GPU, ~50 min per volume) finds a likelier word one edit away; --reuse: re-report from the saved scores; --errata: recall on the errata
.venv/Scripts/python -I pipeline/inspect_pdf.py <file.pdf>...   # page count, image resolution, text-layer sample
.venv/Scripts/python -I pipeline/optimize_images.py lovecraft-selected-letters-1/src [--dry-run]   # downscale/recompress images
.venv/Scripts/python -I pipeline/make_fonts.py lovecraft-selected-letters-1/src [--check-only]   # (re)build embedded Vollkorn .otf fonts; --check-only: report text chars the fonts lack
```

The `/epub-check-build` skill runs the whole check → build → epubcheck sequence.
If `.venv` is missing: `python -m venv .venv && .venv/Scripts/python -m pip install pymupdf pillow fonttools cffsubr skia-pathops`.

## Environment

- Windows 11, Python 3.13, Java 21, Calibre, WSL, Docker. GPU: GTX 1660 Ti, 6 GB.
  The user also has VPSs (GPU availability unknown; ask before relying on one).
- epubcheck 5.3.0 lives in `tools/epubcheck-5.3.0/` (download from https://github.com/w3c/epubcheck/releases if missing).
- Not installed yet: Tesseract, ImageMagick, ScanTailor, Ollama, SearXNG.
- **No `zip` in Git Bash**: build EPUBs with `pipeline/build_epub.py`.
- **`git push` fails with an SSL error** under the default openssl backend. Use
  `git -c http.sslBackend=schannel push ...`.
- `sed -i` in Git Bash rewrites CRLF files as LF. Git normalises them (autocrlf=input), so diffs
  stay small, but use Python with `newline=""` when line endings matter (e.g. `epub_files.txt`).
- Python stdout is cp1251 by default: `sys.stdout.reconfigure(encoding="utf-8")` when printing book text.
- The Bash tool fails on commands containing any non-ASCII character (Cyrillic file names, `⇒`, `–`, Greek).
  Put such strings in a Python script file (or use `\u` escapes), or use PowerShell.

Rules that always apply are in `.claude/rules/` (proof-reading policy, git workflow, EPUB source editing,
errata verification).
