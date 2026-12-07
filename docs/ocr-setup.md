# Setup: tools for page prep and OCR (trial run on Vol. 1)

What to install to run plan steps 2–3 on Vol. 1: page prep, two OCR engines, then a comparison
of the OCR with the Vol. 1 EPUB (`docs/plan.md`, Phase 0 steps 3a/4, Phases 1–2). Everything
listed is free. Check each item with the "Verify" command before going on to the next.

State of this laptop on 2026-11-29: GTX 1660 Ti 6 GB, **NVIDIA driver 457.49** (too old, see 1),
Python 3.13 in `.venv` (PyMuPDF, Pillow, numpy already there), WSL Ubuntu 24.04, 139 GB free on C:.

## 1. NVIDIA driver (required for the GPU engine)

Driver 457.49 (2020) only supports CUDA 11.1. Current PyTorch wheels need CUDA 12, which needs
a driver ≥ 528. Install the current Game Ready or Studio driver from
https://www.nvidia.com/drivers (GeForce → GTX 16 Series → GTX 1660 Ti → Windows 11). Reboot.

Verify: `nvidia-smi` shows a driver ≥ 528 and a "CUDA Version: 12.x" (or higher).

You don't need the CUDA Toolkit: the PyTorch wheels bundle their own CUDA runtime.

## 2. ScanTailor Advanced (page prep: split spreads, de-warp, deskew)

Needed for scan `01` only (210 photos of two-page spreads, curved toward the spine).

- Build options (native MinGW via MSYS2, or WSL) for all forks: `docs/scantailor-build.md`.
- Use the maintained fork https://github.com/vigri/scantailor-advanced (v1.1.x; 4lex4's original
  stopped in 2020). It has no Windows release, so it's **built in WSL** (Ubuntu 24.04) and runs
  through WSLg. Done 2026-11-30; the binary is
  `C:\Projects\3rd-party\vigri-scantailor-advanced\build\scantailor`. To rebuild (same packages as
  the fork's CI; `scantailor-libs-build` is not needed, since it builds Qt from source):
  ```bash
  sudo apt install build-essential cmake qtbase5-dev libqt5svg5-dev qttools5-dev \
      libboost-test-dev libboost-dev libjpeg-dev libpng-dev libtiff-dev zlib1g-dev
  cd /mnt/c/Projects/3rd-party/vigri-scantailor-advanced
  cmake -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j
  ```
  Start it: `wsl /mnt/c/Projects/3rd-party/vigri-scantailor-advanced/build/scantailor`.
  Windows files are under `/mnt/c/...`. If that is slow for the ~210 spreads, copy `raw/` into the
  WSL home directory and copy the output back.
- Input: ScanTailor reads images, not PDFs. `pipeline/extract_pdf_images.py` copies the embedded
  page photos out byte for byte, one `pNNN.jpg` per PDF page plus a `manifest.tsv` (done 2026-11-30:
  scan `01` → `work/scan01/raw/`, 210 files, 559 MB; scan `02` → `work/scan02/raw/`, 374 files):
  ```bash
  cd lovecraft-selected-letters-1
  ../.venv/Scripts/python -I ../pipeline/extract_pdf_images.py "pdf_source/01 - Selected Letters I (1911-1924) 01.pdf" work/scan01/raw [--pages 20-29]
  ```
  The JPEGs carry no meaningful DPI. When ScanTailor asks ("Fix DPI"), enter 270 for the scan
  `01` spreads.
- Scan `01` mixes spreads, single pages and sideways photos (`docs/sources.md`). Stage 1
  **Fix Orientation**: select the sideways images in the thumbnail list (PDF p. 191–193, 199, 209,
  plus any found upside down) and rotate them. Stage 2 **Split Pages**: auto-detect, then check the
  thumbnails and set the layout by hand where it's wrong (single page vs. two pages).
- Other settings: Deskew → auto; **Dewarping → auto** (in
  "Output", picture-shape/dewarp mode); output **400 dpi, grayscale** (the source is ~270 dpi, so
  600 dpi gains nothing), TIFF with LZW compression. Watch for thumbs over the text and correct
  those pages by hand.
- Output settings are **per page**: changing the Mode dropdown affects only the current page. Use
  **Apply To … → All pages** under the Mode box, or set them before loading pages in
  **Settings → Default parameters…** (Output mode Color / Grayscale, 400 dpi, Dewarping Auto).
  "Color / Grayscale" writes RGB when the source is a color photo; the OCR step converts to gray.
- Disk: ~420 output pages at 400 dpi grayscale take about 3–7 GB.

Verify: open the program, load 3–4 spreads, run all stages, check that the lines come out straight.

Scripted fallback (only if ScanTailor's de-warp isn't good enough): `page-dewarp` (in the OCR
venv from step 4, `pip install page-dewarp`).

## 3. Tesseract 5 (engine 1: hOCR with word boxes and confidences)

- Installer from UB Mannheim: https://github.com/UB-Mannheim/tesseract/wiki (latest 5.x, 64-bit).
  Default path `C:\Program Files\Tesseract-OCR`; tick "Add to PATH" (or add it by hand).
- Better English model: download `eng.traineddata` from https://github.com/tesseract-ocr/tessdata_best
  and save it as `C:\Program Files\Tesseract-OCR\tessdata\eng_best.traineddata`. This keeps the
  default `eng` as well, so the two models can be compared (`-l eng` vs `-l eng_best`).
  The models date from 2017 (Tesseract 4.0) and are still the current official ones: Tesseract 5
  changed the engine, not the models. If the trial shows systematic errors, fine-tune `eng` with
  `tesstrain` on Vol. 1 page lines + the proof-read EPUB text (same typeface in vols. 2–5).

Verify (PowerShell): `tesseract --version` (5.x) and `tesseract --list-langs` (shows `eng`, `eng_best`).

## 4. docTR (engine 2: GPU, word boxes and confidences)

docTR (Apache 2.0) returns word-level boxes and confidences, the same shape as Tesseract's hOCR,
so the two are easy to align. Surya is the alternative (optional, see below).

PyTorch is large (~3 GB), so put it in its **own venv** and keep `.venv` light:

```powershell
python -m venv .venv-ocr
.venv-ocr\Scripts\python -m pip install --upgrade pip
.venv-ocr\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
.venv-ocr\Scripts\python -m pip install "python-doctr[torch]" pymupdf pillow opencv-python-headless lxml rapidfuzz
```

(`lxml` reads hOCR; `rapidfuzz` speeds up aligning the OCR with the EPUB text.)

For the masked-language-model detector (`pipeline/mlm_check.py`, plan Phase 4 layer 2), add
`.venv-ocr\Scripts\python -m pip install transformers`. The model (`roberta-large`, ~1.4 GB) is
downloaded on the first run into `%USERPROFILE%\.cache\huggingface`. It runs in float32: on the GTX
1660 Ti (no tensor cores) float16 was four times slower.

Add `.venv-ocr/` to `.gitignore` (done).

Verify:

```powershell
.venv-ocr\Scripts\python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
.venv-ocr\Scripts\python -c "from doctr.models import ocr_predictor; ocr_predictor(pretrained=True); print('ok')"
```

The first must print `True GeForce GTX 1660 Ti`; the second downloads the models (~100 MB) once.

### Optional: Surya

`.venv-ocr\Scripts\python -m pip install surya-ocr`. Code is GPL, model weights are free for
personal and research use. It is heavier on 6 GB of VRAM: set e.g. `RECOGNITION_BATCH_SIZE=16`
and `DETECTOR_BATCH_SIZE=4` if it runs out of memory. Add it only if docTR and Tesseract disagree
too often to give a useful vote.

## 5. Not needed for this trial

- **ImageMagick, Poppler**: PyMuPDF and Pillow already do image extraction, rendering and conversion.
- **Ollama, SearXNG**: these belong to the detector phase (plan step 4). Install them after
  the OCR-vs-EPUB comparison works.
- **CUDA Toolkit, cuDNN**: bundled in the PyTorch wheels.

## 6. Work folders (kept out of git)

```
lovecraft-selected-letters-1/work/
  scan01/raw/        extracted spread photos (scan 01)
  scan01/st/         ScanTailor project and output TIFFs
  scan02/raw/        extracted page photos (scan 02, low resolution, no prep)
  ocr/               hOCR / docTR JSON per page and engine
```

`lovecraft-selected-letters-*/work/` is in `.gitignore`. Per `.claude/rules/git-workflow.md`,
only the OCR text output that's worth keeping gets committed, later and in a decided format.

## 7. Trial run, in order

1. Extract the images from both Vol. 1 PDFs (`pipeline/extract_pdf_images.py`; done).
2. Take ~10 pages from scan `01` through ScanTailor; check the de-warp. (Done: 12 spreads, 23 pages,
   in `work/scan01/test/out/`.)
3. OCR those pages with Tesseract (`eng` and `eng_best`) and docTR, and score each engine against
   the Vol. 1 EPUB text, page by page. From the repo root, Git Bash:
   ```bash
   T=lovecraft-selected-letters-1/work/scan01/test
   .venv-ocr/Scripts/python -I pipeline/ocr_pages.py $T/out $T/ocr          # ~3.5 min for 23 pages
   .venv-ocr/Scripts/python -I pipeline/compare_ocr.py lovecraft-selected-letters-1/src $T/ocr --report $T/ocr/diffs.md
   ```
   `ocr_pages.py` writes `<engine>/<page>.txt` plus `.hocr` (Tesseract) or `.json` (docTR) with word
   boxes and confidences; done pages are skipped (`--force` redoes them, `--engines` picks engines).
   `compare_ocr.py` cuts the EPUB text into printed pages at the page anchors, finds each image's page
   by its words, and prints WER/CER per page and engine; `diffs.md` lists every difference as
   `ocr -> epub`. Differences also include corrected misprints (e.g. Reinhardt -> Rheinhart, listed
   in `ErrataCorrected.xhtml`), so not every difference is an OCR error.
   Done 2026-11-30, results below.
4. List where the engines agree with each other but differ from the EPUB (Phase 0, step 3a):
   ```bash
   .venv-ocr/Scripts/python -I pipeline/find_epub_diffs.py lovecraft-selected-letters-1/src $T/ocr   # -> $T/ocr/epub_diffs.md
   ```
   Groups: new differences (for the user to decide), ones already in the errata pages, disputed
   (engines disagree with each other too; mostly OCR trouble), and the Contents pages. On the 23 trial
   pages: 2 new (p. 34 "cloth **of** paper", printed "or"; p. 246 "chimney-pots they", printed
   "chimney-pots **as** they"), 9 already in the errata, 6 disputed, 24 on the Contents page.
5. Process all ~420 pages of scan `01` the same way (scan `02` only if doubtful places remain).

### Trial results (23 pages, 2026-11-30)

| Engine | WER (letters) | CER | punctuation diffs | time |
|---|---|---|---|---|
| docTR (GPU) | 2.5 % | 1.06 % | 181 | 19 s |
| Tesseract `eng` | 5.9 % | 3.56 % | 78 | 70 s |
| Tesseract `eng_best` | 5.6 % | 3.33 % | 58 | 123 s |

- **Curl decides Tesseract's score.** On the three pages ScanTailor didn't fully de-warp, Tesseract
  breaks down (p. 34: 24 %, p. 40: 9 %, p. 210: 55 % WER) while docTR mostly copes (3.6, 3.0,
  12.6 %). On straight pages both are at 0–3 %, with `eng_best` often the best of the three.
- **docTR** loses punctuation: em dashes become hyphens or vanish, ellipses vanish; it also drops
  the `l` from the `fl` ligature (*infuence, refections*) and reads italic `h` as `b`.
- **Tesseract** turns ornaments into junk (`sk ok ok ok…` for a row of asterisks), reads old-style
  `10` as `1o`, and garbles curved lines.
- **Second set, ScanTailor-Advanced 1.2.1** (`work/scan01/test_sup/`, 2026-12-01): the curl on
  pp. 34, 40, 210 is gone. WER docTR 1.8 %, Tesseract `eng` 3.6 %, `eng_best` 3.5 %.
- **Lighting normalisation before Tesseract** (added to `ocr_pages.py`, on by default, 2026-12-02):
  a shadowed corner next to ScanTailor's white fill made Tesseract's global threshold turn the
  corner black and drop the line ends there (p. 246: 13.9 % WER). Dividing by the paper brightness
  fixes it: p. 246 3.1 %; all 23 pages: `eng` 3.6 → 2.5 %, `eng_best` 3.5 → **2.4 %** (CER 1.02 %),
  close to docTR's 1.8 %. Tesseract's own adaptive threshold (`-c thresholding_method=2`) also fixed
  p. 246 but was no better overall (3.7 %).
- The engines fail in different places, so they suit a vote. A page where they disagree strongly
  is a page to re-check in ScanTailor; no EPUB is needed for that, so it works for vols. 2–5.
