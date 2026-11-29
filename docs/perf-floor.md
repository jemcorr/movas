# Full-redraw floor: time budget, floors and the gap

Machine: M3 Pro (5 performance cores, cpu 6 to 10; 6 efficiency cores, cpu 0 to 5), 18 GiB, macOS 27.2.1, Deno 2.9.8, ffmpeg 9.1. Build: movas 0.3.8 (the working tree of 2026-11-28, equal to `bench/tools/movas-0.3.8` in `runtime/` and `programs/lib.js`), run from an install copy in the session scratchpad. Shell: release Chrome for Testing 149.0.7827.155 headless shell (`vendor/_dl-149.0.7827.155/...`) unless named. Film: an APFS clone of `bench/lean-runs/P4r038-movas-1/work`, 1,800 frames, 1080x1920, 30 fps, 60 chunks of 30 frames, 59 of them drawn (two chunks are identical, and the second one is not drawn again). Command: `./movas render --nocache --out=<abs path in the film folder>`, with the audio mix cached, as in the bench's film folder. Output md5 of every default render in this session: `4ac6dfac22086fa4d19f4a5ae76c4578`.

The timing work stopped early. At 23:26:06 `bench/lean-runs/tricky-v038-idle/run.log` got its "idle at" line, so an agent benchmark had started. The last render of this session ran from about 23:26:05 to 23:26:13, so it overlapped the first 7 s of that benchmark's "cuts" phase; its result is excluded below, and the benchmark's first seconds may carry its load. No render ran after that. Everything below comes from the runs made before 23:26:05. The parts that this left unmeasured are listed in section 7.

## 1. Result

- Baseline full redraw: 6.77 s median wall (6.59 to 6.97 s, n=4, load average 2.4 to 5.1). The first render of the session took 11.17 s: it ran at a load average of 18.6 and with a new, cold shell profile (plan 0.71 s against 0.28 to 0.31 s), so it is excluded.
- The frames phase is bound by CPU throughput. During it the performance cores are 97% busy and the efficiency cores 72% busy (one instrumented run, 100 ms samples). The page waits for acks for 4.5 to 4.9 s of its 6.0 to 6.4 s loop. It is not the page that sets the pace.
- Measured floors: x264 alone on the exact frames 3.2 to 3.4 s; the page alone (draw, readback and socket, with Deno acking at once) 2.9 to 3.1 s; draw plus readback alone 0.83 to 0.87 s; fixed time outside the frame stream about 0.68 s (0.47 s before the first frame, 0.21 s after the last encoder exits).
- Floors combined: about 4.0 s if the page cost x264 nothing (perfect overlap), and about 5.0 s if the page's CPU shares the cores with x264 at x264's own efficiency (the CPU-throughput floor). The second one is the realistic floor on this Mac with the current page and transport. The hypothesis of 5 to 5.5 s holds as that CPU-throughput bound.
- Gap: the baseline is 1.8 s (26% of its wall time) above the 5.0 s floor. About 1.0 s of it is lower core use than x264 alone gets (efficiency cores 28% idle, plus background load), and about 0.95 s is extra CPU in the coupled render (x264 +4.5 CPU s, Deno's pipe writes +2.5 CPU s, page side +1.3 CPU s). These are model estimates, built from measured CPU seconds (section 5).
- Flags tested (2 rounds, same bytes): `--encoders=8` and `--encoders=10` gave no gain (97 to 105% of baseline). `--feedq=180` was slower in both rounds (110% and 115%). Do not adopt either.
- No code change was timed before the stop, so this report recommends none for adoption. Section 6 ranks the next experiments by expected gain.

## 2. Method

- Install: the repo's tracked files minus `bench/`, `docs/`, `prototypes/`, plus the untracked `runtime/canvas-defaults.js`, `runtime/fonts.ts` and `tool/bed.ts`; `vendor/three` is a symlink to the repo's. The film copy's `.movasrc` names that install, has no `MOVAS_SHELL` line, and uses port 4993. `HOME` and `TMPDIR` point to empty folders in the scratchpad, not to the bench's `home/` (it is empty, so the conditions are the same; nothing was written under `bench/`).
- Timing renders (`bin/run.sh`): `/usr/bin/time -p`, the render's own `ms` and `page` JSON, the load average before the run, and the output md5. One render at a time. `run.sh` and `diag.sh` check `tricky-v038-idle/run.log` before each render. The null-sink, `sample` and x264-alone runs were started by hand, all before 23:25, without that check.
- Instrumented render (`bin/diag.sh`, one run, `d1`): it adds timestamps to `render.ts` under `MOVAS_PROF` (frame arrival, chain start, ack, and each chunk's slot request, slot grant, last frame queued, stdin closed and exit), a `ps` snapshot of the render's processes when the page says `done`, an ffmpeg wrapper that logs each encoder's wall span and rusage, a per-core busy sampler (100 ms), and a `ps` sampler (250 ms). Its output had the baseline md5, and its wall time (6.93 s) is within the baseline spread.
- Page alone: `render.ts --sink=null` (instrumentation only: Deno acks each frame on arrival and writes nothing). n=5, plus one run under `sample` at 1 ms (that run was slowed to 4.56 s, so only its proportions are used).
- x264 alone: a lossless render (`--preset=ultrafast --crf=0 --noaudio`) decoded to 59 raw files, one per drawn chunk (5.1 GB). These were encoded with the render's exact ffmpeg arguments, N at a time in film order, after the files were read once to warm the page cache. All 59 outputs are byte-equal to the chunk files in the default render's cache (59 of 59), so the frames are exact.
- Scripts, logs and the instrumentation patch are in the session scratchpad under `floor/` (path in section 9).

## 3. Time budget of a full redraw

### 3.1 Baseline runs

| Run | Load avg | Wall | render.ts total | Plan | Frames | Concat | Page draw | Page readback | Page ack wait |
|---|---|---|---|---|---|---|---|---|---|
| base-2 | 4.27 | 6.97 s | 6.78 s | 0.28 s | 6.41 s | 0.07 s | 0.73 s | 0.50 s | 4.89 s |
| base-4 | 4.57 | 6.64 s | 6.43 s | 0.29 s | 6.06 s | 0.07 s | 0.71 s | 0.52 s | 4.54 s |
| base-6 | 5.08 | 6.59 s | 6.38 s | 0.30 s | 6.01 s | 0.07 s | 0.71 s | 0.51 s | 4.51 s |
| round 0 base | 2.40 | 6.89 s | 6.68 s | 0.31 s | 6.24 s | 0.13 s | 0.77 s | 0.52 s | 4.66 s |
| d1 (instrumented) | not recorded | 6.93 s | 6.72 s | 0.28 s | 6.33 s | 0.10 s | 0.70 s | 0.49 s | 4.83 s |
| excluded: base-0 (first run, cold profile) | 18.64 | 11.17 s | 10.13 s | 0.71 s | 9.33 s | 0.09 s | 1.03 s | 0.66 s | 7.23 s |
| excluded: round 1 base (overlapped the benchmark's start) | 8.42 | 7.95 s | 7.73 s | 0.29 s | 7.36 s | 0.07 s | 0.77 s | 0.50 s | 5.55 s |

Median of the four clean timing runs: wall 6.77 s, frames phase 6.15 s. The time outside `render.ts` (launcher, `cli.ts`, its git checks, `render.sh`, Deno start, the read-back check, the copy out of `.work`) is 0.20 to 0.21 s in every clean run.

### 3.2 Timeline of one render (d1, 6.98 s from the script's start to its end)

| From | To | Duration | What |
|---|---|---|---|
| 0.00 s | 0.17 s | 0.17 s | launcher, `cli.ts` start and its git checks, `render.sh`, Deno start of `render.ts` |
| 0.17 s | 0.18 s | 0.01 s | compile and cache keys |
| 0.18 s | 0.33 s | 0.15 s | shell start to the page's `hello` |
| 0.33 s | 0.46 s | 0.13 s | job, module installs and plan pass (plan in page 0.05 to 0.06 s) |
| 0.47 s | 6.52 s | 6.05 s | 1,770 frames arrive at Deno: 3.42 ms per frame on average, inter-arrival median 2.30 ms |
| 6.52 s | 6.77 s | 0.25 s | the last encoder encodes its chunk after its last frame |
| 6.77 s | 6.88 s | 0.10 s | concat and the mux of audio |
| 6.88 s | 6.93 s | 0.05 s | ffprobe read-back check |
| 6.93 s | 6.98 s | 0.05 s | manifest, exit, copy out of `.work` |

The 59 encoders ran from 0.49 s to 6.77 s, 5.01 alive on average and 6 at most. Each one lived 0.53 s (median): its frames were queued in about 0.08 s, written in another 0.1 to 0.3 s, and then it encoded for 0.24 s (median, maximum 0.48 s) after its stdin closed. x264 at `medium` with a lookahead longer than the chunk does its main encode only at the end of the input, so a slot is busy with transfer for about half of its life. The slot wait (the chain waiting for a free encoder) totals 0.64 s, maximum 0.10 s at a time. The feed queue (`--feedq=60`) was full when 1,710 of the 1,770 frames arrived: the chain waits on the encoders' stdin almost all of the time. A frame took 22.6 ms from arrival to ack (median; 90th percentile 58.6 ms).

### 3.3 CPU per process (d1)

| Process | CPU | Note |
|---|---|---|
| x264 encoders (59 ffmpeg processes, rusage) | 33.1 s (user 27.5, system 5.6) | 0.56 CPU s a chunk, 1.05 cores over each encoder's life |
| Deno (`render.ts`) | 4.94 s | 973 MB resident at the end |
| Chrome renderer | 3.82 s | |
| Chrome network service | 2.30 s | |
| Chrome GPU process | 1.94 s | |
| Chrome browser process | 0.14 s | |
| mux ffmpeg | 0.06 s | |
| Total of the render | about 46.3 s | over 6.93 s of wall time: 6.7 cores on average |

Core use in the frames phase (0.46 to 6.78 s, 61 samples): performance cores 4.85 of 5 busy (97%), efficiency cores 4.32 of 6 (72%), 9.17 of 11 in total. The performance cores stay at 0.9 to 1.0 in almost every sample. The efficiency cores dip to 0.3 to 0.6 in short spells (for example at 0.9 s, 1.5 s, 3.0 s and 5.4 s). Everything not in the table (Spotlight, WindowServer, the desktop apps, and the two samplers of this run) took the other 1.9 cores, roughly; this run does not split that load further.

### 3.4 Critical path

The frames phase (91% of the wall time) has no single serial chain that sets its length. The page is idle for most of it (4.5 to 4.9 s of ack wait), the chain in Deno waits on the encoders' stdin for 1,710 of 1,770 frames, and the performance cores are saturated. The wall time is set by the CPU work that all processes need and by how much of the machine they can use. The serial parts are the 0.47 s before the first frame and the 0.46 s after the last one (of which 0.25 s is the last chunk's own encode).

## 4. Measured floors

### 4.1 x264 alone (encode floor)

The 59 drawn chunks from raw files, with the render's exact arguments (`medium`, crf 16, 3 threads, closed 30-frame GOPs), N encoders at a time in film order. The outputs are byte-equal to the default render's chunks.

| Encoders at a time | Input | Wall | CPU (user + system) | Chunk wall, median |
|---|---|---|---|---|
| 4 | file | 3.94 s, 3.88 s | 25.8 s, 25.6 s | 0.24 s |
| 6 | file | 3.30 s, 3.32 s, 3.29 s | 28.6 s, 28.5 s, 28.8 s | 0.31 s |
| 6 | pipe (a Python writer) | 3.62 s (n=1) | 29.5 s | 0.34 s |
| 8 | file | 3.30 s, 3.21 s | 31.0 s, 30.6 s | 0.40 to 0.43 s |
| 11 | file | 3.35 s, 3.36 s | 32.0 s, 32.0 s | 0.55 to 0.60 s |

Load average 5.2 to 9.8 during these runs; the background was not controlled. The encode floor with the default output is 3.2 to 3.4 s (N = 6 to 11). The CPU seconds grow with the number of encoders at a time (25.7 s at N=4, 32.0 s at N=11) while the wall time stays flat. A likely cause is that more of the work lands on efficiency cores, which take more CPU seconds for the same work; this was not measured. A pipe input costs about 0.3 s of wall time and 0.9 CPU s more than a file input (n=1).

A one-frame encode with the same arguments takes 0.05 s wall and 0.03 to 0.04 CPU s, and ffmpeg's start alone 0.02 CPU s, so the 59 process starts cost about 1.8 CPU s in a render.

### 4.2 The page alone (page floor)

`--sink=null`: Deno acks every frame as it arrives and writes nothing. n=5.

| Measure | Value |
|---|---|
| Frames phase | 2.93 to 3.09 s (median 3.03 s); 5.5 GB in about 1.8 GB/s |
| Page draw | 0.59 to 0.62 s |
| Page readback | 0.23 to 0.25 s |
| Page ack wait | 2.06 to 2.18 s |
| CPU (n=2, equal to 0.01 s) | renderer 3.24 s, network service 1.95 s, GPU process 1.45 s, browser 0.12 s, Deno about 2.4 s: about 9.1 CPU s |

Draw plus readback, the page's own work, is 0.83 to 0.87 s; the rest of the page floor is the socket. A `sample` of every process at 1 ms (the run slowed to 4.56 s, so only proportions count) shows no saturated thread: the Deno main thread was 39% busy (`recvfrom`, `fastwebsockets` unmask, `memmove`), the network service's IO thread 32% (`sendto`), the renderer's sender worker 24% (`memmove`, the copy in `send()`), the renderer's main thread 12%, the GPU main thread 7%. So the page floor is set by the socket's latency, not by one thread's CPU. That fits the mechanism that `runtime/sender.js` describes (Blink pumps each 3.1 MB message through the data pipe in slices), but this session did not test the mechanism.

The pinned shell (Chromium 157 DCHECK build) was not run in this session. Its readback of 6.3 to 6.6 s per film (owner's figure) is longer than this whole frames phase, so with that shell the page sets the pace.

### 4.3 Fixed time

From d1: 0.47 s before the first frame reaches Deno (0.17 s launcher, `cli.ts` and Deno starts; 0.15 s shell start; 0.13 s job, module installs and plan pass), and 0.21 s after the last encoder exits (concat and mux 0.10 s, read-back check 0.05 s, manifest, exit and copy 0.05 s). The last chunk's encode after its last frame (0.12 to 0.25 s in d1) is part of the encode floor, not of this. A no-op cached render and `--planOnly` were not run before the stop. The bench's own no-op render in `P4r038-movas-1/render-noop.log` took 0.90 s, with the pinned shell under the bench sandbox, so it is not directly comparable.

A new shell profile costs about 0.4 s once: the session's first render used port 4993, so it made a new profile, and its plan phase took 0.71 s against 0.28 to 0.31 s afterwards.

### 4.4 Lossless render (x264 almost free)

`--preset=ultrafast --crf=0 --noaudio`, n=1: wall 5.55 s, frames phase 4.90 s, page ack wait 3.59 s; Deno, ffmpeg and the browser process used 21.5 CPU s together (renderer, GPU and network service not counted). With x264 almost free, the frames phase is still 1.9 s longer than the page floor. The extra time is in moving the frames from Deno into 59 ffmpeg processes and in their lossless encode, which this run does not split.

### 4.5 Floors combined

| Floor | How | Estimate |
|---|---|---|
| Perfect overlap | max(encode 3.2 to 3.4 s, page 2.9 to 3.1 s) + fixed 0.68 s | about 4.0 s |
| CPU throughput | (x264 28.6 CPU s + page side 9.1 CPU s) at the 8.7 cores x264 alone uses (28.6 CPU s in 3.30 s), + fixed 0.68 s | about 5.0 s |

The perfect-overlap floor needs a page and a transport that take no CPU away from x264. On this Mac the performance cores are saturated, so they would have to cost nothing, which a browser page cannot do. The CPU-throughput floor keeps today's page and transport and removes only the coupling losses (section 5). It assumes that the page side's CPU seconds cost x264 as much as its own. The page side runs mostly at default QoS on the performance cores, so that is a fair assumption, but it is not measured.

## 5. The gap and its causes

The baseline median (6.77 s) is 1.8 s above the CPU-throughput floor (5.0 s) and 2.8 s above the perfect-overlap floor (4.0 s). The split below uses d1, the run with per-process CPU: its frames phase took 6.33 s, against 4.33 s at the CPU-throughput floor, so 2.0 s to explain. Each figure is measured CPU seconds turned into wall time at the 8.7 cores that x264 alone uses. That makes each one a model estimate, not a direct measurement.

| Rank | Cause | Evidence | Estimate |
|---|---|---|---|
| 1 | Lower core use than x264 alone gets | In the frames phase the render's processes used about 7.1 cores against 8.7 for x264 alone. The machine had 1.8 cores idle (1.7 of them efficiency cores) and about 2.0 cores busy with other processes (Spotlight, WindowServer and the desktop apps, plus this run's two samplers). This run does not separate the two. | about 1.0 to 1.1 s |
| 2 | x264 needs more CPU in the coupled render | 33.1 CPU s against 28.6 s alone (+4.5 CPU s, +16% a chunk). The pipe input explains about 0.9 CPU s (section 4.1). The rest matches the alone runs at N=11 (32.0 CPU s), so one hypothesis is that more x264 work runs on efficiency cores while the page side holds performance cores. Not measured. | about 0.5 s |
| 3 | Deno writes 5.5 GB into 59 pipes | Deno used 4.94 CPU s in the render and about 2.4 s with the null sink: +2.5 CPU s | about 0.3 s |
| 4 | The page side costs more at the render's slower pace | renderer +0.58, GPU process +0.48, network service +0.35 CPU s against the null sink | about 0.15 s |

Ranks 2 to 4 add up to about 8.4 CPU s, or 0.97 s. With rank 1 that is about 2.0 s, the gap in d1.

Below the CPU-throughput floor, the page side's own CPU (about 9.1 CPU s with the null sink, about 1.0 s of wall time at 8.7 cores) is the difference between the two floors. Of that, the socket path (the send copy in the renderer, the network service, and Deno's receive and unmask) is roughly 5 to 6 CPU s. Draw, readback, the plan pass and the module installs are the rest. This split is from the `sample` proportions and the null-sink CPU, and it is approximate.

Ruled out as causes, from d1:
- Slot waits: the chain waited for a free encoder 0.64 s in total, and `--encoders=8` and `--encoders=10` gave no gain (section 6).
- The page's own work: draw plus readback is 1.2 s of a 6.1 s loop, and the page waits for acks 4.5 to 4.9 s.
- The tail: the last chunk's encode after its last frame is 0.12 to 0.25 s.

## 6. Changes

### 6.1 Tested: flags only (same output)

Expected gains, written before the runs: `--encoders=8` and `--encoders=10`, 0 to 8%: the efficiency cores are 28% idle, and a slot holds its chunk during the transfer, so more slots could give the scheduler more runnable x264 threads. `--feedq=180`, 0 to 5%: the queue is full for 1,710 of 1,770 frames, but a deeper queue only moves the buffering, and the slot count still caps the encoders. `--encoders=10 --feedq=180`: as the two together.

Rounds alternate the order (round 0 forward, round 1 reversed), one render at a time. Round 1's baseline ran last, at 23:26:05, and overlapped the benchmark's start, so it is excluded, and each share below uses the baseline median of section 3.1 (6.77 s, n=4).

| Variant | Round 0 | Round 1 | Share of baseline median | md5 |
|---|---|---|---|---|
| baseline | 6.89 s (load 2.40) | excluded (7.95 s, load 8.42) | 100% | `4ac6dfac…` |
| `--encoders=8` | 6.85 s (load 3.08) | 7.01 s (load 8.02) | 101%, 104% | `4ac6dfac…` |
| `--encoders=10` | 7.08 s (load 3.55) | 6.60 s (load 7.37) | 105%, 97% | `4ac6dfac…` |
| `--feedq=180` | 7.48 s (load 4.07) | 7.78 s (load 6.44) | 110%, 115% | `4ac6dfac…` |
| `--encoders=10 --feedq=180` | 6.96 s (load 4.91) | 7.11 s (load 5.31) | 103%, 105% | `4ac6dfac…` |

n=2 for each variant, below the 3 rounds that were planned. The run-to-run spread of the baseline is 0.38 s (6.59 to 6.97 s). More encoders: no gain that this spread can show. `--feedq=180` was the slowest run in both rounds, 0.6 to 0.9 s over the round's other runs, with less CPU on the Deno, ffmpeg and browser processes (37.1 and 37.3 CPU s, against 38.8 to 40.6 s in the other clean renders) and a shorter page readback (0.38 s, against 0.42 to 0.55 s). The cause is not established. The owner's earlier single unpaired pair, with the pinned shell, looked about 0.7 s faster with `--feedq=180`; on the 149 shell it did not repeat. Purity does not apply: no file in `runtime/` or `programs/` changed.

### 6.2 Not tested: the next experiments, by expected gain

No code change was timed before the stop. These are the candidates that the measurements above point to. The expected gains are bounded by the measured CPU seconds and are not results.

1. Encoder threads (a setting change, so the output bytes change, as the threads count is in the encoder key). Run x264 alone first (section 4.1 method, about 3 s a run): `-threads 1` and `2`, with N from 6 to 11. Expected: unknown sign. If fewer frame threads cut x264's CPU by 10 to 20%, the gain is 0.3 to 0.6 s. But a chunk's encode after its last frame gets longer with one thread, and that adds to the tail.
2. Encode in the Deno process (libx264 through FFI, or another way to avoid one ffmpeg process and one pipe for each chunk). This removes the pipe writes (2.5 CPU s in Deno), ffmpeg's pipe reads (about 0.9 CPU s) and 59 process starts (about 1.8 CPU s). Expected: up to 0.6 s (9% of baseline). It is a large change, and the bytes may not equal ffmpeg's libx264 wrapper with mp4 output; that is not established.
3. Fewer bytes on the socket: send only the row bands that changed since the last frame, and let Deno rebuild the whole frame before it writes it. The socket path is roughly 5 to 6 CPU s. Expected: that share of the bytes that do not change, times about 0.6 s. The share depends on the content and was not measured for this film. The pipes into ffmpeg still carry whole frames.
4. Fixed costs: start the shell while `cli.ts` runs its git checks and `render.ts` hashes its files. Expected: up to about 0.1 to 0.15 s, which is the overlap of the 0.17 s before `render.ts` with the 0.15 s shell start. The plan pass (0.13 s) and the concat, mux and check (0.15 s) leave little to cut.
5. Not worth trying, from this data: more encoder slots, a deeper feed queue, a bigger page window (the page waits on the feed queue, not on its window of 12), and a faster page (the page is idle 75% of the loop).

## 7. Not established

- The split of rank 1 (section 5) between idle efficiency cores and other processes on the Mac. A run with no background load, or with the samplers off and the core sampler only, would separate them.
- Why x264 takes 16% more CPU for each chunk in the coupled render. The efficiency-core hypothesis needs per-core attribution, which this session did not have (no `powermetrics` without root).
- Why `--feedq=180` was slower (n=2).
- Any gain from the candidates in section 6.2: none was built or timed.
- Fixed costs from their own runs: a no-op cached render and `--planOnly` were not run. Section 4.3 takes them from d1's timeline.
- The pinned shell and the other Chrome for Testing versions: none was run in this session. The readback numbers in section 4.2 come from the owner.
- Behaviour under the bench's load (load average 18 to 20). Every clean run here was at 2.4 to 5.1. The one loaded run (11.17 s at 18.6) also had a cold shell profile, so it does not isolate the load's cost. The owner's figure for the 149 shell at that load is about 9.0 s, so the load costs about 2.2 s (about 33% of this session's baseline), if both figures hold.
- The comparison with fframes. Its 7.55 s median comes from the bench, under conditions that this session did not reproduce. A paired run of both tools at the same load is needed before the two numbers are compared.
- The 2 rounds of section 6.1 are fewer than the 3 that were planned. The round-1 baseline is excluded (it overlapped the benchmark's start), so each variant's share uses the median of 4 clean baseline runs, not its own round's baseline.

## 8. Recommendation

- Adopt no change from this session. The flags tested give no gain (`--encoders`) or a loss (`--feedq=180`), and no code change was timed.
- For the bench: run movas with a release shell (the 149 build here). With it, the page alone takes 2.9 to 3.1 s, so x264 sets the pace. With the pinned DCHECK shell, the readback alone (6.3 to 6.6 s, owner's figure) is longer than this whole frames phase. Compare movas with fframes in paired runs at the same load. This session's baseline is 6.77 s at a load average of 2.4 to 5.1, against the owner's 9.0 s at 18 to 20.
- What is realistic without leaving the browser: the CPU-throughput floor is about 5.0 s (74% of the baseline). Candidates 1, 2 and 4 of section 6.2 together are bounded at about 1.0 to 1.3 s, which would give about 5.5 to 5.8 s (81 to 86% of baseline). This is a projection from CPU seconds, not a measurement. Below 5.0 s, the page side's own CPU (about 9 CPU s) has to shrink. Candidate 3 is the only lever found for that, and its size depends on the content.
- Order of the next work, when the Mac is idle again: candidate 1 (x264 alone, minutes), then candidate 4 (small, the bytes stay the same), then candidate 2 or 3 as a prototype with its expected gain stated first.

## 9. Files

Copied to `docs/perf-floor/` on 2026-11-28. The session scratchpad that held them was trashed. `inst/` was removed on 2026-11-29: it equalled tag `v0.3.8` plus `prof-instrumentation.patch`, so `git archive v0.3.8` plus that patch rebuilds it. Not copied: `film/` (the film copy and its outputs), `raw/` (the 59 raw chunks, 5.1 GB; rebuild them with a render), `encout/`, `tmp/` and the compiled `bin/cpusamp` (build it from `src/cpusamp.c`). The list below is the original layout:

- `inst/`: the install copy. Its `runtime/render.ts` has the diagnostic hooks (`MOVAS_PROF`, `--sink=null`), and its `render.sh` adds `ps` to `--allow-run`. `prof-instrumentation.patch` is that diff, kept for the next session, and it is not meant for adoption.
- `film/`: the film copy (`out/runs/` holds every output). `raw/`: the 59 exact raw chunks (5.1 GB) and `chunks.json`, ready for more x264-alone runs.
- `bin/run.sh` (timing render), `bin/diag.sh` (instrumented render), `bin/anal.py` (its analysis), `bin/enc_alone.py` (x264 alone), `bin/rounds.py` (paired rounds), `bin/cpusamp` and `src/cpusamp.c` (per-core sampler), `wrap/ffmpeg` and `src/ffwrap.c` (encoder rusage wrapper), `bin/pssamp.py`, `bin/leaf.py` (self time from `sample` output).
- `runs.jsonl` (every timing render), `diag/d1/` (the instrumented run's event log, encoder log, core and ps samples), `samples/` (the `sample` call graphs of the null-sink run), `logs/`.
