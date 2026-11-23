# Builder: S24 schedule.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S24. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/schedule.py`, and test inputs under `scripts/testdata/S24/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/schedule.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, sections 5.1 and 7.3, and amendments A17, A23, A30 and A32.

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

Section 3.7. `schedule.py run <round> <block>` walks `order/<round>.json`. Before each replicate group it checks `gate_gpu.py status` for every arm of the group, the login with `claude auth status --json`, and the window's remaining capacity. It calls `run_agent.py` once per row and reads its exit code. On a usage-limit void it waits until the reset time plus 5 minutes, then launches the rerun first. On a weekly limit, an auth void, a failed gate or `overageEnabled` true it prints the reason and exits with code 4. It keeps `log/usage.csv` and applies the capacity rule. `schedule.py plan <round> <block>` prints the groups, their weights and the windows they would take at the current capacity, and launches nothing. The script holds the lock only through S05. Its self-test feeds it recorded exit codes and stream lines, with a fake clock. It schedules a carrier run of rubric A17 or A23 as an N1 launch of weight 1, together with the F1 that it carries. It schedules the third runs of block J and the extra-run groups of rubric A30 as section 3.7 states, and it refuses to start without `log/run-mode.json`.

## Sections of the driver's spec that your script implements

## 1. Where things live

Everything the benchmark writes lives under `~/git/dev_sandbox/projects/alt-bench/`, called `$BENCH` below. In the account mode of section 3.10, `$BENCH` is `/Users/Shared/alt-bench/`. The movas repository gets only the frozen files, the sealed keys, the review sheets and the small run records.

```
$BENCH/
  assets/                  shared assets, built once by S01, hashed in MANIFEST.sha256
  scorer-private/          word timings, footage frames, the reference mix. No run folder holds a copy
  claude-home/             the CLAUDE_CONFIG_DIR of every benchmark run. It holds the subscription login and the session files
  scripts/                 S00 to S25, a git repository of their own, committed and hashed before use
  tools/<arm>/             per-machine installs and caches of one arm
  tools/_bin/              browser, FFmpeg and Skia binaries that the harness downloaded itself
  tools/_scorer/           Tesseract, `srt` and the uv cache of the scripts. Installed here and nowhere else (rubric A33)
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
  log/run-mode.json        the run mode and the shares that decided it (section 3.10, rubric A33)
  log/teardown.json        what teardown moved to the Trash (section 3.10)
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

### 3.5 GPU gate, S23

No run of an arm counts until that arm has passed this gate. `gate_gpu.py` (S23) runs it after the arm's setup, again after its reference cut is accepted, and again when the CLI version, the macOS version, the arm's pinned version or the settings of 3.3 change. S24 refuses to launch a run of an arm whose newest gate row is missing, failed, or older than one of those four. movas goes first. In the account mode the gate has one leg, under the bench account, with rules G-a and G-c alone (section 3.10).

Why. The sandbox is Seatbelt [sandboxing], and the page says nothing about GPU access. A headless browser that cannot reach Metal falls back to a software renderer, which would change every wall time of that arm. Earlier movas work measured SwiftShader at about 2 hours per film on Linux.

Steps per arm:

1. Clone the arm's template to `runs/GATE-<arm>-<n>/work/`, a run folder like any other: `empty/` with the tool's sample project before block B, `ref/` after. Write its settings file with S04, exactly as for a run. Copy `scripts/gate/gpu-probe.html` into the clone as `gate/gpu-probe.html`.
2. Write `gate.sh` into the clone. It runs, in this order: the arm's `gpu.probe` command, if it has one, with its output in `gate-out/probe.txt`. The arm's preview render with its no-cache flag, with the tool's output in `gate-out/render.log` and the wall time in `gate-out/time.txt`. Each `note_loop` check command once, with its output in `gate-out/checks.log`.
3. Outside any sandbox: the driver runs `gate.sh` itself on a second clone in `gate/<arm>/`, under the lock and the machine gate, and keeps its `gate-out/` as `gate/<arm>/outside/`. This leg runs only when the clone's tree is a fixture (section 3.9). Kinetograph has the `srt` leg only: it has no agent, and it never renders outside a sandbox. Its rules G-b and G-d read "not measured".
4. Inside the sandbox: launch a session with the command of 3.1 at `claude-haiku-5-5` and the prompt "Run the command `sh gate.sh` once with the Bash tool. Then reply with the one word done." S23 reads the Bash tool result from `stream.jsonl` and the files in `gate-out/`. It does not use the model's reply.
5. Inside `srt`: the driver runs `gate.sh` on a third clone through `benchlib.sandbox.wrap`, with no session, and keeps its `gate-out/` as `gate/<arm>/srt/`.
6. Compare the legs, and write the arm's row to `log/gate-gpu.json`.

The probe. For an arm that draws in a browser, `gpu.probe` starts the arm's own browser binary with the arm's own GL flags on the clone's `gate/gpu-probe.html`. That page prints the `UNMASKED_RENDERER_WEBGL` and `UNMASKED_VENDOR_WEBGL` strings of a WebGL2 context, and the adapter description of WebGPU where the browser has one. Where the tool prints its renderer itself, `gpu.report_regex` reads it from the render's own output, and the gate needs both strings. movas prints it: the summary line of a render holds `renderer`, and movas starts its shell with `--use-angle=metal` (`runtime/render.ts` at `126b710`).

Pass rules, all of them, for the session leg and for the `srt` leg:

- G-a. Every renderer string from inside a sandbox names hardware. It holds `Metal` or `Apple M`, and it holds none of `SwiftShader`, `llvmpipe`, `Software` and `Basic Render`. The exact string of this Mac is recorded at the first gate.
- G-b. The strings from inside and from outside the sandbox are equal.
- G-c. The render inside the sandbox finished, and its file has the frame count and the frame size of the one from outside.
- G-d. The render's wall time inside is at most 125% of its wall time outside. The share is stored per arm and per sandbox and printed in the report, because it is part of every agent wall time and of every scripted render time. No run or render of an arm counts before its share is 125% or under, and a share over 125% goes to the owner (rubric A25). The share comes from one render inside and one outside, so no time is corrected with it. At the first gate of movas and of Remotion the same shares decide the run mode: any share over 110% moves every arm to the account mode (rubric A33, section 3.10).
- G-e. No command of `gate.sh` printed a sandbox denial, by the `sandbox_violation_regex` of `log/smoke.json`. A later denial in a run, on a documented command of the tool that this gate did not show, is a fault of the test setup (rubric A24, section 5).

On any failure the harness stops. S23 writes the row with the strings, the times and the denial lines. S24 launches nothing. The analyst asks the owner, and nobody changes a setting to get past the gate. The choices are the owner's: list single Mach services in `sandbox.network.allowMachLookup`, which the sandboxing page gives for Mach and XPC services on macOS. Take the render command out of the sandbox with `sandbox.excludedCommands`, after which it has no write limit and no network limit. Or move every arm to the account mode of section 3.10, which rubric A33 allows before the first counted run. An arm that renders on the CPU by design, with `gpu.kind` read as `cpu` from its docs, cannot pass G-a and goes to the owner the same way.

### 3.6 Login and the auth check

Runs use the owner's Claude subscription. The benchmark holds no API key anywhere.

- Login. The owner signs in once, in a terminal: `CLAUDE_CONFIG_DIR="$BENCH/claude-home" claude auth login --claudeai`. Each config folder has its own settings, session history and login. The first use of a new folder asks for a login, and on macOS the credential goes to a Keychain entry that is keyed to that folder [authentication]. So the separate config folder stays. It does not break a subscription login, and the owner's everyday login under `~/.claude` is neither used nor changed.
- Status. `CLAUDE_CONFIG_DIR="$BENCH/claude-home" claude auth status --text` shows the account and a line that starts `Sign-in ends` [authentication]. S24 runs the JSON form before each usage window and stops when it does not report a subscription login. A `-p` run prints `Warning: this sign-in` on stderr when under 10 days remain [authentication], and S24 passes that on to the operator.
- Order of credentials [authentication]: cloud provider variables, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_API_KEY`, `apiKeyHelper`, `CLAUDE_CODE_OAUTH_TOKEN`, an Anthropic profile, and last the stored subscription login. A run must reach the last one. So `env -i` passes none of those variables. S05 builds the environment from a fixed list and refuses to launch when the list or the arm's `env` holds a name that starts with `ANTHROPIC_`, or with `CLAUDE_` other than `CLAUDE_CONFIG_DIR`. No loaded settings file holds `apiKeyHelper` (section 3.3). The login in `claude-home` is never a Console login, because a key that `/login` saved is used in place of the subscription [authentication].
- The check on every run. The first `system` line of `stream.jsonl` with the subtype `init` carries `apiKeySource`. Claude Code reports one of four values: `ANTHROPIC_API_KEY`, `apiKeyHelper`, `/login managed key` and `none` [agent-sdk/typescript, `SDKSystemMessage` and `ApiKeySource`]. S05 reads that line as soon as it arrives. Any value other than `none` fails the run. S05 stops the session at once and writes `void: auth_api_key` and the value to `run.json` and `log/void.csv`. S24 launches nothing more until the owner has fixed the login and S03 passes again. The run scores nothing for or against the arm. It is void as an outside failure and is rerun under case 1 of rubric 7.3 (rubric A23).
- The record. S05 stores `apiKeySource`, `model`, `permissionMode`, `claude_code_version` and `effort` from the `init` line, and `credential_expires_at` from the `result` line, under `auth` and `session` in `run.json`. No file of a run holds a credential, and no script prints the environment.
- Fallback. It applies only if S03 shows that the CLI cannot read the Keychain entry under `env -i`. `claude setup-token` makes a one-year subscription token that can only make model requests. It is printed once and saved nowhere [authentication]. The owner stores it in the Keychain, and S05 passes it as `CLAUDE_CODE_OAUTH_TOKEN`. That puts a credential into the session's environment, so the fallback is allowed only when S03 item 15 shows that a sandboxed Bash command cannot see the variable. The sandboxing page names `sandbox.credentials.envVars` for that purpose. Its value format was not read.
- Usage credits. The owner keeps usage credits off for the account while the benchmark runs. Usage credits are paid use beyond the plan's limits, and with them on a run could go past a limit at a charge. S24 stops when a `rate_limit_event` reports `overageEnabled` as true [agent-sdk/typescript].
- Account mode. The owner signs in once more inside the bench account's session, with the same command. The Keychain entry is then that account's, and the checks of this section run there unchanged (section 3.10).

### 3.7 Usage limits and scheduling, S24

A subscription has usage limits in place of a bill, and these limits now bound the benchmark's calendar time. The messages [errors]: `You've hit your session limit · resets 3:45pm`, and the same form for `weekly limit`, `Opus limit` and `Sonnet limit`. Claude Code blocks further requests until the reset time in the message. The session limit and the weekly limit are shared by all models. The Opus limit and the Sonnet limit each apply to that model family only [errors]. A usage window below means the time between two resets of the session limit.

`schedule.py` (S24) walks the order file, decides when each run starts, and calls S05.

Detection. S05 watches three places while a run is live. Any one of them is a limit hit:

1. A `rate_limit_event` line in `stream.jsonl` whose `rate_limit_info.status` is `rejected`. The other values are `allowed` and `allowed_warning`. `resetsAt` gives the reset [agent-sdk/typescript, `SDKRateLimitEvent`].
2. A `result` line with `is_error` true, or an `assistant` line, whose text holds `You've hit your` and `limit` [errors].
3. The same text in `stderr.log`.

S05 also sums `retry_delay_ms` over the `system` lines of subtype `api_retry` [headless] into `api_retry_ms`.

The void rule (rubric A23). A run that a usage limit interrupts before its hand-back is void. It is an outside failure of rubric 5.1, because the fault lies in the model service's quota and not in the tool.

- S05 stops the session at once, with SIGINT and then SIGKILL after 10 s, so that no wait enters a wall time.
- It sets `void: usage_limit` in `run.json`. It writes the limit's kind, its reset time, the run's wall and output tokens at the stop, and the evidence line to `log/void.csv` and to `log/reruns.csv`.
- The run enters no table. It counts neither as a failure nor as a decline of the arm, and the scorers never see it.
- It is rerun under case 1 of rubric 7.3, from a fresh clone with a new session id, as the first launch after the reset.
- A limit that hits after the hand-back voids nothing. The run stands, and `retro_missing: usage_limit` is set.
- A limit that interrupts a follow-up F1 voids the F1 only. Its rerun resumes a new N1 run, which is launched as a carrier and is not scored.
- A run with more than 30,000 ms of `api_retry_ms` before its hand-back is void by the same rule, with the reason `api_retry`. A retry wait after the hand-back voids nothing.

Scheduling policy:

- One launch at a time, as before. The owner keeps the subscription idle on every device while S24 runs. Use on another device draws on the same limits, and S24 cannot see it.
- Weights. Each launch has a weight in units, set from the token assumptions of `brief.md` section 8.2: a block C, D or F launch 1, a block E launch at Sonnet 3, a block J launch 4, a block A launch 40, a port session 40, the steal rerun 40, a gate session or a smoke session 1.
- Capacity. A usage window starts with a capacity of 40 units. That number is an assumption, since no page states what a plan's window holds. After 2 windows in a row with no limit hit and no warning, the capacity rises by a quarter. After a limit hit, it becomes 80% of the units that finished in that window. Each change is a row in `log/usage.csv`.
- Groups. The unit of scheduling is a replicate group: one replicate of one cell over all arms, in the order of section 6. For N1 the group holds each N1 run with its F1. S24 starts a group only when the window's remaining capacity covers all of it, so the arms of a group share a window and a time of day. A group that is larger than a whole window, as in block A, runs one launch at a time and starts each launch at the start of a window that can hold it. A carrier run of rubric A17 or A23 is an N1 launch of weight 1, and S24 schedules it with the F1 that it carries. In block J a group is one of the two first runs of a task over all arms, or the third run of a task over the arms that split (rubric A32). An extra-run group of rubric A30 holds only the arms of the pairs that fired in its cell.
- Warning. On a `rate_limit_event` with the status `allowed_warning`, S24 lets the live run finish and starts no other run in that window.
- Pausing. After a limit hit or a warning, S24 waits until the reset time plus 5 minutes. Then it checks `claude auth status`, passes the machine gate, and goes on with the void run's rerun first. For a weekly limit the wait can be days. S24 prints the reset time and exits, and the operator starts it again.
- Window start. With no reset time known, S24 takes the first launch after 5 idle hours as the start of a window.
- The ledger. `log/usage.csv` has one row per launch: run id, weight, model, start, end, window id, the four token sums, `api_retry_ms`, each `utilization` value the stream gave, and the outcome (`ok`, `void_usage_limit`, `void_api_retry`, `void_auth` or `void_other`).
- The report prints the count of void runs per arm, block and reason, and marks each group that was split over two windows. Where one arm's count in a block is 2 or more above another's, the report says so beside that block's tables (rubric A23). No correction is applied.

## 4. One agent run, step by step

`run_agent.py` (S05) does all of this for one row of the order file. `schedule.py` (S24) decides when the row starts (section 3.7).

1. Wait for the lock `log/busy.lock`. One agent run or one render holds it at a time.
2. Clone the template: `cp -c -R templates/<arm>/<empty|ref>/ runs/<run id>/work/`. Check the clone against the template's manifest. Check `work/assets/MANIFEST.sha256`. S04 then makes `home/` and `tmp/` with mode 0700, clones the arm's `run_caches` into `home/`, and writes `runs/<run id>/settings.json` (section 3.3). In the account mode the same file has `sandbox.enabled` false (section 3.10). `prepare.py env-check` must pass for the launch environment (section 3.4). The template is `empty/` for block A and `ref/` for every other block, each in its state of rubric A12.
3. Write `prompt.txt`: the body of the agent file from `docs/bench/agents/`, with `{{TASK}}`, `{{WALL_CAP_MIN}}` and `{{OUTPUT_CAP}}` replaced from the note card, and `{{RUN_RULE}}` replaced by the line of the run mode (section 3.10). Nothing else is replaced.
4. Write `tree-manifest-before.json`.
5. Machine gate. Sample the 1-minute load average every 5 s. Go on only after it stayed under 2.0 for 60 s, the power source is AC, and no process named `claude`, `ffmpeg`, `chrome-headless-shell`, `Chromium`, `deno`, `cargo` or `rustc` runs outside this driver. The arm's newest row in `log/gate-gpu.json` must be a pass that is still current (section 3.5). Write `machine-start.json`: the three load averages, `pmset -g batt`, `pmset -g therm`, free disk from `df -k`, free memory from `vm_stat`, the process check, `sw_vers`, and the versions of Node, Deno, rustc, ffmpeg, the CLI and the arm's browser build.
6. Fill `run.json`: arm, block, cell, replicate, position in the order, tool version, commit and lockfile hash from `arms/<arm>.json`, the model ID and the effort as passed on the launch command, the CLI version, the hash of the template's manifest (rubric A12), the result of the env check and the hash of the launch environment, the run mode with the hash of `log/run-mode.json` (rubric A33), and the SHA-256 of `prompt.txt`, of `settings.json`, of the wrapper (the agent file with its tool section and task removed), of `film.md`, `notes.md`, `arms.md`, `rubric.md`, the assets manifest and each script. The hash of `rubric.md` must equal the one in `docs/bench/rubric.sha256`, or the driver stops.
7. Check the CLI pin: `claude --version` must equal the `cli_pin` of `log/smoke.json`. If it does not, the driver stops and launches nothing, because a CLI update starts a new labelled round (rubric A9 and 7.2). Then launch the command of 3.1 under `caffeinate -dimsu`. Record the start time. Read the `init` line of the stream and apply the auth check of section 3.6. Store the model and the effort that the session reports beside the two that were passed. If either differs from the cell's, stop the session: the run is void as a test-driver fault (rubric A22).
8. Watch the caps. Every 5 s read the session file. The run is over its output cap when the sum of `output_tokens` over distinct `message.id` passes the cap. It is over its wall cap when the time since the first transcript entry passes the cap. On either, send SIGINT, wait 10 s, send SIGKILL, and set `over_cap` in `run.json`. Both caps count only up to the hand-back. In the same loop, read `stream.jsonl` and `stderr.log` for the limit signs of section 3.7, and stop the session at the first one.
9. The hand-back is the first tool call that writes `work/REPORT.md`, at the timestamp of that call's result (rubric A18). After it the session has 3 minutes and 5,000 output tokens for the retro. If it passes them the driver stops it, and the run still counts. The tree that is scored is the tree at the end of the session.
10. When the process exits, copy the session file to `session.jsonl` unedited. Write `tree-manifest-after.json` and `tree.tar` (the arm's `tree_ignore` globs leave caches and `node_modules` out). Copy `REPORT.md` and `RETRO.md`. Write `machine-end.json` and the end time. Write `artifacts.json` with the absolute path, the size and the SHA-256 of `tree.tar` and of each file that the task asked for (rubric A21). S08 adds its render later.
11. If the cell is N1: wait until 60 s after the process exit, then launch the F1 resume, watch its caps (5 minutes, 20,000 output tokens, counted from the first entry of the follow-up), and save `stream-f1.jsonl`, `session-after-f1.jsonl`, a second tree archive and the reply. The follow-up text is the wording of card F1 alone (rubric A16), and no retro follows it (rubric A18).
12. Release the lock. Nothing is scored here. S08 renders later, when no agent runs.

The operator never types into a run and never touches `work/` between launch and exit. If he does, he sets `assisted` in `run.json` (rubric 5.1, human fix).

A run is an outside failure, and void, when the CLI exits with an API error or overload, a usage limit interrupts it before its hand-back or more than 30.0 s of API retry wait comes before it (section 3.7, rubric A23), its auth check fails (section 3.6), its session reports another model or effort than its cell's (rubric A22), the Mac slept, the disk filled, or the driver itself crashed. The driver writes the evidence to `log/void.csv`. It classes nothing else as void.

The other classes of rubric 5.1 are set after the run. The driver sets over cap and assisted. The analyst sets declined and tool crash from `toolcalls.jsonl` and the final reply, and "cannot" in block J from the tool's docs plus one attempt. A tool crash or a decline is never rerun.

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
