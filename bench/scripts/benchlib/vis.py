"""Picture measures: frame changes, still runs, colour masks, SSIM and PSNR, shifts and flow."""
import math
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from benchlib import media

INK_RGB = (0x1B, 0x20, 0x30)


def _gray_u8(arr):
    """Return a full-range uint8 grey array from an RGB or grey array."""
    arr = np.asarray(arr)
    if arr.ndim == 3:
        return cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    return arr.astype(np.uint8)


def _hsv(rgb):
    """Return hue in degrees, saturation and value for an (n, 3) RGB uint8 array."""
    x = rgb.astype(np.float64) / 255.0
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    mx = x.max(axis=-1)
    mn = x.min(axis=-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.where(mx > 0, mx, 1.0), 0.0)
    safe = np.where(d > 0, d, 1.0)
    rc = (mx - r) / safe
    gc = (mx - g) / safe
    bc = (mx - b) / safe
    h = np.where(mx == r, bc - gc, np.where(mx == g, 2.0 + rc - bc, 4.0 + gc - rc))
    h = np.where(d > 0, (h / 6.0) % 1.0 * 360.0, 0.0)
    return h, s, mx


def hue(rgb, mask):
    """Return the circular mean hue in degrees of the masked pixels (rubric A1).

    Only pixels with HSV saturation of at least 0.10 and value of at least 0.2
    count. Returns None when fewer than 20% of the masked pixels count.
    """
    m = np.asarray(mask, dtype=bool)
    n = int(m.sum())
    if n == 0:
        return None
    h, s, v = _hsv(np.asarray(rgb)[m])
    keep = (s >= 0.10) & (v >= 0.2)
    if keep.sum() < 0.2 * n:
        return None
    rad = np.deg2rad(h[keep])
    mean = math.degrees(math.atan2(np.sin(rad).mean(), np.cos(rad).mean()))
    return mean % 360.0


def hue_dist(a, b):
    """Return the distance in degrees between two hues on the circle."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _frame_diffs(path, first, last):
    """Return the mean absolute full-range gray change of each frame from the frame before.

    Frame 0 has no frame before it, so its change is 0.
    """
    diffs = []
    prev = None
    for arr in media.frames(path, first, last, gray=True):
        cur = arr.astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(cur - prev).mean()))
        prev = cur
    return diffs


def still_pieces(path, onset_frames, thr=1.0, min_len=60):
    """Return the still pieces of `path` as `[first, last]` (rubric A3).

    A still run is a maximal run of frames whose change is under `thr`. Each
    run is cut at every frame of `onset_frames`, and that frame is dropped.
    Only pieces of `min_len` frames or more are returned.
    """
    info = media.probe(path)
    diffs = _frame_diffs(path, 0, info["frames"] - 1)
    onsets = {int(f) for f in onset_frames}
    pieces = []
    start = None
    for f, d in enumerate(diffs + [math.inf]):
        still = d < thr and f < len(diffs)
        if still and f not in onsets:
            if start is None:
                start = f
            continue
        if start is not None and f - 1 - start + 1 >= min_len:
            pieces.append([start, f - 1])
        start = None
    return pieces


def _parse_colour(colour):
    """Return an (r, g, b) tuple from a `#RRGGBB` string or a 3-item sequence."""
    if isinstance(colour, str):
        h = colour.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(v) for v in colour)


def first_visible(path, box, F, thr=4.0):
    """Return the first frame from F - 5 to F + 5 that differs from frame F - 6 inside `box`.

    The difference is the mean absolute gray difference, and it must be at
    least `thr`. Returns None when no frame in that range qualifies.
    """
    if F < 6:
        raise ValueError("F must be at least 6, so that frame F - 6 exists")
    frames = list(media.frames(path, F - 6, F + 5, box=box, gray=True))
    base = frames[0].astype(np.float32)
    for k in range(1, len(frames)):
        if float(np.abs(frames[k].astype(np.float32) - base).mean()) >= thr:
            return F - 6 + k
    return None


def mask(rgb, colour, tol=28):
    """Return the mask of pixels within `tol` of `colour` on every channel."""
    c = np.array(_parse_colour(colour), dtype=np.int16)
    arr = np.asarray(rgb).astype(np.int16)
    return np.all(np.abs(arr - c) <= tol, axis=-1)


def _close(m):
    """Morphologically close a boolean mask with a 9 by 9 kernel."""
    kernel = np.ones((9, 9), np.uint8)
    closed = cv2.morphologyEx(np.asarray(m, dtype=np.uint8) * 255, cv2.MORPH_CLOSE, kernel)
    return closed > 0


def bbox(mask_arr):
    """Return the box `[x0, y0, x1, y1]` of the largest component after a 9 by 9 close.

    Returns None when the mask holds no pixel.
    """
    closed = _close(mask_arr).astype(np.uint8)
    n, _labels, stats, _cent = cv2.connectedComponentsWithStats(closed, connectivity=8)
    if n <= 1:
        return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = (int(v) for v in stats[i][:4])
    return [x, y, x + w, y + h]


def _size(path):
    """Return (width, height) of the first video stream of `path`."""
    info = media.probe(path)
    return info["width"], info["height"]


def _stats_filter(a, b, first, last, name, value_re):
    """Run a two-input metric filter over frames first to last and return the per-frame values."""
    if _size(a) != _size(b):
        raise ValueError(f"frame sizes differ: {_size(a)} and {_size(b)}")
    chain = f"select='between(n,{first},{last})',setpts=PTS-STARTPTS"
    with tempfile.TemporaryDirectory() as tmp:
        stats = Path(tmp) / "stats.txt"
        graph = f"[0:v]{chain}[a];[1:v]{chain}[b];[a][b]{name}=stats_file={stats}"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(a), "-i", str(b),
                        "-lavfi", graph, "-f", "null", "-"],
                       check=True, capture_output=True, stdin=subprocess.DEVNULL)
        values = []
        for line in stats.read_text().splitlines():
            m = re.search(value_re + r":(\S+)", line)
            if m:
                values.append(float(m.group(1)))
    if len(values) != last - first + 1:
        raise ValueError(f"{name} gave {len(values)} values for frames {first} to {last}")
    return values


def ssim_frames(a, b, first, last):
    """Return the luma SSIM of frames first to last of `a` against `b`, in order.

    Sizes must match, and nothing is resized.
    """
    return _stats_filter(a, b, first, last, "ssim", r"\bY")


def psnr_frames(a, b, first, last):
    """Return the `psnr_avg` of frames first to last of `a` against `b`, in order.

    Identical frames give infinity. Sizes must match, and nothing is resized.
    """
    return _stats_filter(a, b, first, last, "psnr", r"psnr_avg")


def _gray32(arr):
    """Return a float32 grey array from an RGB or grey array, keeping float values."""
    arr = np.asarray(arr)
    if arr.ndim == 3:
        return cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    return arr.astype(np.float32)


def shift(a, b):
    """Return `(dx, dy)` of `b` against `a` by phase correlation with a Hanning window."""
    ga = _gray32(a)
    gb = _gray32(b)
    window = cv2.createHanningWindow((ga.shape[1], ga.shape[0]), cv2.CV_32F)
    (dx, dy), _response = cv2.phaseCorrelate(ga, gb, window)
    return float(dx), float(dy)


def smooth(series):
    """Return the T5 result of a per-frame series: `{pass, worst, frame}`.

    For each index with two neighbours on each side, the value may differ from
    the mean of those four neighbours by at most 2.0. `worst` is the largest
    deviation and `frame` its index (None when no index can be checked).
    """
    worst = 0.0
    frame = None
    ok = True
    for i in range(2, len(series) - 2):
        neighbours = (series[i - 2] + series[i - 1] + series[i + 1] + series[i + 2]) / 4.0
        dev = abs(series[i] - neighbours)
        if dev > worst or frame is None:
            worst, frame = dev, i
        if dev > 2.0:
            ok = False
    return {"pass": ok, "worst": float(worst), "frame": frame}


def flow_x(a, b, box):
    """Return the mean horizontal Farneback flow over the box pixels that differ from ink.

    `a` and `b` are RGB frames. The mask is the pixels of `a` inside `box` that
    differ from the background `INK_RGB` by more than 24 on any channel.
    Returns None when no pixel is in the mask.
    """
    x0, y0, x1, y1 = box
    flow = cv2.calcOpticalFlowFarneback(_gray_u8(a), _gray_u8(b), None,
                                        0.5, 3, 21, 3, 5, 1.1, 0)
    sub = np.asarray(a)[y0:y1, x0:x1].astype(np.int16)
    differs = np.any(np.abs(sub - np.array(INK_RGB, dtype=np.int16)) > 24, axis=-1)
    fx = flow[y0:y1, x0:x1, 0][differs]
    if fx.size == 0:
        return None
    return float(fx.mean())
