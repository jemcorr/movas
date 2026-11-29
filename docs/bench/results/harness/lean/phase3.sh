#!/usr/bin/env bash
# Phase 3: notes N1..N6 x 8 arms x 3 reps, 6 at a time. Order: rep-major, (arm, card) shuffled with seed 3 per rep.
# Each job: lean/run.sh <arm> <card> <rep>, then lean/rerender.sh. Log: lean-runs/phase3.log
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
cd "$bench"
python3 - > lean-runs/phase3.jobs <<'PY'
import random
arms = "movas remotion hyperframes givemotion fframes revideo helios framefields".split()
cards = ["N1", "N2", "N3", "N4", "N5", "N6"]
for rep in (1, 2, 3):
    jobs = [(a, c) for a in arms for c in cards]
    random.Random(3 + rep).shuffle(jobs)
    for a, c in jobs:
        print(a, c, rep)
PY
job() { a=$1; c=$2; r=$3; d=lean-runs/$c-$a-$r
  [ -e "$d/render_rc.txt" ] && { echo "skip $c $a $r"; return; }
  lean/run.sh "$a" "$c" "$r" && lean/rerender.sh "$d" "$a"; }
export -f job
xargs -P 6 -L 1 bash -c 'job "$0" "$1" "$2" 2>&1' < lean-runs/phase3.jobs >> lean-runs/phase3.log
echo "phase3 finished $(date)" >> lean-runs/phase3.log
