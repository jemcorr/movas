# Setup brief for one bench arm (shared by all setup agents)

Goal: make `/Users/eduardocorrea/git/movas/bench/templates/<tool>/empty/` a ready project that a coding agent copies and uses
OFFLINE inside the bench Seatbelt sandbox to build a 60 s 1080x1920 30 fps film. A benchmark compares tools; the setup must be
fair and reproducible, so pin exactly and change nothing outside your scope.

## Sandbox facts
- Agent runs execute every shell command as `sandbox-exec -f seatbelt.sb`: writes only inside the run's `work/`, `home/`, `tmp/`;
  network loopback only; HOME and TMPDIR point into the run. Reads elsewhere are allowed (except other runs).
- `bench/lean/sbx.sh <tool> '<command>'` reproduces this exactly: it copies `templates/<tool>/empty` to a fresh probe folder,
  sources `templates/<tool>/env.sh`, and runs the command in the sandbox. Use it to prove the template works.
- Chrome inside the sandbox needs `--no-sandbox`. A shared pinned Chrome wrapper exists: `/Users/eduardocorrea/git/movas/bench/tools/_bin/chrome-nosb`
  (chrome-headless-shell 158, adds --no-sandbox). Chrome-based tools must use it (via the tool's browser-path variable or config). Never download another Chrome.
- Working examples: `templates/hyperframes/` (npm project + `env.sh` + skills in `empty/.claude/skills/`), `templates/remotion/`.

## Steps
1. Install the exact pinned version. Its release date must be on or before 2026-11-17 (7-day rule); if not, stop and report.
   Setup itself (outside the sandbox) may use the network. Keep every cache inside the bench:
   `npm_config_cache=/Users/eduardocorrea/git/movas/bench/tools/<tool>/npm-cache`, `CARGO_HOME`, pip/uv caches likewise under `bench/tools/<tool>/`.
   Prefer the tool's own init/start command to create the project. If init writes to HOME (skills, config), run it with
   `HOME=/Users/eduardocorrea/git/movas/bench/tools/<tool>/setup-home` and copy what it wrote into `empty/.claude/skills/` (skills) or the project.
2. Put the engine film in: `cp /Users/eduardocorrea/git/movas/bench/templates/hyperframes/empty/FILM.md empty/` and
   `cp -c -R /Users/eduardocorrea/git/movas/bench/assets-engine empty/assets` (if the tool needs assets in another folder, e.g. `public/`, ALSO copy them there and say so).
3. Write `templates/<tool>/env.sh` (sourced by bash before each run): every telemetry/update-check/analytics opt-out the tool documents,
   `DO_NOT_TRACK=1`, offline flags (`npm_config_offline=true` etc.), the browser path if any. Only `export` lines, absolute paths.
4. Prove it: `bench/lean/sbx.sh <tool> '<render command> && ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames -of csv <output>'`
   must render a (blank or default) video at 1080x1920, 30 fps, with network off. Fix the template or env.sh until it does.
   Adjust the default composition to 1080x1920 30 fps if needed (blank content is fine).
5. Agent prompts (only if told so in your task): see your task.

## Hard rules
- Never write to `~/.claude`, `~/.agents`, `~/.config`, `~/.cache`, `~/.npm`, global npm (`-g`), `~/.cargo/registry`, or anywhere outside
  `/Users/eduardocorrea/git/movas/bench/templates/<tool>/`, `/Users/eduardocorrea/git/movas/bench/tools/<tool>/`, `/Users/eduardocorrea/git/movas/bench/lean-runs/PROBE-*`
  and the prompt files your task names. If a tool tries to, redirect it or stop and report.
- Do not edit `bench/lean/*.sh`, `bench/lean/*.py`, other templates, `docs/bench/*` (except the prompt files your task names), or anything in `bench/tools/_bin`.
- No git commands that change state (no add/commit/checkout/stash). No `rm -rf`: delete with `/usr/bin/trash`.
- Do not scan the home directory or node_modules trees broadly; look at exact paths.
- Run lifecycle/install scripts only from the tool's own pinned package; say if any ran (`npm install --ignore-scripts` first when provenance is weak).

## Report (at most 30 lines, plain)
- Version installed and its release date (and where you saw the date).
- Exact install/init commands.
- `ls -a` of `templates/<tool>/empty` (top level) and the contents of `env.sh`.
- The sbx render command, its wall time, the ffprobe line, the probe folder.
- Anything the tool wrote outside the allowed folders, any telemetry you could not turn off, any network attempt seen in the sandbox.
- Problems left, and the agent-facing facts a film-making agent needs (render command, where skills/docs are, gotchas).
