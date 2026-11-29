#!/usr/bin/env python3
"""Collect every number of the lean study into docs/bench/results (tracked) and pack the raw evidence.

Tracked: runs.json (every agent run: cost, wall, report, score summary), phase*.json, phase5-catches.json,
harness/ (a copy of bench/lean, bench/engine and each arm's render.sh/env.sh). Raw: a tar of lean-runs without
work trees, plus the eight reference masters, into the evidence folder given as argv[1].
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1]
RUNS = BENCH / "lean-runs"
OUT = BENCH.parent / "docs" / "bench" / "results"
ARMS = "movas remotion hyperframes givemotion fframes revideo helios framefields".split()


def summary(d):
    p = d / "score.txt"
    if not p.is_file():
        return None
    last = [l for l in p.read_text(errors="replace").splitlines() if l.startswith("SUMMARY")]
    if not last:
        return None
    return {k: v for k, v in re.findall(r"(\w+) (\d+/\d+)", last[-1])}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    runs = {}
    for d in sorted(RUNS.iterdir()):
        if not d.is_dir() or ".old-" in d.name or not re.match(r"^(A|N\d|F\d)-", d.name):
            continue
        m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").is_file() else {}
        m.pop("master", None)
        ssim = None
        if (d / "ssim_vs_remotion.log").is_file():
            s = re.findall(r"All:([0-9.]+)", (d / "ssim_vs_remotion.log").read_text())
            ssim = float(s[-1]) if s else None
        runs[d.name] = {**m, "score": summary(d), "ssim_vs_remotion": ssim}
    (OUT / "runs.json").write_text(json.dumps(runs, indent=1))
    for f in ("phase3-table.json", "phase4.json", "phase4-window.json", "phase5-plants.json", "phase4-table.txt"):
        if (RUNS / f).is_file():
            shutil.copy2(RUNS / f, OUT / f)
    p5 = {a: {"clean": summary(RUNS / f"P5-{a}-clean"), **{v: summary(RUNS / f"P5-{a}-{v}") for v in
              ("d1", "d2", "d3", "d4", "d5", "d6")}} for a in ARMS}
    (OUT / "phase5-scores.json").write_text(json.dumps(p5, indent=1))
    h = OUT / "harness"
    for src in ("lean", "engine"):
        shutil.copytree(BENCH / src, h / src, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.png"))
    for a in ARMS:
        for f in ("render.sh", "env.sh"):
            s = BENCH / "templates" / a / f
            if s.is_file():
                (h / "templates" / a).mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, h / "templates" / a / f)
    if len(sys.argv) > 1:
        dest = Path(sys.argv[1]); dest.mkdir(parents=True, exist_ok=True)
        subprocess.run(["tar", "-c", "--exclude=*/work", "--exclude=*/home", "--exclude=*/tmp", "--exclude=*.old-*",
                        "--exclude=*/cold-aside-*", "-f", str(dest / "lean-runs.tar"), "-C", str(BENCH), "lean-runs"], check=True)
        subprocess.run(["zstd", "-q", "-f", "--rm", "-10", str(dest / "lean-runs.tar")], check=True)
        for a in ARMS:
            shutil.copy2(BENCH / "templates" / a / "ref" / "out" / "master.mp4", dest / f"ref-{a}.mp4")
    print(f"{len(runs)} runs -> {OUT}")


if __name__ == "__main__":
    main()
