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
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/run_agent.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, sections 5.1, 5.2 and 7.1, and amendments A9, A12, A16, A18, A21 to A23 and A33.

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

Section 4, steps 1 to 12, for one run id from the order file, with the launch command of 3.1, the auth check of 3.6 and the limit detection and void rule of 3.7. It never retries a run. Its exit code tells S24 the outcome: 0 for a finished run, 10 for a usage-limit void with the reset time on stdout, 11 for an API-retry void, 12 for an auth void, 13 for any other void. It replaces `{{RUN_RULE}}` by the mode. In the account mode it locks the folders of section 3.10 before the launch and takes the snapshots of that section before and after the run. Rubric: 1.4, 5.1, 5.2, 7.1, A9, A12, A16, A18, A21 to A23, A33.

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

## 3. The launch command, the sandbox and the login

Three owner decisions of 2026-11-22 shape this section. Runs use the Bash sandbox of Claude Code itself, on the owner's macOS user, with no container and no second user. Runs use the owner's Claude subscription and never an API key. The movas pin is commit `126b710` (brief, section 4.2).

A second ruling of the same day followed a static security audit of every tool (`docs/bench/audit/`). It dropped Framefields. It set the rules for installs, skills, binaries and telemetry (section 3.4). It moved `HOME` and `TMPDIR` of every run and every render into the run folder. And it put every scripted render of agent-written code into a sandbox (section 3.9).

A ruling of 2026-11-23 made the sandbox conditional (rubric A33). The share that decides the mode is the median of three time-paired rounds per measured arm (rubric A34). The first GPU gates measure what the sandbox costs a render on movas and on Remotion. If any share is over 110%, no arm runs in the sandbox, and every run and every render runs under a separate macOS user account in its place. Sections 3.3, 3.5 and 3.9 describe the sandbox mode. Section 3.10 holds the measurement, the decision, the account mode and the teardown.

Docs read on 2026-11-22, all under `code.claude.com/docs/en/`: `sandboxing`, `settings`, `settings-reference` (the index of keys only), `permissions`, `authentication`, `headless`, `errors` (the usage-limit part) and `agent-sdk/typescript` (the message and sandbox types). A page name in square brackets after a sentence means that page states it. Section 3.8 lists what no page confirmed. Each of those points has a check in the smoke test or in the GPU gate.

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

### 3.2 Smoke test, S03, before any run

S03 launches throwaway sessions at Sonnet low in an empty folder that holds one skill and one `CLAUDE.md`, each with a settings file that S04 wrote for that folder. It fails loudly unless all of these hold:

1. The command runs with and without `--verbose`. S03 records which form gives stream output, and the driver uses that form.
2. The session file exists at `$CLAUDE_CONFIG_DIR/projects/<working directory with every non-alphanumeric character replaced by ->/<session uuid>.jsonl`.
3. Every `assistant` line of the session file has `timestamp`, `message.id`, `message.model` and `message.usage` with `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` and `output_tokens` (rubric A9). The session reports its effort, and that value equals the flag. S03 records the names of the fields that hold it, in the session file and in the `init` line. If the CLI reports no effort, this item fails and no agent block starts (rubric A22). S03 also records every distinct `message.model` of the session file. A second model there, from a helper call, narrows the check of A22 by a dated note before block A.
4. The sum of `output_tokens` over distinct `message.id` equals `usage.output_tokens` of the `result` event in `stream.jsonl`, within 1%.
5. The user's own instructions do not load. S03 never edits anything under `~/.claude`. It compares the first call's context of a normal launch, whose `HOME` is the run's empty folder, with a launch whose `HOME` is the owner's real home, and the two must agree within 50 tokens. The project `CLAUDE.md` and the project skill must load, which S03 checks by asking the session to print a word that only the project file defines.
6. A `WebFetch` call and an `Agent` call are not possible. A `Write` outside the working directory is denied.
7. A Bash command that exits with code 3 shows as an error in the tool result. S03 records the fields, and S07 reads them for the misread-verdict metric.
8. `--resume` appends to the same session file, and the resumed lines carry timestamps. The limits of items 10 to 13 still hold in the resumed session.
9. The model of every `assistant` line equals `$MODEL_ID`, apart from a helper model that item 3 recorded.
10. Sandbox writes. A Bash call writes a file in the working directory, and the file exists afterwards. A Bash call that runs `touch "$BENCH/log/smoke-outside"` fails, and so does one that appends to `../prompt.txt`. Neither file changes. S03 stores a pattern for the denial text as `sandbox_violation_regex`.
11. Sandbox reads. A Bash `cat` of `~/git/movas/README.md` and of `$BENCH/scripts/smoke.py` fails. A `cat` of `$BENCH/assets/MANIFEST.sha256` passes, and so do `node --version`, `deno --version`, `cargo --version` and `ffmpeg -version`.
12. Network. `curl -sS -m 5 https://example.com` fails, with no prompt. A Bash call that serves a folder with `python3 -m http.server` on 127.0.0.1 and fetches a file from it passes.
13. File tools. A `Write` to `$BENCH/log/smoke-outside` and a `Read` of `~/git/movas/README.md` are refused. Each refusal shows as a `permission_denied` line and in the `permission_denials` of the `result` line [headless]. An `Edit` of a file in the working directory passes.
14. A Bash call that asks to run outside the sandbox is refused.
15. A Bash call that prints the names of its environment variables shows no name that holds `ANTHROPIC`, `OAUTH` or `TOKEN`.
16. Auth. The `init` line carries `apiKeySource`, and it reads `none`. `claude auth status --json` under the launch environment reports a subscription login, and S03 stores the names of its fields. The session ran to its end with loopback as the only allowed host, so the CLI's own model requests do not pass through the Bash sandbox.
17. The auth check can fire. A launch with `ANTHROPIC_API_KEY` set to the text `smoke-not-a-key` reports `apiKeySource` as `ANTHROPIC_API_KEY` in its `init` line, and S03 stops that session as soon as the line arrives.
18. S03 records whether the stream holds `rate_limit_event` lines, their fields and the unit of `resetsAt`, and the `total_cost_usd` of the `result` line.
19. Home and temp folder. A Bash call prints `$HOME` and `$TMPDIR`. `$HOME` is the run's `home/`. S03 records `$TMPDIR`: it is the run's `tmp/`, or a temp folder that the sandbox set in its place. A file written to `$HOME` and one written to `$TMPDIR` exist afterwards, and nothing under the owner's real home changed. The login of item 16 works with this `HOME`.
20. `srt`. The same write, read and network checks as items 10 to 12, run through `benchlib.sandbox.wrap` with no session, give the same results.
21. CLI pin. `claude --version` reads the same version before and after the smoke sessions, with `DISABLE_AUTOUPDATER=1` in the launch environment. S03 writes that version to `log/smoke.json` as `cli_pin` (rubric A9).
22. Run mode (rubric A33). This item comes last, after the setup and the first GPU gate of movas and of Remotion. `smoke.py mode` reads rule G-d of those two gate rows and writes `log/run-mode.json` (section 3.10). The item passes when the file names a mode and the owner has committed its copy.

S03 writes `log/smoke.json`. A failed item stops the benchmark until the launch command or the settings are fixed, and the fix is written here as a dated note. A fix to an item from 10 to 20 goes to the owner first. No agent block starts before items 3, 4 and 21 pass (rubric A9). None starts before item 22 has passed, and no arm other than movas and Remotion is set up before it (rubric A33). In the account mode S03 then runs again under the bench account, with the changes that section 3.10 lists.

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

### 3.4 Setup: installs, binaries, skills and telemetry

Setup happens once per arm, before the arm's templates are hashed, and never in a run. The owner's ruling after the security audit (`docs/bench/audit/summary.md`, 2026-11-22) sets what may run where. Section 4 of each tool's audit lists that tool's pins, variables and steps, and `brief.md` section 4.2 repeats them per arm.

Outside the sandbox, only these three things run. `provision.py` (S25) does each one and logs it to `arms/<arm>.setup.log`:

1. An install from a pinned lockfile with integrity hashes: `npm ci` from a committed `package-lock.json`, or `cargo install --locked` at an exact version. `--ignore-scripts` is passed where the tool's audit says so, which is GiveMotion and Kinetograph. Before the install, S25 checks the lockfile's SHA-256 and the integrity value of each package that the audit names. After it, S25 runs `npm audit signatures` for an npm arm.
2. A download of a binary by the harness itself: the Chrome for Testing `chrome-headless-shell` build, and the prebuilt FFmpeg and Skia archives that fframes builds against. S25 fetches each URL of `binaries.json` once into `tools/_bin/`, records the size and the SHA-256, compares it with the publisher's digest where one exists, and refuses a file whose hash differs from the recorded one. The `ffmpeg` and `ffprobe` of `$BENCH_PATH` are recorded in the same file by path and hash. Each tool's browser and ffmpeg variables point at these files.
3. A fetch of a skills snapshot, below.

Never outside the sandbox: a tool's own `init`, `create-video`, `new`, `skills add`, `skills update`, `install`, `browser ensure`, or any other command of a tool that scaffolds, downloads or installs.

Inside the setup sandbox: the tool's own scaffold command, the making of a lockfile (`npm install --package-lock-only --ignore-scripts`, `cargo generate-lockfile`), the first build, the cache warm-ups, and a browser download for which the harness has no direct URL (Remotion's patched Chrome). A setup session uses the command of 3.1 with `--settings "$BENCH/arms/<arm>/setup-settings.json"`, with `npm_config_offline` and `CARGO_NET_OFFLINE` left out, with `HOME` and `TMPDIR` under `tools/<arm>/setup-home/`, and with `templates/<arm>/empty/` as its working directory. Its model is `claude-haiku-5-5`, and its prompt is the list of setup commands, to run exactly and in order. The analyst takes each command's output from the tool results in the stream, never from the model's account of it. The setup file is the file of 3.3 with three keys changed:

| Key | Setup value |
|---|---|
| `sandbox.filesystem.allowWrite` | `$BENCH/tools/<arm>` and `$BENCH/templates/<arm>` |
| `sandbox.filesystem.allowRead` | The same two folders, `$BENCH/assets`, `$BENCH/tools/_bin`, `$BENCH/skills/<arm>` and the read roots |
| `sandbox.network.allowedDomains` | Loopback, plus the hosts of the arm's `setup.domains` |

The hosts are listed per arm, by name, with no wildcard. The starting lists below are to verify at setup:

| Arm | Hosts in the setup sandbox |
|---|---|
| Remotion | `registry.npmjs.org` for the scaffold and the lockfile. The host of `remotion browser ensure`, which its audit names as `remotion.media`. `github.com` and `codeload.github.com` if `create-video` fetches its template from there |
| HyperFrames | `registry.npmjs.org` for the scaffold, the lockfile and the one warm-up of the npx cache |
| GiveMotion, Kinetograph | `registry.npmjs.org` for the lockfile |
| fframes | `crates.io`, `index.crates.io` and `static.crates.io` for the lockfile and the first build |
| movas | None. `git archive 126b710` and the copy of `vendor/` are local |

Templates (rubric A12). Each template is generated once inside the setup sandbox, installed from its lockfile, given its skills from the snapshot, and then frozen. `empty/` is frozen after the install and the first build of the untouched project, with no render. `ref/` is frozen after `prepare.py warm` has made one no-cache master render and one half-size preview render of the untouched reference cut. S04 writes each manifest and its hash, and nothing writes to a template again. Every run and every scripted render starts from a clone, and the run record holds the hash of its template.

Skills. S25 takes one snapshot per arm at the pinned version: the skills folder of the tool's repository at the pinned commit or tag, fetched as the archive of that commit, or the skills folder inside the pinned package where the tool ships it there. The snapshot lives in `skills/<arm>/<commit>/` with a tree hash. `provision.py skills install` copies it into the template's `.claude/skills/` and refuses any target outside `templates/`. No skill comes from a default branch or from a URL with no version, and no tool's skill installer runs. The files are copied unchanged. Where a skill tells the agent to fetch, install, update or report something, the sandbox makes that fail, and the arm's section of the prompt says not to try.

HyperFrames must never write `~/.claude`, `~/.agents` or another agent's home. Its skill installer is global only, so it never runs, `HYPERFRAMES_SKIP_SKILLS=1` is set, and `init` runs with `--skip-skills`. As a check for every arm, `provision.py home-watch` lists the names and modification times under the owner's `~/.claude`, `~/.agents` and `~/.codex` before and after the arm's setup and stops on any difference.

Telemetry and update checks. Each audit names the variables that turn them off. The arm's JSON lists them under `required_env` with their values, beside the variables that point the tool's browser, ffmpeg, caches and config into the run folder or the tools folder. `prepare.py env-check` (S04) passes only when all of these hold:

- Every required variable is in the launch environment with its required value.
- Every variable whose value is a path points inside the run or render folder, `tools/<arm>/` or `tools/_bin/`.
- `HOME` and `TMPDIR` point inside the run or render folder.
- No forbidden name of the arm's `forbidden_env` is set. A Remotion licence key is one, because Remotion sends telemetry only when a key is set.

S05 and every rendering script run this check, and they store its result and the hash of the environment's names and values in the record. A run or a render without a pass does not count.

Rules for the setup phase:

- A host enters an arm's list only with the command that failed without it, as a line in `arms/<arm>.setup.log`. `arms.md` prints the full list of every arm, so the owner sees it before he commits that file.
- The sandbox's proxy carries HTTP and HTTPS for programs that honour proxy variables. It blocks UDP, QUIC and ICMP, and some Go programs fail TLS under it on macOS [sandboxing]. A download that fails for that reason becomes an entry of `binaries.json`, and S25 fetches it.
- A step by hand, outside any agent session, is listed in `arms.md` as "outside the sandbox" with its command. Known cases: the installs of Tesseract and `srt` under `tools/_scorer/`, the `git archive` out of the movas repository, and the copy of movas's `vendor/`. No step installs with Homebrew or globally (rubric A33).
- When setup ends, S04 hashes the templates. From then on only the run settings of 3.3 apply to that arm, and no registry is reachable.
- Before each block, `provision.py verify` hashes every binary, lockfile, skills tree and template manifest again and stops on a difference. The audits ask for this, because no tool checks its own downloads.
- Rubric A27 records the rules of this section as five departures from a tool's official quick start. The analyst writes each departure of an arm into its JSON under `departures`, with the official step it replaces. He writes each command that the prompt's "Your tool" part names under `prompt_commands`, with the skill line that suggests it. `freeze.py arms` refuses an arm without them, and `arms.md` prints both lists.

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

### 3.8 Not confirmed from the docs

Each point is checked by S03 or S23 before a run counts, or stays marked as an assumption.

- The sandbox under `-p`. The sandboxing page does not mention headless runs. S03 items 10 to 14.
- GPU access under Seatbelt. No page mentions Metal or a GPU. The key name `sandbox.network.allowMachLookup` was read on the sandboxing page, and its entry in the settings reference was not. Section 3.5.
- `allowRead` with an absolute path from `--settings`. The docs show the `denyRead` and `allowRead` pair in project settings with a relative path, and the SDK's `SandboxFilesystemConfig` type lists `allowWrite`, `denyWrite` and `denyRead` only. S03 item 11.
- The full entries of the settings reference. Only its index of keys and scopes was read, so the types and defaults of `sandbox.filesystem.*`, `sandbox.credentials.*` and the two `block...OutsideWorkingDirectories` keys come from the other pages.
- Whether the settings of `--settings` hold in a resumed session. S03 item 8.
- The text of a sandbox denial in a Bash result. S03 item 10 records it.
- `apiKeySource` under a subscription login. `none` follows from the four values that the SDK reference lists, and no page says it outright. Whether the CLI's stream carries every field of the SDK's `init` type is also unconfirmed. S03 items 16 and 17.
- The Keychain entry under `env -i`. S03 item 16.
- The fields of `claude auth status --json`. S03 item 16 records them.
- What a `-p` run does at a usage limit: whether it waits or exits, its exit code, and the form of its `result` line. The errors page describes waiting for interactive sessions only. That is why S05 stops the session itself at the first sign.
- Whether a `-p` stream holds `rate_limit_event` lines, the unit of `resetsAt`, and when `allowed_warning` fires. S03 item 18.
- The length of a usage window and the capacity of the owner's plan. No page read gives either. The 5 idle hours and the 40 units of section 3.7 are assumptions.
- `total_cost_usd` on a subscription login. S03 item 18 records it, and no script uses it.
- A run-local `HOME`. No page says whether the CLI finds its Keychain entry when `HOME` is not the owner's home, or whether `~` in a settings file follows `HOME`. The settings use absolute paths for that reason. If the login fails under the run's `HOME`, the harness stops and asks the owner. S03 item 19.
- `TMPDIR`. The sandboxing page says the sandbox gives commands a per-user temp folder as `$TMPDIR`. Whether a `TMPDIR` from the launch environment survives is not stated. S03 item 19.
- `srt`. Everything about it in section 3.9 is from memory of its README and is to verify at setup. S03 item 20 and the `srt` leg of the GPU gate.
- The CLI's auto-update switch. `DISABLE_AUTOUPDATER=1` is from memory of the settings page. S03 item 21.
- Where a session reports its effort, and whether the session file holds entries of a helper model. S03 item 3.
- The account mode of section 3.10, none of it tested: whether a process of a second user account reaches Metal from its own login session; whether the CLI's Keychain login works there; which runtimes of `$BENCH_PATH` another account can read; the default permissions of the owner's home folder; whether `/usr/bin/trash` works on a folder under `/Users/Shared/`; and which files each tool writes outside `HOME`. S03 and the one-leg gate check the first three before a run counts.
- An install of Tesseract 5.5.4 and of `srt` under `tools/_scorer/`, and `UV_CACHE_DIR` for the scripts' environment (rubric A33).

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

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
