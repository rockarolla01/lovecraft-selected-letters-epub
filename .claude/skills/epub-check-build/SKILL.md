---
name: epub-check-build
description: Validate and build a volume's EPUB - runs the structure check, regenerates toc.ncx if asked, zips the unpacked source in epub_files.txt order, and runs epubcheck. Use after any edit to EPUB sources or when the user asks to build, rebuild, check, or validate a volume.
---

# Check and build a volume's EPUB

Argument: the volume number (default 1). Folders: `lovecraft-selected-letters-<N>/`, source
`src/` (inside the volume folder), first letter number: 1 for Vol. 1, 179 for Vol. 2 (later volumes:
the last letter of the previous volume + 1; read it from that volume's last `Section*.xhtml`).

Run from the repo root in Git Bash:

1. If `nav.xhtml` changed (or `check_epub.py` reports an NCX mismatch), regenerate the NCX:
   `.venv/Scripts/python -I pipeline/gen_ncx.py lovecraft-selected-letters-<N>/src`
2. Structure check:
   `.venv/Scripts/python -I pipeline/check_epub.py lovecraft-selected-letters-<N>/src --first-letter <FIRST>`
   Stop and report if there are any ERROR lines. Known accepted WARN for Vol. 1: roman page gap xviii→xxi.
   Then the errata check (skip if the volume has no errata pages yet):
   `.venv/Scripts/python -I pipeline/check_errata.py lovecraft-selected-letters-<N>`
   Report its ERROR and WARN lines; see `.claude/rules/errata.md` for what they mean.
   Then the font coverage check (every character of the text must be in the embedded fonts):
   `.venv/Scripts/python -I pipeline/make_fonts.py lovecraft-selected-letters-<N>/src --check-only`
   If it lists missing characters, rebuild the fonts with the same command without `--check-only`
   and report its output; if that says "from EB Garamond:" with anything but `-`, tell the user
   (glyphs, possibly the whole Greek alphabet, now come from the fallback font; see `docs/fonts.md`).
3. Build:
   `cd lovecraft-selected-letters-<N> && ../.venv/Scripts/python -I ../pipeline/build_epub.py src lovecraft_selected_letters_<N>.epub --order epub_files.txt`
   Any "not in order list" or "listed but not found" warning means `epub_files.txt` needs updating;
   report it.
4. Validate (still inside the volume folder): `java -jar ../tools/epubcheck-5.3.0/epubcheck.jar lovecraft_selected_letters_<N>.epub`
   (epubcheck is not in git; if `tools/epubcheck-5.3.0/` is missing, tell the user to download it from
   https://github.com/w3c/epubcheck/releases and unpack it there).
   The expected result is `0 fatals / 0 errors / 0 warnings`.
5. **Release build** (only when the user asks for a release; needs
   `lovecraft-selected-letters-<N>/release.toml`, see `docs/editions.md`, "Making a release"). Still
   inside the volume folder:
   - `../.venv/Scripts/python -I ../pipeline/build_epub.py src . --order epub_files.txt --release release.toml`
   - epubcheck on `lovecraft_selected_letters_<N>_v<version>.epub` (expected: no errors or warnings);
   - rebuild it and compare `sha256sum`: the hashes must be identical;
   - `../.venv/Scripts/python -I ../pipeline/make_edition.py .` must still succeed, even though the
     NoCorrection edition is not released (any ERROR means an errata entry can't be reverted: report it,
     see `check_errata.py`).
   Only the default edition is published; the user uploads it to GitHub Releases by hand.
   **NoCorrection**, only when the user asks for it: after `make_edition.py`,
   `../.venv/Scripts/python -I ../pipeline/build_epub.py build/NoCorrection/src . --order build/NoCorrection/epub_files.txt --release release.toml`,
   epubcheck on `..._NoCorrection.epub`, and
   `../.venv/Scripts/python -I ../pipeline/make_fonts.py build/NoCorrection/src --check-only`.
   Don't run `check_epub.py` text checks on the NoCorrection source: its restored misprints warn by design.
6. Report: errors and warnings from each step, the epub size(s), and the epub path(s). Built `.epub`
   files and `build/` are ignored by git, so don't commit them.

If `.venv` is missing: `python -m venv .venv && .venv/Scripts/python -m pip install pymupdf`.
