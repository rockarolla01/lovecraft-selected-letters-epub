# Tools, fonts and open-source projects

Everything this project uses to turn the scans into EPUBs, with links. Licenses are given as far
as they were checked; see each project for the authoritative terms. Setup instructions are in
`docs/ocr-setup.md` (OCR, GPU), `docs/scantailor-build.md` (ScanTailor) and `docs/fonts.md` (fonts).

## Page preparation

| Project | Used for | License |
|---|---|---|
| [ScanTailor Advanced](https://github.com/ScanTailor-Advanced/scantailor-advanced) (v1.2.1) | splitting spreads, de-warping, deskewing and cropping the Vol. 1 page photos; built natively on Windows (`docs/scantailor-build.md`) | GPL-3.0 |
| [vigri/scantailor-advanced](https://github.com/vigri/scantailor-advanced), [4lex4/scantailor-advanced](https://github.com/4lex4/scantailor-advanced) | earlier forks (the first WSL build; the original project) | GPL-3.0 |
| [MSYS2](https://www.msys2.org) (MinGW-w64 GCC, CMake, Ninja, [Qt 6](https://www.qt.io), [Boost](https://www.boost.org), libtiff, libpng, libjpeg-turbo, zlib) | toolchain and libraries for building ScanTailor Advanced | various open-source licenses |
| [page-dewarp](https://github.com/lmmx/page-dewarp) | scripted de-warp fallback (not needed so far) | MIT |

## OCR

| Project | Used for | License |
|---|---|---|
| [Tesseract 5](https://github.com/tesseract-ocr/tesseract) ([UB Mannheim Windows build](https://github.com/UB-Mannheim/tesseract/wiki)) | OCR engine 1: hOCR with word boxes and confidences | Apache-2.0 |
| [tessdata_best](https://github.com/tesseract-ocr/tessdata_best) | the more accurate English model (`eng_best`) | Apache-2.0 |
| [docTR](https://github.com/mindee/doctr) | OCR engine 2, on the GPU | Apache-2.0 |
| [PyTorch](https://pytorch.org) + torchvision | GPU runtime for docTR and the masked language model | BSD-3-Clause |
| [Surya](https://github.com/VikParuchuri/surya) | optional alternative to docTR (not used so far) | GPL-3.0 code, separately licensed weights |

## Proof-reading and suspect detection

| Project | Used for | License |
|---|---|---|
| [Hunspell](https://hunspell.github.io) en-GB / en-US dictionaries, as shipped with Calibre | spell-check word lists for `lexicon_check.py` (read by our own `hunspell_words.py`) | see the dictionaries' own license files |
| [Hugging Face Transformers](https://github.com/huggingface/transformers) | runs the masked language model in `mlm_check.py` | Apache-2.0 |
| [RoBERTa-large](https://huggingface.co/FacebookAI/roberta-large) | masked language model for real-word misprints | MIT |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) | aligning OCR text with the EPUB text | MIT |
| [lxml](https://lxml.de) | reading hOCR | BSD-3-Clause |
| [OpenCV](https://opencv.org) (`opencv-python-headless`) | lighting normalisation before Tesseract | Apache-2.0 |
| [NumPy](https://numpy.org) | image arrays | BSD-3-Clause |

## PDF, images and fonts (Python libraries)

| Project | Used for | License |
|---|---|---|
| [Python 3.13](https://www.python.org) | all pipeline scripts | PSF License |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | inspecting PDFs, extracting page photos, rendering pages, writing PDFs | AGPL-3.0 |
| [Pillow](https://python-pillow.org) | image conversion and recompression | MIT-CMU |
| [fontTools](https://github.com/fonttools/fonttools) | instancing, subsetting and editing the Vollkorn fonts (`make_fonts.py`) | MIT |
| [cffsubr](https://github.com/adobe-type-tools/cffsubr) (Adobe's `tx` from the AFDKO) | CFF conversion and subroutinisation | Apache-2.0 |
| [skia-pathops](https://github.com/fonttools/skia-pathops) | merging overlapping contours for CFF | BSD-3-Clause |

## Fonts embedded in the EPUBs

| Font | Used for | License |
|---|---|---|
| [Vollkorn](https://github.com/FAlthausen/Vollkorn-Typeface) by Friedrich Althausen (files from [Google Fonts](https://github.com/google/fonts/tree/main/ofl/vollkorn)) | body text; converted to CFF, subset and extended by `make_fonts.py` | SIL OFL 1.1 |
| [EB Garamond](https://github.com/octaviopardo/EBGaramond12) by Georg Duffner and Octavio Pardo (files from [Google Fonts](https://github.com/google/fonts/tree/main/ofl/ebgaramond)) | donor for glyphs Vollkorn lacks (`⇒`, polytonic Greek when needed) | SIL OFL 1.1 |
| [Gravitas One](https://fonts.google.com/specimen/Gravitas+One) by Sorkin Type Co | title page, front-matter headings, initials; embedded unmodified (Reserved Font Name) | SIL OFL 1.1 |

Fonts considered and rejected are listed in `docs/fonts.md`.

## EPUB editing, building and validation

| Project | Used for | License |
|---|---|---|
| [Sigil](https://github.com/Sigil-Ebook/Sigil) | hand-making and editing the Vol. 1 EPUB | GPL-3.0 |
| [EPUBCheck 5.3.0](https://github.com/w3c/epubcheck) | validating every build | BSD-3-Clause |
| [Java 21](https://openjdk.org) | runs EPUBCheck | GPL-2.0 with Classpath Exception (OpenJDK) |
| [Calibre](https://github.com/kovidgoyal/calibre) | e-book viewer; source of the Hunspell dictionaries | GPL-3.0 |
| [Git](https://git-scm.com) / [Git for Windows](https://gitforwindows.org) (Git Bash) | version control, shell | GPL-2.0 |

The pipeline's own scripts (`pipeline/`, `scripts/`) build, check and unpack EPUBs with the Python
standard library only (no `zip` tool needed).

## Planned, not used yet

| Project | Planned for | License |
|---|---|---|
| [Ollama](https://github.com/ollama/ollama) with a quantized 7–8B model (e.g. Qwen 2.5, Llama 3.1) | suspect detection, layer 3 (local LLM) | MIT (models under their own licenses) |
| [SearXNG](https://github.com/searxng/searxng) | self-hosted web lookups for unknown words | AGPL-3.0 |
| [Flask](https://github.com/pallets/flask) or static HTML | the review UI | BSD-3-Clause |
| [Jinja2](https://github.com/pallets/jinja) | XHTML templates for EPUB generation | BSD-3-Clause |

## Other tools

- [Claude Code](https://claude.com/claude-code) (Anthropic; not open source): writing the pipeline,
  documentation, and reading disputed scan crops as a third OCR vote (`.claude/rules/proofreading.md`).
- NVIDIA GeForce driver (CUDA 12): GPU for docTR and RoBERTa; the CUDA runtime comes with the PyTorch wheels.
