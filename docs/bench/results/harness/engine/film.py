"""Machine model of docs/bench/film-engine.md: events, sounds, pinned strings with crops, element boxes and paths.

Everything here follows from the frozen spec's blocks and formulas. Scorers import it; spec_render.py draws from it.
"""
import math
import sys
from pathlib import Path

from PIL import ImageFont

REPO = Path(__file__).resolve().parents[2]
BENCH = REPO / "bench"
sys.path.insert(0, str(BENCH / "scripts"))
from benchlib import spec  # noqa: E402

SPEC = REPO / "docs" / "bench" / "film-engine.md"
ASSETS = BENCH / "assets-engine"
FPS, W, H = 30, 1080, 1920
CONST = spec.load(SPEC, "film-constants")
COL = {r["name"]: r["hex"] for r in spec.load(SPEC, "film-colours")}
EVENTS = spec.load(SPEC, "film-events")
S4 = spec.load(SPEC, "film-s4")
SFX = {r["name"]: r["file"] for r in spec.load(SPEC, "film-sfx-assets")}
NAMES = ["Intake", "Compression", "Power", "Exhaust"]
FONTS = {400: "Inter-Regular.ttf", 600: "Inter-SemiBold.ttf", 800: "Inter-ExtraBold.ttf"}
LABELS = ["s2.l_piston", "s2.l_rod", "s2.l_crank", "s2.l_intake", "s2.l_exhaust", "s2.l_spark"]


def font(weight, size):
    return ImageFont.truetype(str(ASSETS / "fonts" / FONTS[weight]), size)


def outcubic(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def scene_of(f):
    return next(s for s, (a, b) in CONST["scenes"].items() if a <= f <= b)


# --- 2D cutaway (F6) ---
def theta2d(f):
    return 2 * (f - 180) if f < 600 else 6 * (f - 600)


def kin(th):
    r = math.radians(th)
    px, py = 540 + 110 * math.sin(r), 1380 - 110 * math.cos(r)
    yp = 1380 - (110 * math.cos(r) + math.sqrt(352 ** 2 - (110 * math.sin(r)) ** 2))
    c = th % 720
    li = 40 * math.sin(math.radians(c)) if 0 <= c <= 180 else 0.0
    le = 40 * math.sin(math.radians(c - 540)) if 540 <= c <= 720 else 0.0
    return {"P": (px, py), "yp": yp, "Li": li, "Le": le, "n": int(c // 180), "c": c}


def label_geom(lid, f):
    """Return (anchor, plate centre) of an S2 label at frame f."""
    k = kin(theta2d(f))
    px, py = k["P"]
    if lid == "s2.l_piston":
        a = (698, k["yp"] - 15); return a, (a[0] + 190, a[1])
    if lid == "s2.l_rod":
        a = ((540 + px) / 2, (k["yp"] + py) / 2); return a, (180, a[1])
    if lid == "s2.l_crank":
        a = (px, py); return a, (a[0] + 190, a[1])
    if lid == "s2.l_intake":
        return (415, 761 + k["Li"]), (200, 520)
    if lid == "s2.l_exhaust":
        return (665, 761 + k["Le"]), (880, 520)
    if lid == "s2.l_spark":
        return (540, 620), (540, 420)
    raise KeyError(lid)


def plate_box(centre, pad=0):
    x, y = centre
    return [x - 150 - pad, y - 32 - pad, x + 150 + pad, y + 32 + pad]


# --- 3D (F8) ---
def project(p):
    cam = S4["camera"]["position"]; b = S4["basis"]; fpx = S4["focal_px"]
    rel = [p[i] - cam[i] for i in range(3)]
    dot = lambda v: sum(rel[i] * v[i] for i in range(3))
    z = dot(b["forward"])
    return 540 + fpx * dot(b["right"]) / z, 960 - fpx * dot(b["up"]) / z


def plate_centre_3d(k, f):
    x = (-1.5, -0.5, 0.5, 1.5)[k - 1]
    a = math.radians(6 * (f - 900) - S4["cycle_offset_deg"][str(k)])
    y = 0.25 * math.cos(a) + math.sqrt(0.8 ** 2 - (0.25 * math.sin(a)) ** 2)
    return project((x, y + 0.73, 0.0))


# --- P-V (F9) ---
def pv(th, ratio=10.0, peak=3.0):
    def ypin(t):
        r = math.radians(t)
        return 0.25 * math.cos(r) + math.sqrt(0.64 - (0.25 * math.sin(r)) ** 2)
    x = (ypin(th) - ypin(180)) / (ypin(0) - ypin(180))
    v = 1 + (ratio - 1) * (1 - x)
    c = th % 720
    p_tdc = ratio ** 1.4 * peak
    if c < 180: p = 1.0
    elif c < 360: p = (ratio / v) ** 1.4
    elif c < 540: p = p_tdc * v ** -1.4
    else: p = 1.0
    return v, p


def pv_screen(th, **kw):
    v, p = pv(th, **kw)
    return 150 + 73.636 * v, 1500 - 12.5 * p


def dot_s5(f):
    return pv_screen(3 * (f - 1290))


# --- S6 (F10) ---
def rpm(f):
    if f < 1590: return 800
    if f >= 1680: return 3000
    return round(800 + 2200 * outcubic((f - 1590) / 90))


# --- sounds (F4, F5, F7, F8) ---
def sounds():
    """Return every sound as (frame, asset name, level, source id), the bed excluded."""
    out = []
    for e in EVENTS:
        s, lv = e["sfx"], e["level"]
        if s in SFX and lv:
            out.append((int(e["first"]), s, float(lv), e["id"]))
    out += [(a, "tick", 0.30, "s3.stroke") for a in range(600, 871, 30)]
    for a, _k in S4["firings"]:
        out += [(a, "click_b", 0.50, "s4.fire"), (a, "impact", 0.30, "s4.fire")]
    return sorted(out)


# --- text boxes and pins (F11) ---
def parse_font(s):
    w, size, lh = (int(v) for v in s.split("/"))
    return w, size, lh


def text_box(text, fnt, geom, pad=14):
    """Box of a text row from its geometry `L<x> T<y>` or `C<x> T<y>`."""
    w, size, lh = parse_font(fnt)
    lines = text.split("|")
    width = max(font(w, size).getlength(l) for l in lines)
    kind, rest = geom[0], geom[1:].split(" T")
    x, y = float(rest[0]), float(rest[1])
    x0 = x if kind == "L" else x - width / 2
    return clip([x0 - pad, y - pad, x0 + width + pad, y + lh * len(lines) + pad])


def clip(b):
    """Clip a box to the frame with even origin and even size (ffmpeg crops yuv420 to even sizes)."""
    x0, y0 = int(max(0, b[0])) // 2 * 2, int(max(0, b[1])) // 2 * 2
    x1, y1 = int(min(W, math.ceil(b[2]))), int(min(H, math.ceil(b[3])))
    x1 -= (x1 - x0) % 2
    y1 -= (y1 - y0) % 2
    return [x0, y0, x1, y1]


def row(eid):
    return next(e for e in EVENTS if e["id"] == eid)


def default_frames(first, last):
    return sorted({first + 10, (first + last) // 2, last - 2})


def pins():
    """Return pinned strings as dicts {id, text, frame, box} for rule T1."""
    out = []
    for e in EVENTS:
        first, last = int(e["first"]), int(e["last"])
        if e["kind"] == "text":
            box = text_box(e["text"], e["font"], e["geometry"])
            for f in default_frames(first, last):
                out.append({"id": e["id"], "text": e["text"].replace("|", " "), "frame": f, "box": box})
        elif e["kind"] == "label":
            for f in default_frames(first, last):
                out.append({"id": e["id"], "text": e["text"], "frame": f, "box": clip(plate_box(label_geom(e["id"], f)[1], 4))})
    sb = text_box("Compression", "800/80/96", "C540 T260")
    for a in range(600, 871, 30):
        out.append({"id": "s3.stroke", "text": NAMES[(a - 600) // 30 % 4], "frame": a + 15, "box": sb})
    sb5 = text_box("Compression", "600/48/58", "C540 T1660")
    for i, a in enumerate(range(1290, 1471, 60)):
        out.append({"id": "s5.stroke", "text": NAMES[i], "frame": a + 30, "box": sb5})
    for i, x in enumerate((60, 304, 548, 792)):
        for f in (610, 750, 897):
            out.append({"id": f"s3.chip{i + 1}", "text": NAMES[i], "frame": f, "box": [x, 1560, x + 228, 1632]})
    for f in (945, 1095, 1245):
        for k in (1, 2, 3, 4):
            cx, cy = plate_centre_3d(k, f)
            out.append({"id": f"s4.plate{k}", "text": str(k), "frame": f, "box": clip([cx - 40, cy - 40, cx + 40, cy + 40])})
    cb = text_box("3,000", "800/150/170", "C540 T780", pad=16)
    out.append({"id": "s6.counter", "text": "800", "frame": 1580, "box": cb})
    for f in (1700, 1760, 1797):
        out.append({"id": "s6.counter", "text": "3,000", "frame": f, "box": cb})
    return out


def presence_items():
    """Elements whose first frame rule T2 tests: (id, first, colour, box_fn(f))."""
    items = []
    for e in EVENTS:
        first = int(e["first"])
        if first == CONST["scenes"][e["scene"]][0]:
            continue  # comes with the cut; the cut itself is tested
        if e["kind"] == "text":
            box = text_box(e["text"], e["font"], e["geometry"], pad=4)
            items.append((e["id"], first, e["colour"], lambda f, b=box: b))
        elif e["kind"] == "label":
            items.append((e["id"], first, "paper", lambda f, i=e["id"]: clip(plate_box(label_geom(i, f)[1]))))
        elif e["kind"] == "spark":
            items.append((e["id"], first, "accent", lambda f: [510, 760, 570, 820]))
        elif e["kind"] == "counter":
            items.append((e["id"], first, "paper", lambda f: text_box("800", "800/150/170", "C540 T780", pad=4)))
    return items


PATHS = {
    "s2.crank_plate": (315, 599, "paper", lambda f: label_geom("s2.l_crank", f)[1], (210, 92)),
    "s2.piston_plate": (225, 599, "paper", lambda f: label_geom("s2.l_piston", f)[1], (210, 92)),
    "s4.plate1": (900, 1259, "paper|accent", lambda f: plate_centre_3d(1, f), (60, 60)),
    "s5.dot": (1290, 1529, "accent", dot_s5, (40, 40)),
}
