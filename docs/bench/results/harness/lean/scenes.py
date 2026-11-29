#!/usr/bin/env python3
"""Scenes done (T1 to T5 all pass per scene, T6 on the film) from score_base.py JSON files."""
import json, sys
from collections import defaultdict

for path in sys.argv[1:]:
    d = json.load(open(path))
    per = defaultdict(dict)
    t6 = None
    for r in d["results"]:
        if r["rule"] == "T6":
            t6 = r["pass"]
            continue
        per[r["scene"]][r["rule"]] = per[r["scene"]].get(r["rule"], True) and r["pass"]
    done = [s for s, rules in sorted(per.items()) if all(rules.values())]
    fails = {s: sorted(k for k, v in rules.items() if not v) for s, rules in sorted(per.items()) if not all(rules.values())}
    print(f"{path}: T6={t6} scenes done {len(done)}/6 {done} fails={fails}")
