#!/usr/bin/env python3
"""Merge the book's text into one plain-text file, with all HTML markup removed.

Usage:
    python pipeline/merge_text.py <epub-src-dir> <out.txt> [--markers]

Files are taken in reading order from the OPF <spine> (only XHTML documents; the OPF, NCX,
CSS, images and fonts are skipped). Each block element (p, h1, li, div, ...) becomes its own
line, <br/> becomes a line break, entities are decoded (&amp; -> &), no-break spaces (&#160;) become plain spaces,
runs of whitespace inside a block are collapsed, and files are separated by a blank line.
With --markers, each file starts with a "===== Text/Section0010.xhtml =====" line, so a hit
can be traced back to its source file. Use it for reading, word counts, spell-checking or
diffing the text without markup; merge_epub.py keeps the markup instead.
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

OPF_NS = {"opf": "http://www.idpf.org/2007/opf", "c": "urn:oasis:names:tc:opendocument:xmlns:container"}
BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol", "figure",
         "figcaption", "aside", "nav", "section", "blockquote", "table", "tr", "body"}
SKIP = {"head", "script", "style", "svg"}


def spine_files(src):
    """Return the spine's XHTML files as paths relative to src, in reading order."""
    container = ET.parse(os.path.join(src, "META-INF", "container.xml"))
    opf_rel = container.find(".//c:rootfile", OPF_NS).get("full-path")
    opf_dir = os.path.dirname(opf_rel)
    opf = ET.parse(os.path.join(src, opf_rel))
    manifest = {i.get("id"): i for i in opf.findall(".//opf:manifest/opf:item", OPF_NS)}
    files = []
    for ref in opf.findall(".//opf:spine/opf:itemref", OPF_NS):
        item = manifest.get(ref.get("idref"))
        if item is None:
            print(f"WARNING: spine idref not in manifest: {ref.get('idref')}", file=sys.stderr)
            continue
        if item.get("media-type") == "application/xhtml+xml":
            files.append(os.path.normpath(os.path.join(opf_dir, item.get("href"))).replace(os.sep, "/"))
    return files


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines = []      # finished lines
        self.cur = []        # text pieces of the current line
        self.skip = 0        # depth inside SKIP elements

    def flush(self):
        line = re.sub(r"[ \t\r\n\u00a0]+", " ", "".join(self.cur)).strip(" ")
        if line:
            self.lines.append(line)
        self.cur = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        elif tag in BLOCK:
            self.flush()
        elif tag == "br" and not self.skip:
            self.flush()

    def handle_startendtag(self, tag, attrs):
        if tag == "br" and not self.skip:
            self.flush()

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in BLOCK:
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.cur.append(data)


def extract(path):
    with open(path, encoding="utf-8") as f:
        html = f.read()
    p = TextExtractor()
    p.feed(html)
    p.close()
    p.flush()
    return p.lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src", help="unpacked EPUB source folder (contains META-INF/ and OEBPS/)")
    ap.add_argument("out", help="output .txt file")
    ap.add_argument("--markers", action="store_true", help="start each file with a '===== file =====' line")
    args = ap.parse_args()

    files = spine_files(args.src)
    with open(args.out, "w", encoding="utf-8", newline="\n") as out:
        first = True
        for f in files:
            lines = extract(os.path.join(args.src, f))
            if not lines and not args.markers:
                continue
            if not first:
                out.write("\n")
            first = False
            if args.markers:
                out.write(f"===== {f} =====\n")
            out.write("".join(line + "\n" for line in lines))
    print(f"merged text of {len(files)} files into {args.out}")


if __name__ == "__main__":
    main()
