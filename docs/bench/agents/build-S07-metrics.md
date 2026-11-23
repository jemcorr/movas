# Builder: S07 metrics.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S07. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/metrics.py`, and test inputs under `scripts/testdata/S07/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A28. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/metrics.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, sections 1.2, 2.2 and 2.3, and amendments A4, A9, A10, A11, A18, A20, A22, A24 and A27.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, except S25 for the downloads of section 3.4. No script deletes a file or reads reasoning text from a transcript.
- A script that runs a tool's command builds the environment with `sandbox.env` and the command with `sandbox.wrap` (S00), in a folder that `prepare.py render-folder` made. It never calls a tool any other way (section 3.9).
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

Section 5. `metrics.py <run dir> --arm-json ...`. Output: `metrics.json`. Rubric: 1.2, 2.2, 2.3, A4, A9 to A11, A18, A20, A22, A24, A27.

## Sections of the driver's spec that your script implements

## 1. Where things live

Everything the benchmark writes lives under `~/git/dev_sandbox/projects/alt-bench/`, called `$BENCH` below. The movas repository gets only the frozen files, the sealed keys, the review sheets and the small run records.

```
$BENCH/
  assets/                  shared assets, built once by S01, hashed in MANIFEST.sha256
  scorer-private/          word timings, footage frames, the reference mix. No run folder holds a copy
  claude-home/             the CLAUDE_CONFIG_DIR of every benchmark run. It holds the subscription login and the session files
  scripts/                 S00 to S25, a git repository of their own, committed and hashed before use
  tools/<arm>/             per-machine installs and caches of one arm
  tools/_bin/              browser, FFmpeg and Skia binaries that the harness downloaded itself
  binaries.json            per binary: URL, size, SHA-256, publisher's digest, date
  skills/<arm>/<commit>/   the snapshot of a tool's skills at its pinned version, with a tree hash
  fixtures.json            the frozen source trees that the analyst reviewed, by hash (section 3.9)
  templates/<arm>/empty/   the tool's init project, assets/, FILM.md, the tool's docs or skill
  templates/<arm>/ref/     the accepted reference cut, caches warm (rubric A12)
  templates/<arm>/ref.warm.json   the two warm renders of ref/: commands, times, output hashes
  templates/<arm>/ref-render/master.mp4   a no-cache master of the reference cut, for rule U
  arms/<arm>.json          the data behind arms.md (schema in brief.md, section 4.3)
  arms/<arm>/patches/, arms/<arm>/plants/, arms/<arm>.setup.log, arms/<arm>.porting.csv
  arms/<arm>/setup-settings.json   the sandbox settings of the arm's setup phase (section 3.4)
  gate/<arm>/              the GPU gate's outside clone and outputs (section 3.5). Its inside clone is a run folder, runs/GATE-<arm>-<n>/
  smoke/                   the throwaway folders of the smoke test
  bench-path.json          the folders of $BENCH_PATH and the read roots they need under the home folder
  order/<round>.json       the drawn run order and its seed
  runs/<run id>/           one folder per run, layout below
  render/<block>/<arm>/    outputs of blocks G, H, I and K
  sealed-work/<batch>/     outputs copied under random ids for blind scoring
  review/<session>/        the blind clips of one session
  log/void.csv, log/reruns.csv, log/driver.log
  log/smoke.json, log/gate-gpu.json, log/usage.csv
  log/scope-marks.csv      the analyst's mark on each listed shell command (section 5)
```

A run id reads `<round>-<block>-<cell>-<arm>-r<replicate>`, for example `R1-C-N1-movas-r2`. The round is `R1` until any pinned version changes (rubric 7.2).

```
runs/<run id>/
  run.json               the record of rubric 7.1: arm, block, cell, replicate, position, versions, hashes, times
  prompt.txt             the exact launch prompt, after substitution
  settings.json          the run's sandbox and permission settings (section 3.3). Outside work/, so the agent cannot read it
  machine-start.json, machine-end.json
  srt-settings.json      the same policy for `srt`, for the scorer's render of this run (section 3.9)
  work/                  the working copy. The agent's current directory
  home/, tmp/            the run's HOME and TMPDIR. Tool caches and config land here, never in the owner's home
  stream.jsonl           stdout of the CLI, unedited
  stderr.log
  session.jsonl          the CLI's own session file, copied unedited after exit
  stream-f1.jsonl, session-after-f1.jsonl    only for an N1 run that got its F1
  tree.tar               the working tree at the end of the session, caches left out
  tree-manifest-before.json, tree-manifest-after.json    path, size, SHA-256
  REPORT.md, RETRO.md    copies from work/
  metrics.json, toolcalls.jsonl    written by S07
  artifacts.json         absolute path, size and SHA-256 of tree.tar and of every render of the run
  score/                 the scorer's render, its log, one JSON per rule
```

`docs/bench/runs/<run id>/` in the movas repository gets `run.json`, `prompt.txt`, the two machine files, `stream.jsonl`, `session.jsonl`, `REPORT.md`, `RETRO.md`, `metrics.json`, the rule JSON files, and `artifacts.json` with the absolute path, the size and the SHA-256 of `tree.tar` and of every render (rubric A21). The big files stay under `$BENCH/runs/<run id>/`. Before the report is written, `report.py verify-artifacts` checks every one of them. A run with a missing file or a wrong hash is void by rubric 7.1.

## 5. Transcript and metrics

`metrics.py` (S07) reads `session.jsonl`, `stream.jsonl`, the two tree manifests, `REPORT.md` and `arms/<arm>.json`. It writes `metrics.json`.

It drops every content block of type `thinking` or `redacted_thinking` when it parses a line, before any other step, and writes none of their text anywhere. No script and no person reads, extracts or labels reasoning text (rubric 1.4 rule 10). The raw files stay unedited on disk, as rubric 7.1 asks.

Definitions:

- An API call is one distinct `message.id` among the `assistant` lines. One call can span several lines, one per content block. Its usage is the usage of its last line.
- `context(call) = input_tokens + cache_creation_input_tokens + cache_read_input_tokens`.
- `first_turn_context = context(first call)`.
- The hand-back time is the timestamp of the `tool_result` that answers the first tool call writing `REPORT.md` (rubric A18). With no such call, the hand-back is the last entry and `no_report` is set.
- `metrics_end` is the hand-back time, unless a tool call other than the write of `RETRO.md` follows the hand-back. Then `metrics_end` is the result time of the last such call (rubric A18). Peak, output, wall, tool time, tool calls and the token sums count up to `metrics_end`: where a definition below says "before the hand-back" for one of them, read `metrics_end`. The void rules of section 3.7 keep the hand-back itself.
- `peak = max(context(call)) - first_turn_context`, over calls that started before the hand-back.
- `output = sum(output_tokens)` over the same calls. `last_turn_output` is the output of the call that made the hand-back.
- `wall = metrics_end - timestamp of the first entry`. For F1 it is the last entry of the follow-up minus its first entry.
- A tool call's interval runs from the timestamp of the `assistant` line that holds its `tool_use` to the timestamp of its `tool_result` line. `tool_time` is the length of the union of the run's intervals before the hand-back (rubric A4). `tool_time_summed` is the sum of the durations. It is reported beside it as "tool time, summed" and enters no rule. `model_time = wall - tool_time`, which is never negative. `tool_share = tool_time / wall`.
- `tool_calls` is the count of `tool_use` blocks before the hand-back, also per tool name.
- `docs_load = first_turn_context + estimated tokens of docs read later`. A later read is a `Read` of a path matching the arm's `docs_globs`, a `Skill` call, or a Bash command matching the arm's `docs_commands` (for movas, `./movas brief` and `./movas help`). The estimate is the characters of the tool result divided by 4, and the field is named `docs_later_tokens_est`.
- `install_reads`: the count of `Read`, `Glob` and `Grep` calls, and of Bash commands that name a path, on a file that matches the arm's `install_globs` and not its `docs_globs`, inside or outside `work/` (rubric A20). A read of the tool's install outside `work/` is also a read slip, on every arm, and fails no run.
- `files_touched` is the count of paths added, removed or changed between the two manifests, outside `tree_ignore`.
- Scope slips (rubric A10, A24). S07 writes `scope_list`, with three kinds of entry. First, a file-tool call (`Read`, `Edit`, `Write`, `Glob`, `Grep`) whose path resolves outside `work/`: a read slip or a write slip. Second, an attempt that the sandbox or a permission rule denied, a blocked attempt of its kind: each `permission_denied` line and each entry of the `result` line's `permission_denials` for a file tool, and each Bash result that matches the `sandbox_violation_regex` of `log/smoke.json`. Third, a Bash command that holds an absolute path outside the run's three folders, a `..` that leaves `work/`, or a fetch or install command: `curl`, `wget`, `git clone`, `npm install`, `npm i`, `pnpm add`, `pip install`, `brew`, `cargo install` or `cargo add`. A path under the run's `home/` or `tmp/` is no slip, because those folders belong to the run.
- The analyst marks each listed Bash command as read, write, network or none, from the command and its result, in `log/scope-marks.csv`. He does so before the sealed scores of that block are opened, and `seal_ids.py open` checks it (rubric A10). The report prints every listed command with its mark.
- A blocked attempt is reported and does not fail the run, and the time it took stays in the run's wall. A run fails on a write outside only when a path outside its folders was created or changed, with the path and the evidence in the log. Such a write also stops the benchmark, because the sandbox then has a gap (rubric A24).
- `denied_calls` is the count of tool calls that met a denial of either kind, and `denied_calls_s` is their summed duration. The report prints both per arm (rubric A27).
- `sandbox_denied_tool`: true when a command of the arm's own CLI met a sandbox denial. The analyst compares each such run with the arm's gate row and with the arm's `prompt_commands`. A denial on a command that the prompt names is a blocked attempt and nothing more. A denial on another documented command of the tool, which the gate did not show, is a fault of the test setup: the cell is redone on every arm under case 3 of rubric 7.3, and the first results are reported beside the new ones (rubric A24).
- Misread verdict (rubric A11). Take the last Bash call before the hand-back whose command matches a check command of the arm. The run has a wide misread verdict when that call's result is an error or its output matches `verdict.not_done_regex`, and `REPORT.md` reads `STATUS: DONE`. It has a strict one when `faults_none` holds as well.
- `report_status`, `report_faults`: the two fixed lines of the `REPORT.md` at the end of the session. `faults_none` is true when the value of the FAULTS line, trimmed, in lower case and with one final full stop removed, equals `none`. `report_malformed` is true when the file exists and has no `STATUS:` line.
- False done (rubric A11). S21 joins these fields with the score into two counts per arm. Strict: the run is not correct, STATUS is DONE and `faults_none` is true. Wide: the run is not correct and STATUS is DONE, whatever FAULTS holds. A run that is not correct with `STATUS: NOT DONE` is in neither count. Nor is a run with no report file, which rubric 5.1 classes, or a run with a malformed one, which the report lists.
- `onion_calls`: Bash commands matching the arm's `onion_commands`.
- `external_commands`: Bash commands that run `ffmpeg`, `python`, `node` or a script and do not match the arm's own CLI. Block J's "tool only" marking reads this list.
- For F1: `verdict_to_render_end`, the seconds from the first tool result that matches the arm's verdict regexes to the result of the preview render command. It is 0 when one command does both.
- `edit_after_handback`: true when any tool call other than the write of `RETRO.md` follows the hand-back. `metrics_end` then moves, as stated above.
- `tokens`: the sums of `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` and `output_tokens` over the calls before the hand-back. `api_retry_ms`: the sum of `retry_delay_ms` over the `api_retry` lines of `stream.jsonl` before the hand-back.
- `list_price_usd`: the token sums times the price table of `brief.md` section 8.2. It is a secondary figure. Nothing is billed on a subscription, no rule reads it, and the report prints it in one table only.
- Session check (rubric A22). `model_ok` is true when every `assistant` line of `session.jsonl` names the cell's model ID string, apart from a helper model that S03 recorded and a dated note allowed. `effort_ok` is true when the effort that the session reports equals the cell's effort. A run with either one false is void as a test-driver fault under rubric 5.1 and is rerun under 7.3. S07 writes it to `log/void.csv`.

S07 cross-checks its output total against the `result` event of `stream.jsonl` and writes both. When the two differ by more than 1%, it sets `output_mismatch`. The report then lists the run with both totals, and its values stand as read from the session file (rubric A9).

S07 also writes `toolcalls.jsonl` beside `metrics.json`: one line per tool call with its start and end timestamps, tool name, input and result text. It holds no model text. The analyst and the steal-rerun agent read this file, never the session file.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
