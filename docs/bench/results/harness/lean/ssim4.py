#!/usr/bin/env python3
"""Phase 4 correctness pass in parallel: SSIM of every output against the film it should equal; writes into phase4.json."""
import json, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
B = Path(__file__).resolve().parents[1]; R = B / "lean-runs"
res = json.loads((R / "phase4.json").read_text())
jobs = []
for key, rs in res["runs"].items():
    arm = key.split("-")[1] if key.startswith("kinetograph") else key.rsplit("-", 1)[0]
    want = {"full": B / "templates" / arm / "ref/out/master.mp4", "noop": B / "templates" / arm / "ref/out/master.mp4",
            "n1": R / f"N1-{arm}-1/work/out/master.mp4", "n3": R / f"N3-{arm}-1/work/out/master.mp4"}
    for r in rs:
        jobs.append((r, R / f"P4-{key}/work/out/{r['label']}.mp4", want[r["label"]]))
def ssim(j):
    r, a, b = j
    p = subprocess.run(f"ffmpeg -nostdin -v info -i '{a}' -i '{b}' -lavfi '[0:v][1:v]ssim' -f null - 2>&1 | grep -o 'All:[0-9.]*'",
                       shell=True, capture_output=True, text=True)
    r["ssim"] = float(p.stdout.split(":")[1]) if p.stdout.strip() else None
with ThreadPoolExecutor(10) as ex:
    list(ex.map(ssim, jobs))
(R / "phase4.json").write_text(json.dumps(res, indent=1))
print("ssim done", len(jobs))
