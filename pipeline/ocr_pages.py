#!/usr/bin/env python3
"""Run OCR engines over prepared page images (ScanTailor output) and save the results per engine.

Run it with the OCR venv (docTR needs PyTorch, see docs/ocr-setup.md):
    .venv-ocr/Scripts/python -I pipeline/ocr_pages.py <image_dir> <out_dir> [--engines tess_eng,tess_eng_best,doctr] [--force]

Engines:
    tess_eng, tess_eng_best   Tesseract with the `eng` / `eng_best` model: <out>/<engine>/<page>.hocr (word boxes
                              and confidences) and <page>.txt
    doctr                     docTR on the GPU if there is one: <out>/doctr/<page>.json (docTR export: words, boxes,
                              confidences) and <page>.txt
<page> is the image's file name without extension (e.g. p035_1L). Pages already done are skipped unless --force.

Before Tesseract, each image is converted to grayscale and its lighting is evened out (--no-prep turns this
off). Tesseract binarises with one global threshold, so a shadowed corner next to a large white fill (as
ScanTailor leaves around a tilted page) turns black and the words in it are lost. The paper's brightness is
estimated with a morphological closing (which removes the text but keeps the sharp page/fill edge) and the
image is divided by it. No cropping, so hOCR word boxes stay in the original image's coordinates.
docTR reads the original image. --keep-prep saves the prepared images in <out>/prep/ for inspection.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

IMAGE_EXT = (".tif", ".tiff", ".png", ".jpg", ".jpeg")
DEFAULT_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESS_MODELS = {"tess_eng": "eng", "tess_eng_best": "eng_best"}


def find_tesseract(path):
    if path:
        return path
    return shutil.which("tesseract") or (DEFAULT_TESSERACT if os.path.exists(DEFAULT_TESSERACT) else None)


def prepare_for_tesseract(img_path, out_path):
    """Grayscale + flatten the lighting: divide by the paper brightness estimated with a closing."""
    import cv2
    import numpy as np
    gray = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
    if gray is None:
        sys.exit(f"cannot read {img_path}")
    h, w = gray.shape
    f = 4  # estimate on a quarter-size image: faster, and text lines there are ~10-20 px tall
    small = cv2.resize(gray, (w // f, h // f), interpolation=cv2.INTER_AREA)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (31, 31))
    paper = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    paper = cv2.GaussianBlur(paper, (0, 0), 3)
    paper = cv2.resize(paper, (w, h), interpolation=cv2.INTER_LINEAR)
    norm = gray.astype(np.float32) / np.maximum(paper.astype(np.float32), 1) * 255
    cv2.imwrite(out_path, np.clip(norm, 0, 255).astype(np.uint8))


def run_tesseract(exe, model, img, out_base):
    # one run writes both <out_base>.hocr and <out_base>.txt
    subprocess.run([exe, img, out_base, "-l", model, "--psm", "3", "hocr", "txt"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


class DoctrEngine:
    def __init__(self):
        import torch
        from doctr.io import DocumentFile
        from doctr.models import ocr_predictor
        self.DocumentFile = DocumentFile
        self.model = ocr_predictor(pretrained=True)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        if self.device == "cuda":
            self.model = self.model.cuda()
        print(f"docTR on {self.device}")

    def run(self, img, out_base):
        result = self.model(self.DocumentFile.from_images([img]))
        with open(out_base + ".json", "w", encoding="utf-8") as f:
            json.dump(result.export(), f, ensure_ascii=False)
        lines = []
        for block in result.pages[0].blocks:
            for line in block.lines:
                lines.append(" ".join(w.value for w in line.words))
            lines.append("")
        with open(out_base + ".txt", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("image_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--engines", default="tess_eng,tess_eng_best,doctr")
    ap.add_argument("--tesseract", help=f"path to tesseract.exe (default: PATH, else {DEFAULT_TESSERACT})")
    ap.add_argument("--force", action="store_true", help="redo pages that already have output")
    ap.add_argument("--no-prep", action="store_true", help="give Tesseract the original images")
    ap.add_argument("--keep-prep", action="store_true", help="keep the prepared images in <out>/prep/")
    args = ap.parse_args()

    images = sorted(p for p in glob.glob(os.path.join(args.image_dir, "*")) if p.lower().endswith(IMAGE_EXT))
    if not images:
        sys.exit(f"no images in {args.image_dir}")
    engines = [e.strip() for e in args.engines.split(",") if e.strip()]
    unknown = [e for e in engines if e not in TESS_MODELS and e != "doctr"]
    if unknown:
        sys.exit(f"unknown engine(s): {unknown}")

    exe = None
    if any(e in TESS_MODELS for e in engines):
        exe = find_tesseract(args.tesseract)
        if not exe:
            sys.exit("tesseract not found: put it on PATH or pass --tesseract")

    prep_dir = os.path.join(args.out_dir, "prep")
    prepared = {}  # image -> prepared image path, shared by the Tesseract engines

    def tess_input(img):
        if args.no_prep:
            return img
        if img not in prepared:
            os.makedirs(prep_dir, exist_ok=True)
            p = os.path.join(prep_dir, os.path.splitext(os.path.basename(img))[0] + ".png")
            prepare_for_tesseract(img, p)
            prepared[img] = p
        return prepared[img]

    for engine in engines:
        out = os.path.join(args.out_dir, engine)
        os.makedirs(out, exist_ok=True)
        todo = [img for img in images
                if args.force or not os.path.exists(os.path.join(out, os.path.splitext(os.path.basename(img))[0] + ".txt"))]
        print(f"{engine}: {len(todo)} of {len(images)} pages to do")
        if not todo:
            continue
        doctr = DoctrEngine() if engine == "doctr" else None
        t0 = time.time()
        for n, img in enumerate(todo, 1):
            base = os.path.join(out, os.path.splitext(os.path.basename(img))[0])
            if doctr:
                doctr.run(img, base)
            else:
                run_tesseract(exe, TESS_MODELS[engine], tess_input(img), base)
            print(f"  {n}/{len(todo)} {os.path.basename(img)}", flush=True)
        print(f"{engine}: {len(todo)} pages in {time.time() - t0:.0f} s")

    if prepared and not args.keep_prep:
        for p in prepared.values():
            os.remove(p)
        if not os.listdir(prep_dir):
            os.rmdir(prep_dir)


if __name__ == "__main__":
    main()
