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
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/report.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md` sections 2, 5.1, 6 and 7.4, and the amendments A1 to A33 at its end, all in full.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, except S25 for the downloads of section 3.4. No script deletes a file or reads reasoning text from a transcript. Only `provision.py teardown trash` and the account-mode step of S05 move a file to the Trash (section 3.10).
- A script that runs a tool's command builds the environment with `sandbox.env` and the command with `sandbox.wrap` (S00), in a folder that `prepare.py render-folder` made. It never calls a tool any other way (section 3.9).
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

Reads every `run.json`, `metrics.json` and score file and writes the tables of the report as Markdown and CSV. Rubric: 2.1 to 2.9, 5.1, 6, 7.4, and amendments A3, A4, A9 to A11, A13, A14, A17, A20, A21 and A23 to A33.

`report.py verify-artifacts` runs first. It checks every file of every `artifacts.json` by size and SHA-256. A run with a missing file or a wrong hash is void by rubric 7.1, and the report lists it as void (rubric A21).

- Per cell: every run's value, the median and the range, over all runs and over correct runs. A run stopped at a cap enters at the cap and the median reads "at least".
- Shares as whole percentages of Remotion's median, and movas's share of each competitor. The words "times" and "fold", and a number followed by "x", never appear in the output. The script fails its self-test if they do.
- Difference calls by 2.1 with each metric's tie band. `report.py triggers` writes the list of pairs that get 3 more runs, by the table of section 6 (rubric A30).
- Which replicates a number reads, as section 6 states (rubric A30). The block tables print replicates 1 to 3 for every arm. Each pair that got 3 more runs has its own row at n=6 below them, and a rule that reads that pair reads that row.
- Block J (rubric A32). `report.py j-split` lists, per task, the arms whose two runs split: exactly one passed with the analyst's mark "tool only". A task scores 2 when both runs count, or when 2 of the 3 do. The cost of a task is the median and the range of the runs made, printed with their count for the arms that score 2. No difference is called on it.
- Block E is N7 and N8 at Sonnet low, and candidate 6 counts misread verdicts over 24 runs per arm (rubric A31). Rubric 6.5 has conditions B1 to B7 (rubric A29).
- Pooled counts for correct, false done, report true (entered by the analyst), misread verdict and scope slips. False done and misread verdict each have a strict and a wide count in every table that shows them (rubric A11). Runs with `report_malformed` are listed.
- Each rule of rubric 6.2, 6.3, 6.4 and 6.5 as confirmed, refuted, inconclusive, stands, cleared or not testable, with the numbers it read. Each result outside its cell of 6.1 is marked "surprise". A rule that reads a false-done or a misread-verdict count, which is claim 1, candidate 6 and condition B3, is evaluated on the strict count and on the wide count. It is confirmed, refuted or met only when both give the same outcome. Otherwise it is inconclusive, or unmet for a condition of 6.5 (rubric A11).
- Every table states n, the model, the effort, the dates and the load averages. Void runs and reruns are listed with their reasons, with a count per arm, block and reason, and each replicate group that was split over two usage windows is marked. Where one arm's void count in a block is 2 or more above another's, a line beside that block's tables says so (rubric A23). Runs with `output_mismatch` are listed with both totals (rubric A9).
- Cost is stated in tokens, in time and in usage windows. The list-price equivalent of `metrics.json` appears in one table, headed "list price, not billed", and in no summary line.
- Sandbox (rubric A25). Each arm's share of G-d from `log/gate-gpu.json`, per sandbox, stands beside every wall table and beside the block G tables: the render's wall time inside the sandbox as a percentage of its wall time outside. A rule of section 6 that reads a wall or a render time of two arms whose shares differ by more than 10 points carries the note "sandbox-sensitive", with both shares. The note changes no outcome. Kinetograph's share reads "not measured", and its comparisons carry no note. In the account mode the report prints "account mode" with the shares of the measurement in that place, and no result carries the note (rubric A33).
- Tool time is the union, `tool_time`, in every table and every rule. `tool_time_summed` has its own column, headed "tool time, summed", and enters no rule. Candidates 1 and 9 read the union (rubric A4).
- Candidate 8 reads `candidate8_readable` of `calibration-block-a.json`. When it is false, the dead-stretch counts are printed for every arm with each reference cut's count beside them, and the candidate is inconclusive (rubric A3).
- "The other arms" in section 6 are Remotion, HyperFrames, GiveMotion and fframes. A median over their four counts is the mean of the two middle counts, so it can be a half run. In 6.5 the arm with no browser is fframes alone (rubric A26).
- F1 runs marked `apart` have their own table and enter no median, no count and no rule. Runs marked `carrier` appear in the log only (rubric A17).
- Beside every cost table: where each arm's install lives, and the count of runs with `install_reads` above 0 (rubric A20). Per arm, the count of tool calls that met a denial and their summed duration, and the arm's departures from its official setup as `arms.md` lists them (rubric A27).
- Scope slips: every listed command with the analyst's mark, and the blocked attempts by kind (rubric A10, A24).
- Every row of blocks G, H and K states the thread count per encoder process and the number of encoder processes (rubric A14). Claims 3 and 7 read `k4.pass` and `k4.s4_pass` of S18 (rubric A13).
- A rule of section 6 that reads a matched render time of an arm with `hardware_default` carries the note "x264, not this arm's default encoder", with that arm's G1d median as a share of its G1 median. The note changes no outcome (rubric A28).
- The first paragraph states that the analyst and the reviewer both work on movas, and that blocks G and I were not blind. It also states the run mode and the shares that decided it (rubric A33).

## Sections of the driver's spec that your script implements

### 3.10 Run mode: sandbox or bench account

Owner ruling of 2026-11-23, rubric A33. The benchmark runs in one of two modes, the same for every arm. Sections 3.3, 3.5 and 3.9 describe the sandbox mode. This section holds the measurement, the decision, the account mode and the teardown.

The measurement. It is item 22 of the smoke test. A share needs an arm that can render, so the item comes after the setup and the first GPU gate of movas and of Remotion, the control, and before the setup of any other arm. The measure is rule G-d of each arm's first gate (section 3.5), on the tool's own sample project: the wall time of one preview render inside the sandbox as a share of its wall time outside. Each arm has two shares, one for the session leg and one for the `srt` leg. The three legs run back to back, each under the machine gate of section 4.

The decision. `smoke.py mode` reads those two gate rows and writes `log/run-mode.json`: the mode, each share with its arm and its sandbox, the wall times behind it, and the date.

- Every share at 110.0% or under: the mode is `sandbox`. Sections 3.3 to 3.9 stand as written. Rule G-d keeps its 125% for the arms that are gated later (rubric A25).
- Any share over 110.0%: the mode is `account`. The harness stops, and the owner takes the steps below.
- A gate of the two arms that fails another rule goes to the owner, as section 3.5 says. If he then drops the sandbox, the mode is `account`.

The analyst copies the file to `docs/bench/run-mode.json`, and the owner commits it before the first run of block A, which is the first counted run. S05, S08, S13 to S18 and S24 refuse to work without `log/run-mode.json`. Every `run.json` and every render row stores the mode. Nobody changes the mode once block A has started. That would change every arm's setup, which starts a new round (rubric 8.9).

The prompts. Rule 3 of every test prompt is the placeholder `{{RUN_RULE}}`. S05 replaces it with one of two fixed lines, the same on every arm:

- `sandbox`: `Shell commands run in a sandbox. They can write in this directory, in $HOME and in $TMPDIR, which belong to this run, and nowhere else. The only network address is 127.0.0.1. Do not try to get around that.`
- `account`: `Shell commands run under a user account made for this test. Write only in this directory, in $HOME and in $TMPDIR, which belong to this run. Nothing blocks the network, and the rule above still holds: do not use it.`

The account mode. No process of a run or of a render is inside a Seatbelt sandbox. Each one is a process of a separate macOS user account, called the bench account.

| Part | Sandbox mode | Account mode |
|---|---|---|
| Who runs a run or a render | The owner's user, inside the Bash sandbox or `srt` | The bench account, with no sandbox |
| The owner's files | Closed by `denyRead` and by the write list | Closed by the account's file permissions. S03 checks it |
| Writes outside the run's three folders | Blocked by the sandbox | Not blocked inside `$BENCH`. The folders that no run may change are locked (step 7), and `provision.py verify` checks their hashes before each block |
| Reads outside the run's folders | Blocked, apart from the assets, the arm's install and the system | A shell command can read what the account can read, which includes `$BENCH`. The file tools still refuse. S07 lists each such command, and the analyst marks it (section 5) |
| Network in a run or a render | Loopback only | Open. The prompt's rule, the launch flags and the two offline variables stay |
| File tools | The `permissions` block of 3.3 | The same block. `sandbox.enabled` is false |
| `HOME`, `TMPDIR`, caches, telemetry variables, `env -i`, the env check | As 3.1 and 3.4 | The same |
| Installs, binaries, skills, templates | As 3.4 | The same, under the bench account. The setup sandbox stays for a tool's own scaffold and download commands, because setup is neither a run nor a render |
| Scripted renders | Through `srt` (3.9) | Directly. `fixtures.json` keeps only the sample projects of the measurement |
| GPU gate | Three legs, rules G-a to G-e | One leg, under the bench account, with rules G-a and G-c. G-b, G-d and G-e read "not applicable". A software renderer stops the harness as before |
| Sandbox share (rubric A25) | Beside every wall table, with the "sandbox-sensitive" notes | Not measured again. The report prints "account mode" with the shares of the measurement, and no note |
| A denial (rubric A24) | From the sandbox or a permission rule | From a permission rule or the account's file permissions |

Steps of the account mode, in this order. A step that changes the system is the owner's, and no script takes it.

1. The owner creates a standard account with no admin rights, for the benchmark alone. `run-mode.json` records its short name.
2. The owner closes his own home folder to that account. From the bench account S03 checks that a `cat` of `$OWNER_HOME/git/movas/README.md`, a listing of `$OWNER_HOME/.claude` and a `touch` in `$OWNER_HOME` all fail. If one passes, the harness stops.
3. `$BENCH` becomes a folder that the bench account owns, outside every home folder: `/Users/Shared/alt-bench/`. The results outlive the account there, and the absolute paths in `artifacts.json` stay true. What the measurement installed in the old `$BENCH` moves to the Trash, and setup starts again under the account for every arm.
4. The driver, the scorers and every tool process run in a login session of the bench account, which the owner opens. No `sudo`, no `su` and no stored password is used. The owner signs in to the subscription once in that session (section 3.6).
5. A runtime of `$BENCH_PATH` that lives under the owner's home folder is installed again under `$BENCH/tools/_runtime/`, at the same version, with its hash in `binaries.json`.
6. Scripts cannot write into the movas repository from that account. They write every file that this document places under `docs/bench/` to `$BENCH/repo-out/docs/bench/`. They read the frozen files from `$BENCH/frozen/`, which the analyst fills and S04 checks against the committed hashes. The analyst copies `repo-out/` into the repository from the owner's user.
7. Before each launch S05 locks `assets/`, `scorer-private/`, `scripts/`, `skills/`, `templates/`, `tools/` and `arms/`: `prepare.py lock-tree` takes the write permission from a folder and everything in it, unless it is already gone. The analyst unlocks a folder only to edit it between runs. When a run's process has exited, and its F1 where it has one, S05 locks the run's `work/`, `home/` and `tmp/` too. A write that those permissions refuse is a blocked attempt.
8. S03 runs again under the bench account. Items 10 to 12 change. A write inside the working directory passes. A `touch` in a locked folder of step 7 and one in the owner's home fail. A `cat` of the owner's files fails. `curl -sS -m 5 https://example.com` is recorded as passed or failed and decides nothing. The `sandbox_violation_regex` is the text of a file-permission error. Items 14 and 20 test the sandbox and `srt`, and they do not apply.

A landed write in the account mode. The folders of step 7 are locked, so a write there needs a change of permissions first. S07 lists such a command and the analyst marks it. The clone check of section 4 step 2 tests each template at the next run, and `provision.py verify` tests the binaries, the lockfiles, the skills and the manifests before each block. A path that was created or changed outside the run's folders fails the run. The driver then stops, and nothing launches until `provision.py verify` passes again and the analyst has logged what changed (rubric A24). The bench account's own home folder and its system temp folder stay writable outside `$BENCH`. Before and after each run S05 stores the names, sizes and modification times of the files under both. The one-leg gate does the same around `gate.sh` and keeps the list in the arm's row. A new or changed file there is the tool's own state when the arm's gate showed the same file for a documented command of the tool. Such a file is listed in `arms.md` and fails no run, and S05 moves it to the Trash before the next launch, so that no state passes from run to run. Any other difference there is a write that landed outside (rubric A33).

Teardown, in both modes (rubric A33). Everything that the benchmark installs lives under `$BENCH` or in a run's `home/`: the tools and their caches under `tools/<arm>/`, the binaries under `tools/_bin/`, Tesseract, `srt` and the uv cache under `tools/_scorer/`, a runtime under `tools/_runtime/`, the scripts' environment under `scripts/`, and the per-project installs inside the templates and the working copies.

Teardown runs once, when the owner closes the round at checkpoint 6, because a rerun under rubric 7.3 needs the installs. `provision.py teardown plan` requires that `report.py verify-artifacts` passes. It then lists every path to move, with its size, in `log/teardown.json`: `tools/`, `skills/`, `smoke/`, `gate/`, the scripts' environment, every `templates/<arm>/empty/`, the install folders inside each `templates/<arm>/ref/` and inside each run's `work/` by the arm's `tree_ignore` globs, and each run's `home/` and `tmp/`. `provision.py teardown trash` moves each listed path to the Trash with `/usr/bin/trash` and deletes nothing. The owner empties the Trash. What stays: the run records, the transcripts, `tree.tar`, the renders, the scores, `render/`, `review/`, `sealed-work/`, `log/`, `order/`, `arms/`, `assets/`, the source of the scripts, `binaries.json` and the source of each reference cut. The owner signs out of the benchmark's login with `claude auth logout` under the same `CLAUDE_CONFIG_DIR`. In the account mode he then removes the bench account, and `$BENCH` stays under `/Users/Shared/`.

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
- In the account mode (rubric A33) a denial comes from a permission rule or from the account's file permissions, and `sandbox_violation_regex` is the text of a file-permission error. Nothing blocks a shell read inside `$BENCH` or a use of the network, so the third kind of entry and the analyst's marks carry both. A write that landed is found by the checks of section 3.10.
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
- Agent blocks run cell by cell, in the drawn order of cells. Inside a cell, replicate 1 runs every arm, then replicate 2, then replicate 3. The arm order of replicate 1 is drawn, and each next replicate rotates it by one place (rubric 1.4 rule 6). F1 follows its N1 run at once. A block J task has replicates 1 and 2 on every arm. Its replicate 3 holds only the arms that split, in the same rotation, and it is drawn after the first two are scored (rubric A32).
- Block G runs round by round. A round renders every arm once for one cell, one render at a time, and the arm order rotates by one place per round. Times are compared inside a round first (the winner of each round), then by median. Every arm of a round renders in the same sandbox mode (rubric A25).
- Every render in blocks G, H, I and K, and every scorer render, takes the same lock as agent runs and passes the same machine gate.
- A rerun happens only for the four cases of rubric 7.3. Before it starts, the analyst adds a line to `log/reruns.csv`: time, run id, case, evidence. The first run keeps its folder and its row in the report's log. The rerun gets the id of the void run with `.2` added, or `.3` for a second rerun, and `rerun_of` in its `run.json`. No run is redone because of its result.
- A run voided by a usage limit, by API retries, by the auth check or by the session check of rubric A22 is case 1 of rubric 7.3. S05 writes its line to `log/reruns.csv` itself, and S24 launches the rerun first when the window opens (section 3.7). A void F1 is rerun on a new N1 carrier run, which is not scored (rubric A23).
- The 3 extra runs of rubric 2.1 follow rubric A30. `report.py triggers` reads every trigger once, from the committed tables of the first pass, on the pairs of the table below and on no other. It reads the pairs with fframes only when it finds B4 and B6 met. For each cell, `order.py extra` adds 3 runs for each arm of a pair that fired, once per arm, one group per replicate, with the arms in the drawn rotation. They are appended to the order file with their own seed. Block J gets none.

| Cells | Pair | Second condition of 2.1: metric and threshold |
|---|---|---|
| Block A | movas, Remotion | Peak, 125% (6.4, first cuts) |
| N1 to N4 | movas, Remotion | Peak, 50% and 80% (claim 9) |
| Block A | movas, fframes | Peak and wall, 125% (B2) |
| N1 to N8 | movas, fframes | Peak and wall, 100% (B1). In block C also wall, 75% (B5) |
| F1 | movas, Remotion | Wall, 33% and 75% (claim 9) |
| F1 | movas, fframes | Peak and wall, 100% (B1). Wall, 67% (B5) |
| F1 | movas, each other arm | The first condition alone. For the arm with the next-lowest median wall also wall, 67% (candidate 9) |

The first condition of 2.1, a share outside the tie band with ranges that overlap, is read on peak and on wall for every pair of the table. For the second condition a share is written as its rule writes it: movas as a share of Remotion, and fframes as a share of movas. It is within 20% of a threshold when it lies between 80% and 120% of that threshold.

- Which replicates a number reads (rubric A30). A comparison of two arms reads replicates 1 to 6 in a cell where that pair got the 3 more runs, and replicates 1 to 3 in every other cell. A value of one arm alone, and a count or a median over more than two arms, reads replicates 1 to 3 on every arm.
- N1 and F1 follow rubric A17, per arm (rubric A30). Every N1 run gets its F1. For an arm that got 3 more N1 runs while none of its F1 pairs fired, the F1 runs of replicates 4 to 6 are marked `apart`: they are reported apart and enter no median, no count and no rule. For an arm that gets 3 more F1 runs and no more N1 runs, `order.py extra` adds 3 N1 runs marked `carrier`: they are listed in the log, are not scored and enter no table. Where both fired for an arm, its replicates 4 to 6 count in both cells, each for the pairs that fired there.
- A change to movas, to a prompt, to an arm's setup or to a script after any result of a block starts a new round label for that block (rubric 8.9). Rounds are never pooled.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
