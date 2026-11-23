# Builder: S18 determinism.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S18. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/determinism.py`, and test inputs under `scripts/testdata/S18/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/determinism.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md` section 2.8, with amendments A13 and A14.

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

Block K, rubric 2.8. It renders what each cell needs (K1 three no-cache masters, K2 one worker and default workers, K3 each scene alone and the whole film, K4 cached and no-cache after each patch), then compares pairs per scene: decoded `framemd5` for the strict reading, `vis.psnr_frames` under 50 dB for the tolerant reading, and the file md5. It assigns the class of 2.8 from the tolerant reading: identical, noise (1 or 2 frames in a scene), differs (3 or more), leak (10 or more in a row). Where the arm has a raw-hash flag it compares those hashes as well and says so. Every render uses the arm's own default threading, and each row states the thread count per encoder process and the number of encoder processes (rubric A14).

K4 pass, by rubric A13: `k4.pass_n1` and `k4.pass_n3` are true when the cached render of the patched source is in class identical or noise against the no-cache render of the same source. `k4.pass` is true when both are. `k4.s4_pass` is true when S4 holds at most 2 differing frames in both comparisons. An arm with no incremental render is compared the same way, on two full renders. `determinism.py compare <a> <b>` gives the class of one pair of files, for the G5 rule of S15.

## Sections of the driver's spec that your script implements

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

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
