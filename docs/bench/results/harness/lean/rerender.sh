#!/usr/bin/env bash
# Re-render a run's work folder with templates/<arm>/render.sh inside the run's Seatbelt profile.
# Usage: lean/rerender.sh <run folder> <arm>. Keeps the agent's own out/master.mp4 as out/agent-master.mp4.
# Writes <run>/render_s.txt, <run>/render.log, <run>/render_rc.txt.
set -uo pipefail
run=$(cd "$1" && pwd); arm=$2
bench=$(cd "$(dirname "$0")/.." && pwd)
[ -f "$bench/templates/$arm/env.sh" ] && . "$bench/templates/$arm/env.sh"
export HOME="$run/home" TMPDIR="$run/tmp"
cd "$run/work"
mkdir -p out
[ -f out/master.mp4 ] && mv out/master.mp4 out/agent-master.mp4
start=$(python3 -c 'import time;print(time.time())')
sandbox-exec -f "$run/seatbelt.sb" /bin/bash "$bench/templates/$arm/render.sh" > "$run/render.log" 2>&1
rc=$?
python3 -c "import time;print(round(time.time()-$start,2))" > "$run/render_s.txt"
echo $rc > "$run/render_rc.txt"
[ -f out/master.mp4 ] || echo "no out/master.mp4" >> "$run/render.log"
echo "rerender $arm rc=$rc $(cat "$run/render_s.txt")s"
