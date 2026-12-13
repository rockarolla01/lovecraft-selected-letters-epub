"""Build the body-text fonts embedded in the EPUBs (Vollkorn, 4 styles) as e-reader-safe CFF .otf files.

Usage:
    python -I pipeline/make_fonts.py <src_dir> [--cache fonts_cache] [--check-only]

Writes <src_dir>/OEBPS/Fonts/Vollkorn-{Regular,Bold,Italic,BoldItalic}.otf and OFL-Vollkorn.txt.
Requires fontTools, cffsubr and skia-pathops (`.venv/Scripts/python -m pip install fonttools cffsubr skia-pathops`).

Why the fonts are processed instead of embedded as downloaded:
- PocketBook readers fail to load TrueType fonts instanced from variable fonts (the text falls
  back to a sans-serif), but load CFF-outline (.otf) fonts fine. So every style is converted to
  CFF outlines and saved as .otf with media-type font/otf.
- The book's printed type has old-style figures; many readers ignore `font-feature-settings`,
  so the `onum` figures are made the font's default digits (proportional .osf where present).
- Fonts are subset to Latin, Greek, Cyrillic, general punctuation, arrows and number forms,
  plus every character used in <src_dir>'s text, to keep the files small (~200 KB each).
- Vollkorn has monotonic Greek only. The polytonic letters the text uses (breathings, e.g. ἀ ἡ Ἀ Ἔ)
  are built from Vollkorn's own parts: the breathing (U+0313; the rough one is it turned 180°)
  goes where Vollkorn puts the tonos on the same letter (see add_breathings).
- Characters the font still lacks are copied from EB Garamond (same license); currently none
  for Vol. 1 (Literata lacked U+21D2 RIGHTWARDS DOUBLE ARROW, used in the errata lists). If a font covers Greek or
  Cyrillic only partly, that whole alphabet is taken from EB Garamond, so a word is never
  set in two styles.

Sources (SIL Open Font License 1.1, no Reserved Font Names) are downloaded from the
google/fonts repository into --cache (ignored by git) on first use.
"""

import argparse
import html
import io
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.varLib.instancer import instantiateVariableFont
import cffsubr
import pathops

GF = "https://github.com/google/fonts/raw/main/ofl/"
SOURCES = {
    "Vollkorn.ttf": GF + "vollkorn/Vollkorn%5Bwght%5D.ttf",
    "Vollkorn-Italic.ttf": GF + "vollkorn/Vollkorn-Italic%5Bwght%5D.ttf",
    "OFL-Vollkorn.txt": GF + "vollkorn/OFL.txt",
    "EBGaramond.ttf": GF + "ebgaramond/EBGaramond%5Bwght%5D.ttf",
    "EBGaramond-Italic.ttf": GF + "ebgaramond/EBGaramond-Italic%5Bwght%5D.ttf",
    "OFL-EBGaramond.txt": GF + "ebgaramond/OFL.txt",
}
FAMILY = "Vollkorn"
# style -> (variable source, weight)
STYLES = {
    "Regular": ("Vollkorn.ttf", 400),
    "Bold": ("Vollkorn.ttf", 700),
    "Italic": ("Vollkorn-Italic.ttf", 400),
    "BoldItalic": ("Vollkorn-Italic.ttf", 700),
}
# Donor weights match Vollkorn's stems once scaled to its x-height (stem/x-height: Vollkorn 400 0.197,
# EB Garamond 500 0.199; Vollkorn 700 0.310, EB Garamond 800, its heaviest, 0.262).
DONOR = {"Regular": ("EBGaramond.ttf", 500), "Bold": ("EBGaramond.ttf", 800),
         "Italic": ("EBGaramond-Italic.ttf", 500), "BoldItalic": ("EBGaramond-Italic.ttf", 800)}
OPSZ = 12  # optical size for running text (fonts with an opsz axis)
GRAVE, ACUTE, PSILI, DASIA = 0x300, 0x301, 0x313, 0x314
CAP_GAP = 70   # extra room between a capital and the breathing(s) set to its left
MARK_GAP = 45  # between a breathing and an acute set side by side
MIN_LSB = 25   # a built letter never overhangs the character before it, e.g. "(" in "(Ἀφροδίτη)"
RANGES = [(0x20, 0x24F), (0x300, 0x36F), (0x370, 0x3FF), (0x400, 0x4FF), (0x1E00, 0x1EFF),
          (0x1F00, 0x1FFF), (0x2000, 0x206F), (0x20A0, 0x20CF), (0x2100, 0x218F), (0x2190, 0x21FF)]
SCRIPTS = [lambda c: 0x370 <= c <= 0x3FF or 0x1F00 <= c <= 0x1FFF,  # Greek
           lambda c: 0x400 <= c <= 0x4FF]                             # Cyrillic


def fetch(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        p = cache / name
        if not p.exists():
            print(f"downloading {name}")
            with urllib.request.urlopen(url) as r:
                p.write_bytes(r.read())


def book_chars(src: Path) -> set[int]:
    chars = set()
    for p in (src / "OEBPS" / "Text").glob("*.xhtml"):
        t = p.read_text(encoding="utf-8").split("<body", 1)[-1]
        chars |= {ord(c) for c in html.unescape(re.sub(r"<[^>]+>", " ", t)) if ord(c) >= 0x20}
    return chars


def static(path: Path, weight: int) -> TTFont:
    f = TTFont(path)
    if "fvar" in f:
        loc = {}
        for a in f["fvar"].axes:
            v = a.defaultValue
            if a.axisTag == "wght":
                v = weight
            elif a.axisTag == "opsz":
                v = min(max(OPSZ, a.minValue), a.maxValue)
            loc[a.axisTag] = v
        f = instantiateVariableFont(f, loc)
    return f


def oldstyle_default(f: TTFont) -> str:
    g = f["GSUB"].table if "GSUB" in f else None
    lookups = {i for fr in (g.FeatureList.FeatureRecord if g else []) if fr.FeatureTag == "onum"
               for i in fr.Feature.LookupListIndex}
    m = {}
    for i in lookups:
        for st in g.LookupList.Lookup[i].SubTable:
            st = getattr(st, "ExtSubTable", st)
            m.update(getattr(st, "mapping", {}))
    if not m:
        return "no onum feature: digits left as they are"
    names = set(f.getGlyphOrder())
    for t in f["cmap"].tables:
        for cp in range(0x30, 0x3A):
            if t.cmap.get(cp) in m:
                new = m[t.cmap[cp]]
                if new.endswith(".tosf") and new[:-5] + ".osf" in names:
                    new = new[:-5] + ".osf"
                t.cmap[cp] = new
    return "old-style digits made default"


def _bbox(f: TTFont, name: str) -> tuple:
    g = f["glyf"][name]
    g.recalcBounds(f["glyf"])
    return g.xMin, g.yMin, g.xMax, g.yMax


def _component(name: str, x: int, y: int) -> GlyphComponent:
    c = GlyphComponent()
    c.glyphName, c.x, c.y, c.flags = name, round(x), round(y), 0
    return c


def _add_glyph(f: TTFont, name: str, glyph, adv: int, cp: int) -> None:
    glyf = f["glyf"]
    glyf[name] = glyph
    glyph.recalcBounds(glyf)
    if glyph.isComposite() and glyph.xMin < MIN_LSB:
        d = MIN_LSB - glyph.xMin
        for c in glyph.components:
            c.x += d
        adv += d
        glyph.recalcBounds(glyf)
    f["hmtx"][name] = (adv, glyph.xMin if glyph.numberOfContours else 0)
    for t in f["cmap"].tables:
        if t.isUnicode():
            t.cmap[cp] = name


def add_breathings(f: TTFont, need: set[int]) -> str:
    """Build the polytonic Greek letters of `need` the (TrueType) font lacks, from its own parts.

    A letter like U+1F0C (Alpha + psili + oxia) is decomposed with unicodedata; the font's tonos form
    of the base letter (e.g. U+0386, a composite base + acute) shows where the accent goes. The
    breathing and/or accent go there (side by side, the breathing to the left); on capitals the
    letter moves right by CAP_GAP so the marks, wider than the tonos, clear it. Handled: psili,
    dasia, oxia (acute), varia (grave), on letters that have a tonos form. Not handled, so left to
    the donor font: perispomeni (circumflex), ypogegrammeni (iota subscript), diaeresis with a
    breathing or grave, and rho with a breathing (no tonos form to copy the position from)."""
    cm = f.getBestCmap()
    todo = sorted(c for c in need - set(cm) if 0x1F00 <= c <= 0x1FFF)
    if not todo or "glyf" not in f or PSILI not in cm:
        return "polytonic Greek: nothing to build"
    glyf, gs = f["glyf"], f.getGlyphSet()
    marks = {PSILI: cm[PSILI]}
    if DASIA in cm:
        marks[DASIA] = cm[DASIA]
    else:  # rough breathing = smooth one turned 180 degrees about the centre of its box
        x0, y0, x1, y1 = _bbox(f, cm[PSILI])
        pen = TTGlyphPen(None)
        gs[cm[PSILI]].draw(TransformPen(pen, (-1, 0, 0, -1, x0 + x1, y0 + y1)))
        marks[DASIA] = "uni0314"
        _add_glyph(f, "uni0314", pen.glyph(), 0, DASIA)
    built = []
    for cp in todo:
        s = unicodedata.normalize("NFD", chr(cp))
        base, accents = s[0], [ord(c) for c in s[1:]]
        breath = [a for a in accents if a in (PSILI, DASIA)]
        accent = [a for a in accents if a in (ACUTE, GRAVE)]
        if not accents or len(breath) > 1 or len(accent) > 1 or set(accents) - {PSILI, DASIA, ACUTE, GRAVE}:
            continue
        with_tonos = unicodedata.normalize("NFC", base + chr(ACUTE))  # two characters if none exists (rho)
        tonos = cm.get(ord(with_tonos)) if len(with_tonos) == 1 else None
        tg = glyf[tonos] if tonos else None
        if tg is None or not tg.isComposite() or len(tg.components) != 2:
            continue
        if accents == [ACUTE]:  # oxia letters (U+1F71 ...) are canonically the tonos letters
            for t in f["cmap"].tables:
                if t.isUnicode():
                    t.cmap[cp] = tonos
            built.append(chr(cp))
            continue
        capital = base.isupper()
        b, acc = tg.components
        ax0, ay0, ax1, _ = _bbox(f, acc.glyphName)
        ax0, ax1, ay0 = ax0 + acc.x, ax1 + acc.x, ay0 + acc.y
        seq = [marks[a] for a in breath]  # left to right: breathing, then accent
        if accent == [ACUTE]:
            seq.append(acc.glyphName)
        elif accent == [GRAVE]:
            grave = cm.get(GRAVE)
            if grave and capital and grave + ".case" in glyf.glyphs:
                grave += ".case"
            if not grave:
                continue
            seq.append(grave)
        boxes = [_bbox(f, n) for n in seq]
        w = sum(x1 - x0 for x0, _, x1, _ in boxes) + MARK_GAP * (len(seq) - 1)
        # capitals: marks to the left of the letter, ending where the tonos ends;
        # lower case: marks above, centred where the tonos is
        left = ax1 - w if capital else (ax0 + ax1) / 2 - w / 2
        comps = [_component(b.glyphName, b.x + (CAP_GAP if capital else 0), b.y)]
        for n, (x0, y0, x1, _) in zip(seq, boxes):
            comps.append(_component(n, left - x0, ay0 - y0))
            left += x1 - x0 + MARK_GAP
        g = Glyph()
        g.numberOfContours, g.components = -1, comps
        _add_glyph(f, "uni%04X" % cp, g, f["hmtx"][tonos][0] + (CAP_GAP if capital else 0), cp)
        built.append(chr(cp))
    order = list(glyf.glyphOrder) + [n for n in glyf.glyphs if n not in glyf.glyphOrder]
    f.setGlyphOrder(order)
    glyf.glyphOrder = order
    f["maxp"].numGlyphs = len(order)
    return "polytonic Greek built: " + ("".join(built) or "-")


def do_subset(f: TTFont, unicodes) -> TTFont:
    opts = subset.Options()
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    opts.drop_tables += ["vhea", "vmtx", "VORG", "STAT"]
    s = subset.Subsetter(opts)
    s.populate(unicodes=unicodes)
    s.subset(f)
    buf = io.BytesIO()
    f.save(buf)
    buf.seek(0)
    return TTFont(buf)


def add_from_donor(f: TTFont, donor: TTFont, need: set[int]) -> list[str]:
    cm, dcm = f.getBestCmap(), donor.getBestCmap()
    whole = {c for s in SCRIPTS for c in dcm if s(c) and any(s(x) and x not in cm for x in need)}
    # scale to the font's x-height, not just its em, so donor letters are as tall as the font's own
    xh, dxh = getattr(f["OS/2"], "sxHeight", 0), getattr(donor["OS/2"], "sxHeight", 0)
    k = xh / dxh if xh and dxh else f["head"].unitsPerEm / donor["head"].unitsPerEm
    gs = donor.getGlyphSet()
    added = []
    for cp in sorted((need - set(cm)) | whole):
        if cp not in dcm:
            continue
        rec = DecomposingRecordingPen(gs)
        gs[dcm[cp]].draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(TransformPen(pen, (k, 0, 0, k, 0, 0)))
        name = "uni%04X" % cp
        f["glyf"][name] = pen.glyph()
        if name not in f.getGlyphOrder():
            f.setGlyphOrder(f.getGlyphOrder() + [name])
        adv, lsb = donor["hmtx"][dcm[cp]]
        f["hmtx"][name] = (round(adv * k), round(lsb * k))
        for t in f["cmap"].tables:
            if t.isUnicode():
                t.cmap[cp] = name
        added.append("U+%04X" % cp)
    f["maxp"].numGlyphs = len(f.getGlyphOrder())
    return added


def set_style(f: TTFont, style: str) -> None:
    """Name and flag an instance as its style: instancing a variable font keeps the default
    instance's names, so without this Bold would be called "Regular" and BoldItalic "Italic" (same
    PostScript name), and readers may treat the two files as one font."""
    bold, italic = "Bold" in style, "Italic" in style
    sub = " ".join(w for w, on in (("Bold", bold), ("Italic", italic)) if on) or "Regular"
    nm = f["name"]
    for nid in (16, 17, 21, 22, 25):   # typographic / WWS names would contradict the ones below
        nm.removeNames(nameID=nid)
    for nid, val in ((1, FAMILY), (2, sub), (3, f"{FAMILY}-{style}"), (4, f"{FAMILY} {sub}"),
                     (6, f"{FAMILY}-{style}")):
        nm.setName(val, nid, 3, 1, 0x409)
        nm.setName(val, nid, 1, 0, 0)
    f["head"].macStyle = bold | italic << 1
    os2 = f["OS/2"]
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | italic | bold << 5 | (not (bold or italic)) << 6


def to_cff(tt: TTFont) -> TTFont:
    gs, order, hm = tt.getGlyphSet(), tt.getGlyphOrder(), tt["hmtx"].metrics
    charstrings = {}
    for g in order:
        # Variable TrueType glyphs are drawn as overlapping contours (a bar over a stem), which the
        # OVERLAP flags let TrueType rasterisers handle. In CFF the overlaps show as light seams at
        # small sizes on anti-aliasing readers, so merge them into one outline (CFF direction:
        # counter-clockwise outer contours). Components are decomposed on the way.
        path = pathops.Path()
        gs[g].draw(path.getPen(glyphSet=gs))
        pen = T2CharStringPen(hm[g][0], gs)
        pathops.simplify(path, clockwise=False).draw(pen)
        charstrings[g] = pen.getCharString()
    nm = tt["name"]
    ps = nm.getDebugName(6) or FAMILY
    fb = FontBuilder(tt["head"].unitsPerEm, isTTF=False)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(tt.getBestCmap())
    fb.setupCFF(ps, {"FullName": nm.getDebugName(4) or ps, "FamilyName": nm.getDebugName(1) or FAMILY},
                charstrings, {})
    fb.setupHorizontalMetrics(hm)
    fb.setupHorizontalHeader(ascent=tt["hhea"].ascent, descent=tt["hhea"].descent)
    fb.setupPost()
    f = fb.font
    for tag in ("OS/2", "name", "hhea", "GSUB", "GPOS", "GDEF", "cmap"):
        if tag in tt:
            f[tag] = tt[tag]
    f["head"].macStyle = tt["head"].macStyle
    for a in ("italicAngle", "underlinePosition", "underlineThickness"):
        setattr(f["post"], a, getattr(tt["post"], a))
    cffsubr.subroutinize(f)
    return f


def license_text(cache: Path) -> str:
    own = (cache / f"OFL-{FAMILY}.txt").read_text(encoding="utf-8")
    ebg = (cache / "OFL-EBGaramond.txt").read_text(encoding="utf-8")
    ebg_copyright = ebg.split("\n\n", 1)[0].strip()
    return (f"The {FAMILY}-*.otf fonts in this folder are modified versions of {FAMILY} (subset, converted\n"
            f"to CFF outlines, old-style figures made default, polytonic Greek letters composed from\n"
            f"the font's own accents), with any glyphs {FAMILY} lacks taken from EB Garamond.\n\n"
            f"{ebg_copyright}\n{own}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("fonts_cache"))
    ap.add_argument("--check-only", action="store_true",
                    help="report characters of the text missing from the embedded fonts; write nothing")
    args = ap.parse_args()
    fonts_dir = args.src / "OEBPS" / "Fonts"
    need = book_chars(args.src)

    if args.check_only:
        bad = 0
        for style in STYLES:
            p = fonts_dir / f"{FAMILY}-{style}.otf"
            miss = sorted(need - set(TTFont(p).getBestCmap()))
            if miss:
                bad = 1
                print(f"{p.name}: missing " + " ".join("U+%04X %s" % (c, chr(c)) for c in miss))
        print("all characters covered" if not bad else "re-run without --check-only to rebuild the fonts")
        return bad

    fetch(args.cache)
    unicodes = sorted(need | {c for a, b in RANGES for c in range(a, b + 1)})
    for style, (src_name, weight) in STYLES.items():
        f = static(args.cache / src_name, weight)
        note = oldstyle_default(f) + "; " + add_breathings(f, need)
        f = do_subset(f, unicodes)
        d_name, d_weight = DONOR[style]
        added = add_from_donor(f, static(args.cache / d_name, d_weight), need)
        out = fonts_dir / f"{FAMILY}-{style}.otf"
        set_style(f, style)
        to_cff(f).save(out)
        missing = sorted(need - set(TTFont(out).getBestCmap()))
        print(f"{out.name}: {out.stat().st_size // 1024} KB; {note}; from EB Garamond: "
              f"{' '.join(added) or '-'}; still missing: {' '.join('U+%04X' % c for c in missing) or '-'}")
    (fonts_dir / f"OFL-{FAMILY}.txt").write_text(license_text(args.cache), encoding="utf-8", newline="\n")
    print(f"wrote {fonts_dir / f'OFL-{FAMILY}.txt'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
