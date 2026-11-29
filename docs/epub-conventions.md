# EPUB conventions (from the hand-made Vol. 1)

Source: `lovecraft-selected-letters-1/src/` (EPUB 3 with a legacy NCX; Sigil 2.7).
Generated volumes must match this structure.

## Files
- `OEBPS/Text/`: `cover.xhtml`, `FrontFlap`, `TitlePage`, `Colophon`, `Frontispiece`, `Contents`, `Preface`,
  `HalfTitle`, `Pic*.xhtml` (illustration pages), **`Section0001…0178.xhtml` = one per letter**
  (`SectionNNNN` = letter number; in Vol. 2 the numbering continues from 179),
  `ErrataCorrected`, `ErrataUncorrected`, back matter (`BackFlap`, `BackCoverAnnotation`, `BackCover`), `nav.xhtml`.
- `OEBPS/ncx/toc.ncx`: generated from `nav.xhtml` by `pipeline/gen_ncx.py`.
- `OEBPS/Styles/stylesheet.css` (main), `sgc-nav.css` (hides the landmarks and page-list navs).
- `OEBPS/Fonts/`: `bodidlybold.otf` (titles), Georgia ×4 (body text; its default old-style figures match the printed book).
- Zip order: `epub_files.txt` (`mimetype` first; directories end with `/`).
- `content.opf` metadata: Arkham House, editors Derleth & Wandrei (`edt`), series "Selected Letters"
  with group-position, ISBN identifier plus a uuid `BookId`.

## Letter template
```html
<body>
  <div class="textBody">
    <div class="letterHeadingsBlock">
      <h1 class="letterTitle">2. TO MAURICE W. MOE</h1>
      <p class="letterHeading">598 Angell St.<br/>Providence, R. I.<br/>December 8, 1914</p>
      <p class="letterSalutation">Dear Sir:—</p>
    </div>
    <p>Body text … all <a id="page4"></a>that saves …</p>
    <p>. . . . .</p>
    <div class="signature">
      <p class="letterSignature3">With best wishes, I remain, Sir,</p>
      <p class="letterSignature2">Your most obt. humble servt.,</p>
      <p class="letterSignature1">H. P. Lovecraft</p>
    </div>
  </div>
</body>
```
- `<title>` must equal the `<h1>` text (`check_epub.py` warns otherwise).
- `letterHeading` is one class for all headings: a shrink-to-fit box (`display: table; margin-left: auto`)
  flush with the right margin, lines left-aligned inside, so short and long headings both fit.
  Keep a heading in ONE `<p>` with `<br/>` (separate `<p>`s would each align on their own); stepped lines
  use `<span style="padding-left: 1em;">` (letter 95).
- The salutation is a single `<p class="letterSalutation">`; a multi-line salutation uses `<br/>`
  (as the heading does), not several paragraphs, because each `letterSalutation` gets a 0.3em top margin.
- Signature lines step right-to-left: `letterSignature1` (flush right), `2` (margin-right 2em), `3` (5em),
  plus `letterSignature3center`, `letterSignatureAlignedLeft`, `letterSignatureLeftmost`, `signatureDate`,
  and per-line inline `margin-right` where the print layout needs it.
- Omitted passages: `<p>. . . . .</p>`, or a leading `. . . . .` at the start of a paragraph.
- Section break: `<p class="dinkus">* * * * *</p>`.
- Verse: `div.poemLeft` / `poemLeftWide` / `poemDefault`, `poemNarrow`, `poemNewStanza`,
  `singleIndent`, `doubleIndent`, `hangingDoubleIndent`, `poemTitleNormal` (one-line title), `poemTitleNormalLine1/2`, `poemTitleLeftItalic`, `poemAuthor`.
  Every verse line gets a 3em hanging indent (CSS) so a wrapped line reads as a continuation;
  on narrow screens (`max-width: 35em`) the poem width limits are dropped.
- Italic titles: `<i>…</i>`. Typography: em dash `—`, curly quotes `“ ” ‘ ’` (apostrophe and
  elisions such as *’tis, ’em, ’96* are `’`; never straight `"` `'` in text), `&amp;`.

## Page anchors
`<a id="pageN"></a>` at the exact point in the text where printed page N begins (roman `pagev`…`pagexxix`
in the Contents/Preface, arabic `page1`…`page362` in the body). They must be unique and in reading order.
Errata and Contents link to them.

## Cover and illustration pages
Full-screen pages sized with percentages of the screen, never `vh` (PocketBook ignores `vh`: an
`<img>` with a caption splits across screens, and Sigil's `100vh` cover div leaves a blank page after
the cover). Both kinds use `<html class="fullPage">` and `<body class="fullPage">`, link `stylesheet.css`,
and need `properties="svg"` on their manifest item.

Covers (`cover.xhtml`, `BackCover.xhtml`): a single `<svg class="fullPage" width="100%" height="100%"
preserveAspectRatio="xMidYMid meet" viewBox="0 0 W H">` holding the `<image>`.

Illustrations: one `<figure class="fullPage">` per screen. The image is an SVG at a percentage of the
screen height; the caption is an ordinary `<figcaption>`, so it follows the reader's font settings:
```html
<body class="fullPage">
  <h1 class="hidden">Young Alfred Galpin</h1>
  <figure class="fullPage">
    <svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" width="100%" height="90%"
         preserveAspectRatio="xMidYMax meet" role="img" aria-label="Young Alfred Galpin" viewBox="0 0 665 856">
      <image width="665" height="856" xlink:href="../Images/07_alfred_galpin.jpg"/>
    </svg>
    <figcaption class="illustrationCaption">Young Alfred Galpin</figcaption>
  </figure>
</body>
```
- SVG height: `90%` for a one-line caption, `85%` for a two-line one (Boston photo), `100%` with no caption
  (second image on `PicSpecimenOfLetters1`). Tested on a PocketBook Era.
- `xMidYMax` keeps the image right above its caption.
- A page anchor goes at the start of the `<figcaption>`, not on its own line (an extra line would overflow the screen).

## Contents page
`ol.contentLettersList > li` with `p.contentLetterTitle` ("RECIPIENT / DATE"), `div.contentLetterDescr`
holding the summary in `p.contentLetterDescrLastLine` and `p.contentLetterDescrPage` (a link to the letter's section).

## Footnote (only one in Vol. 1: Section0072)
```html
… Bush<a class="footnoteLink" epub:type="noteref" role="doc-noteref" id="footnote-01-backlink" href="#footnote-01">*</a> work …
</div>
<aside id="footnote-01" epub:type="footnote">
  <p><a class="footnoteAnchor" href="#footnote-01-backlink">*</a> Mr. Bush was one of …</p>
</aside>
```

## Errata pages
Grouped by letter (`Letter 3`; `Contents` for front matter). The wrong form is in `<b>`, followed by `⇒`, the
correct form and an optional `<i>` note:
```html
<div class="errataGroup">
  <p class="errataHeader">Letter 3</p>
  <ul class="errataItem">
    <li><span class="errataPage"><a href="Section0003.xhtml#page8">Page 8</a>: </span>over past <b>granduer</b> ⇒ grandeur</li>
  </ul>
</div>
```
The page label links to the page anchor (a range links to its first page). Write entries with a
plain label and run `pipeline/link_errata.py <volume-dir>` to add or refresh the links. In the
examples below, the links are left out.
`ErrataCorrected.xhtml` lists fixes applied in the text; `ErrataUncorrected.xhtml` lists suspected
errors left as printed (often with "?" or a note).

Entry forms (checked by `pipeline/check_errata.py`; procedure in `.claude/rules/errata.md`):
- Page label `Page 8: ` or `Pages 54–55: ` (en dash), roman for front matter (`Page x: `), inside the span.
- Corrected: `context <b>misprint</b> context ⇒ fix`; two fixes in one entry: `⇒ hovels; Portuguese`;
  optional note `⇒ fix (<i>note</i>)`. Pure punctuation/insertion fixes: `quoted text ⇒ <i>comma removed</i>`.
- Uncorrected: `context <b>word</b> context ⇒ <i>perhaps "x"; note</i>`: always a note, never a bare replacement.
- Inline notes: one short clause (at most ~70 characters), lower-case start, no final period,
  parentheses outside the `<i>`. Bold only on the misprint.
- Longer comments go into a note block at the end of the entry, written as full sentences (capital
  letter, final period), upright text with `<i>` only for titles. Uncorrected entries keep a short
  inline suggestion before it:
  ```html
  <li><span class="errataPage">Page 257: </span>I am grateful, as before, <b>of</b> the charity ⇒ <i>perhaps "for"</i>
    <p class="errataNote">"Grateful of" is unusual wording, but may be a deliberate archaism by Lovecraft.</p>
  </li>
  ```
  A note with several paragraphs or a list uses `<div class="errataNote">` with `<p>`s and a `<ul>`
  (list items end with `;`, the last with `.`).
- One `<ul>` per letter; letters ascending; pages ascending within a letter. Book-wide changes
  (`a. m. → a.m.`) go in a first group headed `Throughout the book`, without a page span.
- Suspects that were checked and found correct (old conventions, legitimate archaic forms) go at the
  end of `ErrataUncorrected.xhtml` under `<h2>Checked, not errors</h2>`, as `⇒ <i>not an error</i>`
  plus a note block; that section is ordered by letter on its own.
Optional draft for both lists: `lovecraft-selected-letters-<N>/misprints.md`, notes on suspects not yet
written up as entries. The errata pages are the record; the draft may be missing.
