#!/usr/bin/env python3
"""Ranks each arm's reference candidates (tricky-prereg.md §4): its first cuts whose score.py --state base exited 0,
highest parity.y first. Writes lean-runs/tricky/candidates.json {arm: [run folder, ...]} and prints a table.
tricky/confirm_refs.py then re-renders them in order and keeps the first whose re-render also passes.
Usage: tricky/pick_refs.py"""
import json
from pathlib import Path
root = Path(__file__).resolve().parents[1] / "lean-runs" / "tricky"
ARMS = "control fframes framefields givemotion helios hyperframes movas remotion revideo".split()
refs = {}
for arm in ARMS:
    ok = []
    for rep in (1, 2, 3):
        d = root / f"A-{arm}-{rep}"
        rc = (d / "score_rc.txt").read_text().strip() if (d / "score_rc.txt").exists() else "missing"
        y = None
        if rc == "0":
            y = next(c["measured"] for c in json.load(open(d / "score.json"))["checks"] if c["check"] == "parity.y")
            ok.append((y, str(d)))
        print(f"{arm:12} rep {rep}: rc {rc} parity.y {y}")
    refs[arm] = [d for _, d in sorted(ok, reverse=True)]
(root / "candidates.json").write_text(json.dumps(refs, indent=1) + "\n")
print(json.dumps(refs, indent=1))
