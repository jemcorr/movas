#!/usr/bin/env bash
# Score one phase-3 run: base rules plus its card, U against the arm's reference. Usage: lean/score3.sh <run name>
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd); cd "$bench"
r=$1; card=${r%%-*}; rest=${r#*-}; arm=${rest%-*}
export UV_CACHE_DIR=$bench/tools/_scorer/uv-cache
uv run --project scripts --frozen python engine/score.py lean-runs/$r/work/out/master.mp4 --card $card \
  --ref templates/$arm/ref/out/master.mp4 --json lean-runs/$r/score.json > lean-runs/$r/score.txt 2>&1
python3 lean/metrics.py lean-runs/$r > lean-runs/$r/metrics.json 2>/dev/null
echo "$r $(tail -1 lean-runs/$r/score.txt)"
