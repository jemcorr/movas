#!/usr/bin/env bash
# Run one command inside an existing run folder's Seatbelt profile, as an agent run would.
# Usage: lean/sbx_in.sh <run folder> <arm> '<command>'   (cwd: <run>/work; env: templates/<arm>/env.sh)
set -uo pipefail
run=$(cd "$1" && pwd); arm=$2; cmd=$3
bench=$(cd "$(dirname "$0")/.." && pwd)
[ -f "$bench/templates/$arm/env.sh" ] && . "$bench/templates/$arm/env.sh"
export HOME="$run/home" TMPDIR="$run/tmp"
cd "$run/work"
sandbox-exec -f "$run/seatbelt.sb" /bin/bash -c "$cmd"
