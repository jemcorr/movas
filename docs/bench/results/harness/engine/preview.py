#!/usr/bin/env python3
"""Rough stills of docs/bench/film-engine.md drawn straight from its formulas (PIL, no 3D shading).

A spec check, not a reference cut: it shows that the pinned geometry fits and reads. Usage: preview.py <out.png>
"""
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

A = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FONTS = {400: "Inter-Regular.ttf", 600: "Inter-SemiBold.ttf", 800: "Inter-ExtraBold.ttf"}
COL = dict(ink="#1B2030", card="#262D40", block="#3A4258", steel="#B8C0CC", crank="#7F8AA0", paper="#F5F6F7",
           ink_text="#111418", mute="#9AA3B2", accent="#FFB020", fresh="#4C7DF0", burn="#FF5A36", exhaust="#6B7280")
NAMES = ["Intake", "Compression", "Power", "Exhaust"]
GAS = ["fresh", "fresh", "burn", "exhaust"]


def font(w, s): return ImageFont.truetype(str(A / FONTS[w]), s)


def text(d, s, w, size, col, x, y, centre=False):
    f = font(w, size)
    for i, line in enumerate(s.split("|")):
        lx = x - f.getlength(line) / 2 if centre else x
        d.text((lx, y + i * (size * 1.25)), line, font=f, fill=COL[col])


def outcubic(t): t = min(max(t, 0), 1); return 1 - (1 - t) ** 3


def cutaway(d, th, labels=False, spark=False):
    c = th % 720; n = int(c // 180)
    t = math.radians(th)
    P = (540 + 110 * math.sin(t), 1380 - 110 * math.cos(t))
    yp = 1380 - (110 * math.cos(t) + math.sqrt(352**2 - (110 * math.sin(t))**2))
    li = 40 * math.sin(math.radians(c)) if c <= 180 else 0
    le = 40 * math.sin(math.radians(c - 540)) if c >= 540 else 0
    d.rectangle([380, 768, 700, yp - 90], fill=COL[GAS[n]])
    d.rounded_rectangle([382, yp - 90, 698, yp + 60], 8, fill=COL["steel"])
    d.ellipse([400, 1240, 680, 1520], fill=COL["crank"])
    d.line([(540, yp), P], fill=COL["steel"], width=36)
    d.ellipse([P[0] - 22, P[1] - 22, P[0] + 22, P[1] + 22], fill=COL["steel"])
    d.ellipse([524, 1364, 556, 1396], fill=COL["ink"])
    d.rectangle([340, 640, 380, 1230], fill=COL["block"]); d.rectangle([700, 640, 740, 1230], fill=COL["block"])
    d.rectangle([340, 690, 740, 768], fill=COL["block"])
    for sx, hx, L in ((454, 415, li), (614, 575, le)):
        d.rectangle([sx, 600, sx + 12, 754 + L], fill=COL["steel"])
        d.rounded_rectangle([hx, 754 + L, hx + 90, 768 + L], 4, fill=COL["steel"])
    d.rectangle([528, 620, 552, 768], fill=COL["steel"])
    if spark: d.ellipse([510, 760, 570, 820], fill=COL["accent"])
    if labels:
        rod = ((540 + P[0]) / 2, (yp + P[1]) / 2)
        rows = [("Piston", (698, yp - 15), lambda a: (a[0] + 190, a[1]), "left"),
                ("Connecting rod", rod, lambda a: (180, a[1]), "right"),
                ("Crankshaft", P, lambda a: (a[0] + 190, a[1]), "left"),
                ("Intake valve", (415, 761 + li), lambda a: (200, 520), "bottom"),
                ("Exhaust valve", (665, 761 + le), lambda a: (880, 520), "bottom"),
                ("Spark plug", (540, 620), lambda a: (540, 420), "bottom")]
        for name, a, pc, end in rows[:labels]:
            c0 = pc(a)
            e = {"left": (c0[0] - 150, c0[1]), "right": (c0[0] + 150, c0[1]), "bottom": (c0[0], c0[1] + 32)}[end]
            d.line([a, e], fill=COL["paper"], width=3)
            d.ellipse([a[0] - 8, a[1] - 8, a[0] + 8, a[1] + 8], fill=COL["accent"])
            d.rounded_rectangle([c0[0] - 150, c0[1] - 32, c0[0] + 150, c0[1] + 32], 16, fill=COL["paper"])
            f = font(600, 34); d.text((c0[0] - f.getlength(name) / 2, c0[1] - 21), name, font=f, fill=COL["ink_text"])
    return n


def frame(f):
    im = Image.new("RGB", (1080, 1920), COL["ink"]); d = ImageDraw.Draw(im)
    if f < 180:
        for g, y, a, col in (("How a", 620, 15, "paper"), ("four-stroke", 740, 45, "accent"), ("engine works.", 860, 75, "paper")):
            if f >= a: text(d, g, 800, 96, col, 90, y)
        if f >= 105: text(d, "Four strokes. Two turns of the crank.", 600, 44, "mute", 90, 1010)
    elif f < 600:
        text(d, "Inside one cylinder", 800, 64, "paper", 540, 110, True)
        cutaway(d, 2 * (f - 180), labels=sum(f >= a for a in (225, 270, 315, 360, 405, 450)))
    elif f < 900:
        text(d, "Four strokes, two turns", 800, 64, "paper", 540, 110, True)
        n = cutaway(d, 6 * (f - 600), spark=(660 <= f <= 663 or 780 <= f <= 783))
        text(d, NAMES[n], 800, 80, "paper", 540, 260, True)
        for i, (x, nm) in enumerate(zip((60, 304, 548, 792), NAMES)):
            on = i == n
            d.rounded_rectangle([x, 1560, x + 228, 1632], 36, fill=COL["accent" if on else "card"])
            fnt = font(600, 30); d.text((x + 114 - fnt.getlength(nm) / 2, 1577), nm, font=fnt, fill=COL["ink_text" if on else "mute"])
    elif f < 1260:
        text(d, "Four cylinders, one crank", 800, 64, "paper", 540, 110, True)
        draw_3d(d, f)
        if f >= 930: text(d, "Firing order 1-3-4-2", 800, 64, "paper", 540, 1480, True)
    elif f < 1560:
        draw_pv(d, f)
    else:
        draw_s6(d, f)
    return im


# --- 3D, wire-ish: projected primitives as flat shapes ---
CAM, TGT, FOC = (2.6, 2.4, 10.4), (0.0, 0.55, 0.0), 2637.58
def _basis():
    f = [TGT[i] - CAM[i] for i in range(3)]; n = math.sqrt(sum(v * v for v in f)); f = [v / n for v in f]
    r = [-f[2], 0.0, f[0]]; n = math.sqrt(sum(v * v for v in r)); r = [v / n for v in r]  # f x (0,1,0)
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    return r, u, f


RIGHT, UP, FWD = _basis()


def proj(p):
    r = [p[i] - CAM[i] for i in range(3)]
    x = sum(r[i] * RIGHT[i] for i in range(3)); y = sum(r[i] * UP[i] for i in range(3)); z = sum(r[i] * FWD[i] for i in range(3))
    return (540 + FOC * x / z, 960 - FOC * y / z)


def draw_3d(d, f):
    th = 6 * (f - 900); OFF = {1: 0, 3: 180, 4: 360, 2: 540}; XS = {1: -1.5, 2: -0.5, 3: 0.5, 4: 1.5}
    fires = [(960, 1), (990, 3), (1020, 4), (1050, 2), (1080, 1), (1110, 3), (1140, 4), (1170, 2), (1200, 1), (1230, 3)]
    firing = {k for a, k in fires if a <= f <= a + 5}
    d.line([proj((-2, 0, 0)), proj((2, 0, 0))], fill=COL["crank"], width=24)
    for k in (1, 2, 3, 4):
        a = math.radians(th - OFF[k]); x = XS[k]
        pin = (x, 0.25 * math.cos(a), 0.25 * math.sin(a))
        yk = 0.25 * math.cos(a) + math.sqrt(0.64 - (0.25 * math.sin(a)) ** 2)
        d.line([proj((x, 0, 0)), proj(pin)], fill=COL["crank"], width=26)
        d.line([proj(pin), proj((x, yk, 0))], fill=COL["steel"], width=14)
        tl, br = proj((x - 0.3, yk + 0.28, 0)), proj((x + 0.3, yk - 0.12, 0))
        d.rectangle([tl[0], tl[1], br[0], br[1]], fill=COL["steel"])
        if k in firing: d.rectangle([tl[0], tl[1], br[0], tl[1] + 10], fill=COL["burn"])
        c = proj((x, yk + 0.73, 0))
        d.ellipse([c[0] - 32, c[1] - 32, c[0] + 32, c[1] + 32], fill=COL["accent" if k in firing else "paper"])
        fn = font(800, 36); d.text((c[0] - fn.getlength(str(k)) / 2, c[1] - 22), str(k), font=fn, fill=COL["ink_text"])


def vol(th):
    y = lambda t: 0.25 * math.cos(math.radians(t)) + math.sqrt(0.64 - (0.25 * math.sin(math.radians(t))) ** 2)
    return 1 + 9 * (1 - (y(th) - y(180)) / (y(0) - y(180)))


def pres(th):
    v = vol(th)
    return 1 if th < 180 else (10 / v) ** 1.4 if th < 360 else 75.36 * v ** -1.4 if th < 540 else 1


def px(th): return (150 + 73.636 * vol(th), 1500 - 12.5 * pres(th))


def draw_pv(d, f):
    text(d, "Pressure follows the piston", 800, 64, "paper", 540, 110, True)
    d.line([(150, 1500), (980, 1500)], fill=COL["mute"], width=3); d.line([(150, 1500), (150, 480)], fill=COL["mute"], width=3)
    text(d, "Pressure", 400, 36, "mute", 150, 420); text(d, "Volume", 400, 36, "mute", 565, 1580, True)
    text(d, "TDC", 400, 30, "mute", 224, 1516, True); text(d, "BDC", 400, 30, "mute", 886, 1516, True)
    if f < 1290: return
    end = min(3 * (f - 1290), 719.999)
    prev = px(0)
    for th in [t for t in range(3, int(end) + 1, 3)] + [end]:
        n = int(min(th, 719.999) // 180)
        if th >= 360 and prev[1] > 600 and n == 2 and abs(prev[0] - 223.6) < 1: d.line([prev, px(360)], fill=COL["burn"], width=6); prev = px(360)
        cur = px(min(th, 719.999))
        if n == 3 and prev[1] < 1487 and abs(prev[0] - 886.4) < 2: d.line([prev, (886.4, 1487.5)], fill=COL["exhaust"], width=6); prev = (886.4, 1487.5)
        d.line([prev, cur], fill=COL[GAS[n]], width=6); prev = cur
    if f <= 1529:
        x, y = px(end); d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=COL["accent"])
        text(d, NAMES[int(end // 180)], 600, 48, "paper", 540, 1660, True)
    else:
        text(d, "Ideal Otto cycle, 10:1", 600, 48, "paper", 540, 1660, True); text(d, "Ideal efficiency: 60%", 400, 40, "mute", 540, 1740, True)


def draw_s6(d, f):
    rpm = 800 if f < 1590 else 3000 if f >= 1680 else round(800 + 2200 * outcubic((f - 1590) / 90))
    box = [240, 600, 840, 1200]
    d.arc(box, -210, 30, fill=COL["card"], width=28)
    if f >= 1575:
        d.arc(box, -210, -210 + 240 * rpm / 7000, fill=COL["accent"], width=28)
        text(d, f"{rpm:,}", 800, 150, "paper", 540, 780, True); text(d, "rpm", 400, 44, "mute", 540, 960, True)
        text(d, "0", 400, 32, "mute", 280, 1080, True); text(d, "7,000", 400, 32, "mute", 800, 1080, True)
    if f >= 1695: text(d, "Each cylinder now fires|25 times a second.", 600, 48, "paper", 540, 1180, True)
    for a, w, x, y, col in ((1710, "Suck.", 300, 1440, "paper"), (1725, "Squeeze.", 780, 1440, "paper"), (1740, "Bang.", 300, 1560, "accent"), (1755, "Blow.", 780, 1560, "paper")):
        if f >= a: text(d, w, 800, 72, col, x, y, True)


if __name__ == "__main__":
    frames = [90, 300, 460, 650, 662, 780, 1000, 1200, 1440, 1540, 1640, 1790]
    tiles = [frame(f).resize((360, 640)) for f in frames]
    sheet = Image.new("RGB", (360 * 6, 640 * 2))
    for i, t in enumerate(tiles):
        ImageDraw.Draw(t).text((8, 8), str(frames[i]), fill="#FFFFFF", font=font(600, 28))
        sheet.paste(t, ((i % 6) * 360, (i // 6) * 640))
    sheet.save(sys.argv[1])
