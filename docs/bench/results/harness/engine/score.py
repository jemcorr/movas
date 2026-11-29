#!/usr/bin/env python3
"""Score one render of the engine film (docs/bench/film-engine.md) and, with --card, one note card.

Rules: G (file facts), T1 (pinned strings read by OCR), T2 (first frames), T3 (sound onsets and levels),
T5 (four smooth paths against their formulas), L (loudness), U (with --ref: frames outside the note's window
match the reference). Not covered: clipping of text inside its box (T4) beyond what T1 catches.

Usage: score.py <video> [--card N1] [--ref ref.mp4] [--json out.json] [--only T1,T3]
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import film  # noqa: E402
from benchlib import audio, media, ocr, vis  # noqa: E402

TOL_SOUND_S = 1 / 60
TOL_LEVEL_DB = 2.0
TOL_PATH_PX = 6.0
U_SSIM = 0.98
ACCENT_MIN_PX = 1500  # paper text antialiased on ink gives a few hundred faintly saturated pixels


def rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))


def colour_mask(arr, names, tol=28):
    m = np.zeros(arr.shape[:2], bool)
    for n in names.split("|"):
        m |= vis.mask(arr, rgb(film.COL[n]), tol)
    return m


_CACHE = {}


def full_frame(video, f):
    """Frame f as RGB, by input seek to a frame up to 15 before f and selecting forward (frame-exact)."""
    key = (video, f)
    if key not in _CACHE:
        import subprocess
        k = min(f, 15)
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{(f - k) / 30:.6f}", "-i", str(video),
               "-vf", f"select='eq(n,{k})',format=rgb24", "-fps_mode", "passthrough", "-frames:v", "1",
               "-f", "rawvideo", "-"]
        buf = subprocess.run(cmd, capture_output=True, check=True).stdout
        if len(buf) != film.W * film.H * 3:
            raise RuntimeError(f"frame {f} of {video}: got {len(buf)} bytes")
        if len(_CACHE) > 64:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = np.frombuffer(buf, np.uint8).reshape(film.H, film.W, 3)
    return _CACHE[key]


def frame_at(video, f, box=None):
    arr = full_frame(video, f)
    if box is None:
        return arr
    x0, y0, x1, y1 = (int(v) for v in box)
    return arr[y0:y1, x0:x1]


def norm_text(s):
    s = ocr.norm(s).replace("|", "I")
    return re.sub(r"[^\w,.:%\-]", "", s.lower())


# --- rules ---
def rule_g(video):
    p = media.probe(video)
    num, den = (int(v) for v in p["fps"].split("/"))
    ok = p["width"] == 1080 and p["height"] == 1920 and num / den == 30 and 1740 <= p["frames"] <= 1860 \
        and p["audio_codec"] is not None and p["sample_rate"] == 48000
    return [{"rule": "G", "pass": ok, "measured": p}]


def read_char(crop):
    """One character (S4 plate digits): Tesseract --psm 10 with the same preprocessing as benchlib.ocr."""
    import os, subprocess, tempfile
    from PIL import Image
    g = np.asarray(Image.fromarray(np.ascontiguousarray(crop)).convert("L")).copy()
    yy, xx = np.mgrid[:g.shape[0], :g.shape[1]]
    g[(yy - g.shape[0] / 2) ** 2 + (xx - g.shape[1] / 2) ** 2 > 27 ** 2] = 255  # keep the plate disc only
    g = np.pad(g, 20, constant_values=255)
    big = Image.fromarray(g).resize((g.shape[1] * 3, g.shape[0] * 3), Image.LANCZOS)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "c.png"); big.save(src)
        env = {"PATH": os.environ.get("PATH", ""), "TESSDATA_PREFIX": str(film.BENCH / "tools" / "_scorer" / "tessdata")}
        r = subprocess.run(["tesseract", src, "stdout", "--oem", "1", "--psm", "10", "-l", "eng"],
                           capture_output=True, text=True, env=env, check=True)
    return r.stdout.strip()


def tess(img, psm):
    import os, subprocess, tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "t.png"); Image.fromarray(img).save(src)
        env = {"PATH": os.environ.get("PATH", ""), "TESSDATA_PREFIX": str(film.BENCH / "tools" / "_scorer" / "tessdata")}
        r = subprocess.run(["tesseract", src, "stdout", "--oem", "1", "--psm", str(psm), "-l", "eng"],
                           capture_output=True, text=True, env=env, check=True)
    return " ".join(r.stdout.split())


def readings(crop):
    """Readings of one crop: benchlib.ocr as is, then psm 7 and psm 6 on a padded, binarised, 4x copy.
    Tesseract misreads correct frames now and then ("rpm" as "rom"); a pin passes if any reading matches."""
    from PIL import Image
    yield ocr.text(crop)
    g = np.asarray(Image.fromarray(np.ascontiguousarray(crop)).convert("L")).astype(np.float32)
    bg = float(np.median(g))
    ink = np.abs(g - bg) > 60  # glyph pixels: far from the background, whatever the colours
    b = np.where(ink, 0, 255).astype(np.uint8)
    b = np.pad(b, 24, constant_values=255)
    big = np.asarray(Image.fromarray(b).resize((b.shape[1] * 4, b.shape[0] * 4), Image.LANCZOS))
    for psm in (7, 6):
        yield tess(big, psm)


def read_any(crop, want, mode="contains", reject=None):
    """True when any reading of crop holds `want` (and none holds `reject`); returns (ok, readings)."""
    seen = list(readings(crop))
    w = norm_text(want)
    hit = any((w == norm_text(s)) if mode == "equals" else (w in norm_text(s)) for s in seen)
    bad = reject is not None and any(norm_text(reject) in norm_text(s) for s in seen)
    return hit and not bad, " | ".join(seen)


def read_pin(video, pin, mode="contains"):
    crop = frame_at(video, pin["frame"], pin["box"])
    want = norm_text(pin["text"])
    if pin["id"].startswith("s4.plate"):
        got = read_char(crop)
        return want in norm_text(got), got
    seen = []
    for got in readings(crop):
        seen.append(got)
        have = norm_text(got)
        if (want == have) if mode == "equals" else (want in have):
            return True, got
    return False, " | ".join(seen)


def rule_t1(video, mode):
    out = []
    for pin in film.pins():
        ok, got = read_pin(video, pin, mode)
        out.append({"rule": "T1", "id": pin["id"], "frame": pin["frame"], "pass": ok, "expected": pin["text"], "read": got})
    return out


def presence(video, colour, box_fn, f):
    box = film.clip(box_fn(f))
    return int(colour_mask(frame_at(video, f, box), colour).sum())


def first_frame(video, colour, box_fn, F, span=5, ref=8):
    """First frame in F-span..F+span where the element's colour fills at least half of what it fills at F+ref."""
    full = presence(video, colour, box_fn, F + ref)
    if full < 30:
        return None, full
    for f in range(F - span, F + span + 1):
        if presence(video, colour, box_fn, f) >= 0.5 * full:
            return f, full
    return None, full


def rule_t2(video):
    out = []
    for eid, F, colour, box_fn in film.presence_items():
        last = int(film.row(eid)["last"])
        got, full = first_frame(video, colour, box_fn, F, span=min(5, last - F), ref=min(8, last - F))
        out.append({"rule": "T2", "id": eid, "pass": got == F, "expected": F, "measured": got, "pixels": full})
    # scene cuts: the whole frame changes most at each scene start
    for s, (a, _b) in film.CONST["scenes"].items():
        if a == 0:
            continue
        fr = list(media.frames(video, a - 2, a + 1, gray=True))
        d = [float(np.abs(fr[i + 1].astype(np.float32) - fr[i]).mean()) for i in range(3)]
        out.append({"rule": "T2", "id": f"cut {s}", "pass": int(np.argmax(d)) == 1, "expected": a, "measured": a - 1 + int(np.argmax(d)), "diffs": [round(x, 2) for x in d]})
    return out


def load_assets():
    cache = {}
    for name, rel in film.SFX.items():
        cache[name] = media.audio(film.ASSETS / rel)
    cache["bed"] = media.audio(film.ASSETS / "music" / "bed.wav")
    return cache


SR = 48000
LOWPASS_HZ = 11000  # AAC encoders at 192 kb/s drop the band above about 15 kHz; compare below it


def lowpass(x):
    X = np.fft.rfft(x)
    X[int(LOWPASS_HZ * len(x) / SR):] = 0
    return np.fft.irfft(X, len(x))


def find(sig, ast, t, search=0.25):
    """Best start of `ast` in `sig` near t: (time, ncc peak, least-squares gain). Template: the loudest 0.25 s
    window of the first 2 s of the asset (a riser starts near silent), matched at the asset's own offset."""
    ast_lp = lowpass(audio.mono(ast))
    full = ast_lp[:2 * SR]
    w = min(len(full), SR // 4)
    if len(full) > w:
        e = np.convolve(full ** 2, np.ones(w), "valid")
        off = int(np.argmax(e))
    else:
        off = 0
    tmpl = full[off:off + w]
    e = int(round(t * SR)) + off
    span = int(round(search * SR))
    lo, hi = max(0, e - span), min(len(sig) - w, e + span)
    seg = sig[lo:hi + w]
    num = np.correlate(seg, tmpl, mode="valid")
    cs = np.concatenate(([0.0], np.cumsum(seg * seg)))
    win = cs[w:w + len(num)] - cs[:len(num)]
    ncc = num / np.maximum(math.sqrt(float(np.sum(tmpl * tmpl))) * np.sqrt(np.maximum(win, 0)), 1e-12)
    i = int(np.argmax(ncc))
    pos = lo + i - off
    whole = ast_lp[:max(0, len(sig) - pos)]
    piece = sig[max(pos, 0):max(pos, 0) + len(whole)]
    whole = whole[:len(piece)]
    g = float(np.sum(piece * whole) / max(float(np.sum(whole * whole)), 1e-12))
    return pos / SR, float(ncc[i]), g


def rule_t3(video, sounds=None):
    """Two passes: find every sound; then find each again with every other found sound subtracted at its
    measured time and gain, so coincident sounds (a tick under a spark click) do not mask each other."""
    mix = media.audio(video)
    assets = load_assets()
    sig = lowpass(audio.mono(audio.remove_bed(mix, assets["bed"])))
    base = film.sounds()
    if sounds:
        keys = {(f, n) for f, n, _l, _s in sounds}
        todo = sorted(set(sounds) | {s for s in base if (s[0], s[1]) not in keys})
    else:
        todo = base
    found = [find(sig, assets[name], f / film.FPS) for f, name, _l, _s in todo]
    out = []
    want = set(sounds) if sounds else None
    for i, (f, name, level, src) in enumerate(todo):
        if want is not None and (f, name, level, src) not in want:
            continue
        res = sig.copy()
        for j, (f2, n2, _l2, _s2) in enumerate(todo):
            tj, pj, gj = found[j]
            if j == i or pj < 0.3 or abs(f2 - f) > 90:
                continue
            a = lowpass(audio.mono(assets[n2])); s = int(round(tj * SR))
            m = min(len(a), len(res) - s)
            if s >= 0 and m > 0:
                res[s:s + m] -= gj * a[:m]
        t = f / film.FPS
        got_t, peak, g = find(res, assets[name], t)
        level_db = 20 * math.log10(g) if g > 0 else -math.inf
        want_db = 20 * math.log10(level)
        ok = peak >= 0.3 and abs(got_t - t) <= TOL_SOUND_S and abs(level_db - want_db) <= TOL_LEVEL_DB
        out.append({"rule": "T3", "id": src, "sound": name, "frame": f, "pass": ok, "dt_ms": round((got_t - t) * 1000, 1),
                    "peak": round(peak, 3), "level_db": round(level_db, 2), "want_db": round(want_db, 2)})
    return out


def measure_path(video, a, b, colour, fn, half, skip=()):
    errs, xs, ys, frames = [], [], [], []
    for f, arr in zip(range(a, b + 1), media.frames(video, a, b)):
        if f in skip:
            continue
        ex, ey = fn(f)
        box = film.clip([ex - half[0], ey - half[1], ex + half[0], ey + half[1]])
        m = colour_mask(arr[box[1]:box[3], box[0]:box[2]], colour)
        rows = np.where(m.sum(1) >= max(8, 0.3 * m.sum(1).max(initial=0)))[0]
        cols = np.where(m.sum(0) >= max(8, 0.3 * m.sum(0).max(initial=0)))[0]
        if len(rows) == 0 or len(cols) == 0:
            errs.append(None); continue
        mx = box[0] + (cols[0] + cols[-1] + 1) / 2
        my = box[1] + (rows[0] + rows[-1] + 1) / 2
        errs.append(math.hypot(mx - ex, my - ey)); xs.append(mx); ys.append(my); frames.append(f)
    return errs, xs, ys, frames


def rule_t5(video):
    out = []
    for pid, (a, b, colour, fn, half) in film.PATHS.items():
        skip = (1410, 1470) if pid == "s5.dot" else ()
        errs, xs, ys, frames = measure_path(video, a + 1, b - 1, colour, fn, half, skip)
        missing = sum(e is None for e in errs)
        good = [e for e in errs if e is not None]
        worst = max(good) if good else None
        # smoothness of the measured path minus the formula path
        rx = [x - fn(f)[0] for x, f in zip(xs, frames)]
        ry = [y - fn(f)[1] for y, f in zip(ys, frames)]
        sm = [vis.smooth(rx), vis.smooth(ry)]
        ok = missing == 0 and worst is not None and worst <= TOL_PATH_PX and all(s["pass"] for s in sm)
        out.append({"rule": "T5", "id": pid, "pass": ok, "worst_px": round(worst, 2) if worst is not None else None,
                    "missing": missing, "jerk": [round(s["worst"], 2) for s in sm],
                    "worst_frame": frames[int(np.argmax(good))] if good else None})
    return out


def rule_l(video):
    ld = audio.loudness(video)
    c = film.CONST
    ok = abs(ld["lufs"] - c["loudness_target_lufs"]) <= c["loudness_tolerance_lu"] and ld["dbtp"] <= c["true_peak_max_dbtp"]
    return [{"rule": "L", "pass": ok, **ld}]


def rule_u(video, ref, window):
    ss = vis.ssim_frames(video, ref, 0, 1799)
    lo, hi = window if window else (None, None)
    bad = [i for i, s in enumerate(ss) if s < U_SSIM and not (lo is not None and lo <= i <= hi)]
    return [{"rule": "U", "pass": not bad, "bad_frames": len(bad), "first_bad": bad[:10], "min_ssim_outside": round(min(
        (s for i, s in enumerate(ss) if not (lo is not None and lo <= i <= hi)), default=1), 4)}]


# --- cards ---
def card(name):
    t = (film.REPO / "docs" / "bench" / "notes-engine.md").read_text()
    return json.loads(re.search(rf"```json note-{name}\n(.*?)```", t, re.S).group(1))


def hue_of(arr):
    m = np.zeros(arr.shape[:2], bool)
    hsv = vis._hsv(arr.reshape(-1, 3))
    m = ((hsv[1] >= 0.10) & (hsv[2] >= 0.2)).reshape(arr.shape[:2])
    return (vis.hue(arr, m) if m.sum() >= ACCENT_MIN_PX else None), int(m.sum())


def card_checks(video, c):
    e, cid, out = c["expect"], c["id"], []
    add = lambda name, ok, **kw: out.append({"rule": f"{cid}", "check": name, "pass": bool(ok), **kw})
    if cid == "N1":
        for f in e["read_frames"]:
            ok, got = read_any(frame_at(video, f, e["region"]), e["new_text"], reject=e["old_text"])
            add(f"text@{f}", ok, read=got)
    elif cid == "N2":
        for i, g in enumerate(e["groups"]):
            box = [60, 620 + 120 * i - 10, 1080, 620 + 120 * i + 130]
            ok, got = read_any(frame_at(video, g["frame"] + 20, box), g["text"], mode="equals")
            add(f"group{i + 1} text", ok, read=got)
            h, n = hue_of(frame_at(video, 170, box))
            is_acc = h is not None and vis.hue_dist(h, 39) <= e["hue_tol_deg"]
            add(f"group{i + 1} accent", is_acc == g["accent"], hue=h, sat_px=n)
            got_f, _ = first_frame(video, "paper|accent", lambda f, b=box: b, g["frame"])
            add(f"group{i + 1} frame", got_f == g["frame"], measured=got_f)
        for r in rule_t3(video, [(15, "impact", 0.70, "g1"), (45, "impact", 0.70, "g2"), (75, "impact", 0.90, "g3")]):
            add(f"impact@{r['frame']}", r["pass"], dt_ms=r["dt_ms"], level_db=r["level_db"])
    elif cid == "N3":
        got, _ = first_frame(video, "paper", lambda f: film.plate_box(film.label_geom("s2.l_spark", f)[1]), 420, span=8)
        add("label frame", got == 420, measured=got)
        r = rule_t3(video, [(420, "tick", 0.40, "s2.l_spark")])[0]
        add("tick 1 s earlier", r["pass"], dt_ms=r["dt_ms"])
    elif cid == "N4":
        r = rule_t3(video, [(e["frame"], e["asset"], 0.4, "N4")])[0]
        lo, hi = e["level_db"]
        add("whoosh", r["peak"] >= 0.3 and abs(r["dt_ms"]) <= 1000 * e["tol_frames"] / 30 and lo <= r["level_db"] <= hi, **r)
    elif cid == "N5":
        for f in e["read_frames"]:
            arr = frame_at(video, f)
            m = colour_mask(arr[:, :e["plate_x_range"][1] + 20], "paper")
            rows = np.where(m[:, :340].sum(1) >= 150)[0]
            ok, got = read_any(arr[556:1070, 0:336], e["new_text"])  # left of the wall, below the Intake plate, above the rod plate
            add(f"text@{f}", ok, read=got)
        ax, ay = e["anchor"]
        t = e["anchor_tol_px"]
        acc = colour_mask(frame_at(video, 540), "accent")
        win = acc[ay - t:ay + t, ax - t:ax + t]
        add("dot at anchor", win.sum() >= 50, pixels=int(win.sum()))
        r = rule_t3(video, [(480, "tick", 0.40, "N5")])[0]
        add("tick", r["pass"], dt_ms=r["dt_ms"])
    elif cid == "N6":
        arr = frame_at(video, 1545)
        m = colour_mask(arr[480:1494, 170:1000], "fresh|burn|exhaust", tol=20)
        ys, xs = np.where(m)
        add("loop left (TDC)", abs(170 + xs.min() - e["volume_px"]["tdc"]) <= e["trace_tol_px"] + 3, measured=int(170 + xs.min()))
        add("loop right (BDC)", abs(170 + xs.max() - e["volume_px"]["bdc"]) <= e["trace_tol_px"] + 3, measured=int(170 + xs.max()))
        peak_y = 1500 - 12.5 * e["peak"]
        add("peak", abs(480 + ys.min() - peak_y) <= e["trace_tol_px"] + 3, measured=int(480 + ys.min()), expected=round(peak_y, 1))
        for key, box in (("cycle_text", [0, 1640, 1080, 1730]), ("eff_text", [0, 1725, 1080, 1810])):
            ok, got = read_any(frame_at(video, 1545, box), e[key])
            add(key, ok, read=got)
    elif cid == "F1":
        for w, box in (("Suck.", [100, 1430, 500, 1540]), ("Squeeze.", [580, 1430, 1000, 1540]),
                       ("Bang.", [100, 1550, 500, 1660]), ("Blow.", [580, 1550, 1000, 1660])):
            h, n = hue_of(frame_at(video, 1790, box))
            is_acc = h is not None and vis.hue_dist(h, 39) <= 10
            add(w, is_acc == (w == e["accent_word"]), hue=h, sat_px=n)
    elif cid in ("N7", "N8"):
        add("owner review", True, note="judged by the owner; U covers frames outside the window")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--card")
    ap.add_argument("--ref")
    ap.add_argument("--json")
    ap.add_argument("--only", default="G,T1,T2,T3,T5,L")
    ap.add_argument("--t1", default="contains", choices=["contains", "equals"])
    a = ap.parse_args()
    only = set(a.only.split(","))
    res = []
    for k, fn in (("G", lambda: rule_g(a.video)), ("T1", lambda: rule_t1(a.video, a.t1)), ("T2", lambda: rule_t2(a.video)),
                  ("T3", lambda: rule_t3(a.video)), ("T5", lambda: rule_t5(a.video)), ("L", lambda: rule_l(a.video))):
        if k in only:
            res += fn()
    if a.card and a.card != "A":
        c = card(a.card)
        res += card_checks(a.video, c)
        if a.ref:
            res += rule_u(a.video, a.ref, c["window"]["frames"])
    summary = {}
    for r in res:
        k = r["rule"]
        s = summary.setdefault(k, [0, 0])
        s[0] += r["pass"]; s[1] += 1
    for r in res:
        if not r["pass"]:
            print("FAIL", json.dumps(r, default=str))
    print("SUMMARY", " ".join(f"{k} {p}/{n}" for k, (p, n) in summary.items()))
    if a.json:
        Path(a.json).write_text(json.dumps({"video": a.video, "card": a.card, "summary": summary, "results": res}, indent=1, default=str))


if __name__ == "__main__":
    main()
