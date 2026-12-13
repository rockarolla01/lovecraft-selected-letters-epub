# Editions, versions and errata

Every release of a volume is built in two **editions**:

| Edition | File name suffix | Text | `ErrataCorrected.xhtml` | `ErrataUncorrected.xhtml` |
|---|---|---|---|---|
| **default** | none | every listed correction applied (= `src/`) | all corrections | suspected errata |
| **NoCorrection** | `_NoCorrection` | the printed wording; no correction applied | a remark that this is the NoCorrection edition, no entries | every correction (as printed) + suspected errata |

The repository holds the default text (`src/`); NoCorrection is derived from it at build time by
reverting every entry of `ErrataCorrected.xhtml`.

"Printed wording" means the words as printed. Typographic normalisation done during transcription
(curly quotes, dashes, ligatures) and fixes of our own transcription slips are not errata and are not
reverted.

An intermediate edition (correcting only the "obvious" misprints) was considered and dropped: telling
certain misprints from probable ones (real-word slips such as *by→be* against *fee→see* in verse) is a
judgment that can't be made consistently.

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

- Version `X.Y.Z` per volume (planned: X = 1, Y = 0; each release of the volume bumps Z). Both editions
  of a release share the version.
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

1. Bump `version` and `date` in `release.toml` and add a `[[changelog]]` entry at the top.
2. `.\scripts\build.ps1 N -Edition All` (or the `/epub-check-build` skill with "release").
3. The checks below; then publish the two versioned files from the volume folder.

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

- epubcheck on both editions; `check_epub.py` text-hygiene rules on the default edition only (a
  restored misprint such as the unclosed `($5000.00 Reward` is expected to warn in NoCorrection).
- Two builds give the same SHA-256.
- The number of places changed between the editions equals the number of reverts the entries and
  overrides call for; no `Rheinhart` left in NoCorrection outside the errata pages.
- Vol. 1: every restored phrase is found in the scan-01 OCR of its page.
- `make_fonts.py --check-only` on NoCorrection (the printed forms are already on the errata pages, so
  the fonts should cover them).
