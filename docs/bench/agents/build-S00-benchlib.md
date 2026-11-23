# Builder: S00 benchlib

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: first and alone. Every other builder imports its output
- source: generated from `docs/bench/harness.md`, section 7, S00. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/benchlib/` (a package: `__init__.py` and one module per name before the dot, for example `spec.py`, `media.py`, `ocr.py`), and test inputs under `scripts/testdata/S00/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- You are writing the shared library. Every other script will import it, so keep each function's name, arguments and return value exactly as the spec states, and give each one a docstring.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/benchlib/selftest.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md` from the line `<!-- film.md:begin -->` to `<!-- film.md:end -->`, for the block names and formats your loaders must read. `~/git/movas/docs/bench/rubric.md`, amendments A1, A3 and A7.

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
- `record.sha256(path)`, `record.load(run_dir)`, `record.save(run_dir, obj)`, `lock.held(path)` as a context manager on `log/busy.lock`, `machine.gate()` and `machine.state()` as in section 4 step 5.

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

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
