"""Build the body-text fonts embedded in the EPUBs (4 styles) as e-reader-safe CFF .otf files.

Usage:
    python -I pipeline/make_fonts.py <src_dir> [--cache fonts_cache] [--check-only]
        [--family garamond|literata] [--scale X] [--weight N] [--bold-weight N]

--family garamond (default, used by the books) writes
<src_dir>/OEBPS/Fonts/LettersGaramond-{Regular,Bold,Italic,BoldItalic}.otf and OFL-LettersGaramond.txt:
EB Garamond renamed "Letters Garamond" (a modified font should not carry the original name),
enlarged by --scale (default 1.15; EB Garamond's x-height is 0.405 em against Georgia's 0.481,
so 1.19 would match Georgia exactly) and instanced heavier than usual (--weight 500,
--bold-weight 800 by default) so that its hairlines don't fade on e-ink. The scaling is done in
the font itself (outlines, advances, kerning and line metrics; unitsPerEm stays 1000), because
many readers ignore CSS `font-size-adjust`.

--family literata (the previous body font) writes Literata-*.otf and OFL-Literata.txt instead.
The stylesheet and manifest are never touched: they must name the files of the chosen family.
Requires fontTools and cffsubr (`.venv/Scripts/python -m pip install fonttools cffsubr`).

Why the fonts are processed instead of embedded as downloaded:
- PocketBook readers fail to load TrueType fonts instanced from variable fonts (the text falls
  back to a sans-serif), but load CFF-outline (.otf) fonts fine. So every style is converted to
  CFF outlines and saved as .otf with media-type font/otf.
- The book's printed type has old-style figures; many readers ignore `font-feature-settings`,
  so the `onum` figures are made the font's default digits (proportional .osf where present).
- Fonts are subset to Latin, Greek, Cyrillic, general punctuation, arrows and number forms,
  plus every character used in <src_dir>'s text, to keep the files small (~160 KB each).
- Characters the font lacks are copied from EB Garamond (same license); currently only
  U+21D2 RIGHTWARDS DOUBLE ARROW, used in the errata lists. If a font covers Greek or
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
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.varLib.instancer import instantiateVariableFont
import cffsubr

GF = "https://github.com/google/fonts/raw/main/ofl/"
SOURCES = {
    "Literata.ttf": GF + "literata/Literata%5Bopsz,wght%5D.ttf",
    "Literata-Italic.ttf": GF + "literata/Literata-Italic%5Bopsz,wght%5D.ttf",
    "OFL-Literata.txt": GF + "literata/OFL.txt",
    "EBGaramond.ttf": GF + "ebgaramond/EBGaramond%5Bwght%5D.ttf",
    "EBGaramond-Italic.ttf": GF + "ebgaramond/EBGaramond-Italic%5Bwght%5D.ttf",
    "OFL-EBGaramond.txt": GF + "ebgaramond/OFL.txt",
}
FAMILY = "Literata"
# style -> (variable source, weight)
STYLES = {
    "Regular": ("Literata.ttf", 400),
    "Bold": ("Literata.ttf", 700),
    "Italic": ("Literata-Italic.ttf", 400),
    "BoldItalic": ("Literata-Italic.ttf", 700),
}
GARAMOND_FAMILY = "Letters Garamond"
GARAMOND_SOURCES = {"Regular": "EBGaramond.ttf", "Bold": "EBGaramond.ttf",
                    "Italic": "EBGaramond-Italic.ttf", "BoldItalic": "EBGaramond-Italic.ttf"}
STYLE_NAMES = {"Regular": "Regular", "Bold": "Bold", "Italic": "Italic", "BoldItalic": "Bold Italic"}
DONOR = {"Regular": ("EBGaramond.ttf", 400), "Bold": ("EBGaramond.ttf", 700),
         "Italic": ("EBGaramond-Italic.ttf", 400), "BoldItalic": ("EBGaramond-Italic.ttf", 700)}
OPSZ = 12  # optical size for running text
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
    k = f["head"].unitsPerEm / donor["head"].unitsPerEm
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


def scale_font(f: TTFont, k: float) -> None:
    """Enlarge everything (outlines, metrics, kerning) by k, keeping unitsPerEm."""
    upm = f["head"].unitsPerEm
    scale_upem(f, round(upm * k))
    f["head"].unitsPerEm = upm


def rename(f: TTFont, family: str, style: str) -> None:
    """Give the font its own family name and the static style bits CSS @font-face expects."""
    sub = STYLE_NAMES[style]
    ps = family.replace(" ", "") + "-" + style
    nm = f["name"]
    for nid in (16, 17, 21, 22, 25):
        nm.removeNames(nameID=nid)
    for nid, val in ((1, family), (2, sub), (3, f"{ps};modified"), (4, f"{family} {sub}"), (6, ps)):
        nm.removeNames(nameID=nid)
        nm.setName(val, nid, 3, 1, 0x409)
    bold, italic = "Bold" in style, "Italic" in style
    os2 = f["OS/2"]
    os2.usWeightClass = 700 if bold else 400
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | italic | (bold << 5) | ((not bold and not italic) << 6)
    f["head"].macStyle = bold | (italic << 1)


def to_cff(tt: TTFont) -> TTFont:
    gs, order, hm = tt.getGlyphSet(), tt.getGlyphOrder(), tt["hmtx"].metrics
    charstrings = {}
    for g in order:
        pen = T2CharStringPen(hm[g][0], gs)
        gs[g].draw(pen)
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


def garamond_license_text(cache: Path, scale: float, weights: tuple[int, int]) -> str:
    ebg = (cache / "OFL-EBGaramond.txt").read_text(encoding="utf-8")
    return (f"The LettersGaramond-*.otf fonts in this folder are modified versions of EB Garamond, renamed\n"
            f"\"{GARAMOND_FAMILY}\": static instances at weights {weights[0]} (regular) and {weights[1]} (bold),\n"
            f"enlarged by a factor of {scale}, subset, converted to CFF outlines, old-style figures made\n"
            f"default.\n\n{ebg}")


def license_text(cache: Path) -> str:
    lit = (cache / "OFL-Literata.txt").read_text(encoding="utf-8")
    ebg = (cache / "OFL-EBGaramond.txt").read_text(encoding="utf-8")
    ebg_copyright = ebg.split("\n\n", 1)[0].strip()
    return (f"The Literata-*.otf fonts in this folder are modified versions of Literata (subset, converted\n"
            f"to CFF outlines, old-style figures made default), with glyphs not covered by Literata\n"
            f"(U+21D2) taken from EB Garamond.\n\n{ebg_copyright}\n{lit}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("fonts_cache"))
    ap.add_argument("--check-only", action="store_true",
                    help="report characters of the text missing from the embedded fonts; write nothing")
    ap.add_argument("--family", choices=["garamond", "literata"], default="garamond",
                    help="garamond: LettersGaramond-*.otf (default); literata: Literata-*.otf")
    ap.add_argument("--scale", type=float, default=1.15, help="garamond only: enlargement factor")
    ap.add_argument("--weight", type=int, default=500, help="garamond only: regular weight (400-800)")
    ap.add_argument("--bold-weight", type=int, default=800, help="garamond only: bold weight (400-800)")
    args = ap.parse_args()
    fonts_dir = args.src / "OEBPS" / "Fonts"
    need = book_chars(args.src)
    garamond = args.family == "garamond"
    file_family = (GARAMOND_FAMILY if garamond else FAMILY).replace(" ", "")
    if garamond:
        styles = {st: (GARAMOND_SOURCES[st], args.bold_weight if "Bold" in st else args.weight)
                  for st in STYLES}
    else:
        styles = STYLES

    if args.check_only:
        bad = 0
        for style in styles:
            p = fonts_dir / f"{file_family}-{style}.otf"
            miss = sorted(need - set(TTFont(p).getBestCmap()))
            if miss:
                bad = 1
                print(f"{p.name}: missing " + " ".join("U+%04X %s" % (c, chr(c)) for c in miss))
        print("all characters covered" if not bad else "re-run without --check-only to rebuild the fonts")
        return bad

    fetch(args.cache)
    unicodes = sorted(need | {c for a, b in RANGES for c in range(a, b + 1)})
    for style, (src_name, weight) in styles.items():
        f = static(args.cache / src_name, weight)
        note = oldstyle_default(f)
        f = do_subset(f, unicodes)
        if garamond:
            added = []
            scale_font(f, args.scale)
            rename(f, GARAMOND_FAMILY, style)
            note += f"; weight {weight}, scaled x{args.scale}"
        else:
            d_name, d_weight = DONOR[style]
            added = add_from_donor(f, static(args.cache / d_name, d_weight), need)
        out = fonts_dir / f"{file_family}-{style}.otf"
        to_cff(f).save(out)
        missing = sorted(need - set(TTFont(out).getBestCmap()))
        print(f"{out.name}: {out.stat().st_size // 1024} KB; {note}; from EB Garamond: "
              f"{' '.join(added) or '-'}; still missing: {' '.join('U+%04X' % c for c in missing) or '-'}")
    lic = fonts_dir / f"OFL-{file_family}.txt"
    text = (garamond_license_text(args.cache, args.scale, (args.weight, args.bold_weight)) if garamond
            else license_text(args.cache))
    lic.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {lic}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
