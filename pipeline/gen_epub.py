#!/usr/bin/env python3
"""Generate an unpacked EPUB source (Vol. 1 structure) from a rebuilt text and the volume's draft.

    .venv/Scripts/python -I pipeline/gen_epub.py <rebuilt.txt> <draft.txt> <out_src_dir>
        --volume 2 --template lovecraft-selected-letters-1/src [--force]

Input:
- <rebuilt.txt>: the letters, in the format written by pipeline/rebuild_text.py (see its docstring);
- <draft.txt>: the hand-typed Contents (one entry per letter: "NNN. RECIPIENT / DATE", then the
  summary ending with the page number), the Illustrations list and the Preface;
- the template volume's src/: stylesheet, fonts and the Arkham House logo are copied from it.

Output: <out_src_dir> (mimetype, META-INF/, OEBPS/) and <out_src_dir>/../epub_files.txt (zip order),
ready for curly_quotes.py, gen_ncx.py, check_epub.py and build_epub.py. The letters become
Text/SectionNNNN.xhtml (NNN = letter number), as in Vol. 1 (docs/epub-conventions.md).

Block mapping (rebuilt text -> XHTML):
    ## title           h1.letterTitle (an inline {{N}} before it becomes <a id="pageN"/> before the letter)
    >> heading lines   one p.letterHeading, lines joined with <br/>
    :: salutation      p.letterSalutation
    paragraph          <p>;  "|  " paragraph: p.noIndent;  ". . . . ." line: <p>. . . . .</p>
    ~~ verse lines     div.poemLeft, p per line (singleIndent/doubleIndent by relative indent),
                       a bare "~~" starts a div.poemNewStanza
    ~h hanging item    p.hangingDoubleIndent
    << signature line  div.signature: letterSignature1 (flush right), 2, 3 by the right gap, 3center
    %% plate           skipped (the illustration pages are added by hand)
Inline: {{N}} -> <a id="pageN"></a>; {___} -> a run of underscores, as printed;
{?word?} -> <span class="ocrCheck">word</span> (engines disagree: check it on the scan, then remove the span).
"""
import argparse
import html
import os
import re
import shutil
import sys
import uuid

sys.stdout.reconfigure(encoding="utf-8")

BLANK = "______"
# words the OCR engines disagree on ({?word?} in the rebuilt text): marked for proof-reading, removed later
OCR_CHECK_CSS = """
/* proof-reading aid (generated volumes): a word the OCR engines read differently; remove when checked */
span.ocrCheck {
  background-color: #ddd;
  text-decoration: underline;
}
"""
XHTML_HEAD = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>

<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head>
  <title>{title}</title>
  <link rel="stylesheet" href="../Styles/stylesheet.css" type="text/css"/>
</head>
<body>
"""
XHTML_TAIL = """</body>
</html>
"""
VOLUMES = {
    2: {"title": "Selected Letters II, 1925-1929", "years": "1925–1929", "roman": "II", "year": "1968"},
}


# ---------------------------------------------------------------- inline text

def inline(s, markup=False):
    """Rebuilt-text inline markers to XHTML. markup=True: the text already holds tags (draft.txt)."""
    if markup:
        s = re.sub(r"&(?![a-zA-Z]+;|#\d+;)", "&amp;", s)
    else:
        s = html.escape(s, quote=False)
    s = re.sub(r"\{\{([0-9ivxlc]+)\}\}", r'<a id="page\1"></a>', s)
    s = s.replace("{___}", BLANK)
    # italic words ({i}word{/i}, from the slant measure): merge neighbours into one <i> run
    s = re.sub(r"\{/i\}(\s*|-)\{i\}", r"\1", s)
    s = s.replace("{i}", "<i>").replace("{/i}", "</i>")
    s = s.replace("{?", '<span class="ocrCheck">').replace("?}", "</span>")
    return s


def clean_title(t):
    t = re.sub(r"\{\{[^}]+\}\}", "", t)
    t = re.sub(r"(\s*\.){2,}\s*$", "", t).strip()
    t = re.sub(r"\b([A-Z]), (?=[A-Z])", r"\1. ", t)
    return t.upper()


# ---------------------------------------------------------------- letters

def parse_rebuilt(path):
    letters = []
    cur = None
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if not line.strip():
            if cur is not None:
                cur["blocks"].append(("blank", ""))
            continue
        if line.startswith("## "):
            m = re.match(r"## ((?:\{\{[^}]+\}\})*)(\d+)\. (.*)$", line)
            if not m:
                sys.exit(f"bad title line: {line}")
            cur = {"num": int(m.group(2)), "anchor": m.group(1), "title": clean_title(f"{m.group(2)}. {m.group(3)}"),
                   "blocks": []}
            letters.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("%% "):
            cur["blocks"].append(("plate", line[3:]))
        elif line.startswith(">> "):
            cur["blocks"].append(("head", line[3:]))
        elif line.startswith(":: "):
            cur["blocks"].append(("sal", line[3:]))
        elif line.startswith("|  "):
            cur["blocks"].append(("nopar", line[3:]))
        elif line.startswith("^^ "):
            cur["blocks"].append(("foot", line[3:]))
        elif line.rstrip() == "~~":
            cur["blocks"].append(("stanza", ""))
        elif line.startswith("~~ "):
            m = re.match(r"~~ ([\d.-]+) \| (.*)$", line)
            cur["blocks"].append(("verse", m.group(2), float(m.group(1))))
        elif line.startswith("~h "):
            m = re.match(r"~h ([\d.-]+) \| (.*)$", line)
            cur["blocks"].append(("hang", m.group(2), float(m.group(1))))
        elif line.startswith("<< "):
            m = re.match(r"<< ([\d.-]+)/([\d.-]+) \| (.*)$", line)
            cur["blocks"].append(("sig", m.group(3), float(m.group(1)), float(m.group(2))))
        else:
            cur["blocks"].append(("par", line))
    return letters


def sig_class(ind, rgap):
    if rgap > 2.0 and abs(ind - rgap) < 3.0:
        return "letterSignature3center"
    if rgap < 1.0:
        return "letterSignature1"
    if rgap < 3.5:
        return "letterSignature2"
    return "letterSignature3"


def verse_class(rel):
    if rel < 0.6:
        return None
    return "singleIndent" if rel < 1.8 else "doubleIndent"


def render_letter(L):
    out = []
    anchor = inline(L["anchor"])
    if anchor:
        out.append(f"  {anchor}")
    out.append('  <div class="textBody">')
    blocks = [b for b in L["blocks"] if b[0] not in ("plate",)]
    heads = [b[1] for b in blocks if b[0] == "head"]
    sal = [b[1] for b in blocks if b[0] == "sal"]
    out.append('    <div class="letterHeadingsBlock">')
    out.append(f'      <h1 class="letterTitle">{html.escape(L["title"], quote=False)}</h1>')
    if heads:
        out.append('      <p class="letterHeading">' + "<br/>".join(inline(h) for h in heads) + "</p>")
    if sal:
        out.append('      <p class="letterSalutation">' + inline(" ".join(sal)) + "</p>")
    out.append("    </div>")
    body = [b for b in blocks if b[0] not in ("head", "sal")]
    i = 0
    while i < len(body):
        b = body[i]
        k = b[0]
        if k == "blank":
            i += 1
            continue
        if k == "par":
            out.append(f"    <p>{inline(b[1])}</p>")
            i += 1
        elif k == "nopar":
            out.append(f'    <p class="noIndent">{inline(b[1])}</p>')
            i += 1
        elif k == "foot":
            out.append(f'    <p class="noIndent">{inline(b[1])}</p>')   # footnotes: by hand
            i += 1
        elif k == "hang":
            out.append(f'    <p class="hangingDoubleIndent">{inline(b[1])}</p>')
            i += 1
        elif k in ("verse", "stanza"):
            j = i
            run = []
            while j < len(body) and body[j][0] in ("verse", "stanza", "blank"):
                if body[j][0] == "blank" and not (j + 1 < len(body) and body[j + 1][0] in ("verse", "stanza")):
                    break
                run.append(body[j])
                j += 1
            base = min((r[2] for r in run if r[0] == "verse"), default=0.0)
            out.append('    <div class="poemLeft">')
            stanzas = [[]]
            for r in run:
                if r[0] == "stanza":
                    stanzas.append([])
                elif r[0] == "verse":
                    stanzas[-1].append(r)
            stanzas = [s for s in stanzas if s]
            for si, st in enumerate(stanzas):
                ind = "      "
                if len(stanzas) > 1:
                    out.append('      <div>' if si == 0 else '      <div class="poemNewStanza">')
                    ind = "        "
                for r in st:
                    c = verse_class(r[2] - base)
                    cls = f' class="{c}"' if c else ""
                    out.append(f"{ind}<p{cls}>{inline(r[1])}</p>")
                if len(stanzas) > 1:
                    out.append("      </div>")
            out.append("    </div>")
            i = j
        elif k == "sig":
            out.append('    <div class="signature">')
            while i < len(body) and body[i][0] in ("sig", "blank"):
                if body[i][0] == "sig":
                    _, text, ind, rgap = body[i]
                    out.append(f'      <p class="{sig_class(ind, rgap)}">{inline(text)}</p>')
                elif not (i + 1 < len(body) and body[i + 1][0] == "sig"):
                    break
                i += 1
            out.append("    </div>")
        else:
            i += 1
    out.append("  </div>")
    return XHTML_HEAD.format(title=html.escape(L["title"], quote=False)) + "\n".join(out) + "\n" + XHTML_TAIL


# ---------------------------------------------------------------- draft: contents, illustrations, preface

def parse_draft(path):
    lines = [l.rstrip("\r\n") for l in open(path, encoding="utf-8")]
    try:
        i_letters = next(i for i, l in enumerate(lines) if l.strip().startswith("LETTERS TO"))
        i_ill = next(i for i, l in enumerate(lines) if "<i>Illustrations</i>" in l)
        i_pref = next(i for i, l in enumerate(lines) if l.strip() == "Preface" and i > i_ill)
    except StopIteration:
        sys.exit("draft.txt: cannot find LETTERS TO / Illustrations / Preface")
    entries = []
    k = i_letters + 1
    title_re = re.compile(r"^((?:<a id=\"[^\"]+\"></a>)*)(\d+)\. (.*)$")
    while k < i_ill:
        m = title_re.match(lines[k].strip())
        if m:
            desc = []
            k += 1
            while k < i_ill and lines[k].strip() and not title_re.match(lines[k].strip()):
                desc.append(lines[k].strip())
                k += 1
            d = " ".join(desc)
            d = re.sub(r"\s*<-+.*$", "", d)           # notes like '<--- SIC'
            pm = re.search(r"[ ,]+(\d+)\s*$", d)
            page = pm.group(1) if pm else ""
            if pm:
                d = d[:pm.start()].rstrip()
            entries.append({"anchor": m.group(1), "num": int(m.group(2)), "title": re.sub(r"\s*<-+.*$", "", m.group(3)).strip(),
                            "desc": d, "page": page})
        else:
            k += 1
    pre_contents = [l for l in lines[:i_letters] if l.strip()]
    ill = []
    for l in lines[i_ill + 1:i_pref]:
        l = l.strip()
        if not l or l.startswith("<a id"):
            continue
        m = re.match(r"^(.*?)\s+((?:Frontispiece faces page )?[0-9ivx]+)$", l)
        if m:
            ill.append((m.group(1).strip(), m.group(2)))
    pref_lines = [l for l in lines[i_pref + 1:] if l.strip()]
    pref_anchor = ""
    for l in lines[i_ill + 1:i_pref]:
        if l.strip().startswith("<a id"):
            pref_anchor = l.strip()
    return {"entries": entries, "illustrations": ill, "preface": pref_lines, "preface_anchor": pref_anchor,
            "pre_contents": pre_contents}


def render_contents(d, letter_nums):
    out = ['  <a id="pagev"></a>', '  <h1 class="prefaceFont">CONTENTS</h1>', '  <div class="textBodyNoIndent">',
           '    <p class="bottomMargin contentLetterDescrLastLine"><i>Preface</i>, by August Derleth and Donald Wandrei</p>',
           '    <p class="contentLetterDescrPage"><a href="Preface.xhtml">xxi</a></p>', "",
           '    <p><span class="increasedFont">L</span>ETTERS TO—</p>', '    <ol class="contentLettersList" start="'
           + str(d["entries"][0]["num"] if d["entries"] else 1) + '">']
    for e in d["entries"]:
        sec = f"Section{e['num']:04d}.xhtml"
        page = f'<a href="{sec}">{e["page"]}</a>' if e["num"] in letter_nums else e["page"]
        out += ["      <li>",
                f'        <p class="contentLetterTitle">{inline(e["anchor"], True)}{inline(e["title"], True)}</p>',
                '        <div class="contentLetterDescr">',
                f'          <p class="contentLetterDescrLastLine">{inline(e["desc"], True)}</p>',
                f'          <p class="contentLetterDescrPage">{page}</p>',
                "        </div>", "      </li>"]
    out += ["    </ol>", "  </div>"]
    return XHTML_HEAD.format(title="Contents") + "\n".join(out) + "\n" + XHTML_TAIL


def render_illustrations(d):
    out = ['  <div class="textBodyNoIndent">', '  <h1 class="prefaceFont">ILLUSTRATIONS</h1>']
    for name, page in d["illustrations"]:
        out.append(f'    <p class="contentLetterDescrLastLine">{inline(name, True)}</p>')
        out.append(f'    <p class="contentLetterDescrPage">{inline(page, True)}</p>')
    out.append("  </div>")
    return XHTML_HEAD.format(title="Illustrations") + "\n".join(out) + "\n" + XHTML_TAIL


def render_preface(d):
    paras = d["preface"]
    # the last lines are the editors' names and the date (short lines)
    sig = []
    while paras and len(re.sub(r"<[^>]+>", "", paras[-1])) < 40:
        sig.insert(0, paras.pop())
    out = ['  <div class="textBody">', f'    {d["preface_anchor"]}', '    <h1 class="prefaceFont">PREFACE</h1>']
    for n, p in enumerate(paras):
        cls = ' class="noIndent"' if n == 0 else ""
        out.append(f"    <p{cls}>{inline(p, True)}</p>")
    if sig:
        out.append('    <div class="signature">')
        for s in sig:
            if s.startswith("<i>"):
                out.append(f'      <p class="signatureDate">{inline(re.sub(r"</?i>", "", s), True)}</p>')
            else:
                out.append(f'      <p class="letterSignature2">{inline(s, True)}</p>')
        out.append("    </div>")
    out.append("  </div>")
    return XHTML_HEAD.format(title="Preface") + "\n".join(out) + "\n" + XHTML_TAIL


# ---------------------------------------------------------------- package

def render_nav(items):
    lis = "\n".join(f'      <li>\n        <a href="{h}">{html.escape(t, quote=False)}</a>\n      </li>' for h, t in items)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>

<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">
<head>
  <title>Navigation</title>
  <meta charset="utf-8"/>
  <link href="../Styles/sgc-nav.css" rel="stylesheet" type="text/css"/>
</head>
<body epub:type="frontmatter">
  <nav epub:type="toc" id="toc" role="doc-toc">
    <h1>Table of contents</h1>
    <ol>
{lis}
    </ol>
  </nav>
  <nav epub:type="landmarks" id="landmarks" hidden="">
    <h1>Landmarks</h1>
    <ol>
      <li>
        <a epub:type="toc" href="#toc">Table of contents</a>
      </li>
    </ol>
  </nav>
</body>
</html>
"""


def render_opf(vol, text_files, other_items, description):
    v = VOLUMES[vol]
    book_id = uuid.uuid5(uuid.NAMESPACE_URL, f"lovecraft-selected-letters-{vol}")
    man = ['    <item id="nav.xhtml" href="Text/nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
           '    <item id="ncx" href="ncx/toc.ncx" media-type="application/x-dtbncx+xml"/>']
    man += other_items
    man += [f'    <item id="{f}" href="Text/{f}" media-type="application/xhtml+xml"/>' for f in text_files]
    spine = "\n".join(f'    <itemref idref="{f}"/>' for f in text_files) + '\n    <itemref idref="nav.xhtml" linear="no"/>'
    desc = html.escape(description, quote=False)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<package version="3.0" unique-identifier="BookId" xmlns="http://www.idpf.org/2007/opf">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:opf="http://www.idpf.org/2007/opf">
    <dc:description>{desc}</dc:description>
    <dc:publisher>Arkham House</dc:publisher>
    <dc:creator id="cre">H. P. Lovecraft</dc:creator>
    <meta refines="#cre" property="file-as">Lovecraft, H. P.</meta>
    <meta refines="#cre" property="role" scheme="marc:relators">aut</meta>
    <dc:contributor id="con">August Derleth</dc:contributor>
    <meta refines="#con" property="file-as">Derleth, August</meta>
    <meta refines="#con" property="role" scheme="marc:relators">edt</meta>
    <dc:contributor id="con001">Donald Wandrei</dc:contributor>
    <meta refines="#con001" property="file-as">Wandrei, Donald</meta>
    <meta refines="#con001" property="role" scheme="marc:relators">edt</meta>
    <dc:title>{v["title"]}</dc:title>
    <meta property="belongs-to-collection" id="num">Selected Letters</meta>
    <meta refines="#num" property="collection-type">series</meta>
    <meta refines="#num" property="group-position">{vol}</meta>
    <dc:subject>Letters</dc:subject>
    <dc:subject>Letter Collection</dc:subject>
    <dc:subject>Non Fiction</dc:subject>
    <dc:language>en</dc:language>
    <meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
    <dc:rights>Originally published by Arkham House in {v["year"]}.</dc:rights>
    <dc:identifier id="BookId">urn:uuid:{book_id}</dc:identifier>
  </metadata>
  <manifest>
{chr(10).join(man)}
  </manifest>
  <spine toc="ncx">
{spine}
  </spine>
</package>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rebuilt")
    ap.add_argument("draft")
    ap.add_argument("out")
    ap.add_argument("--volume", type=int, required=True)
    ap.add_argument("--template", required=True, help="src/ of the reference volume (styles, fonts)")
    ap.add_argument("--force", action="store_true", help="replace an existing output folder")
    args = ap.parse_args()
    if args.volume not in VOLUMES:
        sys.exit(f"no metadata for volume {args.volume} in VOLUMES")
    if os.path.exists(args.out):
        if not args.force:
            sys.exit(f"{args.out} exists (use --force to replace it)")
        shutil.rmtree(args.out)

    letters = parse_rebuilt(args.rebuilt)
    draft = parse_draft(args.draft)
    tpl = os.path.join(args.template, "OEBPS")
    oe = os.path.join(args.out, "OEBPS")
    for d in ("Text", "Styles", "Fonts", "ncx"):
        os.makedirs(os.path.join(oe, d), exist_ok=True)
    shutil.copy(os.path.join(args.template, "mimetype"), args.out)
    shutil.copytree(os.path.join(args.template, "META-INF"), os.path.join(args.out, "META-INF"))
    other = []
    for f in sorted(os.listdir(os.path.join(tpl, "Styles"))):
        shutil.copy(os.path.join(tpl, "Styles", f), os.path.join(oe, "Styles"))
        if f == "stylesheet.css":
            with open(os.path.join(oe, "Styles", f), "a", encoding="utf-8", newline="\n") as fh:
                fh.write(OCR_CHECK_CSS)
        other.append(f'    <item id="{f}" href="Styles/{f}" media-type="text/css"/>')
    for f in sorted(os.listdir(os.path.join(tpl, "Fonts"))):
        shutil.copy(os.path.join(tpl, "Fonts", f), os.path.join(oe, "Fonts"))
        mt = {"ttf": "font/ttf", "otf": "font/otf", "txt": "text/plain"}[f.rsplit(".", 1)[1]]
        other.append(f'    <item id="{f}" href="Fonts/{f}" media-type="{mt}"/>')

    def write(name, content):
        with open(os.path.join(oe, "Text", name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)

    nums = {L["num"] for L in letters}
    text_files = ["Contents.xhtml", "Illustrations.xhtml", "Preface.xhtml"]
    write("Contents.xhtml", render_contents(draft, nums))
    write("Illustrations.xhtml", render_illustrations(draft))
    write("Preface.xhtml", render_preface(draft))
    nav = [("Contents.xhtml", "Contents"), ("Illustrations.xhtml", "Illustrations"), ("Preface.xhtml", "Preface")]
    for L in letters:
        name = f"Section{L['num']:04d}.xhtml"
        write(name, render_letter(L))
        text_files.append(name)
        nav.append((name, L["title"]))
    write("nav.xhtml", render_nav(nav))
    description = re.sub(r"<[^>]+>", "", " ".join(draft["pre_contents"][1:2]))
    with open(os.path.join(oe, "content.opf"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_opf(args.volume, text_files, other, description))
    order = ["mimetype", "META-INF/container.xml", "OEBPS/content.opf"] + [f"OEBPS/Text/{f}" for f in text_files] + \
        ["OEBPS/Text/nav.xhtml", "OEBPS/ncx/toc.ncx"] + \
        [f"OEBPS/Styles/{f}" for f in sorted(os.listdir(os.path.join(oe, "Styles")))] + \
        [f"OEBPS/Fonts/{f}" for f in sorted(os.listdir(os.path.join(oe, "Fonts")))]
    with open(os.path.join(os.path.dirname(os.path.abspath(args.out)), "epub_files.txt"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write("\n".join(order) + "\n")
    missing = sorted({e["num"] for e in draft["entries"]} - nums)
    extra = sorted(nums - {e["num"] for e in draft["entries"]})
    print(f"{len(letters)} letters, {len(draft['entries'])} Contents entries -> {args.out}")
    if missing or extra:
        print(f"Contents entries without a letter: {missing}; letters without a Contents entry: {extra}")


if __name__ == "__main__":
    main()
