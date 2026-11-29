#!/usr/bin/env bash
# Run one command inside the bench Seatbelt profile, in a fresh copy of a template, as an agent run would.
# Usage: lean/sbx.sh <arm> '<command>'     (template: templates/<arm>/empty)
# Prints the command's output, then the probe folder. The probe is lean-runs/PROBE-<arm>-<timestamp>.
set -euo pipefail
arm=$1; cmd=$2
bench=$(cd "$(dirname "$0")/.." && pwd)
run="$bench/lean-runs/PROBE-$arm-$(date +%H%M%S)"
mkdir -p "$run"
cp -c -R "$bench/templates/$arm/empty" "$run/work"
python3 "$bench/lean/seatbelt_run.py" "$run" > /dev/null
[ -f "$bench/templates/$arm/env.sh" ] && . "$bench/templates/$arm/env.sh"
export HOME="$run/home" TMPDIR="$run/tmp"
cd "$run/work"
set +e
sandbox-exec -f "$run/seatbelt.sb" /bin/bash -c "$cmd"
rc=$?
echo "--- exit $rc; probe: $run"
exit $rc
