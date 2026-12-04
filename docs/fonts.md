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

## How the Vollkorn files are made (`pipeline/make_fonts.py`)

Per style: instance the variable font (`wght` 400/700) → make `onum` digits the default →
build missing polytonic Greek (`add_breathings`) → subset (Latin, Greek, Cyrillic, punctuation,
arrows, number forms + every character of the volume's text) → add anything still missing from
EB Garamond (`add_from_donor`) → set names and style flags (`set_style`) → convert to CFF `.otf`.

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
