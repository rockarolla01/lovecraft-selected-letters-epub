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
- `OEBPS/Fonts/`: `bodidlybold.otf` (titles), Bookerly ×4 (body fallback after Georgia).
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
- Heading variants: `letterHeadingMid`, `letterHeadingLong` for wider address blocks.
- Signature lines step right-to-left: `letterSignature1` (flush right), `2` (margin-right 2em), `3` (5em),
  plus `letterSignature3center`, `letterSignatureAlignedLeft`, `letterSignatureLeftmost`, `signatureDate`,
  and per-line inline `margin-right` where the print layout needs it.
- Omitted passages: `<p>. . . . .</p>`, or a leading `. . . . .` at the start of a paragraph.
- Section break: `<p class="dinkus">* * * * *</p>`.
- Verse: `div.poemLeft` / `poemLeftWide` / `poemDefault`, `centerNoMargins`, `poemNewStanza`,
  `doubleIndent`, `hangingDoubleIndent`, `poemTitleNormalLine1/2`, `poemTitleLeftItalic`, `poemAuthor`.
- Italic titles: `<i>…</i>`. Typography: em dash `—`, curly quotes, `&amp;`.

## Page anchors
`<a id="pageN"></a>` at the exact point in the text where printed page N begins (roman `pagev`…`pagexxix`
in the Contents/Preface, arabic `page1`…`page362` in the body). They must be unique and in reading order.
Errata and Contents link to them.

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
Grouped by letter number (`Contents` for front matter). The wrong form is in `<b>`, followed by `⇒`, the
correct form and an optional `<i>` note:
```html
<div class="errataGroup">
  <p class="errataHeader">3</p>
  <ul class="errataItem">
    <li><span class="errataPage">Page 8: </span>over past <b>granduer</b> ⇒ grandeur</li>
  </ul>
</div>
```
`ErrataCorrected.xhtml` lists fixes applied in the text; `ErrataUncorrected.xhtml` lists suspected
errors left as printed (often with "?" or a note).

Entry forms (checked by `pipeline/check_errata.py`; procedure in `.claude/rules/errata.md`):
- Page label `Page 8: ` or `Pages 54–55: ` (en dash), roman for front matter (`Page x: `), inside the span.
- Corrected: `context <b>misprint</b> context ⇒ fix`; two fixes in one entry: `⇒ hovels; Portuguese`;
  optional note `⇒ fix (<i>note</i>)`. Pure punctuation/insertion fixes: `quoted text ⇒ <i>comma removed</i>`.
- Uncorrected: `context <b>word</b> context ⇒ <i>perhaps "x"; note</i>`: always a note, never a bare replacement.
- Notes: lower-case start, no final period, parentheses outside the `<i>`. Bold only on the misprint.
- One `<ul>` per letter; letters ascending; pages ascending within a letter. Book-wide changes
  (`a. m. → a.m.`) go in a first group headed `Throughout the book`, without a page span. The trailing commented-out block in
`ErrataUncorrected.xhtml` is the user's entry template; keep it inside the comment.
Working notes for both lists: `lovecraft-selected-letters-1/misprints.md`.
