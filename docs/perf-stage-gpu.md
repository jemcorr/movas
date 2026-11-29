# Draw cost and the three.js stage: postmortem

Date: 2026-11-25. Machine: M3 Pro (11 cores), Chromium 157 headless shell (ANGLE Metal), movas 0.2.2. Benchmark film: the one in the project notes, 3,151 frames, 1080x1920, 30 fps. All timings are time-paired A/B rounds, one render at a time, `--hashonly --nocache --noaudio`. Background load was not controlled: load average 5 to 9 through most runs (Photos media analysis at 100 to 290% CPU, backup and indexing bursts), so treat every delta as a median with its range, not a constant.

## Goal and outcome

The goal was to cut the page's CPU draw cost (about 7.5 s per full film pass) to under a second, by any means inside the browser: SIMD, instancing, a lower-level protocol, GPU-side work.

The goal was not met. Two rounds of work gave:

- **Tool (movas 0.2.2, commit 3566965):** the compositor skips ops fully covered by an opaque op later in the list and caches GL state and uniforms. Pixel-identical. About 0.85 s less draw CPU per film pass.
- **Film (applied 2026-11-25 to the benchmark film's `film/programs/stage/stage.js`):** four pixel-identical changes to the three.js stage program. Frame loop at half scale 89% of the 0.2.2 loop (about 12.7 s to 11.3 s), at full scale about 95% (about 18.5 s to 17.5 s).

What the user feels is smaller than these numbers. A default master render is bound by x264's CPU (see `perf-full-redraw.md`), so a shorter frame loop barely shortens it. Note renders redraw only the changed chunks, so they save almost nothing. Purity runs two half-scale film passes over 3 lanes and should save about 1 to 3 s of about 29 s; this was not measured.

## Why the goal was wrong

The 7.5 s was not the compositor's cost. Of it, the three.js stage program took 4.7 to 4.9 s, the wall program about 1.0 s, `film.frame` about 1 s, text bakes about 0.5 s and the compositor itself about 1.5 s. The browserless study of 2026-11-02 had already measured GL programs at about 5 s of 7.4 s draw; that number should have set the goal. A film without three.js stages draws at 1.4 to 2.1 ms a frame at half scale and 3.5 to 4.1 ms at full, of which 2.7 ms is readback.

The frame loop is also not bound by draw CPU alone. It is the page's main thread: draw CPU, plus `getBufferSubData` (2.68 ms a frame at full scale, Chrome's map-buffer path), plus fence waits (the GPU-bound part). In stage scenes CPU and GPU are about balanced, so a cut to either alone moves the loop little: CPU saved turns into fence wait.

## The stage, measured

A six-model stage frame is 87 draw calls and 2.16 M triangles. The planar mirror renders the whole scene a second time from below: 43 calls and 1.08 M triangles. Stage CPU issue is 2.7 to 3.7 ms a frame with six models, 0.8 to 0.9 ms with one; about 4.3 to 4.6 s a film, 2.9 s of it the mirror pass.

Direct GPU time could not be measured. `gl.finish` is a flush in Chrome, timer queries return values larger than the serial wall time, and xctrace is not installed. GPU costs were read from paired deltas at half scale, where the loop is GPU-bound (ms per stage frame; full scale shows 50 to 65% of these):

| Component | ms |
|---|---|
| Main pass 4x MSAA | 1.5 |
| Full-resolution stage in a half-scale render | 1.9 |
| Mirror pass 4x MSAA | 1.15 |
| Mirror target at 0.75 of output size, not 0.5 | 0.65 |
| Mirror target half-float, not 8-bit | 0.4 |
| Depth resolve and stored MSAA depth | 0.36 |
| Mirror pass nested inside the main pass | 0.31 |

## What was applied (pixel-identical)

0 of 3,151 frames differ from the 0.2.2 film at full and half scale (checked by the agent, then again by the main session after the patch was applied to the real film). Purity PASS, 0 frames differ; both leak plants still fail as they should.

1. **No depth out:** neither stage target resolves or stores depth; nothing reads it after the pass.
2. **Mirror pass first:** three.js runs the mirror from the mirror mesh's `onBeforeRender`, which splits the main MSAA pass in two. The stage now runs the mirror pass before the main pass, then `renderer.resetState()`.
3. **Mirror stand-ins (F1):** each mesh draws an `Object.create(material)` stand-in in the mirror pass. The mirror pass has a different tone mapping and output colour space, so a shared material made three.js recompute its program parameters twice a frame.
4. **Mirror cull:** the up-facing, front-side planes above the floor (rings, glows, shadows, heat floors, floor tint) can never make a fragment for a camera below the floor. The mirror pass hides them: 43 mirror calls to 24.

F1 and the cull save draw CPU (0.4 to 0.85 s and about 0.5 s) but only pay once GPU work is cut; alone, each is within noise.

## What was measured and not applied

| Option | Half loop | Full loop | Pixel cost (full unless noted) | Why not |
|---|---|---|---|---|
| Stage at output scale (F2) | −3.8 s | none | half: mean ΔY 0.136, max 141, on model edges | Visibly worse previews ("fugly"), and purity at half would cover a stage that masters never draw |
| Mirror without MSAA, at 0.5, 8-bit | about −2.3 s | about −1.1 s more | reflection only, mean ΔY 0.025, max 43 | Not chosen: the gain does not change iteration speed; one rare half-scale frame flip at the start of s01 (3 of 12 runs) |
| Main MSAA 2 | −1.4 s | −0.9 s | max ΔY 196 on edges | Visible cost |
| Main MSAA 0 | −3.0 s | −1.9 s | stair-steps on edges | Visible cost |
| MSAA 0 + FXAA | −2.6 s | −1.9 s | 9.3% of pixels in the worst frame | Slower and worse than MSAA 0 |
| Readback ring depth 3 or 12 | none | none | none | Moves fence wait into readback time |
| `getBufferSubData` in 3 to 48 pieces | +0.5 to +13 s readback | | none | Each call is a sync round trip |
| PBO usage hints | none | none | none | No effect |
| Reuse of plan display lists | +2.2 s | | none | Slower (round one) |
| Readback in a worker | slower | | none | Slower (round one) |
| Depth prepass | not built | | | Apple GPUs already remove hidden opaque fragments; a prepass adds draw-call CPU |
| Exact reuse of a stage frame | nothing to reuse | | | 0 of 1,985 stage states repeat: the camera moves every frame |

## Lessons

- **Profile the goal before setting it.** "Sub-second CPU draw" assumed the compositor owned the cost. An existing measurement said GL programs did. Read the old evidence first.
- **A balanced loop hides one-sided wins.** F1 looked like a 0.6 to 0.85 s win in draw counters and was 0 in the loop. Report the loop, and test CPU cuts on top of GPU cuts.
- **State the user-facing gain, not the loop delta.** The loop moved 5 to 11%; masters and notes barely move. That should have been said before the deep dive, with the x264 bound in `perf-full-redraw.md` as the reason.
- **Supersampling is a feature.** Half-scale previews look right because the stage draws at full resolution and is minified. F2 removed exactly that.
- **Film code is the cheapest lever and the riskiest place for state leaks.** All four applied changes live in the film's program, and one (mirror first) needs `resetState()` to keep three.js's GL cache honest. Purity and the plants were rerun for that reason.
- **The stage is near its floor without a visual cost.** Further stage speed means fewer pixels or samples, which is a picture decision, not a performance one.

## Evidence

`perf-stage-gpu/` keeps the agent's full notes (`notes.md`, every paired run and pixel table), the four patches (`film-stage-identical.diff` is the one applied; `tool-install-scale.diff` is the page change F2 would need), and the mirror-cut set's worst full-scale frame with its zoom and stats. Its scripts and the other images were in `/private/tmp/claude-501/stage-gpu/` and may be wiped with the machine's temp folder. The pre-change stage program is backed up in the film's `.work/backup/stage.js.pre-identical`. The main session's hash comparison used fresh `--hashonly --nocache` renders of the real film at scale 1 and 0.5, before and after the patch.
