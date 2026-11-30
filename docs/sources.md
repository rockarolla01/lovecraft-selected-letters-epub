# Source PDFs (findings from inspection, 2026-11-11)

PDFs live in `lovecraft-selected-letters-N/pdf_source/` (ignored by git). Inspect them with
`pipeline/inspect_pdf.py`. Many of these PDFs make MuPDF print font errors (`HiddenHorzOCR`);
the script silences them.

## Vol. 1: two different scans; each may lack pages the other has

| File | Content | OCR suitability |
|---|---|---|
| `01 - Selected Letters I (1911-1924) 01.pdf` (591 MB) | 210 PDF pages, each a **phone photo of a two-page spread**, RGB, ~2700–2900 px wide (~1400 px per book page, ~270 dpi). Pages curve toward the spine; a thumb sometimes covers the edge. | Good after splitting + de-warping (ScanTailor Advanced). |
| `01 - Selected Letters I (1911-1924) 02 - compressed.pdf` (48 MB) | 374 single-page phone photos, slightly curved, fingers visible at times. **Only ~500×800 px per page** (x-height ~8 px). No uncompressed original exists. | Weak: use to fill missing pages and as a low-weight vote. |

Layout of scan `01` (checked 2026-11-29): no PDF page has a `/Rotate` flag, and every image is a
JPEG with EXIF orientation 1, so what a PDF viewer shows is what the image holds. 189 images are
landscape (upright spreads); 21 are portrait, of three kinds:
- **single pages**: jacket flaps and the front matter (PDF p. 1–3, 13, 18), plates (67, 68, 117–118,
  175), single text pages (66, 69, 173, 176), back matter (208, 210);
- **spreads photographed sideways (90°)**: 191, 192, 193, 199 (the direction varies);
- **jacket at an angle**: 209.

A landscape spread could still be upside down (180°); aspect ratio can't show that. Scan `02` is
one page per image throughout (373 portrait, p. 308 landscape).

Both have poor existing text layers (e.g. `p8EFACE`, `SELBCTBD LBtr11`): use as a weak vote only.

## Vol. 2: one scan (two files)

- `02 - Selected Letters II (1925-1929) 01.pdf` (393 pages) and
  `02 - Selected Letters II (Arkham House, 1968) - with content.pdf` (408 pages) are the **same scan**:
  identical text layers, and the second has 15 extra contents-page images at the front
  (its page *i*+15 = the first file's page *i*).
- Pages are flat, clean, black-and-white; **no de-warping needed**.
- ~174 pages contain **no image at all**: the scan was vectorised into traced glyph fonts (Type0,
  ClearScan-like). Render the page (e.g. 300–400 dpi via PyMuPDF) instead of extracting images.
  Risk: glyphs the vectoriser merged or swapped are baked in, so language-level checks matter more.
- The other pages mostly carry only small 1-bit image fragments (~100×60 px at 300 dpi): bitmap
  pieces the vectoriser left as-is, mixed with vector glyphs. Only a few pages are whole-page images
  (~556×827 px RGB, i.e. low resolution). Either way, **render whole pages** for OCR.
- **Old-style numerals:** `1` resembles `I`; the text layer shows `I 7 29`, `1 o Barnes St.`, `Octr. 1 5`.
- Running heads are letter-spaced small caps ("SELECTED LETTERS"); letter titles like
  `214. TO WILFRED BLANCH TALMAN`, with right-aligned place/date, then the salutation.
- The PDF page → printed page offset is **not constant** (illustration pages), so map pages by
  reading the printed folio.
- `lovecraft-selected-letters-2/draft.txt` was typed by hand (Contents/front matter so far), not OCR.
- Letter numbering continues from Vol. 1: **Vol. 2 starts at letter 179**.
