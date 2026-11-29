# Full-redraw gap: movas 0.3.9 against fframes

Date: 2026-11-29. The agent that did the work wrote this report. Its harness refused the file write, so the parent session saved it here, lightly condensed. The parent session checked the figures against `evidence/runs.jsonl`: 73 runs, and every movas default full render has md5 `4ac6dfac22086fa4d19f4a5ae76c4578`.

Machine: M3 Pro (5 performance and 6 efficiency cores), Deno 2.9.8, ffmpeg 9.1. Tool under test: `bench/tools/movas-0.3.9` (release headless shell 149.0.7827.155), unmodified, and copies of it with the changes below. Film: `bench/templates/movas/ref-039` (1,800 frames, 1080x1920, 30 fps).

## 1. Result

- **Recommended change:** `recommended.patch`, made against `bench/tools/movas-0.3.9`. Apply it with `patch -p1` inside the install. It holds three changes:
  - **T:** the encoders read frames from a loopback TCP socket instead of a stdin pipe (`tcp-encoder-input.patch`).
  - **X:** the page sends only the 16 KB blocks of a frame that changed since the previous frame. Deno rebuilds each frame whole before it encodes or hashes it (`delta-frames.patch`).
  - **D:** the install keeps its own Deno module cache in `DENO_DIR=<install>/.deno`. It needs a one-time `./movas warm`. Without the warm-up, the install behaves as today. doctor skips `.deno` (`deno-module-cache.patch`).
- **Encoder settings are unchanged:** x264 `medium`, crf 16, 3 threads, 30-frame closed GOPs, 6 encoders.
- **Final paired sandboxed set** (5 rounds, rotated order, cold `.work`, the bench command, CPU lock, load 4.8 to 6.0 from other sessions):

| Arm | Median | Range | Share |
|---|---|---|---|
| 0.3.9 | 7.47 s | 7.17–7.80 s | 100% |
| Recommended (T+D+X) | 6.57 s | 6.40–6.69 s | 88% of 0.3.9's time, 110% of fframes' |
| fframes | 5.96 s | 5.72–6.38 s | 80% of 0.3.9's time |

- **Earlier set** (4 rounds): the recommended build took 82% of 0.3.9's time and 112% of fframes' time.
- **Both sets together** (9 runs per arm): 0.3.9 7.76 s, recommended 6.57 s (85% of 0.3.9's time), fframes 5.96 s.
- **fframes was not beaten.** The recommended build's median is above fframes' bench median of 6.22 s. It is also above fframes' median in the same rounds.
- **Bytes:** every default full render of every variant gave md5 `4ac6dfac22086fa4d19f4a5ae76c4578`. `--preview` (`dd4125110a17ca608603afef68788f00`) and `look 100 450` give the same output as 0.3.9.
- **Purity:** `./movas purity` passes on the recommended build: 1800 frames, 6 fresh pages, 0 frames differ.

## 2. Method

- **Installs:** APFS clones of 0.3.9, with one copy per change set. The scripts in `evidence/edits/*.py` apply each change.
- **Film:** clones of `ref-039` without `.work`, each with its own `.movasrc`.
- **Timed runs** (`evidence/bin/bench.py`): each run gets a fresh run folder (`bench/lean-runs/perfgap-*`) with a Seatbelt profile from `seatbelt_run.py`. Each run uses phase 4's exact command. Wall time is measured around that command, and `MOVAS_TRACE` adds the stage times.
- **fframes** runs the same way from its template, with its `env.sh`.
- **Run conditions:**
  - Rounds alternate the arm order.
  - One render runs at a time, inside `bench/.cpu-lock`.
  - Each round started only when the 1-minute load was below 6.
- **First launch:** the first render of each new install copy takes 1.7 to 2.0 s longer, because it is the first launch of a new copy of the shell binary. Each copy was rendered once before its timed rounds, and those runs are excluded.
- **Diagnostic runs** (`evidence/bin/diag.py`, `evidence/diag-instrumentation.patch`, the ffmpeg rusage wrapper and the per-core sampler from `docs/perf-floor/`) give no timing claims.

## 3. What the profile showed

The bench's full render is cold: `.work` is moved aside. The shell profile, the audio mix and the clip decodes therefore all start cold. The Seatbelt profile also denies writes to `~/.cache/deno`, so Deno recompiles every module on every run.

Stages of a cold sandboxed 0.3.9 render (`evidence/diag/dg-4..6/tl.txt`):

| Stage | Time |
|---|---|
| Bench wrapper, until the tool's launcher starts | 268–285 ms |
| Launcher to the `cli.ts` process | 36–42 ms |
| `cli.ts` module compile | 240–259 ms (47–52 ms with the module cache) |
| git checks in `cli.ts` | 49–52 ms |
| `render.sh` and Deno start of `render.ts` | 65–69 ms |
| `render.ts` module compile | 213–234 ms (38–44 ms with the module cache) |
| Shell spawn to the page's `hello` | 302–313 ms |
| Plan pass | 114–118 ms |
| Frames phase | 6.2–6.6 s (instrumented, load about 5) |
| Concat, then the read-back check | 72–80 ms, then 40–52 ms |

- **Frames phase:** the page waits 4.6 to 5.0 s of its loop for acks. The machine is saturated: with T, the performance cores were 4.95 of 5 busy and the efficiency cores 5.42 of 6.
- **Pipe micro-benchmark** (`evidence/bin/pipe.ts`, 600 frames into ffmpeg rawvideo, null output):
  - stdin pipe: 0.70 to 2.79 s wall, growing with machine load.
  - loopback TCP with a 4 MB receive buffer: 0.30 to 0.38 s.
  - raw file in TMPDIR: 0.8 to 1.2 s. It would write about 5.5 GB to the SSD per render.
- **Frame changes** from one frame to the next (measured over 1,769 frame pairs): 16.0% of 4 KB blocks change, 18.1% of 16 KB blocks and 23.3% of 64 KB blocks.

## 4. Changes: expected and measured

"Share" is the variant's median as a share of 0.3.9's median in the same rounds.

| Change | Expected | Measured | md5 | Verdict |
|---|---|---|---|---|
| D: Deno module cache in the install | 0.4–0.45 s | 96% (round 1, n=3) | same | adopt |
| T: loopback TCP encoder input | 0.2–0.5 s | 94% (round 1, n=3) | same | adopt |
| A: start the audio mix at shell spawn | 0.05–0.15 s | 100% (round 1, n=3) | same | reject |
| T+D | sum of T and D | 88% (round 2, n=4) | same | adopt |
| X: 16 KB delta frames | about 0.3 s | T+D+X 82% of 0.3.9 (round 2, n=4) | same | adopt |
| 4, 5 or 8 encoders with T+D+X | about 0 | 107%, 102%, 99% of 6 encoders (no 0.3.9 in that rotation) | same | keep 6 |
| Shell flags (`--in-process-gpu`, `NetworkServiceInProcess`, `PaintHolding` and shader disk cache off) | 0–0.15 s | spawn to `hello` 287–296 ms with and without them (n=1 each) | same | reject |
| Raw chunk files instead of a stream | about 0.3 s | not built (5.5 GB of SSD writes per render) | | reject |

CPU seconds per process in the diagnostic runs (these runs are instrumented, so their wall times are not comparable):

| Process | 0.3.9 (perf-floor d1, warm, unsandboxed) | T+D | T+D+X |
|---|---|---|---|
| x264 encoders (59 ffmpeg processes) | 33.1 | 36.3 | 34.4 |
| Deno `render.ts` | 4.94 | 4.75 | 4.10 |
| shell renderer | n/a | 3.86 | 3.80 |
| shell network service | 2.30 | 2.12 | 0.69 |
| shell GPU process | 1.94 | 1.95 | 1.91 |
| other ffmpeg (audio, mux) | (cached) | 1.61 | 1.35 |

With T+D+X, the frames phase is still saturated (performance cores 4.91 of 5 busy, efficiency cores 5.56 of 6). The encoders use about 74% of the render's CPU.

## 5. Not established

- **Load:** the fframes comparison ran at a load of about 5 to 6, set by other sessions. The shares hold for these conditions only. Unmodified 0.3.9 took 116% of fframes' time in `docs/bench/p4-matched-quality-results.md` and 125% in the final set here.
- **Quality:** fframes encodes at crf 20 with tune `animation`, and movas at crf 16. movas crf 16 measures highest of the three tools on SSIM and PSNR. This task kept movas's settings.
- **Attribution:** T and D were timed alone in round 1, and X only on top of T+D in round 2.
- **Encoder-count set:** why its frames phase was shorter is not known. A hypothesis is heat and memory state, which was not measured.
- **Coverage:** the patch was not tested on the DCHECK shell, on Linux, or on other films. On a film where most of each frame changes, X adds about 0.9 CPU s of compare cost for little saving.

## 6. Next

About 34 of the 46 CPU s are x264's, on a saturated machine.

1. Change detection on the GPU, reading back only the changed rows. Expected about 0.2 s. It changes `reelrt.js`, so the runtime key and every cache key change.
2. A buffer pool for the rebuilt frames in Deno. Expected 0.05 s or less.
3. The cold audio mix costs about 1.4 CPU s of ffmpeg. Starting it earlier did not help (A).

None of these is likely to close the 0.6 s gap to fframes at crf 16.

## 7. Files

- **Patches:** `recommended.patch` (T+D+X), `tcp-encoder-input.patch` (T), `delta-frames.patch` (X), `deno-module-cache.patch` (D), `audio-early.patch` (A, rejected).
- **`evidence/runs.jsonl`:** every timed run.
- **`evidence/logs/`:** the round outputs and the purity log.
- **`evidence/bin/`:** `bench.py`, `diag.py`, `cpusamp.py`, `pipe.ts`, `cmp.js`, `mkpatches.sh`.
- **`evidence/edits/`:** the edit scripts.
- **`evidence/diag/`:** timelines, ffmpeg rusage, CPU and core samples, changed-block statistics.
- **Paths:** the scripts name paths in a session scratchpad. Adapt them before reuse.
- **Run folders:** the 91 timed run folders are in the Trash, after their evidence was copied here.

## 8. Addendum (parent session, 2026-11-29): VideoToolbox on the fast shell

This was measured on the repo tool with the patch and shell 149, in an unsandboxed film copy of `ref-039`. There was one run per setting, at a load of about 6 to 12.

- **x264 default (medium, crf 16), first full draw:** 5.8 s total.
- **`--preset=vt --crf=80`:** 9.5 s total and 7.48 MB. The render used only 126% CPU, so it is bound by the media engine, not by the CPU.

VideoToolbox stays slower than x264 on this machine even after the page got faster. It is not a lever for P4.

## 9. Addendum (parent session, 2026-11-29): x264 presets at matched quality

Measured on the repo tool (patch plus shell 149), unsandboxed, `--noaudio`, cold. Two rounds in the same order, at a load of 6.4 to 11.4. Quality is measured against `bench/lean-runs/P4mq-refs/movas-ref.mp4` (lossless). Script: `scratchpad/vt/presets.sh`.

| preset, crf | wall s (r1, r2) | video bytes | SSIM Y | SSIM All | PSNR |
|---|---|---|---|---|---|
| medium 16 (default) | 5.71, 5.56 | 3,424,704 | .999867 | .999767 | 59.01 |
| fast 15 | 6.06, 6.12 | 3,741,618 | .999886 | .999797 | 59.69 |
| faster 15 | 5.78, 5.91 | 3,723,616 | .999874 | .999735 | 59.12 |
| faster 14 | 5.99, 6.05 | 4,007,588 | .999893 | .999769 | 59.83 |
| veryfast 14 | 4.82, 5.09 | 4,051,792 | .999866 | .999725 | 58.56 |
| veryfast 13 | 4.81, 4.88 | 4,377,963 | .999889 | .999761 | 59.47 |

- **veryfast crf 13** takes about 86% of medium crf 16's time and makes a 28% larger video stream. Against medium crf 16, it is higher on SSIM Y and PSNR, and 0.000006 lower on SSIM All. It stays well above fframes' default (SSIM All .999646).
- **fast and faster** do not save time on this film.
- **Not measured:** sandboxed timing, small-text crispness by eye (SSIM is a global metric), and the other films.
- **Not adopted:** changing the default preset changes every output's bytes and every cache key. It needs Eduardo's ruling.

## 10. Addendum (parent session, 2026-11-29): sandboxed candidate check

This is a candidate check, not a bench record. Script: `bench/lean/p4vf.py`. Results: `bench/lean-runs/p4vf.json`.

- **Candidate:** `bench/tools/movas-0.4.0-cand`, which is 0.3.9 plus `recommended.patch`, warmed. Reference: `templates/movas/ref-040c`.
- **Procedure:** the phase 4 procedure, with the Seatbelt profile, cold `.work`, the CPU lock, rotated order and n=3. The load was 5.7 to 9.1.

| arm | full median (s) | full runs | noop median (s) | share of fframes' full time |
|---|---|---|---|---|
| candidate, medium crf 16 | 6.33 | 6.33, 5.99, 6.69 | 0.78 | 105% |
| candidate, veryfast crf 13 | 5.32 | 7.95*, 5.32, 5.18 | 0.79 | 89% |
| fframes | 6.00 | 6.05, 5.72, 6.00 | 5.66 | 100% |

- **The 7.95 s run (\*)** was the first launch of the new install copy. The perf-gap agent measured that first launch at +1.7 to 2.0 s. The median does not depend on that run.
- **md5s:** they are stable across reps for each arm. The medium arm gives `4ac6dfac…`, the same as 0.3.9.
- **Quality** of the sandboxed outputs against the lossless reference:
  - veryfast crf 13: SSIM Y .999889, SSIM All .999761, PSNR 59.47.
  - medium crf 16: SSIM Y .999867, SSIM All .999767, PSNR 59.01.
  - fframes' default: SSIM Y .999768, SSIM All .999646, PSNR 56.50.
- **Not adopted:** veryfast as the default needs Eduardo's ruling, an eye check of small text, and reruns of the other bench tests.

## 11. Addendum (parent session, 2026-11-29): faster presets at lower crf

This section records the sweep that set the 0.4.0 default. Until the audit, it existed only in the session log.

- **Setup:** the repo tool after the patch, shell 149, unsandboxed, `--noaudio`, cold, two rounds in the same order. The load rose from 1.7 to 9.0 across the sweep.
- **Quality reference:** `bench/lean-runs/P4mq-refs/movas-ref.mp4` (lossless).
- **Script:** `scratchpad/vt/presets.sh` (session scratchpad, not kept).

| preset, crf | wall s (r1, r2) | video bytes | SSIM Y | SSIM All | PSNR dB |
|---|---|---|---|---|---|
| medium 16 | 6.22, 5.60 | 3,424,704 | .999867 | .999767 | 59.01 |
| veryfast 13 | 4.84, 4.86 | 4,377,963 | .999889 | .999761 | 59.47 |
| superfast 12 | 4.47, 4.48 | 8,192,584 | .999947 | .999860 | 63.29 |
| superfast 10 | 4.51, 4.50 | 9,367,666 | .999964 | .999897 | 65.17 |
| ultrafast 10 | 4.02, 4.00 | 19,678,247 | .999988 | .999971 | 72.38 |
| ultrafast 8 | 4.13, 4.05 | 21,537,337 | .999991 | .999978 | 73.57 |
| ultrafast 6 | 4.01, 4.04 | 22,126,084 | .999993 | .999982 | 74.47 |

- **Profiles:** ultrafast writes H.264 Constrained Baseline (no CABAC, no B-frames). superfast, veryfast and medium write High.
- **Where the sweep falls short:**
  - The audit (`docs/bench/audit-0.4.0.md`) found that ultrafast's Baseline profile fails the tricky bench's High-profile format gate.
  - Bytes vary strongly by film.
  - No sweep setting was timed in the sandbox except veryfast crf 13 (`p4vf.json`) and ultrafast crf 10 (`p4r040.json`).
