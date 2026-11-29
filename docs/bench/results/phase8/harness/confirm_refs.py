#!/usr/bin/env python3
"""Confirms each arm's reference (tricky-prereg.md §4, owner 2026-11-26). Chains are scored on bench re-renders, so a
reference must reproduce. For each arm, candidates (lean-runs/tricky/candidates.json, best first) are copied to
lean-runs/tricky/ref-<arm>-<k>, re-rendered by the bench and scored --state base; the first that passes is the arm's
reference. Writes lean-runs/tricky/refs.json {arm: ref folder or null}. One render at a time.
Usage: tricky/confirm_refs.py"""
import json, os, subprocess
from pathlib import Path
bench = Path(__file__).resolve().parents[1]
root = bench / "lean-runs" / "tricky"
ARMS = "control fframes framefields givemotion helios hyperframes movas remotion revideo".split()
cands = json.load(open(root / "candidates.json"))
refs = {}
for arm in ARMS:
    refs[arm] = None
    for k, cand in enumerate(cands.get(arm) or [], 1):
        d = root / f"ref-{arm}-{k}"
        if not (d / "score_rc.txt").exists():
            d.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-c", "-R", f"{cand}/work", str(d / "work")], check=True)
            for f in ("REPORT.md", "RETRO.md"):
                (d / "work" / f).unlink(missing_ok=True)
            subprocess.run(["python3", str(bench / "tricky" / "seatbelt.py"), str(d)], check=True, stdout=subprocess.DEVNULL)
            (d / "source.txt").write_text(cand + "\n")
            subprocess.run([str(bench / "tricky" / "rerender.sh"), str(d), arm])
            subprocess.run([str(bench / "tricky" / "score.sh"), str(d), "base"])
        if (d / "score_rc.txt").read_text().strip() == "0":
            refs[arm] = str(d)
            break
(root / "refs.json").write_text(json.dumps(refs, indent=1) + "\n")
print(json.dumps(refs, indent=1))
