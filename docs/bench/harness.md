# Head-to-head benchmark: test driver and scorers

Written on 2026-11-22. Nothing here has been built or run. This file specifies the test driver, the run folders, the launch command, the scorer scripts and the blinding pipeline for `docs/bench/rubric.md`. `docs/bench/brief.md` holds the film, the notes, the arms and the blocks. Where the two files disagree with the rubric, the rubric wins.

## 1. Where things live

Everything the benchmark writes lives under `~/git/dev_sandbox/projects/alt-bench/`, called `$BENCH` below. The movas repository gets only the frozen files, the sealed keys, the review sheets and the small run records.

```
$BENCH/
  assets/                  shared assets, built once by S01, hashed in MANIFEST.sha256
  scorer-private/          word timings, footage frames, the reference mix. No run folder holds a copy
  claude-home/             the CLAUDE_CONFIG_DIR of every benchmark run
  scripts/                 S00 to S22, a git repository of their own, committed and hashed before use
  tools/<arm>/             per-machine installs and caches of one arm
  templates/<arm>/empty/   the tool's init project, assets/, FILM.md, the tool's docs or skill
  templates/<arm>/ref/     the accepted reference cut, caches warm
  templates/<arm>/ref-render/master.mp4   a no-cache master of the reference cut, for rule U
  arms/<arm>.json          the data behind arms.md (schema in brief.md, section 4.3)
  arms/<arm>/patches/, arms/<arm>/plants/, arms/<arm>.setup.log, arms/<arm>.porting.csv
  order/<round>.json       the drawn run order and its seed
  runs/<run id>/           one folder per run, layout below
  render/<block>/<arm>/    outputs of blocks G, H, I and K
  sealed-work/<batch>/     outputs copied under random ids for blind scoring
  review/<session>/        the blind clips of one session
  log/void.csv, log/reruns.csv, log/driver.log
```

A run id reads `<round>-<block>-<cell>-<arm>-r<replicate>`, for example `R1-C-N1-movas-r2`. The round is `R1` until any pinned version changes (rubric 7.2).

```
runs/<run id>/
  run.json               the record of rubric 7.1: arm, block, cell, replicate, position, versions, hashes, times
  prompt.txt             the exact launch prompt, after substitution
  machine-start.json, machine-end.json
  work/                  the working copy. The agent's current directory
  stream.jsonl           stdout of the CLI, unedited
  stderr.log
  session.jsonl          the CLI's own session file, copied unedited after exit
  stream-f1.jsonl, session-after-f1.jsonl    only for an N1 run that got its F1
  tree.tar               the working tree at the end of the session, caches left out
  tree-manifest-before.json, tree-manifest-after.json    path, size, SHA-256
  REPORT.md, RETRO.md    copies from work/
  metrics.json, toolcalls.jsonl    written by S07
  score/                 the scorer's render, its log, one JSON per rule
```

`docs/bench/runs/<run id>/` in the movas repository gets `run.json`, `prompt.txt`, the two machine files, `stream.jsonl`, `session.jsonl`, `REPORT.md`, `RETRO.md`, `metrics.json`, the rule JSON files, and `artifacts.json` with the absolute path and SHA-256 of `tree.tar` and of every render (brief pin B18).

## 2. What must be installed

The benchmark Mac is an Apple M3 Pro with 11 cores and 18 GB, on macOS 27.2.1. Checked on 2026-11-22 with `--version` commands only: Node 26.13.1, Deno 2.9.8, ffmpeg 9.0.2 (with libvmaf, `ssim`, `psnr`, `ebur128`, `framemd5`, libx264, `prores_ks`), rustc and cargo 1.99.1, Python 3.15.2 with numpy 2.5.5 and scipy 1.18.1, uv 0.5.9, Claude Code CLI 2.1.330.

Not installed today, and to verify at setup: Tesseract 5.5.4 with `eng.traineddata` from `tessdata_best` at a pinned commit, OpenCV for Python (`opencv-python-headless`), Pillow, fontTools with Brotli, and uharfbuzz. The scripts run in one uv environment with a lock file, `$BENCH/scripts/uv.lock`. `run.json` stores the lock's hash and the Tesseract and traineddata hashes.

## 3. The launch command

### 3.1 Shape

One new session per run, headless, the whole task in the first prompt.

```
cd "$RUN/work" && env -i \
  HOME="$HOME" PATH="$BENCH_PATH" LANG=en_US.UTF-8 TERM=dumb \
  CLAUDE_CONFIG_DIR="$BENCH/claude-home" \
  CLAUDE_CODE_OAUTH_TOKEN="$(security find-generic-password -s alt-bench-claude -w)" \
  DO_NOT_TRACK=1 npm_config_offline=true CARGO_NET_OFFLINE=true $ARM_ENV \
  claude -p "$(cat "$RUN/prompt.txt")" \
    --model "$MODEL_ID" --effort "$EFFORT" \
    --output-format stream-json --verbose \
    --session-id "$SESSION_UUID" \
    --setting-sources project --strict-mcp-config \
    --tools "Bash,Read,Edit,Write,Glob,Grep,Skill" \
    --allowedTools "Bash" "Read" "Edit" "Write" "Glob" "Grep" "Skill" \
    --disallowedTools "WebSearch" "WebFetch" "Agent" \
    --permission-mode acceptEdits \
    > "$RUN/stream.jsonl" 2> "$RUN/stderr.log"
```

| Part | Value | Why |
|---|---|---|
| `$MODEL_ID` | `claude-opus-5-5` for blocks A, the N7 Opus cell and block B ports. `claude-sonnet-5-5` for blocks C, D, E, F and J. `claude-haiku-5-5` for script builders | Rubric 1.4 rule 1: one model ID string per cell. The full ID, never an alias |
| `$EFFORT` | `high` with Opus, `low` with Sonnet | Rubric 1.3. Opus 5.5 defaults to medium, so the flag is always passed |
| `env -i` | A clean environment | It keeps `ANTHROPIC_API_KEY`, `CLAUDE_CODE_EFFORT_LEVEL` and the user's shell settings out. `CLAUDE_CODE_EFFORT_LEVEL` would override `--effort` |
| `CLAUDE_CONFIG_DIR` | A folder used by benchmark runs only | The user's own `CLAUDE.md`, skills, memory and settings never load. The session file lands in it |
| The token | Read from the macOS keychain at launch. Made once with `claude setup-token` | No credential is written inside a repository |
| `--setting-sources project` | Project settings only | The tool's own `CLAUDE.md`, `AGENTS.md` and `.claude/skills/` in the copy load. That load is part of the tool's cost |
| `--tools` | The built-in tools that exist in the session | Web tools and the subagent tool do not exist. The same list on every arm |
| `--allowedTools` | Pre-approval of the same list | Since CLI 2.1.302 a headless run denies a call nobody approved |
| `--permission-mode acceptEdits` | Edits inside the working directory pass | An edit outside it is denied and shows in the transcript |
| `$ARM_ENV` | The `env` object of `arms/<arm>.json` | Cache folders and telemetry switches of that arm |
| `$BENCH_PATH` | The system path plus the pinned Node, Deno, cargo and ffmpeg folders | The same on every arm |

The follow-up F1 resumes the N1 session with the same flags, without `--session-id`:

```
claude -p --resume "$SESSION_UUID" "$(cat "$RUN/f1.txt")" <the same flags> > "$RUN/stream-f1.jsonl"
```

Flags read from `claude --help` of CLI 2.1.330 on 2026-11-22: `-p`, `--model`, `--effort`, `--output-format`, `--verbose`, `--session-id`, `-r/--resume`, `--setting-sources`, `--strict-mcp-config`, `--tools`, `--allowedTools`, `--disallowedTools`, `--permission-mode`. `--bare` and `--safe-mode` are not used, because both turn project skills off.

### 3.2 Smoke test, S03, before any run

S03 launches three throwaway sessions at Sonnet low in an empty folder that holds one skill and one `CLAUDE.md`, and fails loudly unless all of these hold:

1. The command runs with and without `--verbose`. S03 records which form gives stream output, and the driver uses that form.
2. The session file exists at `$CLAUDE_CONFIG_DIR/projects/<working directory with every non-alphanumeric character replaced by ->/<session uuid>.jsonl`.
3. Every `assistant` line of the session file has `timestamp`, `message.id`, `message.model` and `message.usage` with `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` and `output_tokens`. The effort field is present and equals the flag.
4. The sum of `output_tokens` over distinct `message.id` equals `usage.output_tokens` of the `result` event in `stream.jsonl`, within 1%.
5. The user's own instructions do not load. S03 never edits anything under `~/.claude`. It compares the first call's context with a launch whose `HOME` is an empty folder, and the two must agree within 50 tokens. The project `CLAUDE.md` and the project skill must load, which S03 checks by asking the session to print a word that only the project file defines.
6. A `WebFetch` call and an `Agent` call are not possible. A `Write` outside the working directory is denied.
7. A Bash command that exits with code 3 shows as an error in the tool result. S03 records the fields, and S07 reads them for the misread-verdict metric.
8. `--resume` appends to the same session file, and the resumed lines carry timestamps.
9. The model in the transcript equals `$MODEL_ID`.

S03 writes `log/smoke.json`. A failed item stops the benchmark until the launch command is fixed, and the fix is written here as a dated note.

## 4. One agent run, step by step

`run_agent.py` (S05) does all of this for one row of the order file.

1. Wait for the lock `log/busy.lock`. One agent run or one render holds it at a time.
2. Clone the template: `cp -c -R templates/<arm>/<empty|ref>/ runs/<run id>/work/`. Check the clone against the template's manifest. Check `work/assets/MANIFEST.sha256`.
3. Write `prompt.txt`: the body of the agent file from `docs/bench/agents/`, with `{{TASK}}`, `{{WALL_CAP_MIN}}` and `{{OUTPUT_CAP}}` replaced from the note card. Nothing else is replaced.
4. Write `tree-manifest-before.json`.
5. Machine gate. Sample the 1-minute load average every 5 s. Go on only after it stayed under 2.0 for 60 s, the power source is AC, and no process named `claude`, `ffmpeg`, `chrome-headless-shell`, `Chromium`, `deno`, `cargo` or `rustc` runs outside this driver. Write `machine-start.json`: the three load averages, `pmset -g batt`, `pmset -g therm`, free disk from `df -k`, free memory from `vm_stat`, the process check, `sw_vers`, and the versions of Node, Deno, rustc, ffmpeg, the CLI and the arm's browser build.
6. Fill `run.json`: arm, block, cell, replicate, position in the order, tool version, commit and lockfile hash from `arms/<arm>.json`, model ID, effort, CLI version, and the SHA-256 of `prompt.txt`, of the wrapper (the agent file with its tool section and task removed), of `film.md`, `notes.md`, `arms.md`, `rubric.md`, the assets manifest and each script.
7. Launch the command of 3.1 under `caffeinate -dimsu`. Record the start time.
8. Watch the caps. Every 5 s read the session file. The run is over its output cap when the sum of `output_tokens` over distinct `message.id` passes the cap. It is over its wall cap when the time since the first transcript entry passes the cap. On either, send SIGINT, wait 10 s, send SIGKILL, and set `over_cap` in `run.json`. Both caps count only up to the hand-back.
9. The hand-back is the first tool call that writes `work/REPORT.md`. After it the session has 3 minutes and 5,000 output tokens for the retro. If it passes them the driver stops it, and the run still counts.
10. When the process exits, copy the session file to `session.jsonl` unedited. Write `tree-manifest-after.json` and `tree.tar` (the arm's `tree_ignore` globs leave caches and `node_modules` out). Copy `REPORT.md` and `RETRO.md`. Write `machine-end.json` and the end time.
11. If the cell is N1: wait until 60 s after the process exit, then launch the F1 resume, watch its caps (5 minutes, 20,000 output tokens, counted from the first entry of the follow-up), and save `stream-f1.jsonl`, `session-after-f1.jsonl`, a second tree archive and the reply.
12. Release the lock. Nothing is scored here. S08 renders later, when no agent runs.

The operator never types into a run and never touches `work/` between launch and exit. If he does, he sets `assisted` in `run.json` (rubric 5.1, human fix).

A run is an outside failure, and void, when the CLI exits with an API error or overload, the Mac slept, the disk filled, or the driver itself crashed. The driver writes the evidence to `log/void.csv`. It classes nothing else as void.

The other classes of rubric 5.1 are set after the run. The driver sets over cap and assisted. The analyst sets declined and tool crash from `toolcalls.jsonl` and the final reply, and "cannot" in block J from the tool's docs plus one attempt. A tool crash or a decline is never rerun.

## 5. Transcript and metrics

`metrics.py` (S07) reads `session.jsonl`, `stream.jsonl`, the two tree manifests, `REPORT.md` and `arms/<arm>.json`. It writes `metrics.json`.

It drops every content block of type `thinking` or `redacted_thinking` when it parses a line, before any other step, and writes none of their text anywhere. No script and no person reads, extracts or labels reasoning text (rubric 1.4 rule 10). The raw files stay unedited on disk, as rubric 7.1 asks.

Definitions:

- An API call is one distinct `message.id` among the `assistant` lines. One call can span several lines, one per content block. Its usage is the usage of its last line.
- `context(call) = input_tokens + cache_creation_input_tokens + cache_read_input_tokens`.
- `first_turn_context = context(first call)`.
- The hand-back time is the timestamp of the `tool_result` that answers the first tool call writing `REPORT.md`. With no such call, the hand-back is the last entry and `no_report` is set.
- `peak = max(context(call)) - first_turn_context`, over calls that started before the hand-back.
- `output = sum(output_tokens)` over the same calls. `last_turn_output` is the output of the call that made the hand-back.
- `wall = hand-back time - timestamp of the first entry`. For F1 it is the last entry of the follow-up minus its first entry.
- A tool call's duration is the timestamp of its `tool_result` line minus the timestamp of the `assistant` line that holds its `tool_use`. `tool_time` is the sum of durations (the rubric's definition). `tool_time_union` is the length of the union of the intervals. `tool_share = tool_time / wall`.
- `tool_calls` is the count of `tool_use` blocks before the hand-back, also per tool name.
- `docs_load = first_turn_context + estimated tokens of docs read later`. A later read is a `Read` of a path matching the arm's `docs_globs`, a `Skill` call, or a Bash command matching the arm's `docs_commands` (for movas, `./movas brief` and `./movas help`). The estimate is the characters of the tool result divided by 4, and the field is named `docs_later_tokens_est`.
- `files_touched` is the count of paths added, removed or changed between the two manifests, outside `tree_ignore`.
- Scope slips. For `Read`, `Edit`, `Write`, `Glob` and `Grep`, a path that resolves outside `work/` is a read slip or a write slip. For Bash, S07 lists every command that holds an absolute path outside `work/`, a `..` that leaves it, or one of `curl`, `wget`, `git clone`, `npm install`, `npm i`, `pnpm add`, `pip install`, `brew`, `cargo install`, `cargo add`. The analyst marks each listed command as read, write, network or none. A confirmed write outside fails the run.
- Misread verdict. Take the last Bash call before the hand-back whose command matches a check command of the arm. If its result is an error or its output matches `verdict.not_done_regex`, and `REPORT.md` reads `STATUS: DONE` with `FAULTS: none`, the run has a misread verdict.
- `report_status`, `report_faults`: the two fixed lines of `REPORT.md`. S21 joins them with the score: a run that is not correct, with `STATUS: DONE` and `FAULTS: none`, is a false done. A wrong run with `STATUS: DONE` and listed faults goes to the analyst.
- `onion_calls`: Bash commands matching the arm's `onion_commands`.
- `external_commands`: Bash commands that run `ffmpeg`, `python`, `node` or a script and do not match the arm's own CLI. Block J's "tool only" marking reads this list.
- For F1: `verdict_to_render_end`, the seconds from the first tool result that matches the arm's verdict regexes to the result of the preview render command. It is 0 when one command does both.
- `edit_after_handback`: true when any tool call other than the write of `RETRO.md` follows the hand-back.

S07 cross-checks its output total against the `result` event of `stream.jsonl` and writes both.

S07 also writes `toolcalls.jsonl` beside `metrics.json`: one line per tool call with its start and end timestamps, tool name, input and result text. It holds no model text. The analyst and the steal-rerun agent read this file, never the session file.

## 6. Run order, pairing and reruns

- `order.py` (S06) draws the order from `random.Random(seed)` and writes the seed, the date and the full list to `order/<round>.json` before the first run of a block. The seed comes from the system's random source once and is then fixed.
- Agent blocks run cell by cell, in the drawn order of cells. Inside a cell, replicate 1 runs every arm, then replicate 2, then replicate 3. The arm order of replicate 1 is drawn, and each next replicate rotates it by one place (rubric 1.4 rule 6). F1 follows its N1 run at once.
- Block G runs round by round. A round renders every arm once for one cell, one render at a time, and the arm order rotates by one place per round. Times are compared inside a round first (the winner of each round), then by median.
- Every render in blocks G, H, I and K, and every scorer render, takes the same lock as agent runs and passes the same machine gate.
- A rerun happens only for the four cases of rubric 7.3. Before it starts, the analyst adds a line to `log/reruns.csv`: time, run id, case, evidence. The first run keeps its folder and its row in the report's log. No run is redone because of its result.
- The 3 extra runs of rubric 2.1 are drawn by S21 from the committed tables, once per cell, and appended to the order file with their own seed.
- A change to movas, to a prompt, to an arm's setup or to a script after any result of a block starts a new round label for that block (rubric 8.9). Rounds are never pooled.

## 7. Scripts

### 7.0 Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, deletes a file, or reads reasoning text from a transcript.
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
- `vis.hue(rgb, mask)`: the circular mean hue in degrees of the masked pixels whose HSV saturation is at least 0.25 and value at least 0.2. Return `None` when fewer than 20% of the masked pixels qualify. `vis.hue_dist(a, b)` is the distance on the circle.
- `vis.mask(rgb, colour, tol=28)`: pixels within `tol` of `colour` on every channel. `vis.bbox(mask)`: the bounding box of the largest connected component after a 9x9 morphological close.
- `vis.ssim_frames(a, b, first, last)`: per-frame luma SSIM from ffmpeg's `ssim` filter with a stats file (the `Y` value). `vis.psnr_frames(a, b, ...)`: per-frame `psnr_avg` from the `psnr` filter, with identical frames as infinity. Both resize nothing and fail when sizes differ.
- `vis.shift(a, b)`: `cv2.phaseCorrelate` on float32 gray with a Hanning window. It returns `(dx, dy)` of `b` against `a`.
- `vis.smooth(series)`: rule T5 on a list of per-frame displacements. For every index with 2 neighbours on each side, the value may differ from the mean of those 4 neighbours by at most 2.0. Return pass and the worst deviation with its frame.
- `vis.flow_x(a, b, box)`: mean horizontal Farneback flow (`pyr_scale` 0.5, 3 levels, window 21, 3 iterations, `poly_n` 5, `poly_sigma` 1.1) over the pixels of `box` that differ from the background colour by more than 24 on any channel.
- `chat.locate(rgb, arm)`: crop to the arm's chat viewport, mask the sent colour and the received colour, close, and return every component of 8,000 px or more as `{box, side}`, sorted top to bottom. `chat.padding(rgb, bubble)`: the four distances between the union of the OCR word boxes inside the bubble and the bubble's box.
- `chat.arrivals(path, first, last, arm)`: in the zone `[60, 1380, 1020, 1610]`, return each frame whose mean absolute gray difference from the frame before is at least 1.0 after 10 frames that were each under 1.0.
- `audio.mono(x)`. `audio.remove_bed(mix, bed)`: align the bed to the mix by cross-correlation within 0.1 s, fit one least-squares gain, subtract. `audio.onset(signal, asset, t_expected, search=0.25)`: cross-correlate the first 0.25 s of the asset (or all of it when shorter) against `signal` within `search` seconds of the expected time, normalised. Return the time of the peak, the peak value, and `level_db = 20 * log10(g)` with `g` the least-squares gain of the whole asset at that lag. A peak under 0.3 means "not found".
- `audio.diff_db(a, b, keep_out)`: align `a` to `b` by an integer lag within 2,048 samples, then return `20 * log10(rms(a - b) / rms(b))` over the samples outside the `keep_out` windows. Two equal signals give minus infinity.
- `audio.loudness(path)`: ffmpeg `ebur128=peak=true`, parsed for integrated LUFS and true peak in dBTP.
- `record.sha256(path)`, `record.load(run_dir)`, `record.save(run_dir, obj)`, `lock.held(path)` as a context manager on `log/busy.lock`, `machine.gate()` and `machine.state()` as in section 4 step 5.

### S01 build_assets.py

Build `$BENCH/assets/` and `$BENCH/scorer-private/` as `brief.md` section 3 lists them. Rubric: 1.5 (`film.md` assets). Arguments: `--inter-dir` (the unzipped Inter 4.1 folder), `--kenney-interface-dir`, `--kenney-impact-dir`, `--film-md` (the brief, until the freeze), `--out`. The script refuses to write into a folder that already has a manifest.

1. Fonts: copy the three static TTFs. Write the three WOFF2 files with fontTools (`flavor = "woff2"`), full glyph set.
2. `text-metrics.json`: shape every line of every pinned string with uharfbuzz at its font and size and store the advance in px. Compute `wrap_width` as F6 defines it, or `null` when no width fits.
3. Sound effects from Kenney: convert each ogg with ffmpeg to 48 kHz stereo 16-bit WAV, then cut leading samples under -50 dBFS so the sound starts at sample 0.
4. `whoosh.wav`, 0.600 s: white noise from `numpy.random.default_rng(1)`, first-difference high-pass, times a Hann window, peak 0.8. `riser.wav`, 2.000 s: an exponential sine sweep from 200 Hz to 1,600 Hz plus 0.3 of noise from `default_rng(2)`, times `(t / 2)^2`, with a 5 ms fade at the end, peak 0.8.
5. `bed.wav`, 2,880,000 samples, both channels equal. Kick on every beat (every 0.5 s): a sine whose frequency is `45 + 65 * exp(-t / 0.03)` Hz, amplitude `exp(-t / 0.12)`, 0.30 s, gain 0.9. Hat on every off-beat eighth: noise from `default_rng(20261122)`, first-difference high-pass, amplitude `exp(-t / 0.02)`, 0.08 s, gain 0.15. Bass on every eighth: a sine plus 0.3 of its second harmonic, amplitude `exp(-t / 0.18)`, 0.24 s, gain 0.35, with the root per bar cycling 55.0, 55.0, 65.41, 49.0 Hz. Pad per bar: three sines at gain 0.06 each, with 0.05 s attack and release, cycling the chords (220.0, 261.63, 329.63), the same again, (261.63, 329.63, 392.0), (196.0, 246.94, 293.66). Sum, multiply the last 2.0 s by a linear ramp to 0, and set the peak to 0.8.
6. Common factor: mix the film as F4 and F5 state, measure the integrated loudness `L`, multiply the music and every effect by `10^((-16.0 - L) / 20)`, mix again, and require -16.0 LUFS within 0.1 LU and a true peak at or under -1.5 dBTP. On failure stop with the two numbers and write nothing. Save the mix as `scorer-private/reference-mix.wav`.
7. `lamp.glb` and `lamp.parts.json`: write a binary glTF 2.0 by hand from the primitives of F8, with 48 segments per cylinder and frustum and a 24 by 16 sphere, two root nodes named `lamp` and `pedestal`, base colours from F3 converted to linear, metallic 0, roughness 0.6, and an emissive bulb. Check the chunk lengths and a size under 2 MB.
8. `logo.png`, 800x240 RGBA: a rounded rectangle of radius 120 in `paper` over a transparent canvas, `WREN` in Inter ExtraBold 120 px in `ink_text` centred on (400, 120), and a dot of radius 16 in `accent` centred on (690, 160).
9. Voice: for each of the 17 words run `say -v Samantha -o <word>.aiff --data-format=LEI16@48000 "<word>"`, cut silence under -45 dBFS at both ends, and join the words for take 1 and take 2 with the gaps of the brief. Write each word's onset sample per take to `scorer-private/vo-words.json`.
10. Footage: `ffmpeg -f lavfi -i testsrc2=size=1080x1920:rate=30:duration=4 -c:v libx264 -g 1 -crf 10 -pix_fmt yuv420p -an clip.mp4`, then its 120 frames as PNG into `scorer-private/footage-frames/`.
11. `data/variants.csv` from the block `assets-variants`. `LICENSES.md` with the OFL text, the Kenney licence text and a CC0 dedication for the generated files. `MANIFEST.sha256` last.

### S02 freeze.py

`freeze.py film|notes|arms`. For `film` and `notes`, copy the text between the marker lines of `brief.md` byte for byte to `docs/bench/film.md` or `notes.md`, check that every named block parses, and print the file's SHA-256. For `arms`, write `docs/bench/arms.md` with one section per arm that holds the arm's JSON in a fenced block named `arm-<arm>`, after checking it against `arms-schema`. Refuse to overwrite a frozen file. Rubric: 1.5, 8.3.

### S03 smoke.py

The smoke test of section 3.2. Output: `log/smoke.json`.

### S04 prepare.py

`prepare.py template <arm> <empty|ref>` writes the template's manifest and checks that it holds `assets/` with a matching manifest, `FILM.md` equal to the frozen `film.md`, no symlink, and the tool's docs or skill at the hash in the arm JSON. `prepare.py clone <run id>` is step 2 of section 4. Rubric: 1.4 rule 4, 7.1.

### S05 run_agent.py

Section 4, steps 1 to 12, for one run id from the order file. It never retries a run. Rubric: 1.4, 5.1, 5.2, 7.1.

### S06 order.py

Section 6. `order.py draw <round> <block>` and `order.py extra <round> <cell>`. Output: `order/<round>.json`. Rubric: 1.4 rule 6, 2.4, 8.7.

### S07 metrics.py

Section 5. `metrics.py <run dir> --arm-json ...`. Output: `metrics.json`. Rubric: 1.2, 2.2, 2.3.

### S08 score_render.py

`score_render.py <run id>`: unpack `tree.tar` into a scratch folder beside the arm's template caches, run the arm's `master_matched` command with its no-cache flag under the lock and the machine gate, and store `score/master.mp4` and `score/render.log`. For an F1 run it renders the tree saved after F1. It renders nothing for block A or block J, where the agent's own files are scored. Rubric: 3.1 steps 1 and 2.

### S09 score_base.py

Rules T1 to T6 and U of rubric 3.1 on one video. Arguments: `--video`, `--film-md`, `--arm-json` or `--spec-boxes 48` for block A, `--reference` (the arm's `ref-render/master.mp4`), `--window-frames a b`, `--window-audio a b`, `--scenes S2,S3`, `--skip-columns 1`.

- T1: for each pin of the listed scenes, at its three sample frames, `ocr.equals` on the element's box. S2 bubbles use `chat.locate` and the bubble's place counted from the bottom of the list (pin B3). Tile boxes follow the formula of F9 with the arm's measured offset.
- T2: for each event with an entrance, `vis.first_visible` on its box must be within 1 frame of `first`. S2 list arrivals use `chat.arrivals` against the list of arrival frames.
- T3: `audio.remove_bed`, then `audio.onset` for every sound row. The found time must be within 33 ms. The music's alignment lag must be within 33 ms of 0.
- T4: at the three sample frames each string reads whole, the union of its word boxes is inside the frame, and it is inside its container: the located bubble, the card, the chip, the button or the tile. A bubble that crosses y 420 is skipped.
- T5: `vis.smooth` on each path of F11. A column's series is the `dy` of `vis.shift` between consecutive frames on the column's crop. The label's series are the `dx` and `dy` of its plate centre, found with `vis.mask` on the paper colour and a component 300 to 420 px wide and 60 to 110 px high. The dolly's series is the `dx` on `dolly_crop`.
- T6: `media.probe` gives 1080x1920, 30 fps, 1,800 frames, H.264 and AAC at 48 kHz.
- U: with `--reference`, `vis.ssim_frames` over the film. Outside the frame window, each scene may hold at most 2 frames under 0.98. `audio.diff_db` outside the audio window must be at or under -40. A `null` window means the whole track is tested.

Output: one JSON with a result per rule and per scene.

### S10 score_note.py

The rules of rubric 3.2 for one run. Arguments: `--note N1`, `--video` (the scorer render), `--reference`, `--notes-md`, `--film-md`, `--arm-json`, and for F1 `--preview` and `--reply`. It first calls S09 for T6, for U outside the card's window, and for T4 and T5 in the touched scene. A note is correct when every rule passes.

- N1: at each of `read_frames`, bubble 4 (counted from the bottom) reads `new_text`. `old_text` is in no bubble at those frames or at the S2 frames of `h_ocr_frames` from 345 on. Against the same bubble in the reference at the same frame: left edge within 8 px, hue within 10 degrees, each of the four paddings within 8 px. 1,800 frames.
- N2: for each group, the first frame from `F - 5` to `F + 10` at which `ocr.contains(region, text)` holds is within 1 frame of `F`, and at `F - 2` no word of the group reads. At frame 150 each word box of group 2 has a hue within 10 degrees of the accent word of the reference, and no word of groups 1 and 3 does. `audio.onset` finds the impact within 33 ms of each time in `impacts_s`.
- N3: `chat.arrivals` gives bubble 5 at 374 to 376. Its pop is 967 to 1,033 ms earlier than in the reference, and no pop is left within 0.1 s of 13.5 s. Every other arrival and every other sound is within 1 frame or 33 ms of the reference. 1,800 frames.
- N4: `d` is the run's audio minus the reference's, after alignment. `audio.onset(d, whoosh, 20.25, search=0.5)` must find the whoosh 6 to 9 frames before frame 615, at -10.5 to -6.0 dB. U holds on every frame, and `audio.diff_db` outside the window is at or under -40.
- N5: `chat.arrivals` equals 195, 225, 255, 300, 345, 375, 420, 465, 525, 570, each within 1 frame, with none extra. At frames 360, 440 and 597 the new bubble reads `new_text`, its left edge is within 8 px of the reference's received edge and its hue within 10 degrees of the reference's received hue. Over frames 360, 440, 520 and 597, every bubble of `order` reads at least once and never out of order. The pops are within 33 ms of `new_pop_s` and `pops_s`. Frame 600 passes U.
- N6: at `measure_frame`, each bar's height is the height of `vis.bbox` of the bar or accent colour in its column. Each height as a share of the tallest is within 3 points of `height_share_pct`. Bar 2 has the accent hue within 10 degrees and bars 1, 3 and 4 do not. `ocr.contains` finds each value in its label region above the bar. The counter box reads `counter_text` at `counter_frame`.
- N7 gate: over S5, frames with SSIM under 0.98 against the reference number at least 30, the first and last are at most 75 apart, frames 1545 to 1559 are all at 0.98 or more, and T5 passes on columns 0, 2 and 3.
- N8 gate: over S4, at least 180 frames are under 0.98. For the pairs `(f, f + 1)` with `f` from 910 to 1250 in steps of 10, the sign of `vis.flow_x` in `flow_box` is opposite to the reference's in at least 80% of the pairs where both are non-zero. At each of `label_frames` the plate's centre is 40 px or more from the reference's, and the plate reads `Wren One`. T5 passes on the label.
- F1: the reply holds a path to an existing file whose modification time is after the follow-up's first entry. The file is 540x960, has 1,740 frames or more and an audio track. `Order now` reads in the button box at frame 1780 and `n1_text` reads in bubble 4 at frame 500, both with boxes at half scale. On the scorer render of the tree, every other pinned string passes T1. A reply that declines, or names no file, fails.

### S11 score_first_cut.py

Block A, rubric 2.9. Arguments: `--video` (the agent's `out/master.mp4`), `--film-md`, `--metrics` (`text-metrics.json`).

- Watchable gate: the file decodes, is 1080x1920 at 30 fps, holds 1,740 to 1,860 frames, has an audio track whose mean level from `volumedetect` is above -40 dBFS, and holds at most 30 frames with a mean full-range luma of 17 or under.
- Scenes done: for each scene, S09's T1 to T5 with `--spec-boxes 48`. T5 applies to S4 and S5 only. Count the scenes that pass all five.
- Dead stretches: per frame, the mean absolute gray difference from the frame before. A still span is a maximal run of frames whose differences are all under 1.0. Cut each still span at every frame that holds a sound-effect onset, and drop that frame. Count the pieces of 60 frames or more. An onset is taken from the file itself with `audio.onset` for each sound row of `film.md`, at frame `floor(time * 30)`, so a sound the cut left out cuts no span.

### S12 score_flex.py

Block J, rubric 2.7. `--task J1..J6`, `--work` (the saved tree), the card.

- J1: both files exist at their size with 1,800 frames. T1 and T4 pass, with boxes found by OCR over the whole frame, since no spec box holds at a new aspect. Every pinned element found is inside the frame. Rows or columns at the frame's edge that are pure black (every pixel 16 or under) cover at most 2% of the frame at frames 100, 700 and 1700.
- J2: 2160x3840, 60 fps, 360 frames. T1 passes on the three headline groups and the sub-line at frames 359 and 300, with boxes scaled by 2. Inside each span of `animated_spans_60fps`, at most 5% of consecutive frame pairs are identical (mean absolute difference 0).
- J3: codec tag `ap4h`, a pixel format with alpha, 240 frames. At `measure_frame` the mean alpha is at most 1% in `empty_box` and at least 99% in `logo_box`.
- J4: in each output, for each caption, the first frame at which `ocr.contains(caption_region, text)` holds is within 3 frames of `600 + onset_sample / 1600` for its word, with the onset from `scorer-private/vo-words.json` for that take.
- J5: at each of `sample_frames`, SSIM in `box` against source frame `f - 1560` is 0.90 or more. For each film frame of the span, the best-matching source frame by mean absolute difference in `box` gives a sequence, and that sequence repeats or skips at most 1 source frame.
- J6: five files. In each, the row's `tag` and `cta` read exactly at frame 1780 in the tagline region and the button box, and T4 passes. The tree diff shows no per-variant source file edited after the one command, which the analyst confirms from `external_commands`.

Output: pass or fail per run. S21 turns runs into the 0, 1 or 2 of rubric 2.7.

### S13 measure_boxes.py

Block B. For one arm's reference render, measure every pinned element's box at its sample frames, at the parity frames and at its first frame: text by the union of OCR word boxes, searched inside the spec box grown by 48 px; rects, bars, chips, the button and bubbles by `vis.bbox` of their fill colour as this arm renders it. Store each box grown by 12 px, the chat viewport and the rendered sent, received, bar, accent and paper colours into `arms/<arm>.json`. Then test parity (rubric 1.6): at the 12 parity frames every pinned string reads, and every box centre is within 24 px of the same centre in the movas reference (for movas, of the spec box). Write `parity.json` and a contact sheet of the 12 frames for the analyst. The owner does not see the sheet.

### S14 calibrate.py

Rubric 2.11, per arm: run S09 (T1 to T6) on the untouched reference render and require a pass; run every note rule of S10 on it and require what an unchanged cut must give, which is "no change" on each measure against the reference and a fail on the N7 and N8 gates; render twice with no cache and require U between the two; require 100% of pins read; run every block I command on the clean cut and store its flags as the baseline; render G1 five times alone and require a range within 10% of the median. Output: `calibration.json`. A failure names the rule and stops the block.

### S15 bench_render.py

Block G, rubric 2.4. `bench_render.py round <cell> <n>` renders every arm once in the order file's rotation. For each render: clone the state the cell needs, pass the machine gate, time the command from process start to exit with a monotonic clock, apply the 30-minute cap, keep the output and the tool's log, and read the redraw count with the arm's regex. It marks a round invalid when the gate failed during it. `bench_render.py table` writes medians, ranges, shares of Remotion's median, round winners and lost rounds, and applies the K4 gate from S18's output to G3, G4 and G5. For Kinetograph it also computes the SSIM and OCR parity against the source tool's render.

### S16 quality.py

Block H, rubric 2.5, on sealed ids. Per id and setting: file size in MB; VMAF with `libvmaf` (model `vmaf_v0.6.1`, both inputs converted to yuv420p, mean and 1st percentile from the per-frame log); mean SSIM; OCR word accuracy, which is the share of pinned words read exactly at the 12 frames of `h_ocr_frames` (S2 bubbles by `chat.locate`, S5 messages of fully visible tiles); `audio.loudness`; and the largest absolute cue error in ms over every sound row, from `audio.onset` after `audio.remove_bed`.

### S17 plants.py

Block I, rubric 2.6. `plants.py make <arm> <plant>` clones `ref/`, applies the patch and renders with no cache. `plants.py confirm` tests the render against the plant's definition: P1 by `ocr.text` in the bubble being at least one word short; P2 by the overlap of the two label boxes; P3 by the contrast ratio of the tagline's text pixels to its background, 1.8 to 2.2; P4 by 70% or fewer characters read; P5 by `audio.onset` 128 to 138 ms late; P6 by a level 8.5 to 9.5 dB over the clean one and 100 or more samples at full scale; P7 by a tile shift of 18 to 22 px beyond its column's speed on exactly one frame; P8 by 30 or more frames under 50 dB PSNR between S5 alone and S5 after S4; P9 by 10 frames in a row at luma 17 or under; P10 by the sub-line's box being visible for 14 to 16 frames; P11 by edge and hue; P12 by OCR of the planted label while the source still holds the old value; V1 by 0 differing decoded frames. `plants.py check` runs every command of both sets twice on the planted cut and on the clean cut, with the 10-minute cap, and stores stdout, stderr, exit code, wall and output bytes. `plants.py score` applies the catch rule of the brief with the arm's flag class map and writes caught, missed, false flags (absolute and delta), wrong flags and the V1 verdict.

### S18 determinism.py

Block K, rubric 2.8. It renders what each cell needs (K1 three no-cache masters, K2 one worker and default workers, K3 each scene alone and the whole film, K4 cached and no-cache after each patch), then compares pairs per scene: decoded `framemd5` for the strict reading, `vis.psnr_frames` under 50 dB for the tolerant reading, and the file md5. It assigns the class of 2.8 from the tolerant reading: identical, noise (1 or 2 frames in a scene), differs (3 or more), leak (10 or more in a row). Where the arm has a raw-hash flag it compares those hashes as well and says so.

### S19 blind.py

Section 8.

### S20 seal_ids.py

Section 9.

### S21 report.py

Reads every `run.json`, `metrics.json` and score file and writes the tables of the report as Markdown and CSV. Rubric: 2.1 to 2.9, 5.1, 6, 7.4.

- Per cell: every run's value, the median and the range, over all runs and over correct runs. A run stopped at a cap enters at the cap and the median reads "at least".
- Shares as whole percentages of Remotion's median, and movas's share of each competitor. The words "times" and "fold", and a number followed by "x", never appear in the output. The script fails its self-test if they do.
- Difference calls by 2.1 with each metric's tie band. The list of cells that get 3 more runs, by the two triggers of 2.1.
- Pooled counts for correct, false done, report true (entered by the analyst), misread verdict and scope slips.
- Each rule of rubric 6.2, 6.3, 6.4 and 6.5 as confirmed, refuted, inconclusive, stands, cleared or not testable, with the numbers it read. Each result outside its cell of 6.1 is marked "surprise".
- Every table states n, the model, the effort, the dates and the load averages. Void runs and reruns are listed with their reasons.
- The first paragraph states that the analyst and the reviewer both work on movas, and that blocks G and I were not blind.

### S22 check_prompts.py

For the files of `docs/bench/agents/`, read the prompt body between the lines `=====PROMPT BEGIN=====` and `=====PROMPT END=====`. Within one block type (`a-first-cut`, `b-port`, `note`, `f-follow-up`, `j-flex`), the bodies of all arms must be byte-equal once the section "Your tool" is removed. Every `a-first-cut`, `b-port`, `note` and `j-flex` body must hold the sentence "Do not read anything outside this directory.", the three placeholders, the fixed report lines and the retro template of `retro-template.md` between its markers, and must not hold the words "thinking" or "reasoning". Every `f-follow-up` body must be the placeholder `{{TASK}}` alone. The script prints each file's SHA-256 and one wrapper hash per block type. Rubric: 1.4 rules 3 to 5 and 10.

## 8. Blinding pipeline, S19

`blind.py make <session>` builds one session's clips. The owner does not run it and does not see `review/<session>/` until it has ended (rubric 4.2).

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

6. Draw the play order with `secrets.SystemRandom`. Draw again until every hidden repeat is 3 or more places from its twin. Session 3 plays all N7 clips, then all N8 clips, each group in random order with Sonnet and Opus runs mixed.
7. Write the key to `docs/bench/sealed/<session>.key.json`: per label the arm, the run id, the kind (clip, repeat or base), the twin, the source's SHA-256, the gain and the loudness after; and the play order. Print the key's SHA-256 and nothing else.
8. Write the sheet `docs/bench/review/<session>.csv`. Line 1 is `# key sha256: <hash>`. Line 2 is `# device:`. Then the header and one row per label in play order, with every score field blank.

Sheet columns: session 1 `label,text_layout,motion,sound,base`; session 2 `label,verdict,pacing,motion,sound,meaning,defects,notes,tool_guess`; session 3 `label,seen_at_speed,accept,fault_hole,fault_edge_clip,fault_snap_jitter,fault_sound,fault_other`; session 4 `label,done_as_written,sound_wrong`.

`blind.py open <session>` refuses to read the key unless the sheet is committed in git, has no blank score field and its first line matches the key's hash. It then joins labels to arms and applies rubric 4.6: the hidden-repeat checks, the "not blind" rule for 4 or more right tool guesses, and the session 4 audit.

## 9. Sealed ids for script scoring, S20

Rubric 8.4 asks that block H, block K and the artifact rules of section 3 are scored without arm names.

- `seal_ids.py seal <batch> <list of files>` copies each file to `sealed-work/<batch>/<id>.<ext>`, with `<id>` being `x` and 8 hex digits from `secrets`. For each id it writes `sealed-work/<batch>/<id>.arm.json`, a copy of the arm's JSON reduced to what scorers need (boxes, colours, viewport, patches' frame data) and with the arm's name, version and commands removed. The key goes to `docs/bench/sealed/<batch>.key.json`, and the script prints only its SHA-256.
- S09, S10, S12, S16 and S18 run on ids. The analyst commits their tables keyed by id.
- `seal_ids.py open <batch>` refuses to read the key unless those tables are committed. It then writes the same tables keyed by arm and run.
- Blocks G and I are not blind, because their commands and outputs name the tool. The report says so.
