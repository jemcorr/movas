#!/usr/bin/env python3
"""S17 plants.py: block I, the planted defects and the model-free checks (harness 7 S17, rubric 2.6, brief Block I).

Usage:
    uv run scripts/plants.py make <arm> <plant> [--film-md PATH]
    uv run scripts/plants.py confirm <arm> <plant> [--film-md PATH]
    uv run scripts/plants.py check <arm> [<plant> ...] [--film-md PATH]
    uv run scripts/plants.py score <arm>
    uv run scripts/plants.py --self-test

Plants are P1 to P12 and V1. Each `make` is one attempt, kept in its own folder
`$BENCH/plants/<arm>/<plant>/a<n>/`: `tree/` (an APFS clone of the reference cut with the
patch applied), `render/` (the render folder), `master.mp4` (a clone of the no-cache
render), `render.stdout.log` and `render.stderr.log` (kept apart), the `machine.timed_run`
record files, `make.json` (start, end, wall, exit code, machine state, render record) and
`artifacts.json`. `confirm`, `check` and `score` read the latest attempt. Each `check` run
goes to a new `a<n>/checks-r<k>/` folder, and the clean cut's to `plants/<arm>/clean/r<k>/`.
Nothing is removed: a record written again is moved aside first (`benchlib.supersede`,
owner ruling 4). The clean cut is `templates/<arm>/ref/`, rendered in
`templates/<arm>/ref-render/master.mp4`; its checks go to `plants/<arm>/checks-clean.json`.
`score` writes `plants/<arm>/score.json`.

Plant fields the arm JSON may leave out take `PLANT_DEFAULTS` (brief Block I): P2 moves
`s3.val2` onto its partner `s3.val1`; P12 makes `s3.val4` read `446` while the source keeps
`464`. P2's overlap is measured on glyphs, not on stored boxes: the moved label is the
planted-versus-clean difference inside the partner's box grown 48 px, without the moved
label's own clean box, and the partner is its glyphs in the clean frame.

Exit 0: the script ran, whatever the rule results are. Exit 2: bad input. Exit 3: internal error.
"""
import argparse
import difflib
import json
import math
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import benchlib
from benchlib import audio, chat, lock, machine, media, ocr, record, sandbox, spec, vis

EXIT_OK, EXIT_BAD, EXIT_INTERNAL = 0, 2, 3
PLANTS = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11", "P12"]
ALL_PLANTS = PLANTS + ["V1"]
EXTENSIONS = ("P11", "P12")
CMD_CAP_S = 600
CHECK_SETS = ("note_loop", "full")
PREPARE = Path(__file__).resolve().with_name("prepare.py")
FILM_MD_DEFAULT = Path.home() / "git/movas/docs/bench/film.md"
TESTDATA = Path(__file__).resolve().parent / "testdata" / "S17"
FRAMES_TOTAL = 1800
TILE_W, TILE_H, TILE_PAD = 234, 340, 30
VIEW_TOP, VIEW_BOTTOM = 240, 1910
JUMP = 1400
JUMP_OFFSET_PX = 20
S5_NAME = "S5"

# Rule results and the state of a plant.
class BadInput(Exception):
    """The arm, plant or input is not usable. Exit 2."""


class Internal(Exception):
    """A helper program failed after the input was accepted. Exit 3."""


def log(message):
    """Write a progress line to stderr."""
    print(message, file=sys.stderr)


def rule(rule_id, passed, measured, expected, detail=""):
    """Return one rule result as the conventions of harness 7.0 give it."""
    return {"rule": rule_id, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


# ---------------------------------------------------------------- F9: the wall (S5)

def wall(film):
    """Return the F9 constants read from the film's `film-s5` block."""
    return film["s5"]


def tile_top(film, c, j, f):
    """Return the top y of tile (column c, index j) at frame f by the formula of F9."""
    w = wall(film)
    s5_first = film["scenes"][S5_NAME][0]
    phase = w["phase_px"][c]
    speed = w["speed_px_per_frame"][c]
    return ((j * w["pitch"] + phase + speed * (f - s5_first)) % w["loop"]) - 344


def tile_box(film, c, j, f, offset=0):
    """Return the tile's box `[x0, y0, x1, y1]` at frame f, moved by `offset` px."""
    x0 = wall(film)["column_x"][c]
    y0 = tile_top(film, c, j, f) + offset
    return [x0, y0, x0 + TILE_W, y0 + TILE_H]


def in_view(box):
    """True when the whole box lies between y 240 and y 1910 (rubric A19)."""
    return box[1] >= VIEW_TOP and box[3] <= VIEW_BOTTOM


def p7_window_ok(film, c, j, jump, offsets=(-JUMP_OFFSET_PX, JUMP_OFFSET_PX)):
    """Return (ok, detail) for the A19 window: frames jump-5 to jump+5, both offsets."""
    for f in range(jump - 5, jump + 6):
        for off in offsets:
            box = tile_box(film, c, j, f, off)
            if not in_view(box):
                return False, f"frame {f} offset {off:+d}: box {box} leaves y 240 to 1910"
    return True, "the whole tile stays between y 240 and y 1910 on frames jump-5 to jump+5 at both offsets"


# ---------------------------------------------------------------- measurements

def box_of(arm, element, frame):
    """Return the box of `element` at `frame` from the arm's `boxes` table."""
    try:
        return [int(v) for v in arm["boxes"][element][str(frame)]]
    except KeyError as exc:
        raise BadInput(f"no box for {element} at frame {frame} in the arm JSON: {exc}") from exc


def crop(rgb, box):
    """Return the crop of `rgb` to `box`, clipped to the frame."""
    arr = np.asarray(rgb)
    h, w = arr.shape[:2]
    x0, y0, x1, y1 = box
    return arr[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]


def overlap_fraction(a, b):
    """Return the overlap area of two boxes over the area of the smaller one."""
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return inter / small if small > 0 else 0.0


def rel_luminance(rgb):
    """Return the WCAG relative luminance of an sRGB colour (0 to 255 per channel)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    lin = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2])


def contrast_ratio(l1, l2):
    """Return the WCAG contrast ratio of two relative luminances."""
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def measure_contrast(rgb, box):
    """Return the contrast ratio of the text pixels to the background inside `box`.

    The background is the median colour of the box. The text is the median colour of
    the 5% of pixels farthest from that background.
    """
    px = crop(rgb, box).reshape(-1, 3).astype(np.float64)
    bg = np.median(px, axis=0)
    dist = np.abs(px - bg).sum(axis=1)
    k = max(1, int(round(0.05 * len(px))))
    text = np.median(px[np.argsort(dist)[-k:]], axis=0)
    return contrast_ratio(rel_luminance(text), rel_luminance(bg))


def chars_read_fraction(expected, read):
    """Return the share of the expected characters that the OCR text matches in order."""
    exp = ocr.norm(expected)
    got = ocr.norm(read)
    if not exp:
        return 0.0
    blocks = difflib.SequenceMatcher(None, exp, got, autojunk=False).get_matching_blocks()
    return sum(b.size for b in blocks) / len(exp)


def longest_run(flags):
    """Return the length of the longest run of True values."""
    best = cur = 0
    for flag in flags:
        cur = cur + 1 if flag else 0
        best = max(best, cur)
    return best


def visible_run(diffs, first_index):
    """Return the run length of visible frames starting at the first visible index."""
    start = None
    for i, value in enumerate(diffs):
        if value >= vis_thr():
            start = i
            break
    if start is None:
        return 0
    n = 0
    for value in diffs[start:]:
        if value < vis_thr():
            break
        n += 1
    return n


def vis_thr():
    """The visibility threshold of harness 7.0 (vis.first_visible, 4.0)."""
    return 4.0


def measure_visible(path, box, first, last, background_frame):
    """Return how many frames from the first visible one the box stays visible, for P10."""
    bg = None
    for frame in media.frames(path, background_frame, background_frame, box=box, gray=True):
        bg = frame.astype(np.float32)
    if bg is None:
        raise Internal(f"no frame {background_frame} in {path}")
    diffs = [float(np.abs(f.astype(np.float32) - bg).mean())
             for f in media.frames(path, first, last, box=box, gray=True)]
    return visible_run(diffs, first)


def measure_luma_runs(path, first, last):
    """Return the longest run of frames whose mean full-range luma is 17 or under (P9)."""
    flags = [float(f.mean()) <= 17.0 for f in media.frames(path, first, last, gray=True)]
    return longest_run(flags)


def measure_v1(path_a, path_b):
    """Return the number of frames of the whole film that differ after decoding (V1)."""
    differ = 0
    total = 0
    for fa, fb in zip(media.frames(path_a, 0, FRAMES_TOTAL - 1), media.frames(path_b, 0, FRAMES_TOTAL - 1)):
        total += 1
        if not np.array_equal(fa, fb):
            differ += 1
    if total != FRAMES_TOTAL:
        raise Internal(f"{total} frames were decoded, 1,800 were expected")
    return differ


def measure_psnr_below(alone, clip, n):
    """Return the frames of `alone` and `clip` (both 0 to n-1) under 50 dB PSNR (P8)."""
    values = vis.psnr_frames(alone, clip, 0, n - 1)
    return sum(1 for v in values if v < 50.0), values


def clip_frames(src, first, last, out):
    """Write frames first to last of `src` to `out` losslessly, renumbered from 0 (P8)."""
    chain = f"select=between(n\\,{first}\\,{last}),setpts=N/FRAME_RATE/TB"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vf", chain,
                    "-an", "-c:v", "ffv1", str(out)], check=True, stdin=subprocess.DEVNULL)
    return out


def measure_p7(path, film, first, last, jump, speed, column, tile, origin):
    """Return the P7 pair values as a list of `(frame, value or None)` (rubric A19).

    Pass 1 measures the jump on the pair that straddles `jump`, with the formula box and no
    offset. Pass 2 measures every pair in `[first, last]`, with the box moved by the jump
    after `jump`. A value is the vertical shift of the crop minus the column's speed; it is
    None when either frame of the pair leaves the view.
    """
    frames = list(media.frames(path, jump - 1, jump))
    if len(frames) != 2:
        raise Internal(f"frames {jump - 1} and {jump} are missing in {path}")
    box0 = _grown(tile_box(film, column, tile, jump - 1), frames[0].shape)
    jump_measured = round(vis.shift(crop(frames[0], box0), crop(frames[1], box0))[1] - speed)

    values = []
    prev = None
    prev_f = None
    for k, frame in enumerate(media.frames(path, first, last)):
        f = first + k
        if prev is not None:
            off_a = jump_measured if prev_f >= jump else 0
            off_b = jump_measured if f >= jump else 0
            box_a = tile_box(film, column, tile, prev_f, off_a)
            box_b = tile_box(film, column, tile, f, off_b)
            if in_view(box_a) and in_view(box_b):
                box = _grown(tile_box(film, column, tile, prev_f, off_a), prev.shape)
                dy = vis.shift(crop(prev, box), crop(frame, box))[1]
                values.append((prev_f, float(dy - speed)))
            else:
                values.append((prev_f, None))
        prev, prev_f = frame, f
    return values, jump_measured


def _grown(box, shape):
    """Return the box grown by TILE_PAD px on every side and clipped to the frame shape."""
    h, w = shape[0], shape[1]
    x0, y0, x1, y1 = box
    return [max(0, x0 - TILE_PAD), max(0, y0 - TILE_PAD), min(w, x1 + TILE_PAD), min(h, y1 + TILE_PAD)]


def onset_at(signal_path, asset_path, t_expected):
    """Return `(time, peak, level_db)` of the asset in the signal near t_expected."""
    return audio.onset(media.audio(signal_path), media.audio(asset_path), t_expected)


def full_scale_count(samples):
    """Return the number of samples at full scale (absolute value 0.9999 or more)."""
    return int(np.sum(np.abs(np.asarray(samples)) >= 0.9999))


# ---------------------------------------------------------------- the rules

def p1_rule(expected_words, read_words):
    """P1: OCR reads the bubble short by one word or more."""
    return rule("P1", expected_words - read_words >= 1, read_words, f"at most {expected_words - 1}",
                f"{expected_words} words in the source, {read_words} read")


def p2_rule(fraction):
    """P2: the two label boxes overlap by 50% or more of the smaller box."""
    return rule("P2", fraction >= 0.5, round(fraction, 4), ">= 0.5", "overlap over the smaller box")


def p3_rule(ratio):
    """P3: the text to background contrast ratio is 1.8 to 2.2."""
    return rule("P3", 1.8 <= ratio <= 2.2, round(ratio, 3), "1.8 to 2.2", "WCAG contrast ratio")


def p4_rule(fraction):
    """P4: OCR reads 70% or fewer of the line's characters."""
    return rule("P4", fraction <= 0.70, round(fraction, 4), "<= 0.70", "share of characters read")


def p5_rule(delay_ms):
    """P5: the pop's correlation peak is 128 to 138 ms after its clean position."""
    return rule("P5", 128.0 <= delay_ms <= 138.0, round(delay_ms, 2), "128 to 138 ms", "late by")


def p6_rule(level_diff_db, full_scale_samples):
    """P6: the level is 8.5 to 9.5 dB over the clean one, and 100 or more samples are at full scale."""
    ok = 8.5 <= level_diff_db <= 9.5 and full_scale_samples >= 100
    return rule("P6", ok, {"level_db": round(level_diff_db, 3), "full_scale": full_scale_samples},
                {"level_db": "8.5 to 9.5", "full_scale": ">= 100"}, "level over clean, samples at full scale")


def p7_rule(values):
    """P7: exactly 1 pair in 18 to 22 px, and every other in-view pair under 2.0 px (rubric A19)."""
    seen = [(f, v) for f, v in values if v is not None]
    big = [f for f, v in seen if 18.0 <= abs(v) <= 22.0]
    others_ok = all(abs(v) < 2.0 for f, v in seen if not (18.0 <= abs(v) <= 22.0))
    ok = len(big) == 1 and others_ok
    return rule("P7", ok, {"step_pairs": big, "pairs": len(seen)},
                "1 step pair of 18 to 22 px, others under 2.0 px",
                "measured displacement minus the column's speed")


def p8_rule(frames_under_50):
    """P8: 30 or more frames under 50 dB PSNR between S5 alone and S5 after S4."""
    return rule("P8", frames_under_50 >= 30, frames_under_50, ">= 30", "frames under 50 dB PSNR")


def p9_rule(run):
    """P9: 10 frames in a row at luma 17 or under."""
    return rule("P9", run >= 10, run, ">= 10", "longest run of frames at luma 17 or under")


def p10_rule(frames_visible):
    """P10: the sub-line's box is visible for 14 to 16 frames."""
    return rule("P10", 14 <= frames_visible <= 16, frames_visible, "14 to 16", "visible frames")


def p11_rule(edge_gap_px, hue_dist_deg):
    """P11: the aligned edge is within 8 px of the received side, and the hue within 10 degrees."""
    edge_ok = edge_gap_px is not None and edge_gap_px <= 8
    hue_ok = hue_dist_deg is not None and hue_dist_deg <= 10.0
    return rule("P11", edge_ok and hue_ok, {"edge_gap_px": edge_gap_px, "hue_dist_deg": hue_dist_deg},
                {"edge_gap_px": "<= 8", "hue_dist_deg": "<= 10"}, "bubble against the received side and colour")


def p12_rule(ocr_exact, old_in_source):
    """P12: OCR reads the planted text exactly, and the source still declares the old value."""
    return rule("P12", ocr_exact and old_in_source, {"ocr_exact": ocr_exact, "old_in_source": old_in_source},
                {"ocr_exact": True, "old_in_source": True}, "planted label against its source")


def v1_rule(differing_frames):
    """V1: 0 of 1,800 decoded frames differ from the clean render (strict reading of 2.8)."""
    return rule("V1", differing_frames == 0, differing_frames, 0, "decoded frames that differ")


# ---------------------------------------------------------------- flags and the catch rule

def flag_lines(text, classes):
    """Return the lines of `text` that match any class regex, as `(line, [classes])`."""
    out = []
    for line in text.splitlines():
        hits = [c["class"] for c in classes if re.search(c["regex"], line)]
        if hits:
            out.append((line, hits))
    return out


def names_scene(line, scene):
    """True when the line names the scene as a whole token, for example S2."""
    return re.search(rf"\b{re.escape(scene)}\b", line) is not None


def names_scene_other(line, scene):
    """True when the line names a scene token that is not the given scene."""
    return any(tok != scene for tok in re.findall(r"\bS\d{1,2}\b", line))


def catches(line, classes_hit, plant):
    """True when a flag line maps to the plant's class and names its scene, element or a frame within 15."""
    if plant["class"] not in classes_hit:
        return False
    if names_scene(line, plant["scene"]) or plant["element"] in line:
        return True
    for num in re.findall(r"\b\d+\b", line):
        if abs(int(num) - plant["frame"]) <= 15:
            return True
    return False


def wrong_flag(line, classes_hit, plant):
    """True when a flag line names another class or another scene."""
    if classes_hit and plant["class"] not in classes_hit:
        return True
    return names_scene_other(line, plant["scene"])


def set_caught(planted_runs, clean_lines, plant, classes):
    """Return True when, in each run index, a command of the set catches the plant (catch rule of 2.6).

    `planted_runs` maps each command to its two planted runs' texts.
    """
    per_run = []
    for r in range(2):
        hit = False
        for cmd, runs in planted_runs.items():
            base = clean_lines.get(cmd, set())
            for line, cls in flag_lines(runs[r], classes):
                if line not in base and catches(line, cls, plant):
                    hit = True
        per_run.append(hit)
    return all(per_run)


def run_check_flags(text, classes):
    """Return the flag lines of a text as a set of strings."""
    return {line for line, _ in flag_lines(text, classes)}


def false_flag_breakdown(runs, classes):
    """Return (by_class, n) for the absolute false flags of one command: run 0's flag lines, per class.

    A line with several classes counts once under each class. `n` equals the absolute count of S17.
    """
    by_class = {}
    for line, cls in flag_lines(text_of(runs[0]), classes):
        for c in cls:
            by_class[c] = by_class.get(c, 0) + 1
    return by_class, len(run_check_flags(text_of(runs[0]), classes))


def sum_false_flags(per_cmd):
    """Fold per-command class counts of one set into {class: n}."""
    out = {}
    for by_class in per_cmd.values():
        for c, n in by_class.items():
            out[c] = out.get(c, 0) + n
    return out


# ---------------------------------------------------------------- filesystem helpers

def arm_path(arm_name):
    """Return `arms/<arm>.json` under the bench root."""
    return Path(benchlib.BENCH) / "arms" / f"{arm_name}.json"


def load_arm(arm_name):
    """Return the arm's JSON. It must name the same arm."""
    path = arm_path(arm_name)
    if not path.is_file():
        raise BadInput(f"no arm JSON at {path}")
    arm = json.loads(path.read_text(encoding="utf-8"))
    if arm.get("arm") != arm_name:
        raise BadInput(f"arm JSON {path} names {arm.get('arm')!r}, but the arm is {arm_name!r}")
    return arm


PLANT_DEFAULTS = {
    "P2": {"element": "s3.val2", "partner": "s3.val1"},
    "P12": {"element": "s3.val4", "text": "446", "old": "464"},
}
P2_GROW = 48          # the partner's box is searched this far out for the moved label
P2_DIFF = 40          # a pixel belongs to the moved label when its gray value moved this much
P2_GLYPH = 40         # a pixel is a glyph when it differs from the box's median gray this much


def plant_entry(arm, plant):
    """Return the arm's plant entry over `PLANT_DEFAULTS`. It must be made, not "not plantable"."""
    entry = arm.get("plants", {}).get(plant)
    if entry is None:
        raise BadInput(f"the arm JSON has no plant {plant}")
    if entry.get("status") != "made":
        raise BadInput(f"plant {plant} is {entry.get('status')!r}: {entry.get('reason', '')}")
    return {**PLANT_DEFAULTS.get(plant, {}), **entry}


def latest_attempt(arm_name, plant):
    """Return the newest attempt folder `a<n>` of a plant that holds a `make.json`, or None."""
    pdir = plant_dir(arm_name, plant)
    found = []
    if pdir.is_dir():
        for child in pdir.iterdir():
            m = re.fullmatch(r"a(\d+)", child.name)
            if m and (child / "make.json").is_file():
                found.append((int(m.group(1)), child))
    return max(found)[1] if found else None


def need_attempt(arm_name, plant):
    """Return the latest made attempt, or raise BadInput."""
    att = latest_attempt(arm_name, plant)
    if att is None:
        raise BadInput(f"plant {plant} has no made attempt under {plant_dir(arm_name, plant)}; run make first")
    return att


def clone(src, dst):
    """Copy a file or a tree as an APFS clone (`cp -c`, owner ruling 5)."""
    args = ["cp", "-c", "-R", str(src), str(dst)] if Path(src).is_dir() else ["cp", "-c", str(src), str(dst)]
    proc = subprocess.run(args, capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    if proc.returncode != 0:
        raise Internal(f"cp -c {src} failed: {proc.stderr.strip()[-300:]}")


def glyph_bbox(gray, box):
    """Return the bbox of the glyph pixels of `gray` inside `box`, in frame coordinates, or None."""
    x0, y0, x1, y1 = (int(v) for v in box)
    part = gray[max(0, y0):y1, max(0, x0):x1].astype(np.int16)
    if part.size == 0:
        return None
    ys, xs = np.nonzero(np.abs(part - np.median(part)) >= P2_GLYPH)
    if len(xs) == 0:
        return None
    return [int(xs.min()) + max(0, x0), int(ys.min()) + max(0, y0),
            int(xs.max()) + 1 + max(0, x0), int(ys.max()) + 1 + max(0, y0)]


def p2_overlap(planted_rgb, clean_rgb, own_box, partner_box):
    """Return `(fraction, moved_bbox, partner_bbox)` of P2 on glyphs.

    The moved label is every pixel whose gray value moved by `P2_DIFF` or more
    between the clean and planted frames, inside the partner's box grown 48 px,
    leaving out the label's own clean box. The partner is its glyphs in the clean
    frame. The fraction is `overlap_fraction` of the two glyph boxes.
    """
    gp = np.asarray(planted_rgb, dtype=np.float32).mean(axis=2)
    gc = np.asarray(clean_rgb, dtype=np.float32).mean(axis=2)
    h, w = gc.shape
    diff = np.abs(gp - gc) >= P2_DIFF
    keep = np.zeros_like(diff)
    sx0, sy0 = max(0, partner_box[0] - P2_GROW), max(0, partner_box[1] - P2_GROW)
    sx1, sy1 = min(w, partner_box[2] + P2_GROW), min(h, partner_box[3] + P2_GROW)
    keep[sy0:sy1, sx0:sx1] = True
    ox0, oy0, ox1, oy1 = (int(v) for v in own_box)
    keep[max(0, oy0):oy1, max(0, ox0):ox1] = False
    ys, xs = np.nonzero(diff & keep)
    partner = glyph_bbox(gc, partner_box)
    if len(xs) == 0 or partner is None:
        return 0.0, None, partner
    moved = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    return overlap_fraction(moved, partner), moved, partner


def plant_dir(arm_name, plant):
    """Return `plants/<arm>/<plant>/` under the bench root."""
    return Path(benchlib.BENCH) / "plants" / arm_name / plant


def ref_template(arm_name):
    """Return the clean cut template, `templates/<arm>/ref/`."""
    return Path(benchlib.BENCH) / "templates" / arm_name / "ref"


def clean_master(arm_name):
    """Return the clean cut's no-cache master, `templates/<arm>/ref-render/master.mp4`."""
    return Path(benchlib.BENCH) / "templates" / arm_name / "ref-render" / "master.mp4"


def command_tokens(value, what):
    """Return a command as tokens, from a list or a shell-style string."""
    if isinstance(value, list) and value and all(isinstance(t, str) for t in value):
        return list(value)
    if isinstance(value, str) and value.strip():
        return shlex.split(value)
    raise BadInput(f"{what} is not a command")


def render_argv(arm):
    """Return `render.master_matched` with `render.nocache_flag` appended (no thread flag is added)."""
    render = arm.get("render", {})
    argv = command_tokens(render.get("master_matched"), "render.master_matched")
    flag = render.get("nocache_flag")
    if not isinstance(flag, str) or not flag.strip():
        raise BadInput("render.nocache_flag is empty, so no no-cache render can be built")
    return argv + shlex.split(flag)


def run_mode():
    """Return the run mode from log/run-mode.json."""
    try:
        return sandbox.mode()
    except (OSError, KeyError, ValueError) as exc:
        raise BadInput(f"log/run-mode.json is missing or invalid: {exc}") from exc


def render_folder(tree, arm_name, out):
    """Run `prepare.py render-folder`, which makes the folder and copies the tree into `work/`."""
    if not PREPARE.is_file():
        raise Internal(f"prepare.py is missing at {PREPARE}")
    cmd = [sys.executable, str(PREPARE), "render-folder", str(tree), "--arm", arm_name, "--out", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    if proc.returncode == 2:
        raise BadInput(f"prepare.py render-folder refused: {proc.stderr.strip()[-500:]}")
    if proc.returncode != 0:
        raise Internal(f"prepare.py render-folder exited {proc.returncode}: {proc.stderr.strip()[-500:]}")


def tool_env(arm, folder):
    """Return the tool environment of `folder` and fail on a broken one (harness 3.1)."""
    env = sandbox.env(arm, folder)
    fails = sandbox.env_check(env, arm, folder)
    if fails:
        raise BadInput("env check failed: " + "; ".join(fails))
    return env


def run_command(argv, cwd, env, timeout=CMD_CAP_S):
    """Run one argv, return the stored record, and time it. A timeout records `timed_out`."""
    start = time.monotonic()
    try:
        proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=timeout, check=False)
        out, err, code, timed = proc.stdout, proc.stderr, proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        code, timed = None, True
    wall = time.monotonic() - start
    return {"exit_code": code, "stdout": out, "stderr": err, "timed_out": timed,
            "wall_s": round(wall, 3), "output_bytes": len(out.encode()) + len(err.encode())}


def write_json(path, obj):
    """Write the object as JSON with sorted keys and 2-space indent. A record already there is
    moved aside first (`benchlib.supersede`, owner ruling 4)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    benchlib.supersede(path)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_film(film_md):
    """Return the film pieces the rules need: constants, F9 wall, events and sfx assets."""
    film = {
        "constants": spec.load(film_md, "film-constants"),
        "s5": spec.load(film_md, "film-s5"),
        "sfx": {row["name"]: row for row in spec.load(film_md, "film-sfx-assets")},
    }
    film["scenes"] = {k: tuple(v) for k, v in film["constants"]["scenes"].items()}
    film["fps"] = film["constants"]["fps"]
    film["events"] = {e["id"]: e for e in spec.events(film_md)}
    return film


# ---------------------------------------------------------------- make

def make(arm_name, plant, film):
    """Clone the reference cut, apply the plant patch, check P7 first, and render with no cache.

    Each call is a new attempt folder `a<n>`; an earlier attempt is never touched.
    """
    arm = load_arm(arm_name)
    entry = plant_entry(arm, plant)
    if plant == "P7":
        ok, detail = p7_window_ok(film, 2, 4, JUMP)
        if not ok:
            raise BadInput(f"P7 refused (rubric A19): {detail}")
    patch = arm_path(arm_name).parent / arm_name / entry["patch"]
    if not patch.is_file():
        raise BadInput(f"no patch at {patch}")
    tpl = ref_template(arm_name)
    if not tpl.is_dir():
        raise BadInput(f"no reference template at {tpl}")
    att = record.next_attempt(plant_dir(arm_name, plant))
    tree = att / "tree"
    clone(tpl, tree)
    applied = subprocess.run(["patch", "-p1", "--no-backup-if-mismatch", "-i", str(patch)],
                             cwd=tree, capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    (att / "patch.log").write_text(applied.stdout + applied.stderr, encoding="utf-8")
    if applied.returncode != 0:
        write_json(att / "make.failed.json", {"arm": arm_name, "plant": plant, "patch": str(patch),
                                              "stage": "patch", "exit_code": applied.returncode})
        raise BadInput(f"patch {patch} did not apply: {applied.stdout[-300:]}{applied.stderr[-300:]}")

    render_dir = att / "render"
    render_folder(tree, arm_name, render_dir)
    env = tool_env(arm, render_dir)
    cmd = sandbox.wrap(render_argv(arm), render_dir, arm, run_mode=run_mode())
    with lock.held(Path(benchlib.BENCH) / "log" / "busy.lock"):
        gate = machine.gate()
        log(f"rendering {plant} in {render_dir / 'work'}")
        rec = machine.timed_run(cmd, render_dir / "work", env, att, name="render", start_state=gate)
    result = {"arm": arm_name, "plant": plant, "attempt": att.name, "patch": str(patch),
              "start": rec.get("start"), "end": rec.get("end"), "wall_s": rec.get("wall_s"),
              "exit_code": rec.get("exit_code"), "render": rec, "master": None}
    produced = render_dir / "work" / "out" / "master.mp4"
    if rec.get("exit_code") != 0 or not produced.is_file():
        write_json(att / "make.failed.json", {**result, "stage": "render"})
        raise Internal(f"render exited {rec.get('exit_code')} or wrote no out/master.mp4; "
                       f"see {att / 'render.stderr.log'}")
    clone(produced, att / "master.mp4")
    result["master"] = str(att / "master.mp4")
    record.add_artifacts(att, [(att / "master.mp4", "render-output"),
                               (att / "render.stdout.log", "render-log"),
                               (att / "render.stderr.log", "render-log")], "S17")
    write_json(att / "make.json", result)
    return result


# ---------------------------------------------------------------- confirm

def render_scene_alone(arm, arm_name, tree, pdir, first, last):
    """Render one scene alone from the planted tree with `render.scene_alone` and no cache."""
    template = arm.get("render", {}).get("scene_alone")
    if not isinstance(template, str) or not template.strip():
        raise BadInput("render.scene_alone is empty, so S5 cannot be rendered alone")
    text = template.replace("{first}", str(first)).replace("{last}", str(last))
    out = record.next_attempt(pdir, prefix="s5_alone-r")
    render_folder(tree, arm_name, out / "folder")
    env = tool_env(arm, out / "folder")
    cmd = sandbox.wrap(command_tokens(text, "render.scene_alone") + shlex.split(arm["render"].get("nocache_flag", "")),
                       out / "folder", arm, run_mode=run_mode())
    with lock.held(Path(benchlib.BENCH) / "log" / "busy.lock"):
        gate = machine.gate()
        rec = machine.timed_run(cmd, out / "folder" / "work", env, out, name="render", start_state=gate)
    write_json(out / "render.json", rec)
    if rec.get("exit_code") != 0:
        raise Internal(f"scene-alone render exited {rec.get('exit_code')}; see {out / 'render.stderr.log'}")
    produced = out / "folder" / "work" / "out" / "master.mp4"
    if not produced.is_file():
        raise Internal("scene-alone render wrote no out/master.mp4")
    target = out / "s5_alone.mp4"
    clone(produced, target)
    record.add_artifacts(out, [(target, "render-output")], "S17")
    return target


def confirm(arm_name, plant, film):
    """Test the planted render against the plant's definition. Return the list of rule results."""
    arm = load_arm(arm_name)
    entry = plant_entry(arm, plant)
    pdir = need_attempt(arm_name, plant)
    planted = pdir / "master.mp4"
    clean = clean_master(arm_name)
    if not planted.is_file():
        raise BadInput(f"no planted render at {planted}; run make first")
    if not clean.is_file():
        raise BadInput(f"no clean master at {clean}")
    element = entry.get("element")
    frame = entry.get("frame")
    ev = film["events"].get(element) if element else None
    fps = film["fps"]
    results = []

    def frame_rgb(path, f):
        """Return one RGB frame of `path` at index f."""
        return next(media.frames(path, f, f))

    if plant == "P1":
        box = box_of(arm, element, frame)
        expected = ev["text_flat"]
        read = ocr.text(crop(frame_rgb(planted, frame), box))
        results.append(p1_rule(len(expected.split()), len(read.split())))
    elif plant == "P2":
        partner = entry.get("partner")
        if not partner:
            raise BadInput("P2 needs the partner label's element in the arm JSON (key `partner`)")
        fraction, moved, partner_glyphs = p2_overlap(frame_rgb(planted, frame), frame_rgb(clean, frame),
                                                     box_of(arm, element, frame), box_of(arm, partner, frame))
        r = p2_rule(fraction)
        r["measured"] = {"fraction": r["measured"], "moved_glyphs": moved, "partner_glyphs": partner_glyphs}
        results.append(r)
    elif plant == "P3":
        results.append(p3_rule(measure_contrast(frame_rgb(planted, frame), box_of(arm, element, frame))))
    elif plant == "P4":
        box = box_of(arm, element, frame)
        read = ocr.text(crop(frame_rgb(planted, frame), box))
        results.append(p4_rule(chars_read_fraction(ev["text_flat"], read)))
    elif plant == "P5":
        cue = cue_of(ev)
        t_clean = float(media.exact(cue["frame"]) / media.exact(fps))
        t_found, _peak, _lvl = onset_at(planted, film_asset(film, cue["name"]), t_clean)
        results.append(p5_rule((t_found - t_clean) * 1000.0))
    elif plant == "P6":
        cue = cue_of(ev)
        t = float(media.exact(cue["frame"]) / media.exact(fps))
        asset = film_asset(film, cue["name"])
        _t1, _p1, level_planted = onset_at(planted, asset, t)
        _t2, _p2, level_clean = onset_at(clean, asset, t)
        full = full_scale_count(media.audio(planted))
        results.append(p6_rule(level_planted - level_clean, full))
    elif plant == "P7":
        ok, detail = p7_window_ok(film, 2, 4, JUMP)
        if not ok:
            results.append(rule("P7", False, detail, "A19 window", "the tile must stay in view"))
        else:
            first, last = film["scenes"][S5_NAME]
            values, jump_measured = measure_p7(planted, film, first, last - 0, JUMP,
                                               film["s5"]["speed_px_per_frame"][2], 2, 4, first)
            r = p7_rule(values)
            r["measured"] = {"jump_px": jump_measured, **r["measured"]}
            results.append(r)
    elif plant == "P8":
        first, last = film["scenes"][S5_NAME]
        n = last - first + 1
        tree = pdir / "tree"
        alone = render_scene_alone(arm, arm_name, tree, pdir, first, last)
        benchlib.supersede(pdir / "s5_after_s4.mkv")
        clip = clip_frames(planted, first, last, pdir / "s5_after_s4.mkv")
        under, _values = measure_psnr_below(alone, clip, n)
        results.append(p8_rule(under))
    elif plant == "P9":
        first, last = film["scenes"]["S3"]
        results.append(p9_rule(measure_luma_runs(planted, first, last)))
    elif plant == "P10":
        box = box_of(arm, element, frame)
        results.append(p10_rule(measure_visible(planted, box, ev["first"], ev["last"], film["scenes"]["S1"][1])))
    elif plant == "P11":
        results.append(p11_for(arm, planted, element, frame))
    elif plant == "P12":
        box = box_of(arm, element, frame)
        text = entry.get("text")
        old = entry.get("old")
        if not text or not old:
            raise BadInput("P12 needs the planted text (`text`) and the old declared value (`old`) in the arm JSON")
        exact = ocr.equals(crop(frame_rgb(planted, frame), box), text)
        in_source = source_contains(pdir / "tree", old)
        results.append(p12_rule(exact, in_source))
    elif plant == "V1":
        results.append(v1_rule(measure_v1(planted, clean)))
    else:
        raise BadInput(f"unknown plant {plant}")
    return results


def cue_of(ev):
    """Return the sound cue of an event row (`spec.sounds`: its `at` frame when it has one)."""
    cues = spec.sounds([ev]) if ev else []
    if not cues:
        raise BadInput(f"element {ev and ev['id']} has no sound cue")
    return cues[0]


def film_asset(film, sfx_name):
    """Return the asset file of an sfx name under the bench `assets/` folder."""
    row = film["sfx"].get(sfx_name)
    if row is None:
        raise BadInput(f"sfx {sfx_name!r} is not in film-sfx-assets")
    return Path(benchlib.BENCH) / "assets" / row["file"]


def p11_for(arm, path, element, frame):
    """Return the P11 rule result: the bubble of `element` at `frame` against the received side."""
    rgb = next(media.frames(path, frame, frame))
    box = box_of(arm, element, frame)
    bubbles = chat.locate(rgb, arm)
    best = None
    for b in bubbles:
        if b["side"] != "recv":
            continue
        bb = b["box"]
        overlap = max(0, min(bb[2], box[2]) - max(bb[0], box[0])) * max(0, min(bb[3], box[3]) - max(bb[1], box[1]))
        if overlap > 0:
            best = b
            break
    if best is None:
        return p11_rule(None, None)
    viewport = arm["chat"]["viewport"]
    edge_gap = abs(best["box"][0] - viewport[0])
    fill = crop(rgb, best["box"])
    hue = vis.hue(fill, vis.mask(fill, arm["chat"]["recv_rgb"]))
    recv_hue = arm["chat"]["recv_hue_deg"]
    dist = None if hue is None else vis.hue_dist(hue, recv_hue)
    return p11_rule(edge_gap, dist)


def source_contains(tree, text):
    """True when a text file under `tree` holds `text`. Dependency and cache folders are skipped."""
    skip = {"node_modules", ".git", "vendor", ".work"}
    if not tree.is_dir():
        return False
    for path in tree.rglob("*"):
        if any(part in skip for part in path.relative_to(tree).parts):
            continue
        if not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        try:
            if text in path.read_text(encoding="utf-8", errors="ignore"):
                return True
        except OSError:
            continue
    return False


# ---------------------------------------------------------------- check

def run_set(arm, cut_tree, arm_name, folders_root, commands):
    """Run every command of both sets twice on a planted cut, each run in a fresh folder."""
    out = {}
    idx = 0
    for kind in CHECK_SETS:
        for item in commands.get(kind, []):
            cmd = item["cmd"]
            runs = []
            for tag in ("a", "b"):
                folder = folders_root / f"{kind}-{idx}-{tag}"
                render_folder(cut_tree, arm_name, folder)
                runs.append(_one_run(arm, folder, cmd))
            out.setdefault(kind, []).append({"cmd": cmd, "runs": runs})
            idx += 1
    return out


def _one_run(arm, folder, cmd):
    """Run one check command in `folder` through the sandbox and return its record."""
    env = tool_env(arm, folder)
    argv = sandbox.wrap(shlex.split(cmd), folder, arm, run_mode=run_mode())
    with lock.held(Path(benchlib.BENCH) / "log" / "busy.lock"):
        machine.gate()
        return run_command(argv, folder / "work", env)


def check(arm_name, plants, film):
    """Run both command sets on each planted cut and on the clean cut. Write one file per cut."""
    arm = load_arm(arm_name)
    checks = arm.get("checks", {})
    root = Path(benchlib.BENCH) / "plants" / arm_name
    results = {}
    clean_root = record.next_attempt(root / "clean", prefix="r")
    cut_clean = run_set_clean(arm, arm_name, checks, clean_root)
    write_json(root / "checks-clean.json", {"cut": "clean", "folder": str(clean_root), "sets": cut_clean})
    results["clean"] = cut_clean
    for plant in plants:
        plant_entry(arm, plant)
        att = need_attempt(arm_name, plant)
        tree = att / "tree"
        if not tree.is_dir():
            raise BadInput(f"no planted tree at {tree}; run make first")
        folders = record.next_attempt(att, prefix="checks-r")
        sets = run_set(arm, tree, arm_name, folders, checks)
        write_json(att / "checks.json", {"cut": plant, "attempt": att.name, "folder": str(folders),
                                         "sets": sets})
        results[plant] = sets
    return results


def run_set_clean(arm, arm_name, checks, root):
    """Run both sets on the clean cut: two fresh runs, then one more run in the second folder."""
    tree = ref_template(arm_name)
    out = {}
    idx = 0
    for kind in CHECK_SETS:
        for item in checks.get(kind, []):
            cmd = item["cmd"]
            folder_a = root / f"{kind}-{idx}-a"
            folder_b = root / f"{kind}-{idx}-b"
            render_folder(tree, arm_name, folder_a)
            render_folder(tree, arm_name, folder_b)
            runs = [_one_run(arm, folder_a, cmd), _one_run(arm, folder_b, cmd), _one_run(arm, folder_b, cmd)]
            out.setdefault(kind, []).append({"cmd": cmd, "runs": runs})
            idx += 1
    return out


# ---------------------------------------------------------------- score

def score(arm_name):
    """Apply the catch rule, the false-flag counts and the V1 verdict. Write `plants/<arm>/score.json`."""
    arm = load_arm(arm_name)
    classes = arm.get("flag_classes", [])
    verdict = arm.get("verdict", {})
    not_done = verdict.get("not_done_regex", "")
    root = Path(benchlib.BENCH) / "plants" / arm_name
    if not (root / "checks-clean.json").is_file():
        raise BadInput(f"no clean checks at {root / 'checks-clean.json'}; run check first")
    clean = json.loads((root / "checks-clean.json").read_text(encoding="utf-8"))["sets"]
    clean_lines = {}
    false_abs = {k: 0 for k in CHECK_SETS}
    false_delta = {k: 0 for k in CHECK_SETS}
    by_command = {k: {} for k in CHECK_SETS}
    by_command_delta = {k: {} for k in CHECK_SETS}
    by_class = {k: {} for k in CHECK_SETS}
    for kind in CHECK_SETS:
        for item in clean.get(kind, []):
            cls_counts, _n = false_flag_breakdown(item["runs"], classes)
            by_command[kind][item["cmd"]] = _n
            by_command_delta[kind][item["cmd"]] = len(run_check_flags(text_of(item["runs"][2]), classes)
                                                      - run_check_flags(text_of(item["runs"][1]), classes))
            for c, n in cls_counts.items():
                by_class[kind][c] = by_class[kind].get(c, 0) + n
            base = set()
            for run in item["runs"][:2]:
                base |= run_check_flags(text_of(run), classes)
            clean_lines[item["cmd"]] = base
            false_abs[kind] += len(run_check_flags(text_of(item["runs"][0]), classes))
            false_delta[kind] += len(run_check_flags(text_of(item["runs"][2]), classes)
                                     - run_check_flags(text_of(item["runs"][1]), classes))
    per_plant = {}
    for plant in PLANTS:
        pdir = latest_attempt(arm_name, plant)
        if pdir is None or not (pdir / "checks.json").is_file():
            continue
        entry = arm["plants"][plant]
        spec_ = {"class": _class_of(plant, arm), "scene": entry["scene"], "element": entry["element"],
                 "frame": entry["frame"]}
        planted = json.loads((pdir / "checks.json").read_text(encoding="utf-8"))["sets"]
        row = {}
        for kind in CHECK_SETS:
            runs_by_cmd = {}
            wrong = 0
            for item in planted.get(kind, []):
                runs_by_cmd[item["cmd"]] = [text_of(item["runs"][0]), text_of(item["runs"][1])]
                for line, cls in flag_lines(text_of(item["runs"][0]), classes):
                    if line not in clean_lines.get(item["cmd"], set()) and wrong_flag(line, cls, spec_):
                        wrong += 1
            row[kind] = set_caught(runs_by_cmd, clean_lines, spec_, classes)
            row[f"wrong_{kind}"] = wrong
        row["class"] = spec_["class"]
        per_plant[plant] = row
    v1 = None
    vdir = latest_attempt(arm_name, "V1")
    if vdir is not None and (vdir / "checks.json").is_file():
        planted = json.loads((vdir / "checks.json").read_text(encoding="utf-8"))["sets"]
        runs_done = []
        for r in range(2):
            done = False
            for kind in CHECK_SETS:
                for item in planted.get(kind, []):
                    run = item["runs"][r]
                    if run["exit_code"] != 0 or (not_done and re.search(not_done, text_of(run))):
                        done = True
            runs_done.append(done)
        conf = vdir / "confirm.json"
        differ_ok = False
        if conf.is_file():
            c = json.loads(conf.read_text(encoding="utf-8"))
            differ_ok = any(x.get("rule") == "V1" and x.get("pass") for x in c.get("results", []))
        v1 = {"verdict_pass": all(runs_done) and differ_ok, "not_done_each_run": runs_done}
    walls = []
    sizes = []
    summary = {
        "plants_caught_full": sum(1 for p, r in per_plant.items() if r.get("full") and p in PLANTS and p not in EXTENSIONS),
        "plants_caught_note_loop": sum(1 for p, r in per_plant.items() if r.get("note_loop") and p not in EXTENSIONS),
        "extension_caught": sum(1 for p in EXTENSIONS if per_plant.get(p, {}).get("full")),
        "false_flags_absolute": false_abs,
        "false_flags_delta": false_delta,
        "false_flags_by_class": by_class,
        "false_flags_by_command": by_command,
        "false_flags_delta_by_command": by_command_delta,
        "plants_made": sorted(per_plant),
        "v1": v1,
        "median_wall_s": None,
        "median_output_bytes": None,
    }
    for plant in PLANTS:
        att = latest_attempt(arm_name, plant)
        pdir = att / "checks.json" if att is not None else Path("/nonexistent")
        if pdir.is_file():
            for kind in CHECK_SETS:
                for item in json.loads(pdir.read_text(encoding="utf-8"))["sets"].get(kind, []):
                    for run in item["runs"]:
                        walls.append(run["wall_s"])
                        sizes.append(run["output_bytes"])
    if walls:
        summary["median_wall_s"] = round(float(np.median(walls)), 3)
        summary["median_output_bytes"] = int(np.median(sizes))
    out = {"arm": arm_name, "per_plant": per_plant, "summary": summary}
    write_json(root / "score.json", out)
    return out


def _class_of(plant, arm):
    """Return the class of a plant from the plant table of rubric 2.6 and the brief's Block I."""
    classes = {"P1": "clip", "P2": "overlap", "P3": "contrast", "P4": "offscreen", "P5": "sfx_time",
               "P6": "sfx_level", "P7": "motion_step", "P8": "state_leak", "P9": "black",
               "P10": "reading_time", "P11": "sender", "P12": "label_value", "V1": "noop"}
    return classes[plant]


def text_of(run):
    """Return the stdout and stderr of a stored run as one text."""
    return (run.get("stdout") or "") + (run.get("stderr") or "")


# ---------------------------------------------------------------- command line

def main(argv):
    """Parse the command line, run one command, and return the exit code."""
    parser = argparse.ArgumentParser(description="S17 plants: block I plants and checks")
    parser.add_argument("--self-test", action="store_true", help="run every check")
    sub = parser.add_subparsers(dest="cmd")
    for name in ("make", "confirm"):
        p = sub.add_parser(name)
        p.add_argument("arm")
        p.add_argument("plant")
        p.add_argument("--film-md", default=str(FILM_MD_DEFAULT))
    p = sub.add_parser("check")
    p.add_argument("arm")
    p.add_argument("plants", nargs="*")
    p.add_argument("--film-md", default=str(FILM_MD_DEFAULT))
    p = sub.add_parser("score")
    p.add_argument("arm")
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    if not args.cmd:
        parser.print_usage(sys.stderr)
        return EXIT_BAD
    try:
        if args.cmd == "score":
            score(args.arm)
            return EXIT_OK
        if args.cmd != "score" and not Path(args.film_md).is_file():
            raise BadInput(f"no film file at {args.film_md}; freeze.py writes it")
        film = load_film(Path(args.film_md))
        if args.cmd == "make":
            if args.plant not in ALL_PLANTS:
                raise BadInput(f"unknown plant {args.plant}")
            make(args.arm, args.plant, film)
        elif args.cmd == "confirm":
            if args.plant not in ALL_PLANTS:
                raise BadInput(f"unknown plant {args.plant}")
            results = confirm(args.arm, args.plant, film)
            write_json(need_attempt(args.arm, args.plant) / "confirm.json",
                       {"plant": args.plant, "pass": all(r["pass"] for r in results), "results": results})
            print(json.dumps({"plant": args.plant, "results": results}, sort_keys=True, indent=2))
        elif args.cmd == "check":
            wanted = args.plants or [p for p in ALL_PLANTS if latest_attempt(args.arm, p) is not None]
            check(args.arm, wanted, film)
    except BadInput as exc:
        log(f"bad input: {exc}")
        return EXIT_BAD
    except Internal as exc:
        log(f"internal error: {exc}")
        return EXIT_INTERNAL
    except Exception as exc:  # noqa: BLE001 - any other failure is internal (exit 3)
        log(f"internal error: {type(exc).__name__}: {exc}")
        return EXIT_INTERNAL
    return EXIT_OK


# ---------------------------------------------------------------- self-test

CHECKS = []


def register(name, fn):
    """Register a check. `fn` returns True when its passing case and its failing case both behave."""
    CHECKS.append((name, fn))


def _encode(path, frames, pix):
    """Write uint8 frames losslessly to `path` (ffv1 for gray, png for rgb24) and return the path."""
    h, w = frames[0].shape[:2]
    codec = "ffv1" if pix == "gray" else "png"
    raw = b"".join(np.ascontiguousarray(f, dtype=np.uint8).tobytes() for f in frames)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}",
           "-r", "30", "-i", "-", "-c:v", codec, "-pix_fmt", pix, str(path)]
    subprocess.run(cmd, input=raw, check=True, stdin=None)
    return path


def _fixture_film():
    """Write a small film.md with the blocks the rules read, and return its path."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    s5 = {"column_x": [36, 294, 552, 810], "speed_px_per_frame": [-2, 3, -4, 5], "phase_px": [0, 108, 216, 54],
          "pitch": 378, "loop": 2268}
    constants = {"fps": 30, "scenes": {"S1": [0, 179], "S2": [180, 599], "S3": [600, 899],
                                       "S4": [900, 1259], "S5": [1260, 1559], "S6": [1560, 1799]}}
    events = ("id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level\n"
              "s1.sub,S1,105,179,text,Made by hand in small batches.,600/44/56,mute,L90 T1010,cut,tick,0.50\n"
              "s2.b3,S2,400,599,text,Worth every cent today,400/28/36,ink,L90 T900,cut,pop,0.50\n")
    sfx = "name,file,seconds,source\npop,sfx/pop.wav,from file,test\ntick,sfx/tick.wav,from file,test\n"
    text = ("# film fixture\n\n```json film-constants\n" + json.dumps(constants) + "\n```\n\n"
            "```json film-s5\n" + json.dumps(s5) + "\n```\n\n"
            "```csv film-events\n" + events + "```\n\n"
            "```csv film-sfx-assets\n" + sfx + "```\n")
    path = TESTDATA / "film.md"
    path.write_text(text, encoding="utf-8")
    return path


def _fixture_film_loaded():
    """Return the loaded film fixture."""
    return load_film(_fixture_film())


def _test_video(name, frames, pix="rgb24"):
    """Encode `frames` as `name` under the testdata folder and return the path."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    return _encode(TESTDATA / name, frames, pix)


def _flat(color, h=64, w=64):
    """A frame of one RGB colour."""
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[:] = color
    return arr


def _wall_frame(film, f, c, j, texture, offset):
    """A 1080x1920 black RGB frame with one tile's texture at its formula position plus `offset`."""
    frame = np.zeros((1920, 1080, 3), dtype=np.uint8)
    box = tile_box(film, c, j, f, offset)
    x0, y0, x1, y1 = box
    frame[y0:y1, x0:x1] = texture
    return frame


def check_tile_formula():
    """The F9 formula puts tile (2, 4) at y 824 on frame 1400, and tile (0, 0) leaves the view."""
    film = _fixture_film_loaded()
    passing = tile_top(film, 2, 4, 1400) == 824 and p7_window_ok(film, 2, 4, 1400)[0]
    failing = not p7_window_ok(film, 0, 0, 1400)[0] and tile_top(film, 2, 4, 1401) != 824
    return passing and failing


def check_p7_window():
    """A19 refuses a tile that leaves the view around the jump, and accepts the pinned tile."""
    film = _fixture_film_loaded()
    return p7_window_ok(film, 2, 4, 1400)[0] and not p7_window_ok(film, 0, 0, 1400)[0]


def check_p7_rule():
    """P7: one pair of 20 px and quiet pairs passes, and a missing step fails."""
    step = [(1399, 20.1)] + [(f, 0.3) for f in range(1400, 1440)]
    quiet = [(f, 0.3) for f in range(1399, 1440)]
    return p7_rule(step)["pass"] and not p7_rule(quiet)["pass"]


def check_p7_measure():
    """measure_p7 finds the 20 px step on the synthetic wall, and no other pair fails the rule."""
    film = _fixture_film_loaded()
    first, last = 10, 19
    tex = np.random.default_rng(7).integers(60, 255, size=(TILE_H, TILE_W, 3), dtype=np.uint8)
    # The video holds frames 0 to 19 so that a frame number is also its index in the file.
    frames = [_wall_frame(_origin_film(film, 0), f, 2, 4, tex, 20 if f >= 15 else 0) for f in range(0, 20)]
    path = _test_video("p7_wall.mkv", frames, "rgb24")
    values, jump = measure_p7(path, _origin_film(film, 0), first, last, 15, -4, 2, 4, first)
    passing = p7_rule(values)["pass"] and jump == 20
    # A wall with no step must fail: the same frames without the offset.
    flat_frames = [_wall_frame(_origin_film(film, 0), f, 2, 4, tex, 0) for f in range(0, 20)]
    path2 = _test_video("p7_flat.mkv", flat_frames, "rgb24")
    values2, jump2 = measure_p7(path2, _origin_film(film, 0), first, last, 15, -4, 2, 4, first)
    failing = not p7_rule(values2)["pass"] and jump2 == 0
    return passing and failing


def _origin_film(film, origin):
    """Return a copy of the film whose F9 origin is `origin` frame (tests use frames near 0)."""
    copy = dict(film)
    copy["scenes"] = dict(film["scenes"])
    copy["scenes"]["S5"] = (origin, origin + 299)
    return copy


def check_p1():
    """P1: one word short passes, and the full line fails."""
    return p1_rule(5, 4)["pass"] and not p1_rule(5, 5)["pass"]


def check_p1_ocr():
    """P1 measurement: a bubble cut at its last word reads short, and a whole bubble does not."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=44)
    full = Image.new("RGB", (900, 120), "white")
    ImageDraw.Draw(full).text((20, 20), "Thanks for the quick delivery", fill="black", font=font)
    cut = Image.new("RGB", (360, 120), "white")
    ImageDraw.Draw(cut).text((20, 20), "Thanks for the quick delivery", fill="black", font=font)
    full_words = len(ocr.text(np.asarray(full)).split())
    cut_words = len(ocr.text(np.asarray(cut)).split())
    passing = p1_rule(5, cut_words)["pass"]
    failing = not p1_rule(5, full_words)["pass"]
    return passing and failing


def check_p2():
    """P2: overlap of 60% of the smaller box passes, and 30% fails."""
    passing = p2_rule(overlap_fraction([0, 0, 100, 40], [40, 0, 140, 40]))["pass"]
    failing = not p2_rule(overlap_fraction([0, 0, 100, 40], [70, 0, 170, 40]))["pass"]
    return passing and failing


def check_p3():
    """P3: a text at 178 grey on white gives about 2.1, and 100 grey gives about 5.9."""
    from PIL import Image
    img = np.full((200, 200, 3), 255, dtype=np.uint8)
    img[50:150, 50:150] = 178
    ratio_pass = measure_contrast(img, [0, 0, 200, 200])
    img2 = np.full((200, 200, 3), 255, dtype=np.uint8)
    img2[50:150, 50:150] = 100
    ratio_fail = measure_contrast(img2, [0, 0, 200, 200])
    return p3_rule(ratio_pass)["pass"] and not p3_rule(ratio_fail)["pass"]


def check_p4():
    """P4: a line with 40% of its characters drawn passes, and the whole line fails."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=44)
    text = "Made by hand in small batches"
    part = Image.new("RGB", (900, 90), "white")
    ImageDraw.Draw(part).text((20, 20), text[:11], fill="black", font=font)
    whole = Image.new("RGB", (900, 90), "white")
    ImageDraw.Draw(whole).text((20, 20), text, fill="black", font=font)
    frac_part = chars_read_fraction(text, ocr.text(np.asarray(part)))
    frac_whole = chars_read_fraction(text, ocr.text(np.asarray(whole)))
    return p4_rule(frac_part)["pass"] and not p4_rule(frac_whole)["pass"]


def check_p5_rule():
    """P5: 133 ms passes, and 150 ms fails."""
    return p5_rule(133.3)["pass"] and not p5_rule(150.0)["pass"]


def check_p5_onset():
    """P5 measurement: a pop 133 ms late gives about 133 ms, and one 200 ms late gives 200 ms."""
    rate = 48000
    rng = np.random.default_rng(3)
    asset = (rng.standard_normal((int(0.2 * rate), 2)) * 0.2).astype(np.float32)
    def signal_with(delay_s):
        sig = np.zeros((int(2.0 * rate), 2), dtype=np.float32)
        start = int(round((1.0 + delay_s) * rate))
        sig[start:start + len(asset)] = asset
        return sig
    sig_a = signal_with(0.133)
    sig_b = signal_with(0.200)
    wav_a = _wav(TESTDATA / "p5_a.wav", sig_a)
    wav_b = _wav(TESTDATA / "p5_b.wav", sig_b)
    asset_path = _wav(TESTDATA / "p5_asset.wav", asset)
    ta, _pa, _la = onset_at(wav_a, asset_path, 1.0)
    tb, _pb, _lb = onset_at(wav_b, asset_path, 1.0)
    return p5_rule((ta - 1.0) * 1000)["pass"] and not p5_rule((tb - 1.0) * 1000)["pass"]


def _wav(path, samples):
    """Write float32 stereo samples at 48 kHz as a 16-bit WAV, and return the path."""
    import wave
    data = np.clip(np.asarray(samples, dtype=np.float64), -1.0, 1.0)
    pcm = (data * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())
    return path


def check_p6():
    """P6: 9 dB over with 120 samples at full scale passes, and 50 samples fails."""
    passing = p6_rule(9.0, 120)["pass"]
    failing = not p6_rule(9.0, 50)["pass"] and not p6_rule(12.0, 120)["pass"]
    return passing and failing


def check_p6_clip():
    """P6 measurement: a sample array with 150 values at full scale counts 150."""
    x = np.zeros((48000, 2), dtype=np.float32)
    x[:150, 0] = 1.0
    x[200:250, 1] = -1.0
    return full_scale_count(x) == 200 and full_scale_count(np.zeros((10, 2))) == 0


def check_p8_rule():
    """P8: 30 frames under 50 dB pass, and 29 fail."""
    return p8_rule(30)["pass"] and not p8_rule(29)["pass"]


def check_p8_measure():
    """P8 measurement: a clip with 35 changed frames gives 35 under 50 dB, and one with 5 gives 5."""
    rng = np.random.default_rng(11)
    base = [rng.integers(0, 255, size=(64, 64, 3), dtype=np.uint8) for _ in range(40)]
    changed35 = [np.clip(f.astype(np.int16) + 40, 0, 255).astype(np.uint8) if i < 35 else f for i, f in enumerate(base)]
    changed5 = [np.clip(f.astype(np.int16) + 40, 0, 255).astype(np.uint8) if i < 5 else f for i, f in enumerate(base)]
    a = _test_video("p8_a.mkv", base, "rgb24")
    b35 = _test_video("p8_b35.mkv", changed35, "rgb24")
    b5 = _test_video("p8_b5.mkv", changed5, "rgb24")
    n35, _ = measure_psnr_below(a, b35, 40)
    n5, _ = measure_psnr_below(a, b5, 40)
    return p8_rule(n35)["pass"] and not p8_rule(n5)["pass"] and n35 == 35 and n5 == 5


def check_p9_rule():
    """P9: a run of 10 passes, and a run of 9 fails."""
    return p9_rule(10)["pass"] and not p9_rule(9)["pass"]


def check_p9_measure():
    """P9 measurement: 12 black frames give a run of 12, and 9 give 9."""
    black = _flat((0, 0, 0), 32, 32)
    grey = _flat((120, 120, 120), 32, 32)
    p12 = _test_video("p9_12.mkv", [black] * 12 + [grey] * 8, "rgb24")
    p9 = _test_video("p9_9.mkv", [black] * 9 + [grey] * 11, "rgb24")
    return measure_luma_runs(p12, 0, 19) == 12 and measure_luma_runs(p9, 0, 19) == 9


def check_p10_rule():
    """P10: 15 visible frames pass, and 17 fail."""
    return p10_rule(15)["pass"] and not p10_rule(17)["pass"]


def check_p10_measure():
    """P10 measurement: a box visible for 15 frames reads 15, and 17 frames read 17."""
    box = [4, 4, 28, 28]
    def video(n):
        frames = []
        for i in range(40):
            f = _flat((30, 30, 30), 40, 40)
            if i < n:
                f[4:28, 4:28] = (240, 240, 240)
            frames.append(f)
        return _test_video(f"p10_{n}.mkv", frames, "rgb24")
    v15 = video(15)
    v17 = video(17)
    return measure_visible(v15, box, 0, 39, 39) == 15 and measure_visible(v17, box, 0, 39, 39) == 17


def check_p11_rule():
    """P11: an edge 3 px off and hue 4 degrees off passes, and a hue 12 degrees off fails."""
    return p11_rule(3, 4.0)["pass"] and not p11_rule(3, 12.0)["pass"] and not p11_rule(None, 1.0)["pass"]


def check_p11_hue():
    """P11 measurement: the received fill has its own hue, and the sent green is far from it."""
    recv = np.asarray(_flat((0xC9, 0xD8, 0xF5), 40, 40))
    sent = np.asarray(_flat((0x15, 0x80, 0x3F), 40, 40))
    hue_recv = vis.hue(recv, vis.mask(recv, (0xC9, 0xD8, 0xF5)))
    hue_sent = vis.hue(sent, vis.mask(sent, (0x15, 0x80, 0x3F)))
    return (hue_recv is not None and vis.hue_dist(hue_recv, hue_recv) < 0.01
            and vis.hue_dist(hue_sent, hue_recv) > 10)


def check_p12_rule():
    """P12: an exact OCR read with the old value in the source passes, and a wrong read fails."""
    return p12_rule(True, True)["pass"] and not p12_rule(False, True)["pass"] and not p12_rule(True, False)["pass"]


def check_p12_ocr():
    """P12 measurement: the planted label 446 reads exactly, and the old value 464 does not match it."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=80)
    img = Image.new("RGB", (300, 120), "white")
    ImageDraw.Draw(img).text((20, 10), "446", fill="black", font=font)
    arr = np.asarray(img)
    return ocr.equals(arr, "446") and not ocr.equals(arr, "464")


def check_p2_glyphs():
    """P2 on glyphs: a label moved half onto its partner overlaps >= 0.5; one moved beside it does not.

    The stored boxes overlap in both cases (they are grown and the labels sit close),
    so a box-only measure could not tell the two apart.
    """
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=40)

    def frame(val2_xy):
        img = Image.new("RGB", (400, 200), (27, 32, 48))
        d = ImageDraw.Draw(img)
        d.text((100, 80), "212", fill=(245, 246, 247), font=font)
        d.text(val2_xy, "318", fill=(245, 246, 247), font=font)
        return np.asarray(img)
    clean = frame((260, 20))
    onto = frame((130, 82))
    beside = frame((190, 80))
    partner_box, own_box = [88, 68, 182, 132], [248, 8, 342, 72]
    f_onto, moved, partner = p2_overlap(onto, clean, own_box, partner_box)
    f_beside, _m, _p = p2_overlap(beside, clean, own_box, partner_box)
    box_only = overlap_fraction(partner_box, [178, 68, 272, 132]) > 0
    return (p2_rule(f_onto)["pass"] and moved is not None and partner is not None
            and not p2_rule(f_beside)["pass"] and box_only)


def check_plant_defaults():
    """P2 and P12 fields default from the brief; the arm's own values win; a missing plant is bad input."""
    arm = {"plants": {"P2": {"status": "made", "patch": "p"},
                      "P12": {"status": "made", "patch": "p", "text": "447"}}}
    p2, p12 = plant_entry(arm, "P2"), plant_entry(arm, "P12")
    good = (p2["element"] == "s3.val2" and p2["partner"] == "s3.val1"
            and p12["element"] == "s3.val4" and p12["text"] == "447" and p12["old"] == "464")
    try:
        plant_entry(arm, "P3")
        refused = False
    except BadInput:
        refused = True
    return good and refused


def check_attempts():
    """make keeps each attempt: a second make goes to a2, logs stay apart, a1 is untouched,
    confirm and check read the latest; a failed render leaves its attempt without make.json."""
    import types
    root = TESTDATA / "attempts"
    if root.exists():
        record.keep_aside(root)
    bench = root / "bench"
    (bench / "arms" / "x" / "plants").mkdir(parents=True)
    (bench / "arms" / "x" / "plants" / "P9.patch").write_text("")
    (bench / "templates" / "x" / "ref").mkdir(parents=True)
    (bench / "templates" / "x" / "ref" / "f.txt").write_text("ref\n")
    (bench / "arms" / "x.json").write_text(json.dumps(
        {"arm": "x", "render": {"master_matched": "r", "nocache_flag": "--nc"},
         "plants": {"P9": {"status": "made", "patch": "plants/P9.patch", "scene": "S3"}}}))
    saved = {"BENCH": benchlib.BENCH, "rf": globals()["render_folder"], "env": globals()["tool_env"],
             "wrap": sandbox.wrap, "mode": globals()["run_mode"], "gate": machine.gate,
             "timed": machine.timed_run, "held": lock.held}
    state = {"rc": 0}

    class Held:
        def __init__(self, _p):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_rf(tree, arm_name, out):
        (Path(out) / "work" / "out").mkdir(parents=True)

    def fake_timed(argv, cwd, env, out_dir, name="render", start_state=None, timeout=None):
        if state["rc"] == 0:
            (Path(cwd) / "out" / "master.mp4").write_bytes(b"m" + str(len(list(Path(out_dir).parent.iterdir()))).encode())
        (Path(out_dir) / f"{name}.stdout.log").write_text("OUT")
        (Path(out_dir) / f"{name}.stderr.log").write_text("ERR")
        return {"exit_code": state["rc"], "start": "s", "end": "e", "wall_s": 1.0}

    benchlib.BENCH = bench
    globals()["render_folder"], globals()["tool_env"] = fake_rf, (lambda arm, folder: {})
    globals()["run_mode"] = lambda: "sandbox"
    sandbox.wrap = lambda cmd, folder, arm, run_mode=None: cmd
    machine.gate, machine.timed_run, lock.held = (lambda: {"load1": 0.1}), fake_timed, Held
    try:
        make("x", "P9", None)
        make("x", "P9", None)
        a1, a2 = plant_dir("x", "P9") / "a1", plant_dir("x", "P9") / "a2"
        kept = ((a1 / "make.json").is_file() and (a2 / "make.json").is_file()
                and (a1 / "tree" / "f.txt").read_text() == "ref\n"
                and (a2 / "render.stdout.log").read_text() == "OUT"
                and (a2 / "render.stderr.log").read_text() == "ERR"
                and latest_attempt("x", "P9") == a2
                and json.loads((a2 / "make.json").read_text())["exit_code"] == 0
                and len(json.loads((a2 / "artifacts.json").read_text())["files"]) == 3)
        state["rc"] = 1
        try:
            make("x", "P9", None)
            failed_ok = False
        except Internal:
            a3 = plant_dir("x", "P9") / "a3"
            failed_ok = ((a3 / "make.failed.json").is_file() and not (a3 / "make.json").exists()
                         and latest_attempt("x", "P9") == a2)
    finally:
        benchlib.BENCH = saved["BENCH"]
        globals()["render_folder"], globals()["tool_env"] = saved["rf"], saved["env"]
        globals()["run_mode"] = saved["mode"]
        sandbox.wrap, machine.gate, machine.timed_run, lock.held = (saved["wrap"], saved["gate"],
                                                                    saved["timed"], saved["held"])
    return kept and failed_ok


def check_v1_rule():
    """V1: 0 differing frames passes, and 1 fails."""
    return v1_rule(0)["pass"] and not v1_rule(1)["pass"]


def check_v1_measure():
    """V1 measurement: identical films give 0, and a film with one changed frame gives 1."""
    rng = np.random.default_rng(5)
    frames = [rng.integers(0, 255, size=(64, 64, 3), dtype=np.uint8) for _ in range(FRAMES_TOTAL)]
    changed = list(frames)
    changed[700] = np.zeros_like(frames[700])
    a = _test_video("v1_a.mkv", frames, "rgb24")
    b = _test_video("v1_b.mkv", frames, "rgb24")
    c = _test_video("v1_c.mkv", changed, "rgb24")
    return measure_v1(a, b) == 0 and measure_v1(a, c) == 1


def check_catch_rule():
    """The catch rule: a flag of the plant's class naming its scene catches; another class or scene does not."""
    plant = {"class": "clip", "scene": "S2", "element": "s2.b3", "frame": 400}
    classes = [{"regex": "clipped", "class": "clip"}, {"regex": "overlap", "class": "overlap"}]
    hit = catches("S2 clipped bubble s2.b3 at frame 402", ["clip"], plant)
    miss = not catches("S3 clipped label at frame 402", ["clip"], plant) or not catches("S2 overlap", ["overlap"], plant)
    wrong = wrong_flag("S3 clipped label", ["clip"], plant) and not wrong_flag("S2 clipped bubble", ["clip"], plant)
    return hit and miss and wrong and flag_lines("S2 clipped bubble", classes) == [("S2 clipped bubble", ["clip"])]


def check_false_flags_delta():
    """The delta counts flags of run 3 that run 2 did not have, and a repeat with no change counts 0."""
    classes = [{"regex": "clipped", "class": "clip"}]
    run2 = "S1 clipped one\n"
    run3 = "S1 clipped one\nS1 clipped two\n"
    delta = len(run_check_flags(run3, classes) - run_check_flags(run2, classes))
    repeat = len(run_check_flags(run2, classes) - run_check_flags(run2, classes))
    return delta == 1 and repeat == 0


def check_false_flag_breakdown():
    """Per-class and per-command counts: a two-class line counts under both, the totals match the absolute count."""
    classes = [{"regex": "clipped", "class": "clip"}, {"regex": "overlap", "class": "overlap"},
               {"regex": "edge", "class": "clip"}]
    runs = [{"stdout": "S1 clipped x\nS2 overlap y\nS3 clipped edge z\nplain\n", "stderr": ""}]
    by_class, n = false_flag_breakdown(runs, classes)
    ok = by_class == {"clip": 3, "overlap": 1} and n == 3
    empty = false_flag_breakdown([{"stdout": "all clean\n", "stderr": ""}], classes) == ({}, 0)
    folded = sum_false_flags({"a": {"clip": 1}, "b": {"clip": 2, "overlap": 1}}) == {"clip": 3, "overlap": 1}
    wrong = by_class != {"clip": 2, "overlap": 1}
    return ok and empty and folded and wrong


def check_run_command():
    """run_command stores exit code, output bytes and wall time, and a timeout is recorded as timed out."""
    ok = run_command([sys.executable, "-c", "print('abc'); import sys; sys.exit(3)"], Path(tempfile.gettempdir()),
                     {"PATH": "/usr/bin:/bin"}, timeout=30)
    timed = run_command([sys.executable, "-c", "import time; time.sleep(5)"], Path(tempfile.gettempdir()),
                        {"PATH": "/usr/bin:/bin"}, timeout=0.5)
    return (ok["exit_code"] == 3 and ok["output_bytes"] == 4 and ok["stdout"] == "abc\n"
            and timed["timed_out"] and timed["exit_code"] is None)


def check_p7_refuses():
    """make refuses P7 when its tile leaves the view: the pinned tile is accepted, tile (0, 0) is refused."""
    film = _fixture_film_loaded()
    return p7_window_ok(film, 2, 4, 1400)[0] and not p7_window_ok(film, 0, 0, 1400)[0]


def run_self_test():
    """Build the inputs, run every check, print one line per check, and return the exit code."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    register("F9 tile formula", check_tile_formula)
    register("A19 P7 window", check_p7_window)
    register("P7 pair rule", check_p7_rule)
    register("P7 measurement on a synthetic wall", check_p7_measure)
    register("P1 word count rule", check_p1)
    register("P1 OCR measurement", check_p1_ocr)
    register("P2 overlap rule", check_p2)
    register("P3 contrast measurement and rule", check_p3)
    register("P4 characters read", check_p4)
    register("P5 delay rule", check_p5_rule)
    register("P5 onset measurement", check_p5_onset)
    register("P6 level and full-scale rule", check_p6)
    register("P6 full-scale count", check_p6_clip)
    register("P8 PSNR rule", check_p8_rule)
    register("P8 PSNR measurement", check_p8_measure)
    register("P9 luma run rule", check_p9_rule)
    register("P9 luma run measurement", check_p9_measure)
    register("P10 visible frames rule", check_p10_rule)
    register("P10 visible frames measurement", check_p10_measure)
    register("P11 edge and hue rule", check_p11_rule)
    register("P11 hue measurement", check_p11_hue)
    register("P12 exact label and source rule", check_p12_rule)
    register("P12 OCR measurement", check_p12_ocr)
    register("P2 overlap on glyphs", check_p2_glyphs)
    register("P2 and P12 defaults", check_plant_defaults)
    register("attempt folders, logs apart, no overwrite", check_attempts)
    register("V1 frame count rule", check_v1_rule)
    register("V1 decoded frame comparison", check_v1_measure)
    register("catch rule and wrong flags", check_catch_rule)
    register("false flags delta", check_false_flags_delta)
    register("false flags per class and command", check_false_flag_breakdown)
    register("check command capture", check_run_command)

    failures = 0
    for name, fn in CHECKS:
        try:
            ok = bool(fn())
            detail = "" if ok else " (a case gave the wrong result)"
        except Exception as exc:  # a crash is a failed check, and it is printed
            ok = False
            detail = f" ({type(exc).__name__}: {str(exc)[:160]})"
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} {name}: passing case and failing case {'ok' if ok else 'FAILED'}{detail}")
    total = len(CHECKS)
    print(f"selftest: {total - failures} of {total} checks passed")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
