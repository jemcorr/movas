# Builder: S23 gate_gpu.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S23. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/gate_gpu.py`, and test inputs under `scripts/testdata/S23/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/gate_gpu.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, amendments A24, A25 and A33.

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

Section 3.5. `gate_gpu.py run <arm>` does steps 1 to 6 for one arm and writes its row to `log/gate-gpu.json`: the arm, the time, the hashes of the CLI version, the macOS version, the arm's JSON and the settings file, every renderer string of the three legs, the wall times and their shares, the denial lines, and a result per rule G-a to G-e. `gate_gpu.py status <arm>` exits 0 only when the newest row of that arm passed and its four hashes are current. The script changes no settings file. Its self-test runs the comparison on stored sample outputs, one passing set and one failing set per rule, and launches no session. Rule G-d carries rubric A25 and the 110% decision of rubric A33, and rule G-e rubric A24. `gate_gpu.py run <arm> --mode account` runs the one leg of section 3.10 and applies rules G-a and G-c. In that mode the row also lists the files that `gate.sh` added or changed under the bench account's home folder and its system temp folder.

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

### 3.1 Shape

One new session per run, headless, the whole task in the first prompt.

```
cd "$RUN/work" && env -i \
  HOME="$RUN/home" TMPDIR="$RUN/tmp" PATH="$BENCH_PATH" LANG=en_US.UTF-8 TERM=dumb \
  CLAUDE_CONFIG_DIR="$BENCH/claude-home" \
  DO_NOT_TRACK=1 DISABLE_AUTOUPDATER=1 npm_config_offline=true CARGO_NET_OFFLINE=true $ARM_ENV \
  claude -p "$(cat "$RUN/prompt.txt")" \
    --model "$MODEL_ID" --effort "$EFFORT" \
    --output-format stream-json --verbose \
    --session-id "$SESSION_UUID" \
    --setting-sources project --strict-mcp-config \
    --settings "$RUN/settings.json" \
    --tools "Bash,Read,Edit,Write,Glob,Grep,Skill" \
    --allowedTools "Bash" "Read" "Edit" "Write" "Glob" "Grep" "Skill" \
    --disallowedTools "WebSearch" "WebFetch" "Agent" \
    --permission-mode acceptEdits --permission-prompts none \
    > "$RUN/stream.jsonl" 2> "$RUN/stderr.log"
```

| Part | Value | Why |
|---|---|---|
| `$MODEL_ID` | `claude-opus-5-5` for block A and the block B ports. `claude-sonnet-5-5` for blocks C, D, E, F and J. `claude-haiku-5-5` for script builders and the GPU gate | Rubric 1.4 rule 1: one model ID string per cell. The full ID, never an alias |
| `$EFFORT` | `high` with Opus, `low` with Sonnet | Rubric 1.3. Opus 5.5 defaults to medium, so the flag is always passed. Every run is checked against the effort that its session reports (rubric A22) |
| `DISABLE_AUTOUPDATER=1` | Keeps the CLI from updating itself between runs | The CLI is pinned at 2.1.330 like a tool's version (rubric A9). The variable's name is from memory of the settings page and is to verify at setup. S05 also compares `claude --version` with the pin before every launch |
| `env -i` | A clean environment, built from the names in the command and nothing else | It keeps `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_PROFILE`, `CLAUDE_CODE_EFFORT_LEVEL` and the user's shell settings out. With `-p`, an `ANTHROPIC_API_KEY` in the environment is always used [authentication]. `CLAUDE_CODE_EFFORT_LEVEL` would override `--effort` |
| `HOME`, `TMPDIR` | Two folders inside the run folder, made empty by S04 | No process of a run sees the owner's home. A tool that writes to `~` or to the temp folder writes inside the run (owner ruling, 2026-11-22) |
| `CLAUDE_CONFIG_DIR` | A folder used by benchmark runs only | The user's own `CLAUDE.md`, skills, memory and settings never load. The folder has its own subscription login (section 3.6). The session file lands in it |
| No credential | The command and its environment hold no key and no token | The CLI reads the login itself from the macOS Keychain (section 3.6) |
| `--setting-sources project` | Project settings only | The tool's own `CLAUDE.md`, `AGENTS.md` and `.claude/skills/` in the copy load. That load is part of the tool's cost |
| `--settings` | The run's sandbox and permission settings (section 3.3) | Command-line settings rank above the project files [settings] |
| `--tools` | The built-in tools that exist in the session | Web tools and the subagent tool do not exist. The same list on every arm |
| `--allowedTools` | Pre-approval of the same list | Since CLI 2.1.302 a headless run denies a call nobody approved [headless] |
| `--permission-mode acceptEdits` | Edits inside the working directory pass | An edit outside it is denied and shows in the transcript |
| `--permission-prompts none` | Nobody answers a prompt | Anything that would prompt is denied at once (`claude --help`) |
| `$ARM_ENV` | The `env` object of `arms/<arm>.json`, with `{RUN}`, `{TOOLS}` and `{BIN}` replaced by the run folder, `tools/<arm>` and `tools/_bin` | The arm's browser, ffmpeg, cache and config variables, and its telemetry and update switches, as its audit lists them (section 3.4). No name in it may start with `ANTHROPIC_` or `CLAUDE_` |
| `$BENCH_PATH` | The system path plus the pinned Node, Deno, cargo and ffmpeg folders | The same on every arm. `$BENCH/bench-path.json` lists the folders and the read roots they need |

The follow-up F1 resumes the N1 session with the same flags, without `--session-id`:

```
claude -p --resume "$SESSION_UUID" "$(cat "$RUN/f1.txt")" <the same flags> > "$RUN/stream-f1.jsonl"
```

The text of `f1.txt` is the wording of card F1 alone, byte-equal on every arm (rubric A16). No retro follows an F1 (rubric A18).

Flags read from `claude --help` of CLI 2.1.330 on 2026-11-22: `-p`, `--model`, `--effort`, `--output-format`, `--verbose`, `--session-id`, `-r/--resume`, `--setting-sources`, `--settings`, `--strict-mcp-config`, `--tools`, `--allowedTools`, `--disallowedTools`, `--permission-mode`, `--permission-prompts`. `--bare` and `--safe-mode` are not used, because both turn project skills off. `--max-budget-usd` is not used, because a subscription run has no bill to cap.

### 3.3 Sandbox and permission settings of a run

S04 writes `runs/<run id>/settings.json` when it clones the working copy. The owner asked for a project-level settings file in the run folder. The file is in the run folder, one level above the working copy, and it loads through `--settings`. Three reasons: `sandbox.network.strictAllowlist` is ignored when it comes from project settings and honoured from `--settings` [agent-sdk/typescript, `SandboxNetworkConfig`]. A tool's own `.claude/settings.json` in the working copy stays byte-equal to its template. And the agent can neither read nor edit a file outside `work/`. If S03 shows that the project file is needed as well, S04 writes the same JSON to `work/.claude/settings.json` and the tree manifests leave it out.

S04 replaces `$RUN`, `$BENCH`, `$ARM` and `$OWNER_HOME` with absolute paths. `$OWNER_HOME` is the owner's real home folder, read from the user database and never from `$HOME`, which points into the run. No path in the file starts with `~`, because `~` would follow `$HOME`. In a permission rule an absolute path starts with two slashes, so S04 writes one slash and then the absolute path.

```json
{
  "sandbox": {
    "enabled": true,
    "failIfUnavailable": true,
    "allowUnsandboxedCommands": false,
    "excludedCommands": [],
    "filesystem": {
      "allowWrite": ["$RUN/work", "$RUN/home", "$RUN/tmp"],
      "denyRead": ["$OWNER_HOME"],
      "allowRead": ["$RUN/work", "$RUN/home", "$RUN/tmp", "$BENCH/assets", "$BENCH/tools/$ARM", "$BENCH/tools/_bin"]
    },
    "network": {
      "allowedDomains": ["127.0.0.1", "localhost"],
      "strictAllowlist": true,
      "allowLocalBinding": true
    }
  },
  "permissions": {
    "blockReadsOutsideWorkingDirectories": true,
    "blockWritesOutsideWorkingDirectories": true,
    "deny": [
      "Read(/$OWNER_HOME/.claude/**)", "Read(/$OWNER_HOME/.agents/**)", "Read(/$OWNER_HOME/.ssh/**)",
      "Read(/$OWNER_HOME/.config/**)", "Read(/$OWNER_HOME/Library/**)", "Read(/$OWNER_HOME/git/movas/**)",
      "Read(/$BENCH/scorer-private/**)", "Read(/$BENCH/templates/**)", "Read(/$BENCH/arms/**)",
      "Read(/$BENCH/claude-home/**)", "Read(/$BENCH/scripts/**)", "Read(/$BENCH/order/**)",
      "Read(/$BENCH/render/**)", "Read(/$BENCH/sealed-work/**)", "Read(/$BENCH/review/**)",
      "Read(/$BENCH/gate/**)", "Read(/$BENCH/log/**)", "Read(/$BENCH/skills/**)",
      "Edit(/$BENCH/assets/**)", "Edit(/$BENCH/tools/**)"
    ]
  }
}
```

S04 adds to `allowRead` each read root of `bench-path.json` that lies under the home folder and each entry of the arm's `sandbox.read_roots`. It adds one `Read(/$BENCH/tools/<other arm>/**)` rule per other arm.

| Key | What it does here | Source |
|---|---|---|
| `sandbox.enabled` | Turns the Bash sandbox on. The default is false. The sandbox covers Bash commands and their child processes. It does not cover Read, Edit, Write, WebFetch, MCP servers or hooks. On macOS it is Seatbelt | [sandboxing] |
| `sandbox.failIfUnavailable` | Claude Code exits at startup when the sandbox cannot start, so no run goes on without it | [sandboxing], [agent-sdk/typescript] |
| `sandbox.allowUnsandboxedCommands` | `false` removes the model's request to retry a command outside the sandbox. The default is true | [sandboxing], [agent-sdk/typescript] |
| `sandbox.excludedCommands` | Empty. No command runs outside the sandbox | [agent-sdk/typescript] |
| `sandbox.filesystem.allowWrite` | The working copy and the run's `home/` and `tmp/`. By default a sandboxed command can write to the working directory, to a per-user temp folder that the sandbox gives as `$TMPDIR`, and to added directories. No directory is added. S03 item 19 records which temp folder a command sees | [sandboxing] |
| `sandbox.filesystem.denyRead`, `allowRead` | Close the owner's home folder and open only the run's three folders, the shared assets, the arm's install and the harness's binaries again. The docs show this pair in project settings with a relative path. Paths outside the home folder, which hold the system and the runtimes, stay readable | [sandboxing] |
| `sandbox.network.allowedDomains` | Loopback only. The list starts empty and takes host names, wildcards and an optional port. An IP entry with no port opens every service on that address. A loopback-only host name is refused unless its IP is listed. No model API host is listed, because the sandbox applies to Bash commands and the CLI's own requests are not one | [sandboxing], S03 item 16 |
| `sandbox.network.strictAllowlist` | Refuses a host outside the list at once in place of a prompt. CLI 2.1.219 or later. Honoured from user settings, managed settings and `--settings` only | [agent-sdk/typescript], [settings-reference] index |
| `sandbox.network.allowLocalBinding` | Lets a sandboxed command bind a local port. The default is false. Every arm that draws in a browser serves its page from a local port | [agent-sdk/typescript] |
| `permissions.blockReadsOutsideWorkingDirectories`, `permissions.blockWritesOutsideWorkingDirectories` | The file tools refuse every path outside the working directories, in every permission mode. The read key needs CLI 2.1.257, the write key 2.1.314. The CLI here is 2.1.330 | [permissions] |
| `permissions.deny` | A second layer for the file tools, below | [permissions] |

The file tools and the deny rules. Read, Edit and Write are not sandboxed, so permission rules govern them [sandboxing]. The owner asked for deny rules on everything outside the run folder. One pattern cannot say that. The run folder lies under the home folder, a deny rule on any folder above it would also match it, and a deny wins over every allow [permissions]. So the two `block...OutsideWorkingDirectories` keys carry the rule "everything outside", and the deny list names each known root beside the run folder. The list relies on these facts [permissions]:

- Rules use gitignore patterns. `//path` is absolute, `~/path` is under the home folder, `/path` is relative to the settings source.
- `Edit` rules cover every built-in tool that edits files. A `Write(path)` rule matches nothing, so the list has none.
- A `Read` deny also blocks Edit and Write on that path. The Write part needs CLI 2.1.228.
- Deny rules apply in a folder nobody trusted, and `-p` shows no trust dialog.
- Read and Edit deny rules also reach the file commands that Claude Code recognises in a Bash command, and they are merged into the sandbox's own lists. That is why `assets` and `tools` get an `Edit` deny only: the tool's commands must read them. S04 stops when a read root lies under a path that a deny rule names.

Per-arm additions live in `arms/<arm>.json` under `sandbox` and are printed in `arms.md`:

- `read_roots`: folders under the home folder that the tool's runtime must read.
- `run_caches`: a cache that the tool must write during a run, for example a warmed npx cache or a Cargo target folder. S04 clones it from `tools/<arm>/` into the run's `home/` at the path that the arm's `env` names, so the write stays inside the run folder and outside the working copy.
- `mach_lookup`: empty unless the owner adds a service after a failed GPU gate (section 3.5).

Hooks and MCP servers run outside the sandbox [sandboxing]. `--strict-mcp-config` removes the MCP servers. The `env` block and the helper commands of a project settings file are used under `-p` even in a folder nobody trusted [permissions]. So S04 fails a template whose project settings hold `hooks`, `apiKeyHelper`, or an `env` name that starts with `ANTHROPIC_` or `CLAUDE_`, and the owner rules on it before the arm is accepted.

What this sandbox does not cover. It covers what an agent session runs. The scripted renders of S08 and S13 to S18 have no session, and section 3.9 gives them the same policy through `srt`.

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

### 3.9 Scripted renders, `srt` and fixtures

The Bash sandbox of 3.3 covers what an agent session runs. The scorer's scripts render too, with no session: S08 and S13 to S18. The owner's ruling of 2026-11-22: every render has loopback as its only network, and a scripted render runs in a sandbox whenever it renders code that an agent wrote. It may run without one only on a fixture.

- The rule. Every scripted render runs through `srt`, unless the three conditions of the exception below all hold.
- A fixture is a source tree that is frozen and that the analyst has read. `fixtures.json` lists each one by tree hash, with the arm, the date, the reviewer and four checks: no remote URL, no shell-out, no file access outside the project, and browser and package hashes equal to the recorded ones. A tool's own sample project is a fixture once the analyst has read it. A reference cut becomes one when the analyst has reviewed it after its acceptance. A reference cut with one of the analyst's own patches or plants is one when the patch is listed too.
- Not a fixture: any tree out of an agent run, and a reference cut before its review. So S08 always renders sandboxed.
- The exception. A render may run without `srt` only when its tree is a fixture, the arm's JSON names the tool's own switch that holds it to loopback (`loopback_switch`: a browser host rule or an offline flag), and the analyst has written the reason in the row. Kinetograph has no exception, because its audit could not review its native addon.
- Timed renders of block G use one mode for every arm in a round, and the round's rows say which. The default is `srt`. Every time includes the sandbox, and none is corrected for it (rubric A25).

A scripted render works in a folder with the same three parts as a run: `work/`, `home/` and `tmp/`. `prepare.py render-folder` makes it and writes `srt-settings.json` with the policy of 3.3: writes to those three folders only, the owner's home closed for reads with the same folders, the assets, the arm's install and `tools/_bin` opened again, loopback as the only network, and local binding allowed. The environment is the one of 3.1: `env -i`, `HOME` and `TMPDIR` in the render's folder, the arm's `env`, and no `CLAUDE_` name. `benchlib.sandbox.env` and `benchlib.sandbox.wrap` (S00) build the environment and the command, and no script calls a tool any other way.

`srt` is the command of Anthropic's sandbox-runtime, the sandbox that Claude Code uses, run by itself. To verify at setup, none of it confirmed here: its package name and version (expected `@anthropic-ai/sandbox-runtime`), its install from a pinned lockfile under the rule of 3.4, the flag that takes a settings file, the names of its settings keys, whether it has keys like `allowRead` and `allowLocalBinding`, and whether its Seatbelt profile equals the one Claude Code applies. The GPU gate runs every arm's render through `srt` as well (section 3.5), so a difference between the two sandboxes shows there before any render counts.

In the account mode of section 3.10 no render runs through `srt`. `sandbox.wrap` returns the command unchanged, every render is a process of the bench account, and no render needs the fixture rule to run.

### 3.10 Run mode: sandbox or bench account

Owner ruling of 2026-11-23, rubric A33. The benchmark runs in one of two modes, the same for every arm. Sections 3.3, 3.5 and 3.9 describe the sandbox mode. This section holds the measurement, the decision, the account mode and the teardown.

The measurement. It is item 22 of the smoke test. For the mode decision, run three time-paired rounds per measured arm, alternating order (inside first in rounds 1 and 3, outside first in round 2), record every round, and decide on the median share (rubric A34). A share needs an arm that can render, so the item comes after the setup and the first GPU gate of movas and of Remotion, the control, and before the setup of any other arm. The measure is rule G-d of each arm's first gate (section 3.5), on the tool's own sample project: the wall time of one preview render inside the sandbox as a share of its wall time outside. Each arm has two shares, one for the session leg and one for the `srt` leg. The three legs run back to back, each under the machine gate of section 4.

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

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
