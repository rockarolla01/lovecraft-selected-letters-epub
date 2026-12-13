# Body-text font: requirements, search history, pitfalls

The body text of the EPUBs is set in **Vollkorn** (4 styles), built by `pipeline/make_fonts.py`.
Until Dec 2026 it was Literata. This file records why, what else was tried, and what goes wrong
with fonts in this project. Embedding conventions: `docs/epub-conventions.md`.

## Requirements

- Reads well on e-ink (PocketBook, Onyx): solid strokes, no hairline serifs, generous x-height.
- **Old-style figures** as the *default* digits: the printed book uses them (its `1` looks like a
  small `I`), and many readers ignore `font-feature-settings: "onum"`.
- A **true italic with a visible slant**, plus Bold and Bold Italic.
- Every character of the text: Latin with accents (`é ë ö Ë Ā ā Ī`), **Greek including polytonic**
  (Vol. 1: `ἀ ἡ Ἀ Ἠ Ἔ` besides monotonic `Θεοβάλδος` etc.), Cyrillic (Vol. 1: `А Б В Д Е И К Л М Н Т Ъ`
  and the old/Ukrainian `Є І`), `⅛ ½ ¼ °`, `″`, `⇒` (errata lists).
- A license that allows embedding a *modified* (subset, converted) font: SIL OFL is ideal.
- Loads on PocketBook (see pitfalls: CFF outlines, not TrueType from variable fonts).

## All fonts considered

"Checked" = the font files were inspected and/or test-built against the Vol. 1 text; "from memory" =
named as a candidate only, facts not verified. Polytonic = Greek with breathings (`ἀ ἡ Ἔ`), which
Vol. 1 needs.

| Font | Checked? | Pros | Cons | Verdict |
|---|---|---|---|---|
| **Vollkorn** | checked, test EPUB built | OFL, no reserved name; variable `wght` 400–900, 4 styles; `onum`; italic slant 11°; dark, sturdy strokes, good on e-ink; full Cyrillic; monotonic Greek; `⇒` | no polytonic Greek (5 Vol. 1 letters built by `add_breathings`; circumflex, iota subscript, `ῥ` not buildable → EB Garamond fallback); x-height 458 vs Literata's 507, ~10 % smaller; kerns `.,` apart (+80), "St.," gap (user: fine) | **chosen** (Dec 2026) |
| **Garamond Libre** 1.4 | checked, trial fonts built | X11 license (permissive); 4 static CFF styles, correctly named; `onum`; true Garamond italic 12–14°; complete polytonic Greek (233 letters, designed) and Cyrillic, so later volumes never need a Greek fallback; no `.,` kerning; 150–260 KB per style after processing; classic book look | lacks `⇒` (EB Garamond); small x-height (407), lighter strokes (~10 % thinner than Vollkorn) and fine hairlines, may look grey on e-ink; weak bold (stem/x-height 0.26 vs Vollkorn 0.31); historical Greek forms (curly `ϐ`, cursive italic Greek); static `.otf` sources need a CFF-input path in `make_fonts.py`; no license file in the release zip | runner-up; best for Greek; not tested on the reader |
| **Literata** | checked, used for Vol. 1 until Dec 2026 | OFL; designed for e-reading, large x-height (507); variable (`opsz`, `wght`); `onum`; Greek incl. polytonic; Cyrillic | italic nearly upright (2°): italics hard to tell apart on the reader; lacked `⇒`; (our build misnamed Bold/BoldItalic, fixed since by `set_style`) | replaced |
| **EB Garamond** | checked (as donor) | OFL; variable `wght` 400–800; `onum` (`.osf`); strong italic slant; Greek incl. polytonic, Cyrillic, `⇒`; closest to period book type | thin hairlines, small x-height (400) on e-ink; its Greek is slanted, calligraphic (Porson-like) | kept as **donor** for missing glyphs (scaled to the x-height, weight 500/800) |
| **Bookerly** (Amazon) | used in the first Vol. 1 (Sigil), before Nov 2026 | designed for e-reading; installable embedding allowed (fsType 0) | proprietary; lining digits by default, and PocketBook ignores `onum`, so no old-style figures there; its TrueType files did not load on the PocketBook (sans-serif fallback); ~450 KB per style | rejected for the license |
| **Georgia** (Microsoft) | checked (Nov 2026) | old-style digits by default, no `onum` needed; designed for low-resolution screens, large x-height (0.481 em), reads well on e-ink; ~210 KB per style; its unmodified TrueType files loaded on the PocketBook (second font test) | proprietary; flagged `1` with a foot, unlike the book's `I`-like `1`; wider, more modern letters than the printed Garamond | rejected for the license; size reference for the other candidates |
| **Gelasio** | checked, test EPUB built (Nov 2026) | OFL; designed as a free stand-in for Georgia with the same proportions (lowercase 100 % of Georgia); old-style digits once made default; looked almost identical to Georgia | no Greek, no Cyrillic (taken from EB Garamond, lighter than the text); Georgia's flagged `1` | lost to Literata |
| **Cormorant Garamond** | tried on the reader (Nov 2026) | OFL; elegant Garamond | display font for large sizes: small lowercase, very thin hairlines that fade on e-ink; the user found it hard to read | rejected |
| **Quivira** 4.1 | checked, prototype with old-style digits | covers every Vol. 1 character incl. polytonic Greek and Cyrillic, ~11 000 glyphs | Regular only (reader fakes italic and bold); no old-style digits (prototype borrowed EB Garamond's, scaled ×2.25); name table "All Rights Reserved", no license file; OFL glyphs mixed in would force OFL; 1.5 MB before subsetting | rejected |
| **Benne** | checked | OFL | Latin only: no Greek, no Cyrillic, 55 Vol. 1 characters missing; Regular only; no `onum` | rejected |
| **Garogier** | checked | basic Greek; small caps, historical forms (`hist`) | GPL v2 without font exception (awkward for embedding); no polytonic, no Cyrillic; lacks `é ë ö Ë Ā ā Ī ″ ⅛`; Regular only; 302 glyphs | rejected |
| **Tenderness** | checked | CC0 | 100-glyph display font: lacks even dashes, `é`, `°`, `½`; no Greek, no Cyrillic; Regular only | rejected |
| **Source Serif 4** | from memory | OFL; sturdy, large x-height, good on e-ink; `opsz` axis like Literata; `onum`; slanted italic; Greek and Cyrillic | polytonic coverage unknown; modern, neutral look | not tried |
| **Alegreya** | from memory | OFL; dark, lively, made for literature; `onum`; calligraphic slanted italic; Greek and Cyrillic | polytonic coverage unknown; distinctive look | not tried |
| **Libertinus Serif** | from memory | OFL; scholarly; very wide coverage (Greek, Cyrillic) | fairly thin strokes on e-ink | not tried |
| **Crimson Pro** | from memory | OFL; elegant slanted italic; `onum`; Cyrillic | no Greek (would need a fallback) | not tried |
| **Spectral** | from memory | OFL; designed for screens; slanted italic; Cyrillic | no Greek; light colour | not tried |
| **XCharter** | from memory | very readable at low resolution; old-style figures; slanted italic | no Greek, no Cyrillic | not tried |

To check:
Charis SIL, Merriweather, Alegreya, Letters Garamond.

## History of the search (Dec 2026)

1. **Literata** (Vol. 1 as made in Sigil). Fine on e-ink, has `onum`, Greek and Cyrillic, but:
   - its italic is nearly upright by design: `italicAngle` −2°, measured stem slant ~2.4° (a usual
     book italic is 10–15°), so on a reader italics are barely distinguishable;
   - our build named Bold as "Regular" and Bold Italic as "Italic" (same PostScript name as the
     italic), so readers could treat two files as one font (fixed since: `set_style`);
   - it lacked `⇒`, taken from EB Garamond.
   Ways to get a slant were considered: shearing the italic outlines in `make_fonts.py` (works, but a
   mechanical slant distorts round letters beyond ~10°), CSS `font-style: oblique 10deg` (ignored by
   most readers when an italic font is embedded), or another font. We chose another font.
2. **Candidate list** (from memory, not all verified): Source Serif 4, Alegreya, Vollkorn,
   EB Garamond (thin hairlines and small x-height on e-ink), Libertinus Serif, Crimson Pro and
   Spectral (no Greek), XCharter (no Greek, no Cyrillic).
3. **Fonts the user supplied** (`assets/*.zip`, not in git), checked against the Vol. 1 text:
   | Font | Greek | Cyrillic | Styles | License | Verdict |
   |---|---|---|---|---|---|
   | Benne | no | no | Regular | OFL | 55 characters missing, no `onum` |
   | Garogier | basic only, no polytonic | no | Regular | GPL v2, no font exception | also lacks `é ë ö Ë Ā ā Ī ″ ⅛`; GPL is awkward for embedding |
   | Tenderness | no | no | Regular | CC0 | 100-glyph display font, lacks even dashes |
   | Quivira | full, incl. polytonic | full | Regular | name table "All Rights Reserved", no license file | covers every Vol. 1 character, but no old-style digits and no italic/bold |
   For Quivira a prototype added EB Garamond's old-style digits, scaled to Quivira's x-height
   (×2.25; stroke/x-height 0.175 vs 0.167, so they matched). Rejected: readers would fake the
   italic and bold, the license is unclear, and OFL glyphs mixed into it would oblige the result to
   be OFL.
4. **Vollkorn** (chosen): OFL 1.1 with no Reserved Font Name (so the modified font may keep the
   name), variable `wght` 400–900 roman and italic, `onum`, italic slant 11°, 4 styles, full Cyrillic,
   monotonic Greek, `⇒`. Missing: polytonic Greek, which `make_fonts.py` now builds from Vollkorn's
   own accents (below). The user accepted it from sample renders and a Vol. 1 test build, including
   the punctuation spacing (below).
5. **Garamond Libre** 1.4 (GitHub `dbenjaminmiller/garamond-libre`, checked after the switch):
   trial fonts built through the pipeline (CFF sources converted to TrueType first) and rendered
   against Vollkorn. Strongest Greek of all candidates, but lighter and smaller on the page; the
   user kept Vollkorn and did not ask for a test EPUB.

## How the Vollkorn files are made (`pipeline/make_fonts.py`)

Per style: instance the variable font (`wght` 400/700) → make `onum` digits the default →
build missing polytonic Greek (`add_breathings`) → subset (Latin, Greek, Cyrillic, punctuation,
arrows, number forms + every character of the volume's text) → add anything still missing from
EB Garamond (`add_from_donor`) → set names and style flags (`set_style`) → convert to CFF `.otf`, merging overlapping contours
(`to_cff`, with skia-pathops).

**Polytonic Greek** (`add_breathings`): a letter is decomposed with `unicodedata`; Vollkorn's tonos
form of its base letter (a composite: letter + acute) shows where the accent goes, and the marks
go there: breathing and/or accent side by side, centred over lower-case letters, to the left of
capitals (which move right by `CAP_GAP`, and never overhang a preceding `(`). The rough breathing,
absent from Vollkorn, is the smooth one (U+0313) turned 180°. Handled: smooth and rough breathing,
acute (oxia), grave (varia), on α ε η ι ο υ ω and capitals. **Not handled**: circumflex
(perispomeni, `τῆς`), iota subscript (`τῷ`), diaeresis with a breathing or grave, rho with a
breathing (`ῥ`: no tonos form to copy). Any of those in a volume's text makes `add_from_donor` take
the **whole** Greek alphabet from EB Garamond, so that no word mixes two designs. Those glyphs are
scaled to Vollkorn's x-height at a weight matching its stems (EB Garamond 500 for Regular/Italic;
800 for Bold, still lighter than Vollkorn Bold). EB Garamond's Greek is a slanted, calligraphic
(Porson-like) design, so it looks foreign next to Vollkorn: if a later volume needs it, consider
extending `add_breathings` (circumflex from Vollkorn's tilde, iota subscript from a small iota)
instead, and check the result visually.

Only the polytonic letters a volume's text uses are built, so **each volume needs its own font
build**; `make_fonts.py --check-only` (step of `/epub-check-build`) reports characters the embedded
fonts lack.

## Pitfalls

- **PocketBook and TrueType instances**: PocketBook fails to load TrueType fonts instanced from
  variable fonts (text falls back to sans-serif) but loads CFF `.otf` fine. Always convert to CFF,
  media type `font/otf`.
- **Overlapping contours must be removed for CFF**: variable fonts draw ~60 % of Vollkorn's glyphs
  as overlapping shapes (the bar of `4` and `T`, the arms of `E`, the stems of `h p r`), which TrueType
  rasterisers handle through the OVERLAP flag. Converted to CFF as they were (Dec 2026 builds), they
  showed as light seams inside those letters at small sizes on a PC (in a browser and in the Windows
  font preview), gone when enlarged; the PocketBook rendered them fine. `to_cff` merges each glyph's
  contours with `pathops.simplify` (outline shape unchanged within 0.25 % of ink area). Pillow/FreeType
  sample renders do not show the seams: check new fonts in a browser on Windows as well as on the reader.
- **Readers ignore OpenType features** (`font-feature-settings`), so old-style digits must be the
  default `cmap` digits, not a feature.
- **Instancing keeps the default instance's names**: without renaming, Bold is "Regular" and Bold
  Italic is "Italic" with the same PostScript name; readers may merge them. `set_style` sets name
  IDs 1/2/3/4/6, removes 16/17/21/22/25, and sets `macStyle` and `fsSelection` bits.
- **Synthetic italic/bold**: a family without real italic/bold files gets slanted/emboldened by the
  reader, differently on each device. CSS `oblique <angle>` does not help with an embedded italic.
- **Polytonic Greek is often missing** from text fonts that "have Greek" (Vollkorn has monotonic
  only; Literata had both): check the actual characters of the text, not the script name.
- **Donor glyphs must be scaled to the x-height and matched in weight**, not just to the em;
  EB Garamond's x-height (400/1000) is much smaller than Vollkorn's (458/1000).
- **x-height changes the apparent size**: Vollkorn's lowercase is ~10 % smaller than Literata's
  (458 vs 507) at the same font size. Left as is; raise the body `font-size` in CSS if wanted.
- **Kerning between punctuation**: Vollkorn kerns `.,` `..` `,.` `,,` *apart* (+80 Regular, +70
  Italic, +38 Bold; Italic also `.;` `.:` +50), on top of the comma's 60-unit side bearings, so
  "St.," shows a gap of ~0.19 em. The user found it fine; to tighten, zero those pairs in GPOS.
- **Sample images rendered with Pillow** (no libraqm) apply no kerning or GSUB: they show default
  `cmap` glyphs and side bearings only. Check spacing on the device.
- **Licenses**: OFL allows modified versions only under the OFL, and not under a Reserved Font
  Name (Gravitas One reserves its name, so it is embedded unmodified). GPL fonts without the font
  exception and fonts with no license file are avoided. Ship the license text with the fonts
  (`OFL-Vollkorn.txt`, which also carries EB Garamond's copyright for donor glyphs).
