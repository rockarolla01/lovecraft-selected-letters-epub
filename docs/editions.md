# Editions, versions and errata

A volume can be built in two **editions**. Only the default edition is released (GitHub Releases, see
"Making a release"); NoCorrection is built on demand, for readers who want the printed text:

| Edition | File name suffix | Text | `ErrataCorrected.xhtml` | `ErrataUncorrected.xhtml` |
|---|---|---|---|---|
| **default** | none | every listed correction applied (= `src/`) | all corrections | suspected errata |
| **NoCorrection** | `_NoCorrection` | the printed wording; no correction applied | a remark that this is the NoCorrection edition, no entries | every correction (as printed) + suspected errata |

The repository holds the default text (`src/`); NoCorrection is derived from it at build time by
reverting every entry of `ErrataCorrected.xhtml`.

An intermediate edition (correcting only the "obvious" misprints) was considered and dropped: telling
certain misprints from probable ones (real-word slips such as *by→be* against *fee→see* in verse) is a
judgment that can't be made consistently.

## Building the NoCorrection edition

### What you need

- **The sources** of the version you want: either `git clone
  https://github.com/rockarolla01/lovecraft-selected-letters-epub` and `git checkout vol1-v1.0.0` (the
  release's tag), or, without git, the *Source code (zip)* attached to that release on GitHub's
  Releases page, unpacked.
- **Python 3.11 or newer** (python.org; on Linux and macOS usually already installed as `python3`).
  The two scripts use only Python's standard library: no packages to install, so **no virtual
  environment is needed** to run them directly.
- Optional: **Java** and [epubcheck](https://github.com/w3c/epubcheck/releases), to validate the
  result.

### Windows: the PowerShell script

`scripts\build.ps1` runs on **Windows only**: it calls the project's virtual environment at
`.venv\Scripts\python.exe` and stops if it is missing. Create it once, from the repository folder
(it needs no packages for building):

```powershell
python -m venv .venv
```

Then, for Vol. 1:

```powershell
.\scripts\build.ps1 1 -Edition NoCorrection
```

If Windows refuses to run scripts, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once,
or start it with `powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1 1 -Edition NoCorrection`.

### Any system (Windows, Linux, macOS): Python directly

From the repository folder, for Vol. 1 (on Windows write `python` or `py` instead of `python3`):

```bash
python3 pipeline/make_edition.py lovecraft-selected-letters-1
python3 pipeline/build_epub.py lovecraft-selected-letters-1/build/NoCorrection/src lovecraft-selected-letters-1/ \
    --order lovecraft-selected-letters-1/build/NoCorrection/epub_files.txt \
    --release lovecraft-selected-letters-1/release.toml
```

The first command derives the edition's source into `lovecraft-selected-letters-1/build/NoCorrection/`
(deleted and rebuilt on each run; `src/` is never changed); it stops with an ERROR, writing nothing,
if an errata entry can't be reverted. The second zips it into the EPUB. Builds on Windows and Linux
were checked to give byte-identical files.

### Where the file appears

Both ways write the EPUB to the volume folder, named after the version in `release.toml`:
`lovecraft-selected-letters-1/lovecraft_selected_letters_1_v1.0.0_NoCorrection.epub`. To validate it:
`java -jar epubcheck.jar lovecraft-selected-letters-1/lovecraft_selected_letters_1_v1.0.0_NoCorrection.epub`.

## How NoCorrection is derived

`pipeline/make_edition.py` copies `src/` to `lovecraft-selected-letters-<N>/build/NoCorrection/src`
(not in git) and changes only the copy:

1. **Revert the text.** Each entry gives the corrected phrase (its context with the fix in place of the
   `<b>` words) and the printed phrase (the context as quoted). The corrected phrase is looked up on the
   entry's page (between the `pageN` and `pageN+1` anchors), then in the whole file of its group; it
   must match **exactly once**. Only the differing words are replaced, each inside one text node, so
   `<i>`, anchors and entities stay intact; a change that crosses markup stops the build.
2. **Special entries** that can't be derived from their own text (notes instead of a replacement such as
   *comma removed*, book-wide changes) have an `id` on their `<li>` and a record in
   `lovecraft-selected-letters-<N>/errata_overrides.toml` giving the exact corrected and printed text,
   per place. Book-wide records give the expected number of places, and the build stops if the count
   differs. Vol. 1: *a. m./p. m.* lists the printed form of each of the 34 occurrences (29 with a space,
   5 without); *Rheinhart* replaces 335 places in 72 files (letter titles, Contents, Illustrations,
   Preface, the Boston plate's `<title>`/heading/`alt`/caption, the poem dedication in letter 161,
   `nav.xhtml`, `toc.ncx`).
3. **Move the entries** from `ErrataCorrected.xhtml` to a section **"Misprints not corrected in this
   edition"** at the top of `ErrataUncorrected.xhtml`, before the suspected errata and apart from
   "Checked, not errors". The entries keep their `printed ⇒ correction` form unchanged; one intro line
   says that ⇒ shows the reading of the default edition. `ErrataCorrected.xhtml` keeps only its remark.
4. Re-link the errata page labels (`link_errata.py`).

`check_errata.py` runs the lookup of step 1 and validates every override record on `src/` each time, so
an entry that matches zero or several places (or an override that no longer fits) is an error when the
entry is written, not at release. The usual fix is a wider context in the entry.

The scripts need only the project's `.venv` (no Claude, no network) and produce the same files when run
twice.

## Versions and file names

- Version `X.Y.Z` per volume (planned: X = 1, Y = 0; each release of the volume bumps Z). A NoCorrection
  build has the version of the release it is built from.
- File names: `lovecraft_selected_letters_<volume>_v<version>.epub` and
  `lovecraft_selected_letters_<volume>_v<version>_NoCorrection.epub`, e.g.
  `lovecraft_selected_letters_1_v1.0.0.epub`, `lovecraft_selected_letters_2_v1.0.12_NoCorrection.epub`.
- `lovecraft-selected-letters-<N>/release.toml`: version, release date, changelog (newest first; a
  record for the repository, not shown in the book), and the BookId of each edition other than the default.
- A **release build** (`build_epub.py --release release.toml`, or `scripts\build.ps1 N -Edition
  Default|NoCorrection|All`) stamps the copy it zips, never `src/`:
  - `content.opf`: `dc:date` = the release date, `dcterms:modified` = that date at `00:00:00Z`,
    `<meta property="schema:version">`;
  - `Text/EbookInfo.xhtml` ("About this e-book", after the errata pages): version and date;
    `make_edition.py` fills in the edition's name and note;
  - every zip entry gets the release date as its timestamp, so two builds of a release are
    byte-identical.

  The output goes to the volume folder `lovecraft-selected-letters-<N>/`, next to the development
  build (`*.epub` is not in git), named from the OPF's `group-position` and `schema:bookEdition`.
  `build/` holds only the intermediate NoCorrection source (`build/NoCorrection/`). Never unpack a release build into `src/`
  (`extract_epub.py`): its stamps would end up in git.
- A **development build** (`build_epub.py` without `--release`, `build.ps1 N`) is the unversioned
  `lovecraft_selected_letters_<N>.epub` for Sigil; its "About this e-book" page says "development build".

### Making a release

Releases are published by hand on GitHub, one per volume and version, default edition only. The
EPUBs live as release assets (never in git); the README's "Downloads" table links to the current
release of each volume.

1. On a branch: bump `version` and `date` in `release.toml`, add a `[[changelog]]` entry at the top,
   and update the volume's row in the README's "Downloads" table (version, date, the asset link below).
   Merge it.
2. On the merged `master`: `.\scripts\build.ps1 N -Edition Default` (or the `/epub-check-build` skill
   with "release"), then the checks below.
3. On GitHub, *Releases → Draft a new release*:
   - tag `vol<N>-v<version>` (e.g. `vol1-v1.0.0`), created on publish, target `master`;
   - title `Selected Letters <roman N>, v<version>` (e.g. `Selected Letters I, v1.0.0`);
   - notes: the changelog entry, and a line that the NoCorrection edition can be built from the
     sources (`docs/editions.md`);
   - attach `lovecraft_selected_letters_<N>_v<version>.epub` from the volume folder; publish.

The asset's address is fixed once published:
`https://github.com/rockarolla01/lovecraft-selected-letters-epub/releases/download/vol<N>-v<version>/lovecraft_selected_letters_<N>_v<version>.epub`.
GitHub marks only the newest release of the repository as "Latest" (and `/releases/latest` points to
it), whatever the volume, so link to each volume's release by its tag, as the README table does.

The NoCorrection edition of any release can be built later from that release's tag (see "Building
the NoCorrection edition" above). Its BookId comes from `release.toml`, so every build of it has the
same identifier.

## Metadata of the NoCorrection edition

- **Title:** unchanged (`dc:title`); the edition shows only in the file name, the metadata below and the
  "About this e-book" page.
- **`<meta property="schema:bookEdition">NoCorrection</meta>`** (the `schema:` prefix is reserved in
  EPUB 3; few reading apps display it).
- **`dc:description`:** one sentence saying that this edition keeps the printed text and lists the
  misprints on the errata pages (Calibre and some reading apps show it in the book's details).
- **`BookId`:** its own identifier, stable across versions, stored in `release.toml`
  (`[editions.NoCorrection] book_id`; Vol. 1's was made as `uuid5(<the volume's UUID>, "NoCorrection")`).
  `make_edition.py` stops if it is missing. The default edition keeps the BookId of `src/content.opf`
  (also `dtb:uid` in `toc.ncx`). With a shared identifier some reading apps (Apple Books,
  reportedly) treat the editions as one book and replace one with the other; KOReader and PocketBook key
  reading positions on the file, and Calibre detects duplicates by title and author, so a separate
  identifier costs nothing there.

## Checks per release

- epubcheck on the released file; `check_epub.py` and `check_errata.py` on `src/`; two builds give
  the same SHA-256.
- `make_edition.py` still succeeds (every corrected entry can be reverted), even though NoCorrection is
  not released: it keeps the edition buildable on demand.

When a NoCorrection edition is built:
- epubcheck on it; `check_epub.py` text-hygiene rules on the default edition only (a
  restored misprint such as the unclosed `($5000.00 Reward` is expected to warn in NoCorrection).
- The number of places changed between the editions equals the number of reverts the entries and
  overrides call for; no `Rheinhart` left in NoCorrection outside the errata pages.
- Vol. 1: every restored phrase is found in the scan-01 OCR of its page.
- `make_fonts.py --check-only` on NoCorrection (the printed forms are already on the errata pages, so
  the fonts should cover them).
