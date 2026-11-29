# Performance

This page gives the render modes, what bounds a full render, what each 0.4.0 change bought, the bench timing results, and the ideas that were measured and dropped. How a render works is in [architecture.md](architecture.md). The full bench record is in [benchmarks.md](benchmarks.md).

## How to read the numbers

- **Machine.** Every number is from one Mac: M3 Pro, 11 cores (5 performance, 6 efficiency), Deno 2.9.8, ffmpeg 9.1 unless stated. No other machine was measured, except the Linux experiment at the end.
- **Labels.** Each number names its movas build, its film (frame count and size), its n, and its source file. Old numbers from older builds or an older film are labelled as such.
- **Load.** Wall times drift with machine load. Comparisons are time-paired: one render at a time, arms in rotated order. Shares against another tool moved about ±10 points between sessions (`docs/bench/audit-0.4.0.md`, "Checked and cleared").
- **Shares.** A comparison is movas's time as a share of the other tool's time, in the same rounds.
- **Bench film.** Unless stated, "the bench film" is 1,800 frames, 1080x1920, 30 fps.

## Render modes

| Mode | Flags | Encoder | H.264 profile | Use |
|---|---|---|---|---|
| Iterate (default) | none | x264 `ultrafast`, crf 10 | Constrained Baseline | while you iterate |
| Final | `--final` | x264 `veryfast`, crf 13 | High | the file you ship |
| Preview | `--preview` | x264 `veryfast`, crf 24, half size | High | a quick look |
| VideoToolbox | `--preset=vt --crf=<q>` | `h264_videotoolbox`, `-q:v <q>` | High | opt-in |
| Manual | `--preset=<x264 preset> --crf=<n>` | x264 as given | depends on preset | override |

`--preset` and `--crf` override both the default and `--final`. A faster preset needs a lower crf to keep the same quality. Each setting has its own cache folder, so the first render in a new mode draws every frame.

### Iterate against final, measured

This sweep set the 0.4.0 default. Conditions: the repo tool with the 0.4.0 pipeline (release shell 149, TCP input, delta frames, module cache), unsandboxed, `--noaudio`, cold, 2 rounds in the same order, load 1.7 to 9.0, bench film. Quality is against a lossless render. Source: `docs/perf-gap/REPORT.md` §11.

| Setting | Wall (round 1, round 2) | Video bytes | SSIM Y | SSIM All | PSNR |
|---|---|---|---|---|---|
| `ultrafast` crf 10 (default) | 4.02 s, 4.00 s | 19,678,247 | .999988 | .999971 | 72.38 dB |
| `veryfast` crf 13 (`--final`) | 4.84 s, 4.86 s | 4,377,963 | .999889 | .999761 | 59.47 dB |
| `medium` crf 16 (default up to 0.3.9) | 6.22 s, 5.60 s | 3,424,704 | .999867 | .999767 | 59.01 dB |

- **Size.** The `--final` video stream is 22% of the default's, about a fifth. The whole file, audio included, is 31% (`CHANGELOG.md` 0.4.0; `docs/bench/audit-0.4.0.md` finding 6).
- **Time.** `--final` took about 0.85 s longer than the default in this sweep. In the bench sandbox, in two sessions, the gap was about 1.6 s (4.45 s against 6.09 s medians, `docs/bench/lean-study.md`). The brief gives about 1 to 2 s on a 60 s film (`tool/brief_short.md:23`).
- **Luma.** `--final` is above the old medium crf 16 default: SSIM Y .999889 against .999867, PSNR Y 58.7 dB against 58.0 dB.
- **Chroma.** `--final` is slightly below the old default. PSNR U is 60.8 dB against 61.4 dB, PSNR V 62.7 dB against 63.5 dB, and SSIM All .000006 lower (`CHANGELOG.md` 0.4.0).
- **Profile.** The default writes Constrained Baseline: no CABAC, no B-frames. Use `--final` wherever a High-profile or smaller file is required.
- **Bytes by film.** On segments of another film, the default's bytes were 187% of medium crf 16 on a detail-heavy segment and 525% on a low-detail one. On the detail-heavy segment the default ran at about 246 Mbps under a Level 4.0 tag. These figures come from re-encodes of a decoded crf 16 file, so they are indicative only (`docs/bench/audit-0.4.0.md` finding 2).
- **Not measured.** No eye check of small text was made on the ultrafast crf 10 default. The eye images that exist compare medium against veryfast (`docs/bench/audit-0.4.0.md` finding 1). SSIM is a global metric.

### Preview and VideoToolbox

- **Preview.** `--preview` renders at half size with `veryfast` crf 24 and 128 kb/s audio. On 0.4.2 (pre-release, 2026-11-29), the 60 s bench film (1,800 frames), the first `do --preview` after a cleared preview cache took 3.9 s end to end, 3 of 3 runs within 0.1 s; its preview render redrew 1,770 frames in 2.3 s. With nothing changed it took 0.9 s. The Mac was at load 9 with a backup running.
- **VideoToolbox.** At `--preset=vt --crf=80`, a full render took 9.5 s and wrote 7.48 MB. x264 `medium` crf 16 took 5.8 s in the same session. Conditions: one run each, load 6 to 12, bench film, the 0.3.9 tool with the 0.4.0 pipeline changes and shell 149, unsandboxed (`docs/perf-gap/REPORT.md` §8). The VT render used 126% CPU, so the media engine bounded it, not the CPU.
- **VideoToolbox, old build.** VT needs about q80 to match x264 on small text, and `-q:v` moves in steps. On an older build and an older 3,151-frame film (1080x1920), VT q80 wrote about 180 MB against 106 MB for x264 medium crf 16 (`docs/perf-full-redraw.md` §6, from the owner's notes).

## What bounds a full render

### x264 at the old default (medium crf 16)

The best breakdown is for x264 `medium` crf 16. That was the default up to 0.3.9, and it is still reachable with `--preset=medium --crf=16`.

- **Source and build.** `docs/perf-floor.md`: movas 0.3.8 with release shell 149, bench film, unsandboxed, audio cached, n=4.
- **Wall time.** A full redraw took 6.77 s median (6.59 to 6.97 s).
- **CPU.** The frames phase was bound by CPU throughput. The performance cores were 97% busy and the efficiency cores 72%.
- **The page.** The page waited for acks 4.5 to 4.9 s of its 6.0 to 6.4 s loop. It did not set the pace.

Floors measured in the same session:

| Floor | Time |
|---|---|
| x264 alone on the exact frames, 6 at a time | 3.2 to 3.4 s |
| The page alone (draw, readback, socket; Deno acks at once) | 2.9 to 3.1 s |
| Draw plus readback alone | 0.83 to 0.87 s |
| Fixed time outside the frame stream | about 0.68 s |

CPU per process in one instrumented render (6.93 s wall):

| Process | CPU seconds |
|---|---|
| x264 encoders (59 ffmpeg processes) | 33.1 |
| Deno `render.ts` | 4.94 |
| Chrome renderer | 3.82 |
| Chrome network service | 2.30 |
| Chrome GPU process | 1.94 |
| Total | about 46.3 |

With the 0.4.0 pipeline changes and the same encoder, the frames phase stayed saturated: performance cores 4.91 of 5 busy, efficiency cores 5.56 of 6. The encoders used about 74% of the render's CPU (`docs/perf-gap/REPORT.md` §4).

### The 0.4.0 default (ultrafast crf 10)

At the ultrafast crf 10 default, CPU per full render fell to about 60% of 0.3.9's: user time about 18.3 s against 31.0 s (`docs/bench/audit-0.4.0.md` finding 1). No per-process breakdown or core sampling was made at this setting. Whether x264 or the page now bounds the default render is not measured.

### Fixed costs

These are the stages of a cold, sandboxed render on 0.3.9 (bench film, `docs/perf-gap/REPORT.md` §3):

| Stage | Time |
|---|---|
| `cli.ts` module compile | 240–259 ms (47–52 ms with the module cache) |
| `render.ts` module compile | 213–234 ms (38–44 ms with the module cache) |
| Shell spawn to the page's `hello` | 302–313 ms |
| Plan pass | 114–118 ms |
| Concat, then the read-back check | 72–80 ms, then 40–52 ms |

A render with nothing to draw took 0.75 s median in the bench sandbox (movas 0.4.0, n=3, `docs/bench/lean-study.md`). The first launch of a new copy of the shell binary costs 1.7 to 2.0 s once (`docs/perf-gap/REPORT.md` §2). A new browser profile (a new port) costs about 0.4 s once (`docs/perf-floor.md` §4.3).

### Older evidence: where the page set the pace

On an older build with the pinned Chromium 157 DCHECK shell and the older 3,151-frame film, the master render was bound by x264 CPU, with 0 to 10% idle CPU in the frames phase (`docs/perf-full-redraw.md` §2). VideoToolbox and preview renders were bound by the page: the Mac was 50 to 55% idle with VT and about 60% idle with preview. With release shell 149, VT is bound by the media engine instead (previous section). Preview has not been profiled on shell 149.

## What changed in 0.4.0

Four changes landed in 0.4.0. The first three below (T, X, D) give byte-identical output, and purity passes with them. In the table, "Share" is the variant's median as a share of 0.3.9's median in the same rounds: sandboxed, cold `.work`, bench film (`docs/perf-gap/REPORT.md` §4).

| Change | What it does | Measured |
|---|---|---|
| Shell swap | Release Chrome for Testing 149.0.7827.155 replaces the 157.0.8080.0 DCHECK build. | Readback in a full render fell from about 5.0 s to 0.55 s (`CHANGELOG.md` 0.4.0). A sandboxed probe read back in 552 ms against 5,033 ms (`docs/bench/lean-study.md`, 0.3.9 re-run). |
| T: TCP encoder input | Encoders read from loopback TCP, not a stdin pipe. | 94% (n=3). Pipe micro-benchmark, 600 frames: stdin 0.70 to 2.79 s, TCP 0.30 to 0.38 s. |
| X: delta frames | The page sends only changed 16 KB blocks. | T+D+X 82% against T+D 88% (n=4). 18.1% of blocks change on the bench film. |
| D: module cache | The install keeps its own Deno module cache. | 96% (n=3). |

Together, T, X and D took 6.57 s against 7.47 s for 0.3.9: 88% of 0.3.9's time (final set, 5 rounds, load 4.8 to 6.0). Across both sets (9 runs per arm), the share was 85%. The encoder default change came on top: in the §11 sweep, the full render went from 5.6 to 6.2 s to 4.0 s.

Limits of these numbers:

- **Shell swap.** It changed both arms' bench times: 0.3.8 and 0.3.9 both took 137% of fframes' time, because both arms ran faster in the second session (`docs/bench/lean-study.md`).
- **Delta frames.** The gain depends on the film. On a film where most of each frame changes, the compare adds about 0.9 CPU s for little saving (`docs/perf-gap/REPORT.md` §5).
- **Module cache.** Most of its gain is specific to the bench. The bench gives every run a fresh `HOME`, so Deno recompiled every module on every run. A user with a warm Deno cache sees little of the gain (`docs/bench/audit-0.4.0.md` finding 7).
- **Attribution.** T and D were timed alone in round 1. X was timed only on top of T+D, in round 2.
- **Coverage.** None of these changes was tested on Linux or on other films.

## Bench timing results

P4 is the bench's render-speed test. It runs on the bench film, sandboxed, with cold render caches. Each arm runs one render at a time, n=3, with arm order rotated. From movas 0.4.0 on, movas's scored bench renders use `--final`, so that its shipping encode is timed against the other arms' shipping encodes (`docs/bench/render-final.md`).

| P4 on movas 0.4.0 `--final` | movas median | Share of fframes' time | Share of Remotion's time |
|---|---|---|---|
| Full render | 6.09 s | 98% | 24% |
| No-op render (all cached) | 0.75 s | 13% | 4% |

Source: `docs/bench/lean-study.md`, "P4 re-run on movas 0.4.0 with `render --final`". Notes on reading the table:

- **Tie.** 98% of fframes' time is a tie under the bench's 80 to 120% band.
- **Earlier session.** A sandboxed 0.4.0 candidate at the same setting measured 89% of fframes' time in an earlier session (`docs/perf-gap/REPORT.md` §10).
- **The iterate default is not the comparison.** It measured 75% of fframes' time, but it times movas's iterate mode against the other arms' shipping encodes. Its video bitrate was 522% of fframes', at Constrained Baseline (`docs/bench/audit-0.4.0.md` finding 1).
- **Output.** The `--final` output is H.264 High at 0.58 Mbps of video, against fframes' 0.50 Mbps.

The other phases and their limits are in [benchmarks.md](benchmarks.md).

## Tried and dropped

| Idea | Measured | Why dropped | Source |
|---|---|---|---|
| VideoToolbox as the default | 9.5 s against 5.8 s for x264 medium crf 16, n=1, shell 149 | Slower than x264 on this Mac after the page got faster. On the old build its file was about 70% larger at matched small-text quality | `docs/perf-gap/REPORT.md` §8; `docs/perf-full-redraw.md` §6 |
| Readback through WebGPU | Master 101% of baseline; VT 89% and preview 110%, against 83% and 96% for the worker socket alone; one preview wrote a different stream | No gain, slower where the page sets the pace, one nondeterministic output | `docs/perf-full-redraw.md` §2.3, §2.5 |
| GPU-side hashing for purity | Readback is at most 0.8 s of a 14.4 s half-scale purity pass | Too little to gain | Owner's notes; no evidence file in the repo |
| Stage GPU work (three.js stage program) | movas 0.2.2, older 3,151-frame film: the changes that cut GPU time (stage at output scale, less MSAA, a cheaper mirror) cut the half-scale loop by 1.4 to 3.8 s, each with a pixel cost | Visible on edges for the stage-scale and MSAA changes; the mirror change did not change iteration speed. Only pixel-identical changes were kept | `docs/perf-stage-gpu.md` |
| More encoders, deeper feed queue | `--encoders=8`/`10`: 97 to 105% of baseline; `--feedq=180`: 110% and 115%; 4, 5 or 8 encoders on 0.4.0's pipeline: 107%, 102%, 99% | No gain or a loss | `docs/perf-floor.md` §6.1; `docs/perf-gap/REPORT.md` §4 |
| x264 thread count | Threads 1 to 3 with 6 to 11 encoders: 6.7 to 7.4 s, within noise | No gain | `docs/bench/lean-study.md`, 0.3.9 re-run |
| Shell flags, early audio start | Spawn to `hello` unchanged; audio early 100% | No gain | `docs/perf-gap/REPORT.md` §4 |
| Raw chunk files instead of a stream | Not built | About 5.5 GB of SSD writes per render | `docs/perf-gap/REPORT.md` §4 |
| Two pages in parallel | 8.21 to 8.36 s against 8.27 to 8.58 s single (0.3.8, DCHECK shell, 3 paired rounds) | No gain: a shared resource bounded the copy | `docs/bench/lean-study.md`, 0.3.8 re-run |
| Frame dedupe | Only 47 of 3,091 frames equal their predecessor (older film) | Little to save | `docs/research-alternatives.md` §3, Rejected |
| Per-frame reuse inside a chunk | 83 to 96% of redrawn frames really differ | Little to save; H.264 splices only at keyframes | Owner's notes; no evidence file in the repo |
| Browserless or native compositor | At most about 2 s of 6.2 s on a note; GL programs, not the 2D compositor, take most of the draw | Parked by the owner's ruling: the browser stays, because agents already know Canvas 2D, three.js and HTML. The x264 bound would also remain | `docs/research-alternatives.md` §3, Rejected |

On the stage work in particular: the goal was to cut the page's draw CPU on a three.js-heavy film to under a second. Most of that cost was the film's three.js program, not the compositor. The kept changes were pixel-identical: a compositor skip of covered ops in 0.2.2, and four changes in the film's own stage program. A master render is bound by x264, so a shorter frame loop barely shortens it (`docs/perf-stage-gpu.md`).

## Linux

Linux is not supported. It was measured only as an experiment, on an early build (before 0.1.0), with one film. Source: the owner's notes; no evidence file is in the repo.

- **Intel iGPU.** On Intel Iris Xe through Mesa 25.0.7 ANGLE Vulkan, the whole 3,091-frame film (1080x1920) rendered in 65.0 s.
- **NVIDIA.** It fails: the headless shell needs `VK_EXT_headless_surface`.
- **SwiftShader.** It needs `--enable-unsafe-swiftshader` and took about 2 h per film.
- **Untested.** No 0.4.x change was tested on Linux. The audio encoder `aac_at` is macOS AudioToolbox.
