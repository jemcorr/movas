#!/usr/bin/env bash
# One tricky note chain (tricky-prereg.md §4). Usage: tricky/chain.sh <arm> <rep> <reference run folder> <port>
# <reference run folder> is the arm's confirmed reference (lean-runs/tricky/refs.json, whose re-render passed). C1..C6
# run in order, each a fresh session on the project the previous note left (a failed note does not stop the chain),
# each re-rendered by the bench and scored with --state C1+..+Cn --note Cn. Runs: lean-runs/tricky/chain-<arm>-<rep>/C<n>.
set -uo pipefail
arm=$1; rep=$2; ref=$3; port=$4
bench=$(cd "$(dirname "$0")/.." && pwd)
c="$bench/lean-runs/tricky/chain-$arm-$rep"; mkdir -p "$c"
prev="$ref/work"; state=""
for n in 1 2 3 4 5 6; do
  state=${state:+$state+}C$n; d="$c/C$n"
  if [ ! -f "$d/score_rc.txt" ]; then
    # Resume: a note whose session already ran (wall_s.txt) is only re-rendered and scored again.
    [ -f "$d/wall_s.txt" ] || MOVAS_PORT=$port "$bench/tricky/run.sh" "$arm" "C$n" "$d" "$prev"
    MOVAS_PORT=$port "$bench/tricky/rerender.sh" "$d" "$arm"
    "$bench/tricky/score.sh" "$d" "$state" "C$n"
  fi
  prev="$d/work"
done
echo "chain $arm $rep finished"
