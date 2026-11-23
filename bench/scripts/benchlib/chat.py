"""Chat list measures for S2: bubble location, text padding and list arrivals (F6, A7, A8)."""
import json
from pathlib import Path

import cv2
import numpy as np

from benchlib import media, ocr, vis

# Film constants of F3 and F6, used when no arm is given (block A, rubric A8).
FILM_VIEWPORT = [60, 420, 1020, 1610]
FILM_SENT = "#15803F"
FILM_RECV = "#C9D8F5"
ARRIVAL_ZONE = [60, 1380, 1020, 1610]
MIN_BUBBLE_PX = 8000


def _arm_dict(arm):
    """Return the arm's JSON as a dict from a dict or a path."""
    if isinstance(arm, (str, Path)):
        return json.loads(Path(arm).read_text(encoding="utf-8"))
    return arm


def locate(rgb, arm):
    """Return every bubble of at least 8,000 px as `{box, side}`, sorted top to bottom.

    The crop is the arm's chat viewport (`chat.viewport`), and the colours are
    `chat.sent_rgb` and `chat.recv_rgb`. With `arm=None` the film's viewport
    and colours are used. Each colour is masked, closed with a 9 by 9 kernel,
    and its components are read on their own. Boxes are in the coordinates of
    `rgb`.
    """
    if arm is None:
        viewport, sent, recv = FILM_VIEWPORT, FILM_SENT, FILM_RECV
    else:
        chat = _arm_dict(arm)["chat"]
        viewport, sent, recv = chat["viewport"], chat["sent_rgb"], chat["recv_rgb"]
    x0, y0, x1, y1 = viewport
    crop = np.asarray(rgb)[y0:y1, x0:x1]
    found = []
    for colour, side in ((sent, "sent"), (recv, "recv")):
        closed = vis._close(vis.mask(crop, colour)).astype(np.uint8)
        n, _labels, stats, _cent = cv2.connectedComponentsWithStats(closed, connectivity=8)
        for i in range(1, n):
            x, y, w, h, area = (int(v) for v in stats[i])
            if area >= MIN_BUBBLE_PX:
                found.append({"box": [x0 + x, y0 + y, x0 + x + w, y0 + y + h], "side": side})
    found.sort(key=lambda d: (d["box"][1], d["box"][0]))
    return found


def padding(rgb, bubble):
    """Return the distances from the bubble's box to the union of its OCR word boxes.

    `bubble` is `[x0, y0, x1, y1]` in the coordinates of `rgb`. The result is
    `{left, top, right, bottom}`, or None when OCR finds no word in the bubble.
    """
    bx0, by0, bx1, by1 = bubble
    crop = np.asarray(rgb)[by0:by1, bx0:bx1]
    words = ocr.words(crop)
    if not words:
        return None
    ux0 = min(w["box"][0] for w in words) + bx0
    uy0 = min(w["box"][1] for w in words) + by0
    ux1 = max(w["box"][2] for w in words) + bx0
    uy1 = max(w["box"][3] for w in words) + by0
    return {"left": ux0 - bx0, "top": uy0 - by0, "right": bx1 - ux1, "bottom": by1 - uy1}


def arrivals(path, first, last, arm):
    """Return the frames in `first` to `last` that are list arrivals (rubric A7).

    The zone is `ARRIVAL_ZONE`. A frame is an arrival when its mean absolute
    gray change from the frame before is at least 1.0 and each of the 10 frames
    before it changed by less than 1.0. Only frames from `first` on are read:
    `first` is the scene's first frame, so the hard cut into the scene is not
    an arrival, and frame `first` counts as unchanged. The `arm` argument does
    not change the zone, which A7 fixes.
    """
    diffs = change_series(path, first, last)
    out = []
    for f in range(first, last + 1):
        if diffs[f] < 1.0:
            continue
        if all(g in diffs and diffs[g] < 1.0 for g in range(f - 10, f)):
            out.append(f)
    return out


def change_series(path, first, last):
    """Return `{frame: mean absolute gray change in ARRIVAL_ZONE from the frame before}`.

    Frame `first` has no frame before it in the range, so its change is 0.
    """
    frames = list(media.frames(path, first, last, box=ARRIVAL_ZONE, gray=True))
    diffs = {}
    for k in range(len(frames)):
        diffs[first + k] = 0.0 if k == 0 else float(
            np.abs(frames[k].astype(np.float32) - frames[k - 1].astype(np.float32)).mean())
    return diffs


# ----- the rest layout of F6, for spec boxes of list items -------------------

BUBBLE_FONT = "400/46/60"
BUBBLE_GAP = 22
SEEN_GAP = 6
SEEN_H = 32
SEEN_FONT = "400/26/32"
LIST_BOTTOM = 1586
SENT_RIGHT = 984
RECV_LEFT = 96
TYPING_W, TYPING_H = 132, 84


def item_size(event, metrics):
    """Return (width, height) of one list item by F6, or None when the metrics lack a line."""
    kind = event["kind"]
    if kind == "typing":
        return TYPING_W, TYPING_H
    if event["id"].endswith(".seen") or kind == "text":
        adv = metrics["advance"].get(SEEN_FONT, {}).get(event["text_flat"])
        return None if adv is None else (float(adv), SEEN_H)
    adv = metrics["advance"].get(event.get("font") or BUBBLE_FONT, {})
    widths = [adv.get(line) for line in event["lines"]]
    if not widths or any(w is None for w in widths):
        return None
    return max(float(w) for w in widths) + 64, 60 * len(event["lines"]) + 52


def rest_boxes(rows, metrics, f):
    """Return `{id: [x0, y0, x1, y1]}` of the S2 list items at rest at frame `f` (F6).

    Items stack upward from y 1586 in order of arrival, with a gap of 22 px
    between bubbles and 6 px above `Seen`. Sent items and `Seen` are right-aligned
    at x 984, received items left-aligned at x 96. The boxes are the rest layout:
    during the 8 frames of a slide the drawn items sit lower. An item with no
    metrics for its lines gives no box, and the items above it give none either.
    """
    items = [e for e in rows if e["scene"] == "S2" and e["geometry"] == "list"
             and e["first"] <= f <= e["last"]]
    items.sort(key=lambda e: (e["first"], e["id"]))
    out = {}
    bottom = float(LIST_BOTTOM)
    below_is_seen = False
    for e in reversed(items):
        size = item_size(e, metrics)
        if size is None:
            break
        w, h = size
        if out:
            bottom -= SEEN_GAP if below_is_seen else BUBBLE_GAP
        top = bottom - h
        sent = e["kind"] == "bubble.sent" or e["kind"] == "text"
        x0 = SENT_RIGHT - w if sent else RECV_LEFT
        out[e["id"]] = [x0, top, x0 + w, bottom]
        bottom = top
        below_is_seen = e["kind"] == "text"
    return out
