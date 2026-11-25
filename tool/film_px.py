#!/usr/bin/env python3
"""Deterministic pixel and sound measures of an encoded film, for `./movas film`. It reads the file only: no model, no score semantics.
Usage: film_px.py <file.mp4> --spec=<json> [--out=<json>]
The spec holds {fps, scenes:[{id,from,to}], sfx:[{key,frame,cue,cls,file,path,gain}], bed, capFrames, beat:{first,fpb,perBar}}. `./movas film` writes it."""
import json, re, subprocess, sys
import numpy as np

SR = 48000
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith(f"--{k}=")), d)
FILE = sys.argv[1]
spec = json.load(open(opt("spec"))) if opt("spec") else {}
FPS = int(round(spec.get("fps", 30)))


def grid(w, h):
    """The analysis size: long side 480 px, even numbers, cells of about 90 by 96 px. A portrait 9:16 file gets 270x480 and 3x5 cells."""
    s = 480 / max(w, h)
    gw, gh = int(round(w * s / 2)) * 2, int(round(h * s / 2)) * 2
    return gw, gh, max(1, round(gw / 90)), max(1, round(gh / 96))


def probe_size():
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", FILE], capture_output=True, text=True, check=True).stdout.strip()
    w, h = o.split(",")[:2]
    return int(w), int(h)


W, H, CX, CY = grid(*probe_size())


def decode_gray():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", FILE, "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def keyframes():
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=flags", "-of", "csv=p=0", FILE], capture_output=True, text=True, check=True).stdout
    return np.array([i for i, l in enumerate(o.split()) if l.startswith("K")])


def phase(a, b, win):
    """Shift of b against a, in pixels, by phase correlation, with the peak's height as confidence."""
    A = np.fft.rfft2((a - a.mean()) * win); B = np.fft.rfft2((b - b.mean()) * win)
    F = A * np.conj(B); F /= np.abs(F) + 1e-6
    c = np.fft.irfft2(F, s=a.shape)
    y, x = np.unravel_index(c.argmax(), c.shape); n, m = c.shape
    def sub(l, v, r):
        d = l - 2 * v + r
        return 0.0 if abs(d) < 1e-9 else 0.5 * (l - r) / d
    dy = y + sub(c[(y - 1) % n, x], c[y, x], c[(y + 1) % n, x]); dx = x + sub(c[y, (x - 1) % m], c[y, x], c[y, (x + 1) % m])
    if dy > n / 2: dy -= n
    if dx > m / 2: dx -= m
    return dx, dy, float(c[y, x])


def video():
    fr = decode_gray(); n = len(fr)
    diff = np.abs(fr[1:] - fr[:-1]); mad = np.concatenate([[0.0], diff.mean(axis=(1, 2))])
    ch, cw = H // CY, W // CX
    cellmad = np.zeros((n, CY, CX), np.float32); flow = np.zeros((n, CY, CX, 2), np.float32); conf = np.zeros((n, CY, CX), np.float32)
    win = np.outer(np.hanning(ch), np.hanning(cw)).astype(np.float32)
    for f in range(1, n):
        for j in range(CY):
            for i in range(CX):
                a, b = fr[f - 1, j * ch:(j + 1) * ch, i * cw:(i + 1) * cw], fr[f, j * ch:(j + 1) * ch, i * cw:(i + 1) * cw]
                cellmad[f, j, i] = np.abs(b - a).mean()
                # A cell with no change has no flow to read.
                if cellmad[f, j, i] < 0.02: continue
                dx, dy, k = phase(a, b, win); flow[f, j, i] = (dx, dy); conf[f, j, i] = k
    return n, mad, cellmad, flow, conf, keyframes(), fr.std(axis=(1, 2))


def scene_video(a, b, n, mad, cellmad, flow, conf, kf):
    a = max(a, 1); b = min(b, n)
    if b - a < 3: return None
    seg = mad[a:b]
    out = {"mad": round(float(np.median(seg)), 2), "mad95": round(float(np.percentile(seg, 95)), 2)}
    # Keyframe steps: what the picture does at a keyframe against the frames just around it, inside the scene and away from hard cuts.
    ks = [int(k) for k in kf if a + 3 <= k < b - 3]
    excess, ratio = [], []
    for k in ks:
        around = np.median(np.r_[mad[k - 3:k], mad[k + 1:k + 4]])
        excess.append(float(mad[k] - around)); ratio.append(float(mad[k] / (around + 0.02)))
    out["kf"] = len(ks)
    if ks:
        out["kfExcess"] = round(float(np.median(excess)), 2); out["kfRatio"] = round(float(np.median(ratio)), 1)
        best, bestv = None, 0.0
        for j in range(CY):
            for i in range(CX):
                e = [float(cellmad[k, j, i] - np.median(np.r_[cellmad[k - 3:k, j, i], cellmad[k + 1:k + 4, j, i]])) for k in ks]
                v = float(np.median(e))
                if v > bestv: bestv, best = v, (i, j)
        out["kfCell"] = {"cell": best, "excess": round(bestv, 2)} if best else None
    # Flow: reversals per second in a cell, counted only where a cell moved at least 0.3 px both ways at a readable peak.
    worst, jit_secs = 0, 0
    wcell = None
    secs = max(1, (b - a) // FPS)
    for j in range(CY):
        for i in range(CX):
            for ax in (0, 1):
                v = flow[a:b, j, i, ax].copy(); v[conf[a:b, j, i] < 0.08] = 0
                big = np.abs(v) >= 0.3
                rev = np.zeros(len(v), bool)
                idx = np.nonzero(big)[0]
                for p, q in zip(idx, idx[1:]):
                    if q - p <= 2 and v[p] * v[q] < 0: rev[q] = True
                for s in range(secs):
                    c = int(rev[s * FPS:(s + 1) * FPS].sum())
                    if c > worst: worst, wcell = c, (i, j)
                    if c >= 6: jit_secs += 1
    out["revMax"] = worst; out["revCell"] = wcell; out["jitCellSecs"] = jit_secs
    # Stepping: the share of a slow drift's distance that lands on keyframes. Even drift puts about 1/gap there.
    if ks:
        keys = set(ks); total = stepped = 0.0
        for j in range(CY):
            for i in range(CX):
                mag = np.abs(flow[a:b, j, i, :]).sum(axis=1)
                slow = mag < 3
                total += float(mag[slow].sum())
                stepped += float(sum(mag[k - a] for k in keys if slow[k - a]))
        out["stepShare"] = round(stepped / total, 2) if total > 1 else None
        out["stepEven"] = round(len(ks) / (b - a), 3)
    return out


def blanks(n, mad, std):
    """Runs of flat frames (spread under 1.5 levels) shorter than 1 s that start and end on a hard cut: the frame-to-frame change
    at each edge is over 5 levels and over three times the change just outside it. A ramp to black changes about as much before
    its last step as on it, so a dip does not count. A run at either end of the file has no cut on that side."""
    flat = std < 1.5; out = []; f = 0
    while f < n:
        if not flat[f]: f += 1; continue
        a = f
        while f < n and flat[f]: f += 1
        b = f  # first frame after the run
        if a < 4 or b > n - 4 or b - a >= FPS: continue
        cut = lambda k, side: mad[k] > 5 and mad[k] > 3 * float(np.median(side))
        if cut(a, mad[a - 3:a]) and cut(b, mad[b + 1:b + 4]): out.append([a, b - 1])
    return out


def audio():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", FILE, "-vn", "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True).stdout
    if not raw: return None
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    e = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-v", "verbose", "-i", FILE, "-vn", "-af", "ebur128=framelog=verbose:peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    rows = [(float(m[0]), float(m[1]), float(m[2])) for m in re.findall(r"t:\s*([\d.]+).*?M:\s*(-?[\d.]+)\s+S:\s*(-?[\d.]+)", e)]
    I = re.search(r"I:\s+(-?[\d.]+) LUFS", e[e.rfind("Summary"):]); LRA = re.search(r"LRA:\s+(-?[\d.]+) LU", e[e.rfind("Summary"):]); TP = re.search(r"Peak:\s+(-?[\d.]+) dBFS", e[e.rfind("Summary"):])
    return x, np.array(rows), dict(I=float(I[1]) if I else None, LRA=float(LRA[1]) if LRA else None, peak=float(TP[1]) if TP else None)


def envelope(m, hop=400):
    # 120 Hz energy envelope with a first difference on a broadband, pre-emphasised signal: sharp attacks stand out from the bed.
    d = np.diff(m, prepend=m[:1])
    n = len(d) // hop
    return np.array([float(np.mean(d[i * hop:(i + 1) * hop] ** 2)) for i in range(n)]) + 1e-12


def low_env(m, hop=400):
    k = np.ones(160) / 160  # About 300 Hz low-pass by moving average.
    low = np.convolve(m, k, mode="same")
    n = len(low) // hop
    return np.array([float(np.mean(low[i * hop:(i + 1) * hop] ** 2)) for i in range(n)]) + 1e-12


LOWPASS_HZ = 11000  # AAC drops the band above about 15 kHz; compare below it.


def lowpass(x):
    X = np.fft.rfft(x); X[int(LOWPASS_HZ * len(x) / SR):] = 0
    return np.fft.irfft(X, len(x))


def xcorr(seg, tmpl):
    # Valid-mode correlation by FFT: a direct one costs seconds per event at 48 kHz.
    n = 1 << int(np.ceil(np.log2(len(seg) + len(tmpl))))
    c = np.fft.irfft(np.fft.rfft(seg, n) * np.conj(np.fft.rfft(tmpl, n)), n)
    return c[:len(seg) - len(tmpl) + 1]


def decode_mono(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).mean(axis=1).astype(np.float64)


def unbed(m):
    """The mix minus the bed-only stem, aligned within 0.1 s and scaled by one least-squares gain. The lag is reported: it should read 0."""
    p = spec.get("bed")
    if not p: return m, None
    b = np.fromfile(p, "<f4").reshape(-1, 2).mean(axis=1).astype(np.float64)
    n = 1 << int(np.ceil(np.log2(max(len(m), len(b)) + 4801)))  # Enough room that lags within 0.1 s do not wrap.
    c = np.fft.irfft(np.fft.rfft(m, n) * np.conj(np.fft.rfft(b, n)), n)
    lags = np.arange(-4800, 4801); lag = int(lags[int(np.argmax(c[lags % n]))])
    z = np.zeros(len(m)); i = np.arange(len(m)) - lag; ok = (i >= 0) & (i < len(b)); z[ok] = b[i[ok]]
    g = float(np.dot(m, z) / max(float(np.dot(z, z)), 1e-12))
    return m - g * z, lag


def onsets(m, ev, fps):
    """Each event's clip found in the mix within 10 frames of its cue (the frame of the event it hangs on), after the bench's T3: the bed subtracted, both sides
    low-passed, normalised cross-correlation of the clip's loudest 0.25 s in its first 2 s. A second pass subtracts every other
    found sound within 90 frames at its found time and gain, so a quiet sound under a loud one is not masked."""
    sig, lag = unbed(m.astype(np.float64)); sig = lowpass(sig)
    cap = int(spec.get("capFrames", 90) * SR / fps)
    clips = {}
    for e in ev:
        if e["path"] not in clips:
            c = decode_mono(e["path"])
            clips[e["path"]] = lowpass(c)
    span = int(round(10 * SR / fps))

    def clip(e):
        c = clips[e["path"]]
        return c if e.get("cls") == "vo" else c[:cap]

    tmpls = {}
    def tmpl(e):
        # The template sits where the clip is loudest, so a clip that starts near silent (a riser) is still matched.
        if e["path"] not in tmpls:
            full = clip(e)[:2 * SR]; w = min(len(full), SR // 4)
            cs = np.concatenate(([0.0], np.cumsum(full * full)))
            off = int(np.argmax(cs[w:] - cs[:len(cs) - w])) if len(full) > w else 0
            tmpls[e["path"]] = (off, full[off:off + w])
        return tmpls[e["path"]]

    def find(x, e, t):
        a = clip(e); off, tm = tmpl(e); w = len(tm)
        c0 = int(round(t * SR)) + off; lo, hi = max(0, c0 - span), min(len(x) - w, c0 + span)
        if w < 16 or hi <= lo: return None
        seg = x[lo:hi + w]; num = xcorr(seg, tm)
        cs = np.concatenate(([0.0], np.cumsum(seg * seg))); en = cs[w:w + len(num)] - cs[:len(num)]
        ncc = num / np.maximum(np.sqrt(float(np.dot(tm, tm))) * np.sqrt(np.maximum(en, 0)), 1e-12)
        i = int(np.argmax(ncc)); pos = lo + i - off
        p0 = max(pos, 0); whole = a[p0 - pos:p0 - pos + len(x) - p0]; piece = x[p0:p0 + len(whole)]
        g = float(np.dot(piece, whole) / max(float(np.dot(whole, whole)), 1e-12))
        return pos, float(ncc[i]), g

    cue = lambda e: e.get("cue", e["frame"])
    first = [find(sig, e, cue(e) / fps) for e in ev]
    rows = []
    for i, e in enumerate(ev):
        # The residual is built on a local copy only: the window this event searches, plus its template length.
        a0, a1 = max(0, int(cue(e) * SR / fps) - span - SR), min(len(sig), int(cue(e) * SR / fps) + span + 3 * SR)
        x = sig[a0:a1].copy()
        for j, e2 in enumerate(ev):
            r = first[j]
            if j == i or r is None or r[1] < 0.3 or abs(cue(e2) - cue(e)) > 90: continue
            c = clip(e2); s = r[0] - a0
            u0, u1 = max(0, s), min(len(x), s + len(c))
            if u1 > u0: x[u0:u1] -= r[2] * c[u0 - s:u1 - s]
        got = find(x, e, cue(e) / fps - a0 / SR)
        row = {"key": e.get("key"), "frame": cue(e), "score": e["frame"] - cue(e), "file": e.get("file"), "off": None, "peak": 0.0}
        if got is None: rows.append(row); continue
        pos, peak, g = got
        rows.append({**row, "off": round((pos + a0) / SR * fps - cue(e), 2), "peak": round(peak, 3),
                     "db": round(20 * np.log10(g / e["gain"]), 1) if g > 0 and e.get("gain") else None})
    return {"cues": rows, "bedLag": lag}


def sound(fps):
    got = audio()
    if got is None: return {"none": True}
    x, rows, sum_ = got
    m = x.mean(axis=1); n = len(m); hop = 400; rate = SR / hop
    out = {"I": sum_["I"], "LRA": sum_["LRA"], "peak": sum_["peak"], "secs": round(n / SR, 2)}
    clip = np.abs(x).max(axis=1) >= 0.999
    out["clipSamples"] = int(clip.sum())
    clip_frames = sorted({int(i / SR * fps) for i in np.nonzero(clip)[0]})
    runs = []
    for f in clip_frames:
        if runs and f - runs[-1][1] <= fps: runs[-1][1] = f
        else: runs.append([f, f])
    out["clipRuns"] = runs[:12]
    rms = np.sqrt(np.array([np.mean(m[i:i + 1600] ** 2) for i in range(0, n, 1600)]) + 1e-12)
    db = 20 * np.log10(rms)
    q = db < -55
    sil, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if j - i >= 15: sil.append([i, j])
            i = j
        else: i += 1
    out["silence"] = sil
    env = envelope(m)
    # Rise at a time: mean energy just after against just before, in dB.
    def rise(t):
        a = int(t); w = 3
        if a - w < 0 or a + w >= len(env): return 0.0
        return 10 * float(np.log10(env[a:a + w].mean() / env[a - w:a].mean()))
    ev = spec.get("sfx") or []
    if ev:
        k = rate / fps
        out.update(onsets(m, ev, fps))
        rows_ = []
        for e in ev:
            bestr = max(rise(e["frame"] * k + l * k / 4) for l in range(-4, 13))
            rows_.append((e, bestr))
        out["sfxN"] = len(ev)
        out["sfxBuried"] = [{"frame": e["frame"], "cls": e.get("cls"), "file": e.get("file"), "rise": round(r, 1)} for e, r in rows_ if r < 3]
        cls = {}
        for e, r in rows_: cls.setdefault(e.get("cls"), []).append(r)
        out["sfxByClass"] = {c: {"n": len(v), "riseMed": round(float(np.median(v)), 1), "buried": int(sum(1 for r in v if r < 3))} for c, v in cls.items()}
    # Beat phase of the low band, against the film's grid when it has one.
    low = low_env(m); on = np.maximum(0, np.diff(np.log10(low), prepend=np.log10(low[0])))
    bt = spec.get("beat")
    if bt:
        step = bt["fpb"] / fps * rate; phases = np.arange(0, step, 1.0); scores = []
        for p in phases:
            pos = (p + (bt["first"] / fps * rate) + np.arange(0, (len(on) - p) / step - 2) * step).astype(int)
            pos = pos[pos < len(on)]
            scores.append(float(on[pos].mean()) if len(pos) else 0.0)
        scores = np.array(scores); p = int(scores.argmax()); off = phases[p] / rate * 1000
        if off > step / rate * 500: off -= step / rate * 1000
        out["bedPhaseMs"] = round(float(off), 0); out["bedPhasePeak"] = round(float(scores[p] / (np.median(scores) + 1e-9)), 1)
    else:
        ac = np.correlate(on - on.mean(), on - on.mean(), "full")[len(on) - 1:]
        lo, hi = int(rate * 60 / 200), int(rate * 60 / 60)
        lag = lo + int(np.argmax(ac[lo:hi])); out["bpmGuess"] = round(60 * rate / lag, 1); out["bpmPeak"] = round(float(ac[lag] / ac[0]), 2)
    # Scene table. Momentary loudness from ebur128 at 10 Hz, onset count from the broadband attack.
    atk = np.maximum(0, np.diff(10 * np.log10(env), prepend=10 * np.log10(env[0])))
    def per(a, b):
        if not len(rows): return {}
        t0, t1 = a / fps, b / fps; r = rows[(rows[:, 0] >= t0) & (rows[:, 0] < t1)]; ok = r[r[:, 1] > -70] if len(r) else r
        p = {"M": round(float(np.median(ok[:, 1])), 1) if len(ok) else None, "Mmax": round(float(ok[:, 1].max()), 1) if len(ok) else None}
        s = atk[int(t0 * rate):int(t1 * rate)]; p["hits"] = int(((s > 9) & (np.r_[0, s[:-1]] <= 9)).sum())
        return p
    out["per"] = per
    return out


def main():
    fps = spec.get("fps", 30)
    n, mad, cellmad, flow, conf, kf, std = video()
    scenes = spec.get("scenes")
    a = sound(fps)
    per = a.pop("per", None)
    table = []
    for s in scenes:
        v = scene_video(s["from"], s["to"], n, mad, cellmad, flow, conf, kf) or {}
        table.append({"id": s["id"], "from": s["from"], "to": s["to"], **v, **(per(s["from"], s["to"]) if per else {})})
    gaps = np.diff(kf).tolist() if len(kf) > 1 else []
    res = {"file": FILE, "frames": n, "kfGap": int(np.median(gaps)) if gaps else None, "scenes": table, "audio": a, "cellGrid": [CX, CY], "blank": blanks(n, mad, std)}
    if opt("out"): json.dump(res, open(opt("out"), "w"))


main()
