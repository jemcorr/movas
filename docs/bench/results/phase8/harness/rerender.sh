#!/usr/bin/env bash
# Tricky round re-render: lean/rerender.sh with templates/<arm>/render-tricky.sh where an arm has one.
# Usage: tricky/rerender.sh <run folder> <arm>
# Hung renders (amendment 2, owner 2026-11-27): a render with no progress for 30 min (render.log's last lines and the
# size of work/out unchanged) is killed and run once more; if the second attempt also fails or hangs, render_rc is
# nonzero and the note is scored without a master. Attempts are logged in <run>/render_attempts.txt.
set -uo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
run=$(cd "$1" && pwd); arm=$2
script="$bench/templates/$arm/render-tricky.sh"; [ -f "$script" ] || script="$bench/templates/$arm/render.sh"
[ -f "$bench/templates/$arm/env.sh" ] && . "$bench/templates/$arm/env.sh"
export HOME="$run/home" TMPDIR="$run/tmp"
cd "$run/work"; mkdir -p out
[ -f out/master.mp4 ] && mv out/master.mp4 out/agent-master.mp4
cp "$script" "$run/render-bench.sh"
STALL=${TRICKY_STALL_S:-1800}
progress() { printf '%s %s' "$(tail -n 5 "$run/render.log" 2>/dev/null | shasum | cut -c1-16)" "$(du -sk out 2>/dev/null | cut -f1)"; }
attempt() {
  sandbox-exec -f "$run/seatbelt.sb" /bin/bash "$run/render-bench.sh" > "$run/render.log" 2>&1 &
  local pid=$! last="" since=$(date +%s)
  while kill -0 $pid 2>/dev/null; do
    sleep 30
    local now; now=$(progress)
    if [ "$now" != "$last" ]; then last=$now; since=$(date +%s)
    elif [ $(( $(date +%s) - since )) -ge $STALL ]; then
      pkill -TERM -P $pid 2>/dev/null; kill -TERM $pid 2>/dev/null; sleep 5
      pkill -KILL -P $pid 2>/dev/null; kill -KILL $pid 2>/dev/null
      echo "hung: no progress for ${STALL}s, killed" >> "$run/render.log"; wait $pid 2>/dev/null; return 124
    fi
  done
  wait $pid
}
start=$(python3 -c 'import time;print(time.time())')
rc=1
for k in $(seq 1 ${TRICKY_ATTEMPTS:-2}); do
  attempt; rc=$?
  echo "attempt $k rc=$rc $(date +%H:%M:%S)" >> "$run/render_attempts.txt"
  [ $rc = 0 ] && [ -f out/master.mp4 ] && break
  [ $rc = 124 ] || break
  cp "$run/render.log" "$run/render.attempt$k.log"; rm -f out/master.mp4
done
python3 -c "import time;print(round(time.time()-$start,2))" > "$run/render_s.txt"
echo $rc > "$run/render_rc.txt"
[ -f out/master.mp4 ] || echo "no out/master.mp4" >> "$run/render.log"
echo "rerender $arm rc=$rc $(cat "$run/render_s.txt")s"
