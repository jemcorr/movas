#!/usr/bin/env python3
"""Prints the tricky round's chain progress: per chain, each note's state, cost and failed checks."""
import json, os, glob, subprocess, time
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lean-runs", "tricky")
print(time.strftime("%H:%M"), "sessions", subprocess.run("ps -axo args | grep '^claude -p' | grep -c sonnet", shell=True, capture_output=True, text=True).stdout.strip())
tot = 0.0
for c in sorted(glob.glob(f"{root}/chain-*")):
    parts = []
    for n in range(1, 7):
        d = f"{c}/C{n}"
        if not os.path.isdir(d): break
        cost = None
        if os.path.exists(f"{d}/telemetry.json"):
            cost = json.load(open(f"{d}/telemetry.json")).get("cost_usd") or 0; tot += cost
        if os.path.exists(f"{d}/score_rc.txt"):
            ok = open(f"{d}/score_rc.txt").read().strip() == "0"
            fails = [] if ok else (json.load(open(f"{d}/score.json")).get("failed") if os.path.exists(f"{d}/score.json") else ["no master"])
            parts.append(f"C{n} {'ok' if ok else 'FAIL ' + ','.join(fails)} ${cost or 0:.2f}")
        else:
            parts.append(f"C{n} running")
    print(os.path.basename(c), "|", " | ".join(parts))
print(f"chain spend ${tot:.2f}")
