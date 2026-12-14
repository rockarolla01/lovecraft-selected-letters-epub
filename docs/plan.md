# Procedure plan and status

The goal is a repeatable procedure: **scanned PDF → OCR → suspect detection → human review → EPUB**,
reused for vols. 2–5. The user prefers free, self-hostable tools (Docker and VPSs are available).

Quote style for all volumes: curly quotes (`“ ” ‘ ’`, apostrophe `’`). Vol. 1 was converted from
straight quotes with `pipeline/curly_quotes.py`; `check_epub.py` warns about any straight quote left
in text. The Vol. 2+ generator must emit curly quotes too (it can run `curly_quotes.py` on its output).

## Status (last updated 2026-12-13)

| Phase | Step | State |
|---|---|---|
| 0. Vol. 1 polish | 1. Code-only CSS/structure cleanup | **done** (fb2-books commit `14d89b3`, imported here) |
| | 2. Automated structure check | **done**: `pipeline/check_epub.py` (structure, Contents vs. letters, text hygiene; rules in `.claude/rules/epub-sources.md`) |
| | 3a. Find misprints the user corrected silently (not yet in errata) | **done** (scan `01`, all 402 images): `pipeline/find_epub_diffs.py` gave 119 "engines agree, EPUB differs" and 135 disputed items. All 254 reviewed on the scan, disputed ones with Claude's third vote (`.claude/rules/proofreading.md`); results in `work/scan01/full_processing/ocr/agreed_review.md` and `disputed_votes.md` (not in git). Outcome: 9 EPUB transcription errors fixed, 10 errata entries added or corrected (PRs #39, #41). About 45 % of the items were noise (show-through, page numbers, plates, cover images): filter them before Vols. 2–5 |
| | 3b. Find misprints still uncorrected in Vol. 1 | **in progress**: lexicon check done (Phase 4, layer 1): its 14 suspects (all printed as in the EPUB) were decided by the user. Masked-LM check (layer 2): its 143 suspects were all read on the scan (no transcription slips); the user corrected 16 real-word misprints (*in→is, of→on, they→thy, or→of, Victoria→Victorian, persons→person, temples→temple, even→event, late→later, frame→fame, things→thing, neat→moat, trip→trio, has→had*, …) plus *Abbott→Abbot Hall* (2×), all in `ErrataCorrected.xhtml` (PRs #46, #47). Review notes: `work/mlm/scan_check.md` (not in git). Still to try: layer 3 (LLM) for the slips the masked LM misses |
| | 4. OCR both Vol. 1 scans, diff against the epub (accuracy + leftover typos) | **done** for scan `01` (383 text pages compared with `compare_ocr.py`, which now skips plates, blank and cover images): word errors docTR 3.1 %, Tesseract `eng` 2.2 %, `eng_best` 2.1 %. Pages 62–63, missing from scan `01`, were taken from the compressed scan `02` and enlarged 2.8× (~85 → ~270 dpi); they OCR at 2.4–4.3 %. Scan `02` otherwise not needed |
| | 5. Errata page labels as links to the `<a id="pageN">` anchors (and teach `check_errata.py` to check them) | done: `pipeline/link_errata.py` (re-runnable); `check_errata.py` checks label, fragment and target file. When a letter starts partway down a page, that page's anchor is in the previous letter's file, so the label links to the start of the entry's own letter instead (27 entries in Vol. 1; PR #47) |
| | 6. Resize/recompress oversized images: sizes vary widely (`06_letter_specimen3.jpg` is 1706×2308, 1.2 MB, while the other plates are ~650 px wide; `04`/`05_letter_specimen*.jpg` are ~390 KB at that width, so they are barely compressed). Pick a common max size and JPEG quality that keep the handwriting legible | done: `pipeline/optimize_images.py` (long side ≤ 1600 px, JPEG q85, baseline, no metadata; files < 20 KB and the PNG logo untouched). Images 3.1 MB → 1.75 MB; only `06` was resized (→ 1183×1600) |
| | 7. E-book versioning and editions (`docs/editions.md`) | done: two editions, default (`src/`) and NoCorrection (every `ErrataCorrected` entry reverted to the printed text by `pipeline/make_edition.py`, with `errata_overrides.toml` for entries not derivable from their text). `release.toml` per volume (version, date, changelog, the NoCorrection BookId); `build_epub.py --release` stamps `dc:date`, `dcterms:modified`, `schema:version` and the version and date on the "About this e-book" page (`Text/EbookInfo.xhtml`) in the zipped copy, with fixed zip timestamps (byte-identical rebuilds); `scripts\build.ps1 N -Edition Default\|NoCorrection\|All`. Releases: default edition only, by hand on GitHub Releases (tag `vol<N>-v<version>`), linked from the README's "Downloads" table; NoCorrection is built on demand. Vol. 1 is at 1.0.0 (2026-12-13), not yet published |
| | 8. Replace *Reinhardt* (Kleiner) with *Rheinhart* throughout Vol. 1 (`Preface.xhtml`, title/alt/caption in `PicLovecraftInBoston.xhtml`, `nav.xhtml`, poem dedication in `Section0161.xhtml`); a correction of the printed text, so list it in `ErrataCorrected.xhtml` | done |
| 1. Page prep | split spreads, de-warp, deskew (Vol. 1 only; Vol. 2 is flat) | **done for Vol. 1**: `pipeline/extract_pdf_images.py` (lossless page photos, both Vol. 1 scans); ScanTailor-Advanced 1.2.1 built natively (`docs/scantailor-build.md`, settings in `docs/ocr-setup.md`, section 2); all 210 spreads of scan `01` processed (402 page TIFFs, 600 dpi, `work/scan01/full_processing/src/out`). One clipped line (p. xxii) left as is: no errata there |
| 2. OCR | two engines with per-word boxes and confidences | **done for Vol. 1**: `pipeline/ocr_pages.py` (Tesseract `eng`/`eng_best` hOCR with lighting normalisation, docTR on the GPU; 402 pages in about an hour), `pipeline/compare_ocr.py` (WER/CER per page against an EPUB). Setup: `docs/ocr-setup.md` |
| 3. Text rebuild | paragraphs, de-hyphenation, page anchors, letter structure | **done for Vol. 2** (scan `02`): `pipeline/rebuild_text.py` turns the Tesseract `eng_best` hOCR plus the page images into one marked-up text (`work/rebuild/vol2.txt`, not in git; format in the script's docstring): running heads dropped, folios read and repaired from the sequence (pp. 3–359), all 181 letters (179–359) with heading, salutation, paragraphs, signatures, verse with stanzas, hanging-indent lists; line-end hyphens joined by book vocabulary and dictionaries; blank rules (suppressed words) and dot runs restored from the image. `--vote`: words aligned with `tess_eng` and docTR by position; 289 replaced where both agree, about 420 left doubtful and marked. Italics from the per-word slant on the image (3,190 words) |
| 4. Suspect detection | layered detectors (below) | **layer 1 done**: `pipeline/lexicon_check.py` (Calibre's en-GB + en-US Hunspell dictionaries read by `pipeline/hunspell_words.py`, no extra packages; `lexicon/words.txt`; rules for Lovecraft's archaisms: *-ick*, *exprest*, *-eth*, *cou'd*, diaeresis, dialect *-in'*; one-edit suggestions). Recall on the Vol. 1 errata: 143/205 (70 %); the misses are real-word misprints. **Layer 2 done**: `pipeline/mlm_check.py` (RoBERTa-large on the GPU masks each dictionary word and looks for a much likelier word one edit away; filters for spelling variants, Lovecraft's habitual forms such as *shew*/*sate*/*Yr.*, and *an hundred*). At threshold 5: 31 of the 46 one-word real-word errata found (67 %), 143 suspects in Vol. 1 (`work/mlm/mlm.md`, not in git), reviewed by the user: 16 were real misprints, now corrected (about 1 in 9 flags; see Phase 0, step 3b). Re-run on the corrected text (2026-12-07, `work/mlm/mlm_v2.md`): 46 of 62 one-word real-word errata found (74 %; 48/62 at threshold 4 with 260 suspects, 43/62 at 6 with 63), 126 suspects, all reviewed except one new false alarm (*sett*, archaic). Threshold 5 stays. The 16 misses: grammar and short-word slips the model accepts (*to*→*the*, *as*→*of*, *the*→*that*, *oil*→*old*, *it's*→*its*), capitalisation (*It*→*it*, *On*→*on*), names and rare words (*Gardener*→*Gardner*, *area*→*aera*; *Hoffman*, *Abbott*, *Safety*, *powder's* have no one-token candidate), *Cake*→*lake* just under (4.8), and *of*→*for* (uncorrected, possibly deliberate). Multi-word slips are not measured. Next: layer 3 (local LLM) for grammar and capitalisation; names need a name list rather than a language model |
| 5. Review UI | local web page with scan crops | todo |
| 6. EPUB generation | templates from Vol. 1, errata pages, nav/ncx, `release.toml` and the "About this e-book" page (as in Phase 0, step 7) | **letters done for Vol. 2**: `pipeline/gen_epub.py` (rebuilt text + `draft.txt` for Contents, Illustrations and Preface → Vol. 1 structure; blank rules as underscores; doubtful OCR words as highlighted `span.ocrCheck`, counted by `check_epub.py`). Generated once into `lovecraft-selected-letters-2/src/` (2026-12-13), which is now the master copy, edited by hand and proof-read as an EPUB; the generator is not re-run. Cover, frontispiece, title page, half-title and the 9 plates added (2026-12-14; images cropped from scan `02`, long side 1600 px, JPEG q85; each plate after the letter holding the page it faces). Still to add: copyright page, jacket flaps, errata pages, "About this e-book", `release.toml` |

**Agreed order of work:**
1. Vol. 1 cleanup ✔
2. Page prep + OCR of Vol. 1 ✔ (scan `01`; scan `02` only for pp. 62–63)
3. Diff the OCR against the Vol. 1 epub (step 3a/4) ✔
4. Detectors, tested on Vol. 1 (lexicon check ✔; masked language model ✔, its 143 suspects reviewed and 16 misprints corrected, recall 74 % at threshold 5; then local LLM)
5. Review UI
6. Text rebuild + templates
7. Full Vol. 2

### Open questions and pending decisions
- Whether to merge similar CSS classes (`letterSignature1/2/3/3center/…`): the user decides after
  testing on PocketBook and Onyx.
- Sections 0113, 0144 and 0155: signature lines had undefined classes (`letterSignature3Right/right/left`),
  which were removed with no visual change. The user should check whether another alignment was intended.
- VPS specs (GPU or not), which matter only for running a larger LLM.
- Roman page anchors xix–xx are absent in Vol. 1, presumably blank pages (a `check_epub.py` WARN).
- The `volumes/volN` layout from the README is not applied yet.
- Accepted `check_epub.py` WARNs in Vol. 1:
  - Contents 6 and 72: the book's Contents dates differ from the letter headings (listed in
    `ErrataUncorrected.xhtml`, group "Contents"); Contents 78 (Winifred V. vs. Virginia Jackson);
    Contents 128 (day spelled "the Third");
  - Lovecraft's own text: Section0008 open bracket; Section0056 multi-paragraph quotation;
    `! ! !` (0087), `?&%$:()` (0121), `. . . ?` (0129), `. . . . ,` (0083). Also intentional though not
    flagged: `&c.————` (0019).
  - The ellipsis cases in 0152 and 0165 (`!!!...`) are for manual fixing by the user.
- Contents entries 96 and 138 had a transcription error (date and recipient copied from the line
  above); fixed to match the book, no errata entry.

## Pipeline design

### Git and data
- Commit only text: the EPUB source, `config.yaml` per volume (with PDF checksums), per-page OCR text,
  `decisions.yaml`, and shared word lists. PDFs, images and caches are ignored.
- Review decisions are keyed by page + word position, not line number, so re-running OCR or
  detection keeps them.
- Generated XHTML must be deterministic and diff-friendly.

### 1. Page prep (only for scans that need it)
- **ScanTailor Advanced** (free GUI, batch mode): splits spreads, de-warps curved pages, deskews,
  sets margins. Scripted fallback: `page-dewarp`.
- Output: 400–600 dpi grayscale TIFFs, plus crops of illustrations.
- Vol. 2 pages are flat and clean: render them straight from the PDF at 300–400 dpi
  (many pages have no image, only vector glyphs; see `sources.md`).

### 2. OCR
- **Tesseract 5** (hOCR: word boxes and confidences) plus a second, different engine on the GPU
  (**docTR** or **Surya**). Engine disagreement and low confidence mark a suspect.
- Two scans of the same page (Vol. 1) give up to 4 readings, plus the PDFs' poor existing
  text layer as a weak vote:
  - **readings disagree** → probably an OCR error (majority vote); where the engines also differ
    from each other, Claude reads the scan crop as a **third vote** (see `.claude/rules/proofreading.md`);
  - **all agree on an odd word** → printed that way, so a misprint or a genuine rare word: the user decides.
- Vol. 1 trial of the third vote (2026-12-03): 135 disputed items of scan `01`
  (`work/scan01/full_processing/ocr/disputed_votes.md`, not in git) gave 4 corrections (one EPUB
  transcription slip, three unlisted misprints); about 45 % of the items were show-through, page
  numbers, plate captions or cover images, worth filtering out before Vols. 2–5.
- Italics: free engines don't detect them reliably. Plan: measure glyph slant per word box and send
  uncertain cases to review.

### 3. Text rebuild
- Drop running heads and folios; insert `<a id="pageN"></a>` where each page starts.
- Paragraphs from first-line indentation; centered or odd indentation → verse / address / signature candidates.
- **De-hyphenation:** a word split at a line end (also across a page break) is joined if the
  joined form is in the dictionary or book vocabulary. The hyphen is kept if the hyphenated form
  occurs elsewhere (`ape-like`, `knee-breeches`). Otherwise it goes to review.
- Letter boundaries: `^\d+\. TO …`; heading (address/date), salutation and signature from layout.
- Footnotes are rare (Vol. 1 has one): flag small-print blocks at the page bottom and confirm manually.
- The intermediate result is a lightly marked-up text file the user can hand-edit before conversion.

### 4. Suspect detection (layered; each suspect gets a category: likely OCR error / likely misprint / probably fine)
- **Lexicon:** English dictionaries (US + UK) + `lexicon/words.txt` + all Vol. 1 words + public-domain
  Lovecraft texts (Gutenberg, Wikisource) + names from his circle and fiction.
- **OCR-confusion candidates** (`rn/m, l/1/I, cl/d, li/h, e/c`): an unknown word whose swap gives
  a known word gets a suggestion.
- **Masked language model** (RoBERTa/DeBERTa, GPU): flags real-word misprints where a one-letter
  change is much more likely.
- **Local LLM** (Ollama, Qwen 2.5 7B or Llama 3.1 8B, quantized; fits in 6 GB), instructed not to
  modernise spelling. Accept only small edits to text that is actually there.
- **Consistency:** the same name spelled two ways within or across volumes → flag the rarer spelling.
- **Typography:** unbalanced quotes/brackets, missing final period, space before punctuation,
  implausible dates, unclosed `<i>`.
- **Web evidence:** only for unknown words that survive the above. Self-hosted **SearXNG**
  (`"word" Lovecraft`), Wiktionary/Wikipedia APIs, Google Books Ngram. Results are cached, shown as
  evidence, and never applied automatically.
- **Test set:** Vol. 1's errata pages (`ErrataCorrected`/`ErrataUncorrected`) are labelled data; measure detector recall on it.

### 5. Review UI
- A local web page (Flask or static HTML + JSON) showing the scan crop(s), each engine's reading,
  Claude's third-vote reading where the engines disagree, suggestions and evidence.
- Actions: **OCR error → fix** · **misprint → fix + ErrataCorrected** · **misprint → keep +
  ErrataUncorrected (with note)** · **correct → keep + add to dictionary** · **custom edit**.
- Keyboard-driven, sorted by confidence. Decisions go to `decisions.yaml` in git.

### 6. EPUB generation
- Jinja2 templates reproducing Vol. 1 (`docs/epub-conventions.md`): one `SectionNNNN.xhtml` per
  letter, Contents page, errata pages generated from decisions, `nav.xhtml` → `gen_ncx.py`,
  `content.opf`, illustration pages. Reuse `stylesheet.css` and fonts.
- Then `check_epub.py --first-letter N`, `build_epub.py`, epubcheck.
- Fonts: each volume embeds its own Vollkorn files, built from its own text by
  `make_fonts.py lovecraft-selected-letters-N/src` (polytonic Greek letters are built only for the
  characters the text uses). For every new volume, and again after proof-reading changes, run
  `make_fonts.py ... --check-only` (part of `/epub-check-build`) and read the build report: any
  "from EB Garamond" glyphs or "still missing" characters need a look. Greek with a circumflex, iota
  subscript or `ῥ` sends the whole Greek alphabet to the EB Garamond fallback (see `docs/fonts.md`).
- Front/back matter, special symbols (Vol. 1 uses SVGs) and complex verse stay manual; the generator flags them.

### Phase 0, step 3a in detail (silently corrected misprints in Vol. 1)
1. **Printed text vs. epub (main source).** Where the scans and engines agree with each other but
   the epub differs, it's either a correction the user made (printed `granduer` → epub `grandeur`) or
   a leftover transcription error. Classify each one; ignore quote/dash/punctuation-only differences.
2. **Git history (supporting).** Word-level changes to `Section*.xhtml`. Tracking starts 2026-01-22
   ("add sources"); e.g. `fix misprint` and the commit that edited Sections 18/19/29/32.
3. **Older drafts (supporting).** Word diffs of `lovecraft-selected-letters-1.fb2` /
   `*_pre-epub_conversion.txt` against the current epub. Both drafts
   were removed from the tree; recover them from git history (`git show 492cca6:<path>`).
4. Remove anything already in `ErrataCorrected` / `ErrataUncorrected` (or in the optional `misprints.md` draft).
5. The user reviews each item: corrected-errata / uncorrected-errata / revert (transcription error) / ignore.
   Then regenerate the errata pages.

## Hardware placement
- **Laptop** (GTX 1660 Ti, 6 GB): ScanTailor, Tesseract, docTR/Surya, RoBERTa, a 7–8B LLM.
- **VPS (Docker):** SearXNG (always on, cached), optionally overnight OCR batches; a 14–32B LLM only if it has a GPU.
