# Benchmarks

This page summarizes a benchmark study that compared movas with other video tools on agent work and render speed. The full record, its preregistrations, and the commands that check the frozen files are in [bench/](bench/README.md). An independent audit of movas 0.2.2 to 0.4.0 against this study is in [bench/audit-0.4.0.md](bench/audit-0.4.0.md). Its verdicts decide how each result below may be read.

## How to read the numbers

- **Shares.** A figure is movas's median as a share of the other arm's median, measured under the same conditions. Below 100% means movas cost less. The study never states results as multiples.
- **Tie band.** A share from 80% to 120% is a tie. With n=3 per cell, only large gaps show.
- **Scope.** All runs used one Mac (M3 Pro, 11 cores), one owner, and films and notes written for the study. No result is a claim about other machines, films or directors.
- **Load.** Agent runs ran 6 at a time. Wall times carry that contention. Tokens and dollars do not depend on load. Wall times are compared only when both arms ran in the same shuffled batch ("paired").
- **In-sample.** After the first round of each phase, movas was rebuilt from that round's failures and run again on the same films and notes, while most other arms stayed frozen at one round. Those reruns are in-sample: they show that the fixes work on the cases they were built from, not that movas generalizes (audit finding 3).
- **Sandbox.** Every arm ran inside the same Seatbelt profile: writes only in the run folder, loopback network only. Browser arms ran Chrome with `--no-sandbox` under it. No run measured Chrome with its own sandbox.

## Arms

movas; Remotion 4.0.545 (the control in every phase); HyperFrames 0.9.64; GiveMotion 0.1.6; fframes 1.4.0; Revideo 0.11.0; Helios 5.13.2; Framefields 3.0.2. Kinetograph 0.3.0 was a render-only arm in P4. P8 added a control arm with no video tool (Python, numpy, uharfbuzz and ffmpeg). Pins and reasons are in [bench/lean-study.md](bench/lean-study.md).

## Verdicts

| Phase | What it measures | Result in short | Audit verdict |
|---|---|---|---|
| P1 | First cut of a 60 s film, Opus high, n=1 per arm | movas 95% of Remotion's wall and 89% of its output tokens: a tie | Real (n=1, a tie) |
| P3 | Six small notes, Sonnet low, n=3 | Every arm 17 or 18 of 18 correct. movas 127% of Remotion's output tokens and 204% of its wall | Real at the original run. Rerun gains are in-sample |
| P4 | Render speed, no agent | Note and no-op renders: 4% to 8% of Remotion's time. Full render on 0.4.0 `--final`: a tie with fframes, 24% of Remotion's | Note and no-op: real. Full render: real at `--final`; the 0.4.0 iterate-mode figure is inflated |
| P5 | Six planted defects, each tool's own checks | movas caught 4 of 6, the most of any arm | The original 4/6 is real. The 0.3.1 rerun's 6/6 is inflated |
| P7 | P3's notes at three cheaper model settings | Ties on dollars and tokens. Wall 175% to 224% on the original run, ties on later paired reruns, including 0.4.1 | Real. The later ties are in-sample |
| P8 | A larger film: first cuts, then chains of six notes | Original: movas passed 1 of 3 first cuts, 14 of 18 chain notes. The plain-code control arm tied it | The original is real. The 0.3.x reruns are inflated, with one gamed element. The 0.4.1 rerun is in-sample, with the gamed element removed |

The audit found no code in `tool/`, `runtime/`, `programs/` or `checks/` that recognises a bench film, note, id, scene or frame. It did find bench-specific content in agent-facing docs (finding 4): the `nudge=385` example in `tool/syntax.md` is the P8 film's answer, and a spark-layer recipe in `tool/programs.md` matches a P8 check. Both are general features with a bench-shaped example. 0.4.1 removed both examples.

The 0.5.x reruns (P4, P5, P7, P8) are in [bench/rerun-0.5.md](bench/rerun-0.5.md). No audit has read them yet, and all of them are in-sample. 0.5.0 repeated finding 4's fault: its formula example was a P7 note's expected text. The affected runs are set aside there, and `bench/lean/answer_leak.py` now checks each frozen tool copy for card answers before a batch.

## P1: first cuts

Eight arms built a 60 s film (1,800 frames, 1080x1920, 30 fps) from an exact spec, Opus at high effort, one run each, all eight at once. Every arm delivered a correct-format master inside the cap.

| Arm | Wall | Output tokens |
|---|---|---|
| Remotion | 100% (479 s) | 100% (42,208) |
| movas | 95% | 89% |
| GiveMotion | 94% | 85% |
| HyperFrames | 141% | 122% |
| Framefields | 136% | 133% |
| Helios | 154% | 133% |
| fframes | 156% | 119% |
| Revideo | 182% | 140% |

- movas and GiveMotion tie Remotion. The spec pins every pixel, so a first cut tests transcription more than the tool.
- Source: [bench/lean-study.md](bench/lean-study.md), "Phase 1". movas build: v0.1.0.

## P3: small notes

Six notes (N1 to N6), Sonnet at low effort, n=3 per arm and note: 144 runs.

| Arm | Correct | Output tokens | Wall |
|---|---|---|---|
| Remotion | 18/18 | 100% | 100% |
| movas | 18/18 | 127% | 204% |
| GiveMotion | 18/18 | 105% | 176% |
| fframes | 18/18 | 126% | 171% |
| HyperFrames | 17/18 | 96% | 243% |
| Framefields | 17/18 | 103% | 298% |
| Helios | 17/18 | 101% | 257% |
| Revideo | 17/18 | 102% | 338% |

- Correctness does not separate the tools: 140 of 144 runs were correct.
- movas lost on cost. Four movas runs hit a harness port clash; without them, movas was at 118% of the tokens and 162% of the wall. Cost follows how often an agent checks its work, and movas agents always check.
- A movas-only rerun on 0.3.2 gave 18 of 18 at 108% of the tokens and 118% of the wall: ties. It is in-sample.
- Source: [bench/lean-study.md](bench/lean-study.md), "Phase 3"; [bench/cheap-notes-run.md](bench/cheap-notes-run.md), 0.3.2. movas build: v0.1.0.

## P4: render speed

One render at a time, n=3, arm order rotated, each arm in its own sandbox profile, cold render caches. Build caches (Remotion's bundle, fframes' `target/`) stayed warm.

**Original run (v0.1.0)**, share of Remotion's median:

| Arm | Full render | No-op | N1 (text) | N3 (shift) |
|---|---|---|---|---|
| movas | 46% | 5% | 8% | 8% |
| fframes | 27% | 35% | 104% | 68% |
| GiveMotion | 127% | 31% | 161% | 165% |

HyperFrames, Revideo, Framefields and Helios took 140% to 328% of Remotion's time on every render. Kinetograph, rendering Remotion's source without a browser, took 43% of Remotion's full-render time. movas is the only arm whose note renders cost a small share of its full render: its chunk cache redraws only the chunks that changed. That result holds on every later build.

**Later reruns against fframes and Remotion** (movas only changed; paired):

| movas build | Full render, share of fframes | Full render, share of Remotion | No-op, share of fframes | No-op, share of Remotion |
|---|---|---|---|---|
| 0.3.8 | 137% | 38% | 12% | 5% |
| 0.3.9 | 137% | 34% | 15% | 5% |
| 0.4.0 `--final` | 98% (tie) | 24% | 13% | 4% |

- **The 0.4.0 result.** Bench renders of movas use `--final` (x264 `veryfast` crf 13, H.264 High) from 0.4.0 on, so that movas's shipping encode is timed against the other arms' shipping encodes ([bench/render-final.md](bench/render-final.md)). An earlier 0.4.0 run timed movas's iterate default (x264 `ultrafast` crf 10, Constrained Baseline) at 75% of fframes' time. That output's video bitrate was 522% of fframes'. It is kept as iterate mode only, not as the comparison (audit findings 1 and 2).
- **What changed in 0.4.0.** A release headless shell in place of a debug build, TCP encoder input, delta frames and a module cache. Details: [performance.md](performance.md).
- **Variation.** Shares moved about ±10 points between sessions. A sandboxed candidate at the `--final` setting measured 89% of fframes' time in an earlier session.
- **Quality.** At its defaults up to 0.3.9, movas's output had the highest SSIM and PSNR of the three arms ([bench/p4-matched-quality-results.md](bench/p4-matched-quality-results.md)).
- **What fframes' lead was.** fframes renders without a browser. movas keeps the browser on purpose: agents already know Canvas 2D, three.js and HTML.
- Source: [bench/lean-study.md](bench/lean-study.md), "Phase 4" and the P4 rerun sections.

## P5: planted defects

One agent per arm planted six defects into copies of its arm's reference cut and ran every check the tool documents. A defect counts as caught when a check names it and does not print the same thing on the clean film.

| Arm | Caught |
|---|---|
| movas | 4/6 |
| fframes | 2/6 |
| HyperFrames | 2/5 |
| GiveMotion | 1/5 |
| Remotion, Revideo, Helios | 0/6 |
| Framefields | 0/5 |

- The denominator is 5 where the tool clamped the planted loud sound, so that defect never reached the output.
- No arm caught a sound 4 frames late or 10 black frames. Only movas caught a one-frame 20 px snap.
- On the clean film, movas printed the most noise: 84 known defects, 23 warnings and one false sync warning. Its `purity` check failed on every film from a bug, fixed later.
- A movas-only rerun on 0.3.1 caught 6 of 6. Its two new catches came from checks built from these plants, and it ran Opus where the original ran Sonnet. It is in-sample.
- Source: [bench/lean-study.md](bench/lean-study.md), "Phase 5". movas build: v0.1.0.

## P7: cheap notes

P3's six notes for movas and Remotion at Sonnet low, Haiku medium and Haiku low, the same model and effort on both arms, n=3: 108 runs in one shuffled batch, 6 at a time. Preregistered in [bench/cheap-notes-prereg.md](bench/cheap-notes-prereg.md).

**Original run (5c2d641, after the P3 fixes):**

| Setting | Correct (Remotion / movas) | Dollars | Output tokens | Wall |
|---|---|---|---|---|
| Sonnet low | 18/18 / 18/18 | 120% | 118% (tie) | 224% |
| Haiku medium | 18/18 / 17/18 | 93% (tie) | 108% (tie) | 187% |
| Haiku low | 16/18 / 17/18 | 107% (tie) | 121% | 175% |

- Neither preregistered hypothesis was supported: movas did not cost under 80% of Remotion at Haiku low, and its cheapest 18-of-18 setting (Sonnet low) cost 859% of Remotion's cheapest (Haiku medium).
- movas's extra wall time was mostly its `purity` check and `do`. Remotion's agents rarely rendered.
- Every N6 failure on both arms is one ambiguity in the note: the agent moves an axis label that the note's end state keeps in place.

**Paired reruns (in-sample).** movas was rerun on 0.3.3 to 0.3.8, each round with a fresh paired Remotion batch. From 0.3.6 on, every share was a tie or a movas lead, except one: wall at Sonnet low on 0.3.7, 123%. On 0.3.8 it was correct on 52 of 54 runs against Remotion's 48 of 54. Every movas failure in these rounds is on N6. The full table is in [bench/cheap-notes-run.md](bench/cheap-notes-run.md).

**0.4.1 paired rerun (in-sample).** 108 runs, same design. A first attempt was void (a setup error in the movas template), and none of its numbers count.

| Setting | Correct (Remotion / movas) | Dollars | Output tokens | Wall |
|---|---|---|---|---|
| Sonnet low | 18/18 / 16/18 | 100% (tie) | 82% (tie) | 110% (tie) |
| Haiku medium | 16/18 / 15/18 | 80% (lead) | 96% (tie) | 92% (tie) |
| Haiku low | 17/18 / 17/18 | 80% (lead) | 90% (tie) | 94% (tie) |

Every share is a tie or a movas lead. Five of movas's six failures are the N6 ambiguity. The sixth is an N5 run at Sonnet low that placed its new label's tick 247 ms early. Its agent reported DONE. 47 of the 108 runs were scored with a concurrent copy of the scorer, which gave byte-identical results on every check ([bench/cheap-notes-run.md](bench/cheap-notes-run.md)).

## P8: the tricky film

A larger film built to play to movas's design: 9 scenes, 2,700 frames, per-pixel effects, a 3D city, timing cascades and sample-placed sound. Masters were scored against a float64 reference renderer. Preregistered in [bench/tricky-prereg.md](bench/tricky-prereg.md); the run record with every amendment is [bench/tricky-run.md](bench/tricky-run.md).

**First cuts** (Opus high, n=3 per arm, 27 runs). Shares of Remotion's median:

| Arm | Passing | Dollars | Output tokens |
|---|---|---|---|
| fframes | 3/3 | 130% | 108% (tie) |
| control (no video tool) | 2/3 | 109% (tie) | 109% (tie) |
| HyperFrames | 1/3 | 103% (tie) | 95% (tie) |
| movas | 1/3 | 125% | 114% (tie) |
| Revideo | 1/3 | 131% | 117% (tie) |
| Remotion | 0/3 | 100% | 100% |
| GiveMotion | 0/3 | 109% (tie) | 100% (tie) |
| Helios | 0/3 | 136% | 109% (tie) |
| Framefields | 0/3 | 146% | 112% (tie) |

**Chains** (Sonnet low, a fresh session per note, 3 chains of six notes per arm with a passing cut):

| Arm | Correct notes | Median $ per correct note |
|---|---|---|
| Revideo | 15/18 | $0.26 |
| fframes | 14/18 | $0.29 |
| movas | 14/18 | $0.29 |
| control | 13/18 | $0.34 |
| HyperFrames | 13/18 | $0.34 |

- **Against plain code.** On every primary measure the control arm was within the tie band of movas or better. On this film, by these measures, movas added nothing over plain code.
- **Hypotheses.** H1 was not supported. H2 to H4 compare movas's chains with Remotion's and could not be tested, because Remotion had no passing cut.
- **C6.** Every arm failed the sixth note on every chain, from a flaw in its wording that all arms share. A post hoc secondary score is in the run record.
- **Wall time.** Chains ran at a load average of up to 205 on 11 cores, so wall and render times are not compared.

**movas reruns (inflated).** movas was rerun on 0.3.0 to 0.3.8 on the same film and notes, while every other arm kept its single round. From 0.3.2 on, movas passed 3 of 3 first cuts in every round and 13 to 15 of 15 chain notes on C1 to C5. These are in-sample, and one element is gamed: the agent docs carry the film's `nudge=385` and spark recipe (audit finding 4). From 0.3.6 on, the chains start from a new reference cut, because the original one was lost, so they are not from the same starting film.

**0.4.1 rerun (in-sample, not gamed).** 0.4.1 removed the bench values from the agent docs, so this is the first rerun without the gamed element. It is still in-sample. A first attempt hit the account usage limit and is void.
- First cuts: 3 of 3 passed, at a median $4.60, 106% of phase 8's Remotion median (a tie).
- Chains: 14 of 15 notes on C1 to C5. C6 failed the primary score on all 3 chains and passed the secondary score on 1 of 3. The median note cost $0.20.
- Wall times are unpaired and are not compared.

## A held-out film

A new film and note set was written after these rounds, from a subject only, to test movas outside the cases it was tuned on. The session that maintains movas has not read its scoring sections. It has not been run. Its results will be added here when it is.

## Limits

- One Mac, one owner, a few films, n=3 per cell (P1 n=1). Only large gaps are visible.
- Most movas gains after each phase's first round are in-sample. Only the original round of each phase compares frozen builds of every arm.
- Quality is scored by scripts and frame reads. No person reviewed motion or sound across arms in these phases.
- Agents' own reports are not proof. In P7 and P8, tool arms reported DONE on runs that failed.
- Prices are list prices on the run dates.
