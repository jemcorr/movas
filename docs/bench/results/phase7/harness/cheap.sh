#!/usr/bin/env bash
# Cheap-notes rerun (docs/bench/cheap-notes-prereg.md): notes N1..N6 x {movas, remotion} x settings x 3 reps.
# Usage: lean/cheap.sh run [setting...]   settings: sonnet-low haiku-medium haiku-low (default: all three)
#        lean/cheap.sh score               score + telemetry every finished run, then lean/table_cheap.py
# Runs live in lean-runs/cheap/<setting>/<card>-<arm>-<rep>. Order: rep-major; inside a rep, (setting, arm, card)
# shuffled with seed 70 + rep. 6 at a time. Each job gets its own MOVAS_PORT (5000 + job index), also in rerender.
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
cd "$bench"
root=lean-runs/cheap
mkdir -p "$root"

if [ "${1:-}" = score ]; then
  export UV_CACHE_DIR=$bench/tools/_scorer/uv-cache
  for d in "$root"/*/N?-*-?; do
    [ -f "$d/render_rc.txt" ] || { echo "unfinished: $d"; continue; }
    r=$(basename "$d"); card=${r%%-*}; rest=${r#*-}; arm=${rest%-*}
    [ -f "$d/score.json" ] || uv run --project scripts --frozen python engine/score.py "$d/work/out/master.mp4" --card "$card" \
      --ref "templates/$arm/ref/out/master.mp4" --json "$d/score.json" > "$d/score.txt" 2>&1
    python3 lean/metrics.py "$d" > "$d/metrics.json" 2>/dev/null
    python3 lean/telemetry.py "$d" > /dev/null
    echo "$d $(tail -1 "$d/score.txt")"
  done
  python3 lean/table_cheap.py
  exit
fi

[ "${1:-}" = run ] || { echo "usage: lean/cheap.sh run [setting...] | score" >&2; exit 2; }
shift
settings=${*:-sonnet-low haiku-medium haiku-low}
SETTINGS="$settings" python3 - > "$root/jobs" <<'PY'
import os, random
settings = os.environ["SETTINGS"].split()
i = 0
for rep in (1, 2, 3):
    jobs = [(s, a, c) for s in settings for a in ("movas", "remotion") for c in ("N1", "N2", "N3", "N4", "N5", "N6")]
    random.Random(70 + rep).shuffle(jobs)
    for s, a, c in jobs:
        print(s, a, c, rep, 5000 + i)
        i += 1
PY
job() { s=$1; a=$2; c=$3; r=$4; port=$5; d=lean-runs/cheap/$s/$c-$a-$r
  [ -e "$d/render_rc.txt" ] && { echo "skip $s $c $a $r"; return; }
  mkdir -p "lean-runs/cheap/$s"
  m=${s%-*}; e=${s#*-}
  MOVAS_PORT=$port LEAN_RUNS=$PWD/lean-runs/cheap/$s BENCH_MODEL=claude-$m-5-5 BENCH_EFFORT=$e lean/run.sh "$a" "$c" "$r" \
    && MOVAS_PORT=$port lean/rerender.sh "$d" "$a"; }
export -f job
echo "cheap start $(date) settings=$settings" >> "$root/run.log"
xargs -P 6 -L 1 bash -c 'job "$0" "$1" "$2" "$3" "$4" 2>&1' < "$root/jobs" >> "$root/run.log"
echo "cheap finished $(date)" >> "$root/run.log"
