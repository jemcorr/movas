# movas against "Remotion Alternatives for AI-Agent Motion Graphics in Late 2026"

2026-11-22. Input: a 42-page research report (PDF, outside this repository, `Agent-Friendly Remotion Alternatives.pdf`) that lists more than 30 alternatives to Remotion for agent-made video. This file places movas among them, proposes a benchmark, lists ideas worth taking, and judges the report's conclusions.

Sources and labels used below:

- "report says": the claim comes only from the report.
- "verified": checked on 2026-11-22 against the primary source (the GitHub repository's README, source file or LICENSE through the GitHub API, the arXiv abstract page, or the vendor's own docs page). Vendor READMEs are primary sources for what a tool claims to do, not proof that it works.
- "contradicted": the primary source says something else.
- "unverified": not checked, or the primary source does not say.
- movas facts come from `CLAUDE.local.md` (local, not in version control), `README.md`, `doing.md`, the files in `docs/`, and the Reel 2 evidence in `~/git/dev_sandbox/docs/ai-video-suite/`. No movas number below was measured for this report.

GitHub metadata pulled on 2026-11-22 (`gh api repos/<repo>`):

| Repository | License (GitHub detection) | Stars | Created | Last push |
|---|---|---|---|---|
| heygen-com/hyperframes | Apache-2.0 | 88,265 | 2026-03-10 | 2026-11-22 |
| givemotion/givemotion | MIT | 86 | 2026-10-27 | 2026-11-19 |
| dmtrKovalenko/fframes | MIT | 3,129 | 2021-11-22 | 2026-11-15 |
| BintzGavin/helios | Apache-2.0 (but the LICENSE file is Elastic License 2.0; see below) | 134 | 2025-08-12 | 2026-11-12 |
| gatewai-dev/framefields | Apache-2.0 | 530 | 2026-10-02 | 2026-11-18 |
| 0xS4N4TG/kinetograph | Apache-2.0 | 544 | 2026-10-23 | 2026-11-22 |
| diffusionstudio/editor | MPL-2.0 | 3,550 | 2026-07-07 | 2026-10-18 |
| hypit-ai/hypit | NOASSERTION (custom) | 31,106 | 2026-07-29 | 2026-11-20 |
| academa-labs/manimgx | MIT | 2,856 | 2026-10-05 | 2026-11-16 |
| nexu-io/openmotion | Apache-2.0 | 15,310 | 2026-05-11 | 2026-11-22 |
| remotion-dev/remotion | NOASSERTION (Remotion License) | 74,961 | 2020-06-23 | 2026-11-22 |

## 1. Where movas stands against the report

### Which architecture

The report sorts tools into five tracks: (1) HTML/CSS/GSAP in headless Chrome, (2) browserless native GPU engines, (3) bidirectional and word-anchored studios, (4) cloud JSON/template APIs with MCP, (5) bridges into pro tools (Blender, After Effects, Rive) and generative video.

movas belongs to track 1 by its renderer: a pinned chrome-headless-shell draws every frame, and ffmpeg encodes. It differs from the track-1 tools in what the agent edits and what is cached:

- The agent edits a text score (`.movas` lines, one event per line, times in beats). The compiler solves frame numbers in about 20 ms. HyperFrames, GiveMotion and Helios have the agent edit HTML with seconds-based timing. movas's timing model is closer to track 3 (Hypit anchors to spoken words, movas anchors to other events and beats), but nothing in movas is a GUI timeline.
- Programs emit display lists (`rect`, `text`, `image`, `shadow`, `group`), not DOM. The compositor in `runtime/reelrt.js` draws them on Canvas 2D or WebGL2, with three.js stages and HTML/CSS baked through SVG `foreignObject`.
- The cache unit is a 30-frame closed-GOP x264 chunk keyed by the hashes of its frames' display lists (`runtime/render.ts:148` and the chunk key in `CLAUDE.local.md`, "How a render works").

The owner's ruling keeps movas in track 1: agents keep Canvas 2D, three.js and the browser they know, even at some speed cost. Track 2 was examined and parked in `evidence/v2-browserless.md` (2026-11-02): a browserless renderer saved at most about 2 s of 6.2 s on a small note, and GL programs (three.js and the wall), not the 2D compositor, take most of the draw time.

### Tool table

Rows are the tools most relevant to movas. "R" means "report says"; "V" means verified against the primary source; "C" means contradicted; "U" means unverified.

| Tool | Incremental re-render | Agent checks / QA | Determinism | 3D | Audio | License | Browser | Agent interface |
|---|---|---|---|---|---|---|---|---|
| **movas** | 30-frame closed-GOP chunks keyed by display-list hashes; matching by content, so whole-chunk shifts hit. One-cue note 2.2 to 2.4 s on the 3,151-frame benchmark film | `check` (timing, rules), `report` (on-screen defects vs last save), `do` (DONE/NOT DONE, refuses an edit that changes no frame, meaning-rule delta, motion step/spike delta), `verify` (text stability, flashes), `purity` (state leaks), `film` (post-cut text review) | Same bytes on one machine with the same settings, usually; up to 2 differing frames per scene treated as noise; clocks and `Math.random` banned in frames | three.js and WebGL2 inside the same compositor | Mix in a Deno worker from the solved score, sample-accurate cue times, cached when no sound row changed. Loudness and clip metrics only in `film` | Private repository, no license chosen | Pinned chrome-headless-shell | CLI; `brief` (2.8 KB) and `help`; text output; exit codes 0/1/2; no MCP, no llms.txt, no `--json` on agent commands |
| HyperFrames | V: no reuse of unchanged parts found by GiveMotion's comparison table; U from HyperFrames' own docs | V: CLI "Scaffold, preview, lint, inspect, and render"; per GiveMotion's table, `lint` and `check` cover layout, motion assertions, contrast and audio (U in HyperFrames' own docs) | V: README says "same input, same frames, same output" | V: Three.js through adapters | V: `<audio>` elements, mixed by the producer | V: Apache-2.0 | V: headless Chrome | V: 9 skills (README); R said "21-skill plugin" (C); `llms.txt` per GiveMotion's table (U) |
| GiveMotion | V: "only the 1–2 s parts that changed … byte-identical to a full render", segments fingerprinted on "everything that can affect its pixels" | V: `check` (cut-off, covered, overlapping, small or low-contrast text, smudged transitions, pacing faults), `snapshot`, `review` against brief beats with motion strips, `analyze --compare` | V: "1 worker and N workers produce the same bytes", one open macOS case | V: "3D worlds" and camera listed; engine detail U | V: renders MP3/WAV/M4A; beat-synced cuts | V: MIT | V: Chrome | V: skill pack, `AGENTS.md`, `llms.txt`, typed `check()` returning `{ ok, errors, warnings, issues }` |
| fframes | R: compile-time static subtree caching; U | V: `inspect` (missing media and fonts, clipped text, panics, exit code 2 on problems), `strip`, `onion`, `snapshot` R, `audio analyze` (LUFS, true peak, clipping, silence, loudness per scene), `render --draft`, `--json` on every command | U | V: README shows a turning 3D monitor; GPU shaders | V: `AudioMap`, audio analysis module | V: MIT | V: none (Rust, Skia, static libav) | V: skill `fframes-video`, `AGENTS.md`, `--json` |
| Helios | U | U | R: CDP virtual time; V: README describes `Emulation.setVirtualTimePolicy` | V: WebCodecs path for Three.js | V: "client-side (WebCodecs)" mixing | V: engine Elastic License 2.0 (LICENSE file), skills Apache-2.0; GitHub's detector shows Apache-2.0, which is wrong for the engine | V: Chromium via CDP | V: `llms.txt`, "structured errors … machine-parseable", `npx skills add` |
| Framefields | U | U | V: README claims "Deterministic & Frame-Accurate" | V: glTF/GLB, PBR, cameras | V: BeatGrids, procedural SFX | V: Apache-2.0 | V: none (WebGPU/Dawn) | V: `npx skills add gatewai-dev/framefields` |
| Kinetograph | R: frame deduplication; U (not in the README) | R: `doctor` with unimplemented checks | U | V: WebGL shaders, 3D | V: Web Audio | V: Apache-2.0 | V: none; runs Remotion TSX and HyperFrames HTML | U |
| Diffusion Studio Editor | U | V: `diffusion check` (black-frame gaps, never-visible nodes, failed sources), `capture`, `filmstrip`, `waveform` (silence flagged), `listen` (asks a multimodal model) | U | U | V: waveform, transcribe, listen | V: MPL-2.0 | Desktop app; U for the renderer | V: MCP server registered with the agent; every CLI command is an MCP tool |
| Remotion (baseline) | V per GiveMotion's table: no automatic reuse; frame ranges by hand | ESLint plugin (GiveMotion's table, U) | Pure function of the frame number | `@remotion/three` | Mature | V: Remotion License (company license at 4+ employees per R) | Headless Chrome | V: hosted MCP shut down on 2026-10-26; agent skills and `/remotion-docs` replace it |

Notes on the table:

- The chunk grid restarts at every scene start (`runtime/render.ts:67`). So a time shift of any size inside one scene misses only that scene's chunks after the edit. The scenes after it hit the cache if their content is the same.
- GiveMotion's README holds a three-way comparison table (GiveMotion, HyperFrames, Remotion). It is a vendor's view of its rivals. Cells that rest only on it are marked so.

## 2. Which tools to benchmark against movas

### Shortlist

| Tool | Why | Hypothesis it tests | Claims checked |
|---|---|---|---|
| **Remotion** (control) | The baseline of every movas number so far (`README.md`, Benchmarks). It keeps the new results comparable with the Reel 2 rounds | movas still costs a fraction of Remotion's tokens and wall time on small notes, now on this build and on a second film. No agent has run a benchmarked note on this build (`doing.md`) | V: MCP shut down 2026-10-26 (`packages/docs/docs/ai/mcp.mdx`). R: company license from 4 employees |
| **HyperFrames** | The most used track-1 tool (88,265 stars, V). Same browser architecture as movas, HTML authoring, opinionated skills | (a) A taste-heavy skill improves first cuts more than the tool does. (b) A score plus a content-hashed cache beats plain HTML on note cost | V: Apache-2.0, 9 skills, CLI lint and inspect, "deterministic". R and V (iArt.ai page): the skill loaded in 8 of 8 sessions and HyperFrames took 39.7 min of first-build wall against Remotion's 25.9 min |
| **GiveMotion** | The closest design twin found: headless Chrome, fingerprinted 1–2 s segments re-rendered byte-identically, frame checks with pacing faults, `review` against brief beats | movas's display-list chunk cache plus `do` beats a segment-fingerprint cache plus `check`/`review` on notes. If it does not, the score is the only thing movas adds | V: MIT, created 2026-10-27, 86 stars, all features in the row above from its README. Its own benchmark claims 387 s total render against Remotion's 1,404 s on 15 briefs (vendor-run, U) |
| **fframes** | The strongest agent QA CLI found, and a browserless engine | (a) A browserless engine beats movas on full redraw and note renders on the same scenes. (b) Its QA (`inspect`, `onion`, `audio analyze`) catches planted defects movas misses | V: MIT, `inspect` exits 2 on problems, `onion`, `strip`, `audio analyze` with LUFS, true peak, clipping, silence per scene, `render --draft`, `--json` everywhere (`fframes/src/renderer/cli.rs`). R: "31x faster than Remotion" on a synthetic 100k-element CPU scene (U) |
| **Framefields** (optional 5th) | Browserless, with 3D, vector text and BeatGrids in one engine | Same as fframes (a), on a TypeScript API agents know better than Rust | V: Apache-2.0, WebGPU/Dawn, glTF, BeatGrids, `npx skills add`. R: no native-GPU FPS figure published |

Render-only extra arm, no agent: **Kinetograph** claims to run Remotion TSX and HyperFrames HTML without a browser (V, README). Running the Remotion and HyperFrames ports through it measures what dropping the browser buys on identical source, at almost no porting cost. Its frame deduplication is R only; it is not in the README.

Not shortlisted: Helios (134 stars, engine under Elastic License 2.0, no incremental claim found), Diffusion Studio Editor (an editor for footage; its checks are worth reading, not racing), Hypit (generative footage workflows and a custom non-OSI license), cloud JSON APIs (a different product shape; they cannot express the three.js wall), ManimGX (math explainers).

### Base video: tool-neutral spec

A fresh film, so no tool carries the benchmark film's history, and so the result does not depend on one product's film. Content is fictional and neutral.

- 60 s, 1080x1920, 30 fps, 1,800 frames. Music at 120 BPM, so 1 beat is 15 frames and 1 bar is 60 frames. H.264 MP4 with AAC 48 kHz.
- Pinned assets, shipped with the spec: one OFL font family (Inter), one CC0 music bed of at least 60 s, eight CC0 sound effects (pop, whoosh, impact, tick, two UI clicks, riser, end hit), one CC0 glTF model under 2 MB, one PNG logo.

| Scene | Time | Content | What it exercises |
|---|---|---|---|
| S1 title | 0–6 s | Headline in 3 word groups, one accent word, hits on beats, impact sfx | Kinetic text, word grouping, sync |
| S2 chat | 6–20 s | Phone chat between two people: 7 bubbles, sent bubbles green and right-aligned, received grey and left; shrink-to-fit bubbles; a typing indicator; the list scrolls under a fixed header; a pop sfx per bubble | Chat-like UI, text layout, clipping under a header, sender distinction without colour alone |
| S3 data card | 20–30 s | Card with a 4-bar chart that grows on beats and a counter that rolls to a value | Data-driven motion, number formatting |
| S4 3D | 30–42 s | The glTF model turns under a key light; a 2D label follows one point of the model; camera dolly | 3D inside the same film, 2D tracking a 3D point |
| S5 wall | 42–52 s | 24 message tiles in 4 columns scroll at different speeds; one tile pops toward the camera | Motion stress (the wall-jitter class of bug), many elements |
| S6 end card | 52–60 s | Logo, call to action, end hit on the downbeat | Layout, final sync |

Done means, per scene: exact text, timings within 1 frame of the stated beat, the stated sfx at the stated beat, no clipped text, no frame-to-frame jump over 2 px on a path meant to be smooth.

### Test matrix

Method copied from the Reel 2 rounds (`evidence/prereg-v2.md`, `evidence/v2-effort.md`, `README.md` Benchmarks):

- Pre-register every arm, wording, pass rule and expected result in a dated file before any run. Changes get a new dated section.
- One-step launch (the whole task in the first prompt): two-step launches failed for 30+ agents and low-effort agents refused resumed tasks.
- Same model and same effort on every arm of a row. Effort moved the numbers more than the tool did.
- Each arm gets only its tool's official docs or skill, a fresh copy of the project, and the same prompt wrapper with "do not read anything outside the directory".
- Measures per run: peak context above the run's first turn, output tokens, wall time, number of tool calls, and correctness judged from the working tree and frames against the done criteria, not from the agent's report. Record each report as true or false.
- n=3 per arm per cell. If a median lands within 20% of a target, run 3 more.
- Runs of one cell start together or one at a time on an idle Mac; record the load. One render at a time for render measurements.
- Report every figure as the arm's share of Remotion's median, never as "Nx".

| Block | What | Arms and setting | Measure |
|---|---|---|---|
| A. First cut | Build the base video from the spec, cold | All 5, Opus at high (owner ruling for first cuts) | Tokens, wall, done criteria met, owner's blind review of one cut per arm |
| B. Reference cuts | One accepted cut per tool, built or fixed by hand until it meets the done criteria and matches a 12-frame parity sheet | All 5 | Porting hours (cost, not a result). Notes run on these, so every arm starts from an equal cut; notes on each arm's own first cut are not comparable ("the arms start from different cuts, so this is no tool ratio", `PLAN-v2.md`) |
| C. Small notes | N1: change words in S2 bubble 4. N2: regroup the S1 headline as "First / *second* / third". N3: hold S2 bubble 5 two beats longer; the reply and all later events stay on their beats. N4: add `whoosh` at volume 0.4 half a beat before the S3 card appears | All 5, Sonnet low | Peak, output, wall, correctness |
| D. Medium notes | N5: insert a new received bubble after bubble 3 with its pop. N6: change the four chart values and make bar 2 the accent | All 5, Sonnet low | Same |
| E. Creative notes | N7: one S5 tile pops toward the camera and settles back in 1 bar. N8: the model turns the other way and the label follows a different point | All 5, Sonnet low, plus one cell at Opus high | Same, plus the owner's review of motion |
| F. Follow-up note | After N1, the same agent gets "S6: the button should say Order now. Give me a half-res preview." | All 5, Sonnet low | Wall from note arrival to the hand-back with a preview path |
| G. Render speed | Full redraw with no cache; one-note incremental for N1 (no shift) and N3 (shift inside a scene); no-op; half-size preview | All 5 plus Kinetograph render-only | Wall, n=5 time-paired and alternating, cold build time reported apart (fframes compiles Rust) |
| H. Output quality | Each tool's default master, plus a second render at a matched x264 setting where the tool allows it | All 5 | Bytes; SSIM and VMAF against each tool's own lossless render; OCR word accuracy on S2 and S5 small text from the decoded master |
| I. Checks | Plant 10 defects in each reference cut: clipped bubble text, two overlapping labels, low-contrast text, text off-screen, a sfx 4 frames late, a sfx +9 dB that clips, one 20 px one-frame snap on an S5 tile, a scene-order state leak (a GL state not restored), 10 black frames, a line that leaves before its reading time. Also run every check on the clean cut | All 5, model-free: run each tool's own checks only | Caught, missed, false flags on the clean cut |
| J. Flexibility | Reformat to 16:9 and 1:1; a 4K60 sting; ProRes 4444 with alpha; a voice-over with lines anchored to words; one live-footage clip; 5 text variants from data | All 5 | Can or cannot, and the agent cost when it can |
| K. Determinism | Render twice; render with 1 and N workers; render each scene alone and compare with the whole (as `./movas purity` does) | All 5 | Differing frames by framemd5 |

What is infeasible or costly per tool:

- **Remotion**: nothing new. Free for evaluation (R). The prior methodology and harness exist.
- **HyperFrames**: needs Node 22+ and ffmpeg (R). No automatic reuse found, so block G's note renders are full renders; that is a result, not a fault. Its skill loads cost tokens in every run; count them, since its users pay them.
- **GiveMotion**: v0.1.x, created 2026-10-27, few contributors (R: two). Pin the version; expect breakage. Block B may take longer.
- **fframes**: the agent writes Rust. Every edit pays a cargo build; count it in wall time. The first build downloads prebuilt Skia and ffmpeg, or compiles them for up to about 20 minutes (V, README). Chat bubbles with shrink-to-fit text in SVG may be hard, and HTML is not available. Block J reformat may need code changes.
- **Framefields**: WebGPU on Metal through Dawn; young project. If block B fails within a fixed porting budget (suggest 4 hours), drop the arm and record why.
- **movas**: Mac-first; the pinned shell is copied in by hand. ProRes and alpha output do not exist, so block J records "cannot". Planted sound and motion defects test checks that `do` says it does not run.
- **All**: block B is the largest cost (5 ports, by hand). Blocks C to F are 5 arms x 10 notes x n=3 = 150 agent runs, plus 15 first cuts. Block I is model-free and cheap once block B exists.

## 3. What to steal

Ranked by expected gain over cost. Gains are estimates from movas's own measured numbers, with the assumptions stated. None is measured for this file. Per the rulings: profile first, state the gain before building, and land perf changes as one reviewed batch.

Context for every speed gain: on a cold note, model output is 80 to 97% of the agent's wall time (`CLAUDE.local.md`, agent workflow findings). A cold small note took 28.7 to 35.8 s at Reel 2 rd19 (`PLAN-v2.md`). So a tool-side saving of 2 s is about 5 to 7% of a note's wall time, not more.

### 1. One shell per note: run the scan inside the plan pass

- **Source.** CodeReel (arXiv 2611.22967, V): agents spend "over a third" of session time in builds that block them, and "half of the builds stop at a check, where the agent needs only the verdict". The report repeats this as 37.0% and 51.8%; the abstract confirms 37.5% and "half".
- **movas now.** A one-cue `do` takes 6.8 s: plan pass 1.7 s, scan pass for the meaning delta 2.8 s on a second shell boot, still 1.3 s (`doing.md`, measured 2026-11-18).
- **Expected gain.** 1.5 to 2.5 s per `do` (`doing.md` estimate): the second shell boot (about 0.2 s), its module installs (about 0.38 s) and the repeated plan work go. About 25 to 35% of a `do`, about 5 to 8% of a cold note's wall.
- **Sketch.** The plan pass already walks every frame's display list. Emit the scan's per-element records from the same walk and return them with the hashes. Keep the scan's output format so `film.ts` and `meaning_delta.ts` do not change. Gate: `report` and `do` output equal before and after on the 12 replay notes in `docs/motion/settle-motion-replay.md`.
- **Conflicts.** None. It keeps the browser.

### 2. Per-scene loudness, peak and clip delta in `do` and `report`

- **Source.** fframes `audio analyze`: "Loudness (LUFS), true peak, clipping, silence and loudness per scene" (V, `fframes/src/renderer/cli.rs:323`). Diffusion Studio `waveform` flags silence (V, README).
- **movas now.** `film` computes `clip_samples silence_s cue_lag_frames bed_off_ms` for the whole film (`tool/rules.md:57`), and `craft.meaning` holds loudness limits. `film` is post-cut only. `do` prints "not checked: sound, motion". Only the owner has checked sound.
- **Expected gain.** Catches the sound defects a note can introduce: a sfx that clips, a loudness jump in one scene, a cut that leaves silence. Block I's planted +9 dB sfx is the test. Cost: one ffmpeg `ebur128` and `astats` pass over the mix, run only when the mix changed (it is cached otherwise). Estimate under 1 s for a 103 s mix; unmeasured. Both filters are in the local ffmpeg 9.0.2 (V, `ffmpeg -filters`).
- **Sketch.** After the mix, run the meters per scene from the solved scene spans; store with the save; print "sound: N new, N gone" in `do` like the meaning-rule delta. New only if a scene's value crossed a limit that the saved version did not cross.
- **Conflicts.** The 2026-11-08 deliberation kept sound out of the note loop "for now" (`docs/deliberation-agent-surface.md`, T2). That was about false alarms of the motion detector, not a ruling. Gate it the same way: zero new flags on the clean replay notes first. It does not hear sync or taste, and must say so.

### 3. A generic craft guide for first cuts, gated by an A/B

- **Source.** The iArt.ai benchmark (V, page read 2026-11-22): a blind judge preferred HyperFrames on 6 of 8 jobs; the agent loaded HyperFrames' skill in all 8 jobs and Remotion's in 1. The page also says Remotion finished faster in about half the agent steps, and discloses that iArt is built on Remotion; the report omits the disclosure. GiveMotion ships "15 render-verified technique recipes, 8 named looks, 9 genre guides" (V, README).
- **movas now.** `tool/brief_short.md` (2.8 KB) teaches the loop, not taste. `tool/programs.md` is API. First cuts are where movas does worst: 49 to 196% of Remotion's tokens, and the owner's blind review found no tool advantage (`README.md`). His common note was implausible conversations and pacing (`PLAN-v2.md`).
- **Expected gain.** Hypothesis only: better first cuts. Expected cost: more tokens and wall per first cut (HyperFrames took 53% more first-build wall than Remotion in iArt's runs). Neither number transfers to movas.
- **Sketch.** `tool/craft.md`, printed by `./movas help craft` and named in `brief` for first cuts only: pacing per beat, reading time, words per beat, one accent per line, motion grammar, contrast. Nothing product-specific. A/B at Opus high, n=3 per arm, with the owner's blind review as the measure.
- **Conflicts.** "Nothing product-specific in the tool" bounds the content. Rules a film needs stay in the film's folder.

### 4. Lines anchored to spoken words

- **Source.** Hypit, Explainroo, Videowright (R: word timing from WhisperX or Whisper). FFmpeg has a `whisper` filter that runs whisper.cpp (V, ffmpeg-filters docs section 8.122). The local ffmpeg 9.0.2 is not built with `--enable-whisper` (V, `ffmpeg -buildconf`). Word-level timestamps from that filter: U.
- **movas now.** Times are beats and offsets from other events. The F1 explainer trial used a `say` voice-over, and one score line moved 69 events after it (`evidence/flexibility.md`), so relative timing already reflows. There is no anchor to a word inside a voice-over clip.
- **Expected gain.** Flexibility for narrated films, not speed: a voice-over re-record re-times every anchored line with no hand edit. No film in hand needs it today.
- **Sketch.** An alignment step writes `film/vo/<clip>.words.json` (word, start, end). The compiler accepts `@vo.<clip>.w<n>` or `@vo.<clip>."word"` as a time. The alignment runs once per clip and is cached by the clip's hash, so the 20 ms compile stays fast.
- **Conflicts.** A new dependency (whisper.cpp or a model file). Build it only when a narrated film exists.

### 5. Measure, then maybe reuse frames across time shifts inside a scene

- **Source.** CodeReel (V, abstract): "Exact frame reuse keys each frame by its drawing commands, regardless of its position in time"; on time-shifting edits it renders 43.9% of frames against 99.8% for Manim-style caching.
- **movas now.** Chunks restart at each scene start (`runtime/render.ts:67`) and match by content, so later scenes survive a shift. Inside the edited scene, every chunk after the edit misses unless the shift is a multiple of 30 frames. A 1-beat hold in a three.js scene redrew 1,170 frames in 18.25 s on Reel 2 rd12 (`evidence/v2-browserless.md`); that was before some later changes and may not hold now.
- **Expected gain.** Unknown until measured. Upper bound: the draw and readback of re-used frames, about 6.2 ms per frame on the master (`CLAUDE.local.md`), and less where x264 is the bottleneck, since re-used frames are still encoded.
- **First step (cost: an hour, no runtime change).** From the plan hashes before and after the replay notes, count frames whose display-list hash existed in the saved plan at another position. If under 10% of redrawn frames on hold notes, stop.
- **Sketch if it pays.** A raw-frame cache keyed by display-list hash at preview scale (about 2 MB per frame) for the redrawn tail only, or chunk boundaries at hold points so a shifted tail realigns.
- **Conflicts.** None; storage cost must be stated first.

### Lower ranks

6. **`--json` and documented exit codes on `check`, `report`, `do`.** Source: fframes (`--json` on every command, `inspect` exits 2, V), Helios ("structured errors", V README), GiveMotion's typed `check()` (V). movas exits 0, 1 or 2 with text (`tool/cli.ts`). Gain for agents: small. In the T1 settling runs, about 60k of a 67k peak was harness overhead and output was 1.3 to 2.1k tokens (`docs/deliberation-agent-surface.md`); agents already read the text without wrong turns. Gain for scripts (gates, replays): real but internal.
7. **Onion view, `look a..b --onion`.** Source: fframes `onion` (V), HyperFrames "onion-skin trail" (per GiveMotion's table, U). One image showing a path is cheaper than six frames for motion review. Frame-only judges did not catch motion problems before (`CLAUDE.local.md`), so the gain is uncertain. Cheap to build.
8. **Pacing checks as rule primitives.** Source: GiveMotion `check` flags "long dead stretches, an empty opening, text that leaves before you can read it, or a camera move that arrives too late" (V). movas has reading floors in `check`. Dead stretches and empty openings could be craft rules computed from the solved score. Mark them "unvalidated" until set on a second film.
9. **Persistent page plus per-scene plan memo.** On movas's own perf list (`doing.md`): no-op about 0.5 s, small note 1.0 to 1.3 s. After item 1, part of this gain is gone. It keeps GL state across renders, the class of bug `purity` exists for.
10. **Run checks first, render beside them.** Source: CodeReel's "blocking-aware scheduling" (V). Start the preview's missed chunks at idle priority while `do` runs its checks; drop them on NOT DONE. Gain bounded by the check time that is not already overlapped; measure the `do` timeline first.

### Rejected

| Idea | Source | Why rejected |
|---|---|---|
| Browserless native GPU renderer | Framefields, fframes, Kinetograph, MotionSwift, vork | Owner ruling: keep Canvas 2D, three.js and the browser agents know. Measured: at most about 2 s of 6.2 s on a note, and GL programs, not the 2D compositor, take most of the draw (`evidence/v2-browserless.md`). The master is bound by x264 CPU, which a native renderer does not remove (`docs/perf-full-redraw.md`) |
| Frame deduplication, or encoding held frames as longer frames | Kinetograph (R), ManimGX (V: its benchmark notes encode held frames once) | Only 47 of 3,091 frames equal their predecessor (`CLAUDE.local.md`) |
| An MCP server | Diffusion Studio, JsonCut, Shotstack | Remotion shut its own down for stale data, token cost and unreliable invocation (V). movas's CLI works for agents; the T1 arms had 0 wrong turns |
| llms.txt | Helios, ManimGX, GiveMotion | `./movas brief` serves the same purpose. The T1 arms tied; the smaller page won |
| WebCodecs encode in the page | Helios | WebGPU readback was tried and dropped (no gain, slower previews, one nondeterministic output). x264 CPU is the master's bound |
| CDP virtual time to allow CSS animations and GSAP | Helios | Programs are pure functions of the frame, which the display-list hashes depend on. Virtual time would let state hide outside the hash. HTML and CSS already bake through `{op:"html"}` |
| Bidirectional GUI timeline | Diffusion Studio Editor, HyperFrames Studio, OpenMotion | Large build, no measured need. The owner gives notes in words, and `do` carries them. Revisit only if a measured note class fails in words |
| Cloud JSON template APIs, generative footage | JsonCut, Shotstack, Creatomate, Revid, LTX | Different product shape; they cannot express a three.js wall. Footage can enter movas as an image or video asset if a film needs it |
| Parallel pages | (movas perf list) | Adds page CPU to an x264-bound master; not built for that reason (`doing.md`) |

## 4. The report's conclusions

### Conclusions that hold

- **Remotion's hosted MCP is gone.** V: Remotion's docs say it shut down on 2026-10-26 because its data could be stale, Remotion paid the token costs, installs were hard and agents did not invoke it reliably. It points users to agent skills.
- **A taste-heavy skill, not the renderer, likely drove HyperFrames' visual edge.** V that iArt.ai reports 6 of 8 blind wins, the skill loaded in 8 of 8 jobs, and 39.7 min against 25.9 min of first-build wall. The causal reading is iArt's inference, not a controlled result. iArt discloses it is built on Remotion; the report leaves that out.
- **Builds block agents for a large share of a session.** V: CodeReel's abstract ("over a third", 37.5% of later frames drawn before, half of builds stop at a check).
- **Looking at more frames does not predict quality.** V: VibeVideoBench's abstract ("how much they look does not predict quality"). The Spearman value of -0.07 is U.
- **Licenses.** V: HyperFrames Apache-2.0, GiveMotion MIT, fframes MIT, Framefields Apache-2.0, Diffusion Studio Editor MPL-2.0, Helios engine Elastic License 2.0 with Apache-2.0 skills, Hypit a modified Apache-2.0 that forbids multi-tenant hosting and commercial redistribution, ManimGX code MIT with GPL-3.0-or-later native wheels (x264 inside).
- **The playbook's structural advice** (pre-flight checks with exit codes, taste outside the renderer, audio or words as the clock, licence audits) is sound and mostly matches what movas learned on its own.

### Conclusions that are weak

- **Star counts as adoption.** HyperFrames went from 0 to 88,265 stars in eight months (V); Hypit has 31,106 (V). Stars do not measure use or quality. The report leans on them throughout.
- **"More than 30 viable alternatives."** Several were weeks old on the report's date: GiveMotion (created 2026-10-27), Kinetograph (2026-10-23), Framefields (2026-10-02), ManimGX (2026-10-05) (V). "Viable" is not tested.
- **Speed ratios.** Almost all come from vendors: fframes 31x on a synthetic 100k-element CPU scene, ManimGX 90.6x against CPU ManimCE (V as a README claim, with held frames encoded once, which flatters it), MotionSwift 5.92x to 18.89x, vork 2x to 22x. The report itself says no independent head-to-head exists. None of them is on a scene like a chat UI with text.
- **Specific numbers that do not match the source.**
  - C: "a 21-skill Claude Code plugin" for HyperFrames. Its README says it "ships 9 skills".
  - C or at least inconsistent: VibeVideoBench per-system scores. The report gives GPT-6 Astra 74.5% and Claude Opus 5.5 76.3%. The abstract ranks GPT-6 Astra first and says "the strongest system satisfies every core requirement on 76.3% of tasks". Unresolved without the paper body.
  - U: Kinetograph's frame deduplication is not in its README.
  - Helios: the report is right (ELv2), but GitHub's own license detection shows Apache-2.0. Read the LICENSE file, not the badge.
- **Sources.** Many citations are comparison pages by vendors of competing tools (Fluos, Wireflow, Pexo, Voyager, Vidova, JsonCut, iArt.ai) or Reddit anecdotes (the "100-prompt" post-mortem). Several URLs carry tracking parameters (`utm_source=ai-dalil...`). Treat the report as a list of leads, not evidence.
- **"Browserless native GPU is the fastest-moving frontier."** An opinion. The supporting data are vendor benchmarks on scenes chosen by the vendors.

### What it implies for movas

1. Nothing in the report overturns the browser ruling. The report's case for dropping Chromium is build latency, and movas's measured latency on a note is already about 2.2 to 2.4 s for the render and 6.8 s for a full `do`; the remaining cost is a second shell boot (steal 1), not the browser itself. The master is x264-bound; a native renderer does not change that.
2. movas's chunk cache is not unique. GiveMotion re-renders fingerprinted segments byte-identically, and CodeReel shows frame-level reuse keyed by drawing commands in research. movas's claim must be measured against GiveMotion, not asserted.
3. movas's weakest area, first cuts, is where the report's evidence (iArt, GiveMotion's recipes) says taste guidance matters most. That is testable with an A/B at low build cost (steal 3).
4. The gaps the report exposes that movas has not measured: sound checks in the loop (steal 2), voice-over timing (steal 4), output formats (ProRes, alpha, WebM, GIF), and any license.

## 5. Where movas is already ahead, and where it is behind

Evidence strength, per row:

- **movas measured**: a number in movas's docs or evidence files.
- **competitor checked**: the competitor's README or source was read on 2026-11-22. "Lacks" means the README or source read does not describe the feature; that is absence of evidence in one document, not proof the tool cannot do it.
- **possible, unverified**: movas has the feature, but no competitor check settles whether it is an advantage.

Competitors checked for every row: HyperFrames, GiveMotion, fframes, Helios, Framefields, Kinetograph and Diffusion Studio Editor (READMEs), plus fframes `cli.rs`.

### Ahead

| Claimed advantage | What movas does | Competitors | Evidence strength |
|---|---|---|---|
| **The tool judges done, and refuses a no-op** | `do` compares picture hashes before and after and refuses an edit that changes no frame; prints DONE / NOT DONE, the alternative command, what it did not check, and a meaning-rule delta (`tool/do.ts:653`, `CLAUDE.local.md`). In the T1 settling runs, `do` refused a word change 9 of 9 times on a stale span, and every run recovered by hand to DONE (`docs/deliberation-agent-surface.md`). Agents' self-reports are unreliable (5 of 9 true at Sonnet low on Reel 2) | No README read describes a verdict that refuses a no-op edit. GiveMotion's `check` returns `{ ok, errors, warnings }` and fframes `inspect` exits 2 on problems: both judge the frame, not whether the edit landed | movas measured; competitor checked (absence in READMEs) |
| **Text-as-film review (`./movas film`)** | Drawn-versus-declared facts, chat ledger, outline, sound, as text with no model. Caught bad bubbles and a mislabel 6 of 6 where frames-only review caught 0 to 1 of 3 (`CLAUDE.local.md`) | GiveMotion `review` and `snapshot`, Diffusion `capture`, fframes `strip`, HyperFrames `snapshot` (per GiveMotion's table) all give images to a model. None read describes a text report of drawn facts against declared intent | movas measured (one film, n small); competitor checked (absence) |
| **Incremental render that keeps whole later scenes** | 30-frame closed-GOP chunks keyed by display-list hashes, grid restarted at each scene, matched by content (`runtime/render.ts:67`, `:148`). One-cue note 2.2 to 2.4 s, no-op 1.6 s, full redraw 34 to 39 s on 3,151 frames (`CLAUDE.local.md`) | HyperFrames and Remotion: no automatic reuse (GiveMotion's table; HyperFrames' own README read does not describe one). **GiveMotion matches it in kind**: fingerprinted 1–2 s segments, byte-identical to a full render. Whether GiveMotion's fingerprint survives a time shift: U. CodeReel (research) keys frames by drawing commands regardless of time | Ahead of HyperFrames and Remotion: movas measured, competitor checked. Against GiveMotion: possible, unverified (block G settles it) |
| **Director-written meaning rules** | `film/meaning.txt` rules per element (`rule r where id=... expect ...`), packs, diffed against the last save in `do` and `report` (`tool/rules.md`, `docs/deliberation-agent-surface.md` T2) | GiveMotion `review` checks a brief's timed beats and builds a rubric for a critic sub-agent (closest). No README read describes declarative per-element rules a director writes | movas built and exercised; catch rate on real notes not measured; competitor checked (absence) |
| **Scene-order state-leak check (`purity`)** | Renders the film, then each scene alone, compares raw-frame hashes. Caught the FLIP_Y avatar bug at 462 of 465 frames (`CLAUDE.local.md`) | GiveMotion tests "1 worker and N workers produce the same bytes", which exercises start-position dependence in part. No other README read describes it | movas measured; GiveMotion matches in part (competitor checked) |
| **Per-element motion step and spike check in the note loop** | `runtime/motion.js` tracks element paths in the plan pass and reports `motion.step` / `motion.spike` as defects, diffed against the save | fframes `onion` and GiveMotion motion strips give images; HyperFrames "motion assertions" per GiveMotion's table (U in its README). None read describes an automatic per-element step detector | movas measured, with a failed gate: s07 wall plant 4 of 6, accepted as a detection limit (`docs/motion/gate-motion.md`). An advantage in kind, not in proven catch rate |
| **three.js inside the hashed compositor** | three.js stages draw inside the same display-list pipeline, so the chunk cache and `purity` cover them | HyperFrames (Three.js adapter), Helios (WebCodecs path), Framefields (glTF) all have 3D | Possible, unverified: 3D itself is common; only the cache coverage may be unique |
| **Audio mixed from the solved score** | Clips summed at sample times from the solved score in a worker, cached when no sound row changed (`runtime/mix.ts`, `runtime/audio_worker.ts`) | GiveMotion beat-synced cuts, Framefields BeatGrids, fframes `AudioMap`. All mix audio | Possible, unverified |
| **Cheaper notes than Remotion** | Small notes at 22 to 44% of Remotion's peak tokens, follow-up note 16% of its wall (Sonnet low) (`README.md`) | Measured against Remotion only | movas measured on Reel 2 snapshots, not this build; no other competitor measured |

### Behind

| Area | movas | Competitors (V unless marked) |
|---|---|---|
| Determinism claim | "Usually the same bytes" on one machine; up to 2 differing frames per scene treated as noise; an unexplained S1 frame-110 flake | GiveMotion: same bytes with 1 or N workers, tested, one open macOS case. HyperFrames: "same input, same frames, same output" (claim) |
| Output formats | H.264 MP4 with AAC only | ProRes 4444 with alpha, WebM, GIF, PNG frames in GiveMotion and HyperFrames |
| Live preview and editing | None; `look` makes stills and sheets | GiveMotion `dev` (scrub, frame step, sound), HyperFrames Studio, Diffusion Studio Editor (bidirectional), fframes preview window |
| Platforms and hosting | Mac first; Linux Intel works; NVIDIA fails (headless shell needs `VK_EXT_headless_surface`); no cloud | HyperFrames: Docker, Lambda, Cloud Run, HeyGen cloud |
| Sound checks in the loop | None in `do`; `film` post-cut only | fframes `audio analyze` per scene; Diffusion `waveform` |
| Voice-over and words | No word anchors, no transcription | Hypit, Explainroo, Videowright (R); Diffusion `transcribe` (V) |
| First cuts | No tool advantage in the owner's blind review; 49 to 196% of Remotion's tokens | HyperFrames and GiveMotion ship taste recipes and looks |
| Ecosystem | No block catalog, no skill distribution, one film, one director | HyperFrames about 450 catalog blocks (R), 9 skills; GiveMotion 22 blocks |
| Machine-readable output | Text and exit codes 0/1/2 | fframes `--json` on every command; GiveMotion typed `check()` |
| License | None chosen; private repository | All shortlisted competitors carry a license |
| Benchmark freshness | Every agent figure is from Reel 2 rd1 to rd18, not this build | GiveMotion published rounds on 2026-11-05 and 11-06 (vendor-run) |
