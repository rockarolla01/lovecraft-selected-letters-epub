# How to: build, extract, merge

Each volume folder (`lovecraft-selected-letters-<N>/`) holds the unpacked EPUB in `src/` and the
zip order in `epub_files.txt`. The commands below run from inside that folder in Git Bash
(Vol. 1 shown). If `.venv` is missing, see `CLAUDE.md`.

## Build the EPUB from `src/`

Quickest way, from the repo root in PowerShell:

```powershell
.\build.ps1 1      # build Vol. 1; run without a number to be asked for one
```

It deletes the old `.epub`, rebuilds it, and waits for a key press before exiting (so a
double-clicked window stays open). If Windows blocks the script, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or start it with
`powershell -ExecutionPolicy Bypass -File .\build.ps1 1`. It only builds; for the structure check
and epubcheck use the commands below or the `/epub-check-build` skill.

Or by hand, in Git Bash:

```bash
cd lovecraft-selected-letters-1
../.venv/Scripts/python -I ../pipeline/build_epub.py src lovecraft_selected_letters_1.epub --order epub_files.txt
java -jar ../tools/epubcheck-5.3.0/epubcheck.jar lovecraft_selected_letters_1.epub
```

The `/epub-check-build` skill runs the structure check, this build and epubcheck in one go.
The `.epub` is not tracked in git. Nor is epubcheck: if `tools/epubcheck-5.3.0/` is missing,
download it from https://github.com/w3c/epubcheck/releases and unpack it there.

## Edit in Sigil and bring the changes back into `src/`

1. Build the EPUB (above) and open it in Sigil.
2. Edit, then save the `.epub` in Sigil.
3. Unpack it over `src/`:

   ```bash
   ../.venv/Scripts/python -I ../pipeline/extract_epub.py lovecraft_selected_letters_1.epub src
   ```

   This **replaces** everything in `src/` with the contents of the `.epub`. The file is checked
   first, so `src/` is left untouched if it isn't a valid EPUB.
4. Check what changed with `git status` and `git diff`. Files that Sigil removed show as deleted,
   new ones as untracked. If you added, removed or renamed files, update `epub_files.txt` to match.
   The build warns about anything missing from it.

## Merge the book into one text file

```bash
../.venv/Scripts/python -I ../pipeline/merge_epub.py src merged_output.txt --order epub_files.txt
```

This joins every text file in `src/` (XHTML, OPF, NCX, CSS; images and fonts skipped) in
`epub_files.txt` order, with the markup kept. Use it to search or spell-check the whole book at once.
`merged*.txt` is not tracked in git.
