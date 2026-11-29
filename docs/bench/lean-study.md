# Lean study: movas against Remotion, HyperFrames, GiveMotion, fframes, Revideo, Helios and Framefields

Proposed 2026-11-24. Replaces the run plan of `brief.md` and `harness.md` for this round. Those files stay as reference; nothing in them gates a run here. Work lives on the `bench` branch.

## Why lean

The pre-registered plan ran no agent in three days. Round 1 of block A (2026-11-24) ran three agents in 25 minutes and already gave three findings. This plan keeps the parts that produce numbers and drops the rest.

## Arms

| Arm | Pin | Why it is in | What we want to learn from it |
|---|---|---|---|
| movas | `master` 5fddad0 | Subject | Where it loses |
| HyperFrames | 0.9.64 (2026-11-17) | Most used browser tool. Same architecture, HTML authoring, opinionated skills. Already set up | Whether its skill and `lint`/`check` beat movas's `brief` and `do` on notes |
| GiveMotion | 0.1.6 (2026-11-13) | Closest design twin: Chrome, fingerprinted segment cache "byte-identical to a full render", `check` with pacing faults, `review` against brief beats | Whether its segment cache matches movas's chunk cache on note renders, and whether its checks catch what movas misses |
| fframes | 1.4.0 | Strongest agent QA CLI found: `inspect` (exit 2), `onion`, `audio analyze` (LUFS, true peak, clipping per scene), `--json` everywhere. Browserless Rust | What its QA catches that movas does not, and what a browserless engine costs an agent per edit (cargo builds) |
| Remotion | 4.0.545 | Control: the baseline of every Reel 2 round, and the tool agents know best. Already set up; round-1 cut in hand | Whether movas still beats it on notes on this build |
| Revideo | 0.11.0 (2026-07-10) | Motion Canvas fork with headless rendering: TypeScript generator timelines on a canvas scene graph, a different authoring model from both HTML and movas's score. 4.2k stars, Motion Canvas 20k | Whether generator timelines (`yield* waitFor`, chained tweens) make timing notes cheaper or dearer than a beat score |
| Helios | @helios-project/core 5.13.2 (2026-08-06) | Chromium through CDP virtual time, so plain CSS animations and any page with `window.renderAt(t)` render. `llms.txt`, structured errors | Whether "any web page renders" costs agents less than a framework |
| Kinetograph | 0.3.0 (2026-11-03; 11-14 was 0.4.0-rc.1) | Render-only arm, no agent: claims to render Remotion TSX and HyperFrames HTML without a browser | What dropping the browser buys on identical source (phase 4 only) |

Framefields 3.0.2 (2026-11-13) is in as an eighth agent arm (owner, 2026-11-24: the sandbox covers its weak provenance): WebGPU-native, glTF, BeatGrids, a TypeScript API. Optional, on the owner's word: ManimGX 0.1.1 (Manim's Python API on a Rust GPU core; built for math, a chat UI would be a stretch).

Left out: OpenMotion (defaults to a hosted cloud MCP with OAuth; its local path is "legacy"; it renders HTML like HyperFrames), Hypit (clones viral videos: face swap, B-roll; another product), Diffusion Studio Editor (a desktop footage editor), cloud JSON APIs. Licences do not matter for a benchmark and were not a reason.

Every pin is at least 7 days old.

## Conditions, the same on every arm

- Every Bash command of every arm runs inside the bench Seatbelt profile (`bench/scripts/benchlib/sandbox.py`, `seatbelt_hook.py`; rubric A38): writes only in the run folder and the Metal shader cache, network to loopback only, keychain and pasteboard denied. Unlike Claude Code's own sandbox, it lets headless Chrome start and use the GPU, so every arm renders on the GPU (the movas GPU gate measured 97 to 98% of the unsandboxed wall). Claude Code's own sandbox is off for these runs.
- Claude Code's own sandbox was tried on 2026-11-24 and dropped: Chrome cannot start in it (finding 2 below), and its `excludedCommands` did not let `./movas` out (round 2, void).
- No tool installs skills or config into `~/.claude` or `~/.agents`: skills are copied into each template's `.claude/skills`. (HyperFrames `init` wrote to both on 2026-11-24; it was moved and reverted.)
- Telemetry off through each tool's variables. Chrome: one pinned build shared by HyperFrames and GiveMotion.
- Same prompt wrapper per block (`docs/bench/agents/`), same model and effort on every arm of a block.
- Runs of one block start together. Wall times under that contention are reported as such; render speed is measured apart, one render at a time.

## Base film

`film-engine.md` ("Four strokes", 2026-11-24) replaces Wren: a technical explainer whose motion is pinned by formulas. Notes in `notes-engine.md`. Wren round 1 stays on file as a pilot.

## Phases

| # | What | Arms | Runs | Measure | Est. wall |
|---|---|---|---|---|---|
| 0 | Setup GiveMotion, fframes, Revideo, Helios, Framefields and Kinetograph, a blank render each. Adapt the scorers to `film-engine.md` (their S2, S4 and S5 code is Wren-specific) | 6 new | 0 agents | It renders, offline, in the conditions above | 2 h |
| 1 | First cut of the engine film (`film-engine.md` as `FILM.md`), Opus high, cap 90 min | 8 | 8 | Wall, output tokens, tool errors, format, T2/T3/T5, and the cut's SSIM against the Remotion cut | 1.5 h |
| 2 | Accept each arm's first cut as its reference: SSIM ≥ 0.95 against the Remotion cut and the 12 parity frames read by eye. Fix by hand only what fails | 8 | 0 agents | Hand-fix minutes (a cost, not a result) | 0.5 to 2 h |
| 3 | Notes N1 to N6 (`notes-engine.md`), Sonnet low, n=3 | 8 | 144 | Output tokens, peak context, wall, correct or not by `score_note.py` against the arm's reference, report true or false | 3 to 4 h at 6 parallel |
| 4 | Render speed: full redraw, N1 incremental, N3 (shift inside a scene), no-op, one at a time, n=3 alternating. Kinetograph renders the Remotion and HyperFrames references | 8 + Kinetograph | 0 agents | Wall | 1 h |
| 5 | Checks: plant 6 defects in each reference (a label whose text overflows its plate, the S3 spark sound 4 frames late, a sound +9 dB that clips, one 20 px one-frame snap on the S4 plate of cylinder 1, 10 black frames, a line that leaves before its reading time). Run each tool's own checks on the planted and the clean cut | 8 | 0 agents | Caught, missed, false flags | 1 h |
| 6 | Steal list: for each gap found in 3 to 5, the feature behind it, its measured cost to movas, and the expected gain | n/a | 0 | Ranked list, each line backed by a number from this study | 0.5 h |

Total: about 152 agent runs and 13 to 16 hours of wall, most of it unattended.

## Scoring rules

- The scorer's T1/T4 text reads fail on correct frames (round 1: the same OCR misreads on Remotion and HyperFrames, for example "I" read as "|"). Before phase 3, calibrate on each reference: any read that fails on the reference is excluded on that arm's notes. T2, T3, T5 and T6 are used as they are.
- A run is correct only if the scorer passes it and a frame of the changed span, read by the analyst, agrees.
- Figures are each arm's share of Remotion's median (the control), never "Nx".
- n=3 is enough to see large gaps, not small ones. Anything within 20% is reported as a tie.

## Not in this round

Blinded owner review, block J flexibility (answered from docs as can or cannot), determinism (one `framemd5` twice-render per arm, in phase 4 if time allows), account mode, gate scripts, rubric amendments.

## Findings so far (round 1, 2026-11-24, one run each, renders sandboxed)

| | Remotion | HyperFrames | movas |
|---|---|---|---|
| Wall | 486 s | 496 s | 1,249 s, NOT DONE |
| Output tokens | 48.4k | 49.8k | 37.2k |
| Master | format right | format right | none |

1. The Remotion and HyperFrames cuts reach SSIM 0.995 against each other. `FILM.md` pins every pixel, so a first cut tests transcription more than the tool.
2. Chrome cannot start in Claude Code's sandbox (`bootstrap_check_in ... Permission denied`). Remotion's agent got past it with `--chromium-flags='{"single-process":true}'` and software GL. HyperFrames' renderer coped by itself. movas has no such option: it hangs until timeout on "page did not answer", and its agent built the whole film without one frame. Rendered outside the sandbox, that film is right except the missing S4 lamp. movas needs a fast, named failure here, and a fallback.

## Results

### Phase 1: first cuts (2026-11-24)

8 arms started together, Opus high, cap 90 min. Every arm delivered `out/master.mp4` (1080x1920, 30 fps, 1,800 frames, AAC 48 kHz) well inside the cap. Scorer: `bench/engine/score.py` (fixture-tested on a cut drawn from the spec; planted 100 ms audio delay gives T3 0/62, 10 black frames fail T5).

| Arm | Wall | Output tokens | Peak context | Tool calls / errors | T2 | T3 | T5 | T1 | SSIM vs Remotion (mean / min) | Report |
|---|---|---|---|---|---|---|---|---|---|---|
| Remotion (control) | 479 s (100%) | 42,208 (100%) | 122k | 34 / 0 | 29/29 | 62/62 | 4/4 | 126/129 | 1.0000 | DONE |
| movas | 95% | 89% | 121k | 44 / 0 | 29/29 | 62/62 | 4/4 | 123/129 | 0.9957 / 0.992 | DONE |
| GiveMotion | 94% | 85% | 119k | 20 / 0 | 29/29 | 62/62 | 4/4 | 129/129 | 0.9959 / 0.993 | DONE |
| HyperFrames | 141% | 122% | 156k | 39 / 1 | 29/29 | 62/62 | 4/4 | 126/129 | 0.9965 / 0.993 | DONE |
| Framefields | 136% | 133% | 202k | 53 / 1 | 29/29 | 62/62 | 4/4 | 111/129 | 0.9904 / 0.982 | NOT DONE |
| Helios | 154% | 133% | 153k | 40 / 1 | 29/29 | 62/62 | 4/4 | 126/129 | 0.9946 / 0.989 | DONE |
| fframes | 156% | 119% | 156k | 53 / 2 | 29/29 | 62/62 | 4/4 | 126/129 | 0.9961 / 0.993 | DONE |
| Revideo | 182% | 140% | 163k | 48 / 1 | 29/29 | 62/62 | 4/4 | 126/129 | 0.9965 / 0.993 | DONE |

- n=1 per arm, all eight under one block's contention: large gaps only. movas and GiveMotion are within 20% of Remotion (a tie by the rule above); the other five cost 19 to 40% more tokens and 36 to 82% more wall.
- Every T1 failure left was checked by eye: the text is correct, Tesseract misreads it ("Ideal" loses its "I" at the crop edge, accent "Bang." reads blank, "rpm" as "rom"). Framefields' text renders heavier and tighter than Chrome's, which costs it 15 more reads. These reads are excluded per arm before phase 3.
- Framefields reported NOT DONE on its own finding: its master stage soft-limits (tanh) after the mix, with no switch, so the mix is not a pure sum (peak -3.3 dBFS against -1.6). Loudness is inside the target.
- Helios, fframes and Revideo wrote their own software 3D rasterisers (no three.js in those projects); they still match the Remotion cut at SSIM 0.989 or more.
- AAC at the tools' default bitrates drops the band above about 15 kHz, so the whoosh and riser lose level; the scorer compares below 11 kHz.

### Phase 2: references

All eight cuts pass SSIM ≥ 0.95 against the Remotion cut and the 12 parity frames by eye (`docs/bench/phase1-parity.png`). No hand fixes. Each run's work folder is now `bench/templates/<arm>/ref`; its REPORT.md and RETRO.md moved to `ref-notes/`.

### Phase 3: notes N1 to N6 (2026-11-24)

144 runs (8 arms x 6 notes x 3), Sonnet low, 6 at a time in a seeded shuffle per rep, 1 h 40 min in all; no run hit its cap. After each run the film was re-rendered from the agent's files in the run's sandbox with the arm's fixed `templates/<arm>/render.sh` (an untouched reference re-renders to SSIM 1.000 on every arm). Scored by `bench/engine/score.py --card` plus U against the arm's reference; table: `bench/lean/table3.py`, `lean-runs/phase3-table.json`.

| Arm | Correct | Output tokens | Wall | Peak context | Runs that rendered or checked |
|---|---|---|---|---|---|
| Remotion (control) | 18/18 | 100% (median 1,858) | 100% (median 42 s) | 100% (47k) | 10/18 |
| movas | 18/18 | 127% (118% without the 4 port-clash runs) | 204% (162%) | 92% | 18/18 |
| GiveMotion | 18/18 | 105% | 176% | 107% | 18/18 |
| fframes | 18/18 | 126% | 171% | 113% | 14/18 |
| HyperFrames | 17/18 | 96% | 243% | 111% | 12/18 |
| Framefields | 17/18 | 103% | 298% | 104% | 18/18 |
| Helios | 17/18 | 101% | 257% | 102% | 13/18 |
| Revideo | 17/18 | 102% | 338% | 100% | 18/18 |

- Correctness does not separate the tools: 140 of 144 runs are correct, and every report was true (DONE exactly when correct). With a spec this exact, edits land even unchecked: Remotion was right 18 of 18 while its agents rendered or checked in only 10.
- The 4 failures: 3 x N5 (HyperFrames, Helios, Framefields) read "two beats" as the 45-frame label spacing and put the label at 495 or 540, not 480 (FILM.md gives 15 frames per beat; N3's wording gave the frame count, N5's did not). 1 x N1 (Revideo, rep 3) dropped the word "fires".
- Cost is mostly verification habit. Output tokens sit within 20% of Remotion for every arm but movas (127%) and fframes (126%); wall varies more (171 to 338%) and follows how often and how heavily the agent renders to check. movas agents always check (median 4.5 check or render commands a run; `./movas brief` asks for it).
- Harness fault: every movas copy pins `MOVAS_PORT=4871` in `.movasrc`, so parallel movas runs collided (`AddrInUse`) in 4 runs (N2-1, N3-2, N5-2, N6-3), costing their agents tokens; figures in brackets leave them out. Later parallel phases must give each run its own port. The launcher does not let the environment override the port in `.movasrc`, so phase 7 wrote each run's port into its `.movasrc` (`cheap-notes-run.md`, A1).
- Eye check: a frame of the changed span was read for all 144 runs (sheets per card). Six Framefields runs failed only on OCR (its heavy Inter render: "engine", "Ideal efficiency: 56%") and were correct on screen; they count as correct (`EYE_CORRECT` in `table3.py`).

### Phase 4: render speed (2026-11-24)

One render at a time, n=3, arm order rotated per rep, each inside the arm's Seatbelt profile with its fixed `templates/<arm>/render.sh` (`bench/lean/phase4.py`, `lean-runs/phase4.json`). Per arm and rep, on a fresh copy of its reference: a full redraw with render caches moved aside (movas `.work`, GiveMotion `out/.gm-parts`; build caches such as Remotion's webpack bundle and fframes' `target/` stay warm), a no-op, the N1 rep-1 agent's source files copied in, then the N3 rep-1 agent's. Medians, with the share of Remotion's median:

| Arm | Full redraw | No-op | N1 (text, 105 frames) | N3 (label 30 frames earlier) |
|---|---|---|---|---|
| remotion | 27.1 s (100%) | 21.3 s (100%) | 20.8 s (100%) | 20.9 s (100%) |
| movas | 12.5 s (46%) | 1.0 s (5%) | 1.6 s (8%) | 1.7 s (8%) |
| fframes | 7.3 s (27%) | 7.5 s (35%) | 21.6 s (104%) | 14.2 s (68%) |
| givemotion | 34.6 s (127%) | 6.7 s (31%) | 33.4 s (161%) | 34.4 s (165%) |
| hyperframes | 38.0 s (140%) | 36.5 s (171%) | 34.0 s (163%) | 35.9 s (172%) |
| revideo | 38.7 s (143%) | 34.9 s (163%) | 35.6 s (171%) | 34.9 s (167%) |
| framefields | 43.2 s (159%) | 38.4 s (180%) | 39.3 s (189%) | 39.5 s (190%) |
| helios | 70.7 s (260%) | 68.3 s (320%) | 59.3 s (286%) | 68.3 s (328%) |
| kinetograph-remotion | 11.7 s (43%) | 11.5 s (54%) | n/a | n/a |
| kinetograph-hyperframes | 80.6 s (297%) | 140.4 s (658%) | n/a | n/a |

- Every N1 and N3 output was checked inside the changed frames: per-frame SSIM ≥ 0.9998 against the note's film on every arm (`lean/win4.py`, `lean-runs/phase4-window.json`), so no cache served stale frames. Full and no-op outputs match the reference (whole-film SSIM ≥ 0.9999; Kinetograph 0.9967 on the Remotion reference, 0.9989 on HyperFrames).
- movas is the only arm whose note renders cost a small share of a full redraw (1.6 to 1.7 s against 12.5 s): its chunk cache redraws only the changed chunks. GiveMotion's segment cache helps only the no-op (6.7 s); a one-line text change re-renders nearly everything (33 s). fframes has the fastest full redraw (7.3 s, browserless Skia/Metal) but each source edit pays a Rust recompile (N1 21.6 s, N3 14.2 s). The other five redraw the whole film every time.
- Kinetograph renders the Remotion reference at 43% of Remotion's full-redraw time with no browser; on the HyperFrames reference it is slower than HyperFrames itself (80.6 s full, 140.4 s no-op).
- Harness fault, fixed: the first fframes N3 renders reused a stale build because the overlay copied the agent's file with its old mtime (`shutil.copy2`); a real edit gets a new one. Re-timed with the file touched; the window check then matched the note's film.

### Phase 5: planted defects (2026-11-24)

One agent per arm (Sonnet, brief `bench/lean/P5-BRIEF.md`) planted six defects, one per copy of the arm's reference, and ran every offline check the tool documents on the clean film and on each copy; raw outputs are in `lean-runs/P5-<arm>-<variant>/checks/`, the agents' notes in `lean-runs/P5-<arm>-report.md`. The analyst judged each check's output against the same check on the clean film. Whether a plant reached the output was tested apart from the tools, with the bench scorer and two probes (`lean/score5.sh`, `lean/plants5.py`, `lean-runs/phase5-plants.json`).

Plants: d1 the Crankshaft label reads `Crankshaft and main bearing journal` on its 300x64 plate; d2 the first S3 spark's `click_b` 4 frames late (664); d3 the third title `impact` at level 2.53 (+9 dB); d4 the S4 plate of cylinder 1 20 px right on frame 1000 only; d5 frames 1400 to 1409 black; d6 the S6 fact line gone after frame 1700.

Caught means a check prints a warning, error or finding that names the defect (its element, time or kind) and that the clean film does not print. A fact that changes (a timestamp, a shot list) without a flag counts as missed and is noted as a hint. n/a means the defect did not reach the output, so nothing could catch it.

| Arm | Checks run | d1 overflow | d2 late sound | d3 clip | d4 snap | d5 black | d6 early leave | Caught |
|---|---|---|---|---|---|---|---|---|
| movas | check, report, film, verify, doctor, purity | caught (`report`: NEW DEFECT off-frame) | missed | caught (`film`: craft.clipping f75-77, a warn) | caught (`report`: motion.spike 20 px at f1000, names `four.js`) | missed (hint: `report` lists 6 texts cut 0.33 s short) | caught (`film`: craft.read; `report` lists the cut text) | 4/6 |
| fframes | inspect, inspect --all-frames --fail-on warning, timeline, audio analyze, frame | caught (`inspect`: text cut off by the canvas edge; strict exits 2) | missed (hint: `timeline` shows 22.133 s) | caught (`audio analyze`: 1,240 clipped samples, exit 0) | missed | missed | missed | 2/6 |
| hyperframes | lint, check, validate, inspect, doctor, audio, measure, snapshot | caught (`check`, `inspect`: text_box_overflow, info level) | missed (hint: new time inside duplicate_audio_track warnings) | n/a (volume clamped to 1; peak -1.0 dBFS) | missed | missed (hint: `measure cuts` lists cuts at 1400 and 1410) | caught (`check`: line_unread 0.20 s) | 2/5 |
| givemotion | doctor, check, inspect, review, analyze, audio | missed | missed (hint: `audio` lists a hit at 22.121 s) | n/a (fixed limiter; peak -0.3 dBFS) | missed | missed (hint: `analyze` lists a 0.33 s shot) | caught (`check`: short-hold, cut-exit) | 1/5 |
| remotion | lint, compositions | missed | missed | missed | missed | missed | missed | 0/6 |
| revideo | tsc, render output | missed | missed | missed (hint: the render warns volume 2.53 is above the browser's limit and says the export is correct) | missed | missed | missed | 0/6 |
| helios | render output (no checks) | missed | missed | missed | missed | missed | missed | 0/6 |
| framefields | check, check --render, typecheck, render QA, documented ffmpeg checks | missed | missed | n/a (mixer scales the mix; peak -2.7 dBFS) | missed | missed (documented blackdetect d=0.5 s) | missed | 0/5 |

- No tool caught d2 (a sound 4 frames late). Only movas caught d4 (a one-frame 20 px snap). No tool flagged d5 (10 black frames); movas, HyperFrames and GiveMotion each print a fact that changes with it.
- Framefields' `check` names d3 in the source (`Too big: expected number to be <=1`), but it exits 1 with 20 schema errors on the clean film, so its exit code carries no signal. The agent's extra blackdetect at d=0.1 s is not a documented check and is not counted.
- Noise on the clean films, the same check: movas `report` keeps 84 known defects (83 `text.unregistered` on the S6 counter, 1 `motion.step` in S5) and 23 `min.text` warnings behind its baseline, and `film` warns `craft.sync` (lag 8 frames) on a film whose 62 sounds the bench scorer passes on cue. HyperFrames `check` prints 26 warnings, GiveMotion `check` 10, Revideo one recurring browser warning; fframes, Remotion and Helios none.
- movas `purity` fails on the clean film and on every plant: "the full render hashed 1770 frames but its manifest lists 1800". Frames 120 to 149 and 150 to 179 are identical chunks, and the hash count drops the duplicate. This is a movas bug. It also hit phase 3: 9 of 18 movas note reports list this failure under FAULTS.
- movas `doctor` fails on every plant because its lock, frozen in the clean folder, names absolute paths there; this is a harness artifact and is not counted.

**Re-run on movas 0.3.1 (2026-11-27, owner-approved movas-only re-run; other arms' rows above are frozen).** Same brief with paths changed (`bench/lean/P5-BRIEF-v031.md`), same six plants, one Opus agent, reference `templates/movas/ref-031` (the reference project with the 0.3.1 install; its render is bit-identical to `ref/out/master.mp4`), outputs in `lean-runs/P5v031-movas-<v>/checks/`. The plant probes (`lean/score5.sh`) confirm each plant reached the output. Judged by the same rule, by diffing each variant's outputs against the clean film's:

| Arm | Checks run | d1 overflow | d2 late sound | d3 clip | d4 snap | d5 black | d6 early leave | Caught |
|---|---|---|---|---|---|---|---|---|
| movas 0.3.1 | check, check --full, report, report --full, film, verify, doctor, purity --again | caught (`report`: NEW DEFECT text.overflow, 148 px over each side of the 300x64 plate, and off-frame) | caught (`report`: new warning sound.offset, click_b 4f after s3.spark1; `film`: craft.sync names it) | caught (`report`: NEW DEFECT sound.clip f75-77, +5.4 dBFS; `film`: craft.clipping) | caught (`report`: NEW DEFECT motion.spike 20 px at f1000, names `four.js`) | caught (`report`: NEW DEFECT blank.span s5 f1400-1409; `film`: craft.blank) | caught (`film`: craft.read, read ratio 0.11, a warn; `report` lists the cut text) | 6/6 |

- d2 and d5 are caught by checks built after phase 5 from proposals 2 and 3 below (per-sound onset, blank spans), not by a change in what was run.
- Noise on the clean film: `report` keeps 2 known defects (the 83 counter numbers are now one `text.unregistered` entry; one `motion.step` in S5) and 23 `min.text` warnings behind its baseline; `film` prints no flag (the false `craft.sync` is gone); `purity` passes (0 frames differ) on the clean film and every plant; `doctor` passes everywhere (the agent froze no lock per folder). Every check exits 0 on every variant: movas reports defects in its output, not its exit code.
- Caveat: one agent, one run per variant, as in phase 5. Other bench runs shared the Mac, so check timings are not comparable.
- Harness: GiveMotion's d2 and d3 outputs, rebuilt from its segment cache, return a different picture on input seek than on sequential decode (seek to 10.5 s shows a frame about 2 s earlier). Played in order they match the clean render (SSIM 1.000). The scorer seeks, so these two were scored on a sequential re-encode (`seqdec.mp4`). Whether players that seek show the wrong picture was not tested.
- Framefields d1 is clipped by its plate, not drawn outside it; OCR already fails on its clean label, so the plant was confirmed by eye at frame 330.

### Phase 6: steal list (2026-11-24)

Ranked by expected gain per cost. Each line names the gap, its evidence in this study, what to build, and the expected gain. Gains are expectations, not measurements.

1. **Fix `purity` on identical chunks.** Evidence: it fails on every film where two 30-frame chunks are equal (phase 5, all 7 movas variants); 9 of 18 movas phase 3 reports carry the false fault. movas runs that called `purity` (N2, N3, N5, N6: median wall 108 s) took longer than those that did not (N1, N4: median 39 s); the cards also differ, so this is a correlation, not the measured cost of `purity`. Build: count manifest frames, not unique hashes. Cost: small. Expected gain: no false FAULTS lines, fewer turns spent on them.
2. **Per-sound onset check (d2).** Evidence: no arm caught a sound 4 frames late; movas `film` instead warns `craft.sync` on the clean film. The bench scorer's T3 (template match, 11 kHz low-pass, other sounds subtracted) finds the late click (61/62) on every arm. Build: in `film`, measure each event sound's onset against its score cue and name the event; replace the whole-film lag statistic. Cost: one pass over the decoded mix, which `film` already reads. Expected gain: catches d2 and removes one false warning on clean films.
3. **Blank and black spans (d5).** Evidence: no arm flagged 10 black frames; HyperFrames `measure cuts` and GiveMotion `analyze` show them only as short shots. Build: in the plan pass, flag any run of frames whose display list paints one opaque full-frame colour over everything, by scene and frame range. Cost: near zero; display lists are already built and hashed. Expected gain: catches d5 with no pixel decode.
4. **Text against its container (d1).** Evidence: movas caught d1 only as off-frame, because this plate sits near the right edge; HyperFrames (`text_box_overflow`, with the size it needs) and fframes name the overflow itself. Build: in the plan pass, compare each text's measured width with the rect that encloses it in its group. Cost: low; text boxes already come back from the plan pass. Expected gain: catches overflow away from the frame edges. That case was not planted here, so this is a hypothesis.
5. **Clipping as a defect, not a warn.** Evidence: movas `film` saw d3 (325 samples at full scale) but as `warn (unvalidated)`, exit 0, and `do` would not mark it. fframes reports 1,240 clipped samples, also exit 0. Build: count full-scale runs in the mix worker and add them to the `do` and `report` delta. Cost: small. Expected gain: d3 reaches the agent's done check.

Not stolen: fframes' full redraw at 27% of Remotion's (movas 46%) comes from a browserless Skia renderer, which the standing ruling on keeping the browser rules out. Helios, Revideo and Remotion have no checks that caught anything here.

### Encoder split on the engine film (2026-11-24, after the fix batch)

movas full redraw of the engine film, `--nocache --noaudio`, outside the bench sandbox, n=3 alternated, one render at a time, working-tree movas after the fix batch (`results/harness/lean/speed-encoder.sh`, `results/speed-encoder-times.txt`). SSIM is against the movas reference master.

| Setting | Median wall | Size | SSIM |
|---|---|---|---|
| x264 medium crf 16 (default) | 8.21 s | 3.42 MB | 1.000000 |
| x264 medium crf 20 (fframes' crf) | 8.16 s | 2.59 MB | 0.999623 |
| x264 ultrafast crf 30 (near page-bound) | 7.22 s | 6.39 MB | 0.999062 |
| VideoToolbox q80 | 10.26 s | 5.03 MB | 0.999720 |

- On this film the encoder costs about 1 s of an 8.2 s redraw (12%). crf 20 saves no time. VideoToolbox is 2 s slower here, unlike on the older benchmark film where x264 bound the redraw.
- The rest is the page: in the improvement-5 profile, a 6.76 s frame phase spent 4.7 s on pixel readback and 1.2 s on drawing (`plan-improvements.md`, item 5).
- These runs are not comparable with phase 4: phase 4 rendered with audio, inside the Seatbelt profile, on the code before the fixes (12.5 s). The phase 4 rerun gives the paired figure against fframes.

### Phase 7: cheap notes (2026-11-25, pre-registered)

Phase 3's notes N1 to N6 were run again for movas and Remotion at three settings: Sonnet low, Haiku medium and Haiku low, with the same model and effort on both arms. That is 108 runs (3 settings x 2 arms x 6 notes x 3), all in one batch, 6 at a time, from 22:14 to 22:48. Each run had its own port, and no run hit its cap. movas was at `5c2d641`, which includes the fix batch. The prereg is `cheap-notes-prereg.md` (frozen, sha256 in `cheap-notes-prereg.sha256`). The run record and amendments are in `cheap-notes-run.md`. Scoring is the same as phase 3 (`score.py --card`, `NOTE_EXEMPT`, reference T1 calibration). The table comes from `bench/lean/table_cheap.py`, and the raw numbers are in `results/phase7/`. Each figure is movas's median as a share of Remotion's median at the same setting. "Tie" means within 20%.

| Setting | Correct (Remotion / movas) | Dollars | Output tokens | Wall | Model time | Tool time | Peak context |
|---|---|---|---|---|---|---|---|
| Sonnet low | 18/18 / 18/18 | 120% ($0.102 / $0.122) | 118% tie (1,644 / 1,940) | 224% (27 s / 60 s) | 140% | 299% | 90% tie |
| Haiku medium | 18/18 / 17/18 | 93% tie ($0.014 / $0.013) | 108% tie (5,211 / 5,634) | 187% (45 s / 84 s) | 120% tie | 204% | 87% tie |
| Haiku low | 16/18 / 17/18 | 107% tie ($0.010 / $0.010) | 121% (3,818 / 4,612) | 175% (32 s / 57 s) | 122% | 227% | 88% tie |

- **Hypotheses.** H1 is not supported. At Haiku low, movas was correct on 17 runs and Remotion on 16, which meets the correctness condition. But movas's dollars were 107% and its output tokens 121% of Remotion's; H1 needed both below 80%. H2 is not supported either. Remotion's cheapest setting with 18/18 correct is Haiku medium; movas's is Sonnet low. movas at Sonnet low cost 859% of Remotion's dollars at Haiku medium (37% of its output tokens, 134% of its wall time).
- **Cost.** At the same setting, movas costs about the same as Remotion. Dollars are a tie at both Haiku settings and 120% at Sonnet low, just over the tie line. Output tokens are within 21% of Remotion's at every setting. Haiku costs 10 to 14% of Sonnet low's dollars on both arms, though it spends 2 to 3 times as many output tokens. Haiku medium was the slowest setting on both arms.
- **Where movas spends more: `./movas purity`.** The brief says to run purity after any program edit. It runs about 50 s a call, and it ran in 12 of 18 movas runs at Sonnet low and 9 of 18 at each Haiku setting. If purity's seconds are removed, movas's median wall is 30 s vs 27 s (Sonnet low), 55 s vs 45 s (Haiku medium) and 41 s vs 32 s (Haiku low). A purity run costs time, but few tokens. The rest of movas's extra time is `do`, at a median of 6 to 9 s over 2 calls. movas agents also make more tool calls (123 to 150% of Remotion's), so they read more from cache: at Sonnet low, movas read 138% of Remotion's cache tokens. That accounts for most of the dollar gap at Sonnet low. Remotion's tool time is mostly `tsc` (4 to 5 s). Remotion agents rarely render.
- **Failures.** There were 4 failed runs, and each one also reported DONE.
  - One is Haiku low, Remotion N2 rep 1. It dropped "four-stroke" from the title.
  - Three are N6 (Haiku medium movas rep 2, Haiku low movas rep 3, Haiku low Remotion rep 3). Each moved the "BDC" axis label to the new curve end. The card locks the labels ("Axes, labels, scale ... stay").
  - Phase 3 had every report true; at Haiku, false DONE appears on both arms.
  - The eye check of all 108 runs agrees with the scorer, so no run needed an eye override. The sheets are in `results/phase7/sheets/`.
- **Fault calls.** The automatic `fault_calls` count is not usable here, so this section gives a hand check instead. Most FAULTS lines name only that FILM.md is stale, or that the agent did not render. The matcher then counts every read of FILM.md as a fault call. Its `port` signature also matched the word "reports". No run hit a port clash: `AddrInUse` appears in no transcript. The one recurring fault that cost movas time was a min.text warning on the new label in N5 (34 px under the film's 48 px rule, the same size as its sibling labels). The film's rule raises it correctly as a new defect. Agents spent a `do` and some reading on it, then reported it.
- **Caveat.** These cards are in-sample: N1 to N6 were the phase 3 cards, and the movas fixes since then were made with them in view.

### Phase 8: tricky film (2026-11-26 to 2026-11-27, pre-registered)

A larger film built to play to movas's design: "Sand That Thinks", 9 scenes, 2,700 frames (90 s), 1080x1920, 30 fps, with per-pixel effects, a 3D city, timing cascades and sound placed to the sample. Every arm's FILM.md is the full spec minus the note end states. Scoring compares each master with a float64 reference renderer (`bench/tricky-ref`, `bench/tricky-score`). Eight tool arms plus a control arm with no video tool (Python, numpy, uharfbuzz and ffmpeg). The prereg is `tricky-prereg.md` (frozen, sha256 in `tricky-prereg.sha256`). The run record, with amendments 1 to 4 and every slip, is `tricky-run.md`. The tables come from `bench/tricky/tables.py`, and the raw numbers and harness copies are in `results/phase8/`. Shares are of Remotion's median first cut. "Tie" means within 20%. n=3 per cell, so only large gaps show.

**First cut** (Opus 5.5, high effort, 120 min and 600k output caps, 27 runs, 22:25 to 03:06):

| Arm | Passing | Dollars | Output tokens | Wall |
|---|---|---|---|---|
| fframes | 3/3 | 130% ($5.66) | 108% tie | 28 min |
| control | 2/3 | 109% tie ($4.73) | 109% tie | 46 min |
| HyperFrames | 1/3 | 103% tie ($4.46) | 95% tie | 20 min |
| movas | 1/3 | 125% ($5.42) | 114% tie | 24 min |
| Revideo | 1/3 | 131% ($5.70) | 117% tie | 35 min |
| Remotion | 0/3 | 100% ($4.35) | 100% (88k) | 25 min |
| GiveMotion | 0/3 | 109% tie ($4.74) | 100% tie | 40 min |
| Helios | 0/3 | 136% ($5.89) | 109% tie | 39 min |
| Framefields | 0/3 | 146% ($6.35) | 112% tie | 44 min |

The checks each cut failed are in `results/phase8/table.md`. Remotion's three cuts all failed `strings`, two of them only `strings`. movas's two failing cuts failed only `strings`.

**Note chains** (Sonnet 5.5, low effort, a fresh session per note, 15 min and 60k caps). Each arm with a passing cut got 3 chains of the six notes C1 to C6, from its best reproducible cut: 15 chains, 90 notes. A note is correct when `score.py --note` passes; the scorer's verdict stands in the table.

| Arm | Correct notes | Median $ per note | Median $ per correct note | Median wall | Median render | Said DONE / true |
|---|---|---|---|---|---|---|
| Revideo | 15/18 | $0.18 | $0.26 | 7.8 min | 6.6 min | 18 / 15 |
| fframes | 14/18 | $0.22 | $0.29 | 2.3 min | 9.0 min | 17 / 13 |
| movas | 14/18 | $0.19 | $0.29 | 3.1 min | 2.1 min | 18 / 14 |
| control | 13/18 | $0.19 | $0.34 | 15.0 min | 85.0 min | 9 / 6 |
| HyperFrames | 13/18 | $0.21 | $0.34 | 1.5 min | 3.3 min | 18 / 13 |

Correct runs per note:

| Arm | C1 cascade | C2 transition | C3 sparks | C4 margin | C5 sound cascade | C6 caption style |
|---|---|---|---|---|---|---|
| control | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 | 0/3 |
| fframes | 3/3 | 2/3 | 3/3 | 3/3 | 3/3 | 0/3 |
| HyperFrames | 2/3 | 3/3 | 3/3 | 3/3 | 2/3 | 0/3 |
| movas | 3/3 | 2/3 | 3/3 | 3/3 | 3/3 | 0/3 |
| Revideo | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 |

- **Hypotheses.** H1 is not supported: movas passed 1 of 3 cuts against Remotion's 0, but its dollars were 125% and its output tokens 114% of Remotion's; H1 needed both at or below 100%. H2, H3 and H4 compare movas's chains with Remotion's, and Remotion had no passing cut, so it had no chain; they are not testable as written. The prereg's case against the hypotheses holds on the control arm: on every primary measure the control is within 80 to 120% of movas or better (first cut: 2 of 3 passing against 1 of 3, 87% of movas's dollars, 95% of its output tokens; chains: 13 against 14 correct notes, 118% of its dollars per correct note, 102% of its dollars per note). On this film, by these measures, the tool adds nothing over plain code.
- **C6 fails on every chain.** The note says "every caption", and the scorer counts all 33 changed text rows. Every run left the same 11 label, heading and error rows unchanged; the agents read them as not captions. This is a flaw in the note's wording shared by every arm. A secondary score, set post hoc before the control and Revideo C6 runs finished (amendment 4), applies the same checks to the 17 scene-caption rows only: 13 of 15 chains pass (all of Revideo, HyperFrames and movas; fframes 2 of 3; control 2 of 3). Without C6, the chain arms are at 13 to 15 of 15.
- **Other failures.** `iris` on C2 (fframes-3, movas-2), `audio.onsets` on C1 and C5 (HyperFrames-1), and `dense.q` on C5 (control-2; control-3 also failed `cut`).
- **Analyst frame reads** (§5). One frame per note, by a rule fixed before any frame was read, then a post-hoc crop for C3, C4 and C6, where the fixed frames do not discriminate (`tricky-run.md`, "Analyst frame reads"). The reads agree with every note the scorer passed. They fail control-2 C5 and fframes-2 C6, which the scorer also fails. Every other scorer failure lies outside one frame (audio, other frames, other rows).
- **Report truth.** Tool arms said DONE on 17 or 18 of 18 notes; that was true on 13 to 15. The control said DONE on 9 and was right on 6: its sessions often ran to the 15-minute cap while its own render ran.
- **Time.** Wall and render times depend on which jobs overlapped (6 chains at a time, load average up to 205 on 11 cores) and are reported as measured, not compared. The control's bench re-render took 85 min median under load (643 s alone). Tokens and dollars are not affected by load.
- **Run issues**, all in `tricky-run.md`: hung Revideo renders (amendment 2: kill and one retry); an outside SIGTERM that cost control-3 C1 its master (amendment 3: re-rendered alone, passes); two chains (HyperFrames-3, movas-3) that never started because xargs stops launching after a child dies by signal, run later with the same settings, 2 at a time.
- **Not computed.** The prereg's per-arm tokens and wall on S2 need a rule for attributing turns to a scene, and none was fixed. It is left out.
- **Caveats.** One machine, one film, one owner, n=3 per cell. I wrote the spec and know movas (§6). Dollars are list prices on the run dates.

## P4 re-run on movas 0.3.8 (2026-11-28)

Time-paired, same procedure as phase 4 (fresh reference copy, render caches moved aside, each arm's `render.sh` in its Seatbelt profile, one render at a time, arm order rotated, n=3; `bench/lean/p4r038.py`, `lean-runs/p4r038.json`). movas starts from `templates/movas/ref-038`. N1 and N3 are left out: the other arms' agent files for them were trashed.

| Arm | Full redraw, median (reps) | No-op, median |
|---|---|---|
| movas 0.3.8 | 10.32 s (10.32, 9.23, 11.80) | 0.93 s |
| fframes | 7.55 s (7.90, 6.29, 7.55) | 7.60 s |
| Remotion | 26.94 s (28.40, 25.17, 26.94) | 19.72 s |

- movas's full redraw is 38% of Remotion's and 137% of fframes', a loss to fframes. Its no-op is 5% of Remotion's and 12% of fframes'.
- Diagnosis, outside the sandbox, on a copy of the reference (n=3 alternated where stated). The page loop is bound by `getBufferSubData`, the copy of each read-back frame out of the GPU process: about 4.7 s of a 6.5 s loop on an idle machine, 6.0 s under encoder load. The fence wait is 0.16 s, so the GPU is not the limit. Reading the same bytes as RGBA instead of R8 planes does not change the copy. Two pages in parallel, each on half the film, do not help (8.21 to 8.36 s against 8.27 to 8.58 s single, 3 paired rounds): the copy is bound by a shared resource, not by one renderer thread. The encoder moves the total little: crf 16 8.47 s, crf 20 (fframes' setting) 8.23 s, ultrafast 7.29 s. `--feedq=180` against 60 saved 0.7 s in one unpaired pair.
- fframes' lead is its browserless renderer, which the standing ruling on keeping the browser rules out (as in phase 4). No change was kept.

## P4 re-run on movas 0.3.9 (2026-11-28)

movas 0.3.9 is 0.3.8 with the release headless shell 149.0.7827.155 in place of the pinned 157.0.8080.0 DCHECK build. The output stays byte-identical, and purity passed on 149. It is frozen in `bench/tools/movas-0.3.9`, and its reference is `templates/movas/ref-039`. The runs are paired (`lean/p4r039.py`, n=3, arm order rotated) and the results are in `lean-runs/p4r039.json`.

| arm | full median (s) | noop median (s) |
|---|---|---|
| movas 0.3.9 | 8.55 (7.10–8.56) | 0.96 |
| fframes | 6.22 (5.80–6.60) | 6.34 |
| Remotion | 24.81 (24.31–25.98) | 18.85 |

- **Full:** movas takes 137% of fframes' time, the same share as with 0.3.8, because both arms ran faster on a quieter machine. Against Remotion it takes 34%.
- **Noop:** movas takes 15% of fframes' time and 5% of Remotion's.
- **Readback:** a sandboxed movas probe render read back in 552 ms, against 5,033 ms on the old shell. The page now waits 4.6 s of its 6.0 s loop on the encoders, so the full redraw is bound by x264.
- **Encoder settings:** fframes encodes at `crf=20 preset=medium tune=animation` with 1 x264 thread per encoder. movas encodes at crf 16 with 3 threads.
- **Thread sweep** (`lean-runs/tsweep-039.log`, sandboxed, paired, 3 rounds): threads 1, 2 and 3 with 6, 8 and 11 encoders all landed at 6.7–7.4 s, within noise. Output sizes moved by at most 9 bytes. No setting gains.
- **What remains:** the full-redraw gap is the encode quality target, not the pipeline. Lowering movas's crf to match fframes would trade quality for the bench. It is not adopted, pending a ruling on matched-quality comparison.

## P4 re-run on movas 0.4.0 (2026-11-29)

movas 0.4.0 is 0.3.9 plus the following:
- `docs/perf-gap/recommended.patch`: TCP encoder input, delta frames and the install's Deno module cache.
- A new default encode: x264 `ultrafast` crf 10, replacing medium crf 16. `--final` gives veryfast crf 13.

It is frozen in `bench/tools/movas-0.4.0`, identical to the repo's `runtime/`, `tool/`, `programs/` and `checks/` at the time of the run. Reference: `templates/movas/ref-040`. The run is paired (`lean/p4r040.py`, n=3, arm order rotated, Seatbelt, cold `.work`). One untimed render beforehand absorbed the install copy's first-launch cost. Results: `lean-runs/p4r040.json`.

| arm | full median (s) | full runs | noop median (s) |
|---|---|---|---|
| movas 0.4.0 | 4.45 | 4.72, 4.45, 4.36 | 0.75 |
| fframes | 5.90 | 5.99, 5.90, 5.73 | 5.64 |
| Remotion | 24.21 | 26.04, 24.21, 24.21 | 18.53 |

- **Full:** movas takes 75% of fframes' time and 18% of Remotion's.
- **Noop:** movas takes 13% of fframes' time and 4% of Remotion's.
- **Quality** of movas's full output against the lossless reference: SSIM Y .999988, SSIM All .999971, PSNR 72.4 dB. That is the highest of the three arms (`p4-matched-quality-results.md`: Remotion .999833 / .999734 / 58.35, fframes .999768 / .999646 / 56.50). On P4's matched-quality rule, movas runs at its default setting and has no need to lower quality.
- **Size:** the file is 22.1 MB, against 5.9 MB for 0.3.9.
- **Stability:** each arm's md5 is stable across reps.
- **Superseded as the comparison** by the `--final` re-run below: this run timed movas's iterate mode (Constrained Baseline, 522% of fframes' video bitrate) against the other arms' shipping encodes (`audit-0.4.0.md` finding 1).

## P4 re-run on movas 0.4.0 with `render --final` (2026-11-29)

Test-condition change approved by Eduardo: movas's bench renders use `--final` (`render-final.md`). Same frozen tool, reference and procedure as the run above (`lean/p4r040f.py`, n=3, paired, arm order rotated, Seatbelt, cold `.work`). Results: `lean-runs/p4r040f.json`.

| arm | full median (s) | full runs | noop median (s) |
|---|---|---|---|
| movas 0.4.0 `--final` | 6.09 | 6.13, 5.29, 6.09 | 0.75 |
| fframes | 6.20 | 6.74, 6.20, 6.17 | 5.89 |
| Remotion | 24.95 | 28.26, 24.36, 24.95 | 18.51 |

- **Full:** movas takes 98% of fframes' time (a tie under the 80–120% rule) and 24% of Remotion's. The sandboxed candidate at this setting measured 89% in an earlier session (`docs/perf-gap/REPORT.md` §10); shares move about ±10 points between sessions.
- **Noop:** movas takes 13% of fframes' time and 4% of Remotion's.
- **Output:** H.264 High, video 0.58 Mbps (fframes 0.50 Mbps). md5 `c0740c43…`, the same in all three reps.
- **This is P4's result for 0.4.0.** The iterate default (75% of fframes' time) is listed above as iterate mode only.
