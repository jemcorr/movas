# Builder: S25 provision.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S25. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/provision.py`, and test inputs under `scripts/testdata/S25/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A28. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/provision.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, amendment A27.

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

Section 3.4. It is the only script that uses the network, and only for the URLs of `binaries.json` and the skills archives of pinned commits. It never runs a tool's own command.

- `provision.py binary fetch <name>` downloads one entry with `curl --fail --location --proto =https` into `tools/_bin/<name>/`, records the size, the SHA-256 and the date, compares the hash with the entry's `digest` when it has one, and refuses to replace a file whose recorded hash differs. `binary record <name> <path>` records a file that is already on the Mac, for the `ffmpeg` and `ffprobe` of `$BENCH_PATH`.
- `provision.py lock install <arm>` checks the lockfile's SHA-256 against `install.lockfile_sha256` and the integrity of each package in `install.integrity`. It refuses an `install.cmd` that is not `npm ci` or `cargo install --locked` with an exact `--version`. Then it runs that one command in `install.cwd` with the environment of `sandbox.env`, with the two offline variables left out, appends the output to `arms/<arm>.setup.log`, and runs `npm audit signatures` for an npm arm.
- `provision.py skills snapshot <arm>` fetches the archive of `skills.repo` at `skills.commit`, keeps only `skills.path`, and writes it to `skills/<arm>/<commit>/` with a tree hash: the SHA-256 over the sorted lines of path and file hash. With `skills.from_package` it copies the folder out of the installed package in place of a fetch. `skills install <arm> <template dir>` copies the snapshot to `<template dir>/.claude/skills/` and refuses a target that is not under `templates/`.
- `provision.py home-watch start|check` lists the names and modification times under the owner's `~/.claude`, `~/.agents` and `~/.codex`, reads no file there, and exits 5 when `check` finds a difference.
- `provision.py verify [<arm>]` hashes every binary, lockfile, skills tree and template manifest again and exits 5 on a difference.

Its self-test uses `file://` URLs, local folders and a fake install command, and it touches no network.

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
- A step by hand, outside any agent session, is listed in `arms.md` as "outside the sandbox" with its command. Known cases: Homebrew packages, Tesseract, `srt`, the `git archive` out of the movas repository, and the copy of movas's `vendor/`.
- When setup ends, S04 hashes the templates. From then on only the run settings of 3.3 apply to that arm, and no registry is reachable.
- Before each block, `provision.py verify` hashes every binary, lockfile, skills tree and template manifest again and stops on a difference. The audits ask for this, because no tool checks its own downloads.
- Rubric A27 records the rules of this section as five departures from a tool's official quick start. The analyst writes each departure of an arm into its JSON under `departures`, with the official step it replaces. He writes each command that the prompt's "Your tool" part names under `prompt_commands`, with the skill line that suggests it. `freeze.py arms` refuses an arm without them, and `arms.md` prints both lists.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
