# Design draft: the tricky round (phase 8)

Status: draft for the owner, 2026-11-26; film replaced by `film-tricky.md` the same day. Nothing here runs until the owner approves it. After approval it becomes three files, each frozen with a sha256 before any agent run: `film-tricky.md` (the pixel spec), `notes-tricky.md` (the chain cards) and `tricky-prereg.md` (hypotheses, design, scoring, as `cheap-notes-prereg.md`).

## 1. Why this round

The simple round (phases 1 to 7) answered "can each tool do a pinned 60 s explainer and six small notes". All arms could. movas tied Remotion on tokens and dollars and took about twice its wall, mostly from `purity`. Two lessons from it shape this round:

- A first cut from a spec that pins every pixel tests transcription more than the tool (phase 1: Remotion and HyperFrames cuts reached SSIM 0.995 against each other).
- Every note was small and independent, so none touched what movas was built for: a timing score that cascades, a chunk cache, `do` with its picture check, and checks that read motion.

This round tests the conditions under which movas should win, and says in advance what would show it does not.

## 2. Hypotheses (owner to confirm; the numbers become fixed in the prereg)

- **H1, first cut.** On a 9-scene film with per-pixel transitions, particles, blur, a ray-traced 3D scene, a cellular automaton and synthesized sound, movas's first cut costs at most Remotion's dollars and output tokens, at equal or better correctness. Last round's tie (89% of Remotion's tokens) came from a small film; a large program surface is where a multi-file React project grew in the cheap round.
- **H2, note chain.** On a chain of six notes, each in a fresh session, movas's median dollars per correct note are below 80% of Remotion's, and it is correct on at least as many notes.
- **H3, cascades.** On the notes that shift time for everything after them (C1, C5), movas's correct-run share is higher than Remotion's.
- **H4, verification.** On the note that only passes if the agent checks every frame (C4), movas is correct on more runs than Remotion.
- Against the hypotheses: movas below Remotion in correct notes on any note, or above 120% of its dollars over the chain.

All eight agent arms of the simple round run (owner, 2026-11-26): the arms that are weak at 3D are in on purpose, so the round shows what the hard film costs each tool, not only the three strongest.

## 3. The film: "Sand That Thinks", 90 s, 1080x1920, 30 fps, 2,700 frames, 120 BPM

The full pixel spec is `film-tricky.md`, written by a writer agent with full creative liberty (owner, 2026-11-26: "crazy impressive effects with complete disregard for the easiness of creating the film"). Theme: computers, from sand to a thinking machine. No product, no brand. Every effect is pinned by a formula, real values in float64, integer formulas bit for bit, so every arm draws the same pixels and a reference renderer can compute them.

| Scene | Frames | Content | Rendering discipline |
|---|---|---|---|
| S1 Sand | 0-255 | 2,000 glowing grains heat up and snap into a lattice | Particles in three depth-of-field layers, heat haze, bloom |
| S2 The die | 240-617 | A chip city seen in a low canyon flight | Ray-traced 3D: DDA grid walk, reflective floor, fog, light packets |
| S3 The switch | 600-855 | A transistor switches; 800 sparks burst | Seeded particle burst with drag and gravity, shock ring |
| S4 Logic | 840-1159 | A glass card on a spring wires a half adder to 1 + 1 = 10 | Backdrop blur, underdamped spring, binary rain |
| S5 The clock | 1140-1453 | A square wave folds into a Lissajous knot on a CRT | Phosphor persistence over 8 past frames, barrel distortion |
| S6 Rules | 1440-1755 | Rule 30 then Rule 110 through a zoom | Integer cellular automaton |
| S7 The dream | 1740-2051 | A six-fold kaleidoscope | Per-pixel domain-warped fbm |
| S8 The crash | 2040-2297 | Datamosh, channel split, bit rot; a riser peaks on a hard cut to black | Hash-seeded glitch, sample-placed riser, a beat of silence |
| S9 Sand that thinks | 2280-2699 | CRT power-on, memory boot, the title | Grains swirl around kinetic type |

Eight transitions (X1 noise dissolve, X2 iris, X3 tile flip, X4 zoom push with 8-sample motion blur, X5 chromatic slide, X6 mosaic dissolve, X7 band tear, X8 CRT power cycle), 12 to 20 frames each, each with a sound on its first frame. The score is synthesized by formula (A minor, sidechain duck as a gain formula, a beat-repeat stutter), plus asset sounds; the writer measured the mix at −22.8 LUFS and −4.3 dBTP. 24 parity frames sit in every scene, every transition and the hardest effects.

The ray-traced S2 and the per-pixel S7 are the hardest parts for an arm without a GPU path: Helios, fframes and Revideo wrote their own rasterisers last round. They stay in on purpose. Two rules keep that fair: an arm with no first cut that passes gets no chains and its row reads "no reference" with what failed and what it cost; and each arm's tokens and wall spent on S2 are counted from its transcript and reported apart.

Effects not in this film, on purpose: video footage, live data, and anything that needs a font beyond Inter.

## 4. The note chain (six notes, a fresh session per note)

Each note runs in a fresh agent session (owner, 2026-11-26), on the film as the last note left it: the chain carries the film, not the model's context, so each note's cost is the tool's alone. Each note is scored on its own when the agent reports done, against the expected state of the film after that note. A failed note does not stop the chain; later notes are scored only inside their own windows, so one failure is not counted six times.

| Note | Kind | Wording (draft) | What it tests |
|---|---|---|---|
| C1 | Cascade | "Make the 3D city flight (S2) one bar longer. Everything after it moves with it, sound included." | 60 frames (96,000 samples) shift for S3 to S9, their transitions, every sound after, the riser and the bed's arrangement (one more bar). The film becomes 2,760 frames |
| C2 | Transition swap | "Change the cut from the sand to the city (X1) from a noise dissolve to an iris like X2. Keep its length." | Replacing one effect inside an overlap without touching either scene |
| C3 | Effect tweak inside an effect | "Halve the number of sparks in the transistor burst. The sparks that stay must stay exactly as they are." | A seeded PRNG with fewer draws: sparks 0 to 399 keep their draws |
| C4 | Verification | "In the logic scene, once the glass card has entered, it must stay inside the 64 px safe margin on every frame. Keep the spring feel." | The overshoot leaves the margin on 4 frames only (868 to 871 before C1). One still or a spot check misses it |
| C5 | Cascade on sound | "Make the glitch in the crash one beat longer before the cut to black. Everything after the cut moves with it, and the riser must still peak on the first sample of the cut." | The cut moves 15 frames; the riser start must move by the same 24,000 samples, off the frame grid (it starts 385 samples into a frame) |
| C6 | Global style | "Make every caption semibold and pure white." | One style change over every text row of the film: one stylesheet edit in HTML/CSS tools, a per-row edit elsewhere. Swapped in for an undo of C3 (owner, 2026-11-26) so one note plays to the HTML tools' model, and because an undo depends on version control that differs between arms |

The spec already places the riser peak on the cut, so the old C5 ("peak on the glitch cut, wherever it now is") would be a no-op after a correct C1; the new C5 moves the cut itself.

Caps per note: 15 min, 60,000 output tokens. The whole chain: 60 min.

## 5. Settings and size

- Arms: a ninth control arm with no tool (owner, 2026-11-26): the agent writes frames and a WAV with its own code and muxes with ffmpeg. It shows whether any tool helps at all. Each tool arm must use its tool for timing, structure and audio placement; an arm that only muxes frames from its own script is scored as the control.
- Tool arms: movas (install from the release that is current when the run starts), Remotion 4.0.545, HyperFrames 0.9.64, GiveMotion 0.1.6, fframes 1.4.0, Revideo 0.11.0, Helios 5.13.2, Framefields 3.0.2: the same pins as last round.
- First cut: Opus 5.5 at high effort, cap 120 min, n=3 per arm (24 runs), in two blocks of four arms per rep so eight agents never render at once. Last round's first cut was n=1; at n=1 a tie or a loss is a coin.
- Note chains: Sonnet 5.5 at low effort, n=3 per arm (24 chains, 144 notes). Low, as the simple round (owner, 2026-11-26: "minimize interference from outside the tool itself"). If low fails every arm on a note, that note shows nothing and is reported as such.
- Each chain starts from that arm's accepted reference, not from that rep's first cut, so a bad first cut does not poison its chain. Reference per arm: the best of its three first cuts that passes SSIM ≥ 0.95 against the spec's own frames. Hand fixes go on record as a cost.
- Conditions as the simple round: the bench Seatbelt profile on every Bash command, skills copied into each template, same prompt wrapper per block, runs of one block start together.
- movas counts `purity` in its wall, as the brief tells its agents to run it after program edits. The final master of each chain is one render per arm, one at a time, for render time.

## 6. Scoring (to be fixed in the prereg)

- The pixel spec gives a reference renderer: a Python program (numpy, no browser) that draws the parity frames from the formulas. Scorer checks per frame: SSIM against that program's frames on 24 parity frames, per-effect reads (particle count by blob count, safe-margin box per frame in S6, transition type by mask shape, audio onsets and the riser peak by envelope), and the base rules (frame count, format, loudness).
- A note is correct only if the scorer passes it and a frame of the changed span, read by the analyst, agrees.
- Tolerance (owner, 2026-11-26): the float64 reference defines the picture; native blur, text anti-aliasing and float32 GPU math pass when a frame meets a threshold calibrated on a float32, platform-blur render of the reference. Integer content (hashes, PRNG, automaton, strings) must match exactly.
- Figures as last round: each arm's share of Remotion's median, never "Nx". 80 to 120% is a tie. n=3 sees large gaps only.
- The README gets two tables, "Simple film" (phases 1 to 7) and "Tricky film" (this round), with the same columns, each with its own n, settings and date.

## 7. Cost and time (estimates; the prereg replaces them with a smoke run's figures)

- First cuts: last round's Opus-high first cut cost $2.13 (Remotion) to $2.44 (movas) for 60 s and 6 scenes. "Sand That Thinks" is 969 lines of formulas against the simple film's much shorter spec; assume $10 to $30 a cut, $240 to $720 for 24. The smoke run replaces this figure.
- Chains: a Sonnet-low note cost about $0.10 last round. Same effort, a much larger project: assume $0.20 to $1.00 a note, $30 to $150 for 144.
- Total agent spend: about $300 to $850. Wall: 15 to 30 h unattended at 4 parallel; more if CPU arms render slowly.
- Render time: a ray-traced city and per-pixel noise on 2,700 full-HD frames may take hours on the CPU arms (fframes, Helios, Revideo). Render time is counted apart from agent time, and a render that started before the cap is let finish; the agent's cap still applies to its own turns.
- Build before any run (main session and subagents, not agent runs): the pixel spec, the Python reference renderer, the scorer and its fixture tests, the chain driver (a fresh session per note, notes one at a time), and a smoke run per arm. Estimate: one and a half working days, with the per-arm scorer adapters. This is the largest cost of the round and most of its risk.

## 8. Known threats

- I write the spec, and I know movas. The spec must not lean on movas's model (beats, a score). Every timing in it is stated as frames and formulas, the way any tool can read it. A reviewer agent that has not seen movas reads the spec for bias before it freezes.
- The C1 and C5 cascades are where movas's design should win. If they are the only notes it wins, the chain shows a design advantage on cascades, not a general one; the results will say so.
- The safe-margin trap (C4) is planted in the spec. A tool whose checks catch it on their own (movas `report`, HyperFrames `check`) has an edge that is real but known in advance.
- One machine, one session, one film, one owner.

## 9. Decisions for the owner

1. Approve the hypotheses and the film outline, or change them.
2. Notes at Sonnet low (decided 2026-11-26).
3. Arms: all eight (decided 2026-11-26).
4. A fresh session per note (decided 2026-11-26).
