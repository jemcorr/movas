# Builder: S04 prepare.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S04. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/prepare.py`, and test inputs under `scripts/testdata/S04/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/prepare.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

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

`prepare.py template <arm> <empty|ref>` writes the template's manifest and checks that it holds `assets/` with a matching manifest, `FILM.md` equal to the frozen `film.md`, no symlink, and the tool's docs or skill at the hash in the arm JSON. `prepare.py clone <run id>` is step 2 of section 4. Rubric: 1.4 rule 4, 7.1.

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
