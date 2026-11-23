"""Tesseract 5.5.4 word reader with the pinned tessdata_best model.

Every image is grey, inverted when dark, scaled up 3 times and read with
`--oem 1 --psm 6 -l eng`. Boxes come back in the coordinates of the input.
"""
import csv
import io
import os
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image

import benchlib

_SCALE = 3


def _tessdata():
    """Return the folder of the pinned `eng.traineddata`."""
    return benchlib.BENCH / "tools" / "_scorer" / "tessdata"


def words(img):
    """Return the words of `img` as dicts `{text, box, conf}`, boxes in its coordinates."""
    arr = np.asarray(img)
    pil = Image.fromarray(arr.astype(np.uint8))
    if pil.mode != "L":
        pil = pil.convert("L")
    grey = np.asarray(pil)
    if grey.mean() < 128:
        grey = 255 - grey
    big = Image.fromarray(grey).resize((grey.shape[1] * _SCALE, grey.shape[0] * _SCALE),
                                       Image.LANCZOS)
    env = {"PATH": os.environ.get("PATH", ""), "TESSDATA_PREFIX": str(_tessdata())}
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "line.png"
        big.save(src)
        proc = subprocess.run(
            ["tesseract", str(src), "stdout", "--oem", "1", "--psm", "6", "-l", "eng",
             "-c", "tessedit_create_tsv=1"],
            capture_output=True, text=True, env=env, check=True)
    out = []
    for row in csv.DictReader(io.StringIO(proc.stdout), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("level") != "5" or not (row.get("text") or "").strip():
            continue
        left, top = int(row["left"]), int(row["top"])
        width, height = int(row["width"]), int(row["height"])
        out.append({
            "text": row["text"],
            "box": [round(left / _SCALE), round(top / _SCALE),
                    round((left + width) / _SCALE), round((top + height) / _SCALE)],
            "conf": float(row["conf"]),
        })
    return out


def text(img):
    """Return the words of `img` joined with single spaces."""
    return " ".join(w["text"] for w in words(img))


def norm(s):
    """Apply Unicode NFC and collapse runs of whitespace to one space, and trim the ends."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def equals(img, s):
    """True when the normalised OCR text of `img` equals the normalised `s` exactly."""
    return norm(text(img)) == norm(s)


def contains(img, s):
    """True when the normalised `s` appears in the normalised OCR text of `img`."""
    return norm(s) in norm(text(img))
