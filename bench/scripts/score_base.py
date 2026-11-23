#!/usr/bin/env python3
"""Rules T1 to T6 and U of rubric 3.1 on one video (harness S09).

Run from `scripts/`:
  uv run score_base.py --video V --film-md F (--arm-json A | --spec-boxes 48) [--out O]
      [--reference R --window-frames a b --window-audio a b]
      [--scenes S2,S3] [--skip-columns 1] [--t1-mode equals|contains]
      [--rules T1,T4] [--patch P.json]
  uv run score_base.py --self-test

`a b` after --window-frames is two frame numbers or `null null`. --window-audio takes
two times in seconds or `null null`. Without --out the result JSON goes to stdout. An
existing --out file is moved aside (`benchlib.supersede`), never overwritten. Exit 0
when the script ran, whatever the rule results. Exit 2 for bad input. Exit 3 for an
internal error.

Result schema `bench-rules/1`, shared by S09, S10 and S11 (and read by S14 and S21):

  {"schema": "bench-rules/1", "script": "S09", ...inputs...,
   "results": [{"rule", "scene", "pass", "measured", "expected", "detail"}, ...],
   "items": {...raw per-item measures...}}

Each (rule, scene) pair appears once in `results`. `scene` is a scene name, or
"film" for a film-wide result (T6, the audio part of U). T3's music lag is part of
S1's T3. `items` keeps the raw data a result was computed from: every read with
the OCR text and box, every T2 first-visible frame, every T3 cue with time, peak
and level, every T5 series, and U's per-frame SSIM.

--patch is a note's expected state (built by S10): `frames`, `text` and `insert`
change the event rows before the pins and sample frames are computed
(`spec.apply_patch`), `boxes` gives a fixed crop box per id, `skip_reads` drops
the reads of an id over a frame span, and `s4` sets `label_follows` and
`yaw_sign` of the S4 projection.
"""
import argparse
import json
import math
import subprocess
import sys
import traceback
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import benchlib
from benchlib import audio, chat, media, ocr, spec, vis

SCHEMA = "bench-rules/1"
ALL_RULES = ("T1", "T2", "T3", "T4", "T5", "T6", "U")

ASSETS = benchlib.BENCH / "assets"
METRICS = ASSETS / "text-metrics.json"
TESTDATA = benchlib.BENCH / "scripts" / "testdata" / "S09"

FRAME_W = 1080
FRAME_H = 1920
ARM_BOX_GROW = 12         # arm boxes are stored grown by 12 px (harness S13)
T2_TOL_FRAMES = 1
T3_TOL_S = 0.033
T3_PEAK_MIN = 0.3
T5_MAX_DEV = 2.0
U_SSIM_MIN = 0.98
U_MAX_LOW = 2
U_DB_MAX = -40.0
PLATE_DY = 130                             # F8: plate centred at (sx, sy - 130)
PLATE_TOL_PX = 100                         # nearest plate hit to the projected centre
PLATE_COLOUR_TOL = 12      # paper #F5F6F7 vs shade #F2EDE4 differ by 19 in blue: tol 28 took the shade
PLATE_OPEN_PX = 5          # an opening of 5 px cuts the 3 px leader line that joins plate and shade
PLATE_MIN_W, PLATE_MAX_W, PLATE_MIN_H, PLATE_MAX_H = 300, 420, 60, 110
CHAT_HEADER_Y = 420
TILE_W, TILE_H = 234, 340
TILE_TEXT_AT = (20, 112)
TILE_FONT = "400/26/36"
SEEN_RIGHT = 984
SEEN_TOP = 1554
SEEN_FONT = "400/26/32"
WALL_BOX = [36, 230, 1044, 1910]
CARD_ID = "s3.card"
CHIP_PREFIX = "s4.chip"
CONTAINED_IDS = ("s4.label", "s6.btn", "s6.logo")
BUBBLE_KINDS = ("bubble.sent", "bubble.recv", "typing")


class BadInput(Exception):
    """A missing file, a missing block, or an argument that does not fit."""


def result(rule, passed, measured, expected, detail, scene=None):
    """Return one rule result object."""
    out = {"rule": rule, "pass": bool(passed), "measured": measured,
           "expected": expected, "detail": detail}
    if scene is not None:
        out["scene"] = scene
    return out


def clean(obj):
    """Return obj with non-finite floats as strings, so the JSON is strict."""
    if isinstance(obj, float) and not math.isfinite(obj):
        return str(obj)
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean(v) for v in obj]
    return obj


def log(msg):
    """Print a progress line to stderr."""
    print(msg, file=sys.stderr)


# ----- geometry of the film (F7 to F11) --------------------------------------

def in_out_cubic(t):
    """Return inOutCubic of t, clamped to 0..1 (F2 rule 5)."""
    t = min(1.0, max(0.0, t))
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def project(point, f, s4):
    """Return the screen (sx, sy) of a model point at frame f (F8).

    `s4["yaw_sign"]` (default 1) flips the turn: -1 turns from +80 to -80 degrees (N8).
    """
    zc = 7.5 - 1.5 * in_out_cubic((f - 900) / 359)
    yaw = math.radians(s4.get("yaw_sign", 1) * (-80 + 160 * (f - 900) / 359))
    px, py, pz = point
    x = pz * math.sin(yaw) + px * math.cos(yaw)
    z = pz * math.cos(yaw) - px * math.sin(yaw)
    d = zc - z
    focal = float(s4["focal_px"])
    return 540 + focal * x / d, 960 - focal * (py - 0.85) / d


def label_plate_centre(f, s4):
    """Return the projected plate centre of the S4 label at frame f (F8)."""
    sx, sy = project(s4["points"][s4["label_follows"]], f, s4)
    return sx, sy - PLATE_DY


def label_plate_box(f, s4):
    """Return the plate box of the S4 label at frame f (F8): 360 by 84 px."""
    cx, cy = label_plate_centre(f, s4)
    return [cx - 180, cy - 42, cx + 180, cy + 42]


def tile_origin(f, c, j, s5):
    """Return the top-left corner of tile (c, j) at frame f (F9)."""
    phase = s5["phase_px"][c]
    speed = s5["speed_px_per_frame"][c]
    y_top = (j * s5["pitch"] + phase + speed * (f - 1260)) % s5["loop"] - 344
    return s5["column_x"][c], y_top


def grow_box(box, n):
    """Return the box grown by n px on each side."""
    return [box[0] - n, box[1] - n, box[2] + n, box[3] + n]


def clip_box(box):
    """Return the box clipped to the frame, in whole pixels."""
    x0, y0, x1, y1 = box
    return [max(0, int(math.floor(x0))), max(0, int(math.floor(y0))),
            min(FRAME_W, int(math.ceil(x1))), min(FRAME_H, int(math.ceil(y1)))]


def inside(box, outer):
    """True when box lies inside outer, both `[x0, y0, x1, y1]`."""
    return box[0] >= outer[0] and box[1] >= outer[1] and box[2] <= outer[2] and box[3] <= outer[3]


def frame_box():
    """Return the whole frame as a box."""
    return [0, 0, FRAME_W, FRAME_H]


def one_frame(video, f):
    """Return the RGB frame f of the video."""
    for arr in media.frames(video, f, f):
        return arr
    raise RuntimeError(f"frame {f} is missing from {video}")


# ----- pure parts of the rules -----------------------------------------------

def read_ok(crop, text, mode):
    """True when the OCR of crop reads text: whole for `equals`, as a part for `contains`."""
    if mode == "contains":
        return ocr.contains(crop, text)
    return ocr.equals(crop, text)


def word_union(words, origin):
    """Return the union of OCR word boxes in frame coordinates, or None when there are none."""
    if not words:
        return None
    x0 = min(w["box"][0] for w in words) + origin[0]
    y0 = min(w["box"][1] for w in words) + origin[1]
    x1 = max(w["box"][2] for w in words) + origin[0]
    y1 = max(w["box"][3] for w in words) + origin[1]
    return [x0, y0, x1, y1]


def bubble_place(events, ev, f):
    """Return the place of bubble ev counted from the bottom of the list at frame f."""
    visible = [e for e in events if e["scene"] == ev["scene"] and e["kind"] in BUBBLE_KINDS
               and e["first"] <= f <= e["last"]]
    return 1 + sum(1 for e in visible if e["first"] > ev["first"])


def t2_ok(found, first):
    """True when a first visible frame lies within 1 frame of the event's frame."""
    return found is not None and abs(found - first) <= T2_TOL_FRAMES


def list_ok(found, expected):
    """True when each expected list arrival has a found arrival within 1 frame, and none is extra."""
    if len(found) != len(expected):
        return False
    return all(abs(a - b) <= T2_TOL_FRAMES for a, b in zip(sorted(found), sorted(expected)))


def t3_sound_ok(time_s, peak, t_expected):
    """True when an onset was found (peak at least 0.3) within 33 ms of the expected time."""
    return peak is not None and peak >= T3_PEAK_MIN and abs(time_s - t_expected) <= T3_TOL_S


def t3_music_ok(lag_samples):
    """True when the music's alignment lag is within 33 ms of 0 at 48 kHz."""
    return abs(lag_samples) / audio.SR <= T3_TOL_S


def plate_hits(rgb, paper_rgb):
    """Return each paper component of plate size as (cx, cy, box) (T5, F8).

    The mask is tight (12 per channel), because the lamp shade `#F2EDE4` lies
    within the default tolerance of 28 of paper `#F5F6F7`. An opening of 5 px
    then cuts the 3 px leader line, so a lit part of the shade that touches the
    line does not join the plate. A 9 by 9 close fills the plate's text.
    """
    mask = vis.mask(rgb, paper_rgb, tol=PLATE_COLOUR_TOL).astype(np.uint8) * 255
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((PLATE_OPEN_PX, PLATE_OPEN_PX), np.uint8))
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0
    n, _labels, stats, _cent = cv2.connectedComponentsWithStats(closed.astype(np.uint8),
                                                               connectivity=8)
    hits = []
    for i in range(1, n):
        x, y, w, h = (int(v) for v in stats[i][:4])
        if PLATE_MIN_W <= w <= PLATE_MAX_W and PLATE_MIN_H <= h <= PLATE_MAX_H:
            hits.append(((x + x + w) / 2, (y + y + h) / 2, [x, y, x + w, y + h]))
    return hits


def t6_ok(info, consts):
    """True when the stream facts match F1 and rubric 3.1 T6."""
    return (info["width"] == consts["width"] and info["height"] == consts["height"]
            and Fraction(info["fps"]) == Fraction(consts["fps"])
            and info["frames"] == consts["frames"]
            and info["video_codec"] == "h264" and info["audio_codec"] == "aac"
            and info["sample_rate"] == consts["audio_rate"])


def u_scene_ok(ssim, scene_range, window):
    """Return (pass, low frames) for one scene: at most 2 frames under 0.98 outside the window."""
    lo, hi = scene_range
    low = []
    for f in range(lo, hi + 1):
        if window is not None and window[0] <= f <= window[1]:
            continue
        if ssim[f] < U_SSIM_MIN:
            low.append(f)
    return len(low) <= U_MAX_LOW, low


# ----- the film, read from film.md -------------------------------------------

class Film:
    """The parts of film.md that the rules need, read once."""

    def __init__(self, film_md, patch=None):
        patch = patch or {}
        self.consts = spec.load(film_md, "film-constants")
        self.s4 = dict(spec.load(film_md, "film-s4"))
        self.s4.update(patch.get("s4") or {})
        if self.s4["label_follows"] not in self.s4["points"]:
            raise BadInput(f"label_follows {self.s4['label_follows']!r} is not a point of film-s4")
        self.s5 = spec.load(film_md, "film-s5")
        self.colours = {r["name"]: r["hex"] for r in spec.load(film_md, "film-colours")}
        self.sfx_files = {r["name"]: r["file"] for r in spec.load(film_md, "film-sfx-assets")}
        try:
            self.events = spec.apply_patch(spec.events(film_md), patch)
        except KeyError as exc:
            raise BadInput(f"the patch names an id that film-events lacks: {exc}")
        self.by_id = {e["id"]: e for e in self.events}
        self.scenes = {k: (int(v[0]), int(v[1])) for k, v in self.consts["scenes"].items()}
        self.fps = int(self.consts["fps"])
        self.frames = int(self.consts["frames"])
        self.pins = spec.pins(film_md, self.events)
        # Ids whose drawn text or frames the patch changes: their measured arm boxes
        # belong to the base film and are not used.
        self.changed = set((patch.get("text") or {})) | set((patch.get("frames") or {})) \
            | {r["id"] for r in (patch.get("insert") or [])}
        self.fixed_boxes = {k: [float(v) for v in b] for k, b in (patch.get("boxes") or {}).items()}
        self.skip_reads = [(r["id"], int(r["frames"][0]), int(r["frames"][1]))
                           for r in (patch.get("skip_reads") or [])]

    def scene_events(self, scene):
        """Return the events of one scene."""
        return [e for e in self.events if e["scene"] == scene]


def wide_row_box(ev, metrics):
    """Return a box for a text whose lines have no measured advance (a note's new words).

    The rows are the element's own (`T<y>`, line height, line count). Left-aligned
    text runs to the right edge of the frame; centred text spans the whole width.
    """
    m = spec._TEXT_GEOMETRY.match(ev["geometry"])
    if not m:
        return None
    y = float(m.group(3))
    line_h = float(ev["font"].split("/")[2])
    n = max(1, len(ev["lines"]))
    x0 = float(m.group(2)) if m.group(1) == "L" else 0.0
    return [x0, y, float(FRAME_W), y + line_h * n]


def measured_box(ctx, ev, frame):
    """Return the arm's measured box of an element at a frame (rubric A7), or None.

    Boxes come from `arms/<arm>.json` (S13, grown by 12 px). Only unchanged elements
    use them, and only at a frame S13 measured.
    """
    if ctx is None or ctx.arm is None or ctx.grow is not None or ev["id"] in ctx.film.changed:
        return None
    box = ((ctx.arm.get("boxes") or {}).get(ev["id"]) or {}).get(str(frame))
    return [float(v) for v in box] if box else None


def element_box(film, metrics, ev, frame=None, lines=None, ctx=None):
    """Return the box of an element at a frame, or None when it has no box.

    Order: a fixed box from the patch; the arm's measured box at that frame (arm
    mode); the box from film.md (spec box, label projection, wall, `Seen`). A text
    whose lines have no measured advance gets `wide_row_box`.
    """
    eid = ev["id"]
    if eid in film.fixed_boxes:
        return list(film.fixed_boxes[eid])
    got = measured_box(ctx, ev, frame if frame is not None else ev["first"])
    if got is not None:
        return got
    try:
        return _film_box(film, metrics, ev, frame, lines)
    except KeyError:
        return wide_row_box({**ev, "lines": lines if lines is not None else ev["lines"]}, metrics)


def _film_box(film, metrics, ev, frame, lines):
    """Return the box of an element from film.md and the text metrics."""
    eid = ev["id"]
    if eid == "s4.label":
        return label_plate_box(frame if frame is not None else ev["first"], film.s4)
    if eid == "s3.counter":
        geo = {"kind": "text", "geometry": ev["geometry"], "font": ev["font"],
               "lines": lines if lines is not None else ["0"]}
        return spec.spec_box(geo, metrics)
    if ev["geometry"] == "section F8":
        return [float(v) for v in film.s4["model_box"]]
    if ev["geometry"] == "section F9":
        return list(WALL_BOX)
    if eid == "s2.seen":
        width = float(metrics["advance"][SEEN_FONT]["Seen"])
        geo = {"kind": "text", "geometry": f"L{SEEN_RIGHT - width} T{SEEN_TOP}",
               "font": SEEN_FONT, "lines": ["Seen"]}
        return spec.spec_box(geo, metrics)
    return spec.spec_box(ev, metrics)


def container_of(film, metrics, pin, base):
    """Return the T4 container of a pinned text: the card, its own chip, button or plate, or the frame."""
    if pin["id"].startswith(CHIP_PREFIX) or pin["id"] in CONTAINED_IDS:
        return base
    if pin["scene"] == "S3":
        return spec.spec_box(film.by_id[CARD_ID], metrics)
    return frame_box()


class Ctx:
    """What the rules read: the video, the film, the metrics, the arm JSON or spec boxes."""

    def __init__(self, video, film, metrics, arm, grow, t1_mode, scenes, skip_cols):
        self.video = video
        self.film = film
        self.metrics = metrics
        self.arm = arm
        self.grow = grow
        self.t1_mode = t1_mode
        self.scenes = scenes
        self.skip_cols = skip_cols
        self.window_frames = None
        self.window_audio = None
        self.reference = None
        self.rules = list(ALL_RULES)
        self.patch = None


# ----- T1 and T4 -------------------------------------------------------------

def tile_boxes(ctx, pin, f):
    """Return (text box, tile box) of a wall message at frame f (F9, rubric A8)."""
    c_str, j_str = pin["id"].split(".")[2:]
    c, j = int(c_str[1:]), int(j_str[1:])
    tile_x, tile_y = tile_origin(f, c, j, ctx.film.s5)
    tile = [tile_x, tile_y, tile_x + TILE_W, tile_y + TILE_H]

    def formula_text(origin_y):
        geo = {"kind": "text",
               "geometry": f"L{tile_x + TILE_TEXT_AT[0]} T{origin_y + TILE_TEXT_AT[1]}",
               "font": TILE_FONT, "lines": pin["lines"]}
        return spec.spec_box(geo, ctx.metrics)

    text = formula_text(tile_y)
    if ctx.grow is not None:
        return grow_box(text, ctx.grow), tile
    measured = (ctx.arm or {}).get("boxes", {}).get(pin["id"], {})
    if not measured:
        return None, None
    first_frame = min(int(k) for k in measured)
    m = measured[str(first_frame)]
    _, origin_y = tile_origin(first_frame, c, j, ctx.film.s5)
    ref = formula_text(origin_y)
    off_x = (m[0] + ARM_BOX_GROW) - ref[0]
    off_y = (m[1] + ARM_BOX_GROW) - ref[1]
    shifted_text = [text[0] + off_x, text[1] + off_y, text[2] + off_x, text[3] + off_y]
    shifted_tile = [tile[0] + off_x, tile[1] + off_y, tile[2] + off_x, tile[3] + off_y]
    return shifted_text, shifted_tile


def read_words(crop, text, mode):
    """Return (read, OCR text, words) for one crop, with one OCR pass."""
    words = ocr.words(crop)
    got = " ".join(w["text"] for w in words)
    if mode == "contains":
        read = ocr.norm(text) in ocr.norm(got)
    else:
        read = ocr.norm(got) == ocr.norm(text)
    return read, got, words


def skipped(ctx, pin, f):
    """True when the patch drops the reads of this pin at frame f."""
    return any(pin["id"] == eid and a <= f <= b for eid, a, b in ctx.film.skip_reads)


def check_read(ctx, pin, f, rgb):
    """Evaluate T1 and T4 for one pinned string at one frame.

    The record keeps the crop box, the OCR text and the word union, so the raw
    reading of every pass and fail is in the output.
    """
    film = ctx.film
    ev = film.by_id.get(pin["id"])
    out = {"scene": pin["scene"], "id": pin["id"], "frame": f, "want": pin["text"],
           "t1": False, "t1_detail": "", "t4": None, "t4_detail": "", "crop": None,
           "ocr": None, "union": None, "box_source": None}
    skip4 = False
    if pin["id"].startswith("s5.tile."):
        base, cont = tile_boxes(ctx, pin, f)
        if base is None:
            out["t1_detail"] = f"{pin['id']} f{f}: no measured box in the arm JSON"
            out["t4"], out["t4_detail"] = False, out["t1_detail"]
            return out
        crop_box = clip_box(base)
        out["box_source"] = "tile formula"
    elif ev["kind"].startswith("bubble."):
        located = chat.locate(rgb, ctx.arm)
        place = bubble_place(film.events, ev, f)
        if place > len(located):
            out["t1_detail"] = f"{pin['id']} f{f}: place {place} of {len(located)} bubbles"
            out["t4"], out["t4_detail"] = False, out["t1_detail"]
            return out
        base = located[-place]["box"]
        cont = base
        crop_box = clip_box(base)
        skip4 = base[1] <= CHAT_HEADER_Y < base[3]
        out["box_source"] = f"chat.locate place {place}"
    else:
        measured = measured_box(ctx, ev, f) if ev["id"] not in film.fixed_boxes else None
        base = element_box(film, ctx.metrics, ev, frame=f, lines=pin["lines"], ctx=ctx)
        if base is None:
            out["t1_detail"] = f"{pin['id']} f{f}: no box"
            out["t4"], out["t4_detail"] = False, out["t1_detail"]
            return out
        cont = container_of(film, ctx.metrics, pin, base)
        if ctx.grow is not None:
            crop_box = clip_box(grow_box(base, ctx.grow))
            out["box_source"] = f"spec box grown by {ctx.grow}"
        elif measured is not None:
            crop_box = clip_box(base)
            out["box_source"] = "arm box"
        else:
            crop_box = clip_box(grow_box(base, ARM_BOX_GROW))
            out["box_source"] = "patch box" if ev["id"] in film.fixed_boxes else "film box grown by 12"
    out["crop"] = crop_box
    x0, y0, x1, y1 = crop_box
    if x1 <= x0 or y1 <= y0:
        out["t1_detail"] = f"{pin['id']} f{f}: empty crop {crop_box}"
        out["t4"], out["t4_detail"] = False, out["t1_detail"]
        return out
    crop = rgb[y0:y1, x0:x1]
    read, got, words = read_words(crop, pin["text"], ctx.t1_mode)
    out["t1"] = read
    out["ocr"] = got
    if not read:
        out["t1_detail"] = f"{pin['id']} f{f}: read {got!r}, want {pin['text']!r}"
    union = word_union(words, (x0, y0))
    out["union"] = union
    if skip4:
        return out
    if union is None:
        out["t4"], out["t4_detail"] = False, f"{pin['id']} f{f}: no words"
        return out
    ok_frame = inside(union, frame_box())
    ok_cont = inside(union, cont)
    out["t4"] = read and ok_frame and ok_cont
    if not out["t4"]:
        out["t4_detail"] = (f"{pin['id']} f{f}: words at {[round(v) for v in union]}, "
                            f"in frame {ok_frame}, in container {ok_cont}, read {read}")
    return out


def run_reads(ctx):
    """Run T1 and T4 for the chosen scenes. Return (per-scene results, every read)."""
    chosen = set(ctx.scenes)
    tasks = {}
    skips = []
    for pin in ctx.film.pins:
        if pin["scene"] not in chosen:
            continue
        for f in pin["frames"]:
            if skipped(ctx, pin, f):
                skips.append({"id": pin["id"], "frame": f})
                continue
            tasks.setdefault(f, []).append(pin)
    checks = []
    for f in sorted(tasks):
        rgb = one_frame(ctx.video, f)
        for pin in tasks[f]:
            checks.append(check_read(ctx, pin, f, rgb))
    results = []
    for scene in ctx.scenes:
        rows = [c for c in checks if c["scene"] == scene]
        bad1 = [c["t1_detail"] for c in rows if not c["t1"]]
        n_skip = sum(1 for k in skips if ctx.film.by_id.get(k["id"], {}).get("scene", "S5") == scene)
        tail = f", {n_skip} skipped by the patch" if n_skip else ""
        if "T1" in ctx.rules:
            results.append(result("T1", not bad1, len(bad1), 0,
                                  f"{len(rows)} reads{tail}; "
                                  + ("; ".join(bad1) if bad1 else "all read exactly"), scene))
        rows4 = [c for c in rows if c["t4"] is not None]
        bad4 = [c["t4_detail"] for c in rows4 if not c["t4"]]
        skipped4 = len(rows) - len(rows4)
        if "T4" in ctx.rules:
            results.append(result("T4", not bad4, len(bad4), 0,
                                  f"{len(rows4)} reads checked, {skipped4} bubbles crossing y 420 skipped{tail}; "
                                  + ("; ".join(bad4) if bad4 else "all whole and inside"), scene))
    return results, {"reads": checks, "skipped_reads": skips}


# ----- T2 -------------------------------------------------------------------

def run_t2(ctx):
    """Run T2 per scene: entrances by first_visible, and S2 list arrivals by chat.arrivals."""
    results = []
    items = []
    for scene in ctx.scenes:
        fails = []
        checked = 0
        for ev in ctx.film.scene_events(scene):
            if not ev["entrance"] or ev["kind"] == "sound" or ev["geometry"] == "list":
                continue
            box = element_box(ctx.film, ctx.metrics, ev, frame=ev["first"], ctx=ctx)
            if box is None:
                fails.append(f"{ev['id']}: no box")
                items.append({"id": ev["id"], "want": ev["first"], "found": None, "box": None})
                continue
            checked += 1
            found = vis.first_visible(ctx.video, clip_box(box), ev["first"])
            items.append({"id": ev["id"], "want": ev["first"], "found": found, "box": clip_box(box)})
            if not t2_ok(found, ev["first"]):
                fails.append(f"{ev['id']}: first visible {found}, want {ev['first']}")
        if scene == "S2":
            first, last = ctx.film.scenes["S2"]
            expected = sorted(e["first"] for e in ctx.film.scene_events("S2") if e["geometry"] == "list")
            found = chat.arrivals(ctx.video, first, last, ctx.arm)
            items.append({"id": "S2 list arrivals", "want": expected, "found": found})
            checked += len(expected)
            if not list_ok(found, expected):
                fails.append(f"list arrivals {found}, want {expected}")
        results.append(result("T2", not fails, len(fails), 0,
                              f"{checked} events; " + ("; ".join(fails) if fails else "all within 1 frame"),
                              scene))
    return results, {"t2": items}


# ----- T3 -------------------------------------------------------------------

def parse_sfx(value):
    """Return (asset name, frame or None) from an `sfx` cell such as `click_a at 840`."""
    parts = value.split()
    if len(parts) == 3 and parts[1] == "at":
        return parts[0], int(parts[2])
    return parts[0], None


def run_t3(ctx):
    """Run T3: each sound cue's onset on the bed-free mix, and the music's lag, which joins S1."""
    mix = media.audio(ctx.video)
    bed = media.audio(ASSETS / "music" / "bed.wav")
    residual = audio.remove_bed(mix, bed)
    lag = audio.best_lag(audio.mono(mix), audio.mono(bed), 4800)
    music = {"lag_samples": lag, "lag_ms": round(lag / audio.SR * 1000.0, 3), "ok": t3_music_ok(lag)}
    assets = {}
    cues = []
    results = []
    for scene in ctx.scenes:
        fails = []
        checked = 0
        for cue in spec.sounds(ctx.film.scene_events(scene)):
            name = cue["name"]
            if name not in ctx.film.sfx_files:
                raise BadInput(f"sound {name!r} of {cue['id']} is not in film-sfx-assets")
            if name not in assets:
                assets[name] = media.audio(ASSETS / ctx.film.sfx_files[name])
            t_expected = cue["frame"] / ctx.film.fps
            time_s, peak, level = audio.onset(residual, assets[name], t_expected)
            ok = t3_sound_ok(time_s, peak, t_expected)
            cues.append({**cue, "want_s": t_expected, "found_s": time_s, "peak": peak,
                         "level_db": level, "error_ms": (time_s - t_expected) * 1000.0, "ok": ok})
            checked += 1
            if not ok:
                fails.append(f"{cue['id']} {name}: found {time_s:.4f} s peak {peak:.3f}, "
                             f"want {t_expected:.4f} s")
        detail = f"{checked} sounds; " + ("; ".join(fails) if fails else "all within 33 ms")
        measured = len(fails)
        passed = not fails
        if scene == "S1":
            passed = passed and music["ok"]
            measured = {"cues_failing": len(fails), "music_lag_ms": music["lag_ms"]}
            detail += f"; music alignment lag {music['lag_ms']} ms, want within 33 ms of 0"
        results.append(result("T3", passed, measured, 0, detail, scene))
    return results, {"t3": {"cues": cues, "music": music}}


# ----- T5 -------------------------------------------------------------------

def column_series(ctx, c):
    """Return the dy series of wall column c over S5 (F9, F11)."""
    x = ctx.film.s5["column_x"][c]
    first, last = ctx.film.scenes["S5"]
    frames = list(media.frames(ctx.video, first, last, box=[x, 240, x + TILE_W, 1910]))
    return [vis.shift(a, b)[1] for a, b in zip(frames, frames[1:])]


def paper_colour(ctx):
    """Return the paper colour as the arm renders it (S13 `colours.paper`), else film.md's."""
    measured = ((ctx.arm or {}).get("colours") or {}).get("paper") if ctx.grow is None else None
    return measured if measured else ctx.film.colours["paper"]


def label_series(ctx):
    """Return the (dx, dy) series of the S4 label plate centre, or the frames that lack a plate.

    Also returns every found centre (None where no single plate was near), for the raw record.
    """
    label = ctx.film.by_id["s4.label"]
    paper = paper_colour(ctx)
    centres, missing = [], []
    frames = media.frames(ctx.video, label["first"], label["last"])
    for f, rgb in zip(range(label["first"], label["last"] + 1), frames):
        expected = label_plate_centre(f, ctx.film.s4)
        near = [h for h in plate_hits(rgb, paper) if math.dist(h[:2], expected) <= PLATE_TOL_PX]
        if len(near) == 1:
            centres.append(near[0][:2])
        else:
            missing.append(f)
            centres.append(None)
    if missing:
        return None, None, missing, centres
    dx = [b[0] - a[0] for a, b in zip(centres, centres[1:])]
    dy = [b[1] - a[1] for a, b in zip(centres, centres[1:])]
    return dx, dy, [], centres


def dolly_series(ctx):
    """Return the dx series of the S4 dolly crop (rubric A5)."""
    first, last = ctx.film.scenes["S4"]
    crop = clip_box(ctx.film.s4["dolly_crop"])
    frames = list(media.frames(ctx.video, first, last, box=crop))
    return [vis.shift(a, b)[0] for a, b in zip(frames, frames[1:])]


def run_t5(ctx):
    """Run T5 on each path of F11 in the chosen scenes. Return (results, raw series)."""
    results = []
    series_out = {}
    if "S5" in ctx.scenes:
        fails, worst = [], {}
        for c in range(4):
            if c in ctx.skip_cols:
                continue
            col = column_series(ctx, c)
            series_out[f"column {c} dy"] = col
            res = vis.smooth(col)
            worst[f"column {c}"] = round(res["worst"], 3)
            if not res["pass"]:
                fails.append(f"column {c} worst {res['worst']:.2f} at index {res['frame']}")
        results.append(result("T5", not fails, len(fails), 0,
                              "; ".join(fails) if fails else f"columns smooth, worst {worst}", "S5"))
    if "S4" in ctx.scenes:
        dx, dy, missing, centres = label_series(ctx)
        series_out["label centres"] = centres
        series_out["label follows"] = ctx.film.s4["label_follows"]
        series_out["yaw sign"] = ctx.film.s4.get("yaw_sign", 1)
        fails, worst = [], {}
        if missing:
            fails.append(f"label plate not found at frames {missing[:12]}")
        else:
            dolly = dolly_series(ctx)
            series_out.update({"label dx": dx, "label dy": dy, "dolly dx": dolly})
            for name, series in (("label dx", dx), ("label dy", dy), ("dolly dx", dolly)):
                res = vis.smooth(series)
                worst[name] = round(res["worst"], 3)
                if not res["pass"]:
                    fails.append(f"{name} worst {res['worst']:.2f} at index {res['frame']}")
        if not missing and not fails:
            detail = f"label and dolly smooth, worst {worst}"
        else:
            detail = "; ".join(fails)
        results.append(result("T5", not fails, len(fails), 0, detail, "S4"))
    return results, {"t5": series_out}


# ----- T6 and U -------------------------------------------------------------

def run_t6(ctx):
    """Run T6 (format) on the video, from the stream facts."""
    info = media.probe(ctx.video)
    consts = ctx.film.consts
    measured = {k: info[k] for k in ("width", "height", "fps", "frames", "video_codec",
                                     "audio_codec", "sample_rate")}
    expected = {"width": consts["width"], "height": consts["height"], "fps": f"{consts['fps']}/1",
                "frames": consts["frames"], "video_codec": "h264", "audio_codec": "aac",
                "sample_rate": consts["audio_rate"]}
    return [result("T6", t6_ok(info, consts), measured, expected, "ffprobe facts against F1", "film")], \
        {"t6": info}


def run_u(ctx):
    """Run U against the reference cut: frame SSIM per scene, and the audio difference."""
    total = ctx.film.frames
    ssim = vis.ssim_frames(ctx.video, ctx.reference, 0, total - 1)
    results = []
    for scene, rng in ctx.film.scenes.items():
        ok, low = u_scene_ok(ssim, rng, ctx.window_frames)
        results.append(result("U", ok, len(low), f"at most {U_MAX_LOW} frames under {U_SSIM_MIN}",
                              f"frames under {U_SSIM_MIN} outside the frame window: {low[:12]}", scene))
    keep = []
    if ctx.window_audio is not None:
        keep = [[media.sample_of(ctx.window_audio[0]), media.sample_of(ctx.window_audio[1]) - 1]]
    db = audio.diff_db(media.audio(ctx.video), media.audio(ctx.reference), keep)
    results.append(result("U", db <= U_DB_MAX, db, f"<= {U_DB_MAX} dB outside the audio window",
                          f"audio window {ctx.window_audio} s, samples {keep}", "film"))
    return results, {"u": {"ssim": ssim, "reference": str(ctx.reference),
                           "window_frames": ctx.window_frames, "audio_keep_out_samples": keep,
                           "audio_diff_db": db}}


# ----- arguments and the run -------------------------------------------------

def parse_window(values, name, cast):
    """Return None for `null null`, or the two values cast by `cast`. Refuse a mix."""
    if values is None:
        return None
    a, b = values
    if a == "null" and b == "null":
        return None
    if a == "null" or b == "null":
        raise BadInput(f"{name} takes two numbers or `null null`")
    return cast(a), cast(b)


def parse_args(argv):
    """Return the parsed command line."""
    p = argparse.ArgumentParser(description="Rules T1 to T6 and U of rubric 3.1 on one video.")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--video")
    p.add_argument("--film-md")
    p.add_argument("--arm-json")
    p.add_argument("--spec-boxes", type=int)
    p.add_argument("--reference")
    p.add_argument("--window-frames", nargs=2, metavar=("A", "B"))
    p.add_argument("--window-audio", nargs=2, metavar=("A", "B"))
    p.add_argument("--scenes")
    p.add_argument("--skip-columns", default="")
    p.add_argument("--t1-mode", choices=["equals", "contains"], default="equals")
    p.add_argument("--rules", default=",".join(ALL_RULES))
    p.add_argument("--patch")
    p.add_argument("--out")
    return p.parse_args(argv)


def build_ctx(args):
    """Check the arguments and read the inputs. Raise BadInput for any problem."""
    if not args.video or not args.film_md:
        raise BadInput("--video and --film-md are required")
    if (args.arm_json is None) == (args.spec_boxes is None):
        raise BadInput("give exactly one of --arm-json and --spec-boxes")
    if args.t1_mode == "contains" and args.spec_boxes is None:
        raise BadInput("--t1-mode contains is allowed only with --spec-boxes")
    if args.reference is not None and (args.window_frames is None or args.window_audio is None):
        raise BadInput("--reference needs --window-frames and --window-audio")
    for label, path in (("video", args.video), ("film.md", args.film_md), ("reference", args.reference)):
        if path is not None and not Path(path).is_file():
            raise BadInput(f"{label} not found: {path}")
    if not METRICS.is_file():
        raise BadInput(f"text metrics not found: {METRICS}")
    arm = None
    if args.arm_json is not None:
        if not Path(args.arm_json).is_file():
            raise BadInput(f"arm JSON not found: {args.arm_json}")
        arm = json.loads(Path(args.arm_json).read_text(encoding="utf-8"))
    patch = None
    if args.patch:
        if not Path(args.patch).is_file():
            raise BadInput(f"patch not found: {args.patch}")
        patch = json.loads(Path(args.patch).read_text(encoding="utf-8"))
    rules = [r.strip() for r in args.rules.split(",") if r.strip()]
    unknown_rules = [r for r in rules if r not in ALL_RULES]
    if unknown_rules:
        raise BadInput(f"unknown rule(s): {unknown_rules}")
    if "U" in rules and args.reference is None:
        rules.remove("U")
    film = Film(args.film_md, patch)
    scenes = list(film.scenes)
    if args.scenes:
        scenes = [s.strip() for s in args.scenes.split(",") if s.strip()]
        unknown = [s for s in scenes if s not in film.scenes]
        if unknown:
            raise BadInput(f"unknown scene(s): {unknown}")
    skip_cols = {int(v) for v in args.skip_columns.split(",") if v.strip()}
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    ctx = Ctx(args.video, film, metrics, arm, args.spec_boxes, args.t1_mode, scenes, skip_cols)
    ctx.window_frames = parse_window(args.window_frames, "--window-frames", int)
    ctx.window_audio = parse_window(args.window_audio, "--window-audio", float)
    ctx.reference = args.reference
    ctx.rules = rules
    ctx.patch = patch
    return ctx


def run(args):
    """Run the chosen rules and return the output object (schema `bench-rules/1`)."""
    ctx = build_ctx(args)
    results = []
    items = {"sampled_frames": sorted({f for pin in ctx.film.pins if pin["scene"] in ctx.scenes
                                       for f in pin["frames"]})}
    steps = [("T6", "T6 format", run_t6), ("T1", "T1 and T4 reads", run_reads),
             ("T2", "T2 entrances", run_t2), ("T3", "T3 sound", run_t3),
             ("T5", "T5 smooth motion", run_t5), ("U", "U unchanged parts", run_u)]
    for key, label, fn in steps:
        wanted = key in ctx.rules or (key == "T1" and "T4" in ctx.rules)
        if not wanted:
            continue
        log(label)
        got, raw = fn(ctx)
        results += got
        items.update(raw)
    return {
        "schema": SCHEMA,
        "script": "S09",
        "video": str(args.video),
        "film_md": str(args.film_md),
        "reference": None if args.reference is None else str(args.reference),
        "arm_json": None if args.arm_json is None else str(args.arm_json),
        "mode": "spec_boxes" if args.spec_boxes is not None else "arm",
        "spec_grow_px": args.spec_boxes,
        "t1_mode": args.t1_mode,
        "scenes": ctx.scenes,
        "rules_run": ctx.rules,
        "skip_columns": sorted(ctx.skip_cols),
        "window_frames": ctx.window_frames,
        "window_audio": ctx.window_audio,
        "patch": ctx.patch,
        "results": results,
        "items": items,
    }


def emit(obj, out):
    """Write the result JSON to `out` (an existing file is moved aside first), or to stdout."""
    text = json.dumps(clean(obj), sort_keys=True, indent=2) + "\n"
    if out is None:
        sys.stdout.write(text)
        return
    benchlib.supersede(out)
    Path(out).write_text(text, encoding="utf-8")


# ----- self-test -------------------------------------------------------------

def _write_video(path, frames, pix):
    """Write uint8 frames losslessly to path (ffv1)."""
    h, w = frames[0].shape[:2]
    raw = b"".join(np.ascontiguousarray(f, dtype=np.uint8).tobytes() for f in frames)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}",
           "-r", "30", "-i", "-", "-c:v", "ffv1", "-pix_fmt", pix, str(path)]
    subprocess.run(cmd, input=raw, check=True)
    return path


def _ffmpeg_fixture(path, size, seconds, audio_on):
    """Write a small H.264 fixture with optional AAC at 48 kHz, if not already there."""
    if path.exists():
        return path
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
           f"testsrc2=size={size}:rate=30:duration={seconds}"]
    if audio_on:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}",
                "-c:a", "aac", "-ar", "48000", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "35", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True)
    return path


def _paper_image(w, h, box, colour):
    """Return an ink-coloured frame with one paper rectangle."""
    rgb = np.zeros((h, w, 3), np.uint8)
    rgb[:] = (0x1B, 0x20, 0x30)
    rgb[box[1]:box[3], box[0]:box[2]] = colour
    return rgb


def check_t1():
    """T1: an exact read passes, a wrong string fails."""
    img = Image.new("RGB", (640, 120), (255, 255, 255))
    ImageDraw.Draw(img).text((20, 20), "Your desk", font=ImageFont.load_default(size=60), fill=(0, 0, 0))
    crop = np.asarray(img)
    return read_ok(crop, "Your desk", "equals"), read_ok(crop, "Your dask", "equals")


def check_t2():
    """T2: a box that changes at frame 50 is first visible at 50; a 56 expectation fails."""
    path = TESTDATA / "t2_box.mkv"
    if not path.exists():
        frames = []
        for i in range(120):
            f = np.full((200, 200, 3), 30, np.uint8)
            if i >= 50:
                f[50:150, 50:150] = (200, 40, 40)
            frames.append(f)
        _write_video(path, frames, "rgb24")
    found = vis.first_visible(str(path), [50, 50, 150, 150], 50)
    good = t2_ok(found, 50) and list_ok([195, 225, 255], [195, 225, 255])
    bad = t2_ok(found, 56) or list_ok([195, 225, 240, 255], [195, 225, 255])
    return good, bad


def check_t3():
    """T3: a click at 1.0 s is found at 1.0 s and the music lag is 0; a 1.1 s expectation and a 100 ms lag fail."""
    rng = np.random.default_rng(9)
    bed = rng.standard_normal(48000 * 3) * 0.2
    click = rng.standard_normal(12000) * 0.5
    bed2 = np.stack([bed, bed], axis=1)
    signal = np.zeros_like(bed)
    signal[48000:48000 + len(click)] = click
    mix = 0.5 * bed2 + np.stack([signal, signal], axis=1)
    residual = audio.remove_bed(mix, bed2)
    t, peak, _ = audio.onset(residual, click, 1.0)
    lag0 = audio.best_lag(audio.mono(mix), audio.mono(bed2), 4800)
    late = np.concatenate([np.zeros(4800), bed[:-4800]])
    mix_late = 0.5 * np.stack([late, late], axis=1) + np.stack([signal, signal], axis=1)
    lag_late = audio.best_lag(audio.mono(mix_late), audio.mono(bed2), 4800)
    t_bad, peak_bad, _ = audio.onset(residual, click, 1.1)
    good = t3_sound_ok(t, peak, 1.0) and t3_music_ok(lag0)
    bad = t3_sound_ok(t_bad, peak_bad, 1.1) or t3_music_ok(lag_late)
    return good, bad


def check_t4():
    """T4: a word union inside its container passes; one that crosses the container edge fails."""
    container = [50, 50, 400, 200]
    good = inside([100, 100, 300, 140], container) and inside([100, 100, 300, 140], frame_box())
    bad = inside([100, 100, 420, 140], container)
    return good, bad


def check_t5():
    """T5: a constant series passes and a 5 px spike fails; the label plate of 360 by 84 px is found, 200 by 84 is not."""
    smooth_ok = vis.smooth([-2.0] * 20)["pass"]
    spike = [-2.0] * 10 + [3.0] + [-2.0] * 9
    spike_bad = vis.smooth(spike)["pass"]
    paper = (0xF5, 0xF6, 0xF7)
    wide = plate_hits(_paper_image(1080, 1920, [300, 400, 660, 484], paper), "#F5F6F7")
    narrow = plate_hits(_paper_image(1080, 1920, [300, 400, 500, 484], paper), "#F5F6F7")
    return (smooth_ok and len(wide) == 1), (spike_bad or len(narrow) > 0)


def check_t6():
    """T6: 1080x1920, 30 fps, 1,800 frames, H.264 and AAC at 48 kHz passes; 540x960 for 90 frames fails."""
    good_path = _ffmpeg_fixture(TESTDATA / "t6_good.mp4", "1080x1920", 60, True)
    bad_path = _ffmpeg_fixture(TESTDATA / "t6_bad.mp4", "540x960", 3, False)
    consts = {"width": 1080, "height": 1920, "fps": 30, "frames": 1800, "audio_rate": 48000}
    return (t6_ok(media.probe(good_path), consts), t6_ok(media.probe(bad_path), consts))


def check_u():
    """U: changes inside the window pass, the same changes with no window fail; an equal audio gives -inf, noise fails."""
    rng = np.random.default_rng(4)
    ref_frames, test_frames = [], []
    for i in range(40):
        base = rng.integers(0, 255, (64, 64), dtype=np.uint8)
        ref_frames.append(base)
        test_frames.append(rng.integers(0, 255, (64, 64), dtype=np.uint8) if 10 <= i <= 19 else base)
    ref = _write_video(TESTDATA / "u_ref.mkv", ref_frames, "gray")
    test = _write_video(TESTDATA / "u_test.mkv", test_frames, "gray")
    ssim = vis.ssim_frames(str(test), str(ref), 0, 39)
    scene_ok, _ = u_scene_ok(ssim, (0, 19), (10, 19))
    scene_bad, _ = u_scene_ok(ssim, (0, 19), None)
    t = np.arange(48000) / 48000.0
    sine = np.stack([0.5 * np.sin(2 * np.pi * 440 * t)] * 2, axis=1)
    noisy = sine + rng.standard_normal(sine.shape) * 0.1
    db_same = audio.diff_db(sine, sine, [])
    db_noisy = audio.diff_db(noisy, sine, [])
    good = scene_ok and db_same <= U_DB_MAX
    bad = scene_bad or db_noisy <= U_DB_MAX
    return good, bad


BRIEF = benchlib.BENCH.parent / "docs" / "bench" / "brief.md"


def check_plate():
    """PLATE: a plate joined by its 3 px line to a lit shade is still found; a shade alone is not a plate."""
    paper = (0xF5, 0xF6, 0xF7)
    lit_shade = (0xFA, 0xF4, 0xE8)       # the shade #F2EDE4 lit: within 28 of paper, not within 12
    rgb = _paper_image(1080, 1920, [360, 400, 720, 484], paper)
    rgb[484:600, 539:542] = paper        # the leader line
    rgb[600:800, 400:700] = lit_shade    # the shade under the line
    hits = plate_hits(rgb, "#F5F6F7")
    good = len(hits) == 1 and hits[0][2] == [360, 400, 720, 484]
    shade_only = plate_hits(_paper_image(1080, 1920, [360, 400, 720, 484], lit_shade), "#F5F6F7")
    return good, len(shade_only) > 0


def check_yaw():
    """YAW: N8's reversed turn mirrors the base point's x about 540; the base turn does not."""
    s4 = spec.load(BRIEF, "film-s4")
    base = s4["points"]["base"]
    fwd = project(base, 1000, s4)
    rev = project(base, 1000, {**s4, "yaw_sign": -1})
    good = abs((fwd[0] - 540) + (rev[0] - 540)) < 1e-6 and abs(fwd[1] - rev[1]) < 1e-6
    return good, abs(fwd[0] - rev[0]) < 1.0


def check_patch():
    """PATCH: with N3's patch bubble 1 is 5th from the bottom at 397; the base film says 4th."""
    film = Film(BRIEF, {"frames": {"s2.b5": 375}})
    base = Film(BRIEF)
    pin = next(p for p in film.pins if p["id"] == "s2.b1")
    f = 397 if 397 in pin["frames"] else pin["frames"][-1]
    good = bubble_place(film.events, film.by_id["s2.b1"], f) == 5
    bad = bubble_place(base.events, base.by_id["s2.b1"], f) == 5
    return good, bad


def check_patch_text():
    """PATCH TEXT: a new text with no metrics gets a row box to the frame edge; an unpatched one keeps its spec box."""
    metrics = {"advance": {"800/96/120": {"Your desk": 400.0, "deserves": 380.0}}}
    film = Film(BRIEF, {"text": {"s1.g2": "deserves better"}})
    box = element_box(film, metrics, film.by_id["s1.g2"], frame=60, lines=["deserves better"])
    plain = element_box(Film(BRIEF), metrics, Film(BRIEF).by_id["s1.g2"], frame=60, lines=["deserves"])
    good = box == [90.0, 740.0, 1080.0, 860.0] and "s1.g2" in film.changed
    return good, plain == [90.0, 740.0, 1080.0, 860.0]


def check_arm_box():
    """ARM BOX: an unchanged element reads the arm's measured box; a patched one does not."""
    ctx = Ctx(None, Film(BRIEF), {}, {"boxes": {"s1.sub": {"115": [70, 990, 900, 1080]}}},
              None, "equals", ["S1"], set())
    good = measured_box(ctx, ctx.film.by_id["s1.sub"], 115) == [70.0, 990.0, 900.0, 1080.0]
    ctx.film = Film(BRIEF, {"text": {"s1.sub": "Made by hand."}})
    return good, measured_box(ctx, ctx.film.by_id["s1.sub"], 115) is not None


def check_arrivals_cut():
    """ARRIVALS: read from the scene's first frame, the list is [25]; the cut at 10 is not an arrival."""
    path = TESTDATA / "arrival_cut.mkv"
    if not path.exists():
        frames = []
        for i in range(40):
            f = np.zeros((1920, 1080), np.uint8)
            if i >= 10:
                f[1380:1610, 60:1020] = 80       # the scene cut at 10
            if i >= 25:
                f[1400:1500, 100:900] = 200      # an item arrives at 25
            frames.append(f)
        _write_video(path, frames, "gray")
    found = chat.arrivals(str(path), 10, 39, None)
    return list_ok(found, [25]), list_ok(found, [10, 25])


def check_exact_time():
    """TIME: 4.1 s is frame 123 and 1.0/30 s is frame 1 in exact arithmetic; plain floats give 122 and 0."""
    good = media.frame_of(4.1) == 123 and media.frame_of(1 / 30) == 1 and media.sample_of(19.25) == 924000
    return good, math.floor(4.1 * 30) == 123


def check_emit():
    """OUT: --out moves an earlier file aside and writes the new one; no --out leaves files alone."""
    out = TESTDATA / "emit.json"
    out.write_text("{}\n", encoding="utf-8")
    emit({"schema": SCHEMA, "results": []}, str(out))
    kept = list(TESTDATA.glob("emit.json.*.superseded"))
    good = bool(kept) and json.loads(out.read_text())["schema"] == SCHEMA
    for k in kept:
        (TESTDATA / "old").mkdir(exist_ok=True)
        k.rename(TESTDATA / "old" / k.name)
    return good, not out.exists()


CHECKS = [("T1", check_t1), ("T2", check_t2), ("T3", check_t3), ("T4", check_t4),
          ("T5", check_t5), ("T6", check_t6), ("U", check_u), ("PLATE", check_plate),
          ("YAW", check_yaw), ("PATCH", check_patch), ("PATCH_TEXT", check_patch_text),
          ("ARM_BOX", check_arm_box), ("ARRIVALS_CUT", check_arrivals_cut),
          ("TIME", check_exact_time), ("OUT", check_emit)]


def self_test():
    """Run one check per rule: a passing case and a failing case. Return the exit code."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name, fn in CHECKS:
        try:
            good, bad = fn()
        except Exception as exc:  # a crash is a failed check, shown with its cause
            print(f"{name} FAILED: {type(exc).__name__}: {exc}")
            failures += 1
            continue
        ok = bool(good) and not bool(bad)
        failures += 0 if ok else 1
        print(f"{name} {'ok' if ok else 'FAILED'}: passing case {'passes' if good else 'fails'}, "
              f"failing case {'fails' if not bad else 'passes'}")
    print(f"self-test: {len(CHECKS) - failures} of {len(CHECKS)} rules ok")
    return 0 if failures == 0 else 1


def main(argv=None):
    """Entry point. Return the exit code."""
    argv = sys.argv[1:] if argv is None else argv
    if "--self-test" in argv:
        return self_test()
    args = parse_args(argv)
    try:
        out = run(args)
    except (BadInput, FileNotFoundError, KeyError) as exc:
        print(f"score_base: bad input: {exc}", file=sys.stderr)
        return 2
    except Exception:
        print("score_base: internal error", file=sys.stderr)
        traceback.print_exc()
        return 3
    emit(out, args.out)
    log(f"wrote {args.out or 'stdout'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
