#!/usr/bin/env bash
# Score one phase-5 render with the base rules, plus direct plant probes. Usage: lean/score5.sh <P5 run name>
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd); cd "$bench"
r=$1; v=lean-runs/$r/work/out/master.mp4
export UV_CACHE_DIR=$bench/tools/_scorer/uv-cache
uv run --project scripts --frozen python engine/score.py $v --json lean-runs/$r/score.json > lean-runs/$r/score.txt 2>&1
{
  echo "peak: $(ffmpeg -nostdin -v info -ss 2.4 -t 1 -i $v -af astats=metadata=0 -vn -f null - 2>&1 | grep -m1 'Peak level dB' )"
  echo "black: $(ffmpeg -nostdin -v info -i $v -vf blackdetect=d=0.1:pix_th=0.02 -an -f null - 2>&1 | grep -o 'black_start:[0-9.]* black_end:[0-9.]*' | tr '\n' ' ')"
} > lean-runs/$r/probe.txt
echo "$r $(tail -1 lean-runs/$r/score.txt)"
