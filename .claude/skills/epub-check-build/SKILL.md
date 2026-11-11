---
name: epub-check-build
description: Validate and build a volume's EPUB - runs the structure check, regenerates toc.ncx if asked, zips the unpacked source in epub_files.txt order, and runs epubcheck. Use after any edit to EPUB sources or when the user asks to build, rebuild, check, or validate a volume.
---

# Check and build a volume's EPUB

Argument: the volume number (default 1). Folders: `lovecraft-selected-letters-<N>/`, source
`lovecraft_selected_letters_<N>/`, first letter number: 1 for Vol. 1, 179 for Vol. 2 (later volumes:
the last letter of the previous volume + 1; read it from that volume's last `Section*.xhtml`).

Run from the repo root in Git Bash:

1. If `nav.xhtml` changed (or `check_epub.py` reports an NCX mismatch), regenerate the NCX:
   `.venv/Scripts/python -I pipeline/gen_ncx.py lovecraft-selected-letters-<N>/lovecraft_selected_letters_<N>`
2. Structure check:
   `.venv/Scripts/python -I pipeline/check_epub.py lovecraft-selected-letters-<N>/lovecraft_selected_letters_<N> --first-letter <FIRST>`
   Stop and report if there are any ERROR lines. Known accepted WARN for Vol. 1: roman page gap xviii→xxi.
3. Build (never use `build.sh`: there is no `zip` here, and it deletes the old epub first):
   `cd lovecraft-selected-letters-<N> && ../.venv/Scripts/python -I ../pipeline/build_epub.py lovecraft_selected_letters_<N> lovecraft_selected_letters_<N>.epub --order epub_files.txt`
   Any "not in order list" or "listed but not found" warning means `epub_files.txt` needs updating;
   report it.
4. Validate: `java -jar epubcheck-5.3.0/epubcheck.jar lovecraft_selected_letters_<N>.epub`
   (only `lovecraft-selected-letters-1/` has the epubcheck folder; use a relative path from other volumes).
   The expected result is `0 fatals / 0 errors / 0 warnings`.
5. Report: errors and warnings from each step, the epub size, and the epub path. The built `.epub`
   is ignored by git, so don't commit it.

If `.venv` is missing: `python -m venv .venv && .venv/Scripts/python -m pip install pymupdf`.
