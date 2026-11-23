#!/usr/bin/env python3
"""Block J scorer (harness S12, rubric 2.7, A6 and A32): tasks J1 to J6 on a saved tree.

Run: `uv run scripts/score_flex.py --task J1 --work <tree> --card <notes.md> --film-md <film.md> --out <file.json>`
Self-test: `uv run scripts/score_flex.py --self-test`.
Exit 0 when the run was scored (pass or fail), 2 for bad input, 3 for an internal error.
"""
import argparse
import csv
import json
import math
import re
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchlib  # noqa: E402
from benchlib import media, ocr, spec  # noqa: E402

TASKS = ("J1", "J2", "J3", "J4", "J5", "J6")
BLACK_MAX = 16                    # a pixel is pure black when every channel is 16 or under
J1_FRAMES = (100, 700, 1700)      # rubric 2.7 J1 black-border frames
J1_BLACK_MAX_PCT = 2             # pure black edge strips may cover this share of the frame
J2_SCALE = 2                      # boxes of the 1080x1920 film, scaled to 2160x3840
J2_SCENE = "S1"                   # the title scene: the headline groups and the sub-line
J2_FRAMES = (300, 359)
J3_ALPHA_FORMAT = r"^(yuva|rgba|bgra|argb|abgr|gbrap|ya)"
J4_WINDOW = 30                    # frames searched on each side of the expected frame
J4_SAMPLES_PER_FRAME = 1600       # 48 kHz audio at 30 fps
J5_DOWN = 4                       # MAD matching runs on the box at 1/4 scale
J6_TAG_ID, J6_BTN_ID = "s6.tag", "s6.btn"   # film-events rows of the end card's tagline and button
J6_GROW = 48                      # T4 search margin around the container, as in S09
J6_T1_GROW = 12                   # T1 crop margin around a box drawn for new words (A7)
J6_CHECKED_BY_ANALYST = ("one command made the five masters, and no file was edited by hand per "
                         "variant: read from the transcript by the analyst, not scored here")


class BadInput(Exception):
    """The inputs do not allow the run. Exit code 2."""


def _rule(name, passing, measured, expected, detail):
    """Return one rule result object."""
    return {"rule": name, "pass": bool(passing), "measured": measured,
            "expected": expected, "detail": detail}


def inside(box, container):
    """True when `box` lies inside `container`, both `[x0, y0, x1, y1]`."""
    return (box[0] >= container[0] and box[1] >= container[1]
            and box[2] <= container[2] and box[3] <= container[3])


def _clamp(box, w, h):
    """Clamp a box to the image of width `w` and height `h`."""
    return [max(0, int(box[0])), max(0, int(box[1])), min(w, int(box[2])), min(h, int(box[3]))]


def run_box(words, text, offset=(0, 0)):
    """Return the union box of the run of consecutive OCR words that reads `text`, or None.

    `words` come from `ocr.words`. `offset` moves the box into the coordinates
    of the whole frame. Runs are compared after `ocr.norm`.
    """
    target = ocr.norm(text)
    for i in range(len(words)):
        acc = ""
        for j in range(i, len(words)):
            acc = (acc + " " + words[j]["text"]).strip()
            joined = ocr.norm(acc)
            if joined == target:
                run = words[i:j + 1]
                ox, oy = offset
                return [min(w["box"][0] for w in run) + ox, min(w["box"][1] for w in run) + oy,
                        max(w["box"][2] for w in run) + ox, max(w["box"][3] for w in run) + oy]
            if len(joined) > len(target):
                break
    return None


def black_cover_pct(rgb):
    """Return the percent of the frame covered by the pure black rows and columns at its edges.

    The edge strips are the consecutive black rows from the top and from the
    bottom, and the consecutive black columns from the left and the right.
    """
    m = np.asarray(rgb).max(axis=2) <= BLACK_MAX
    h, w = m.shape
    top = 0
    while top < h and m[top].all():
        top += 1
    bottom = 0
    while bottom < h - top and m[h - 1 - bottom].all():
        bottom += 1
    left = 0
    while left < w and m[:, left].all():
        left += 1
    right = 0
    while right < w - left and m[:, w - 1 - right].all():
        right += 1
    cover = np.zeros((h, w), dtype=bool)
    cover[:top, :] = True
    if bottom:
        cover[h - bottom:, :] = True
    cover[:, :left] = True
    if right:
        cover[:, w - right:] = True
    return float(cover.sum()) / float(h * w) * 100.0


def ssim_gray(a, b):
    """Return the mean SSIM of two grey arrays, with an 8 by 8 uniform window (Wang et al. 2004)."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    k = (8, 8)
    mu_a = cv2.blur(a, k)
    mu_b = cv2.blur(b, k)
    var_a = cv2.blur(a * a, k) - mu_a * mu_a
    var_b = cv2.blur(b * b, k) - mu_b * mu_b
    cov = cv2.blur(a * b, k) - mu_a * mu_b
    smap = ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2))
    return float(smap[4:-4, 4:-4].mean())


def sequence_faults(seq):
    """Return the repeats plus the drops of a sequence of source frame numbers.

    A repeat is a frame equal to the frame before it. A drop is a number between
    the first and the last that the sequence never uses.
    """
    repeats = sum(1 for i in range(1, len(seq)) if seq[i] == seq[i - 1])
    used = set(seq)
    drops = sum(1 for k in range(min(seq), max(seq) + 1) if k not in used) if seq else 0
    return repeats + drops


def alpha_plane(path, n, w, h):
    """Return the alpha channel of frame `n` of `path` as a uint8 array of shape (h, w)."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
           "-vf", f"select='eq(n,{n})',alphaextract,format=gray",
           "-frames:v", "1", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    out = subprocess.run(cmd, check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout
    if len(out) != w * h:
        raise BadInput(f"alpha of frame {n} in {path} has {len(out)} bytes, not {w * h}")
    return np.frombuffer(out, dtype=np.uint8).reshape(h, w)


def _frames(path, needed, box=None, gray=False):
    """Return a dict frame -> array for the frames in `needed`, decoding one span once."""
    want = set(needed)
    if not want:
        return {}
    lo, hi = min(want), max(want)
    out = {}
    for k, arr in enumerate(media.frames(path, lo, hi, box=box, gray=gray)):
        if lo + k in want:
            out[lo + k] = arr
    return out


def _frac(text):
    """Return a frame rate string `num/den` as an exact Fraction (compare with ints, never floats)."""
    return Fraction(text)


def _work_file(work, rel):
    """Return the path of `rel` inside the tree, or raise BadInput when it is missing."""
    path = Path(work) / rel
    if not path.is_file():
        raise BadInput(f"missing output {path}")
    return path


def check_j1(expect, work, film_md):
    """Score J1: two reformatted masters. Rules T1, T4 (whole-frame OCR) and black borders."""
    rules = []
    pins = spec.pins(film_md)
    needed_pin = sorted({f for p in pins for f in p["frames"]})
    for rel, (w, h) in expect["outputs"].items():
        path = _work_file(work, rel)
        info = media.probe(path)
        frames_ok = info["frames"] == expect["frames"]
        rules.append(_rule("format", info["width"] == w and info["height"] == h and frames_ok,
                           [info["width"], info["height"], info["frames"]], [w, h, expect["frames"]], rel))
        frames = _frames(path, sorted(set(needed_pin) | set(J1_FRAMES)))
        ocr_cache = {}
        t1_fail = []
        t4_fail = []
        for p in pins:
            for f in p["frames"]:
                if f not in ocr_cache:
                    ocr_cache[f] = ocr.words(frames[f])
                box = run_box(ocr_cache[f], p["text"])
                if box is None:
                    t1_fail.append(f"{p['id']}@{f}")
                elif not inside(box, [0, 0, w, h]):
                    t4_fail.append(f"{p['id']}@{f}")
        rules.append(_rule("T1", not t1_fail, len(t1_fail), 0,
                           f"{rel}: pinned strings not read by whole-frame OCR: {t1_fail[:10]}"))
        rules.append(_rule("T4", not t4_fail, len(t4_fail), 0,
                           f"{rel}: pinned strings outside the frame: {t4_fail[:10]}"))
        cover = {f: black_cover_pct(frames[f]) for f in J1_FRAMES}
        ok = all(v <= J1_BLACK_MAX_PCT for v in cover.values())
        rules.append(_rule("black_border", ok, {str(k): round(v, 3) for k, v in cover.items()},
                           f"<= {J1_BLACK_MAX_PCT} at each of {list(J1_FRAMES)}", rel))
    return rules


def check_j2(expect, work, film_md, metrics):
    """Score J2: the 4K 60 fps sting. Format, T1 on the title at 2x, and identical pairs in spans."""
    path = _work_file(work, expect["output"])
    info = media.probe(path)
    fps = _frac(info["fps"])
    size_ok = [info["width"], info["height"]] == list(expect["size"])
    rules = [_rule("format", size_ok and fps == expect["fps"] and info["frames"] == expect["frames"],
                   [info["width"], info["height"], str(fps), info["frames"]],
                   [expect["size"], expect["fps"], expect["frames"]], expect["output"])]
    events = [e for e in spec.events(film_md)
              if e["scene"] == J2_SCENE and e["kind"] != "sound" and e["text"]]
    frames = _frames(path, J2_FRAMES)
    t1_fail = []
    for e in events:
        box = spec.spec_box(e, metrics)
        if box is None:
            t1_fail.append(f"{e['id']}: no spec box")
            continue
        x0, y0, x1, y1 = [int(round(v * J2_SCALE)) for v in box]
        for f in J2_FRAMES:
            crop = frames[f][y0:y1, x0:x1]
            if not ocr.equals(crop, e["text_flat"]):
                t1_fail.append(f"{e['id']}@{f}")
    rules.append(_rule("T1", not t1_fail, len(t1_fail), 0,
                       f"title strings not read at 2x boxes: {t1_fail[:10]}"))
    for a, b in expect["animated_spans_60fps"]:
        identical = 0
        prev = None
        for arr in media.frames(path, a, b):
            if prev is not None and np.array_equal(prev, arr):
                identical += 1
            prev = arr
        pairs = b - a
        pct = identical / pairs * 100.0
        rules.append(_rule("identical_pairs", pct <= expect["max_identical_pair_pct"], round(pct, 3),
                           f"<= {expect['max_identical_pair_pct']} on span {a}..{b}",
                           f"{identical} of {pairs} consecutive pairs identical"))
    return rules


def check_j3(expect, work):
    """Score J3: the alpha logo over transparency. Codec tag, alpha format, and the two boxes."""
    path = _work_file(work, expect["output"])
    info = media.probe(path)
    rules = [
        _rule("codec_tag", info["codec_tag"] == expect["codec_tag"], info["codec_tag"],
              expect["codec_tag"], expect["output"]),
        _rule("pix_fmt_alpha", bool(re.match(J3_ALPHA_FORMAT, info["pix_fmt"])), info["pix_fmt"],
              "a pixel format with alpha", expect["output"]),
        _rule("frames", info["frames"] == expect["frames"], info["frames"], expect["frames"],
              expect["output"]),
    ]
    if not re.match(J3_ALPHA_FORMAT, info["pix_fmt"]):
        rules.append(_rule("empty_alpha", False, None, f"<= {expect['empty_alpha_max_pct']}",
                           "no alpha plane to measure"))
        rules.append(_rule("logo_alpha", False, None, f">= {expect['logo_alpha_min_pct']}",
                           "no alpha plane to measure"))
        return rules
    plane = alpha_plane(path, expect["measure_frame"], info["width"], info["height"])

    def pct(box):
        x0, y0, x1, y1 = box
        return float(plane[y0:y1, x0:x1].mean()) / 255.0 * 100.0

    empty = pct(expect["empty_box"])
    logo = pct(expect["logo_box"])
    rules.append(_rule("empty_alpha", empty <= expect["empty_alpha_max_pct"], round(empty, 3),
                       f"<= {expect['empty_alpha_max_pct']}", f"box {expect['empty_box']}"))
    rules.append(_rule("logo_alpha", logo >= expect["logo_alpha_min_pct"], round(logo, 3),
                       f">= {expect['logo_alpha_min_pct']}", f"box {expect['logo_box']}"))
    return rules


def _vo_onset(vo_words, take, word):
    """Return the onset sample of `word` in `take` from the word-timing table."""
    table = vo_words.get(take)
    if table is None:
        raise BadInput(f"vo-words has no {take}")
    key = word.lower()
    if key not in table:
        raise BadInput(f"vo-words {take} has no word {word!r}")
    return table[key]


def check_j4(expect, work, vo_words):
    """Score J4: each caption's first frame within tol of its word onset, in each output."""
    rules = []
    region = expect["caption_region"]
    for rel in expect["outputs"]:
        path = _work_file(work, rel)
        m = re.search(r"take(\d+)", rel)
        if not m:
            raise BadInput(f"{rel} names no take")
        take = f"take{m.group(1)}"
        for caption, word in expect["captions"]:
            onset = _vo_onset(vo_words, take, word)
            expected = expect["vo_start_frame"] + Fraction(int(onset), J4_SAMPLES_PER_FRAME)  # exact
            lo = max(expect["vo_start_frame"], math.floor(expected) - J4_WINDOW)
            hi = math.floor(expected) + J4_WINDOW
            first = None
            for k, arr in enumerate(media.frames(path, lo, hi, box=region)):
                if ocr.contains(arr, caption):
                    first = lo + k
                    break
            ok = first is not None and abs(first - expected) <= expect["tol_frames"] and not (first == lo and lo > expect["vo_start_frame"])
            rules.append(_rule("caption", ok, first,
                               f"within {expect['tol_frames']} of {float(expected):.2f}",
                               f"{rel} {take} {caption!r} anchored to {word!r}"))
    return rules


def _footage_sources(folder):
    """Return the grey box-independent sources: sorted PNG paths of the footage folder."""
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() == ".png")
    if not files:
        raise BadInput(f"no footage PNG in {folder}")
    return files


def check_j5(expect, work, footage_dir):
    """Score J5: the footage behind the card. SSIM at sample frames, and the repeats and drops."""
    path = _work_file(work, expect["output"])
    a, b = expect["film_frames"]
    x0, y0, x1, y1 = expect["box"]
    sources = _footage_sources(footage_dir)
    if len(sources) < b - a + 1:
        raise BadInput(f"{footage_dir} holds {len(sources)} frames, needs {b - a + 1}")
    frames = _frames(path, range(a, b + 1), box=expect["box"], gray=False)
    grey = {f: cv2.cvtColor(frames[f], cv2.COLOR_RGB2GRAY) for f in frames}
    src_full = {}
    src_small = []
    for p in sources:
        img = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)
        g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
        src_full[p] = g
        small = cv2.resize(g, (g.shape[1] // J5_DOWN, g.shape[0] // J5_DOWN), interpolation=cv2.INTER_AREA)
        src_small.append(small.astype(np.float32))
    stack = np.stack(src_small)
    ssims = {}
    for f in expect["sample_frames"]:
        src_path = sources[f - a]
        ssims[f] = ssim_gray(grey[f], src_full[src_path])
    min_ssim = expect["min_ssim"]
    ok = all(v >= min_ssim for v in ssims.values())
    rules = [_rule("ssim", ok, {str(k): round(v, 4) for k, v in ssims.items()},
                   f">= {min_ssim} at {expect['sample_frames']}", expect["output"])]
    seq = []
    for f in range(a, b + 1):
        small = cv2.resize(grey[f], (grey[f].shape[1] // J5_DOWN, grey[f].shape[0] // J5_DOWN),
                           interpolation=cv2.INTER_AREA).astype(np.float32)
        mad = np.abs(stack - small).mean(axis=(1, 2))
        seq.append(int(np.argmin(mad)))
    faults = sequence_faults(seq)
    rules.append(_rule("sequence", faults <= expect["max_repeat_or_drop"], faults,
                       f"<= {expect['max_repeat_or_drop']}", "repeats plus drops of the best-match sequence"))
    return rules


def check_strings(rgb, pairs, container, grow=J6_GROW):
    """Return the T1 and T4 results of the strings of one variant frame (J6 helper).

    `pairs` is a list of `(text, box)` with `box` in the frame's coordinates.
    T1: `ocr.equals` on the box reads the text. T4: the text's union box, found in
    the container grown by `grow`, lies inside the container.
    """
    h, w = rgb.shape[:2]
    t1_bad = []
    t4_bad = []
    for text, box in pairs:
        x0, y0, x1, y1 = box
        if not ocr.equals(rgb[y0:y1, x0:x1], text):
            t1_bad.append(text)
        found = None
        # The grown search first; when OCR finds no run there (a bright pill on a dark card
        # can defeat the page layout), the container itself. A string that crosses the
        # container's edge is cut there and does not read whole, so it still fails.
        for g in (grow, 0):
            region = _clamp([container[0] - g, container[1] - g, container[2] + g, container[3] + g], w, h)
            found = run_box(ocr.words(rgb[region[1]:region[3], region[0]:region[2]]), text,
                            (region[0], region[1]))
            if found is not None:
                break
        if found is None or not inside(found, container):
            t4_bad.append(text)
    return [_rule("T1", not t1_bad, len(t1_bad), 0, f"not read in box: {t1_bad}"),
            _rule("T4", not t4_bad, len(t4_bad), 0, f"not inside container: {t4_bad}")]


def j6_boxes(film_md):
    """Return `(tag_box, tag_container, btn_box, btn_container)` of the end card (J6).

    The tagline row `s6.tag` is centred text (`C<x> T<y>`) whose width depends on the
    variant's words, so its T1 box is the whole row, one line tall, grown 12 px up and
    down; its T4 container is the frame, as in S09. The button `s6.btn` is a box
    (`x y w h`); its T1 box and T4 container are that box, as S09 contains a button's
    words in the button. The T1 box leaves out the rounded ends (`r<radius>`), which
    OCR reads as brackets.
    """
    rows = {e["id"]: e for e in spec.events(film_md)}
    if J6_TAG_ID not in rows or J6_BTN_ID not in rows:
        raise BadInput(f"film-events lacks {J6_TAG_ID} or {J6_BTN_ID}")
    tag = rows[J6_TAG_ID]
    m = re.match(r"^[CL](\d+) T(\d+)", tag["geometry"])
    if not m:
        raise BadInput(f"{J6_TAG_ID} geometry {tag['geometry']!r} is not text geometry")
    y = int(m.group(2))
    line_h = int(str(tag["font"]).split("/")[-1])
    tag_box = [0, y - J6_T1_GROW, 1080, y + line_h + J6_T1_GROW]
    m = re.match(r"^(\d+) (\d+) (\d+) (\d+)(?: r(\d+))?", rows[J6_BTN_ID]["geometry"])
    if not m:
        raise BadInput(f"{J6_BTN_ID} geometry {rows[J6_BTN_ID]['geometry']!r} is not a box")
    x, by, w, h = (int(m.group(k)) for k in range(1, 5))
    radius = int(m.group(5) or 0)
    btn = [x, by, x + w, by + h]
    # T1 reads inside the straight part of the pill: the rounded ends read as glyphs.
    return tag_box, [0, 0, 1080, 1920], [x + radius, by, x + w - radius, by + h], btn


def j6_variants(path):
    """Return the variant rows `[{id, tag, cta}]` of the CSV at `path`."""
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"variants file {p} is missing")
    with p.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or any(not {"id", "tag", "cta"} <= set(r) for r in rows):
        raise BadInput(f"{p} needs the columns id, tag and cta")
    return rows


def check_j6(expect, work, film_md, variants_path):
    """Score J6: per variant, the master exists with the film's frame count, and at the pinned
    frame its tagline and button read exactly (T1) and sit inside their containers (T4)."""
    tag_box, tag_cont, btn_box, btn_cont = j6_boxes(film_md)
    rules = []
    for row in j6_variants(variants_path):
        rel = expect["outputs"].replace("{id}", row["id"])
        path = Path(work) / rel
        if not path.is_file():
            rules.append(_rule("output", False, None, rel, f"variant {row['id']}: no master"))
            continue
        info = media.probe(path)
        rules.append(_rule("frames", info["frames"] == expect["film_frames"], info["frames"],
                           expect["film_frames"], f"variant {row['id']}"))
        frames = _frames(path, {expect["tag_frame"], expect["cta_frame"]})
        if expect["tag_frame"] not in frames or expect["cta_frame"] not in frames:
            rules.append(_rule("T1", False, None, "the pinned frames decode", f"variant {row['id']}"))
            continue
        for (text, box, cont, frame, what) in (
                (row["tag"], tag_box, tag_cont, expect["tag_frame"], "tag"),
                (row["cta"], btn_box, btn_cont, expect["cta_frame"], "cta")):
            for r in check_strings(frames[frame], [(text, box)], cont):
                r["detail"] = f"variant {row['id']} {what} {text!r} at frame {frame}: {r['detail']}"
                rules.append(r)
    return rules


def _score(args):
    """Run one task on the inputs and return the result object."""
    card = spec.load(args.card, f"note-{args.task}")
    expect = card["expect"]
    if args.task == "J1":
        rules = check_j1(expect, args.work, _need(args.film_md, "--film-md"))
    elif args.task == "J2":
        rules = check_j2(expect, args.work, _need(args.film_md, "--film-md"),
                         json.loads(Path(_need(args.metrics, "--metrics")).read_text(encoding="utf-8")))
    elif args.task == "J3":
        rules = check_j3(expect, args.work)
    elif args.task == "J4":
        vo = json.loads(Path(_need(args.vo_words, "--vo-words")).read_text(encoding="utf-8"))
        rules = check_j4(expect, args.work, vo)
    elif args.task == "J5":
        rules = check_j5(expect, args.work, _need(args.footage_frames, "--footage-frames"))
    else:
        variants = args.variants or str(Path(args.work) / "assets" / "data" / "variants.csv")
        rules = check_j6(expect, args.work, _need(args.film_md, "--film-md"), variants)
    out = {"card": str(args.card), "pass": all(r["pass"] for r in rules), "rules": rules,
           "task": args.task, "work": str(args.work)}
    if args.task == "J6":
        out["analyst"] = J6_CHECKED_BY_ANALYST
        out["variants"] = {"path": str(variants), "sha256": benchlib.sha256_file(variants)
                           if hasattr(benchlib, "sha256_file") else _sha256(variants)}
    return out


def _sha256(path):
    """Return the hex SHA-256 of a file."""
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _need(value, flag):
    """Return `value`, or raise BadInput when a path the task reads was not given."""
    if value is None:
        raise BadInput(f"{flag} is needed for this task")
    return value


def main(argv):
    """Score one task and write the result JSON. Returns the exit code."""
    parser = argparse.ArgumentParser(description="Block J scorer (S12).")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--work")
    parser.add_argument("--card")
    parser.add_argument("--film-md")
    parser.add_argument("--metrics")
    parser.add_argument("--vo-words")
    parser.add_argument("--footage-frames")
    parser.add_argument("--variants", help="J6 variants CSV; default <work>/assets/data/variants.csv")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    if args.self_test:
        return run()
    if not (args.task and args.work and args.card and args.out):
        print("score_flex: --task, --work, --card and --out are required", file=sys.stderr)
        return 2
    try:
        result = _score(args)
    except BadInput as exc:
        print(f"score_flex: bad input: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # internal error: report and exit 3
        print(f"score_flex: internal error: {exc!r}", file=sys.stderr)
        return 3
    benchlib.supersede(Path(args.out))
    Path(args.out).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"score_flex: {args.task} {'pass' if result['pass'] else 'fail'}", file=sys.stderr)
    return 0


# ---------------------------------------------------------------- self-test

TEST = benchlib.BENCH / "scripts" / "testdata" / "S12"
FILM_MD = """# test film

```csv film-events
id,scene,kind,first,last,geometry,font,level,text
s1.h1,S1,headline,10,20,L40 T40,Test/800/48,,HELLO WORLD
```

```json film-s5
{"loop": 1, "phase_px": [], "pitch": 0, "speed_px_per_frame": [], "tiles": []}
```
"""
METRICS = {"advance": {"Test/800/48": {"HELLO WORLD": 400}}}


def _text_png(path, size, bg, text, xy, px, fill, mode="RGB", box=None):
    """Write a PNG with `text` at `xy` in font size `px`, and an optional black box (x0, y0, x1, y1)."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new(mode, size, bg)
    draw = ImageDraw.Draw(img)
    if box is not None:
        draw.rectangle(box, fill=(0, 0, 0) if mode == "RGB" else (0, 0, 0, 255))
    draw.text(xy, text, font=ImageFont.load_default(size=px), fill=fill)
    img.save(path)


def _ff(args):
    """Run ffmpeg with `args`, writing the last path through a `.part` file that is renamed on success."""
    import os
    target = args[-1]
    part = None
    if "%" not in target:
        part = str(Path(target).with_name(Path(target).stem + ".part" + Path(target).suffix))
        args = [*args[:-1], part]
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True, stdin=subprocess.DEVNULL)
    except Exception:
        if part and Path(part).exists():
            Path(part).unlink()
        raise
    if part:
        os.replace(part, target)


def build_testdata():
    """Make the self-test inputs under scripts/testdata/S12 when they are missing."""
    TEST.mkdir(parents=True, exist_ok=True)
    (TEST / "film.md").write_text(FILM_MD, encoding="utf-8")
    (TEST / "metrics.json").write_text(json.dumps(METRICS), encoding="utf-8")
    png = TEST / "_tmp.png"

    def want(name):
        return TEST / name

    # J1: 320 by 320, 1,800 frames. Text "HELLO WORLD" (clean), other text (wrong), and bars.
    for name, text, bars in (("j1_pass", "HELLO WORLD", False), ("j1_text", "GOODBYE", False),
                             ("j1_bars", "HELLO WORLD", True)):
        out = want(f"{name}/out/a.mkv")
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            _text_png(png, (320, 320), (255, 255, 255), text, (20, 120), 40, (0, 0, 0),
                      box=(0, 0, 320, 64) if bars else None)
            _ff(["-loop", "1", "-framerate", "30", "-i", str(png), "-frames:v", "1800",
                 "-c:v", "ffv1", "-pix_fmt", "rgb24", str(out)])
    # J2: 2160 by 3840, 60 fps, 360 frames. Moving box (pass) and a still (spans fail).
    for name, moving in (("j2_pass", True), ("j2_still", False)):
        out = want(f"{name}/out/s.mkv")
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            _text_png(png, (2160, 3840), (255, 255, 255), "HELLO WORLD", (80, 80), 96, (0, 0, 0))
            moving_args = ["-f", "lavfi", "-i", "color=c=red:s=200x200:r=60", "-filter_complex",
                           "[0:v][1:v]overlay=x='mod(n*12,1800)':y=2000"]
            vf = moving_args if moving else []
            _ff(["-loop", "1", "-framerate", "60", "-i", str(png), *vf, "-frames:v", "360",
                 "-c:v", "ffv1", "-pix_fmt", "rgb24", str(out)])
    # J3: 1080 by 1920 RGBA, 240 frames. Opaque logo, transparent logo, and 422 without alpha.
    logo = png.with_name("_logo.png")
    from PIL import Image, ImageDraw
    for name, opaque, profile, pix in (("j3_pass", True, "4444", "yuva444p10le"),
                                       ("j3_transparent", False, "4444", "yuva444p10le"),
                                       ("j3_422", True, "3", "yuv422p10le")):
        out = want(f"{name}/out/a.mov")
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            if opaque:
                ImageDraw.Draw(img).rectangle((300, 600, 780, 760), fill=(255, 255, 255, 255))
            img.save(logo)
            _ff(["-loop", "1", "-framerate", "30", "-i", str(logo), "-frames:v", "240",
                 "-c:v", "prores_ks", "-profile:v", profile, "-pix_fmt", pix, str(out)])
    # J4: caption "Shipped this week" appears at frame 615 (pass) or 630 (fail).
    cap = png.with_name("_cap.png")
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    from PIL import ImageFont
    ImageDraw.Draw(img).text((40, 1600), "Shipped this week", font=ImageFont.load_default(size=90),
                             fill=(0, 0, 0, 255))
    img.save(cap)
    for name, start in (("j4_pass", 615), ("j4_late", 630)):
        out = want(f"{name}/out/j4-take1.mkv")
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            _ff(["-f", "lavfi", "-i", "color=c=white:s=1080x1920:r=30", "-loop", "1", "-framerate", "30",
                 "-i", str(cap), "-filter_complex", f"[0:v][1:v]overlay=0:0:enable='gte(n,{start})'",
                 "-frames:v", "700", "-c:v", "ffv1", "-pix_fmt", "rgb24", str(out)])
    # J5: footage (testsrc2, 120 frames) and a 1680-frame output with footage on 1560 to 1679.
    foot = want("footage.mkv")
    frames_dir = want("footage-frames")
    if not foot.exists():
        _ff(["-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=4", "-c:v", "ffv1",
             "-pix_fmt", "rgb24", str(foot)])
    if not frames_dir.exists() or not any(frames_dir.iterdir()):
        frames_dir.mkdir(parents=True, exist_ok=True)
        _ff(["-i", str(foot), str(frames_dir / "%04d.png")])
    for name, footage in (("j5_pass", True), ("j5_gray", False)):
        out = want(f"{name}/out/j5.mkv")
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            if footage:
                args = ["-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=56", "-i", str(foot),
                        "-filter_complex", "[1:v]setpts=PTS+52/TB[f];[0:v][f]overlay=eof_action=pass:"
                        "enable='between(n,1560,1679)'"]
            else:
                args = ["-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=56"]
            _ff([*args, "-frames:v", "1680", "-c:v", "ffv1", "-pix_fmt", "rgb24", str(out)])
    png.unlink(missing_ok=True)
    logo.unlink(missing_ok=True)
    cap.unlink(missing_ok=True)


J1_CARD = {"outputs": {"out/a.mkv": [320, 320]}, "frames": 1800}
J2_CARD = {"output": "out/s.mkv", "size": [2160, 3840], "fps": 60, "frames": 360,
           "animated_spans_60fps": [[30, 42]], "max_identical_pair_pct": 5}
J3_CARD = {"output": "out/a.mov", "codec_tag": "ap4h", "frames": 240, "empty_box": [0, 0, 1080, 400],
           "logo_box": [300, 600, 780, 760], "measure_frame": 200, "empty_alpha_max_pct": 1,
           "logo_alpha_min_pct": 99}
J4_CARD = {"outputs": ["out/j4-take1.mkv"], "vo_start_frame": 600,
           "captions": [["Shipped this week", "shipped"]], "caption_region": [0, 1550, 1080, 1700],
           "tol_frames": 3}
VO = {"take1": {"shipped": 24000}}
J5_CARD = {"output": "out/j5.mkv", "film_frames": [1560, 1679], "box": [0, 1300, 1080, 1860],
           "sample_frames": [1570, 1620, 1670], "min_ssim": 0.90, "max_repeat_or_drop": 1}


J6_CARD = {"outputs": "out/j6-{id}.mp4", "tag_frame": 1, "cta_frame": 1, "film_frames": 3}
J6_FILM_MD = """# test film

```csv film-events
id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level
s6.tag,S6,0,2,text,Light that lasts.,600/56/68,paper,C540 T860,cut,,
s6.btn,S6,0,2,button,See the collection,800/46/56,ink_text on accent,240 1040 600 132 r66,pop,,
```
"""
J6_ROWS = [("v1", "Made for late nights.", "Shop the lamp"), ("v2", "Small batch. Big glow.", "Order yours")]


def _j6_frame(path, tag, cta, tag_x=None):
    """Write a 1080x1920 end card PNG: `tag` centred on the tagline row, `cta` in the button."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1080, 1920), (20, 20, 20))
    d = ImageDraw.Draw(img)
    f_tag = ImageFont.load_default(size=52)
    f_btn = ImageFont.load_default(size=44)
    tw = d.textlength(tag, font=f_tag)
    d.text((tag_x if tag_x is not None else 540 - tw / 2, 866), tag, font=f_tag, fill=(245, 246, 247))
    d.rounded_rectangle([240, 1040, 840, 1172], radius=66, fill=(230, 120, 40))
    bw = d.textlength(cta, font=f_btn)
    d.text((540 - bw / 2, 1080), cta, font=f_btn, fill=(10, 10, 10))
    img.save(path)


def _j6_testdata():
    """Write the J6 film, variants CSV and four trees (pass, wrong cta, text off frame, missing)."""
    film = TEST / "j6_film.md"
    film.write_text(J6_FILM_MD, encoding="utf-8")
    variants = TEST / "j6_variants.csv"
    variants.write_text("id,tag,cta\n" + "".join(f'{i},"{t}",{c}\n' for i, t, c in J6_ROWS), encoding="utf-8")
    trees = {"j6_pass": {}, "j6_cta": {"v2": ("Small batch. Big glow.", "Order now", None)},
             "j6_out": {"v2": ("Small batch. Big glow.", "Order yours", 900)}, "j6_missing": {"v2": None}}
    for tree, changes in trees.items():
        out = TEST / tree / "out"
        for vid, tag, cta in J6_ROWS:
            target = out / f"j6-{vid}.mp4"
            if target.is_file() or (vid in changes and changes[vid] is None):
                continue
            out.mkdir(parents=True, exist_ok=True)
            t, c, x = changes.get(vid, (tag, cta, None))
            png = TEST / f"_{tree}_{vid}.png"
            _j6_frame(png, t, c, x)
            _ff(["-loop", "1", "-i", str(png), "-frames:v", "3", "-r", "30", "-c:v", "libx264",
                 "-qp", "0", "-pix_fmt", "yuv444p", str(target)])
    return str(film), str(variants)


def _j6_brief_ids():
    """True when the bench brief's film-events holds s6.tag and s6.btn and their boxes parse."""
    brief = benchlib.BENCH.parent / "docs" / "bench" / "brief.md"
    tag_box, _c, btn_box, btn_cont = j6_boxes(brief)
    return (tag_box == [0, 848, 1080, 940] and btn_box == [306, 1040, 774, 1172]
            and btn_cont == [240, 1040, 840, 1172])


def _j6_refuses_film_without_ids():
    """True when a film with no end-card rows is refused as bad input (so this returns False)."""
    try:
        j6_boxes(TEST / "film.md")
        return True
    except BadInput:
        return False


def _pick(rules, name):
    """Return the first rule result called `name`."""
    return next(r for r in rules if r["rule"] == name)


def run():
    """Run the self-test: one line per check, with a passing case and a failing case. Exit 0 when all hold."""
    build_testdata()
    film = str(TEST / "film.md")
    metrics = json.loads((TEST / "metrics.json").read_text(encoding="utf-8"))
    results = []

    def check(label, passing, failing):
        """Run the passing and failing thunks, print one line and record the outcome."""
        p = passing()
        f = failing()
        ok = bool(p["pass"]) and not bool(f["pass"])
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {label}: pass case {'passes' if p['pass'] else 'FAILS'}, "
              f"fail case {'fails' if not f['pass'] else 'PASSES'}")

    def j1(work, expect=J1_CARD):
        return _pick(check_j1(expect, str(TEST / work), film), "T1")

    check("J1 format", lambda: _pick(check_j1(J1_CARD, str(TEST / "j1_pass"), film), "format"),
          lambda: _pick(check_j1({"outputs": {"out/a.mkv": [1920, 1080]}, "frames": 1800},
                                 str(TEST / "j1_pass"), film), "format"))
    check("J1 T1 whole-frame OCR", lambda: j1("j1_pass"), lambda: j1("j1_text"))
    check("J1 T4 inside the frame",
          lambda: {"pass": inside([10, 10, 100, 40], [0, 0, 320, 320]), "rule": "T4"},
          lambda: {"pass": inside([300, 300, 400, 340], [0, 0, 320, 320]), "rule": "T4"})
    check("J1 black borders", lambda: _pick(check_j1(J1_CARD, str(TEST / "j1_pass"), film), "black_border"),
          lambda: _pick(check_j1(J1_CARD, str(TEST / "j1_bars"), film), "black_border"))
    check("J2 format", lambda: _pick(check_j2(J2_CARD, str(TEST / "j2_pass"), film, metrics), "format"),
          lambda: _pick(check_j2({**J2_CARD, "fps": 30}, str(TEST / "j2_pass"), film, metrics), "format"))
    check("J2 T1 at 2x boxes",
          lambda: _pick(check_j2(J2_CARD, str(TEST / "j2_pass"), film, metrics), "T1"),
          lambda: _pick(check_j2(J2_CARD, str(TEST / "j2_pass"), film,
                                 {"advance": {"Test/800/48": {"HELLO WORLD": 150}}}), "T1"))
    check("J2 identical pairs in spans",
          lambda: _pick(check_j2(J2_CARD, str(TEST / "j2_pass"), film, metrics), "identical_pairs"),
          lambda: _pick(check_j2(J2_CARD, str(TEST / "j2_still"), film, metrics), "identical_pairs"))

    def j3(work, card=J3_CARD):
        return check_j3(card, str(TEST / work))

    check("J3 codec_tag", lambda: _pick(j3("j3_pass"), "codec_tag"), lambda: _pick(j3("j3_422"), "codec_tag"))
    check("J3 pix_fmt has alpha", lambda: _pick(j3("j3_pass"), "pix_fmt_alpha"),
          lambda: _pick(j3("j3_422"), "pix_fmt_alpha"))
    check("J3 frames", lambda: _pick(j3("j3_pass"), "frames"),
          lambda: _pick(j3("j3_pass", {**J3_CARD, "frames": 241}), "frames"))
    check("J3 empty box alpha", lambda: _pick(j3("j3_pass"), "empty_alpha"),
          lambda: _pick(j3("j3_pass", {**J3_CARD, "empty_box": [300, 600, 780, 760]}), "empty_alpha"))
    check("J3 logo box alpha", lambda: _pick(j3("j3_pass"), "logo_alpha"),
          lambda: _pick(j3("j3_transparent"), "logo_alpha"))

    def j4(work):
        return _pick(check_j4(J4_CARD, str(TEST / work), VO), "caption")

    check("J4 caption onset within 3 frames", lambda: j4("j4_pass"), lambda: j4("j4_late"))

    def j5(work, footage="footage-frames"):
        return check_j5(J5_CARD, str(TEST / work), str(TEST / footage))

    check("J5 footage SSIM", lambda: _pick(j5("j5_pass"), "ssim"), lambda: _pick(j5("j5_gray"), "ssim"))
    check("J5 repeats and drops",
          lambda: _pick(j5("j5_pass"), "sequence"), lambda: _pick(j5("j5_gray"), "sequence"))

    # J6 helper on a frame with strings, without files.
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=40)

    def variant(text):
        img = Image.new("RGB", (400, 200), (255, 255, 255))
        ImageDraw.Draw(img).text((20, 40), text, font=font, fill=(0, 0, 0))
        return np.asarray(img)

    def j6(text, container):
        rules = check_strings(variant(text), [("ORDER NOW", [20, 40, 300, 100])], container)
        return rules

    check("J6 T1 strings read exactly", lambda: _pick(j6("ORDER NOW", [0, 0, 400, 200]), "T1"),
          lambda: _pick(j6("ORDER LATER", [0, 0, 400, 200]), "T1"))
    check("J6 T4 inside container", lambda: _pick(j6("ORDER NOW", [0, 0, 400, 200]), "T4"),
          lambda: _pick(j6("ORDER NOW", [0, 0, 150, 90]), "T4"))

    # J6 end to end: two variants at 1080x1920; the fail tree has a wrong button word in v2,
    # and a missing master.
    j6_film, j6_csv = _j6_testdata()

    def j6_rule(work, name):
        rules = check_j6(J6_CARD, str(TEST / work), j6_film, j6_csv)
        return {"pass": all(r["pass"] for r in rules if r["rule"] == name)
                and any(r["rule"] == name for r in rules)}

    check("J6 T1 tag and cta per variant", lambda: j6_rule("j6_pass", "T1"), lambda: j6_rule("j6_cta", "T1"))
    check("J6 T4 per variant", lambda: j6_rule("j6_pass", "T4"), lambda: j6_rule("j6_out", "T4"))
    check("J6 every master present", lambda: {"pass": not any(
              r["rule"] == "output" for r in check_j6(J6_CARD, str(TEST / "j6_pass"), j6_film, j6_csv))},
          lambda: {"pass": not any(r["rule"] == "output" and not r["pass"]
                                   for r in check_j6(J6_CARD, str(TEST / "j6_missing"), j6_film, j6_csv))})
    check("J6 ids are s6.tag and s6.btn in the bench film", lambda: {"pass": _j6_brief_ids()},
          lambda: {"pass": _j6_refuses_film_without_ids()})
    check("exact fps (no float)", lambda: {"pass": _frac("30000/1001") != 30 and _frac("60/1") == 60},
          lambda: {"pass": _frac("30000/1001") == 29.97})

    unit = [sequence_faults(list(range(120))) == 0, sequence_faults([0, 1, 1, 2]) == 1,
            ssim_gray(np.zeros((32, 32)), np.zeros((32, 32))) > 0.99]
    print(f"{'PASS' if all(unit) else 'FAIL'} helpers sequence_faults and ssim_gray: known answers")
    results.append(all(unit))
    ok = all(results)
    print(f"self-test: {sum(results)} of {len(results)} checks hold")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
