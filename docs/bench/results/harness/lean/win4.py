#!/usr/bin/env python3
"""Window check for phase 4 n1/n3 outputs: min per-frame SSIM inside the note's changed frames, against the
note's film (should be ~1) and against the unchanged reference (should be clearly lower)."""
import json, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
B = Path(__file__).resolve().parents[1]; R = B / "lean-runs"
WIN = {"n1": (1695, 1799), "n3": (420, 449)}
def mins(a, b, lo, hi):
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(a), "-i", str(b), "-lavfi",
        f"[0:v]trim=start_frame={lo}:end_frame={hi + 1}[x];[1:v]trim=start_frame={lo}:end_frame={hi + 1}[y];[x][y]ssim=stats_file=-",
        "-f", "null", "-"], capture_output=True, text=True)
    v = [float(m) for m in re.findall(r"All:([0-9.]+)", p.stdout)]
    return min(v) if v else None
jobs = []
for p in sorted(R.glob("P4-*-[123]")):
    if "kinetograph" in p.name or ".old" in p.name: continue
    arm = p.name[3:].rsplit("-", 1)[0]
    for lab, card in (("n1", "N1"), ("n3", "N3")):
        jobs.append((p.name, lab, p / f"work/out/{lab}.mp4", R / f"{card}-{arm}-1/work/out/master.mp4", B / f"templates/{arm}/ref/out/master.mp4"))
def run(j):
    name, lab, out, want, ref = j
    lo, hi = WIN[lab]
    return name, lab, mins(out, want, lo, hi), mins(out, ref, lo, hi), mins(want, ref, lo, hi)
with ThreadPoolExecutor(10) as ex:
    res = list(ex.map(run, jobs))
for r in res:
    flag = "" if r[2] and r[2] > 0.99 else "  <-- STALE?"
    print(f"{r[0]:18} {r[1]}  vs note {r[2]:.4f}  vs ref {r[3]:.4f}  (note vs ref {r[4]:.4f}){flag}")
json.dump(res, open(R / "phase4-window.json", "w"), indent=1)
