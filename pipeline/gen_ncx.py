#!/usr/bin/env python3
"""Generate the legacy EPUB2 toc.ncx from the EPUB3 nav.xhtml, so the two never drift.

Usage:
    python pipeline/gen_ncx.py <epub-src-dir>

Reads the OPF (via META-INF/container.xml), takes the toc <nav> from the nav document,
and writes the NCX at the href the manifest declares for the spine's toc id.
"""
import os
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

NS = {
    "x": "http://www.w3.org/1999/xhtml",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
}
EPUB_TYPE = "{http://www.idpf.org/2007/ops}type"


def main(root):
    container = ET.parse(os.path.join(root, "META-INF", "container.xml"))
    opf_path = os.path.join(root, container.find(".//{*}rootfile").get("full-path"))
    opf_dir = os.path.dirname(opf_path)
    opf = ET.parse(opf_path).getroot()

    uid_id = opf.get("unique-identifier")
    uid = next(e.text for e in opf.iterfind(".//dc:identifier", NS) if e.get("id") == uid_id)
    title = opf.find(".//dc:title", NS).text
    items = {i.get("id"): i for i in opf.find("opf:manifest", NS)}
    nav_href = next(i.get("href") for i in items.values() if "nav" in (i.get("properties") or "").split())
    ncx_href = items[opf.find("opf:spine", NS).get("toc")].get("href")

    nav_path = os.path.join(opf_dir, nav_href)
    nav = next(n for n in ET.parse(nav_path).getroot().iter("{%s}nav" % NS["x"]) if n.get(EPUB_TYPE) == "toc")

    ncx_path = os.path.join(opf_dir, ncx_href)
    rel_from_ncx = os.path.relpath(os.path.dirname(nav_path), os.path.dirname(ncx_path))

    def src(href):
        return os.path.normpath(os.path.join(rel_from_ncx, href)).replace(os.sep, "/")

    counter = [0]
    max_depth = [0]

    def points(ol, depth, indent):
        out = []
        for li in ol.findall("x:li", NS):
            a = li.find("x:a", NS)
            counter[0] += 1
            max_depth[0] = max(max_depth[0], depth)
            label = " ".join("".join(a.itertext()).split())
            out.append(f'{indent}<navPoint id="navPoint{counter[0]}">')
            out.append(f"{indent}  <navLabel>")
            out.append(f"{indent}    <text>{escape(label)}</text>")
            out.append(f"{indent}  </navLabel>")
            out.append(f'{indent}  <content src="{escape(src(a.get("href")))}" />')
            sub = li.find("x:ol", NS)
            if sub is not None:
                out += points(sub, depth + 1, indent + "  ")
            out.append(f"{indent}</navPoint>")
        return out

    body = points(nav.find("x:ol", NS), 1, "  ")
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">',
        "  <head>",
        f'    <meta name="dtb:uid" content="{escape(uid)}" />',
        f'    <meta name="dtb:depth" content="{max_depth[0]}" />',
        '    <meta name="dtb:totalPageCount" content="0" />',
        '    <meta name="dtb:maxPageNumber" content="0" />',
        "  </head>",
        "<docTitle>",
        f"  <text>{escape(title)}</text>",
        "</docTitle>",
        "<navMap>",
        *body,
        "</navMap>",
        "</ncx>",
    ]
    os.makedirs(os.path.dirname(ncx_path), exist_ok=True)
    with open(ncx_path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {ncx_path}: {counter[0]} navPoints")


if __name__ == "__main__":
    main(sys.argv[1])
