# How to: build, extract, merge

Each volume folder (`lovecraft-selected-letters-<N>/`) holds the unpacked EPUB in `src/` and the
zip order in `epub_files.txt`. The commands below run from inside that folder in Git Bash
(Vol. 1 shown). If `.venv` is missing, see `CLAUDE.md`.

## Build the EPUB from `src/`

Quickest way, from the repo root in PowerShell:

```powershell
.\scripts\build.ps1 1      # build Vol. 1; run without a number to be asked for one
```

It deletes the old `.epub` and rebuilds it. It only builds; for epubcheck use the commands below
or the `/epub-check-build` skill.

`scripts\` holds PowerShell wrappers around the `pipeline\` tools. Each takes the volume number
(or asks for it) and runs the tool on that volume with the `.venv` Python:

| Script | Runs | Notes |
|---|---|---|
| `build.ps1 N` | `build_epub.py` | rebuilds `lovecraft_selected_letters_N.epub` (development build, for Sigil) |
| `build.ps1 N -Edition Default\|NoCorrection\|All` | `make_edition.py`, `build_epub.py --release` | release build(s) into the volume folder; only `Default` is published, see below |
| `check_epub.ps1 N [-FirstLetter K]` | `check_epub.py` | first letter defaults to 1 for Vol. 1, 179 for Vol. 2 |
| `extract_epub.ps1 N [-Epub path] [-Force]` | `extract_epub.py` | **replaces `src\`**; lists uncommitted changes there and asks first unless `-Force` |
| `merge_epub.ps1 N [-Out file]` | `merge_epub.py` | `merged_output.txt`, markup kept |
| `merge_text.ps1 N [-Out file] [-Markers]` | `merge_text.py` | `merged_text.txt`, plain text |

When run in a console window (e.g. double-clicked), they wait for a key press before exiting so
the window stays open. They skip that wait when input or output is redirected, or when the
`NO_WAIT` environment variable is set. If Windows blocks the scripts, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or start one with
`powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1 1`.

Or by hand, in Git Bash:

```bash
cd lovecraft-selected-letters-1
../.venv/Scripts/python -I ../pipeline/build_epub.py src lovecraft_selected_letters_1.epub --order epub_files.txt
java -jar ../tools/epubcheck-5.3.0/epubcheck.jar lovecraft_selected_letters_1.epub
```

The `/epub-check-build` skill runs the structure check, this build and epubcheck in one go.

## Release build

A release build is stamped with the version and date from the volume's `release.toml`. Only the
default edition is released, on GitHub (`docs/editions.md`, "Making a release", lists the steps):

```powershell
.\scripts\build.ps1 1 -Edition Default
```

The NoCorrection edition (the printed text, misprints included) is built only on demand:
`-Edition NoCorrection`, or `-Edition All` for both.

By hand, in Git Bash, inside the volume folder:

```bash
../.venv/Scripts/python -I ../pipeline/build_epub.py src . --order epub_files.txt --release release.toml
# NoCorrection, on demand:
../.venv/Scripts/python -I ../pipeline/make_edition.py .        # -> build/NoCorrection/ (src/ + epub_files.txt)
../.venv/Scripts/python -I ../pipeline/build_epub.py build/NoCorrection/src . --order build/NoCorrection/epub_files.txt --release release.toml
```

The files are `lovecraft_selected_letters_1_v<version>.epub` (and `..._NoCorrection.epub`), in the
volume folder next to the development build (`build/` holds only the NoCorrection source); run
epubcheck on each. Two builds of a release are byte-identical. Don't open a release build in Sigil to
edit it: edit the development build, as below.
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

For plain text without markup:

```bash
../.venv/Scripts/python -I ../pipeline/merge_text.py src merged_text.txt [--markers]
```

This takes the XHTML files in OPF spine (reading) order, strips all tags, decodes entities, and puts
each block (paragraph, heading, list item) and each `<br/>` on its own line, with a blank line
between files. `--markers` starts each file with a `===== OEBPS/Text/SectionNNNN.xhtml =====` line
so you can trace a hit back to its source file.
