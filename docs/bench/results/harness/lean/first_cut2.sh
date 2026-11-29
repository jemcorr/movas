#!/usr/bin/env bash
# Lean block A run: one first cut of one arm. Usage: lean/first_cut.sh <arm> <rep>
# Copies templates/<arm>/empty, fills the frozen first-cut prompt, runs claude -p in
# Claude Code's own sandbox (writes only in the work folder, no network), records stream and time.
set -euo pipefail
arm=$1; rep=$2
bench=$(cd "$(dirname "$0")/.." && pwd)
repo=$(cd "$bench/.." && pwd)
run="$bench/lean-runs/A-$arm-$rep"
[ -e "$run" ] && { echo "exists: $run" >&2; exit 2; }
mkdir -p "$run"
cp -c -R "$bench/templates/$arm/empty" "$run/work"
mkdir -p "$run/work/out"

task=$(python3 - "$repo/docs/bench/notes.md" <<'PY'
import json, re, sys
t = open(sys.argv[1]).read()
m = re.search(r"```json note-A\n(.*?)```", t, re.S)
print(json.loads(m.group(1))["wording"])
PY
)
python3 - "$repo/docs/bench/agents/a-first-cut-$arm.md" "$task" > "$run/prompt.txt" <<'PY'
import sys
t = open(sys.argv[1]).read()
body = t.split("=====PROMPT BEGIN=====\n", 1)[1].split("=====PROMPT END=====", 1)[0]
body = body.replace("{{TASK}}", sys.argv[2]).replace("{{WALL_CAP_MIN}}", "90").replace("{{OUTPUT_CAP}}", "600,000")
excl = {"movas": "./movas", "remotion": "npx remotion", "hyperframes": "npx hyperframes"}[sys.argv[1].split("a-first-cut-")[1][:-3]]
line = f"The browser cannot start inside the shell sandbox, so {excl} is let out of it: run {excl} directly, not through timeout, env or another wrapper."
body = body.replace("{{RUN_RULE}}", "Your shell runs in a sandbox: it can write only inside this directory and has no network. " + line)
if "hyperframes" in sys.argv[1]:
    body = body.replace("Do not update or add any package.", "Do not update or add any package. There is no network: GSAP 3.15 is in vendor/gsap/, and the browser is already set.")
sys.stdout.write(body)
PY

cat > "$run/settings.json" <<'JSON'
{
  "sandbox": {
    "enabled": true,
    "autoAllowBashIfSandboxed": true,
    "allowUnsandboxedCommands": false,
    "network": { "allowedDomains": [], "allowLocalBinding": true }
  },
  "permissions": { "deny": ["WebFetch", "WebSearch"] }
}
JSON
case $arm in
  movas) excl="./movas" ;;
  remotion) excl="npx remotion" ;;
  hyperframes) excl="npx hyperframes" ;;
esac
cat > "$run/settings.json" <<JSON
{
  "sandbox": {
    "enabled": true,
    "autoAllowBashIfSandboxed": true,
    "allowUnsandboxedCommands": false,
    "excludedCommands": ["$excl"],
    "network": { "allowedDomains": [], "allowLocalBinding": true }
  },
  "permissions": { "allow": ["Bash($excl:*)"], "deny": ["WebFetch", "WebSearch"] }
}
JSON

cd "$run/work"
if [ "$arm" = hyperframes ]; then
  export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_NO_UPDATE_CHECK=1 HYPERFRAMES_SKIP_SKILLS=1 HYPERFRAMES_NO_AUTO_INSTALL=1
  export HYPERFRAMES_BROWSER_PATH="$bench/templates/remotion/empty/node_modules/.remotion/chrome-headless-shell/mac-arm64/chrome-headless-shell-mac-arm64/chrome-headless-shell"
fi
start=$(date +%s)
/usr/bin/time -l -o "$run/time.txt" \
  claude -p "$(cat "$run/prompt.txt")" \
    --model claude-opus-5-5 --effort high \
    --output-format stream-json --verbose \
    --setting-sources project --strict-mcp-config --settings "$run/settings.json" \
    --permission-mode acceptEdits \
    --disallowedTools WebFetch WebSearch Agent \
    > "$run/stream.jsonl" 2> "$run/stderr.log" &
pid=$!
# 90 min wall cap
( sleep 5400; kill -TERM $pid 2>/dev/null && echo "wall cap hit" >> "$run/stderr.log" ) &
cap=$!
wait $pid || true
kill $cap 2>/dev/null || true
echo $(( $(date +%s) - start )) > "$run/wall_s.txt"
echo "done $arm $rep wall=$(cat "$run/wall_s.txt")s"
