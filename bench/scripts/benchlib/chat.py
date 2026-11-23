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
    before it changed by less than 1.0. Frame 0 has no frame before, so its
    change is 0. The `arm` argument does not change the zone, which A7 fixes.
    """
    start = max(0, first - 11)
    zone = ARRIVAL_ZONE
    frames = list(media.frames(path, start, last, box=zone, gray=True))
    diffs = {}
    for k in range(len(frames)):
        if k == 0:
            diffs[start] = 0.0
        else:
            diffs[start + k] = float(np.abs(frames[k].astype(np.float32)
                                            - frames[k - 1].astype(np.float32)).mean())
    out = []
    for f in range(first, last + 1):
        if f not in diffs or diffs[f] < 1.0:
            continue
        if all(g in diffs and diffs[g] < 1.0 for g in range(f - 10, f)):
            out.append(f)
    return out
