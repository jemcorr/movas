#!/usr/bin/env python3
"""Phase 5: did each planted defect land in the output? Reads lean-runs/P5-<arm>-<v>/score.json and probe.txt.

d1 T1 s2.l_crank fails; d2 T3 s3.spark1 fails; d3 sample peak near frame 75 >= -0.1 dBFS (clips) and above clean;
d4 T5 s4.plate1 fails; d5 blackdetect finds 46.667..47.0 s; d6 T1 s6.fact fails after frame 1700.
A plant counts as landed only if its probe fires on dN and not on the clean render.
"""
import json
import re
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "lean-runs"
ARMS = "movas remotion hyperframes givemotion fframes revideo helios framefields".split()


def load(arm, v):
    d = RUNS / f"P5-{arm}-{v}"
    s = json.loads((d / "score.json").read_text()) if (d / "score.json").is_file() else None
    p = (d / "probe.txt").read_text() if (d / "probe.txt").is_file() else ""
    fails = {(r["rule"], r.get("id"), r.get("frame")) for r in s["results"] if not r["pass"]} if s else None
    m = re.search(r"Peak level dB: (\S+)", p)
    peak = float(m.group(1)) if m else None
    black = re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", p)
    return fails, peak, black


def probe(v, fails, peak, black):
    if v == "d1": return any(r == "T1" and i == "s2.l_crank" for r, i, _ in fails)
    if v == "d2": return ("T3", "s3.spark1", 660) in fails
    if v == "d3": return peak is not None and peak >= -0.1
    if v == "d4": return any(r == "T5" and i == "s4.plate1" for r, i, _ in fails)
    if v == "d5": return any(abs(float(a) - 46.667) < 0.05 and abs(float(b) - 47.0) < 0.05 for a, b in black)
    if v == "d6": return any(r == "T1" and i == "s6.fact" and (f or 0) > 1700 for r, i, f in fails)


def main():
    out = {}
    print(f"{'arm':12} " + " ".join(f"{v:>4}" for v in ("d1", "d2", "d3", "d4", "d5", "d6")) + "  d3 peak dBFS (clean)")
    for arm in ARMS:
        c = load(arm, "clean")
        if c[0] is None:
            print(f"{arm:12} not scored"); continue
        row = {}
        for v in ("d1", "d2", "d3", "d4", "d5", "d6"):
            d = load(arm, v)
            row[v] = None if d[0] is None else bool(probe(v, *d) and not probe(v, *c))
        row["d3_peak"], row["clean_peak"] = load(arm, "d3")[1], c[1]
        out[arm] = row
        cell = lambda x: " -- " if x is None else (" yes" if x else "  NO")
        print(f"{arm:12} " + " ".join(cell(row[v]) for v in ("d1", "d2", "d3", "d4", "d5", "d6"))
              + f"  {row['d3_peak']} ({row['clean_peak']})")
    (RUNS / "phase5-plants.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
