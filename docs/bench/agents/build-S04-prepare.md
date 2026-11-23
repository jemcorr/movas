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
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/prepare.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, amendments A12, A24, A27 and A33.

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

`prepare.py template <arm> <empty|ref>` writes the template's manifest and checks that it holds `assets/` with a matching manifest, `FILM.md` equal to the frozen `film.md`, no symlink, and the tool's docs or skill at the hash in the arm JSON. The template check also fails when the template's project settings hold `hooks`, `apiKeyHelper`, or an `env` name that starts with `ANTHROPIC_` or `CLAUDE_`, or when the tree hash of its `.claude/skills/` differs from the arm's snapshot in `skills/<arm>/`. `prepare.py clone <run id>` is step 2 of section 4. `prepare.py settings <folder> --arm <arm> --phase run|setup --out <file>` writes the settings file of section 3.3 or 3.4 with absolute paths, sorted keys and 2-space indent, and stops when a read root lies under a path that one of its deny rules names. `--arm none` leaves the arm's install out, for the smoke test and the steal rerun. `--format srt` writes the same policy as `srt-settings.json`, with the key names that setup recorded in `bench-path.json`. `clone` makes `home/` and `tmp/` with mode 0700, clones the arm's `run_caches` into `home/`, and calls `settings` with `--phase run`. `prepare.py render-folder <tree or tar> --arm <arm> --out <folder>` makes the same three folders for a scripted render and writes its `srt-settings.json`. `prepare.py env-check <arm> <folder>` prints the failures of `sandbox.env_check` and exits 0 only when there are none. `prepare.py warm <arm>` brings `templates/<arm>/ref/` to the warm state of rubric A12 before its manifest is written: one no-cache master render and one half-size preview render of the untouched reference cut, each through `sandbox.wrap`, with the commands, the wall times and the output hashes in `templates/<arm>/ref.warm.json`. `template <arm> ref` fails without that file. `template <arm> empty` fails when the template holds an `out/` folder, since block A starts with no render. In the account mode `settings` writes `sandbox.enabled` as false and keeps the `permissions` block, `--format srt` is not used, and `prepare.py lock-tree <folder>` and `unlock-tree <folder>` take and restore the write permission of a folder (section 3.10). Rubric: 1.4 rule 4, 7.1, A12, A24, A33.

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
