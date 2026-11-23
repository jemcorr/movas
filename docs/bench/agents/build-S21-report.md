# Builder: S21 report.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S21. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/report.py`, and test inputs under `scripts/testdata/S21/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A28. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/report.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md` sections 2, 5.1, 6 and 7.4, and the amendments A1 to A28 at its end, all in full.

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

Reads every `run.json`, `metrics.json` and score file and writes the tables of the report as Markdown and CSV. Rubric: 2.1 to 2.9, 5.1, 6, 7.4, and amendments A3, A4, A9 to A11, A13, A14, A17, A20, A21 and A23 to A28.

`report.py verify-artifacts` runs first. It checks every file of every `artifacts.json` by size and SHA-256. A run with a missing file or a wrong hash is void by rubric 7.1, and the report lists it as void (rubric A21).

- Per cell: every run's value, the median and the range, over all runs and over correct runs. A run stopped at a cap enters at the cap and the median reads "at least".
- Shares as whole percentages of Remotion's median, and movas's share of each competitor. The words "times" and "fold", and a number followed by "x", never appear in the output. The script fails its self-test if they do.
- Difference calls by 2.1 with each metric's tie band. The list of cells that get 3 more runs, by the two triggers of 2.1.
- Pooled counts for correct, false done, report true (entered by the analyst), misread verdict and scope slips. False done and misread verdict each have a strict and a wide count in every table that shows them (rubric A11). Runs with `report_malformed` are listed.
- Each rule of rubric 6.2, 6.3, 6.4 and 6.5 as confirmed, refuted, inconclusive, stands, cleared or not testable, with the numbers it read. Each result outside its cell of 6.1 is marked "surprise". A rule that reads a false-done or a misread-verdict count, which is claim 1, candidate 6 and condition B3, is evaluated on the strict count and on the wide count. It is confirmed, refuted or met only when both give the same outcome. Otherwise it is inconclusive, or unmet for a condition of 6.5 (rubric A11).
- Every table states n, the model, the effort, the dates and the load averages. Void runs and reruns are listed with their reasons, with a count per arm, block and reason, and each replicate group that was split over two usage windows is marked. Where one arm's void count in a block is 2 or more above another's, a line beside that block's tables says so (rubric A23). Runs with `output_mismatch` are listed with both totals (rubric A9).
- Cost is stated in tokens, in time and in usage windows. The list-price equivalent of `metrics.json` appears in one table, headed "list price, not billed", and in no summary line.
- Sandbox (rubric A25). Each arm's share of G-d from `log/gate-gpu.json`, per sandbox, stands beside every wall table and beside the block G tables: the render's wall time inside the sandbox as a percentage of its wall time outside. A rule of section 6 that reads a wall or a render time of two arms whose shares differ by more than 10 points carries the note "sandbox-sensitive", with both shares. The note changes no outcome. Kinetograph's share reads "not measured", and its comparisons carry no note.
- Tool time is the union, `tool_time`, in every table and every rule. `tool_time_summed` has its own column, headed "tool time, summed", and enters no rule. Candidates 1 and 9 read the union (rubric A4).
- Candidate 8 reads `candidate8_readable` of `calibration-block-a.json`. When it is false, the dead-stretch counts are printed for every arm with each reference cut's count beside them, and the candidate is inconclusive (rubric A3).
- "The other arms" in section 6 are Remotion, HyperFrames, GiveMotion and fframes. A median over their four counts is the mean of the two middle counts, so it can be a half run. In 6.5 the arm with no browser is fframes alone (rubric A26).
- F1 runs marked `apart` have their own table and enter no median, no count and no rule. Runs marked `carrier` appear in the log only (rubric A17).
- Beside every cost table: where each arm's install lives, and the count of runs with `install_reads` above 0 (rubric A20). Per arm, the count of tool calls that met a denial and their summed duration, and the arm's departures from its official setup as `arms.md` lists them (rubric A27).
- Scope slips: every listed command with the analyst's mark, and the blocked attempts by kind (rubric A10, A24).
- Every row of blocks G, H and K states the thread count per encoder process and the number of encoder processes (rubric A14). Claims 3 and 7 read `k4.pass` and `k4.s4_pass` of S18 (rubric A13).
- A rule of section 6 that reads a matched render time of an arm with `hardware_default` carries the note "x264, not this arm's default encoder", with that arm's G1d median as a share of its G1 median. The note changes no outcome (rubric A28).
- The first paragraph states that the analyst and the reviewer both work on movas, and that blocks G and I were not blind.

## Sections of the driver's spec that your script implements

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

## 6. Run order, pairing and reruns

- `order.py` (S06) draws the order from `random.Random(seed)` and writes the seed, the date and the full list to `order/<round>.json` before the first run of a block. The seed comes from the system's random source once and is then fixed.
- Agent blocks run cell by cell, in the drawn order of cells. Inside a cell, replicate 1 runs every arm, then replicate 2, then replicate 3. The arm order of replicate 1 is drawn, and each next replicate rotates it by one place (rubric 1.4 rule 6). F1 follows its N1 run at once.
- Block G runs round by round. A round renders every arm once for one cell, one render at a time, and the arm order rotates by one place per round. Times are compared inside a round first (the winner of each round), then by median. Every arm of a round renders in the same sandbox mode (rubric A25).
- Every render in blocks G, H, I and K, and every scorer render, takes the same lock as agent runs and passes the same machine gate.
- A rerun happens only for the four cases of rubric 7.3. Before it starts, the analyst adds a line to `log/reruns.csv`: time, run id, case, evidence. The first run keeps its folder and its row in the report's log. The rerun gets the id of the void run with `.2` added, or `.3` for a second rerun, and `rerun_of` in its `run.json`. No run is redone because of its result.
- A run voided by a usage limit, by API retries, by the auth check or by the session check of rubric A22 is case 1 of rubric 7.3. S05 writes its line to `log/reruns.csv` itself, and S24 launches the rerun first when the window opens (section 3.7). A void F1 is rerun on a new N1 carrier run, which is not scored (rubric A23).
- The 3 extra runs of rubric 2.1 are drawn by S21 from the committed tables, once per cell, and appended to the order file with their own seed.
- N1 and F1 follow rubric A17. Every N1 run gets its F1, and the F1 cell is called on the F1 runs of N1 replicates 1 to 3. If only the N1 cell's trigger fired, the F1 runs of replicates 4 to 6 are marked `apart`: they are reported apart and enter no median, no count and no rule. If only the F1 cell's trigger fired, `order.py extra` adds 3 N1 runs per arm marked `carrier`: they are listed in the log, are not scored and enter no table. If both fired, replicates 4 to 6 count in both cells.
- A change to movas, to a prompt, to an arm's setup or to a script after any result of a block starts a new round label for that block (rubric 8.9). Rounds are never pooled.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
