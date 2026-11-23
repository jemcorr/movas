#!/usr/bin/env python3
"""Block B of the alt-bench (harness S13): measure one arm's reference-render boxes and test parity.

Reads the arm's reference render, measures every pinned element's box at its
sample frames, its parity frames and its first frame, stores the boxes and the
chat colours in the arm JSON, then tests parity (rubric 1.6) at the 12 parity
frames. Writes `parity.json` and `parity-sheet.png` to the output folder.

Exit codes: 0 the script ran (rule results are in the JSON), 2 bad input,
3 internal error. `--self-test` exits 0 when every check passes.
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import benchlib
from benchlib import chat, media, ocr, spec, vis

import score_base as sb

STORE_GROW = 12          # boxes are stored grown by this many px
SEARCH_GROW = 48         # text is searched inside the spec box grown by this many px
PARITY_PX = 24.0         # rubric 1.6 centre tolerance
COLOUR_TOL = 28          # colour match tolerance per channel (vis.mask default)
MIN_COLOUR_PX = 20       # fewest pixels that give a rendered colour
VIEWPORT = [60, 420, 1020, 1610]   # film F6, the chat viewport
CHAT_FRAME = 590         # frame where the chat hues are measured (rubric A1)
S2B1_LAST = 524          # film F7: s2.b1 is read only up to this frame
FILL_KINDS = {"rect", "bar", "chip", "button"}
BUBBLE_KINDS = {"bubble.sent", "bubble.recv"}
SKIP_KINDS = {"sound", "counter", "typing", "model", "circle"}
TYPING_SIZE = (132, 84)  # film F6, the typing indicator; excluded from bubbles


class BadInput(Exception):
    """A file or argument is missing or malformed. Exit 2."""


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def read_json(path):
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"missing file: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BadInput(f"not JSON: {p}: {exc}")


def write_json(path, obj):
    """Write a record. One already there is moved aside first (`benchlib.supersede`, ruling 4)."""
    benchlib.supersede(Path(path))
    Path(path).write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


# ---- geometry -------------------------------------------------------------

def grow(box, n):
    x0, y0, x1, y1 = box
    return [x0 - n, y0 - n, x1 + n, y1 + n]


def ints(box):
    return [int(round(v)) for v in box]


def clip(box, w, h):
    x0, y0, x1, y1 = ints(box)
    return [max(0, x0), max(0, y0), min(w, x1), min(h, y1)]


def sub(rgb, box):
    x0, y0, x1, y1 = box
    return np.ascontiguousarray(np.asarray(rgb)[y0:y1, x0:x1])


def centre(box):
    return (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0


def centre_gap(a, b):
    ax, ay = centre(a)
    bx, by = centre(b)
    return math.hypot(ax - bx, ay - by)


# ---- rules ----------------------------------------------------------------

def read_ok(ocr_text, pinned):
    """P1: the pinned string reads in the OCR text, after NFC and whitespace normalisation."""
    return ocr.norm(pinned) in ocr.norm(ocr_text)


def centre_ok(gap):
    """P2: the box centre is within 24 px of the reference centre."""
    return gap <= PARITY_PX


# ---- measures -------------------------------------------------------------

def mode_colour(rgb, hexcol, box):
    """Return the most frequent exact RGB among pixels within tolerance of `hexcol` in `box`."""
    part = sub(rgb, box)
    m = vis.mask(part, hexcol, tol=COLOUR_TOL)
    if int(m.sum()) < MIN_COLOUR_PX:
        return None
    vals, counts = np.unique(part[m], axis=0, return_counts=True)
    return [int(c) for c in vals[int(np.argmax(counts))]]


def fill_box(rgb, rendered, search):
    """Return the box of the largest component of the rendered fill inside `search`, full-frame."""
    part = sub(rgb, search)
    bb = vis.bbox(vis.mask(part, rendered, tol=COLOUR_TOL))
    if bb is None:
        return None
    return [bb[0] + search[0], bb[1] + search[1], bb[2] + search[0], bb[3] + search[1]]


def ocr_union(part):
    """Return (union box in `part` coordinates or None, OCR text of `part`)."""
    words = ocr.words(part)
    if not words:
        return None, ""
    box = [min(w["box"][0] for w in words), min(w["box"][1] for w in words),
           max(w["box"][2] for w in words), max(w["box"][3] for w in words)]
    return box, " ".join(w["text"] for w in words)


def circular_mean(hues):
    vals = [h for h in hues if h is not None]
    if not vals:
        return None
    rad = np.deg2rad(vals)
    mean = math.degrees(math.atan2(np.sin(rad).mean(), np.cos(rad).mean()))
    return float(mean % 360.0)


def bubbles_at(rgb, view, f, typing_spans):
    """Return the bubbles chat.locate finds at frame f, minus the typing indicator."""
    keep = []
    for d in chat.locate(rgb, view):
        x0, y0, x1, y1 = d["box"]
        in_typing = any(a <= f <= b for a, b in typing_spans)
        if (in_typing and d["side"] == "recv"
                and abs((x1 - x0) - TYPING_SIZE[0]) <= 2 and abs((y1 - y0) - TYPING_SIZE[1]) <= 2):
            continue
        keep.append(d)
    return keep


def map_bubbles(located, arrived):
    """Map located bubbles (top to bottom) to arrived ids (oldest first), bottom-aligned.

    Returns ({id: box or None}, detail). A located bubble whose side differs
    from the expected side, or more bubbles than arrived, maps to None for all.
    """
    out = {bid: None for bid, _side in arrived}
    m, n = len(located), len(arrived)
    if m > n:
        return out, f"found {m} bubbles for {n} arrived"
    for k in range(m):
        bid, side = arrived[n - 1 - k]
        loc = located[m - 1 - k]
        if loc["side"] != side:
            return {bid2: None for bid2, _ in arrived}, f"{bid}: found {loc['side']}, expected {side}"
        out[bid] = loc["box"]
    return out, ""


def spec_at(el, f):
    """Return the film's box of an element at frame `f`: its fixed spec box, or the per-frame
    box of S09 (label plate, `Seen`, counter value, wall tile), or None."""
    if el["spec"] is not None:
        return el["spec"]
    fn = el.get("spec_fn")
    return fn(f) if fn else None


def measure_el(el, rgb, W, H, bmap, want_text, f=None):
    """Return (box or None, OCR text or None) of one element at the frame in `rgb`."""
    if el["mode"] == "bubble":
        box = bmap.get(el["id"])
        text = None
        if want_text and box is not None:
            _b, text = ocr_union(sub(rgb, box))
        return box, text
    ref = spec_at(el, f)
    if ref is None:
        return None, None
    search = clip(grow(ref, SEARCH_GROW), W, H)
    if el["mode"] == "text":
        ub, text = ocr_union(sub(rgb, search))
        if ub is None:
            return None, text
        return [ub[0] + search[0], ub[1] + search[1], ub[2] + search[0], ub[3] + search[1]], text
    box = None
    if el["rendered"] is not None:
        box = fill_box(rgb, el["rendered"], search)
    text = None
    if want_text:
        _b, text = ocr_union(sub(rgb, search))
    return box, text


def make_thumb(rgb, boxes, f):
    img = Image.fromarray(np.ascontiguousarray(rgb)).resize((270, 480))
    d = ImageDraw.Draw(img)
    for _eid, box in boxes:
        if box is not None:
            d.rectangle([box[0] * 0.25, box[1] * 0.25, box[2] * 0.25, box[3] * 0.25],
                        outline=(255, 0, 0))
    d.text((4, 4), f"frame {f}", fill=(255, 255, 0))
    return img


def write_sheet(thumbs, parity, path):
    cw, ch, cols = 270, 480, 6
    rows = math.ceil(len(parity) / cols)
    sheet = Image.new("RGB", (cols * cw, rows * ch), (40, 40, 40))
    for i, f in enumerate(parity):
        sheet.paste(thumbs[f], ((i % cols) * cw, (i // cols) * ch))
    sheet.save(path)


# ---- the run --------------------------------------------------------------

def per_frame_elements(film_md, events, pins, metrics, parity, n_frames):
    """Return the text elements whose box the film gives per frame, as S09 reads them.

    One element per counter value (its pin frames, the value's own box), one per
    wall tile message (its F7 frames, the F9 tile formula), and the label plate
    and `Seen` (projection and rest layout). Their `spec_fn(f)` is S09's box at `f`.
    """
    by_id = {e["id"]: e for e in events}
    wanted = [p for p in pins if p["id"].startswith("s5.tile.") or p["id"] in PER_FRAME_IDS
              or (p["id"] in by_id and by_id[p["id"]]["kind"] == "counter")]
    if not wanted:
        return []
    try:
        film = sb.Film(film_md)
    except KeyError as exc:
        raise BadInput(f"film markdown lacks {exc}, which the per-frame boxes of "
                       f"{sorted({p['id'] for p in wanted})[:4]} need")
    ctx = sb.Ctx(None, film, metrics, None, 0, "equals", None, "")
    out = []

    def element(eid, text, frames, fn, colour):
        frames = sorted({f for f in frames if 0 <= f < n_frames})
        return {"id": eid, "mode": "text", "kind": "text", "colour": colour, "name": None,
                "hex": None, "first": min(frames) if frames else 0, "last": max(frames) if frames else 0,
                "spec": None, "spec_fn": fn, "text": text, "frames": frames,
                "rend": min(frames) if frames else 0, "rendered": None}

    for p in pins:
        e = by_id.get(p["id"])
        if p["id"].startswith("s5.tile."):
            out.append(element(p["id"], p["text"], p["frames"],
                               lambda f, p=p: sb.tile_boxes(ctx, p, f)[0], "ink_text"))
        elif e is not None and e["kind"] == "counter":
            frames = set(p["frames"]) | {f for f in parity if f in p["frames"]}
            out.append(element(p["id"], p["text"], frames,
                               lambda f, e=e, p=p: sb.element_box(film, metrics, e, f, lines=p["lines"]),
                               e["colour"]))
        elif e is not None and p["id"] in ("s4.label", "s2.seen"):
            frames = set(p["frames"]) | {f for f in parity if e["first"] <= f <= e["last"]} | {e["first"]}
            out.append(element(p["id"], p["text"], frames,
                               lambda f, e=e: sb.element_box(film, metrics, e, f), e["colour"]))
    return out


PER_FRAME_IDS = ("s4.label", "s2.seen")
SLIDE_FRAMES = 8         # film F6: a list item's slide lasts 8 frames


def sliding(events, f):
    """True when a list item arrived within the last 8 frames, so the list is not at rest (F6)."""
    return any(e["scene"] == "S2" and e["geometry"] == "list" and e["first"] < f < e["first"] + SLIDE_FRAMES
               for e in events)


def build_elements(events, pins, colour_hex, metrics, parity, n_frames, notes):
    pin_frames = {}
    for p in pins:
        pin_frames.setdefault(p["id"], set()).update(p["frames"])
    els = []
    for e in events:
        kind, eid = e["kind"], e["id"]
        if kind in SKIP_KINDS or eid in PER_FRAME_IDS:
            continue
        if kind in BUBBLE_KINDS:
            mode = "bubble"
        elif kind in FILL_KINDS:
            mode = "fill"
        elif e["text"]:
            mode = "text"
        else:
            continue
        first, last = e["first"], e["last"]
        spec_box = None
        if mode != "bubble":
            spec_box = spec.spec_box(e, metrics)
            if spec_box is None:
                notes.append({"id": eid, "frame": None,
                              "reason": f"no spec box for geometry '{e['geometry']}'"})
                continue
        name, hexcol = None, None
        if mode == "fill":
            name = e["colour"].split(" on ")[-1].strip()
            if name not in colour_hex:
                raise BadInput(f"{eid}: colour '{name}' is not in film-colours")
            hexcol = colour_hex[name]
        if mode == "bubble":
            name = e["colour"]
            if name not in colour_hex:
                raise BadInput(f"{eid}: colour '{name}' is not in film-colours")
            hexcol = colour_hex[name]
        sample = pin_frames.get(eid) or {first + 10, (first + last) // 2, last - 2}
        frames = {f for f in sample if 0 <= f < n_frames}
        frames |= {f for f in parity if first <= f <= last and f < n_frames}
        if 0 <= first < n_frames:
            frames.add(first)
        frames = sorted(frames)
        rend = max([f for f in frames if f <= last] or [first])
        els.append({
            "id": eid, "mode": mode, "kind": kind, "colour": e["colour"], "name": name,
            "hex": hexcol, "first": first, "last": last,
            "spec": spec_box, "text": e["text_flat"] if e["text"] else None,
            "frames": frames, "rend": rend, "rendered": None,
        })
    return els


def run(args):
    for name in ("arm_json", "render", "film_md", "metrics", "out_dir"):
        if not getattr(args, name):
            raise BadInput(f"--{name.replace('_', '-')} is required")
    arm = read_json(args.arm_json)
    arm_name = arm.get("arm") if isinstance(arm, dict) else None
    if not isinstance(arm_name, str) or not arm_name:
        raise BadInput("the arm JSON has no 'arm' name")
    movas_boxes = None
    if arm_name != "movas":
        if not args.movas_json:
            raise BadInput(f"arm {arm_name} needs --movas-json, the movas reference")
        movas_boxes = read_json(args.movas_json).get("boxes")
        if not isinstance(movas_boxes, dict):
            raise BadInput("the movas reference has no boxes; measure movas first")
    render, film = Path(args.render), Path(args.film_md)
    if not render.is_file():
        raise BadInput(f"missing render: {render}")
    if not film.is_file():
        raise BadInput(f"missing film markdown: {film}")
    metrics = read_json(args.metrics)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        constants = spec.load(film, "film-constants")
        colour_rows = spec.load(film, "film-colours")
        events = spec.events(film)
        pins = spec.pins(film)
    except (KeyError, ValueError) as exc:
        raise BadInput(f"film markdown: {exc}")
    parity = [int(f) for f in constants["parity_frames"]]
    colour_hex = {r["name"]: r["hex"] for r in colour_rows}

    info = media.probe(render)
    W, H, N = info["width"], info["height"], info["frames"]
    if N <= 0 or max(parity + [CHAT_FRAME]) >= N:
        raise BadInput(f"render has {N} frames; parity and chat frames need {max(parity + [CHAT_FRAME]) + 1}")
    log(f"measure {arm_name}: render {W}x{H}, {N} frames")

    notes = []
    els = build_elements(events, pins, colour_hex, metrics, parity, N, notes)
    try:
        els += per_frame_elements(film, events, pins, metrics, parity, N)
    except KeyError as exc:
        raise BadInput(f"text metrics lack {exc} for a per-frame box")
    bubbles = sorted([el for el in els if el["mode"] == "bubble"],
                     key=lambda el: (el["first"], el["id"]))

    # Colours as the render shows them: pre-pass on the frames that hold them.
    cache = {}

    def frame_at(f):
        if f not in cache:
            cache[f] = next(media.frames(render, f, f))
        return cache[f]

    chat_rgb = frame_at(CHAT_FRAME)
    sent_rgb = mode_colour(chat_rgb, colour_hex["sent"], VIEWPORT)
    recv_rgb = mode_colour(chat_rgb, colour_hex["recv"], VIEWPORT)
    for el in els:
        if el["mode"] == "fill":
            el["rendered"] = mode_colour(frame_at(el["rend"]), el["hex"], clip(el["spec"], W, H))
    paper_el = next((el for el in els if el["mode"] == "text" and el["colour"] == "paper"
                     and el["spec"] is not None), None)
    paper_rgb = None
    if paper_el is not None:
        paper_rgb = mode_colour(frame_at(paper_el["rend"]), colour_hex["paper"],
                                clip(paper_el["spec"], W, H))
    bar_el = next((el for el in els if el["mode"] == "fill" and el["name"] == "bar"), None)
    accent_el = next((el for el in els if el["mode"] == "fill" and el["name"] == "accent"), None)
    colours = {
        "accent": accent_el["rendered"] if accent_el else None,
        "bar": bar_el["rendered"] if bar_el else None,
        "paper": paper_rgb,
    }
    chat_ok = sent_rgb is not None and recv_rgb is not None
    view = {"chat": {"viewport": VIEWPORT, "sent_rgb": sent_rgb, "recv_rgb": recv_rgb}}
    typing_spans = [(e["first"], e["last"]) for e in events if e["kind"] == "typing"]
    log(f"colours: sent {sent_rgb} recv {recv_rgb}")

    # Pass 2: measure every element at its frames, in frame order.
    parity_set = set(parity)
    needed = set(parity) | {CHAT_FRAME}
    for el in els:
        needed |= set(el["frames"])
    boxes_out = {}
    checks = []
    not_checked = list(notes)
    thumbs = {}
    sent_hue = recv_hue = None
    lo, hi = min(needed), max(needed)
    f_now = lo
    for arr in media.frames(render, lo, hi):
        f, rgb = f_now, arr
        f_now += 1
        if f not in needed:
            continue
        bmap, bdetail = {}, ""
        if not chat_ok:
            bdetail = "chat colours not measured"
        elif f == CHAT_FRAME or any(el["mode"] == "bubble" and f in el["frames"] for el in els):
            located = bubbles_at(rgb, view, f, typing_spans)
            arrived = [(el["id"], el["colour"]) for el in bubbles if el["first"] <= f]
            bmap, bdetail = map_bubbles(located, arrived)
            if f == CHAT_FRAME:
                hues = {"sent": [], "recv": []}
                for d in located:
                    part = sub(rgb, d["box"])
                    hues[d["side"]].append(vis.hue(part, vis.mask(part, sent_rgb if d["side"] == "sent" else recv_rgb)))
                sent_hue = circular_mean(hues["sent"])
                recv_hue = circular_mean(hues["recv"])
        frame_boxes = []
        is_parity = f in parity_set
        for el in els:
            if f not in el["frames"]:
                continue
            want = is_parity and el["text"] is not None
            box, text = measure_el(el, rgb, W, H, bmap, want, f)
            if el["mode"] == "bubble" and box is None and bdetail:
                log(f"frame {f}: {bdetail}")
            boxes_out.setdefault(el["id"], {})[str(f)] = ints(grow(box, STORE_GROW)) if box else None
            frame_boxes.append((el["id"], box))
            if is_parity and el["text"] is not None:
                if el["id"] == "s2.b1" and f > S2B1_LAST:
                    not_checked.append({"id": el["id"], "frame": f,
                                        "reason": "film F7: s2.b1 is read only up to frame 524"})
                else:
                    ok = text is not None and read_ok(text, el["text"])
                    checks.append({"rule": "P1", "id": el["id"], "frame": f, "pass": bool(ok),
                                   "measured": text or "", "expected": el["text"],
                                   "detail": "" if ok else "pinned string does not read"})
            if is_parity:
                if el["mode"] == "bubble" and movas_boxes is None and sliding(events, f):
                    not_checked.append({"id": el["id"], "frame": f,
                                        "reason": "list slide in progress: F6 gives the rest layout only"})
                    continue
                if el["mode"] == "bubble" and movas_boxes is None:
                    ref = chat.rest_boxes(events, metrics, f).get(el["id"])
                    ref_src = "F6 rest layout box"
                    if ref is None:
                        not_checked.append({"id": el["id"], "frame": f,
                                            "reason": "text metrics lack a line of this list item "
                                                      "or one below it, so F6 gives no rest box"})
                        continue
                elif movas_boxes is None:
                    ref = spec_at(el, f)
                    ref_src = "spec box"
                else:
                    ref = movas_boxes.get(el["id"], {}).get(str(f))
                    ref_src = "movas reference box"
                if box is None or ref is None:
                    checks.append({"rule": "P2", "id": el["id"], "frame": f, "pass": False,
                                   "measured": None, "expected": PARITY_PX,
                                   "detail": f"no box to compare ({ref_src} or measured box missing)"})
                else:
                    gap = centre_gap(box, ref)
                    checks.append({"rule": "P2", "id": el["id"], "frame": f,
                                   "pass": bool(centre_ok(gap)), "measured": round(gap, 2),
                                   "expected": PARITY_PX, "detail": f"against {ref_src}"})
        if is_parity:
            thumbs[f] = make_thumb(rgb, frame_boxes, f)
            log(f"parity frame {f} done")

    # Results.
    rules = []
    for rule, label in (("P1", "every pinned string reads by OCR"),
                        ("P2", "every box centre within 24 px of the reference centre")):
        rows = [c for c in checks if c["rule"] == rule]
        failures = sum(1 for c in rows if not c["pass"])
        rules.append({"rule": rule, "pass": bool(rows) and failures == 0, "measured": failures,
                      "expected": 0, "detail": f"{label}; {len(rows)} checks, {failures} failing"})
    checks.sort(key=lambda c: (c["rule"], c["frame"], c["id"]))
    reference = "movas" if movas_boxes is not None else "spec"
    write_json(out_dir / "parity.json", {
        "arm": arm_name, "frames": parity, "reference": reference, "rules": rules,
        "checks": checks, "not_checked": not_checked,
    })
    write_sheet(thumbs, parity, out_dir / "parity-sheet.png")

    # Store the measurements in the arm JSON, keeping every other key.
    arm["boxes"] = boxes_out
    chat_dict = arm.get("chat") if isinstance(arm.get("chat"), dict) else {}
    chat_dict.update({
        "viewport": VIEWPORT, "sent_rgb": sent_rgb, "recv_rgb": recv_rgb,
        "sent_hue_deg": None if sent_hue is None else round(sent_hue, 2),
        "recv_hue_deg": None if recv_hue is None else round(recv_hue, 2),
    })
    arm["chat"] = chat_dict
    arm["colours"] = colours
    write_json(args.arm_json, arm)
    for rule in rules:
        log(f"{rule['rule']} {'PASS' if rule['pass'] else 'FAIL'}: {rule['detail']}")
    return 0


# ---- self-test ------------------------------------------------------------

INK, PAPER, CHAT_BG = (0x1B, 0x20, 0x30), (0xF5, 0xF6, 0xF7), (0xFF, 0xFF, 0xFF)
SENT_HEX, RECV_HEX, BAR_HEX, ACCENT_HEX = "#15803F", "#C9D8F5", "#4C7DF0", "#FFB020"
PAPER_HEX, INK_TEXT_HEX = "#F5F6F7", "#111418"

MINI_FILM = """# Mini film for the S13 self-test

```json film-constants
{"width": 1080, "height": 1920, "fps": 30, "frames": 600, "parity_frames": [30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 590]}
```

```csv film-colours
name,hex,hue_deg,use
ink,#1B2030,,background
chat_bg,#FFFFFF,,phone screen
paper,#F5F6F7,,light text
ink_text,#111418,,dark text
sent,#15803F,144,sent bubbles
recv,#C9D8F5,220,received bubbles
bar,#4C7DF0,222,chart bars
accent,#FFB020,39,accent
```

```csv film-events
id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level
s1.g1,S1,0,599,text,Your desk,800/96/120,paper,L90 T620,cut,,
s2.phone,S2,0,599,rect,,,chat_bg,60 900 960 700 r56,cut,,
s2.b1,S2,40,599,bubble.sent,Hi! Is the oak|lamp?,400/46/60,sent,list,slide,pop,0.60
s2.b2,S2,60,599,bubble.recv,Yes! In stock|again today.,400/46/60,recv,list,slide,pop,0.60
s3.title,S3,0,599,text,Orders this week,600/48/58,paper,L150 T440,cut,,
s3.bar1,S3,0,599,bar,,,bar,900 200 130 219,grow,,
s6.btn,S6,0,599,button,See the collection,800/46/56,ink_text on accent,240 1700 600 132 r66,pop,,
```

```json film-s5
{"column_x": [36, 294, 552, 810], "speed_px_per_frame": [-2, 3, -4, 5], "phase_px": [0, 108, 216, 54], "pitch": 378, "loop": 2268, "tiles": [[], [], [], []]}
```
"""


def _font(px):
    try:
        return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", px)
    except OSError:
        return ImageFont.load_default(size=px)


def _make_fixtures(dirp):
    """Write the mini film, its metrics, its render and the arm JSON files into `dirp`."""
    dirp.mkdir(parents=True, exist_ok=True)
    (dirp / "mini-film.md").write_text(MINI_FILM, encoding="utf-8")
    metrics = {"advance": {"800/96/120": {"Your desk": _font(96).getlength("Your desk")},
                           "600/48/58": {"Orders this week": _font(48).getlength("Orders this week")}}}
    write_json(dirp / "mini-metrics.json", metrics)
    base = Image.new("RGB", (1080, 1920), INK)
    d = ImageDraw.Draw(base)
    d.text((90, 620), "Your desk", font=_font(96), fill=PAPER)
    d.rectangle([60, 900, 1019, 1599], fill=CHAT_BG)
    d.rectangle([600, 1000, 959, 1171], fill=(0x15, 0x80, 0x3F))
    for i, line in enumerate(["Hi! Is the oak", "lamp?"]):
        d.text((632, 1026 + 60 * i), line, font=_font(46), fill=CHAT_BG)
    d.rectangle([96, 1200, 499, 1371], fill=(0xC9, 0xD8, 0xF5))
    for i, line in enumerate(["Yes! In stock", "again today."]):
        d.text((128, 1226 + 60 * i), line, font=_font(46), fill=(0x11, 0x14, 0x18))
    d.text((150, 440), "Orders this week", font=_font(48), fill=PAPER)
    d.rectangle([900, 200, 1029, 418], fill=(0x4C, 0x7D, 0xF0))
    d.rectangle([240, 1700, 839, 1831], fill=(0xFF, 0xB0, 0x20))
    d.text((300, 1738), "See the collection", font=_font(46), fill=(0x11, 0x14, 0x18))
    base.save(dirp / "base.png")
    mkv = dirp / "mini.mkv"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-framerate", "30",
                    "-i", str(dirp / "base.png"), "-frames:v", "600", "-c:v", "ffv1",
                    "-pix_fmt", "rgb24", str(mkv)], check=True, stdin=subprocess.DEVNULL)
    return mkv


def self_test():
    results = []

    def check(name, fn):
        try:
            ok, detail = fn()
        except Exception as exc:  # a check that raises fails
            ok, detail = False, f"raised {exc!r}"
        results.append(ok)
        print(("ok   " if ok else "FAIL ") + name + ("" if ok else f" :: {detail}"), flush=True)

    tmp = Path(benchlib.BENCH) / "scripts" / "testdata" / "S13"
    tmp.mkdir(parents=True, exist_ok=True)
    mkv = _make_fixtures(tmp)
    film = tmp / "mini-film.md"
    metrics = tmp / "mini-metrics.json"

    # Read rule P1: a rendered line reads; a different string does not.
    img = Image.new("RGB", (600, 200), INK)
    ImageDraw.Draw(img).text((20, 20), "Your desk", font=_font(96), fill=PAPER)
    read_text = ocr_union(np.asarray(img))[1]

    def t_read_pass():
        return read_ok(read_text, "Your desk"), f"OCR gave {read_text!r}"

    def t_read_fail():
        return (not read_ok(read_text, "Your bench")), "a wrong string read as present"

    check("P1 read, passing case: pinned string reads", t_read_pass)
    check("P1 read, failing case: wrong string does not read", t_read_fail)

    # Centre rule P2: 23 px passes, 25 px fails.
    check("P2 centre, passing case: 23 px apart",
          lambda: (centre_ok(centre_gap([0, 0, 10, 10], [23, 0, 33, 10])), "23 px failed"))
    check("P2 centre, failing case: 25 px apart",
          lambda: (not centre_ok(centre_gap([0, 0, 10, 10], [25, 0, 35, 10])), "25 px passed"))

    # Rendered colour: exact fill recovered; grey has no fill.
    green = np.zeros((100, 100, 3), np.uint8)
    green[:, :] = (0x15, 0x80, 0x3F)
    grey = np.full((100, 100, 3), 200, np.uint8)
    check("rendered colour, passing case: green fill read exactly",
          lambda: (mode_colour(green, SENT_HEX, [0, 0, 100, 100]) == [0x15, 0x80, 0x3F],
                   "not the exact fill"))
    check("rendered colour, failing case: grey has no sent fill",
          lambda: (mode_colour(grey, SENT_HEX, [0, 0, 100, 100]) is None, "grey counted as sent"))

    # Bubble mapping: two found for two arrived maps bottom-aligned; three for two fails.
    loc2 = [{"box": [0, 0, 1, 1], "side": "sent"}, {"box": [0, 5, 1, 6], "side": "recv"}]
    arr2 = [("s2.b1", "sent"), ("s2.b2", "recv")]
    check("bubble mapping, passing case: two found, two arrived",
          lambda: (map_bubbles(loc2, arr2)[0] == {"s2.b1": [0, 0, 1, 1], "s2.b2": [0, 5, 1, 6]},
                   "mapping differs"))
    loc3 = loc2 + [{"box": [0, 9, 1, 10], "side": "recv"}]
    check("bubble mapping, failing case: three found, two arrived",
          lambda: (all(v is None for v in map_bubbles(loc3, arr2)[0].values()), "mapped anyway"))

    # Chat hue (A1): the fill's hue; grey has none.
    green_crop = green[:20, :20]
    check("chat hue, passing case: sent fill hue near 144",
          lambda: (abs(vis.hue_dist(vis.hue(green_crop, vis.mask(green_crop, SENT_HEX)), 144.0)) <= 3.0,
                   "hue off"))
    grey_crop = grey[:20, :20]
    check("chat hue, failing case: grey fill has no hue",
          lambda: (vis.hue(grey_crop, vis.mask(grey_crop, (200, 200, 200))) is None, "grey has a hue"))
    check("circular mean wraps 350 and 10 to about 0",
          lambda: (abs(vis.hue_dist(circular_mean([350.0, 10.0]), 0.0)) <= 1.0, "no wrap"))

    # End to end on the mini film, with the movas reference.
    tdir = tmp / "movas"
    tdir.mkdir(exist_ok=True)
    movas_json = tdir / "movas.json"
    write_json(movas_json, {"arm": "movas"})

    def run_args(arm_json, out, movas=None):
        argv = ["--arm-json", str(arm_json), "--render", str(mkv), "--film-md", str(film),
                "--metrics", str(metrics), "--out-dir", str(out)]
        if movas is not None:
            argv += ["--movas-json", str(movas)]
        return argv

    cache = {}

    def e2e_movas():
        code = main(run_args(movas_json, tdir / "out"))
        par = json.loads((tdir / "out" / "parity.json").read_text())
        arm = json.loads(movas_json.read_text())
        cache["movas"] = arm
        rules = {r["rule"]: r["pass"] for r in par["rules"]}
        phone = arm["boxes"]["s2.phone"]["150"]
        want = [48, 888, 1032, 1612]
        close = all(abs(a - b) <= 2 for a, b in zip(phone, want))
        return (code == 0 and rules == {"P1": True, "P2": True} and close,
                f"code {code}, rules {rules}, phone box {phone}")

    check("end to end, movas: parity passes and the phone box is known", e2e_movas)

    alt_json = tdir / "alt.json"

    def e2e_alt_pass():
        write_json(alt_json, {"arm": "alt"})
        code = main(run_args(alt_json, tdir / "out-alt", movas_json))
        par = json.loads((tdir / "out-alt" / "parity.json").read_text())
        rules = {r["rule"]: r["pass"] for r in par["rules"]}
        return (code == 0 and rules == {"P1": True, "P2": True}, f"code {code}, rules {rules}")

    check("end to end, alt arm against movas: parity passes", e2e_alt_pass)

    def e2e_alt_fail():
        shifted = json.loads(movas_json.read_text())
        for eid, frames in shifted["boxes"].items():
            for f, box in frames.items():
                if box is not None:
                    frames[f] = [box[0] + 30, box[1], box[2] + 30, box[3]]
        shift_json = tdir / "movas-shifted.json"
        write_json(shift_json, shifted)
        write_json(alt_json, {"arm": "alt"})
        code = main(run_args(alt_json, tdir / "out-alt-fail", shift_json))
        par = json.loads((tdir / "out-alt-fail" / "parity.json").read_text())
        fails = [r for r in par["rules"] if r["rule"] == "P2"][0]["measured"]
        return (code == 0 and fails > 0, f"code {code}, P2 failures {fails}")

    check("end to end, alt arm against a 30 px shifted reference: P2 fails", e2e_alt_fail)

    def bad_input():
        write_json(alt_json, {"arm": "alt"})
        code = main(run_args(alt_json, tdir / "out-bad"))
        return (code == 2, f"exit {code}, expected 2 without --movas-json")

    check("bad input, arm without --movas-json: exit 2", bad_input)

    # Per-frame boxes on the bench film (todo S13): counter values, label plate, Seen, tiles.
    brief = Path(benchlib.BENCH).parent / "docs" / "bench" / "brief.md"

    class Adv(dict):
        def __missing__(self, key):
            return 20.0 * len(key)

    class Fonts(dict):
        def __missing__(self, key):
            self[key] = Adv()
            return self[key]

    stub = {"advance": Fonts()}

    def per_frame_pass():
        events, pins = spec.events(brief), spec.pins(brief)
        els = per_frame_elements(brief, events, pins, stub, [], 1800)
        by = {}
        for el in els:
            by.setdefault(el["id"], []).append(el)
        counter = {el["text"]: el for el in by.get("s3.counter", [])}
        c0 = spec_at(counter["0"], counter["0"]["frames"][0])
        c1 = spec_at(counter["1,284"], counter["1,284"]["frames"][0])
        label = by["s4.label"][0]
        moved = spec_at(label, 960) != spec_at(label, 1259)
        tile = next(el for k, v in by.items() if k.startswith("s5.tile.") for el in v)
        tile_moves = spec_at(tile, tile["frames"][0]) != spec_at(tile, tile["frames"][0] + 1)
        seen = spec_at(by["s2.seen"][0], 590)
        ok = (c0 is not None and c1 is not None and c1[2] - c1[0] > c0[2] - c0[0] and moved
              and tile_moves and seen is not None and abs(seen[2] - 984) < 1e-6)
        return ok, f"counter {c0} {c1}, label moves {moved}, tile moves {tile_moves}, seen {seen}"

    def per_frame_fail():
        bad = tmp / "no-s4-film.md"
        bad.write_text(brief.read_text(encoding="utf-8").replace("```json film-s4", "```json film-s4-gone"),
                       encoding="utf-8")
        try:
            per_frame_elements(bad, spec.events(bad), spec.pins(bad), stub, [], 1800)
            return False, "a film with no film-s4 gave per-frame boxes"
        except BadInput:
            return True, ""

    check("per-frame boxes, passing case: counter values, label, Seen and tiles", per_frame_pass)
    check("per-frame boxes, failing case: a film without film-s4 is bad input", per_frame_fail)
    s2 = [{"scene": "S2", "geometry": "list", "first": 300}]
    check("slide guard, passing case: rest from frame 308", lambda: (not sliding(s2, 308), "308 sliding"))
    check("slide guard, failing case: frame 304 is mid-slide", lambda: (sliding(s2, 304), "304 at rest"))

    passed = sum(results)
    print(f"self-test: {passed} of {len(results)} checks passed", flush=True)
    return 0 if passed == len(results) else 1


# ---- command line ---------------------------------------------------------

def main(argv):
    parser = argparse.ArgumentParser(description="Measure one arm's reference boxes and test parity (S13).")
    parser.add_argument("--arm-json", help="the arm's JSON; boxes and chat colours are written here")
    parser.add_argument("--render", help="the arm's reference render (mp4)")
    parser.add_argument("--film-md", help="the brief with the film blocks (brief.md)")
    parser.add_argument("--metrics", help="assets/text-metrics.json")
    parser.add_argument("--out-dir", help="folder for parity.json and parity-sheet.png")
    parser.add_argument("--movas-json", help="the movas arm JSON, the reference for every other arm")
    parser.add_argument("--self-test", action="store_true", help="run the self-test and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        try:
            return self_test()
        except Exception:
            log(traceback.format_exc())
            return 3
    try:
        return run(args)
    except BadInput as exc:
        log(f"bad input: {exc}")
        return 2
    except Exception:
        log(traceback.format_exc())
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
