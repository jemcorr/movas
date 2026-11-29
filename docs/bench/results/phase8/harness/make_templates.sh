#!/usr/bin/env bash
# Builds templates/<arm>/tricky-empty for the tricky round (docs/bench/tricky-prereg.md, section 3, prerequisite 3).
# Each tool arm's template is its simple-round templates/<arm>/empty (the tool's own start command) with FILM.md
# replaced by docs/bench/film-tricky-agent.md. movas is new_film.py of the bench v0.2.2 install. The control arm is
# FILM.md, assets/ and out/. Refuses to overwrite a template that exists. Writes templates/tricky-templates.sha256.
# Usage: tricky/make_templates.sh
set -euo pipefail
bench=$(cd "$(dirname "$0")/.." && pwd)
repo=$(cd "$bench/.." && pwd)
film="$repo/docs/bench/film-tricky-agent.md"
cd "$bench"
python3 tricky-score/make_agent_film.py "$repo/docs/bench/film-tricky.md" "$bench/tricky/.agent-check.md" > /dev/null
cmp -s "$bench/tricky/.agent-check.md" "$film" || { echo "film-tricky-agent.md does not match make_agent_film.py output" >&2; exit 1; }
rm "$bench/tricky/.agent-check.md"

for arm in fframes framefields givemotion helios hyperframes remotion revideo; do
  t="templates/$arm/tricky-empty"
  [ -e "$t" ] && { echo "exists: $t" >&2; exit 2; }
  cp -c -R "templates/$arm/empty" "$t"
  cp "$film" "$t/FILM.md"
done

# Helios: the CLI takes the film's length on the command line, and notes C1 and C5 change it. The project's own
# render.sh holds it, so the agent and the bench re-render read the same value.
cat > templates/helios/tricky-empty/render.sh <<'SH'
#!/bin/bash
# Renders index.html to the path in $1 (default out/film.mp4). DURATION is the film's length in seconds.
set -e
DURATION=90
HELIOS_BROWSER_ARGS="--allow-file-access-from-files" npx @helios-project/cli render index.html -o "${1:-out/film.mp4}" --width 1080 --height 1920 --fps 30 --duration "$DURATION" --mode dom
SH
chmod +x templates/helios/tricky-empty/render.sh

# movas: templates/movas/tricky-empty was written by tools/movas-0.2.2/tool/new_film.py; give it the bench's
# .movasrc form (paths relative to the film, the browser wrapper without its own sandbox) and the film's files.
t=templates/movas/tricky-empty
[ -d "$t/film" ] || { echo "missing $t: run tools/movas-0.2.2/tool/new_film.py first" >&2; exit 2; }
[ -e "$t/FILM.md" ] && { echo "exists: $t/FILM.md" >&2; exit 2; }
home="$bench/tools/movas-0.2.2"
cat > "$t/.movasrc" <<RC
MOVAS_HOME="$home"
MOVAS_WORK="\$FILM/.work"
MOVAS_PORT=4871
MOVAS_PUBLIC="\$FILM/assets"
MOVAS_SHELL="$home/chrome-no-sandbox"
MOVAS_THREE="$home/vendor/three"
MOVAS_CHECKS="$home/checks"
RC
cp -c -R templates/movas/empty/assets "$t/assets"
cp "$film" "$t/FILM.md"

# Control: no video tool. Python 3 with the control's pinned packages (tools/control/venv) and ffmpeg.
t=templates/control/tricky-empty
[ -e "$t" ] && { echo "exists: $t" >&2; exit 2; }
mkdir -p "$t/out"
cp -c -R templates/movas/empty/assets "$t/assets"
cp "$film" "$t/FILM.md"

for arm in fframes framefields givemotion helios hyperframes remotion revideo movas control; do
  t="templates/$arm/tricky-empty"
  printf '%s  %s\n' "$(cd "$t" && find . -type f ! -name .DS_Store ! -path './node_modules/*' ! -path './target/*' ! -path './.work/*' | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256 | cut -c1-64)" "$t"
done > templates/tricky-templates.sha256
cat templates/tricky-templates.sha256
