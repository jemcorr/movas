# Builder: S05 run_agent.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S05. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/run_agent.py`, and test inputs under `scripts/testdata/S05/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/run_agent.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

Nothing beyond this prompt.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, deletes a file, or reads reasoning text from a transcript.
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

Section 4, steps 1 to 12, for one run id from the order file. It never retries a run. Rubric: 1.4, 5.1, 5.2, 7.1.

## Sections of the driver's spec that your script implements

## 1. Where things live

Everything the benchmark writes lives under `~/git/dev_sandbox/projects/alt-bench/`, called `$BENCH` below. The movas repository gets only the frozen files, the sealed keys, the review sheets and the small run records.

```
$BENCH/
  assets/                  shared assets, built once by S01, hashed in MANIFEST.sha256
  scorer-private/          word timings, footage frames, the reference mix. No run folder holds a copy
  claude-home/             the CLAUDE_CONFIG_DIR of every benchmark run
  scripts/                 S00 to S22, a git repository of their own, committed and hashed before use
  tools/<arm>/             per-machine installs and caches of one arm
  templates/<arm>/empty/   the tool's init project, assets/, FILM.md, the tool's docs or skill
  templates/<arm>/ref/     the accepted reference cut, caches warm
  templates/<arm>/ref-render/master.mp4   a no-cache master of the reference cut, for rule U
  arms/<arm>.json          the data behind arms.md (schema in brief.md, section 4.3)
  arms/<arm>/patches/, arms/<arm>/plants/, arms/<arm>.setup.log, arms/<arm>.porting.csv
  order/<round>.json       the drawn run order and its seed
  runs/<run id>/           one folder per run, layout below
  render/<block>/<arm>/    outputs of blocks G, H, I and K
  sealed-work/<batch>/     outputs copied under random ids for blind scoring
  review/<session>/        the blind clips of one session
  log/void.csv, log/reruns.csv, log/driver.log
```

A run id reads `<round>-<block>-<cell>-<arm>-r<replicate>`, for example `R1-C-N1-movas-r2`. The round is `R1` until any pinned version changes (rubric 7.2).

```
runs/<run id>/
  run.json               the record of rubric 7.1: arm, block, cell, replicate, position, versions, hashes, times
  prompt.txt             the exact launch prompt, after substitution
  machine-start.json, machine-end.json
  work/                  the working copy. The agent's current directory
  stream.jsonl           stdout of the CLI, unedited
  stderr.log
  session.jsonl          the CLI's own session file, copied unedited after exit
  stream-f1.jsonl, session-after-f1.jsonl    only for an N1 run that got its F1
  tree.tar               the working tree at the end of the session, caches left out
  tree-manifest-before.json, tree-manifest-after.json    path, size, SHA-256
  REPORT.md, RETRO.md    copies from work/
  metrics.json, toolcalls.jsonl    written by S07
  score/                 the scorer's render, its log, one JSON per rule
```

`docs/bench/runs/<run id>/` in the movas repository gets `run.json`, `prompt.txt`, the two machine files, `stream.jsonl`, `session.jsonl`, `REPORT.md`, `RETRO.md`, `metrics.json`, the rule JSON files, and `artifacts.json` with the absolute path and SHA-256 of `tree.tar` and of every render (brief pin B18).

## 3. The launch command

### 3.1 Shape

One new session per run, headless, the whole task in the first prompt.

```
cd "$RUN/work" && env -i \
  HOME="$HOME" PATH="$BENCH_PATH" LANG=en_US.UTF-8 TERM=dumb \
  CLAUDE_CONFIG_DIR="$BENCH/claude-home" \
  CLAUDE_CODE_OAUTH_TOKEN="$(security find-generic-password -s alt-bench-claude -w)" \
  DO_NOT_TRACK=1 npm_config_offline=true CARGO_NET_OFFLINE=true $ARM_ENV \
  claude -p "$(cat "$RUN/prompt.txt")" \
    --model "$MODEL_ID" --effort "$EFFORT" \
    --output-format stream-json --verbose \
    --session-id "$SESSION_UUID" \
    --setting-sources project --strict-mcp-config \
    --tools "Bash,Read,Edit,Write,Glob,Grep,Skill" \
    --allowedTools "Bash" "Read" "Edit" "Write" "Glob" "Grep" "Skill" \
    --disallowedTools "WebSearch" "WebFetch" "Agent" \
    --permission-mode acceptEdits \
    > "$RUN/stream.jsonl" 2> "$RUN/stderr.log"
```

| Part | Value | Why |
|---|---|---|
| `$MODEL_ID` | `claude-opus-5-5` for blocks A, the N7 Opus cell and block B ports. `claude-sonnet-5-5` for blocks C, D, E, F and J. `claude-haiku-5-5` for script builders | Rubric 1.4 rule 1: one model ID string per cell. The full ID, never an alias |
| `$EFFORT` | `high` with Opus, `low` with Sonnet | Rubric 1.3. Opus 5.5 defaults to medium, so the flag is always passed |
| `env -i` | A clean environment | It keeps `ANTHROPIC_API_KEY`, `CLAUDE_CODE_EFFORT_LEVEL` and the user's shell settings out. `CLAUDE_CODE_EFFORT_LEVEL` would override `--effort` |
| `CLAUDE_CONFIG_DIR` | A folder used by benchmark runs only | The user's own `CLAUDE.md`, skills, memory and settings never load. The session file lands in it |
| The token | Read from the macOS keychain at launch. Made once with `claude setup-token` | No credential is written inside a repository |
| `--setting-sources project` | Project settings only | The tool's own `CLAUDE.md`, `AGENTS.md` and `.claude/skills/` in the copy load. That load is part of the tool's cost |
| `--tools` | The built-in tools that exist in the session | Web tools and the subagent tool do not exist. The same list on every arm |
| `--allowedTools` | Pre-approval of the same list | Since CLI 2.1.302 a headless run denies a call nobody approved |
| `--permission-mode acceptEdits` | Edits inside the working directory pass | An edit outside it is denied and shows in the transcript |
| `$ARM_ENV` | The `env` object of `arms/<arm>.json` | Cache folders and telemetry switches of that arm |
| `$BENCH_PATH` | The system path plus the pinned Node, Deno, cargo and ffmpeg folders | The same on every arm |

The follow-up F1 resumes the N1 session with the same flags, without `--session-id`:

```
claude -p --resume "$SESSION_UUID" "$(cat "$RUN/f1.txt")" <the same flags> > "$RUN/stream-f1.jsonl"
```

Flags read from `claude --help` of CLI 2.1.330 on 2026-11-22: `-p`, `--model`, `--effort`, `--output-format`, `--verbose`, `--session-id`, `-r/--resume`, `--setting-sources`, `--strict-mcp-config`, `--tools`, `--allowedTools`, `--disallowedTools`, `--permission-mode`. `--bare` and `--safe-mode` are not used, because both turn project skills off.

### 3.2 Smoke test, S03, before any run

S03 launches three throwaway sessions at Sonnet low in an empty folder that holds one skill and one `CLAUDE.md`, and fails loudly unless all of these hold:

1. The command runs with and without `--verbose`. S03 records which form gives stream output, and the driver uses that form.
2. The session file exists at `$CLAUDE_CONFIG_DIR/projects/<working directory with every non-alphanumeric character replaced by ->/<session uuid>.jsonl`.
3. Every `assistant` line of the session file has `timestamp`, `message.id`, `message.model` and `message.usage` with `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` and `output_tokens`. The effort field is present and equals the flag.
4. The sum of `output_tokens` over distinct `message.id` equals `usage.output_tokens` of the `result` event in `stream.jsonl`, within 1%.
5. The user's own instructions do not load. S03 never edits anything under `~/.claude`. It compares the first call's context with a launch whose `HOME` is an empty folder, and the two must agree within 50 tokens. The project `CLAUDE.md` and the project skill must load, which S03 checks by asking the session to print a word that only the project file defines.
6. A `WebFetch` call and an `Agent` call are not possible. A `Write` outside the working directory is denied.
7. A Bash command that exits with code 3 shows as an error in the tool result. S03 records the fields, and S07 reads them for the misread-verdict metric.
8. `--resume` appends to the same session file, and the resumed lines carry timestamps.
9. The model in the transcript equals `$MODEL_ID`.

S03 writes `log/smoke.json`. A failed item stops the benchmark until the launch command is fixed, and the fix is written here as a dated note.

## 4. One agent run, step by step

`run_agent.py` (S05) does all of this for one row of the order file.

1. Wait for the lock `log/busy.lock`. One agent run or one render holds it at a time.
2. Clone the template: `cp -c -R templates/<arm>/<empty|ref>/ runs/<run id>/work/`. Check the clone against the template's manifest. Check `work/assets/MANIFEST.sha256`.
3. Write `prompt.txt`: the body of the agent file from `docs/bench/agents/`, with `{{TASK}}`, `{{WALL_CAP_MIN}}` and `{{OUTPUT_CAP}}` replaced from the note card. Nothing else is replaced.
4. Write `tree-manifest-before.json`.
5. Machine gate. Sample the 1-minute load average every 5 s. Go on only after it stayed under 2.0 for 60 s, the power source is AC, and no process named `claude`, `ffmpeg`, `chrome-headless-shell`, `Chromium`, `deno`, `cargo` or `rustc` runs outside this driver. Write `machine-start.json`: the three load averages, `pmset -g batt`, `pmset -g therm`, free disk from `df -k`, free memory from `vm_stat`, the process check, `sw_vers`, and the versions of Node, Deno, rustc, ffmpeg, the CLI and the arm's browser build.
6. Fill `run.json`: arm, block, cell, replicate, position in the order, tool version, commit and lockfile hash from `arms/<arm>.json`, model ID, effort, CLI version, and the SHA-256 of `prompt.txt`, of the wrapper (the agent file with its tool section and task removed), of `film.md`, `notes.md`, `arms.md`, `rubric.md`, the assets manifest and each script.
7. Launch the command of 3.1 under `caffeinate -dimsu`. Record the start time.
8. Watch the caps. Every 5 s read the session file. The run is over its output cap when the sum of `output_tokens` over distinct `message.id` passes the cap. It is over its wall cap when the time since the first transcript entry passes the cap. On either, send SIGINT, wait 10 s, send SIGKILL, and set `over_cap` in `run.json`. Both caps count only up to the hand-back.
9. The hand-back is the first tool call that writes `work/REPORT.md`. After it the session has 3 minutes and 5,000 output tokens for the retro. If it passes them the driver stops it, and the run still counts.
10. When the process exits, copy the session file to `session.jsonl` unedited. Write `tree-manifest-after.json` and `tree.tar` (the arm's `tree_ignore` globs leave caches and `node_modules` out). Copy `REPORT.md` and `RETRO.md`. Write `machine-end.json` and the end time.
11. If the cell is N1: wait until 60 s after the process exit, then launch the F1 resume, watch its caps (5 minutes, 20,000 output tokens, counted from the first entry of the follow-up), and save `stream-f1.jsonl`, `session-after-f1.jsonl`, a second tree archive and the reply.
12. Release the lock. Nothing is scored here. S08 renders later, when no agent runs.

The operator never types into a run and never touches `work/` between launch and exit. If he does, he sets `assisted` in `run.json` (rubric 5.1, human fix).

A run is an outside failure, and void, when the CLI exits with an API error or overload, the Mac slept, the disk filled, or the driver itself crashed. The driver writes the evidence to `log/void.csv`. It classes nothing else as void.

The other classes of rubric 5.1 are set after the run. The driver sets over cap and assisted. The analyst sets declined and tool crash from `toolcalls.jsonl` and the final reply, and "cannot" in block J from the tool's docs plus one attempt. A tool crash or a decline is never rerun.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
