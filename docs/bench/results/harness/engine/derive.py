#!/usr/bin/env python3
"""Derived numbers for the engine film spec (docs/bench/film-engine.md). Run to print them; the spec quotes them."""
import math

# ---------- 2D cutaway (S2, S3) ----------
C = (540, 1380)          # crank centre
RC, LR = 110, 352        # crank radius, rod length (px)


def pin_y(theta_deg):
    t = math.radians(theta_deg)
    return C[1] - (RC * math.cos(t) + math.sqrt(LR**2 - (RC * math.sin(t))**2))


def crank_pin(theta_deg):
    t = math.radians(theta_deg)
    return (C[0] + RC * math.sin(t), C[1] - RC * math.cos(t))


print("2D: piston pin y TDC", round(pin_y(0), 2), "BDC", round(pin_y(180), 2),
      "piston top TDC", round(pin_y(0) - 90, 2), "BDC", round(pin_y(180) - 90, 2))
# max per-frame piston speed in S2 (2 deg/frame) and S3 (6 deg/frame)
for name, rate in (("S2", 2), ("S3", 6), ("S5", 3)):
    v = max(abs(pin_y(a + rate) - pin_y(a)) for a in range(0, 720))
    print(f"{name}: max piston step {v:.1f} px/frame at {rate} deg/frame")

# ---------- 3D inline four (S4) ----------
R3, L3 = 0.25, 0.8
XS = [-1.5, -0.5, 0.5, 1.5]                  # cylinders 1..4
OFF = {1: 0, 3: 180, 4: 360, 2: 540}          # cycle offset, firing order 1-3-4-2
CAM = (2.6, 2.4, 10.4)
TGT = (0.0, 0.55, 0.0)
VFOV = 40.0
W, H = 1080, 1920
F = (H / 2) / math.tan(math.radians(VFOV / 2))


def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(a):
    n = math.sqrt(dot(a, a)); return tuple(x / n for x in a)
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


FWD = norm(sub(TGT, CAM))
RIGHT = norm(cross(FWD, (0, 1, 0)))
UP = cross(RIGHT, FWD)


def project(p):
    rel = sub(p, CAM)
    x, y, z = dot(rel, RIGHT), dot(rel, UP), dot(rel, FWD)
    return (W / 2 + F * x / z, H / 2 - F * y / z)


def piston_pin3(alpha_deg):
    a = math.radians(alpha_deg)
    return R3 * math.cos(a) + math.sqrt(L3**2 - (R3 * math.sin(a))**2)


print(f"3D: focal_px {F:.2f}; right {tuple(round(v,4) for v in RIGHT)}; up {tuple(round(v,4) for v in UP)}; fwd {tuple(round(v,4) for v in FWD)}")
pts = []
for x in XS:
    for yy in (piston_pin3(0) + 0.28, piston_pin3(180) - 0.12, -0.35):
        for dx in (-0.3, 0.3):
            for dz in (-0.3, 0.3):
                pts.append(project((x + dx, yy, dz)))
for x in (-2.0, 2.0):
    pts.append(project((x, 0, 0)))
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
print(f"3D bounds: x {min(xs):.0f}..{max(xs):.0f}, y {min(ys):.0f}..{max(ys):.0f}")
for k, x in zip((1, 2, 3, 4), XS):
    hi = project((x, piston_pin3(0) + 0.28 + 0.45, 0)); lo = project((x, piston_pin3(180) + 0.28 + 0.45, 0))
    print(f"  plate of cylinder {k}: TDC {hi[0]:.1f},{hi[1]:.1f}  BDC {lo[0]:.1f},{lo[1]:.1f}")
# max per-frame step of plate 1 at 6 deg/frame
steps = []
for a in range(0, 720, 1):
    p0 = project((XS[0], piston_pin3(a) + 0.73, 0)); p1 = project((XS[0], piston_pin3(a + 6) + 0.73, 0))
    steps.append(math.hypot(p1[0] - p0[0], p1[1] - p0[1]))
print(f"  plate 1 max step {max(steps):.1f} px/frame")
fires = sorted((900 + (360 + OFF[k] + 720 * n) // 6, k) for k in OFF for n in range(0, 3))
print("  firing frames:", [f"{f}:{k}" for f, k in fires if 900 <= f <= 1259])

# ---------- P-V diagram (S5) ----------
G, RCMP, PK = 1.4, 10.0, 3.0


def vol(theta):
    x = (piston_pin3(theta) - piston_pin3(180)) / (piston_pin3(0) - piston_pin3(180))
    return 1 + (RCMP - 1) * (1 - x)


def pres(theta):
    t = theta % 720
    v = vol(t)
    if t < 180: return 1.0
    if t < 360: return (RCMP / v) ** G
    if t < 540: return PK * RCMP**G * (1 / v) ** G
    return 1.0


print(f"PV: P after compression {RCMP**G:.2f}, peak {PK*RCMP**G:.2f}, end of power {PK:.2f}, efficiency {1-1/RCMP**(G-1):.4f}")
def pv_px(theta): return (150 + vol(theta) * 73.636, 1500 - pres(theta) * 12.5)
for th in (0, 90, 180, 270, 359.999, 360, 450, 539.999, 540, 630, 719.999):
    x, y = pv_px(th); print(f"  theta {th:>8}: V {vol(th):.3f} P {pres(th):.3f} -> ({x:.1f}, {y:.1f})")
