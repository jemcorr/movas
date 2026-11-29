# Diagnosis: where movas does not rank first (2026-11-27)

Sources: `lean-study.md` phases 1 to 8, `results/` (phase3, phase4, phase5, phase7, phase8 tables), `tricky-run.md`, the phase 8 movas first-cut RETROs (`bench/lean-runs/tricky/A-movas-{1,2,3}/work/RETRO.md` and `score.txt`), `plan-fixes.md`, `plan-improvements.md`, `git log`, `tool/`, `runtime/`. Read only. "Share of leader" is movas's value as a share of the leader's value. Tie rule (prereg): 80 to 120% of the comparison is a tie. Phase 1 is n=1; every other agent cell is n=3.

Tool versions: phases 1 to 5 ran 5fddad0 (v0.1.0); phase 7 ran 5c2d641 (fix batch, before the hash-only `purity` 1e25868); phase 8 ran v0.2.2 (8d3fce2). No phase was re-run after the fixes it motivated, except that phase 8 ran on the later build.

## 1. Standings

| Phase / measure | Arms | movas | Rank | Leader | movas share of leader | Noise verdict |
|---|---|---|---|---|---|---|
| P1 first cut: pass (T2/T3/T5) | 8 | pass | 1 (tie, all 8) | all | 100% | n/a |
| P1 wall | 8 | 95% of Remotion | 2 | GiveMotion 94% | 101% | tie, n=1 |
| P1 output tokens | 8 | 89% | 2 | GiveMotion 85% | 105% | tie, n=1 |
| P1 peak context | 8 | 121k | 2 | GiveMotion 119k | 102% | tie, n=1 |
| P1 T1 OCR reads | 8 | 123/129 | 2 to 7 | GiveMotion 129/129 | 95% | OCR misreads, excluded before P3 |
| P1 SSIM vs Remotion cut | 7 (Remotion is the reference) | 0.9957 | 5 | HyperFrames, Revideo 0.9965 | 99.9% | all pass the 0.95 gate; not a ranked measure |
| P3 notes correct | 8 | 18/18 | 1 (tie with Remotion, GiveMotion, fframes) | | 100% | |
| P3 output tokens | 8 | 127% (118% without port clashes) | 8 | HyperFrames 96% | 132% (123%) | loss; GiveMotion..Revideo all tie Remotion |
| P3 wall | 8 | 204% (162%) | 4 | Remotion 100% | 204% | loss |
| P3 peak context | 8 | 92% | 1 | movas | | tie with all others by rule |
| P4 full redraw | 8 + Kinetograph | 12.5 s | 2 (3 with Kinetograph) | fframes 7.3 s | 171% | loss (Kinetograph-Remotion 11.7 s: 107%, tie) |
| P4 no-op / N1 / N3 render | 8 + K | 1.0 / 1.6 / 1.7 s | 1 | movas | | win, large |
| P5 planted defects caught | 8 | 4/6 | 1 | movas | | win; d2, d5 missed by every arm |
| P5 false flags on the clean film | 8 | 84 known + 23 `min.text` + 1 false `craft.sync` | last | fframes, Remotion, Helios: 0 | n/a | loss |
| P7 Sonnet low: correct / $ / out / wall | 2 | 18/18 / 120% / 118% / 224% | 1 / 2 / 2 / 2 | Remotion | 120 / 118 / 224% | tie / edge loss / tie / loss |
| P7 Haiku medium: correct / $ / out / wall | 2 | 17/18 / 93% / 108% / 187% | 2 / 1 / 2 / 2 | Remotion | 94 / - / 108 / 187% | tie (1 run) / tie / tie / loss |
| P7 Haiku low: correct / $ / out / wall | 2 | 17/18 / 107% / 121% / 175% | 1 / 2 / 2 / 2 | Remotion | - / 107 / 121 / 175% | tie / tie / edge loss / loss |
| P7 model time / tool time / tool calls | 2 | 120 to 140% / 204 to 299% / 123 to 150% | 2 | Remotion | same | model time ties at Haiku medium only |
| P7 peak context | 2 | 87 to 90% | 1 | movas | | tie by rule |
| P7 design B: cheapest 18/18 setting, $ | 2 | Sonnet low vs Remotion's Haiku medium | 2 | Remotion | 859% | loss, large |
| P8 first cut passing | 9 | 1/3 | 3 to 5 (tie with HyperFrames, Revideo) | fframes 3/3 | 33% | loss in count; n=3 |
| P8 first cut $ | 9 | $5.42 (125%) | 6 | Remotion $4.35 | 125% | loss |
| P8 first cut output tokens | 9 | 101k (114%) | 7 | HyperFrames 83k | 122% | edge loss vs HyperFrames; tie vs Remotion |
| P8 first cut wall | 9 | 24.4 min | 2 | HyperFrames 20.4 min | 120% | tie (edge); ran under block contention |
| P8 first cut report true | 9 | 1/3 | 5 to 7 | fframes 3/3 | 33% | loss in count |
| P8 first cut peak context | 9 | 219k | 6 | Remotion 205k / control 205k | 107% | tie |
| P8 chains correct notes | 5 | 14/18 | 2 (tie with fframes) | Revideo 15/18 | 93% | tie |
| P8 chains $ per note | 5 | $0.19 | 2 (tie with control) | Revideo $0.18 | 106% | tie |
| P8 chains $ per correct note | 5 | $0.29 | 2 (tie with fframes) | Revideo $0.26 | 112% | tie |
| P8 chains wall | 5 | 3.1 min | 3 | HyperFrames 1.5 min | 207% | not comparable: load average up to 205 |
| P8 chains render | 5 | 2.1 min | 1 | movas | | not comparable (load), but large |
| P8 chains report true | 5 | 14/18 | 2 | Revideo 15/18 | 93% | tie |
| P8 chains peak context | 5 | 53k | 1 | movas | | tie (control 54k) |
| P8 C6 secondary (post hoc) | 5 | 3/3 | 1 (tie with Revideo, HyperFrames) | | | |

## 2. Causes of each loss, as recorded

**P3 output tokens and wall (tool, mostly fixed since).** "`purity` accounts for the whole wall gap (204% of Remotion) and model time does not" (`plan-improvements.md`). The 9 `purity` calls stopped on the 1770/1800 count bug. Token excess came from tool friction per card: N2 "3/3 ran `do s1.g1 ...` first. It wrote all three groups into `s1.g1`" (159%); N3 "picture: 0 of 1800 frames change" then a hand search (155%); N4 a glued id with an error at the program, not the score line (144%). The port clash in 4 runs is a harness fault ("every movas copy pins `MOVAS_PORT=4871`"). All named tool causes have commits (section 4). Not re-measured.

**P4 full redraw (tool architecture, ruled out).** "fframes has the fastest full redraw (7.3 s, browserless Skia/Metal)"; "Not stolen: ... the standing ruling on keeping the browser rules out." After the fix batch, outside the sandbox: 8.2 s median, "The rest is the page: ... 4.7 s on pixel readback and 1.2 s on drawing". Not paired with fframes ("The phase 4 rerun gives the paired figure against fframes" — no rerun is on file). Readback is the only lever left inside the ruling.

**P5 false flags (tool, fixed since, not re-measured).** "movas `report` keeps 84 known defects (83 `text.unregistered` on the S6 counter, 1 `motion.step` in S5) and 23 `min.text` warnings ... `film` warns `craft.sync` (lag 8 frames)". Fixes: 7f9d170 (counter), b57c017 (per-clip sync). The `motion.step` is "a true detection" (`plan-fixes.md`). The 23 `min.text` warnings are the film's own rule, not a tool fault.

**P7 wall, tool time, tool calls (tool).** "Where movas spends more: `./movas purity`. ... about 50 s a call, and it ran in 12 of 18 movas runs at Sonnet low". Without purity: 30 vs 27 s, 55 vs 45 s, 41 vs 32 s (111%, 122%, 128%). "The rest of movas's extra time is `do`, at a median of 6 to 9 s over 2 calls." Phase 7 ran before the hash-only purity (1e25868: 52.6 to 56.6 s became 28.7 to 29.8 s on the benchmark film). The brief still requires purity after every program edit (`tool/brief_short.md:15`, `tool/do.ts:1238`, `1334`).

**P7 dollars at Sonnet low and output tokens at Haiku low (tool, small).** "movas agents also make more tool calls (123 to 150% of Remotion's), so they read more from cache ... That accounts for most of the dollar gap at Sonnet low." Both are within 1 to 2 points of the tie line.

**P7 correctness at Haiku medium and design B (agent model).** The movas miss is N6: it "moved the "BDC" axis label to the new curve end", the same error Remotion made at Haiku low. Design B is 859% because movas's only 18/18 setting was Sonnet low; at n=3 one run separates 17/18 from 18/18, so this is noise on the gate, not a measured gap. Caveat on record: "These cards are in-sample".

**P8 first cut passing (benchmark design plus agent code; tool lever possible).** Reps 1 and 2 failed only `strings` on `s4.eq` (0.439 against 0.509, frames 960, 1010, 1100). Cause on record: "Chromium shapes word by word and draws `plus` and `equal`, about 8 px lower" than the reference's whole-line `calt` shaping. Amendment 1 pinned `plus.case` and `equal.case` in the spec; the movas agents still drew the plain glyphs in their own Canvas 2D code; rep 3 passed. Why rep 3 got the glyphs is not recorded. Remotion failed `strings` on 3 of 3 (which rows was not checked here). A tool text primitive that shapes a whole line with named OpenType features would remove this class (hypothesis).

**P8 first cut cost (tool, open).** The RETROs name the turns: "A documented `gl` program contract (signature, target FBO, orientation, required extensions). It would have saved about 5 probe renders" (rep 3; reps 1 and 2 say the same). "`./movas check` accepted `music bed file=audio/mix.wav`, but the render failed 5 minutes later" (rep 1; rep 3 hit it too). "The render cache ignored edits in imported modules ("framesDrawn": 0)" (rep 3): a cache-correctness report, not verified here; `runtime/render.ts:188-193` hashes only GL program folders that a frame names, so code imported from `scenes/` or drawn through an `image` bake may not reach the key. All 3 agents synthesised the mix in Python ("Sample-accurate `sfx` offsets. They would have let movas place the riser"). All 3 copied `.work/out/master.mp4` by hand.

**P8 first cut report true (agent).** The two failing cuts reported DONE; the failing check was a glyph shape nobody's check reads.

**P8 chains (benchmark design; ties).** C6 fails on every arm: "a flaw in the note's wording shared by every arm". movas's only other miss is C2 `iris` on movas-2 (frames 246 and 247, error -11.5 against a 9.125 limit); the cause is not recorded beyond "the C2 iris away from f248". Revideo's lead is one note. The control arm ties movas on every primary measure: "On this film, by these measures, the tool adds nothing over plain code."

## 3. Losses that are ties or noise

- Every phase 1 figure (n=1). Every P8 chains figure except render time. P7 dollars at Haiku, output tokens at Sonnet low and Haiku medium, model time at Haiku medium, and peak context everywhere.
- Edge cases at the line: P7 Sonnet low dollars 120%, P7 Haiku low output 121%, P8 output tokens against HyperFrames 122%, P8 wall against HyperFrames 120%.
- Count measures at n=3 (P7 17/18 vs 18/18, P8 chains 14 vs 15): one run decides them.
- Real losses at this n: P3 and P7 wall (175 to 224%), P3 output tokens against HyperFrames (132%), P4 full redraw (171% of fframes), P5 clean-film noise, P7 design B, P8 first cut passing (1/3 vs 3/3) and dollars (125%).

## 4. Plan items: done or open

| Item | Status | Evidence |
|---|---|---|
| fixes 1 purity duplicate chunks | done | e11777d |
| fixes 2 port clash | done (fallback to a free port) | 6d0dce8 |
| fixes 3 / improvements 2 per-sound onset, sound rows by frame | done | b57c017, 00483eb |
| fixes 4 doctor relative paths | done | 7a95f0d |
| fixes 5 counter fan-out | done | 7f9d170 |
| fixes 6 / improvements 1 retime that does not move | done | 5bf15e5 |
| improvements 3 group markup, 4 score-line errors | done | 409fc8e, 9f21cb3 |
| improvements 5 purity for notes | done in another form (hash-only fresh pages, random order); still about one full render a call and still required per program edit | 1e25868 |
| improvements 6 blank spans, 7 clipping as defect, 8 text vs container, 10 program-drawn words | done | a802b12, d9886cd, 210e013, 5c2d641 |
| improvements 9 `do` fixed cost (one renderer per `do`, or still beside scan: 0.5 to 1.2 s a call) | open: profiled only; no commit builds it | `plan-improvements.md` item 9; `do.ts:1209` parallelises only frame and preview |
| Re-run P3, P5, P7 on the fixed build | open | no record in `docs/bench` |
| Chrome unsafe ports hang instead of refusing (cheap-notes A3) | open | no unsafe-port list in `tool/` or `runtime/` |
| Fast named failure when Chrome cannot start (round 1, finding 2) | open: render waits 600 s then prints "page did not answer" | `runtime/render.ts:226` |
| P8 RETROs: `gl` contract docs, media paths at `check`, cache key over imported modules, sample-accurate sfx, `render --out` | open; not in either plan | RETROs above |
