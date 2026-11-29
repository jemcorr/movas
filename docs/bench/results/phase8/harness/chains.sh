#!/usr/bin/env bash
# Tricky round chains (tricky-prereg.md §4): 3 per arm with a reference (lean-runs/tricky/refs.json, from tricky/pick_refs.py and
# tricky/confirm_refs.py), rep-major, shuffled inside a rep with seed 90 + rep, 6 at a time, each with its own port.
# Usage: tricky/chains.sh
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
root="$bench/lean-runs/tricky"
[ -f "$root/refs.json" ] || { echo "no refs.json: run tricky/pick_refs.py" >&2; exit 2; }
python3 - "$root/refs.json" > "$root/chain_jobs" <<'PY'
import json, random, sys
refs = {a: r for a, r in json.load(open(sys.argv[1])).items() if r}
i = 0
for rep in (1, 2, 3):
    arms = sorted(refs); random.Random(90 + rep).shuffle(arms)
    for a in arms:
        print(a, rep, refs[a], 5300 + i); i += 1
PY
echo "chains start $(date)" >> "$root/chains.log"
xargs -P 6 -L 1 "$bench/tricky/chain.sh" < "$root/chain_jobs" >> "$root/chains.log" 2>&1
echo "chains finished $(date)" >> "$root/chains.log"
