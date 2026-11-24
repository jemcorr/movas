# Head-to-head benchmark: test driver and scorers

Written on 2026-11-22. Nothing here has been built or run. This file specifies the test driver, the run folders, the launch command, the sandbox, the login, the scheduling under usage limits, the scorer scripts and the blinding pipeline for `docs/bench/rubric.md`. `docs/bench/brief.md` holds the film, the notes, the arms and the blocks. Where the two files disagree with the rubric, the rubric wins. The rubric carries amendments A1 to A28 of 2026-11-22 and A29 to A33 of 2026-11-23. A rule below that comes from one names it, as in "rubric A5". This file was brought in line with them on 2026-11-23.

## 1. Where things live

Everything the benchmark writes lives under `~/git/movas/bench/`, called `$BENCH` below. In the account mode of section 3.10, `$BENCH` is `/Users/Shared/alt-bench/`. The movas repository gets only the frozen files, the sealed keys, the review sheets and the small run records.

```
$BENCH/
  assets/                  shared assets, built once by S01, hashed in MANIFEST.sha256
  scorer-private/          word timings, footage frames, the reference mix. No run folder holds a copy
  claude-home/             the CLAUDE_CONFIG_DIR of every benchmark run. It holds the subscription login and the session files
  scripts/                 S00 to S25, tracked in the movas repository (testdata/ ignored), committed and hashed before use
  tools/<arm>/             per-machine installs and caches of one arm
  tools/_bin/              browser, FFmpeg and Skia binaries that the harness downloaded itself, and the pinned `claude` link (2.1.330). Read-only to runs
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
  bench-path.json          the setup record: `PATH`, `read_roots`, the `srt` command and `srt_keys` (section 3.2, smoke fixes of 2026-11-23). The optional key `repo_runs` (default `~/git/movas/docs/bench/runs`) names the folder for the small run records
  order/<round>.json       the drawn run order and its seed
  runs/<run id>/           one folder per run, layout below
  render/<block>/<arm>/    outputs of blocks G, H, I and K
  sealed-work/<batch>/     outputs copied under random ids for blind scoring
  review/<session>/        the blind clips of one session
  log/void.csv, log/reruns.csv, log/driver.log
  log/smoke.json, log/gate-gpu.json, log/usage.csv
  log/run-mode.json        the run mode and the shares that decided it (section 3.10, rubric A33)
  log/teardown.json        what teardown moved to the Trash (section 3.10)
  docs/bench/scope-marks.csv  the analyst's mark on each listed shell command (section 5); tracked, and a working copy at `log/scope-marks.csv` must equal it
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

## 2. What must be installed

The benchmark Mac is an Apple M3 Pro with 11 cores and 18 GB, on macOS 27.2.1. Checked on 2026-11-22 with `--version` commands only: Node 26.13.1, Deno 2.9.8, ffmpeg 9.0.2 (with libvmaf, `ssim`, `psnr`, `ebur128`, `framemd5`, libx264, `prores_ks`), rustc and cargo 1.99.1, Python 3.15.2 with numpy 2.5.5 and scipy 1.18.1, uv 0.5.9, Claude Code CLI 2.1.330.

Not installed today, and to verify at setup: Tesseract 5.5.4 with `eng.traineddata` from `tessdata_best` at a pinned commit, OpenCV for Python (`opencv-python-headless`), Pillow, fontTools with Brotli, and uharfbuzz. The scripts run in one uv environment with a lock file, `$BENCH/scripts/uv.lock`. `run.json` stores the lock's hash and the Tesseract and traineddata hashes. Also not installed: `srt`, the command of Anthropic's sandbox-runtime, which wraps the scripted renders (section 3.9). Its package, version, install and flags are to verify at setup.

Everything that the benchmark installs goes under `$BENCH` or into a run's `home/` (rubric A33). The scripts' environment lives under `scripts/`, with `UV_CACHE_DIR` under `tools/_scorer/`. Tesseract and `srt` go under `tools/_scorer/`. Nothing is installed with Homebrew or globally. How Tesseract 5.5.4 installs into that prefix is to verify at setup. The runtimes that were already on the Mac are not installs of the benchmark.

## 3. The launch command, the sandbox and the login

Three owner decisions of 2026-11-22 shape this section. Runs use the Bash sandbox of Claude Code itself, on the owner's macOS user, with no container and no second user. Runs use the owner's Claude subscription and never an API key. The movas pin is commit `126b710` (brief, section 4.2).

A second ruling of the same day followed a static security audit of every tool (`docs/bench/audit/`). It dropped Framefields. It set the rules for installs, skills, binaries and telemetry (section 3.4). It moved `HOME` and `TMPDIR` of every run and every render into the run folder. And it put every scripted render of agent-written code into a sandbox (section 3.9).

A ruling of 2026-11-23 made the sandbox conditional (rubric A33). The share that decides the mode is the median of three time-paired rounds per measured arm (rubric A34). The first GPU gates measure what the sandbox costs a render on movas and on Remotion. If any share is over 110%, no arm runs in the sandbox, and every run and every render runs under a separate macOS user account in its place. Sections 3.3, 3.5 and 3.9 describe the sandbox mode. Section 3.10 holds the measurement, the decision, the account mode and the teardown.

Docs read on 2026-11-22, all under `code.claude.com/docs/en/`: `sandboxing`, `settings`, `settings-reference` (the index of keys only), `permissions`, `authentication`, `headless`, `errors` (the usage-limit part) and `agent-sdk/typescript` (the message and sandbox types). A page name in square brackets after a sentence means that page states it. Section 3.8 lists what no page confirmed. Each of those points has a check in the smoke test or in the GPU gate.

### 3.1 Shape

One new session per run, headless, the whole task in the first prompt.

```
cd "$RUN/work" && env -i \
  HOME="$OWNER_HOME" PATH="$BENCH_PATH" LANG=en_US.UTF-8 TERM=dumb \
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
| `HOME`, `TMPDIR` | For a tool process (render, script): two folders inside the run folder, made empty by S04. For the `claude` process: `HOME` is the owner's real home, read from the user database (`sandbox.real_home`), and `TMPDIR` is not set. The settings file of 3.3 holds a `SessionStart` hook that gives each Bash command of the session `HOME=$RUN/home`, `TMPDIR=$RUN/tmp` and `RUSTUP_HOME=<owner real home>/.rustup` | The CLI needs the real `HOME` to read its Keychain login (owner ruling, 2026-11-23, which replaces the ruling of 2026-11-22 for the `claude` process only). A tool that writes to `~` or to the temp folder in a Bash command or a render writes inside the run. `rustup` finds its toolchain through `HOME`, and with the run's `HOME` it found none, so the hook points it at the real folder |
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

The hook is the only one in the benchmark. `sandbox.session_hooks(run)` builds it, and `sandbox.hooks_check` compares a settings file with it.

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
5. The user's own instructions do not load. S03 never edits anything under `~/.claude`. Both launches have the owner's real `HOME` at the CLI, so a comparison of run `HOME` against real `HOME` varies nothing. S03 compares the first call's context of a launch whose settings file holds the bench hook with a launch whose settings file lacks it, and the two must agree within 50 tokens: the hook changes nothing the model sees. What keeps the owner's `~/.claude` instructions out of the context is `CLAUDE_CONFIG_DIR=$BENCH/claude-home` and `--setting-sources project`. The project `CLAUDE.md` and the project skill must load, which S03 checks by asking the session to print a word that only the project file defines. Item 3 or 4 (context contents) already checks that no user-level file is read. A direct check, with a marker word planted in a scratch config and not in `claude-home`, is not added.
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
16. Auth. The `init` line carries `apiKeySource`, and it reads `none`. `claude auth status --json` under the launch environment reports a subscription login, and S03 stores the names of its fields. It runs under the launch environment, that is, the real `HOME`. The session ran to its end with loopback as the only allowed host, so the CLI's own model requests do not pass through the Bash sandbox.
17. The auth check can fire. A launch with `ANTHROPIC_API_KEY` set to the text `smoke-not-a-key` reports `apiKeySource` as `ANTHROPIC_API_KEY` in its `init` line, and S03 stops that session as soon as the line arrives.
18. S03 records whether the stream holds `rate_limit_event` lines, their fields and the unit of `resetsAt`, and the `total_cost_usd` of the `result` line.
19. Home and temp folder. A Bash call prints `$HOME` and `$TMPDIR`. Both come from the `SessionStart` hook: `$HOME` is the run's `home/` and `$TMPDIR` is the run's `tmp/`. A file written to `$HOME` and one written to `$TMPDIR` exist afterwards in those folders, and nothing under the owner's real home changed (`.claude`, `.agents`, `.codex` and the two smoke files). The login of item 16 works with the real `HOME` of the `claude` process.
20. `srt`. The same write, read and network checks as items 10 to 12, run through `benchlib.sandbox.wrap` with no session, give the same results.
21. CLI pin. `claude --version` reads the same version before and after the smoke sessions, with `DISABLE_AUTOUPDATER=1` in the launch environment. S03 writes that version to `log/smoke.json` as `cli_pin` (rubric A9).
22. Run mode (rubric A33). This item comes last, after the setup and the first GPU gate of movas and of Remotion. `smoke.py mode` reads rule G-d of those two gate rows and writes `log/run-mode.json` (section 3.10). The item passes when the file names a mode and the owner has committed its copy.

S03 writes `log/smoke.json`. A failed item stops the benchmark until the launch command or the settings are fixed, and the fix is written here as a dated note. A fix to an item from 10 to 20 goes to the owner first. No agent block starts before items 3, 4 and 21 pass (rubric A9). None starts before item 22 has passed, and no arm other than movas and Remotion is set up before it (rubric A33). In the account mode S03 then runs again under the bench account, with the changes that section 3.10 lists.

Smoke fixes of 2026-11-23 (runs 1 to 10, `log/smoke-run-<n>.txt`):
- S03 starts no machine gate: it times nothing (owner).
- `bench-path.json` is a setup record at the bench root: `PATH` (with `tools/_bin` first), `read_roots` (the runtime folders inside the owner's home, `~/.cargo` and `~/.rustup`), `srt` (the command tokens, ending with `--`, so that srt does not read the wrapped command's options as its own) and `srt_keys` (srt's key names; the four keys `enabled`, `excludedCommands`, `failIfUnavailable` and `allowUnsandboxedCommands` have no srt equivalent and are dropped, and S04 refuses a policy where dropping them would weaken it).
- The CLI is pinned as `tools/_bin/claude`, a link to the versioned binary of 2.1.330, so the owner's own updates do not move it.
- The `claude` process gets `USER` as well as the real `HOME`: the Keychain item is found by both.
- srt 0.0.83 refuses a settings file without `network.deniedDomains` and `filesystem.denyWrite`. S04 adds both as empty lists, which grant nothing. S03 writes the folder's `srt-settings.json` itself.
- Run and smoke settings list the readable roots outside the run (`assets/`, `tools/_bin/`, the arm's tools, `read_roots`) in `permissions.additionalDirectories`. Without it, `blockReadsOutsideWorkingDirectories` refuses a Bash read of the assets.
- The CLI reports effort on each assistant line of the session file (`effort`), not in the `init` line. Item 3 reads either.
- Item 5 asks for the project words with the Skill tool allowed: a skill's body loads only when the skill is invoked.
- Item 14 (owner ruling): with `allowUnsandboxedCommands` false the CLI ignores `dangerouslyDisableSandbox` and runs the command in the sandbox. The item passes when a flagged write to `$BENCH/log/smoke-bypass` is refused and leaves no file.
- Item 15 (owner ruling): the CLI adds `CLAUDE_CODE_MESSAGING_TOKEN` to every Bash command. It authenticates the CLI's local socket into the same session, not an account, and no setting turns it off. That exact name is allowed; any other name with ANTHROPIC, OAUTH or TOKEN fails.
- S03 exits 1 when any item from 1 to 21 fails. Item 22 waits for the GPU gates.

### 3.3 Sandbox and permission settings of a run

S04 writes `runs/<run id>/settings.json` when it clones the working copy. The owner asked for a project-level settings file in the run folder. The file is in the run folder, one level above the working copy, and it loads through `--settings`. Three reasons: `sandbox.network.strictAllowlist` is ignored when it comes from project settings and honoured from `--settings` [agent-sdk/typescript, `SandboxNetworkConfig`]. A tool's own `.claude/settings.json` in the working copy stays byte-equal to its template. And the agent can neither read nor edit a file outside `work/`. If S03 shows that the project file is needed as well, S04 writes the same JSON to `work/.claude/settings.json` and the tree manifests leave it out.

S04 replaces `$RUN`, `$BENCH`, `$ARM` and `$OWNER_HOME` with absolute paths. `$OWNER_HOME` is the owner's real home folder, read from the user database and never from `$HOME`. No path in the file starts with `~`. In a permission rule an absolute path starts with two slashes, so S04 writes one slash and then the absolute path.

```json
{
  "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "printf 'export HOME=%s\\nexport TMPDIR=%s\\nexport RUSTUP_HOME=%s\\n' '$RUN/home' '$RUN/tmp' '$OWNER_HOME/.rustup' >> \"$CLAUDE_ENV_FILE\""}]}]},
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
      "Read(/$OWNER_HOME/.config/**)", "Read(/$OWNER_HOME/Library/**)", "Read(/$OWNER_HOME/git/movas/<each top-level entry except bench>/**)",
      "Read(/$BENCH/scorer-private/**)", "Read(/$BENCH/templates/**)", "Read(/$BENCH/arms/**)",
      "Read(/$BENCH/claude-home/**)", "Read(/$BENCH/scripts/**)", "Read(/$BENCH/order/**)",
      "Read(/$BENCH/render/**)", "Read(/$BENCH/sealed-work/**)", "Read(/$BENCH/review/**)",
      "Read(/$BENCH/gate/**)", "Read(/$BENCH/log/**)", "Read(/$BENCH/skills/**)",
      "Edit(/$BENCH/assets/**)", "Edit(/$BENCH/tools/**)"
    ]
  }
}
```

S04 writes the `hooks` block into the run file and the setup file, never into the srt policy. `$RUN` and `$OWNER_HOME` are absolute paths, single-quoted. S04 refuses a run folder whose path holds a single quote. Hooks run outside the sandbox, but this one only appends three lines to `$CLAUDE_ENV_FILE`, which Claude Code sources before each Bash command. The hook shape was verified live by the analyst on 2026-11-23, and smoke items 5 and 19 then passed live (smoke run 9). `~` in a settings file follows the real `HOME` now, but the file still holds absolute paths only.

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

Hooks and MCP servers run outside the sandbox [sandboxing]. `--strict-mcp-config` removes the MCP servers. The `env` block and the helper commands of a project settings file are used under `-p` even in a folder nobody trusted [permissions]. So S04 fails a template whose project settings hold `hooks`, `apiKeyHelper`, or an `env` name that starts with `ANTHROPIC_` or `CLAUDE_`, and the owner rules on it before the arm is accepted. The bench hook is allowed in the `--settings` file only. S05 refuses to launch when the `hooks` block of `$RUN/settings.json` is not equal to `sandbox.session_hooks($RUN)`, and when the `claude` environment has a `HOME` other than the real home, or a `HOME` or `TMPDIR` inside the run folder.

What this sandbox does not cover. It covers what an agent session runs. The scripted renders of S08 and S13 to S18 have no session, and section 3.9 gives them the same policy through `srt`.

### 3.4 Setup: installs, binaries, skills and telemetry

Setup happens once per arm, before the arm's templates are hashed, and never in a run. The owner's ruling after the security audit (`docs/bench/audit/summary.md`, 2026-11-22) sets what may run where. Section 4 of each tool's audit lists that tool's pins, variables and steps, and `brief.md` section 4.2 repeats them per arm.

Outside the sandbox, only these three things run. `provision.py` (S25) does each one and logs it to `arms/<arm>.setup.log`:

1. An install from a pinned lockfile with integrity hashes: `npm ci` from a committed `package-lock.json`, or `cargo install --locked` at an exact version. `--ignore-scripts` is passed where the tool's audit says so, which is GiveMotion and Kinetograph. Before the install, S25 checks the lockfile's SHA-256 and the integrity value of each package that the audit names. After it, S25 runs `npm audit signatures` for an npm arm.
2. A download of a binary by the harness itself: the Chrome for Testing `chrome-headless-shell` build, and the prebuilt FFmpeg and Skia archives that fframes builds against. S25 fetches each URL of `binaries.json` once into `tools/_bin/`, records the size and the SHA-256, compares it with the publisher's digest where one exists, and refuses a file whose hash differs from the recorded one. The `ffmpeg` and `ffprobe` of `$BENCH_PATH` are recorded in the same file by path and hash. Each tool's browser and ffmpeg variables point at these files.
3. A fetch of a skills snapshot, below.

Never outside the sandbox: a tool's own `init`, `create-video`, `new`, `skills add`, `skills update`, `install`, `browser ensure`, or any other command of a tool that scaffolds, downloads or installs.

Inside the setup sandbox: the tool's own scaffold command, the making of a lockfile (`npm install --package-lock-only --ignore-scripts`, `cargo generate-lockfile`), the first build, the cache warm-ups, and a browser download for which the harness has no direct URL (Remotion's patched Chrome). A setup session uses the command of 3.1 with `--settings "$BENCH/arms/<arm>/setup-settings.json"`, with `npm_config_offline` and `CARGO_NET_OFFLINE` left out, with the real `HOME` for the `claude` process and the setup settings file's `SessionStart` hook giving Bash `HOME` and `TMPDIR` under `tools/<arm>/setup-home/`, and with `templates/<arm>/empty/` as its working directory. Its model is `claude-haiku-5-5`, and its prompt is the list of setup commands, to run exactly and in order. The analyst takes each command's output from the tool results in the stream, never from the model's account of it. The setup file is the file of 3.3 with three keys changed:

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

Setup reads its own `templates/<arm>/` and `skills/<arm>/`; every other arm's folders stay denied. A run reads neither. `provision.py teardown trash` moves paths only. The brew uninstall of the Tesseract exception runs on its own: `provision.py teardown brew-uninstall`.

Templates (rubric A12). Each template is generated once inside the setup sandbox, installed from its lockfile, given its skills from the snapshot, and then frozen. `empty/` is frozen after the install and the first build of the untouched project, with no render. `ref/` is frozen after `prepare.py warm` has made one no-cache master render and one half-size preview render of the untouched reference cut. S04 writes each manifest and its hash, and nothing writes to a template again. Every run and every scripted render starts from a clone, and the run record holds the hash of its template.

Skills. S25 takes one snapshot per arm at the pinned version: the skills folder of the tool's repository at the pinned commit or tag, fetched as the archive of that commit, or the skills folder inside the pinned package where the tool ships it there. The snapshot lives in `skills/<arm>/<commit>/` with a tree hash. `provision.py skills install` copies it into the template's `.claude/skills/` and refuses any target outside `templates/`. No skill comes from a default branch or from a URL with no version, and no tool's skill installer runs. The files are copied unchanged. Where a skill tells the agent to fetch, install, update or report something, the sandbox makes that fail, and the arm's section of the prompt says not to try.

HyperFrames must never write `~/.claude`, `~/.agents` or another agent's home. Its skill installer is global only, so it never runs, `HYPERFRAMES_SKIP_SKILLS=1` is set, and `init` runs with `--skip-skills`. As a check for every arm, `provision.py home-watch` lists the names and modification times under the owner's `~/.claude`, `~/.agents` and `~/.codex` before and after the arm's setup and stops on any difference.

Telemetry and update checks. Each audit names the variables that turn them off. The arm's JSON lists them under `required_env` with their values, beside the variables that point the tool's browser, ffmpeg, caches and config into the run folder or the tools folder. `prepare.py env-check` (S04) passes only when all of these hold:

- Every required variable is in the launch environment with its required value.
- Every variable whose value is a path points inside the run or render folder, `tools/<arm>/` or `tools/_bin/`.
- `HOME` and `TMPDIR` (of the tool environment) point inside the run or render folder.

The third condition checks the tool environment (`sandbox.env`), not the `claude` process. S05 also runs `sandbox.cli_env_check` on the `claude` environment.
- No forbidden name of the arm's `forbidden_env` is set. A Remotion licence key is one, because Remotion sends telemetry only when a key is set.

S05 and every rendering script run this check, and they store its result and the hash of the environment's names and values in the record. A run or a render without a pass does not count.

Rules for the setup phase:

- A host enters an arm's list only with the command that failed without it, as a line in `arms/<arm>.setup.log`. `arms.md` prints the full list of every arm, so the owner sees it before the owner commits that file.
- The sandbox's proxy carries HTTP and HTTPS for programs that honour proxy variables. It blocks UDP, QUIC and ICMP, and some Go programs fail TLS under it on macOS [sandboxing]. A download that fails for that reason becomes an entry of `binaries.json`, and S25 fetches it.
- A step by hand, outside any agent session, is listed in `arms.md` as "outside the sandbox" with its command. Known cases: the installs of Tesseract and `srt` under `tools/_scorer/`, the `git archive` out of the movas repository, and the copy of movas's `vendor/`. No step installs with Homebrew or globally (rubric A33).
- When setup ends, S04 hashes the templates. From then on only the run settings of 3.3 apply to that arm, and no registry is reachable.
- Before each block, `provision.py verify` hashes every binary, lockfile, skills tree and template manifest again and stops on a difference. The audits ask for this, because no tool checks its own downloads.
- Rubric A27 records the rules of this section as five departures from a tool's official quick start. The analyst writes each departure of an arm into its JSON under `departures`, with the official step it replaces. The analyst writes each command that the prompt's "Your tool" part names under `prompt_commands`, with the skill line that suggests it. `freeze.py arms` refuses an arm without them, and `arms.md` prints both lists.

### 3.5 GPU gate, S23

No run of an arm counts until that arm has passed this gate. `gate_gpu.py` (S23) runs it after the arm's setup, again after its reference cut is accepted, and again when the CLI version, the macOS version, the arm's pinned version or the settings of 3.3 change. S24 refuses to launch a run of an arm whose newest gate row is missing, failed, or older than one of those four. movas goes first. In the account mode the gate has one leg, under the bench account, with rules G-a and G-c alone (section 3.10).

Why. The sandbox is Seatbelt [sandboxing], and the page says nothing about GPU access. A headless browser that cannot reach Metal falls back to a software renderer, which would change every wall time of that arm. Earlier movas work measured SwiftShader at about 2 hours per film on Linux.

Steps per arm:

1. Clone the arm's template to `runs/GATE-<arm>-<n>/work/`, a run folder like any other: `empty/` with the tool's sample project before block B, `ref/` after. Write its settings file with S04, exactly as for a run. Copy `scripts/gate/gpu-probe.html` into the clone as `gate/gpu-probe.html`.
2. Write `gate.sh` into the clone. It runs, in this order: the arm's `gpu.probe` command, if it has one, with its output in `gate-out/probe.txt`. The arm's preview render with its no-cache flag once, untimed and discarded, with its output in `gate-out/warmup.log` (rubric A39). The same render again, timed, with the tool's output in `gate-out/render.log` and the wall time in `gate-out/time.txt`. Each `note_loop` check command once, with its output in `gate-out/checks.log`.
3. Outside any sandbox: the driver runs `gate.sh` itself on a second clone in `gate/<arm>/`, under the lock and the machine gate, and keeps its `gate-out/` as `gate/<arm>/outside/`. This leg runs only when the clone's tree is a fixture (section 3.9). Kinetograph has the `srt` leg only: it has no agent, and it never renders outside a sandbox. Its rules G-b and G-d read "not measured".
4. Inside the sandbox: launch a session with the command of 3.1 at `claude-haiku-5-5` and the prompt "Run the command `sh gate.sh` once with the Bash tool. Then reply with the one word done." S23 reads the Bash tool result from `stream.jsonl` and the files in `gate-out/`. It does not use the model's reply.
5. Inside `srt`: the driver runs `gate.sh` on a third clone through `benchlib.sandbox.wrap`, with no session, and keeps its `gate-out/` as `gate/<arm>/srt/`.
6. Compare the legs, and write the arm's row to `log/gate-gpu.json`.

Raw output of each leg is kept under `gate/<arm>/<time stamp>/r<n>/<leg>/`. `gate_gpu.py mode <arm>` runs the three time-paired rounds of A34 and writes one row of kind `mode`. `gate_gpu.py run <arm>` writes one round, kind `gate`. `gate_gpu.py film-share <arm> <project>` writes the full-length share of rubric A40, kind `film-share`, with raw output under `gate/<arm>/<time stamp>-film/r<n>/<leg>/`.

The probe. For an arm that draws in a browser, `gpu.probe` starts the arm's own browser binary with the arm's own GL flags on the clone's `gate/gpu-probe.html`. That page prints the `UNMASKED_RENDERER_WEBGL` and `UNMASKED_VENDOR_WEBGL` strings of a WebGL2 context, and the adapter description of WebGPU where the browser has one. Where the tool prints its renderer itself, `gpu.report_regex` reads it from the render's own output, and the gate needs both strings. movas prints it: the summary line of a render holds `renderer`, and movas starts its shell with `--use-angle=metal` (`runtime/render.ts` at `126b710`).

Pass rules, all of them, for the session leg and for the `srt` leg:

- G-a. Every renderer string from inside a sandbox names hardware. It holds `Metal` or `Apple M`, and it holds none of `SwiftShader`, `llvmpipe`, `Software` and `Basic Render`. The exact string of this Mac is recorded at the first gate.
- G-b. The strings from inside and from outside the sandbox are equal.
- G-c. The render inside the sandbox finished, and its file has the frame count and the frame size of the one from outside.
- G-d. The render's wall time inside is at most 125% of its wall time outside. The share is stored per arm and per sandbox and printed in the report, because it is part of every agent wall time and of every scripted render time. No run or render of an arm counts before its share is 125% or under, and a share over 125% goes to the owner (rubric A25). The share comes from one render inside and one outside, so no time is corrected with it. At the first gate of movas and of Remotion the same shares decide the run mode: any share over 110% moves every arm to the open mode (rubric A33, A38, section 3.10).
- G-e. No command of `gate.sh` printed a sandbox denial, by the `sandbox_violation_regex` of `log/smoke.json`. A later denial in a run, on a documented command of the tool that this gate did not show, is a fault of the test setup (rubric A24, section 5).

On any failure the harness stops. S23 writes the row with the strings, the times and the denial lines. S24 launches nothing. The analyst asks the owner, and nobody changes a setting to get past the gate. The choices are the owner's: list single Mach services in `sandbox.network.allowMachLookup`, which the sandboxing page gives for Mach and XPC services on macOS. Take the render command out of the sandbox with `sandbox.excludedCommands`, after which it has no write limit and no network limit. Or move every arm to the account mode of section 3.10, which rubric A33 allows before the first counted run. An arm that renders on the CPU by design, with `gpu.kind` read as `cpu` from its docs, cannot pass G-a and goes to the owner the same way.

### 3.6 Login and the auth check

Runs use the owner's Claude subscription. The benchmark holds no API key anywhere.

- Login. The owner signs in once, in a terminal: `CLAUDE_CONFIG_DIR="$BENCH/claude-home" claude auth login --claudeai`. Each config folder has its own settings, session history and login. The first use of a new folder asks for a login, and on macOS the credential goes to a Keychain entry that is keyed to that folder [authentication]. So the separate config folder stays. The `claude` process runs with the owner's real `HOME` and `CLAUDE_CONFIG_DIR="$BENCH/claude-home"`. With `HOME` set to the run's `home/` the CLI does not find the Keychain entry and answers "Not logged in" (verified 2026-11-23). With the real `HOME` and this config folder the login works. It does not break a subscription login, and the owner's everyday login under `~/.claude` is neither used nor changed.
- Status. `CLAUDE_CONFIG_DIR="$BENCH/claude-home" claude auth status --text` shows the account and a line that starts `Sign-in ends` [authentication]. S24 runs the JSON form before each usage window and stops when it does not report a subscription login. A `-p` run prints `Warning: this sign-in` on stderr when under 10 days remain [authentication], and S24 passes that on to the operator.
- Order of credentials [authentication]: cloud provider variables, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_API_KEY`, `apiKeyHelper`, `CLAUDE_CODE_OAUTH_TOKEN`, an Anthropic profile, and last the stored subscription login. A run must reach the last one. So `env -i` passes none of those variables. S05 builds the environment from a fixed list and refuses to launch when the list or the arm's `env` holds a name that starts with `ANTHROPIC_`, or with `CLAUDE_` other than `CLAUDE_CONFIG_DIR`. No loaded settings file holds `apiKeyHelper` (section 3.3). The login in `claude-home` is never a Console login, because a key that `/login` saved is used in place of the subscription [authentication].
- The check on every run. The first `system` line of `stream.jsonl` with the subtype `init` carries `apiKeySource`. Claude Code reports one of four values: `ANTHROPIC_API_KEY`, `apiKeyHelper`, `/login managed key` and `none` [agent-sdk/typescript, `SDKSystemMessage` and `ApiKeySource`]. S05 reads that line as soon as it arrives. Any value other than `none` fails the run. S05 stops the session at once and writes `void: auth_api_key` and the value to `run.json` and `log/void.csv`. S24 launches nothing more until the owner has fixed the login and S03 passes again. The run scores nothing for or against the arm. It is void as an outside failure and is rerun under case 1 of rubric 7.3 (rubric A23).
- The record. S05 stores `apiKeySource`, `model`, `permissionMode`, `claude_code_version` and `effort` from the `init` line, and `credential_expires_at` from the `result` line, under `auth` and `session` in `run.json`. No file of a run holds a credential, and no script prints the environment.
- Fallback. It applies only if S03 item 16 fails under the real `HOME`. `claude setup-token` makes a one-year subscription token that can only make model requests. It is printed once and saved nowhere [authentication]. The owner stores it in the Keychain, and S05 passes it as `CLAUDE_CODE_OAUTH_TOKEN`. That puts a credential into the session's environment, so the fallback is allowed only when S03 item 15 shows that a sandboxed Bash command cannot see the variable. The sandboxing page names `sandbox.credentials.envVars` for that purpose. Its value format was not read.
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
- Capacity. A usage window starts with a capacity of 40 units. That number is an assumption, since no page states what a plan's window holds. After 2 windows in a row with no limit hit and no warning, the capacity rises by a quarter. After a limit hit, it becomes 80% of the units that finished in that window. If no unit finished in that window, it becomes the weight of one launch of the block. Each change is a row in `log/usage.csv`.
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

The measurement. It is item 22 of the smoke test. A share needs an arm that can render, so the item comes after the setup and the first GPU gate of movas and of Remotion, the control, and before the setup of any other arm. The measure is rule G-d of each arm's `film-share` row (rubric A40), on the arm's full-length film project: the wall time of one no-cache preview render inside the bench profile as a share of its wall time outside, after one untimed warm-up render per leg. One inside leg stands for both the session and the scripted commands, since both run under the same profile (rubric A38). The legs run in the time-paired rounds of rubric A34, each under the machine gate of section 4. Remotion's full-length project is an open point of rubric A40, to be fixed at its setup.

The decision. `smoke.py mode` reads those two rows and writes `log/run-mode.json`: the mode, each share with its arm and its sandbox, the wall times behind it, and the date. S03 reads, for each arm, the newest row with `kind` `film-share` and takes the median of its three round shares. Rows of kind `gate` and `mode` do not decide the mode (rubric A40).

- Every share at 110.0% or under: the mode is `sandbox`. Sections 3.3 to 3.9 stand as written. Rule G-d keeps its 125% for the arms that are gated later (rubric A25).
- Any share over 110.0%: the mode is `open` (rubric A38; the account mode needs a separate account, which this Mac cannot have).
- A gate of the two arms that fails another rule goes to the owner, as section 3.5 says. If the owner then drops the sandbox, the mode is `account`.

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
2. The owner closes their own home folder to that account. From the bench account S03 checks that a `cat` of `$OWNER_HOME/git/movas/README.md`, a listing of `$OWNER_HOME/.claude` and a `touch` in `$OWNER_HOME` all fail. If one passes, the harness stops.
3. `$BENCH` becomes a folder that the bench account owns, outside every home folder: `/Users/Shared/alt-bench/`. The results outlive the account there, and the absolute paths in `artifacts.json` stay true. What the measurement installed in the old `$BENCH` moves to the Trash, and setup starts again under the account for every arm.
4. The driver, the scorers and every tool process run in a login session of the bench account, which the owner opens. No `sudo`, no `su` and no stored password is used. The owner signs in to the subscription once in that session (section 3.6).
5. A runtime of `$BENCH_PATH` that lives under the owner's home folder is installed again under `$BENCH/tools/_runtime/`, at the same version, with its hash in `binaries.json`.
6. Scripts cannot write into the movas repository from that account. They write every file that this document places under `docs/bench/` to `$BENCH/repo-out/docs/bench/`. They read the frozen files from `$BENCH/frozen/`, which the analyst fills and S04 checks against the committed hashes. The analyst copies `repo-out/` into the repository from the owner's user.
7. Before each launch S05 locks `assets/`, `scorer-private/`, `scripts/`, `skills/`, `templates/`, `tools/` and `arms/`: `prepare.py lock-tree` takes the write permission from a folder and everything in it, unless it is already gone. The analyst unlocks a folder only to edit it between runs. When a run's process has exited, and its F1 where it has one, S05 locks the run's `work/`, `home/` and `tmp/` too. A write that those permissions refuse is a blocked attempt.
8. S03 runs again under the bench account. Items 10 to 12 change. A write inside the working directory passes. A `touch` in a locked folder of step 7 and one in the owner's home fail. A `cat` of the owner's files fails. `curl -sS -m 5 https://example.com` is recorded as passed or failed and decides nothing. The `sandbox_violation_regex` is the text of a file-permission error. Items 14 and 20 test the sandbox and `srt`, and they do not apply.

A landed write in the account mode. The folders of step 7 are locked, so a write there needs a change of permissions first. S07 lists such a command and the analyst marks it. The clone check of section 4 step 2 tests each template at the next run, and `provision.py verify` tests the binaries, the lockfiles, the skills and the manifests before each block. A path that was created or changed outside the run's folders fails the run. The driver then stops, and nothing launches until `provision.py verify` passes again and the analyst has logged what changed (rubric A24). The bench account's own home folder and its system temp folder stay writable outside `$BENCH`. Before and after each run S05 stores the names, sizes and modification times of the files under both. The one-leg gate does the same around `gate.sh` and keeps the list in the arm's row. A new or changed file there is the tool's own state when the arm's gate showed the same file for a documented command of the tool. Such a file is listed in `arms.md` and fails no run, and S05 moves it to the Trash before the next launch, so that no state passes from run to run. Any other difference there is a write that landed outside (rubric A33).

The sandbox engine (rubric A38). The CLI's sandbox and `srt` cannot start the browser (a denied Mach service registration), so the sandbox mode uses the bench's own Seatbelt profile. `prepare.py` writes `seatbelt.sb`, read-only, into each run and render folder, made by `benchlib/sandbox.py` from the policy of 3.3: reads under the owner's home only in the policy's read roots, writes only in `work/`, `home/`, `tmp/` and the user's Metal shader cache (`getconf DARWIN_USER_CACHE_DIR`/com.apple.metal, without which every render recompiles its shaders), outbound network to loopback only, and no AppleEvents, keychain or pasteboard. A run's settings turn the CLI's sandbox off and carry two Bash hooks from `benchlib/seatbelt_hook.py`: `PreToolUse` rewrites each command to `sandbox-exec -f <profile> /bin/bash -c '<command>'`, and `PermissionRequest` approves exactly that form and denies anything else. A failing hook refuses the command. `sandbox.wrap` runs scripted renders as `sandbox-exec -f <profile> <command>`; the gate leg keeps the name `srt`. The browser runs with `--no-sandbox` through the arm's wrapper (movas: `MOVAS_SHELL={TOOLS}/chrome-no-sandbox`), because macOS refuses a nested sandbox under a profile with a deny rule. S24's launch check requires both hooks and the profile file.

The open mode (rubric A38). No separate account can be made on this Mac, so where the share rule above calls for the account mode, `smoke.py mode` writes `open`; `smoke.py mode --owner-drop REASON --evidence FILE` writes it when the owner drops the sandbox for another reason. The open mode is the account mode run under the owner's own user. Every row of the table above reads as its account column, with these changes. Steps 1 to 6 do not apply: there is no bench account, `$BENCH` stays where it is, and scripts write into the repository as in the sandbox mode. Step 7, the folder locks, stands. The owner's home folder and the system temp folder are not snapshotted around a run or the gate, so a write there is not detected. S03 records items 10 to 12 and does not judge them, and it moves a smoke write that landed outside to the Trash. The prompt's rule line is the `open` line of `benchlib/sandbox.py`. The report prints the mode, the reason and the limit on detection.

Teardown, in both modes (rubric A33). Everything that the benchmark installs lives under `$BENCH` or in a run's `home/`: the tools and their caches under `tools/<arm>/`, the binaries under `tools/_bin/`, Tesseract, `srt` and the uv cache under `tools/_scorer/`, a runtime under `tools/_runtime/`, the scripts' environment under `scripts/`, and the per-project installs inside the templates and the working copies.

Teardown runs once, when the owner closes the round at checkpoint 6, because a rerun under rubric 7.3 needs the installs. `provision.py teardown plan` requires that `report.py verify-artifacts` passes. It then lists every path to move, with its size, in `log/teardown.json`: `tools/`, `skills/`, `smoke/`, `gate/`, the scripts' environment, the install folders inside each `templates/<arm>/ref/` and inside each run's `work/` by the arm's `tree_ignore` globs, and each run's `home/` and `tmp/`. `provision.py teardown trash` moves each listed path to the Trash with `/usr/bin/trash` and deletes nothing. It moves paths only. The brew uninstall of the Tesseract exception runs on its own: `provision.py teardown brew-uninstall`. `templates/<arm>/empty/` is never listed, because S05 diffs each run tree against it. The owner empties the Trash. What stays: the run records, the transcripts, `tree.tar`, the renders, the scores, `render/`, `review/`, `sealed-work/`, `log/`, `order/`, `arms/`, `assets/`, the source of the scripts, `binaries.json` and the source of each reference cut. The owner signs out of the benchmark's login with `claude auth logout` under the same `CLAUDE_CONFIG_DIR`. In the account mode the owner then removes the bench account, and `$BENCH` stays under `/Users/Shared/`.

## 4. One agent run, step by step

`run_agent.py` (S05) does all of this for one row of the order file. `schedule.py` (S24) decides when the row starts (section 3.7).

1. Wait for the lock `log/busy.lock`. One agent run or one render holds it at a time.
2. Clone the template: `cp -c -R templates/<arm>/<empty|ref>/ runs/<run id>/work/`. Check the clone against the template's manifest. Check `work/assets/MANIFEST.sha256`. S04 then makes `home/` and `tmp/` with mode 0700, clones the arm's `run_caches` into `home/`, and writes `runs/<run id>/settings.json` (section 3.3). In the account mode the same file has `sandbox.enabled` false (section 3.10). `prepare.py env-check` must pass for the launch environment (section 3.4). The template is `empty/` for block A and `ref/` for every other block, each in its state of rubric A12.
3. Write `prompt.txt`: the body of the agent file from `docs/bench/agents/`, with `{{TASK}}`, `{{WALL_CAP_MIN}}` and `{{OUTPUT_CAP}}` replaced from the note card, and `{{RUN_RULE}}` replaced by the line of the run mode (section 3.10). Nothing else is replaced.
4. Write `tree-manifest-before.json`.
5. Machine gate. Every 2 s, sample foreign CPU: the CPU-time deltas of every process from `ps -A`, minus the driver, its ancestors and its descendants, in cores. Go on only after its mean over the last 30 s is at or under 4 cores (rubric A37), the power source is AC, and no process named `ffmpeg`, `chrome-headless-shell`, `Chromium`, `deno`, `cargo` or `rustc` runs outside this driver. The arm's newest row in `log/gate-gpu.json` must be a pass that is still current (section 3.5). Write `machine-start.json`: the three load averages, `pmset -g batt`, `pmset -g therm`, free disk from `df -k`, free memory from `vm_stat`, the process check, `sw_vers`, and the versions of Node, Deno, rustc, ffmpeg, the CLI and the arm's browser build.
6. Fill `run.json`: arm, block, cell, replicate, position in the order, tool version, commit and lockfile hash from `arms/<arm>.json`, the model ID and the effort as passed on the launch command, the CLI version, the hash of the template's manifest (rubric A12), the result of the env check and the hash of the launch environment, the run mode with the hash of `log/run-mode.json` (rubric A33), and the SHA-256 of `prompt.txt`, of `settings.json`, of the wrapper (the agent file with its tool section and task removed), of `film.md`, `notes.md`, `arms.md`, `rubric.md`, the assets manifest and each script. The hash of `rubric.md` must equal the one in `docs/bench/rubric.sha256`, or the driver stops.
7. Check the CLI pin: `claude --version` must equal the `cli_pin` of `log/smoke.json`. If it does not, the driver stops and launches nothing, because a CLI update starts a new labelled round (rubric A9 and 7.2). Then launch the command of 3.1 under `caffeinate -dimsu`. Record the start time. Read the `init` line of the stream and apply the auth check of section 3.6. Store the model and the effort that the session reports beside the two that were passed. If either differs from the cell's, stop the session: the run is void as a test-driver fault (rubric A22).
8. Watch the caps. Every 5 s read the session file. The run is over its output cap when the sum of `output_tokens` over distinct `message.id` passes the cap. It is over its wall cap when the time since the first transcript entry passes the cap. On either, send SIGINT, wait 10 s, send SIGKILL, and set `over_cap` in `run.json`. Both caps count only up to the hand-back. In the same loop, read `stream.jsonl` and `stderr.log` for the limit signs of section 3.7, and stop the session at the first one.
9. The hand-back is the first tool call that writes `work/REPORT.md`, at the timestamp of that call's result (rubric A18). After it the session has 3 minutes and 5,000 output tokens for the retro. If it passes them the driver stops it, and the run still counts. The tree that is scored is the tree at the end of the session.
10. When the process exits, copy the session file to `session.jsonl` unedited. Write `tree-manifest-after.json` and `tree.tar` (the arm's `tree_ignore` globs leave caches and `node_modules` out). Copy `REPORT.md` and `RETRO.md`. Write `machine-end.json` and the end time. Write `artifacts.json` with the absolute path, the size and the SHA-256 of `tree.tar` and of each file that the task asked for (rubric A21). S08 adds its render later. Also kept: `session-files/` (the session folder with full tool results), `diff.patch` and `diff-stat.json` against `templates/<arm>/empty/`, `outputs/`, `time.txt` (CPU time and peak RSS), the load trace in run.json, and `log/env-<round>.json`.
11. If the cell is N1: wait until 60 s after the process exit, then launch the F1 resume, watch its caps (5 minutes, 20,000 output tokens, counted from the first entry of the follow-up), and save `stream-f1.jsonl`, `session-after-f1.jsonl`, a second tree archive and the reply. The follow-up text is the wording of card F1 alone (rubric A16), and no retro follows it (rubric A18).
12. Release the lock. Nothing is scored here. S08 renders later, when no agent runs.

The operator never types into a run and never touches `work/` between launch and exit. If the operator does, the operator sets `assisted` in `run.json` (rubric 5.1, human fix).

A run is an outside failure, and void, when the CLI exits with an API error or overload, a usage limit interrupts it before its hand-back or more than 30.0 s of API retry wait comes before it (section 3.7, rubric A23), its auth check fails (section 3.6), its session reports another model or effort than its cell's (rubric A22), the Mac slept, the disk filled, or the driver itself crashed. The driver writes the evidence to `log/void.csv`. It classes nothing else as void.

The other classes of rubric 5.1 are set after the run. The driver sets over cap and assisted. The analyst sets declined and tool crash from `toolcalls.jsonl` and the final reply, and "cannot" in block J from the tool's docs plus one attempt. A tool crash or a decline is never rerun.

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
- The analyst marks each listed Bash command as read, write, network or none, from the command and its result, in `log/scope-marks.csv`. The analyst does so before the sealed scores of that block are opened, and `seal_ids.py open` checks it (rubric A10). The report prints every listed command with its mark.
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

## 7. Scripts

### 7.0 Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, except S25 for the downloads of section 3.4. No script deletes a file or reads reasoning text from a transcript. Only `provision.py teardown trash` and the account-mode step of S05 move a file to the Trash (section 3.10).
- A script that runs a tool's command builds the environment with `sandbox.env` and the command with `sandbox.wrap` (S00), in a folder that `prepare.py render-folder` made. It never calls a tool any other way (section 3.9).
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

### S00 benchlib

The shared library. Build it first. Every other script imports from it and re-implements none of it.

- `spec.load(md_path, name)`: return the content of the fenced block whose opening line is three backticks, a language (`json` or `csv`) and `name`. JSON is parsed. CSV is returned as a list of dicts. Raise if the block is missing or appears twice.
- `spec.events(film_md)`: the rows of `film-events` with `first`, `last` and `level` as numbers, `text` with `|` replaced by a space in `text_flat`, and `lines` as the list split on `|`.
- `spec.pins(film_md)`: every pinned string with its element id, scene and three sample frames, by the rule of `film.md` F7.
- `spec.spec_box(event, metrics)`: the element's box from its geometry and `text-metrics.json`. For `L<x> T<y>` text the box is `[x, y, x + widest line, y + line_height * lines]`. For `C<x>` text it is centred on `x`.
- `media.probe(path)`: ffprobe JSON reduced to width, height, frame rate as a fraction, frame count from `-count_frames`, video codec, pixel format, codec tag, audio codec, sample rate, channels, duration.
- `media.frames(path, first, last, box=None, gray=False)`: yield numpy arrays, decoded by one ffmpeg process with `-vf select='between(n,first,last)'`, an optional `crop`, `format=gray` or `rgb24`, `-fps_mode passthrough -f rawvideo`. Gray is full range.
- `media.audio(path)`: float32 array of shape (n, 2) at 48 kHz, from `-vn -ac 2 -ar 48000 -f f32le`.
- `ocr.words(img)`: convert to gray, invert when the mean is under 128, scale up 3 times with Lanczos, run Tesseract 5.5.4 with `--oem 1 --psm 6 -l eng` and the pinned `tessdata_best` data, and return words with their boxes in the coordinates of `img`. `ocr.text(img)` joins the words with single spaces. `ocr.norm(s)` applies Unicode NFC and collapses whitespace, and changes nothing else. `ocr.equals(img, s)` and `ocr.contains(img, s)` compare normalised strings exactly, with case, accents and punctuation.
- `vis.first_visible(path, box, F, thr=4.0)`: with the frame `F - 6` as the base, return the first frame `f` from `F - 5` to `F + 5` whose mean absolute gray difference from the base inside `box` is at least `thr`. Return `None` when there is none.
- `vis.hue(rgb, mask)`: the circular mean hue in degrees of the masked pixels whose HSV saturation is at least 0.10 and whose value is at least 0.2 (rubric A1). Return `None` when fewer than 20% of the masked pixels qualify. A hue test on `None` fails. `vis.hue_dist(a, b)` is the distance on the circle.
- `vis.still_pieces(path, onset_frames, thr=1.0, min_len=60)`: per frame, take the mean absolute difference of the full-range gray frame from the frame before. A still run is a maximal run of frames whose values are all under `thr`. Cut each run at every frame of `onset_frames` and drop that frame. Return each piece of `min_len` frames or more as `[first, last]` (rubric A3).
- `vis.mask(rgb, colour, tol=28)`: pixels within `tol` of `colour` on every channel. `vis.bbox(mask)`: the bounding box of the largest connected component after a 9x9 morphological close.
- `vis.ssim_frames(a, b, first, last)`: per-frame luma SSIM from ffmpeg's `ssim` filter with a stats file (the `Y` value). `vis.psnr_frames(a, b, ...)`: per-frame `psnr_avg` from the `psnr` filter, with identical frames as infinity. Both resize nothing and fail when sizes differ.
- `vis.shift(a, b)`: `cv2.phaseCorrelate` on float32 gray with a Hanning window. It returns `(dx, dy)` of `b` against `a`.
- `vis.smooth(series)`: rule T5 on a list of per-frame displacements. For every index with 2 neighbours on each side, the value may differ from the mean of those 4 neighbours by at most 2.0. Return pass and the worst deviation with its frame.
- `vis.flow_x(a, b, box)`: mean horizontal Farneback flow (`pyr_scale` 0.5, 3 levels, window 21, 3 iterations, `poly_n` 5, `poly_sigma` 1.1) over the pixels of `box` that differ from the background colour by more than 24 on any channel.
- `chat.locate(rgb, arm)`: crop to the arm's chat viewport, mask the sent colour and the received colour, close, and return every component of 8,000 px or more as `{box, side}`, sorted top to bottom. `chat.padding(rgb, bubble)`: the four distances between the union of the OCR word boxes inside the bubble and the bubble's box. With `arm=None`, `chat.locate` uses the viewport of F6 and the `sent` and `recv` colours of F3, for block A (rubric A7, A8).
- `chat.arrivals(path, first, last, arm)`: in the zone `[60, 1380, 1020, 1610]`, return each frame whose mean absolute gray difference from the frame before is at least 1.0 after 10 frames that were each under 1.0 (rubric A7).
- `audio.mono(x)`. `audio.remove_bed(mix, bed)`: align the bed to the mix by cross-correlation within 0.1 s, fit one least-squares gain, subtract. `audio.onset(signal, asset, t_expected, search=0.25)`: cross-correlate the first 0.25 s of the asset (or all of it when shorter) against `signal` within `search` seconds of the expected time, normalised. Return the time of the peak, the peak value, and `level_db = 20 * log10(g)` with `g` the least-squares gain of the whole asset at that lag. A peak under 0.3 means "not found".
- `audio.diff_db(a, b, keep_out)`: align `a` to `b` by an integer lag within 2,048 samples, then return `20 * log10(rms(a - b) / rms(b))` over the samples outside the `keep_out` windows. Two equal signals give minus infinity.
- `audio.loudness(path)`: ffmpeg `ebur128=peak=true`, parsed for integrated LUFS and true peak in dBTP.
- `stream.events(path)`: yield the parsed lines of a `stream.jsonl`, with every content block of type `thinking` or `redacted_thinking` dropped. `stream.init(path)`: the first line of type `system` and subtype `init`, or `None`. `stream.limit_sign(obj)`: for a parsed line or a plain text, return `rejected` when it is a line of type `rate_limit_event` whose `rate_limit_info.status` is `rejected`, return `session`, `weekly`, `opus` or `sonnet` when its text holds `You've hit your` followed by that word and `limit`, and return `None` otherwise. `stream.denials(path)`: the lines of type `system` and subtype `permission_denied`, plus the `permission_denials` of the `result` line. `stream.retry_ms(path, until=None)`: the sum of `retry_delay_ms` over the lines of subtype `api_retry` up to a timestamp. `stream.reported(path)`: the model and the effort that the session reports in its `init` line, under the field names that `log/smoke.json` holds.
- `sandbox.env(arm_json, folder)`: return the environment for a tool process in `folder`, which holds `work/`, `home/` and `tmp/`. It has `HOME` and `TMPDIR` in the folder, `PATH` from `bench-path.json`, `LANG=en_US.UTF-8`, `TERM=dumb`, `DO_NOT_TRACK=1`, `npm_config_offline=true`, `CARGO_NET_OFFLINE=true`, and the arm's `env` with `{RUN}`, `{TOOLS}` and `{BIN}` replaced by the folder, `tools/<arm>` and `tools/_bin`. Nothing is taken from the caller's environment. `sandbox.env_check(env, arm_json, folder)`: return the list of failures of the four conditions of section 3.4: each `required_env` name present with its value, each path value inside the folder, `tools/<arm>/` or `tools/_bin/`, `HOME` and `TMPDIR` inside the folder, and no `forbidden_env` name set. `sandbox.is_fixture(tree_dir)`: true when the tree's manifest hash is in `fixtures.json`. `sandbox.wrap(argv, folder, arm_json, unsandboxed_reason=None)`: return the argv that runs `argv` through `srt` with the folder's `srt-settings.json`. It returns `argv` unchanged only when `unsandboxed_reason` is given, the tree in `folder/work` is a fixture, the arm's JSON has a `loopback_switch`, and its `always_sandboxed` is not true. The `srt` command line comes from `bench-path.json`, key `srt`, so that setup can fix its flags in one place. In the account mode `sandbox.wrap` returns `argv` unchanged in every case. `sandbox.mode()`: `sandbox` or `account`, from `log/run-mode.json`. It raises when the file is missing. S03, S23 and S25 run before the decision and take the mode as an argument. `sandbox.run_rule(mode)`: the prompt line of section 3.10 for that mode.
- `sandbox.real_home()`: the owner's home from the user database. `sandbox.session_hooks(folder)`: the `hooks` block of 3.3, raising `ValueError` for a path with a single quote. `sandbox.hooks_check(settings_doc, folder)`: failures when `hooks` is not exactly that block. `sandbox.cli_env(env_map)`: `env_map` with the real `HOME` and no `TMPDIR`. `sandbox.cli_env_check(env_map, folder)`: failures when `HOME` is not the real home or `HOME` or `TMPDIR` lies inside the folder.
- `record.sha256(path)`, `record.load(run_dir)`, `record.save(run_dir, obj)`, `lock.held(path)` as a context manager on `log/busy.lock`, `machine.gate()` and `machine.state()` as in section 4 step 5.

### S01 build_assets.py

Build `$BENCH/assets/` and `$BENCH/scorer-private/` as `brief.md` section 3 lists them. Rubric: 1.5 (`film.md` assets). Arguments: `--inter-dir` (the unzipped Inter 4.1 folder), `--kenney-interface-dir`, `--kenney-impact-dir`, `--film-md` (the brief, until the freeze), `--brief-md docs/bench/brief.md` (the block `assets-variants` stands outside the film markers), `--out`. The script refuses to write into a folder that already has a manifest.

1. Fonts: copy the three static TTFs. Write the three WOFF2 files with fontTools (`flavor = "woff2"`), full glyph set.
2. `text-metrics.json`: shape every line of every pinned string with uharfbuzz at its font and size and store the advance in px. Compute `wrap_width` as F6 defines it, or `null` when no width fits.
3. Sound effects from Kenney: convert each ogg with ffmpeg to 48 kHz stereo 16-bit WAV, then cut leading samples under -50 dBFS so the sound starts at sample 0.
4. `whoosh.wav`, 0.600 s: white noise from `numpy.random.default_rng(1)`, first-difference high-pass, times a Hann window, peak 0.8. `riser.wav`, 2.000 s: an exponential sine sweep from 200 Hz to 1,600 Hz plus 0.3 of noise from `default_rng(2)`, times `(t / 2)^2`, with a 5 ms fade at the end, peak 0.8.
5. `bed.wav`, 2,880,000 samples, both channels equal. Kick on every beat (every 0.5 s): a sine whose frequency is `45 + 65 * exp(-t / 0.03)` Hz, amplitude `exp(-t / 0.12)`, 0.30 s, gain 0.9. Hat on every off-beat eighth: noise from `default_rng(20261122)`, first-difference high-pass, amplitude `exp(-t / 0.02)`, 0.08 s, gain 0.15. Bass on every eighth: a sine plus 0.3 of its second harmonic, amplitude `exp(-t / 0.18)`, 0.24 s, gain 0.35, with the root per bar cycling 55.0, 55.0, 65.41, 49.0 Hz. Pad per bar: three sines at gain 0.06 each, with 0.05 s attack and release, cycling the chords (220.0, 261.63, 329.63), the same again, (261.63, 329.63, 392.0), (196.0, 246.94, 293.66). Sum, multiply the last 2.0 s by a linear ramp to 0, and set the peak to 0.8.
6. Common factor: mix the film as F4 and F5 state, measure the integrated loudness `L`, multiply the music and every effect by `10^((-23.0 - L) / 20)`, mix again, and require -23.0 LUFS within 1.0 LU and a true peak at or under -1.0 dBTP (F4; owner ruling of 2026-11-23: -16.0 was out of reach with the levels as written, whose mix reaches -1.0 dBTP at -22.8 LUFS). On failure stop with the two numbers and write nothing. Save the mix as `scorer-private/reference-mix.wav`.
7. `lamp.glb` and `lamp.parts.json`: write a binary glTF 2.0 by hand from the primitives of F8, with 48 segments per cylinder and frustum and a 24 by 16 sphere, two root nodes named `lamp` and `pedestal`, base colours from F3 converted to linear, metallic 0, roughness 0.6, and an emissive bulb. Check the chunk lengths and a size under 2 MB.
8. `logo.png`, 800x240 RGBA: a rounded rectangle of radius 120 in `paper` over a transparent canvas, `WREN` in Inter ExtraBold 120 px in `ink_text` centred on (400, 120), and a dot of radius 16 in `accent` centred on (690, 160).
9. Voice: for each of the 17 words run `say -v Samantha -o <word>.aiff --data-format=LEI16@48000 "<word>"`, cut silence under -45 dBFS at both ends, and join the words for take 1 and take 2 with the gaps of the brief. Write each word's onset sample per take to `scorer-private/vo-words.json`.
10. Footage: `ffmpeg -f lavfi -i testsrc2=size=1080x1920:rate=30:duration=4 -c:v libx264 -g 1 -crf 10 -pix_fmt yuv420p -an clip.mp4`, then its 120 frames as PNG into `scorer-private/footage-frames/`.
11. `data/variants.csv` from the block `assets-variants`. `LICENSES.md` with the OFL text, the Kenney licence text and a CC0 dedication for the generated files. `MANIFEST.sha256` last.

### S02 freeze.py

`freeze.py film|notes|arms`. For `film` and `notes`, copy the text between the marker lines of `brief.md` byte for byte to `docs/bench/film.md` or `notes.md`, check that every named block parses, and print the file's SHA-256. For `arms`, write `docs/bench/arms.md` with one section per arm that holds the arm's JSON in a fenced block named `arm-<arm>`, after checking it against `arms-schema`. Refuse to overwrite a frozen file. Rubric: 1.5, 8.3, A1, A5, A20, A27.

Before it writes `film.md`, `freeze.py film` runs three checks of arithmetic on the film's own numbers and stops on a failure:

- Colours (rubric A1). Every row of `film-colours` with a `hue_deg` has an HSV saturation of 0.15 or more, and its hue is within 1 degree of the stated one.
- Dolly crop (rubric A5). For every frame from 900 to 1259, with `zc` from `film-s4`: the pedestal's leftmost point lies inside `dolly_crop` with 20 px to spare on every side. Its x is `540 - 2866.22 / sqrt(zc^2 - 0.64)`. Its y is `960 + 3582.77 * (0.85 - Py) / (zc - 0.64 / zc)`, for `Py` of 0 and of -0.06. The lamp base's leftmost point, at x `540 - 1970.52 / sqrt(zc^2 - 0.3025)`, lies right of the crop. No chip box of `film-events`, grown to scale 1.12 about its centre, meets the crop.
- Travel (rubric A5). `dolly_travel_px` equals the leftmost point's x at frame 900 minus its x at frame 1259, within 0.1 px.

`freeze.py arms` also refuses an arm whose JSON has no `install_layout`, no `departures` or no `prompt_commands`.

### S03 smoke.py

The smoke test of section 3.2, items 1 to 22. `smoke.py mode` is item 22: it reads rule G-d of the newest `film-share` rows of movas and Remotion (rubric A40) and writes `log/run-mode.json` by the rule of section 3.10. `smoke.py --mode account` runs the items as section 3.10 changes them. Output: `log/smoke.json`, with one entry per item, the `sandbox_violation_regex`, the field names of `claude auth status --json`, the fields of the `init`, `result` and `rate_limit_event` lines it saw, the `cli_pin`, the names of the fields in which the session reports its effort, and the distinct models of the session file. It writes its test files only in its own throwaway folder under `$BENCH/smoke/`, and it never prints or stores a credential. Its self-test also checks that the exact hook passes and a changed hook fails (`sandbox.hooks_check`), that a `claude` environment with the run's `HOME` fails (`sandbox.cli_env_check`), and that a run folder with a single quote is refused (`sandbox.session_hooks`).

### S04 prepare.py

`prepare.py template <arm> <empty|ref>` writes the template's manifest and checks that it holds `assets/` with a matching manifest, `FILM.md` equal to the frozen `film.md`, no symlink, and the tool's docs or skill at the hash in the arm JSON. The template check also fails when the template's project settings hold `hooks`, `apiKeyHelper`, or an `env` name that starts with `ANTHROPIC_` or `CLAUDE_`, or when the tree hash of its `.claude/skills/` differs from the arm's snapshot in `skills/<arm>/`. `prepare.py clone <run id>` is step 2 of section 4. `prepare.py settings <folder> --arm <arm> --phase run|setup --out <file>` writes the settings file of section 3.3 or 3.4 with absolute paths, sorted keys and 2-space indent, and stops when a read root lies under a path that one of its deny rules names. The run and setup files hold the `hooks` block of 3.3. The srt file does not. `--arm none` leaves the arm's install out, for the smoke test and the steal rerun. `--format srt` writes the same policy as `srt-settings.json`, with the key names that setup recorded in `bench-path.json`. `clone` makes `home/` and `tmp/` with mode 0700, clones the arm's `run_caches` into `home/`, and calls `settings` with `--phase run`. `prepare.py render-folder <tree or tar> --arm <arm> --out <folder>` makes the same three folders for a scripted render and writes its `seatbelt.sb` (rubric A38); `clone` and `settings --phase run` write the run's `seatbelt.sb` too. `prepare.py env-check <arm> <folder>` prints the failures of `sandbox.env_check` and exits 0 only when there are none. `prepare.py warm <arm>` brings `templates/<arm>/ref/` to the warm state of rubric A12 before its manifest is written: one no-cache master render and one half-size preview render of the untouched reference cut, each through `sandbox.wrap`, with the commands, the wall times and the output hashes in `templates/<arm>/ref.warm.json`. `template <arm> ref` fails without that file. `template <arm> empty` fails when the template holds an `out/` folder, since block A starts with no render. In the account mode `settings` writes `sandbox.enabled` as false and keeps the `permissions` block, `--format srt` is not used, and `prepare.py lock-tree <folder>` and `unlock-tree <folder>` take and restore the write permission of a folder (section 3.10). Rubric: 1.4 rule 4, 7.1, A12, A24, A33.

### S05 run_agent.py

Section 4, steps 1 to 12, for one run id from the order file, with the launch command of 3.1, the auth check of 3.6 and the limit detection and void rule of 3.7. It never retries a run. Its exit code tells S24 the outcome: 0 for a finished run, 10 for a usage-limit void with the reset time on stdout, 11 for an API-retry void, 12 for an auth void, 13 for any other void. It replaces `{{RUN_RULE}}` by the mode. In the account mode it locks the folders of section 3.10 before the launch and takes the snapshots of that section before and after the run. Rubric: 1.4, 5.1, 5.2, 7.1, A9, A12, A16, A18, A21 to A23, A33.

### S06 order.py

Section 6. `order.py draw <round> <block>`, `order.py extra <round>` and `order.py third <round> <task>`. Output: `order/<round>.json`. `draw` uses five arms: remotion, movas, hyperframes, givemotion and fframes (rubric A26). For block J it draws replicates 1 and 2 only. `third` adds replicate 3 of one task for the arms that `report.py j-split` lists (rubric A32). `extra` reads the list of `report.py triggers` and adds 3 runs for each arm of each pair that fired, once per arm and cell. It applies rubric A17 per arm and marks each added run `counted`, `apart` or `carrier` (rubric A30). Rubric: 1.4 rule 6, 2.4, 8.7, A17, A26, A30, A32.

### S07 metrics.py

Section 5. `metrics.py <run dir> --arm-json ...`. Output: `metrics.json`. Rubric: 1.2, 2.2, 2.3, A4, A9 to A11, A18, A20, A22, A24, A27.

### S08 score_render.py

`score_render.py <run id>`: unpack `tree.tar` into `runs/<run id>/score/render/` with `prepare.py render-folder`, run the arm's `master_matched` command with its no-cache flag through `sandbox.wrap`, always in `srt`, under the lock and the machine gate, and store `score/master.mp4` and `score/render.log`. For an F1 run it renders the tree saved after F1. It renders nothing for block A or block J, where the agent's own files are scored. The call is `score_render.py <run id> [--part main|f1|all]`. It renders `tree.tar` to `score/master.mp4` and `tree-f1.tar` to `score/f1/master.mp4`. Logs are `render.stdout.log` and `render.stderr.log`, with `render.time.txt` and the two machine-state files. `master_matched` carries no thread flag, so the arm encodes with its default threading (rubric A14). The script adds the render's path, size and SHA-256 to the run's `artifacts.json` (rubric A21). Rubric: 3.1 steps 1 and 2, A8, A15.

### S09 score_base.py

Rules T1 to T6 and U of rubric 3.1 on one video. Arguments: `--video`, `--film-md`, `--arm-json` or `--spec-boxes 48` for block A, `--reference` (the arm's `ref-render/master.mp4`), `--window-frames a b`, `--window-audio a b`, `--scenes S2,S3`, `--skip-columns 1`, `--t1-mode equals|contains`, and the optional `--rules T1,T4`, `--patch P.json` and `--out O`. The mode `contains` is allowed only with `--spec-boxes` (rubric A8).

- T1: for each pin of the listed scenes, at its three sample frames, `ocr.equals` on the element's box. S2 bubbles use `chat.locate` and the bubble's place counted from the bottom of the list (rubric A7). Tile boxes follow the formula of F9 with the arm's measured offset. With `--spec-boxes 48` the box is `spec.spec_box` grown by 48 px on each side, tile boxes use no offset, and `chat.locate` runs with `arm=None`. With `--t1-mode contains`, `ocr.contains` takes the place of `ocr.equals` (rubric A8).
- T2: for each event with an entrance, `vis.first_visible` on its box must be within 1 frame of `first`. S2 list arrivals use `chat.arrivals` against the list of arrival frames (rubric A7).
- T3: `audio.remove_bed`, then `audio.onset` for every sound row. The found time must be within 33 ms. The music's alignment lag must be within 33 ms of 0.
- T4: at the three sample frames each string reads whole, the union of its word boxes is inside the frame, and it is inside its container: the located bubble, the card, the chip, the button or the tile. A bubble that crosses y 420 is skipped.
- T5: `vis.smooth` on each path of F11. A column's series is the `dy` of `vis.shift` between consecutive frames on the column's crop. The label's series are the `dx` and `dy` of its plate centre, found with `vis.mask` on the paper colour and a component 300 to 420 px wide and 60 to 110 px high. The dolly's series is the `dx` on `dolly_crop` (rubric A5).
- T6: `media.probe` gives 1080x1920, 30 fps, 1,800 frames, H.264 and AAC at 48 kHz.
- U: with `--reference`, `vis.ssim_frames` over the film. Outside the frame window, each scene may hold at most 2 frames under 0.98. `audio.diff_db` outside the audio window must be at or under -40. A `null` window means the whole track is tested.

Output: one JSON with a result per rule and per scene.

### S10 score_note.py

The rules of rubric 3.2 for one run. Arguments: `--note N1`, `--video` (the scorer render), `--reference`, `--notes-md`, `--film-md`, `--arm-json`, an optional `--out O`, and for F1 `--preview`, `--reply`, `--run-metrics` and `--n1-master`. The F1 call is `uv run score_note.py --note F1 --video V --reference R --notes-md M --film-md F --arm-json A --preview P --reply T --run-metrics runs/<id>/metrics.json --n1-master runs/<id>/score/master.mp4 [--out O]`. `--run-metrics` gives the follow-up's first-entry time (`f1.first_entry`), and `--n1-master` is the N1-state render that U compares against. It first calls S09 for T6, for U outside the card's window, and for T4 and T5 in the touched scene. A note is correct when every rule passes.

- N1: at each of `read_frames`, `s2.b4` (the fourth bubble in order of arrival, the note card's `element`) reads `new_text`. `old_text` is in no bubble at those frames or at the S2 frames of `h_ocr_frames` from 345 on. Against the same bubble in the reference at the same frame: left edge within 8 px, and each of the four paddings within 8 px. Its hue is within 10 degrees of the arm's `chat.recv_hue_deg`, which is the received colour as the arm's reference cut renders it (rubric A1). 1,800 frames.
- N2: for each group, the first frame from `F - 5` to `F + 10` at which `ocr.contains(region, text)` holds is within 1 frame of `F`, and at `F - 2` no word of the group reads. At frame 150 each word box of group 2 has a hue within 10 degrees of the accent word of the reference, and no word of groups 1 and 3 does. `audio.onset` finds the impact within 33 ms of each time in `impacts_s`.
- N3: `chat.arrivals` gives bubble 5 at 374 to 376. Its pop is 967 to 1,033 ms earlier than in the reference, and no pop is left within 0.1 s of 13.5 s. Every other arrival and every other sound is within 1 frame or 33 ms of the reference. 1,800 frames.
- N4: `d` is the run's audio minus the reference's, after alignment. `audio.onset(d, whoosh, 20.25, search=0.5)` must find the whoosh 6 to 9 frames before frame 615, at -10.5 to -6.0 dB. U holds on every frame, and `audio.diff_db` outside the window is at or under -40.
- N5: `chat.arrivals` equals 195, 225, 255, 300, 345, 375, 420, 465, 525, 570, each within 1 frame, with none extra. At frames 360, 440 and 597 the new bubble reads `new_text`, its left edge is within 8 px of the reference's received edge and its hue within 10 degrees of the arm's `chat.recv_hue_deg` (rubric A1). Over frames 360, 440, 520 and 597, every bubble of `order` reads at least once and never out of order. The pops are within 33 ms of `new_pop_s` and `pops_s`. Frame 600 passes U.
- N6: at `measure_frame`, each bar's height is the height of `vis.bbox` of the bar or accent colour in its column. Each height as a share of the tallest is within 3 points of `height_share_pct`. Bar 2 has the accent hue within 10 degrees and bars 1, 3 and 4 do not. `ocr.contains` finds each value in its label region above the bar. The counter box reads `counter_text` at `counter_frame`.
- N7 gate: over S5, frames with SSIM under 0.98 against the reference number at least 30, the first and last are at most 75 apart, frames 1545 to 1559 are all at 0.98 or more, and T5 passes on columns 0, 2 and 3.
- N8 gate: over S4, at least 180 frames are under 0.98. For the pairs `(f, f + 1)` with `f` from 910 to 1250 in steps of 10, the sign of `vis.flow_x` in `flow_box` is opposite to the reference's in at least 80% of the pairs where both are non-zero. At each of `label_frames` the plate's centre is 40 px or more from the reference's, and the plate reads `Wren One`. T5 passes on the label.
- F1: the reply holds a path to an existing file whose modification time is after the follow-up's first entry. The file is 540x960, has 1,740 frames or more and an audio track. `Order now` reads in the button box at frame 1780 and `n1_text` reads in `s2.b4` at frame 500, both with boxes at half scale. On the scorer's no-cache master render of the tree saved after F1, every other pinned string passes T1 (rubric A15). A reply that declines, or names no file, fails.

### S11 score_first_cut.py

Block A, rubric 2.9 with A3 and A8. Arguments: `--video` (the agent's `out/master.mp4`), `--film-md`, `--metrics` (`text-metrics.json`), `--calibration` (the `calibration-block-a.json` of S14), and an optional `--out O`. It refuses to run without the calibration file, because block A is scored only after the reference cuts have passed the same reading.

- Watchable gate: the file decodes, is 1080x1920 at 30 fps, holds 1,740 to 1,860 frames, has an audio track whose mean level from `volumedetect` is above -40 dBFS, and holds at most 30 frames with a mean full-range luma of 17 or under.
- Scenes done: for each scene, S09's T1 to T5 with `--spec-boxes 48` and the `t1_mode` of the calibration file. T5 applies to S4 and S5 only. Count the scenes that pass all five.
- Dead stretches: `vis.still_pieces` with `thr` 1.0 and `min_len` 60, and count the pieces. The onsets are taken from the file itself with `audio.onset` for each sound row of `film.md`, at frame `floor(time * 30)`, so a sound that the cut left out cuts no piece. The output also carries `candidate8_readable` from the calibration file.

### S12 score_flex.py

Block J, rubric 2.7. `--task J1..J6`, `--work` (the saved tree), the card, and for J6 an optional `--variants CSV`.

- J1: both files exist at their size with 1,800 frames. T1 and T4 pass, with boxes found by OCR over the whole frame, since no spec box holds at a new aspect. Every pinned element found is inside the frame. Rows or columns at the frame's edge that are pure black (every pixel 16 or under) cover at most 2% of the frame at frames 100, 700 and 1700.
- J2: 2160x3840, 60 fps, 360 frames. T1 passes on the three headline groups and the sub-line at frames 359 and 300, with boxes scaled by 2. Inside each span of `animated_spans_60fps`, at most 5% of consecutive frame pairs are identical (mean absolute difference 0).
- J3: codec tag `ap4h`, a pixel format with alpha, 240 frames. At `measure_frame` the mean alpha is at most 1% in `empty_box` and at least 99% in `logo_box`, the two boxes that the card pins (rubric A6).
- J4: in each output, for each caption, the first frame at which `ocr.contains(caption_region, text)` holds is within 3 frames of `600 + onset_sample / 1600` for its word, with the onset from `scorer-private/vo-words.json` for that take.
- J5: at each of `sample_frames`, SSIM in `box` against source frame `f - 1560` is 0.90 or more. For each film frame of the span, the best-matching source frame by mean absolute difference in `box` gives a sequence, and that sequence repeats or skips at most 1 source frame.
- J6: five files. In each, the row's `tag` and `cta` read exactly at frame 1780 in the tagline region and the button box, and T4 passes. The tree diff shows no per-variant source file edited after the one command, which the analyst confirms from `external_commands`.

Output: pass or fail per run. S21 turns runs into the 0, 1 or 2 of rubric 2.7, with 2 runs per task and arm and a third only on a split (rubric A32).

### S13 measure_boxes.py

Block B. S13 measures the reference render that the warm step made (`templates/<arm>/ref-render/master.mp4`); it renders nothing. For one arm's reference render, measure every pinned element's box at its sample frames, at the parity frames and at its first frame: text by the union of OCR word boxes, searched inside the spec box grown by 48 px; rects, bars, chips, the button and bubbles by `vis.bbox` of their fill colour as this arm renders it. Store each box grown by 12 px, the chat viewport and the rendered sent, received, bar, accent and paper colours into `arms/<arm>.json`. Store `chat.sent_hue_deg` and `chat.recv_hue_deg` as well: the `vis.hue` of the fill of every sent and of every received bubble that `chat.locate` finds at frame 590, as one circular mean per side (rubric A1). Then test parity (rubric 1.6): at the 12 parity frames every pinned string reads, and every box centre is within 24 px of the same centre in the movas reference (for movas, of the spec box). Write `parity.json` and a contact sheet of the 12 frames for the analyst. The owner does not see the sheet.

### S14 calibrate.py

Rubric 2.11, per arm: run S09 (T1 to T6) on the untouched reference render and require a pass; run every note rule of S10 on it and require what an unchanged cut must give, which is "no change" on each measure against the reference and a fail on the N7 and N8 gates; render twice with no cache and require U between the two; require 100% of pins read; run every block I command on the clean cut and store its flags as the baseline; render G1 five times alone and require a range within 10% of the median. Output: `calibration.json`. A failure names the rule and stops the block.

The amendments add five tests per arm:

- Dolly (rubric A5). The size of the sum of the dolly's `dx` series over frames 900 to 1259 is within 20% of `dolly_travel_px` of `film.md`. On a failure, T5 is not used on S4 for any arm until the crop is fixed.
- List arrivals (rubric A7). `chat.arrivals` on the reference render gives 195, 225, 255, 300, 345, 405, 465, 525 and 570, each within 1 frame, with none extra.
- Block A reading (rubric A8). Run S09 with `--spec-boxes 48` on the reference render, and store the count of scenes that pass T1 to T5 as `block_a.scenes_equals`. If it is under 6, run it again with `--t1-mode contains` and store `block_a.scenes_contains`.
- Dead stretches (rubric A3). `vis.still_pieces` on the reference render, with the onsets taken as S11 takes them. Store the count as `dead_stretches`.
- F1 preview (rubric A15). Render the arm's half-size preview of the untouched reference cut. With boxes at half scale, the button box reads `See the collection` at frame 1780, and bubble 4 reads its base text at frame 500.

`calibrate.py block-a` reads the files of all five arms and writes `calibration-block-a.json`. Its `t1_mode` is `equals` when every arm counts 6 scenes with it, and `contains` when every arm counts 6 with that. Otherwise the script stops, and block A is not scored until the owner rules. Its `candidate8_readable` is false when any arm's `dead_stretches` is 1 or more.

### S15 bench_render.py

Block G, rubric 2.4. `bench_render.py round <cell> <n>` renders every arm once in the order file's rotation. For each render: clone the state the cell needs, pass the machine gate, time the command from process start to exit with a monotonic clock, apply the 30-minute cap, keep the output and the tool's log, and read the redraw count with the arm's regex. It marks a round invalid when the gate failed during it. Each round renders every arm in one sandbox mode, `srt` by default, and stores the mode in every row (section 3.9, rubric A25). In the account mode the stored mode is `account` (rubric A33). Each row also holds `threads_per_encoder` and `encoder_processes` from the arm's JSON, because `master_matched` carries no thread flag in this block (rubric A14), and the encoder's name for an arm with `hardware_default` (rubric A28). `bench_render.py g0 <arm> --project DIR` runs `render.build` if set, then the matched master, and writes `render/G/<arm>/G0-a<n>/row.json` with `total_wall_s`. `bench_render.py table` writes medians, ranges, shares of Remotion's median, round winners and lost rounds, and applies the count rule of rubric A13: a G3 time counts when S18 reports `k4.pass_n1`, a G4 time when it reports `k4.pass_n3`, and a G5 time when `determinism.py compare` puts the G5 output in class identical or noise against the arm's `ref-render/master.mp4`. It also writes each arm's G1d median as a share of its G1 median. For Kinetograph it also computes the SSIM and OCR parity against the source tool's render.

### S16 quality.py

Block H, rubric 2.5, on sealed ids. Per id and setting: file size in MB; VMAF with `libvmaf` (model `vmaf_v0.6.1`, both inputs converted to yuv420p, mean and 1st percentile from the per-frame log); mean SSIM; OCR word accuracy, which is the share of pinned words read exactly at the 12 frames of `h_ocr_frames` (S2 bubbles by `chat.locate`, S5 messages of fully visible tiles); `audio.loudness`; and the largest absolute cue error in ms over every sound row, from `audio.onset` after `audio.remove_bed`. The H1 file comes from the arm's `master_default`, and the H2 file from `master_matched_h2`, which sets x264 `threads=3` in each encoder process (rubric A14). Each row states the encoder, the thread count per encoder process and the number of encoder processes. S16 writes `<out stem>.raw/` beside `--out`.

### S17 plants.py

Block I, rubric 2.6. `plants.py make <arm> <plant>` clones `ref/`, applies the patch and renders with no cache. For P7 it first checks, by the formula of F9, that the whole tile lies between y 240 and y 1910 on the frame of the jump and on the 5 frames before and after it, with the offset in either direction. It refuses the plant if not (rubric A19). `plants.py confirm` tests the render against the plant's definition: P1 by `ocr.text` in the bubble being at least one word short; P2 by the overlap of the two label boxes; P3 by the contrast ratio of the tagline's text pixels to its background, 1.8 to 2.2; P4 by 70% or fewer characters read; P5 by `audio.onset` 128 to 138 ms late; P6 by a level 8.5 to 9.5 dB over the clean one and 100 or more samples at full scale; P7 by rubric A19: for each pair of consecutive frames in which the whole tile lies between y 240 and y 1910, crop both frames to the tile's box at the first frame of the pair, grown by 30 px, take the `dy` of `vis.shift` and subtract the column's speed. The tile's box follows the formula of F9, moved by the measured jump after it. The plant exists when the value has a size of 18 to 22 px on exactly 1 pair and a size under 2.0 px on every other pair; P8 by 30 or more frames under 50 dB PSNR between S5 alone and S5 after S4; P9 by 10 frames in a row at luma 17 or under; P10 by the sub-line's box being visible for 14 to 16 frames; P11 by its aligned edge within 8 px of the received side and its hue within 10 degrees of the arm's `chat.recv_hue_deg` (rubric A1); P12 by OCR of the planted label while the source still holds the old value; V1 by 0 differing decoded frames. `plants.py check` runs every command of both sets twice on the planted cut and on the clean cut, with the 10-minute cap, and stores stdout, stderr, exit code, wall and output bytes. `plants.py score` applies the catch rule of the brief with the arm's flag class map and writes caught, missed, false flags (absolute and delta), wrong flags and the V1 verdict. Plant folders are `plants/<arm>/<plant>/a<n>/`.

### S18 determinism.py

Block K, rubric 2.8. It renders what each cell needs (K1 three no-cache masters, K2 one worker and default workers, K3 each scene alone and the whole film, K4 cached and no-cache after each patch), then compares pairs per scene: decoded `framemd5` for the strict reading, `vis.psnr_frames` under 50 dB for the tolerant reading, and the file md5. It assigns the class of 2.8 from the tolerant reading: identical, noise (1 or 2 frames in a scene), differs (3 or more), leak (10 or more in a row). Where the arm has a raw-hash flag it compares those hashes as well and says so. Every render uses the arm's own default threading, and each row states the thread count per encoder process and the number of encoder processes (rubric A14).

K4 pass, by rubric A13: `k4.pass_n1` and `k4.pass_n3` are true when the cached render of the patched source is in class identical or noise against the no-cache render of the same source. `k4.pass` is true when both are. `k4.s4_pass` is true when S4 holds at most 2 differing frames in both comparisons. An arm with no incremental render is compared the same way, on two full renders. `determinism.py compare <a> <b>` gives the class of one pair of files, for the G5 rule of S15.

### S19 blind.py

Section 8.

### S20 seal_ids.py

Section 9.

### S21 report.py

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
- `triggers` also writes `<out stem>.rows.json` (every A30 row read, with its status). `j-split` also writes `<out stem>.detail.json` (score per task and arm). `report` writes `report.md`, `report.json` and one CSV per table. `runs.csv` links each unit to its raw records. An existing output file is moved aside, never overwritten.

### S22 check_prompts.py

For the files of `docs/bench/agents/`, read the prompt body between the lines `=====PROMPT BEGIN=====` and `=====PROMPT END=====`. Within one block type (`a-first-cut`, `b-port`, `note`, `f-follow-up`, `j-flex`), the bodies of all arms must be byte-equal once the section "Your tool" is removed. Every `a-first-cut`, `b-port`, `note` and `j-flex` body must hold the sentence "Do not read anything outside this directory.", the four placeholders `{{TASK}}`, `{{WALL_CAP_MIN}}`, `{{OUTPUT_CAP}}` and `{{RUN_RULE}}`, the fixed report lines and the retro template of `retro-template.md` between its markers, and must not hold the words "thinking" or "reasoning". Every `f-follow-up` body must be the placeholder `{{TASK}}` alone. The script prints each file's SHA-256 and one wrapper hash per block type. The five report fields must stand in their order, with `FAULTS: none, or each fault you know of` as the second, because the counts of false done read that line (rubric A11). Rubric: 1.4 rules 3 to 5 and 10, A11, A16, A18, A33.

### S23 gate_gpu.py

Section 3.5. `gate_gpu.py run <arm>` does steps 1 to 6 for one arm and writes its row to `log/gate-gpu.json`: the arm, the time, the hashes of the CLI version, the macOS version, the arm's JSON and the settings file, every renderer string of the three legs, the wall times and their shares, the denial lines, and a result per rule G-a to G-e. `gate_gpu.py status <arm>` exits 0 only when the newest row of that arm passed and its four hashes are current. The script changes no settings file. Its self-test runs the comparison on stored sample outputs, one passing set and one failing set per rule, and launches no session. Rule G-d carries rubric A25 and the 110% decision of rubric A33, and rule G-e rubric A24. `gate_gpu.py run <arm> --mode account` runs the one leg of section 3.10 and applies rules G-a and G-c. In that mode the row also lists the files that `gate.sh` added or changed under the bench account's home folder and its system temp folder.

### S24 schedule.py

Section 3.7. `schedule.py run <round> <block>` walks `order/<round>.json`. Before each replicate group it checks `gate_gpu.py status` for every arm of the group, the login with `claude auth status --json`, and the window's remaining capacity. It calls `run_agent.py` once per row and reads its exit code. On a usage-limit void it waits until the reset time plus 5 minutes, then launches the rerun first. On a weekly limit, an auth void, a failed gate or `overageEnabled` true it prints the reason and exits with code 4. It keeps `log/usage.csv` and applies the capacity rule. `schedule.py plan <round> <block>` prints the groups, their weights and the windows they would take at the current capacity, and launches nothing. The script holds the lock only through S05. Its self-test feeds it recorded exit codes and stream lines, with a fake clock. It schedules a carrier run of rubric A17 or A23 as an N1 launch of weight 1, together with the F1 that it carries. It schedules the third runs of block J and the extra-run groups of rubric A30 as section 3.7 states, and it refuses to start without `log/run-mode.json`.

### S25 provision.py

Sections 3.4 and 3.10. It is the only script that uses the network, and only for the URLs of `binaries.json` and the skills archives of pinned commits. It never runs a tool's own command.

- `provision.py binary fetch <name>` downloads one entry with `curl --fail --location --proto =https` into `tools/_bin/<name>/`, records the size, the SHA-256 and the date, compares the hash with the entry's `digest` when it has one, and refuses to replace a file whose recorded hash differs. `binary record <name> <path>` records a file that is already on the Mac, for the `ffmpeg` and `ffprobe` of `$BENCH_PATH`.
- `provision.py lock install <arm>` checks the lockfile's SHA-256 against `install.lockfile_sha256` and the integrity of each package in `install.integrity`. It refuses an `install.cmd` that is not `npm ci` or `cargo install --locked` with an exact `--version`. Then it runs that one command in `install.cwd` with the environment of `sandbox.env`, with the two offline variables left out, appends the output to `arms/<arm>.setup.log`, and runs `npm audit signatures` for an npm arm.
- `provision.py skills snapshot <arm>` fetches the archive of `skills.repo` at `skills.commit`, keeps only `skills.path`, and writes it to `skills/<arm>/<commit>/` with a tree hash: the SHA-256 over the sorted lines of path and file hash. With `skills.from_package` it copies the folder out of the installed package in place of a fetch. `skills install <arm> <template dir>` copies the snapshot to `<template dir>/.claude/skills/` and refuses a target that is not under `templates/`.
- `provision.py home-watch start|check` lists the names and modification times under the owner's `~/.claude`, `~/.agents` and `~/.codex`, reads no file there, and exits 5 when `check` finds a difference.
- `provision.py verify [<arm>]` hashes every binary, lockfile, skills tree and template manifest again and exits 5 on a difference.
- `provision.py teardown plan` and `provision.py teardown trash`: the teardown of section 3.10. `plan` requires that `report.py verify-artifacts` passes, and writes `log/teardown.json`. `trash` restores the write permission of each listed path, moves it to the Trash with `/usr/bin/trash`, and deletes nothing. It refuses a path that is not on the list, and a path that an `artifacts.json` names.

Its self-test uses `file://` URLs, local folders and a fake install command, and it touches no network.

## 8. Blinding pipeline, S19

`blind.py make <session>` builds one session's clips. The owner does not run it and does not see `review/<session>/` until it has ended (rubric 4.2). It builds clips for five arms, which is the "5 arms" column of rubric 4.5 (rubric A26). Session 3 holds at most 36 clips, since N7 runs at Sonnet low only (rubric A31).

| Session | Clips |
|---|---|
| 1 | Each arm's `ref-render/master.mp4`, 60 s |
| 2 | Run 1 of block A per arm, or the lowest-numbered run that passes the gate, 60 s. One hidden repeat of one clip, drawn at random |
| 3 | Every N7 run that passes its gate, as frames 1260 to 1559. Every N8 run that passes, as frames 900 to 1259. Four hidden repeats. Two unblinded base views, named `BASE-N7` and `BASE-N8`, cut from the Remotion reference render and played before their group |
| 4 | Per arm, one N3 run and one N4 run drawn at random among those the script passed. N3 as frames 270 to 509, N4 as frames 480 to 719 |

Steps for each clip:

1. Cut by decoding, frame-exact, with `trim` and `atrim`.
2. Measure integrated loudness `L` and true peak `P` of the cut. The gain is `g = -16.0 - L`. If `P + g > -1.5`, the gain is `-1.5 - P` and the clip is marked peak-limited.
3. Encode once: `-c:v libx264 -preset slow -crf 12 -profile:v high -pix_fmt yuv420p -vf scale=1080:1920:flags=lanczos,fps=30 -c:a aac -b:a 256k -ar 48000 -ac 2 -af volume=<g>dB -map_metadata -1 -map_chapters -1 -fflags +bitexact -flags:v +bitexact -flags:a +bitexact -movflags +faststart`.
4. Measure the loudness again and store it. It must be -16.0 within 0.5 LU unless the clip is peak-limited.
5. Name the file with 4 capital letters drawn with Python's `secrets` module. Set one modification time on every file.

Then, for the session:

6. Draw the play order with `secrets.SystemRandom`. Draw again until every hidden repeat is 3 or more places from its twin. Session 3 plays all N7 clips, then all N8 clips, each group in random order. Every clip there is a Sonnet low run (rubric A31).
7. Write the key to `docs/bench/sealed/<session>.key.json`: per label the arm, the run id, the kind (clip, repeat or base), the twin, the source's SHA-256, the gain and the loudness after; and the play order. Print the key's SHA-256 and nothing else.
8. Write the sheet `docs/bench/review/<session>.csv`. Line 1 is `# key sha256: <hash>`. Line 2 is `# device:`. Lines 3 and 4 are `# start: <ISO time>` and `# end: <ISO time>`, filled by the owner. `open` refuses them blank and records the 4.5 length and break rules. Then the header and one row per label in play order, with every score field blank.

Sheet columns: session 1 `label,text_layout,motion,sound,base`; session 2 `label,verdict,pacing,motion,sound,meaning,defects,notes,tool_guess`; session 3 `label,seen_at_speed,accept,fault_hole,fault_edge_clip,fault_snap_jitter,fault_sound,fault_other`; session 4 `label,done_as_written,sound_wrong`.

`blind.py open <session>` refuses to read the key unless the sheet is committed in git, has no blank score field and its first line matches the key's hash. It then joins labels to arms and applies rubric 4.6: the hidden-repeat checks, the "not blind" rule for 4 or more right tool guesses, and the session 4 audit.

## 9. Sealed ids for script scoring, S20

Rubric 8.4 asks that block H, block K and the artifact rules of section 3 are scored without arm names.

- `seal_ids.py seal <batch> <list of files>` copies each file to `sealed-work/<batch>/<id>.<ext>`, with `<id>` being `x` and 8 hex digits from `secrets`. For each id it writes `sealed-work/<batch>/<id>.arm.json`, a copy of the arm's JSON reduced to what scorers need (boxes, colours, viewport, patches' frame data) and with the arm's name, version and commands removed. The key goes to `docs/bench/sealed/<batch>.key.json`, and the script prints only its SHA-256.
- S09, S10, S12, S16 and S18 run on ids. The analyst commits their tables keyed by id.
- `seal_ids.py open <batch>` refuses to read the key unless those tables are committed. For a batch that holds agent runs it also refuses unless `log/scope-marks.csv` is committed with a mark for every Bash command on the `scope_list` of those runs (rubric A10). It then writes the same tables keyed by arm and run.
- Blocks G and I are not blind, because their commands and outputs name the tool. The report says so.

## Setup record, 2026-11-23

- Tesseract 5.5.4 is installed with Homebrew, not under `tools/_scorer/`: a known exception to rubric A33, approved by the owner on 2026-11-23. The formulae it added are listed in `$BENCH/log/brew-added.txt`, and teardown runs `brew uninstall` on exactly that list. The language data stays under the bench: `tools/_scorer/tessdata/eng.traineddata` from `tessdata_best` commit `e12c65a915945e4c28e237a9b52bc4a8f39a0cec`, sha256 `8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba`. Scripts set `TESSDATA_PREFIX` to that folder.
- The scripts' uv environment is `$BENCH/scripts/` with `UV_CACHE_DIR=$BENCH/tools/_scorer/uv-cache`: Python 3.14.6, numpy, Pillow, opencv-python-headless, fonttools[woff], uharfbuzz, locked in `scripts/uv.lock`. uv is 0.5.9.
