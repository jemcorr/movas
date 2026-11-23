# Benchmark capture audit

Written on 2026-11-23. Read only: no script was changed or run. Scope: does the harness keep every datum that a later question could need, so that the benchmark runs once. Sources: `docs/bench/rubric.md` (A1 to A34), `docs/bench/brief.md`, `docs/bench/harness.md`, `docs/bench/retro-template.md`, `bench/log/integration-todo.md`, and the code of `bench/scripts/` (`run_agent.py`, `metrics.py`, `bench_render.py`, `score_render.py`, `quality.py`, `determinism.py`, `gate_gpu.py`, `schedule.py`, `plants.py`, `seal_ids.py`, `blind.py`, `report.py`, `benchlib/machine.py`, `benchlib/record.py`, `benchlib/stream.py`).

This file proposes capture changes only. It changes no decision rule of the rubric. Items already queued in `integration-todo.md` are not repeated; where one of them destroys data, section 0 says so.

Disk check: `df -h ~` on 2026-11-23 shows 137 GiB free of 460 GiB.

## 0. Findings that lose data or block verification

New findings, not in `integration-todo.md`:

1. **The N1 run has no scorer master.** Every N1 run gets its F1 in the same run folder. `score_render.py` renders only one tree per run folder: it picks `tree-after-f1.tar` when `session-after-f1.jsonl` exists, and it refuses a second render because `score/render/` already exists. `run_agent.py` writes the F1 tree as `tree-f1.tar`, not `tree-after-f1.tar`, so the F1 render fails with bad input. Result: N1 (15 runs) and F1 (15 runs) cannot both be scored. Fix: `score_render.py` renders `tree.tar` to `score/n1/` and `tree-f1.tar` to `score/f1/`, and the two scripts agree on one tree name.
2. **`artifacts.json` has three schemas.** `run_agent.py` writes `{"tree.tar": {...}, "tree-f1.tar": {...}}`. `score_render.py` adds `{"artifacts": [...]}` to the same file. `report.py verify-artifacts` reads `{"files": [...]}` and raises bad input on the first record. So no hash is ever checked, and `provision.py teardown plan`, which requires that check to pass, cannot run. Fix: one schema, `{"files": [{path, size, sha256, kind}]}`, written by S05, S08 and any other writer.
3. **Full tool output is not in the run record.** The CLI puts a preview of a large tool result in the transcript and saves the full text under the session's folder in `claude-home/projects/<mangled cwd>/<session id>/tool-results/` (observed in this Claude Code session; to confirm on the pinned CLI at the smoke test). `run_agent.py` copies only `<session id>.jsonl`. The full outputs are not hashed, not in `artifacts.json` and not in the repo. Fix: S05 step 10 copies the whole `<session id>/` folder to `runs/<id>/session-files/` and lists it in `artifacts.json`.
4. **No script records G0.** `bench_render.py` refuses G0 ("timed during setup"), and no other script writes a G0 row. Rubric 2.4 lists G0 (n=1, reported apart). Fix: a `bench_render.py g0 <arm>` command that times the first build and the first master render after a clean install and writes the same `row.json`.
5. **Re-gating deletes the earlier gate's raw output.** `gate_gpu.py run` calls `shutil.rmtree(bench/gate/<arm>)` before the outside leg, and `keep_gate_out` stores every leg under that folder. A34 asks for 3 time-paired rounds per arm, so the logs of rounds 1 and 2 are deleted and only their derived rows stay in `log/gate-gpu.json`. The run mode (A33) is decided from those rows. Fix: keep legs under `gate/<arm>/<row time>/`.
6. **A remade plant overwrites the first attempt.** `plants.py make` writes `master.mp4`, `make.json` and `render.log` to the same plant folder. The brief expects the analyst to remake a plant that fails its confirmation. `plants.py check` deletes `work-clean/` and `work-checks/` and overwrites `checks.json` and `checks-clean.json` on a rerun. Fix: one sub-folder per attempt, `a<n>/`.
7. **The hand-back is found two ways.** `run_agent.py` counts a `Write`, `Edit`, `MultiEdit` or a Bash redirect to `REPORT.md`. `metrics.py` counts only a `Write`. A run whose report is written by Bash or Edit gets `no_report` in `metrics.json` while the driver saw a hand-back. The raw data stays, so this is a scoring defect, not a loss. Fix: `metrics.py` uses the S05 test.

Queued items that destroy data unless fixed before block A:

- "S05: small-file copy to docs/bench/runs skipped". Without it, no transcript reaches the repo, and every public claim depends on files that exist only on the benchmark Mac.
- "S05: artifacts.json lists tars only". An agent's own output file (the block A master, the F1 preview, the block J files) is kept only when no `tree_ignore` glob matches it. Teardown moves `tree_ignore` matches inside each `work/` to the Trash. If an arm's output folder is ignored (for movas, `.work/` holds `out/preview.mp4`), those files are lost when the owner empties the Trash. They are the session 2 clips and the best public visuals.
- "S18: skips the machine gate". K renders then have no machine record at all.

## 1. Data worth keeping

"Raw kept" means the input is on disk and the datum can be computed later without a rerun. "No" means it is lost when the run ends. Costs are per run or per render unless stated.

### 1.1 Agent session

| Datum | Use | Captured now | Smallest change | Cost |
|---|---|---|---|---|
| Tokens by type, total (input, cache write, cache read, output) | 2.2 cost; A9 cross-check; list price | `metrics.json` `tokens`, `output`, `output_result_total` | none | none |
| Tokens per API call, with context per call | Peak (2.2); public "where tokens go" plots | Raw kept (`session.jsonl`); not written per call | `metrics.py` writes `calls.jsonl`: message id, first and last timestamp, the 4 usage counts, context, model | about 50 KB |
| Tokens and time of the retro, after the hand-back | Checks the brief 8.2 retro assumption (45 vs 105 units) | Raw kept; not summed | `metrics.py` `retro.tokens`, `retro.wall` | bytes |
| Wall, tool time (union), model time, tool share | 2.2, A4, candidates 9 and 10 | `metrics.json` `wall`, `tool_time`, `tool_time_summed`, `model_time`, `tool_share` | none | none |
| Model latency per turn (tool result to next assistant line) | Separates model-service speed from tool cost in a public time claim | Raw kept; not written | `calls.jsonl` field `gap_s` | in the row above |
| Every tool call: name, input, result, start, end, error | Analyst marks, steal rerun, A10, A11 | `toolcalls.jsonl` | Parse `Exit code N` from Bash results into `exit_code` | bytes |
| Full text of large tool results | A11 misread verdict reads the result text; evidence for any "the tool printed X" claim | No (see 0.3) | S05 copies `<session id>/` to `session-files/` | 0 to 5 MB |
| Denials, scope slips | A10, A24, A27 | `metrics.json` `scope_list`, `denied_calls`, `denied_calls_s`; raw in `stream.jsonl` | none | none |
| Edits: path, lines added and removed | Steal candidates; public "lines a note needs" per arm | Raw kept (Edit and Write inputs in `toolcalls.jsonl`); not counted | `metrics.py` `edits: [{path, added, removed}]` | bytes |
| Files read: path and characters returned | A20 docs load; where docs cost an agent | Raw kept; only counts (`install_reads`, `docs_later_tokens_est`) | `metrics.py` `reads: [{path, tool, chars}]` | bytes |
| Errors and recoveries | Retro leads; "agent stuck" analysis | `toolcalls.jsonl` `is_error`; no count | `metrics.py` `error_calls`, `error_streak_max` | bytes |
| API retry wait, rate-limit events, utilisation | A23 void rule; usage ledger | `metrics.json` `api_retry_ms`; `log/usage.csv`; raw in `stream.jsonl` | none | none |
| Reruns and voids with evidence | 7.3, 7.4 | `log/void.csv`, `log/reruns.csv`, `run.json` `void`, `void_evidence` | none | none |
| Report, retro, final reply, F1 reply | A11, A18 | `REPORT.md`, `RETRO.md`, `stream.jsonl` result line, `f1.txt`, `f1-reply.txt` | none | none |
| F1 peak, output, tokens, tool time | The F1 rows of harness section 6 read peak (B1) | Raw kept (`session-after-f1.jsonl`); `metrics.json` `f1` has only `wall` and `verdict_to_render_end` | `metrics.py _follow_up` computes the N1 set | bytes |
| F1 session model and effort as reported | A22 on the F1 | `run_agent.py` checks models; the F1 `init` line is not stored in `run.json` | `run.json` `f1.session`, `f1.auth` | bytes |
| Sleep during a run | Void rule "the Mac slept" (harness 4) has no evidence field | No | `machine.state` adds `sysctl kern.sleeptime kern.waketime` | bytes |
| Machine gate samples before launch | Shows the 60 s quiet window | Only the end state (`machine-start.json`) | `machine.gate` returns its samples; S05 stores `gate_samples` | about 1 KB |

### 1.2 Project the agent produced

| Datum | Use | Captured now | Smallest change | Cost |
|---|---|---|---|---|
| Final tree | 3.1 scoring; reproducible re-render | `tree.tar`, `tree-f1.tar` (without `tree_ignore`) | none | 20 to 50 MB |
| Manifests before and after | `files_touched`; integrity | `tree-manifest-before.json`, `tree-manifest-after.json` | F1: add `tree-manifest-after-f1.json` | bytes |
| Diff against the template | Edit size per arm; steal candidates; public "what the agent changed" | No. `templates/<arm>/empty/` goes to the Trash at teardown, so a block A diff cannot be rebuilt after it | S05 step 10 writes `diff.patch` (`git diff --no-index` of template and `work/`, `tree_ignore` left out) and `diff-stat.json` | 10 KB to 5 MB |
| Size and line counts by file type | Flexibility and porting claims; project weight per tool | Raw kept (`tree.tar`); not counted | `metrics.py` `tree_stats: {files, bytes, lines by extension}` | bytes |
| Agent's own render files (master, preview, block J files) | Block A and J scoring (A8); F1 rule (A15); session 2 clips; public visuals | Only when no `tree_ignore` glob matches (see section 0) | Arm JSON `output_globs`; S05 hashes each match into `artifacts.json`, teardown keeps them | about 2 GB in all |

### 1.3 Renders

| Datum | Use | Captured now | Smallest change | Cost |
|---|---|---|---|---|
| Wall per render | 2.4 | G: `row.json` `wall_s`. S08, S17 make, S18: no | Same `wall_s`, `start`, `end`, `exit_code` in `score/row.json`, `make.json`, each S18 row | bytes |
| CPU time (user, sys) and peak RSS | movas perf decisions (x264 CPU bound, readback bound); public memory claim | No | `bench_render.timed_run` (and S08, S18) wrap argv with `/usr/bin/time -l -o time.txt`; fields `user_s`, `sys_s`, `max_rss_bytes`. It covers waited descendants only; state that in the row | bytes, under 0.1 s |
| Load and thermal trace during the render | Explains outliers; A34 time pairing | No. `Watch` checks power and busy processes every 5 s and keeps only failures | `Watch` appends `[time, load1, therm]` to `row.json` `trace` | about 5 KB |
| GPU use | Readback vs draw cost | No | Needs `powermetrics` with sudo. Privileged: owner decision. Not proposed | |
| Machine state at the render | 7.1 record for renders | G: only `load_1min_before`; S08 discards `machine.gate()`'s result | Store the full state as `machine-start.json` and `machine-end.json` beside each row | 10 KB |
| Per-phase timings and cache hits | movas bottleneck decisions; G3 to G5 | `render.log` raw (whatever the tool prints); `redraw_frames` by regex; movas's `<out>.manifest.json` stays in the render folder | none | none |
| Output bytes, codec, profile, bitrate, encoder tag | 2.5 file size; public file-size share; A14, A28 encoder statements | Command, encoder fields, `output_sha256`. Bytes and stream data not written | `probe.json` from `ffprobe -show_format -show_streams` beside each output; `output_bytes` in the row | 5 KB |
| Logs | Every failure | `render.log` for S08, S15, S17, S18. S08 and S18 join stdout and stderr after exit | Keep `stdout.log` and `stderr.log` apart | none |
| Cold render G0 | 2.4 G0; public first-run claim | No (see 0.4) | `bench_render.py g0` | one row |
| Warm state of templates | A12 | `templates/<arm>/ref.warm.json` | none | none |
| Sandbox share legs | A25, A33, A34 run mode | Rows in `log/gate-gpu.json`; leg output deleted on re-gate (see 0.5) | Folder per gate row | about 300 MB per arm |
| Check commands of block I | 2.6 | `checks.json`: stdout, stderr, exit code, wall, bytes | One folder per attempt (see 0.6) | none |

### 1.4 Output media

| Datum | Use | Captured now | Smallest change | Cost |
|---|---|---|---|---|
| Scorer master per run | Section 3 rules; re-scoring; public side-by-side | `score/master.mp4` for C, D, E; N1 or F1 missing (see 0.1) | `score/n1/`, `score/f1/` | 60 to 100 MB each |
| G, H, I, K outputs | 2.4 to 2.8 | Each render folder keeps `work/out/master.mp4` | none | see section 5 |
| H lossless references | 2.5 VMAF and SSIM | S16 takes `--lossless` as a path; no writer records where it lies or hashes it | The H render step writes `render/H/<arm>/artifacts.json` | 0.5 to 2 GB each |
| Frames sampled for scoring | Proof of a pass or fail; public stills | Not saved; recomputable from masters | None during the run. Extract after unsealing (section 2) | none |
| Contact sheets of fixed frames | Public side-by-side | `parity-sheet.png` of S13 only | After unsealing (section 2) | none |
| Review clips and keys | 4.2 | `review/<session>/`, `docs/bench/sealed/<session>.key.json` | none | about 4 GB |

### 1.5 Environment

| Datum | Use | Captured now | Smallest change | Cost |
|---|---|---|---|---|
| OS, Node, Deno, rustc, ffmpeg, CLI | 7.2 | `machine-start.json` `sw_vers`, `versions`, `cli_version` (first line of each tool's version) | none | none |
| Hardware model, core count, RAM | Every public speed claim names the machine | No (only the harness prose: M3 Pro, 11 cores, 18 GB) | `machine.state` adds `sysctl hw.model hw.ncpu hw.memsize machdep.cpu.brand_string` | bytes |
| ffmpeg build configuration, x264 and libvmaf versions | Output bytes depend on the x264 build and threads; VMAF depends on libvmaf | No | Once per round: `ffmpeg -buildconf`, `ffmpeg -h encoder=libx264` first line, to `log/env-<round>.json` | 10 KB |
| Scorer environment (uv lock, Python, numpy, Tesseract, tessdata hash) | Rubric 8.3 hashes the scripts; their libraries move the numbers | Scripts' `.py` files are hashed; `uv.lock` and `pyproject.toml` are not; Tesseract in the harness setup record only | `run.json` `hashes.scripts` adds `uv.lock`, `pyproject.toml`; `log/env-<round>.json` adds `tesseract --version` and the tessdata SHA-256 | bytes |
| Machine state before and after | 7.1 | Agent runs: `machine-start.json`, `machine-end.json`. Renders: load only | See 1.3 | |
| Thermal | 7.1 | `pmset -g therm` text at start and end. On Apple Silicon it reports little | The trace in 1.3 | |
| Free disk | Void rule "the disk filled" | `df_kb` at start and end | A disk gate: S05 and S15 wait or stop when free space is under 30 GB | none |

### 1.6 Human review

| Datum | Use | Captured now | Smallest change | Cost |
|---|---|---|---|---|
| Sheets, device, key hash | 4.2, 4.4, 4.6 | `docs/bench/review/<session>.csv`, committed | none | none |
| Session start, end and breaks | 4.3 and 4.5 limits ("no session over 45 minutes", 30-minute breaks); owner-minute total | No | `blind.py make` writes `# start:` and `# end:` lines that the owner fills; `open` refuses blanks | owner seconds |
| Plays per clip | 4.3 | No | A `plays` column, if the owner accepts the extra field | owner seconds |
| Key: gain, loudness after, source hash | 4.2 | `<session>.key.json` | Add loudness and true peak before the gain | bytes |

## 2. Media for later public use

What must be kept during the run is small: the original files. Everything a page or a post needs can be cut from them after the blind steps close. Nothing below needs a rerun, if the files of section 1.4 and 0.1 survive.

| Per arm and cell | Keep during the run | Make after unsealing | Format |
|---|---|---|---|
| Reference cut | `templates/<arm>/ref-render/master.mp4`, G1 masters | 12 parity-frame stills, one contact sheet per arm, one sheet with all arms side by side | Original MP4 untouched; PNG for stills; JPEG sheet |
| Block A first cut | The agent's own output file (see 0, queued item) and the session 2 clip | 60 s side-by-side of all arms; the same stills as the reference cut | Original; side-by-side H.264 crf 18 |
| Notes C, D, E, F1 | Scorer masters (`score/n1/`, `score/f1/` after fix 0.1) | Per note: the edit window that sessions 3 and 4 use, before and after, all arms tiled; stills at the note's sample frames | Same |
| Block G | Every round's output and `row.json` | A chart of each arm's share of Remotion's median, with every round's point and every loss | SVG or PNG chart from `render/G/table.json` |
| Block I | Plant masters, `checks.json` | Per plant: the planted frame and each tool's flag text | PNG plus text |
| Block K | Every K render | Per arm: the frames that differ, if any, from the stored compare | PNG |
| Agent sessions | `toolcalls.jsonl`, `calls.jsonl` (1.1) | A timeline per run: tool calls and tokens against time | Chart; no screen recording is needed |

Selection. A published clip or still must come from a run picked by a rule written before results are seen, the same way session 2 picks "run 1, or the lowest-numbered run that passes". Proposed: replicate 1 of each cell, or all replicates in a grid. A picked "best" run would break rubric 7.4 ("no best-of") in spirit.

Blinding. Nothing above may be made before the last review session is opened with `blind.py open` and the last batch with `seal_ids.py open`. Nothing arm-labelled goes into `docs/bench/` or any folder the owner opens before then. No thumbnail, sheet or still is written during the runs. The only media the owner sees before scoring are the review clips.

Disk for the derived media: about 1.5 GB (about 1,000 PNG stills at 1 to 2 MB, about 20 side-by-side clips at 30 MB, small charts), made at the end.

## 3. Raw over derived

Each line is a place where a script keeps a derived value and drops its input. "Lost" means the input is gone after the script ends. "Recomputable" means the input file stays and the value can be computed again, at the cost of scorer time.

| # | Script and place | Kept | Dropped | State |
|---|---|---|---|---|
| 1 | `bench_render.py render_one` | `load_1min_before` | The rest of `machine.gate()`'s state (power, therm, memory, disk, busy list) | Lost |
| 2 | `bench_render.py Watch` | Failure lines | Every 5 s sample of power and busy processes; no load sample at all | Lost |
| 3 | `score_render.py score` | Nothing of the gate | `machine.gate()`'s state; the render's wall time and exit code on success | Lost |
| 4 | `determinism.py do_render` | Exit code, output hash | Wall time; machine state (no gate, queued) | Lost |
| 5 | `gate_gpu.py run` | Rows with shares | Earlier gates' leg folders, deleted by `rmtree(gate/<arm>)` | Lost |
| 6 | `plants.py make` | Last attempt's master and `make.json` | Earlier attempts, overwritten | Lost |
| 7 | `plants.py check`, `confirm` | Last run's `checks.json` and folders | Earlier runs, deleted by `rmtree` of `work-clean/`, `work-checks/`, `s5_alone/` | Lost |
| 8 | `run_agent.py` account mode | `outside_changes[:200]` | Entries past 200; the before and after snapshots | Lost |
| 9 | `run_agent.py` | `session.jsonl` | The session's `tool-results/` folder (full tool output) | Lost from the record (stays in `claude-home/` until signed out; unhashed) |
| 10 | `run_agent.py` / `machine.gate` | End state | The 60 s of gate samples | Lost |
| 11 | `quality.py vmaf` | Mean and 1st percentile | Per-frame VMAF log, in a `TemporaryDirectory` | Recomputable, minutes per file |
| 12 | `quality.py ssim_mean` | Mean | Per-frame SSIM stats file | Recomputable |
| 13 | `quality.py ocr_words` | Words read and total | Which words failed and what OCR read | Recomputable |
| 14 | `determinism.py compare_files` | Counts and longest run per scene | Per-frame `framemd5` lists and PSNR values, so which frames differ | Recomputable |
| 15 | `bench_render.py kinetograph_parity` | SSIM median and minimum, pin count | Per-frame SSIM; which pins failed | Recomputable |
| 16 | `metrics.py _follow_up` | F1 wall, verdict to render end | F1 peak, output, tokens, tool time | Recomputable |
| 17 | `score_render.py`, `determinism.py`, `plants.py` | `stdout + stderr` in one file | Their order and which stream a line came from | Lost |

Fix for 11 to 15: write the per-frame or per-item list next to the summary (`vmaf.json`, `ssim.txt`, `ocr.json`, `frames.json`). Each is under 2 MB.

## 4. Claims risk

A skeptical reader needs the raw records, the scripts at their hashes, and a way to run them. Today the raw records stay on the benchmark Mac (A21): only small files are meant for the repo, and that copy is not built yet (queued). A public claim can be checked by a reader only if the files it rests on are published, at least the transcripts and the scorer outputs.

| Claim the owner may want | Records a reader needs | Plan provides it? | Verdict |
|---|---|---|---|
| Render speed: "movas renders the master in N% of Remotion's time" | `render/G/rounds/*.json`, every `row.json`, `render.log`, commands, versions, machine model, load before, sandbox mode and share, K4 pass of G3 to G5 | Rows, logs, commands and versions: yes. Machine model, CPU time, load trace: no (1.3, 1.5). Gate legs behind the sandbox share: deleted on re-gate (0.5) | Supportable as "one Mac, one film, pinned versions", after 1.3 and 0.5 |
| Cold start: "first render after install" | G0 row | No script writes it (0.4) | Not supportable until G0 has a recorder |
| Note cost: "a small note uses N% of Remotion's tokens / wall" | `session.jsonl`, `stream.jsonl`, `metrics.json`, `metrics.py` at its hash, arm JSON, `order/<round>.json`, voids and reruns | Yes on the Mac; repo copy not built (queued) | Supportable once the small files reach the repo. State subscription, model, effort, n, one director |
| Note cost in money | List-price table only | `list_price_usd` | Not supportable as a cost claim: nothing is billed, and the Opus cache-write price is assumed (brief 8.2). Use tokens |
| Correctness: "N of M notes done right" | Rule JSONs with measured values, the scorer master, `tree.tar`, sealed key, analyst marks | Rule JSONs: yes. N1 and F1 masters: no (0.1). Masters and trees are not public (A21) | Supportable after 0.1 if masters or trees are published, or the reader re-renders from `tree.tar` with the pinned tools |
| Report truth: "false done in N runs" | `REPORT.md`, rule results, the hand-back definition | Yes; hand-back test differs between S05 and S07 (0.7) | Supportable after 0.7 |
| Checks catch defects: "movas checks caught N of 13 plants" | Plant patches, plant masters, `confirm.json`, `checks.json` with stdout, flag-class map | Yes, but remakes overwrite the first attempt (0.6). Block I is not blind (rubric 8.5) | Supportable after 0.6, with "not blind" printed |
| Determinism: "byte-identical / noise only" | `determinism.json`, every K render, raw-hash files, ffmpeg and x264 build | Counts and outputs: yes. Which frames differ: recomputable only. x264 build: no (1.5). K renders skip the machine gate (queued) | Supportable after 1.5 and the queued gate fix |
| Output quality: "same VMAF and OCR as Remotion" | H masters, lossless refs, per-frame VMAF, libvmaf version | Summaries only (3.11 to 3.13); lossless refs have no recorded path or hash; VMAF self-test reads 98.9 on identical input (queued) | Not supportable until the libvmaf call is fixed and the per-frame logs and refs are kept |
| Flexibility: "movas did J tasks with the tool alone" | Agent output files, `external_commands`, the analyst's "tool only" mark | Output files: only when no `tree_ignore` glob matches (queued). The file holding the "tool only" marks is not named in any script | Not supportable until the outputs are hashed and the marks file is named and committed before unsealing |
| First-cut quality: "movas first cuts are better" | Session 2 sheet, key, clips | Yes | Cannot support a general claim: one cut per arm, one reviewer, who also builds movas. Rubric 4.6 already limits it to "one cut per arm". Report it as that, never as a general quality claim |
| Agents prefer movas, from retros | `RETRO.md` | Yes | Cannot support any claim: the retro template states it is not evidence |
| Generality: "faster on any machine", "for any film" | Runs on other machines and films | No: one Mac, one film, one model family | Cannot be supported by this design |

## 5. Disk budget for one full pass

Assumptions: a 1,800-frame master is 60 to 100 MB (the movas master was 105.9 MB for 3,091 frames; A21 assumes about 100 MB). A tree archive is 20 to 50 MB with the assets. A tool's render cache is 0 to 150 MB per render folder. None of these sizes is measured on this benchmark.

| Item | Count | Total |
|---|---|---|
| Run records: transcripts, logs, JSON | about 240 launches | 1 to 3 GB |
| `tree.tar`, `tree-f1.tar` | about 255 | 5 to 13 GB |
| Agent output files (block A, J, F1 previews) | | about 2 GB |
| `work/` folders and block A installs until teardown | | 5 to 15 GB |
| Scorer renders: master, unpacked tree, tool cache | about 200 | 20 to 50 GB |
| Block G folders and outputs | about 180, plus Kinetograph | 17 to 32 GB |
| Block H: two masters and one lossless ref per arm and source | 7 | 5 to 16 GB |
| Block K renders | about 16 per arm and source | 7 to 14 GB |
| Block I plant masters and check folders | 78 plants | 8 to 20 GB |
| `sealed-work/` copies (`shutil.copyfile` writes a full copy, not an APFS clone) | | 10 to 25 GB |
| Review clips | at most 72 | 2 to 4 GB |
| Templates, tools, gates, smoke | | 5 to 10 GB |
| Additions of this audit (session files, per-frame logs, probes, diffs, traces) | | about 3 GB |
| Derived public media, made at the end | | about 1.5 GB |
| Total | | about 95 to 210 GB |

Free space on 2026-11-23: 137 GiB (about 147 GB). The low estimate fits with about 50 GB to spare. The high estimate does not fit. The plan has no disk gate: "the disk filled" voids a run (harness 4) after the fact.

Changes that keep the records and cut disk:

1. Clone instead of copy: `seal_ids.py`, `score_render.py` and `plants.py` copy masters with `shutil.copyfile`. `cp -c` makes an APFS clone and saves 15 to 40 GB. The sealed copy stays a separate file with its own hash.
2. A disk gate in `machine.gate`: wait, and print why, while free space is under 30 GB.
3. Measure the first 3 runs of each block with `df -k` deltas (already in `machine-start.json` and `machine-end.json`; `du` overstates clones), then extrapolate before block G.
4. If the measured total passes about 110 GB, move closed blocks' `render/` folders to an external disk, with their hashes checked by `report.py verify-artifacts` after the move. Nothing is deleted.
