#!/usr/bin/env python3
"""C6 secondary score (docs/bench/tricky-run.md, amendment 4, post hoc).

Reads each chain's C6/score.json and re-applies the run's own frozen `strings` and `caption.colour` thresholds to the scene
caption rows only (ids `sN.tK`). The frozen C6 result is not changed. Writes <root>/c6-secondary.json.
Usage: tricky/c6_secondary.py [root]   (default lean-runs/tricky)
"""
import glob, json, re, sys
from pathlib import Path

ROW = re.compile(r"^s\d\.t\d$")
root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "lean-runs/tricky")
out = {}
for p in sorted(root.glob("chain-*/C6/score.json")):
    d = json.load(open(p))
    th = {c["check"]: c["threshold"] for c in d["checks"]}   # the run's own calibrated thresholds
    STRINGS_MIN, CAPTION_DY = th["strings"], th["caption.colour"]
    rows = [r for r in d["rows"].get("strings", []) if ROW.match(r["id"])]
    bad_s = sorted({r["id"] for r in rows if r["min"] < STRINGS_MIN})
    bad_c = sorted({r["id"] for r in rows if "interior_dy" in r and abs(r["interior_dy"]) > CAPTION_DY})
    ids = {r["id"] for r in rows}
    out[p.parts[-3]] = {"rows": len(ids), "strings_fail": bad_s, "caption_fail": bad_c, "pass": bool(rows) and not bad_s and not bad_c}
    print(f"{p.parts[-3]:22} rows {len(ids):2}  {'PASS' if out[p.parts[-3]]['pass'] else 'FAIL'}  strings {bad_s}  colour {bad_c}")
(root / "c6-secondary.json").write_text(json.dumps(out, indent=1) + "\n")
