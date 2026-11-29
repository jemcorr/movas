#!/usr/bin/env bash
# Scores one tricky run and writes its telemetry. Usage: tricky/score.sh <run folder> <state> [note]
#   A first cut: tricky/score.sh <run> base.   A note: tricky/score.sh <run> C1+C2 C2.
# Writes <run>/score.json, score.txt, score_rc.txt, telemetry.json.
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
run=$(cd "$1" && pwd); state=$2; note=${3:-}
m="$run/work/out/master.mp4"
if [ ! -f "$m" ]; then echo "no master" > "$run/score.txt"; echo 1 > "$run/score_rc.txt"; else
  (cd "$bench/tricky-score" && .venv/bin/python score.py "$m" --state "$state" ${note:+--note "$note"} --json "$run/score.json") > "$run/score.txt" 2>&1
  echo $? > "$run/score_rc.txt"
fi
python3 "$bench/lean/telemetry.py" "$run" > /dev/null 2>&1 || echo "telemetry failed: $run" >&2
echo "score $(basename "$run") $state ${note:-} rc=$(cat "$run/score_rc.txt")"
