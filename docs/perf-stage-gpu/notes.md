# stage-gpu notes (three.js stage GPU cost, benchmark film, M3 Pro)

Worktree: /Users/eduardocorrea/git/movas/.claude/worktrees/agent-adf4dad439ab87865 (branch worktree-agent-adf4dad439ab87865).
It started at dbbd39d (master history), not at the bench release; fast-forwarded to 8d3fce2 (release 0.2.2, B+D committed as 3566965).
Film copy: film/ (clean, .movasrc port 5261). Lab: lab/ (tree copy + bin/lab_patch.py: knobs, raw dumps, gl report, prof),
film-lab/ (film copy + bin/film_lab_patch.py: stage knobs). Scripts: bin/. Runs: runs/<tag>/.

## Machine state
- 2026-11-25 21:10: load 4; mediaanalysisd ~120% CPU (Photos analysis, may use GPU), WindowServer 35%, Backblaze bzfilelist 16%.
  A Remotion chrome-headless-shell from bench/lean-runs is open at about:blank (idle).

## Baseline (clean worktree 8d3fce2 + clean film, hash-only --nocache --noaudio, full scale)
- base-f1: wall 20.84, loop 18.14, draw 7.66, read 10.19.
- lab0-f1 (lab, knobs off): loop 18.05, 0 frames differ from base-f1. Stage renders 1985 (4.34 s CPU, 2.18 ms each), wall 453 (0.98 s).
- WEBGL_multisampled_render_to_texture: absent, also with --enable-webgl-draft-extensions. MAX_SAMPLES 4.
- Baseline pairs agree: base-f1 vs base-f2 0 of 3151 frames differ; base-h1 vs base-h2 0 differ.
  base-f2 loop 18.82 wall 21.27; base-h1 loop 13.23 wall 15.02; base-h2 loop 13.10 wall 14.93.

## Machine state, later (21:36)
- load 6.8. mediaanalysisd 287% CPU (2 h elapsed), Kandji ESF extension 91%, VT encoder/decoder XPC services active
  (not ours), Backblaze bzfilelist 4%. Remotion shell from bench/lean-runs still at about:blank. Not ours: left alone.

## Profile (how measured)
- Counting wrappers (renderer.info, autoReset off) on a 6-car stage frame: 87 draw calls, 2,155,334 triangles per frame;
  the mirror pass alone is 43 calls, 1,077,666 triangles (it redraws the whole scene from below). 1-car frame: 19 calls, 467k tris.
- CPU issue of the stage (performance.now around texture()): 3.4-3.7 ms (6 cars), 0.8-0.9 ms (1 car); whole film 4.3-4.6 s
  for 1,985 renders. nomirror diagnostic: 4.42 -> 1.50 s, so the mirror pass is ~2.9 s of renderer CPU.
- gl.finish() is a flush in Chrome (0.01 ms). True sync = 1x1 readPixels (labSync). Serial bench (labSync before and after
  texture()): serial time = CPU issue + ~0.3 ms, and it does not move with tiny RT, msaa0 or mirror 0.5. The GPU work of
  one stage frame is hidden under its own issue time when run serially.
- EXT_disjoint_timer_query_webgl2: values (e.g. 6.26 ms) exceed the serial wall time (3.9 ms). Metal timestamps are per
  encoder and include gaps; not usable as GPU time.
- ioreg GPU "Device Utilization": 86% during the loop vs 25% idle background (mediaanalysisd also uses it).
- Chrome trace (5 s window in the loop, JSON startup trace): renderer main thread 99% busy; CrGpuMain 21% busy
  (CommandBuffer::Flush 0.80 s); renderer WaitForCmd 1,106 calls x 0.4 ms; network IO thread 2.04 s; sender worker 0.94 s.
  The GPU process is not the bottleneck.
- Readback split (LABR counters in finishRead):
  full: loop 18.86, draw 8.26, getBufferSubData 8.44 s (2.68 ms/frame), fence polls 1.56 s (40,069 polls,
  2,261/3,151 ready at first poll), startRead 0.20 s.
  half: loop 13.51, draw 7.60, getBufferSubData 2.37 s (0.75 ms/frame), polls 3.12 s (92,965 polls, 1,732 at first poll).
- Per scene (bin/scene_split.py, sp-def-h / sp-def-f): no-stage scenes run 1.4-2.1 ms/f at half, 3.5-4.1 ms/f at full
  (getBufferSubData 2.7 ms of it). Stage scenes 3.9-7.3 ms/f half, 5.1-9.0 ms/f full. Poll waits sit in stage scenes.
- Model: loop = renderer main thread = draw CPU + getBufferSubData + fence-poll waits. Poll waits are the GPU-bound part
  (~1.3-1.6 s full, ~2.9-3.1 s half). In stage scenes CPU and GPU are about balanced, so cutting either alone moves little.

## Pixel identity (lab knobs vs base, 3151 frames each)
- 0 frames differ at full and half: nodepth, mirrorFirst, standins (F1), mirrorFirst+standins, nodepth+mirrorFirst+standins.
- Single runs (not paired, load 6-7): F1 full loop 18.66 (draw -0.5 s, read +0.5-1.0 s: saved CPU became poll wait).

## Readback probes (full scale, single paired runs, exact by construction, 0 frames differ each)
- getBufferSubData split into k pieces (gsplit): k=1 get 8.12 s; k=3 8.66; k=8 10.18; k=48 21.24. ~85 us fixed per call
  (a sync round trip), the rest per byte (~1.2 GB/s for 3.11 MB/frame). Splitting only adds round trips.
- PBO usage hint: STREAM_READ 8.07-8.16 s, DYNAMIC_READ 8.08, STATIC_READ 8.31. No effect.
- Conclusion: the 2.7 ms/frame full-scale readback is Chrome's MapBufferRange path; no exact JS-level lever found.

## Exact reuse across frames
- Stage params (pkeys knob, JSON of the state passed to programs.stage.texture): 1,985 calls, 0 equal to the previous
  call, 0 equal to any earlier call. Exact reuse of the stage or its mirror never applies in this film (the camera moves
  every frame, and the mirror's virtual camera follows it). Skipping by equality would be safe but has nothing to skip.

## Expected gains, stated before the paired timings
- nodepth (no depth resolve, MSAA depth not stored, both targets): main 1080x1920x4 depth resolve + store is ~70 MB of
  traffic per stage frame; expect 0.3-0.7 ms GPU per stage frame, visible only where the GPU is the limit (half scale).
- mirrorFirst: the nested mirror pass splits the main MSAA pass; store+load of color+depth ~130 MB per stage frame.
  Expect a similar GPU-only gain. Pixel-identical by construction (mirror target does not depend on the main pass).
- F1 (standins): CPU only (-0.5 to -0.7 s of issue). Expect ~0 loop alone (CPU and GPU balanced in stage scenes); expect
  it to pay off only on top of GPU cuts.
- ring 3/12: expect ~0. Poll waits are GPU-bound time, not fence latency; a deeper ring cannot overlap a GPU-bound run.
- msaa 2/0: expect -0.5/-1.5 s full. At half (stage at full res, then 2x minified) msaa0 should cost few pixels.
- mirror msaa0 / mirror 0.5 / mirror byte: -0.5 to -1 / -0.3 to -0.8 / 0 to -0.3 s; reflection sits under a 0.8 tint,
  so expect small pixel cost.
- F2 (stage at output scale): half only, ~-4 s (previous agent).
- depth prepass: not built. Apple GPUs remove hidden opaque fragments (TBDR HSR) already, and a prepass adds ~87 draw
  calls of CPU per stage frame to a CPU/GPU-balanced loop. Expected gain <= 0.
- shadows: none enabled. PMREM: once at install. Tone mapping/output: in the material shaders, no separate pass.
- stage-to-compositor copy: one full-frame textured quad (~0.1 ms GPU). A direct resolve into the compositor target is
  not exact: the stage texture has alpha (clear alpha 0) and is blended over what is below.

## Paired timings, batch 1 (bin/tbatch1.sh, log runs/tbatch1.log; lab tree + film-lab, hash-only --nocache --noaudio)
Load 6-9 throughout (mediaanalysisd 200-290% CPU, Backblaze bzfilelist up to 19%). Median [range] per side; delta = paired B-A.
| option | scale | rounds | loop A -> B | paired loop delta | paired wall delta |
|---|---|---|---|---|---|
| nodepth | half | 3 | 13.20 -> 12.49 | -0.71 [-0.74..-0.70] | -0.76 [-0.79..-0.75] |
| mirrorFirst | half | 3 | 13.28 -> 12.67 | -0.61 [-0.62..-0.57] | -0.63 [-1.22..-0.51] |
| F1 standins | half | 3 | 13.17 -> 13.23 | +0.06 [-0.16..+0.26] | -0.03 [-0.25..+0.05] |
| nodepth+mirrorFirst+F1 | half | 3 | 12.93 -> 11.53 | -1.52 [-1.60..-1.33] | -1.56 [-1.60..-1.44] |
| nodepth | full | 3 | | -0.50 [-0.65..-0.08] | -0.49 [-0.72..-0.07] |
| mirrorFirst | full | 3 | | -0.52 [-0.61..-0.27] | -0.56 [-0.69..-0.26] |
| F1 standins | full | 3 | -> 18.77 | -0.02 [-0.19..+1.44] | -0.01 [-0.27..+1.49] |
| nodepth+mirrorFirst+F1 | full | 3 | 18.82 -> 17.53 | -1.29 [-1.46..-1.16] | -1.32 [-1.47..-1.09] |
| ring 3 (tool) | half | 2 | 13.48 -> 13.44 | -0.04 [-0.17..+0.09] | -0.03 |
| ring 12 (tool) | half | 2 | 13.10 -> 13.16 | +0.06 [-0.00..+0.12] | +0.07 |
| ring 12 (tool) | full | 2 | 18.35 -> 18.36 | +0.02 [-0.15..+0.18] | +0.03 |
- F1 alone: draw -0.6/-0.7 s, poll +0.6/+1.0 s. CPU saved turns into fence wait: stage scenes are GPU-bound once the
  CPU is cut. With the two GPU cuts, the set beats their sum at half (-1.52 vs -1.32): F1 pays off on top of GPU cuts.
- Ring 12 moves poll time into getBufferSubData time (full: poll 2.08 -> 0.99, get 8.11 -> 8.79); total unchanged.
  Pipelining depth is not a lever. Ring 3 is also flat.
- FXAA lab knob (msaa 0 + FXAAShader pass into a second RGBA8 target): sanity run, frames 1200/2700 max |dY| 7,
  >2: 2.6-5.3% of pixels, >8: 0%. Image looks right (img/fxchk-f).

## Paired timings, batch 2 (bin/tbatch2.sh, log runs/tbatch2.log; 2 rounds A/B/A/B; A = {} unless noted)
Load 5-9, one run at 45 (bztransmit, mds, Kandji library manager burst at 22:20).
| option | half: paired loop delta | full: paired loop delta |
|---|---|---|
| F2 stage at output scale (S:"out") | -3.76 [-3.85..-3.67] | n/a (same as base) |
| main msaa 0 | -3.00 [-3.11..-2.89] | -1.91 [-2.02..-1.80] |
| main msaa 2 | -1.37 [-1.39..-1.35] | -0.94 [-1.04..-0.85] |
| main msaa 0 + FXAA pass | -2.56 [-2.60..-2.51] | -1.87 [-1.92..-1.82] |
| mirror msaa 0 | -2.29 [-2.57..-2.00] | -1.26 [-1.29..-1.22] |
| mirror 0.5 of output (was 0.75) | -1.29 [-1.40..-1.19] | -1.05 [-1.11..-0.98] |
| mirror UnsignedByte (was HalfFloat) | -0.79 [-0.86..-0.72] | -0.53 [-0.69..-0.38] |
Wall deltas track loop deltas within 0.1 s (see log).
F1 (standins) on top of a GPU cut (A = cut, B = cut + F1): draw always -0.4 to -0.85 s.
- F2, half: -0.53 [-0.60..-0.46] (poll 0.27 -> 0.36: CPU-bound after F2, F1 pays).
- nodepth+mirrorFirst, full: -0.94 [-1.18..-0.71]; half: -0.10 [-0.26..+0.05] (poll 1.71 -> 2.24: still GPU-bound).
- msaa 0, full: -0.12 [-0.59..+0.36]; mirror msaa0+0.5, full: +0.01 [-0.09..+0.10]. Inconclusive at 2 rounds.
Offscreen/transparent stage renders (lab2 counter): 1,985 of 1,985 stage renders are on screen at full opacity.
A tool-level skip of offscreen or invisible GL programs has nothing to skip in this film (op <= 0.0005 is already skipped).

## Pixel cost (raw yuv420p dumps from render.ts, bin/dbatch.sh + bin/yuvcmp.py; images in img/<option>-<scale>/)
Baseline dumps: runs/dump-base-f and dump-base-h (lab {} = base, 0 frames differ from base-f1/base-h1).
Every option changes the 1,985 drawn stage frames (runs 0-201 1018-1793 2144-3150) and no other frame.
| option | scale | mean dY changed | worst frame mean | >2 avg / worst | >8 avg / worst | max dY / dUV | worst frames |
|---|---|---|---|---|---|---|---|
| main msaa 0 | full | 0.127 | 0.506 | 0.59% / 2.62% | 0.341% / 1.35% | 201 / 32 | 1031 1032 1030 |
| main msaa 2 | full | 0.078 | 0.328 | 0.44% / 1.77% | 0.239% / 0.97% | 196 / 26 | 1034 1032 1033 |
| msaa 0 + FXAA | full | 0.241 | 1.678 | 2.36% / 15.85% | 0.917% / 9.33% | 193 / 34 | 1 0 2 |
| mirror msaa 0 | full | 0.010 | 0.052 | 0.09% / 0.56% | 0.019% / 0.12% | 43 / 14 | 4 3 6 |
| mirror 0.5 | full | 0.013 | 0.068 | 0.12% / 0.77% | 0.021% / 0.13% | 42 / 13 | 5 2 3 |
| mirror byte | full | 0.015 | 0.084 | 0.15% / 1.44% | 0.014% / 0.27% | 39 / 11 | 2164 2163 2165 |
| F2 output-scale stage | half | 0.136 | 0.521 | 1.05% / 4.38% | 0.417% / 1.83% | 141 / 18 | 3 75 87 |
| main msaa 0 | half | 0.088 | 0.338 | 0.72% / 2.86% | 0.329% / 1.45% | 131 / 17 | 1031 1030 1032 |
| msaa 0 + FXAA | half | 0.211 | 1.564 | 2.34% / 15.79% | 0.817% / 9.03% | 122 / 19 | 1 0 2 |
- Main msaa 0 at full: visible stair-steps on car edges at 4x (img/msaa0-f/zoom-f1031-x471y596.png).
- FXAA is dominated: slower than msaa 0 (-1.87 vs -1.91 full, -2.56 vs -3.00 half) and 2-6x the pixel change. Dropped.
- Mirror cuts change the reflection under the 0.8 floor tint: one order of magnitude below the main-MSAA options.

## Mirror cull (mcull; exact; film-lab2 knob, clean code bin/film_mcull_patch.py)
- The mirror camera sits below the floor; each car's ring, glow, shadow, the hero's heat floor and the floor tint are
  FrontSide planes facing up above the mirror. In the mirror pass they never make a fragment, yet three.js issues them.
- Bench (serial, frame 2700 / 1300): mirror draws 43 -> 24 / 29 -> 16; total 87 -> 68 / 59 -> 46; triangles unchanged
  within 1.2k; stage CPU issue 2.7 -> 1.8 / 2.5 -> 1.8 ms.
- Pixel identity: 0 of 3151 differ, full and half, alone and with nodepth+mirrorFirst+F1.
- Paired on top of the identical set (3 rounds): half -0.07 [-0.15..+1.16], full -0.08 [-0.52..+0.15]. Draw -0.67 /
  -0.47 s, poll +0.44 / +0.47 s: same as F1, the CPU saved turns into GPU wait while the stage scenes are GPU-bound.

## Speed sets (bin/tbatch4.sh mc, log runs/tbatch4.log; A = {}; film-lab2)
ID = nodepth + mirrorFirst + F1 + mirror cull. MIR = mirror msaa 0 + mirror 0.5 + mirror byte.
| set | scale | rounds | loop A -> B | paired loop delta | wall delta | mean dY | >2 avg/worst | >8 avg/worst | max dY |
|---|---|---|---|---|---|---|---|---|---|
| SF1 = ID + MIR | full | 3 | 18.07 -> 15.82 | -1.99 [-3.09..-1.79] | -1.88 [-3.18..-1.56] | 0.025 | 0.25%/1.79% | 0.037%/0.29% | 43 |
| SF2 = SF1 + main msaa 2 | full | 2 | 18.86 -> 15.83 | -3.03 [-3.05..-3.01] | -3.01 | 0.103 | 0.69%/3.34% | 0.275%/1.19% | 196 |
| SH2 = ID + MIR + F2 | half | 3 | 13.51 -> 8.64 | -4.89 [-5.19..-4.35] | -4.90 [-5.17..-4.22] | 0.155 | 1.26%/5.82% | 0.462%/2.04% | 141 |
| SH1 = ID + F2 | half | 2 | 13.70 -> 8.97 | -4.73 [-4.74..-4.71] | -4.72 | (F2 alone: 0.136) | | | |
Images: img/speed-f, img/speed-h, img/speed2-f (worst 3 frames + 4x zoom + heat map each).
- SF1 worst spot: a car's grille in the reflection (img/speed-f/zoom-f2-x761y1456.png), invisible at 1x under the tint.
- SH2 worst spot: car edges at half scale (render at 540x960 with 4x MSAA instead of 1080x1920 then minified).

## Mirror cull on top of GPU cuts (bin/tbatch5.sh, 3 rounds; A = set without it, B = with it)
- ID + MIR, full: -0.64 [-0.83..-0.62] (draw 7.35 -> 6.53, poll 0.36 -> 0.43). ID + MIR + F2, half: -0.49 [-0.75..-0.09].
  The CPU cuts (F1, mirror cull) pay once the GPU cuts remove the fence wait.

## Clean code check (bin/vbatch.sh; worktree tree with install scale; clean film variants film-id, film-speed)
- Worktree with install scale + clean film: 0 of 3151 differ from base-f1 (the tool change alone is pixel-neutral).
- film-id (nodepth, mirror first, F1, mirror cull; patches/film-stage-identical.diff): 0 differ, full and half.
- film-speed (film-id + mirror msaa0/0.5/byte + F2; patches/film-stage-speed.diff): full 0 differ from the lab speed set;
  half 1 frame (4) differs from the lab dump run. Flake check: 12 half runs of this set (lab and clean, with and without
  the cull) agree except 3 runs with one frame flipped (frame 2 twice, frame 4 once). Base {} at half: 0 flakes in 35 runs;
  F2 alone: 0 in 6 runs. So the mirror cuts at half bring a rare one-frame flake at the start of s01.
- Paired, clean tree, A = clean film, B = variant (3 rounds):
  film-id   half -1.36 [-1.38..-1.02] (wall -1.27); full -0.95 [-0.98..-0.06] (wall -0.97)
  film-speed half -4.40 [-4.43..-4.19] (wall -4.37); full -2.13 [-2.60..-0.74] (wall -1.94)

## Purity, leak plants, rule tests (bin/chain2.sh, bin/purity_set.sh, bin/rules.sh; logs runs/purity-*.log)
- film-id (identical set) + worktree: PASS 0 frames differ. Plant FLIP_Y in upload(): FAIL 1,238 frames (10 scenes).
  Plant bakeText key without o.color: FAIL 526 frames (4 scenes). reelrt.js restored (cmp equal).
- film-speed + worktree: PASS 0 frames differ, with "noise s01: 1 frame (2)", within --noise=2 (the flake above).
  Plant FLIP_Y: FAIL 1,438 frames. Plant bakeText key: FAIL 585 frames. reelrt.js restored.
- test-rules from the worktree root: 98 of 98. It needs <worktree>/vendor: the fixture films' new_film.py falls back
  to HOME/vendor when the tool home has no .movasrc. First run without it: 37 of 98 (shell path missing). A symlink
  <worktree>/vendor -> main checkout vendor made it 98/98; the link was removed afterwards (git showed it untracked).

## Files
- Worktree changes (uncommitted): runtime/page.js (install receives scale), tool/programs.md (one sentence on scale).
  patches/tool-install-scale.diff.
- Film: patches/film-stage-identical.diff (film -> film-id), patches/film-stage-speed.diff (film -> film-speed),
  patches/film-stage-speed-over-identical.diff (film-id -> film-speed: mirror cuts + F2's film part).
- Raw dumps deleted after stats (12 GB); regenerate with bin/dbatch.sh and bin/dumpcmp.sh.
