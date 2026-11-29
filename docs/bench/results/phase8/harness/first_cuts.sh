#!/usr/bin/env bash
# Tricky round first cuts (tricky-prereg.md §4): 9 arms x 3 reps, rep-major. Inside a rep the arms are shuffled with
# seed 80 + rep and split into a block of 5 and a block of 4; a block's arms start together, the next block starts
# when its last run ends. Each run: tricky/run.sh A, then tricky/score.sh <run> base on the agent's out/master.mp4;
# with no master, the bench re-render makes one first. Runs: lean-runs/tricky/A-<arm>-<rep>. Skips finished runs.
# Usage: tricky/first_cuts.sh [rep...]   Smoke runs (prereg §3.5): TRICKY_ROOT=<bench>/lean-runs/tricky-smoke tricky/first_cuts.sh 1
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
root=${TRICKY_ROOT:-$bench/lean-runs/tricky}; mkdir -p "$root"
reps=${*:-1 2 3}
one() { arm=$1; rep=$2; port=$3; d="$root/A-$arm-$rep"
  [ -f "$d/score_rc.txt" ] && { echo "skip $arm $rep"; return; }
  MOVAS_PORT=$port "$bench/tricky/run.sh" "$arm" A "$d" "$bench/templates/$arm/tricky-empty"
  [ -f "$d/work/out/master.mp4" ] || MOVAS_PORT=$port "$bench/tricky/rerender.sh" "$d" "$arm"
  "$bench/tricky/score.sh" "$d" base; }
for rep in $reps; do
  arms=$(python3 -c "import random;a='control fframes framefields givemotion helios hyperframes movas remotion revideo'.split();random.Random(80+$rep).shuffle(a);print(' '.join(a))")
  set -- $arms
  i=0
  for block in "$1 $2 $3 $4 $5" "$6 $7 $8 $9"; do
    echo "rep $rep block: $block $(date)" >> "$root/first_cuts.log"
    for arm in $block; do one "$arm" "$rep" $(( 5100 + rep * 10 + i )) >> "$root/first_cuts.log" 2>&1 & i=$((i+1)); done
    wait
  done
done
echo "first cuts finished $(date)" >> "$root/first_cuts.log"
