# Phase 7 run record (cheap notes)

Pre-registration: `cheap-notes-prereg.md`, frozen 2026-11-24 (sha256 `29cac16acc204fc87dc5ff3634b837fd729d1fc0d05da4b5f8815270a1d72034`, checked again before the runs: OK).

## Run record

### movas under test

Branch `bench`, 13 commits `e11777d..5c2d641` on top of `98b7f3d` (reviewed by the coordinating session; test-rules 96 of 97, `craft.flow` fails on `98b7f3d` too; leak clean):

- `e11777d` key pixhash by frame so purity survives duplicate chunks (plan-fixes 1)
- `6d0dce8` fall back to a free port when the render port is taken (plan-fixes 2)
- `b57c017` measure each event sound by its own clip in film (plan-fixes 3)
- `7a95f0d` store film paths in the doctor lock relative to the film (plan-fixes 4)
- `7f9d170` collapse a count-up under one id into one numeric defect (plan-fixes 5)
- `5bf15e5` refuse a retime whose drawn text does not move (plan-improvements 1)
- `00483eb` diff sound rows by frame and warn on sounds off their cue (plan-improvements 2)
- `409fc8e` refuse group markup on lines that have no word groups (plan-improvements 3)
- `9f21cb3` point glued score ids at their line and retry only transient plan failures (plan-improvements 4)
- `a802b12` flag blank spans and text gaps in plan and film (plan-improvements 6)
- `d9886cd` report mix clipping as a defect (plan-improvements 7)
- `210e013` flag text that overflows its container (plan-improvements 8)
- `5c2d641` confirm program-drawn words across line breaks and two-part ids (plan-improvements 10)

plan-improvements 5 and 9 were profiled only, not built (owner's ruling). By design, `do` now refuses (NOT DONE) a retime whose drawn text does not move; on this reference, that refuses `at=` retimes of program-drawn labels. This is behaviour under test, not a harness fault.

### Install refresh (2026-11-24 22:08)

- `bench/tools/movas` moved to `bench/tools/movas.p3`. `git archive 5c2d641` was extracted into a new `bench/tools/movas`, and `docs/` and `bench/` were removed from it. `vendor/`, `deno-dir/`, `setup-home/` and `chrome-no-sandbox` were cloned in from `movas.p3`.
- `VERSION` 0.1.0. sha256 over the sorted per-file hashes: `tool/` `4c0270588fc5aaaf4e7d1a81019df5ceeb4ed4fefe23694dce8af85b25606c97`, `runtime/` `1d47b7b46bdf7d356a9ac04b2ad95d7baafc5815c697bb69ac39cb2579a1b7f7`, `programs/` `544b64d4d26e18c459d3a66bd5add21dc1dcaa2b9c2456d167e18ad57db9a7af`.

### Reference checks

- movas: `templates/movas/ref` was re-rendered with the new install. 59 of 60 chunks were redrawn; one chunk was a duplicate of another. The video's framemd5 equals the phase 3 master's, and SSIM is 1.000. The phase 3 master is `out/master.mp4`, sha256 `61eabf56…8b94`, unchanged. The picture is unchanged, so the T1 calibration stands.
- Template prepared in this order: `./movas render`, `./movas save "baseline"`, `./movas report` (0 new defects, 2 known: the numeric counter and the S5 motion step), `./movas doctor --freeze` (OK, 10 items), plain `./movas do`. The template as it was in phase 3 is kept as `templates/movas/ref.p3`.
- Remotion: `templates/remotion/ref/out/master.mp4` has sha256 `8b739777…c9f`, mtime 11:13, which is before phase 3. Unchanged.

### Smoke

- Haiku: `claude -p --model claude-haiku-5-5` at `--effort medium` and at `--effort low`. Both succeeded, `modelUsage` names `claude-haiku-5-5`, and `per_turn_effort_active` is true.
- movas N1 at haiku-low through `lean/run.sh` and `lean/rerender.sh`, first try. Outside a sibling run, the read-deny holds: reads of `lean-runs/N1-movas-1/prompt.txt` and `lean-runs/phase3.log` were denied, and the run's own folder was readable. Telemetry filled every field. Two faults showed, and both led to amendments A1 and A2. The run was moved to the Trash.
- movas N1 at haiku-low, second try, after A1 and A2. The agent's `do` and the re-render used port 5990. The agent reported DONE with FAULTS none. Telemetry filled every field: $0.009, 3,830 output tokens, 29 s wall. The run was moved to the Trash; it was not scored.

### Runs

- The batch ran 108 runs on 2026-11-25 from 22:14:42 to 22:47:44, 6 at a time.
- Two runs were re-done: haiku-low N2-movas-2 and N6-movas-2. They first ran on ports 5060 and 5061 and were voided (A3). The voided copies are kept in `lean-runs/cheap/void/`. The re-runs used ports 5200 and 5201.
- Scoring: `lean/cheap.sh score`, which writes `lean-runs/cheap/score.log`. All 108 runs rendered and scored.
- Eye check: one sheet per setting and card (`sheets_cheap.py`), covering all 108 runs. It agrees with the scorer on every run, so there is no `eye.json`. Two tiles raised a doubt: sonnet-low N5-movas-3 (the plate sits low) and haiku-medium N6-movas-2 (BDC left). The scorer passes the first. The second moved the BDC label, as did haiku-low N6-movas-3 and N6-remotion-3. All three fail on the card's lock on labels.
- Fault calls: hand-checked, and the automatic count is void (see lean-study phase 7). The `port` signature key matches "reports". Generic words such as "rules" and "allowed" match reads of FILM.md. No transcript has `AddrInUse`.

## Amendments

Written before any scored run.

- A1 (2026-11-24). Section 3 says the environment's `MOVAS_PORT` wins over `.movasrc`. That is false: the movas launcher sources the film's `.movasrc` after the environment and keeps only the machine paths (`MOVAS_PUBLIC`, `MOVAS_SHELL`, `MOVAS_THREE`, `MOVAS_CHECKS`). In the first smoke run, the agent and the re-render used 4871. The same is true of phase 3: `lean-study.md` says "environment wins over `.movasrc`", which is also wrong. Change: when `MOVAS_PORT` is set, `lean/run.sh` writes it into the run copy's `.movasrc`. The agent can see this one value in `.movasrc`. The per-run port as designed is unchanged.
- A2 (2026-11-24). Section 2.3.2 named plain `./movas do` and `doctor --freeze`. Two more steps were needed. First, `./movas save "baseline"`: only `save` records known issues for a version, and without it `report` keeps the 84 old-format keys. Second, plain `do` must run in the template itself, after `save`. In the first smoke run, the agent's first `do` printed "1 new defects, 83 gone". It compared against a "before" state that still held the old per-number counter keys. The agent then spent 10 calls on that fault and reported NOT DONE. A plain `do` in the template clears it: on a fresh clone after it, the N1 edit prints 0 new defects. Applied as listed under "Reference checks".
- A3 (2026-11-24, after the batch and before scoring). The job ports, 5000 + job index, included 5060 and 5061. Chrome refuses both as unsafe ports (SIP), so the page never loaded. haiku-low N2-movas-2 (port 5060) and N6-movas-2 (port 5061) got "page did not answer" in every `do` and render, and in the re-render. Both reported NOT DONE. Reproduced outside the sandbox on the untouched N2 film: the render hangs on port 5060 and passes on the template's port. No other movas job got a port on Chrome's list. Change: both runs are moved to `lean-runs/cheap/void/` and re-run on ports 5200 and 5201, 2 at a time, after the batch. Their wall time ran under less contention than the batch's 6 at a time; this is noted with the results. The void runs are kept and not scored. This is a harness fault. movas could refuse a port on Chrome's unsafe list instead of hanging; that is a finding for the tool, outside this test.

## movas 0.3.1 re-run of phases 3 and 7 (2026-11-27)

movas arm only; Remotion and the other phase-3 arms keep their recorded results. Same `lean/run.sh`, prompts, cards,
caps, `lean/rerender.sh` and scorer (`engine/score.py`, reference `templates/movas/ref/out/master.mp4`). Template
`templates/movas/ref-031`: `templates/movas/ref` with MOVAS_HOME, MOVAS_SHELL, MOVAS_THREE and MOVAS_CHECKS at
`tools/movas-0.3.1`, prepared in phase 7's order (`render`, `save "baseline"`, `report`: 0 new, 2 known; `doctor
--freeze`: 8 items; plain `do`: DONE, checks clean). Its render is bit-identical to the reference master (PSNR inf,
SSIM 1.000000 on all 1,800 frames). Phase 3: N1..N6 x 3 reps at each card's model and effort, `lean-runs/p3-v031`.
Phase 7: N1..N6 x 3 reps x {sonnet-low, haiku-medium, haiku-low}, `lean-runs/cheap-v031/<setting>`. 72 runs, 6 at a
time, shuffled per rep with seed 310 + rep. Driver `lean/rerun031.sh`. The tricky 0.3.0 chains and the tricky 0.3.1
re-run ran on the machine at the same time, so wall times are unpaired.

### P3/P7 0.3.1 results, and a 0.3.2 re-run for wall time (2026-11-27 22:50)

- 0.3.1 results (`bench/lean/table_v031.py`, judged as `table3.py` and `table_cheap.py`): P3 17 of 18 (N5-movas-1 fails `text@490` and `tick`); P7 sonnet-low 18 of 18, haiku-medium 17 of 18 (N6-movas-2, T1 `s5.bdc`), haiku-low 18 of 18. Dollars and output tokens tie Remotion's at every setting except haiku-low output tokens (134%).
- The 0.3.1 wall times are not usable: these runs shared the Mac with three Opus tricky first cuts and their 2,700-frame GL renders (load average up to about 25). Their median `do` time per run was 42 s against 15 s in P7. Measured on the idle Mac afterwards, a warm verb `do` on the reference film takes 2.1 s on 0.3.1 and 0.3.2 and 2.5 s on the P7 build (3 paired rounds), so the gap was load, not the tool.
- Re-run on movas 0.3.2 for all of P3 and P7 (`bench/lean/rerun032.sh`, template `templates/movas/ref-032`, runs in `lean-runs/p3-v032` and `lean-runs/cheap-v032`), 6 at a time with nothing else running, as P7 ran. `ref-032` is `ref-031` with the tool paths at 0.3.2, its lock re-frozen, rendered and checked: its render equals `ref/out/master.mp4` frame for frame (framemd5) and sample for sample in the decoded audio (the container bytes differ in metadata only). The same holds for `ref-031`; the earlier note that it is "bit-identical" meant decoded content.

### P3/P7 0.3.2 results (2026-11-27, idle Mac, 6 at a time)

`bench/lean/table_v031.py v032`. P3: 18 of 18, dollars 108%, output tokens 108%, wall 118% of Remotion's phase-3 medians (all ties; phase-3 movas was 18 of 18 at 126%, 127% and 204%). P7, share of Remotion at the same setting:

| Setting | Correct | Dollars | Output tokens | Wall | P7 movas (5c2d641) |
|---|---|---|---|---|---|
| sonnet-low | 17/18 | 118% (tie) | 122% | 194% | 18/18, 120%, 118%, 224% |
| haiku-medium | 16/18 | 107% (tie) | 123% | 162% | 17/18, 93%, 108%, 187% |
| haiku-low | 16/18 | 118% (tie) | 122% | 185% | 17/18, 107%, 121%, 175% |

- Every N6 failure (haiku-medium 2, haiku-low 2; one in the original P7 too) is one move: the agent changes the compression ratio and also moves the `BDC` label from x 886 to 739, where the P-V plot's volume axis (`sx(V) = 150 + 73.636 V`) puts V = 8. FILM.md keeps the label at C886, and at 739 the label sits on the BDC line, so OCR reads it as ` | oo | `. The agents follow the plot's physics; the note's end state does not. This is a property of the note, not of the tool, and the scoring is unchanged.
- The N5 failure (sonnet-low 1; P3 0.3.1 had the same) places the new label at `@start+330f` (frame 510) where "two beats after the Spark plug label" is frame 480 (`@l_spark+2b`, 15 frames a beat at 120 bpm). After this round, `do` prints each added event's distance from the one before it in beats (CHANGELOG, Unreleased).
- Wall is still 162 to 194% of Remotion's on P7. Remotion's note runs do not render (edit and type-check, median 27 s at sonnet-low); movas runs `do`, which renders a check frame and may run `purity`.

### P7 paired re-run on movas 0.3.3 (2026-11-27/28)

The 0.3.2 wall figures above compare a movas-only batch with phase 7's mixed batch, so they are not time-paired. This round repeats phase 7's own design: `bench/lean/cheap033.sh` runs N1 to N6 x {movas, Remotion} x 3 settings x 3 reps, both arms shuffled together in one batch (seed 330 + rep), 6 at a time, so both arms run under the same load. Same `lean/run.sh`, prompts, cards, caps, rerender and scorer. movas starts from `templates/movas/ref-033` (0.3.2 plus the `do` `added:` line; its render equals `ref/out/master.mp4` in decoded frames); Remotion from its phase-7 template. The phase-7 Remotion runs stay the record of correctness; the new Remotion runs pair the wall time. A system process (`mediaanalysisd`, about 200% CPU) ran during the batch, under both arms. Table: `bench/lean/table_v033.py`; runs in `lean-runs/cheap-v033`.

| Setting | Remotion paired | movas 0.3.3 | Dollars | Output tokens | Wall | Tool calls |
|---|---|---|---|---|---|---|
| sonnet-low | 18/18 | 16/18 | 111% (tie) | 115% (tie) | 133% | 121% |
| haiku-medium | 15/18 | 16/18 | 91% (tie) | 117% (tie) | 113% (tie) | 123% |
| haiku-low | 17/18 | 17/18 | 78% | 99% (tie) | 159% | 128% |

Shares are of the paired Remotion median at the same setting. The frozen phase-7 Remotion rows were 18/18, 18/18 and 16/18.

- Every failure on both arms is N6 `T1:s5.bdc` (movas 2, 2, 1; paired Remotion 0, 3, 1). It is the note's ambiguity described above: the `BDC` label moved to V = 8 or kept at x 886. No tool change addresses it.
- Paired, wall is 113 to 159% of Remotion's, against 162 to 194% unpaired. The rest of the gap is tool time, not model time (haiku-low medians: model 22.6 s against 23.9 s; tool 24.1 s against 11.7 s), mostly `do` (12.1 s a run under load; 2.6 s for a verb `do` at idle) and `purity`.

### P7 paired re-runs on movas 0.3.4 and 0.3.5 (2026-11-28)

Same design as the 0.3.3 round: `bench/lean/cheap034.sh` (seed 340 + rep) and `bench/lean/cheap035.sh` (seed 350 + rep), both arms shuffled together, 6 at a time. movas starts from `templates/movas/ref-034` and `ref-035`; each template's render equals `ref/out/master.mp4` in decoded frames and audio. Runs in `lean-runs/cheap-v034` and `cheap-v035`; table `bench/lean/table_v033.py` pointed at each run set.

| Setting | Round | Remotion paired | movas | Dollars | Output tokens | Wall | Tool calls |
|---|---|---|---|---|---|---|---|
| sonnet-low | 0.3.4 | 16/18 | 17/18 | 102% (tie) | 92% (tie) | 117% (tie) | 117% (tie) |
| sonnet-low | 0.3.5 | 18/18 | 18/18 | 93% (tie) | 83% (tie) | 118% (tie) | 114% (tie) |
| haiku-medium | 0.3.4 | 16/18 | 15/18 | 94% (tie) | 98% (tie) | 128% | 121% |
| haiku-medium | 0.3.5 | 17/18 | 17/18 | 85% (tie) | 100% (tie) | 105% (tie) | 100% (tie) |
| haiku-low | 0.3.4 | 16/18 | 17/18 | 102% (tie) | 116% (tie) | 139% | 132% |
| haiku-low | 0.3.5 | 18/18 | 17/18 | 102% (tie) | 118% (tie) | 154% | 122% |

Shares are of the paired Remotion median of the same round and setting.

- movas failures in both rounds are N6 `T1:s5.bdc` only. Paired Remotion failed N6 too, plus one sonnet-low N5 in the 0.3.4 round.
- On 0.3.5, movas ties on every measure at sonnet-low and haiku-medium. At haiku-low, wall is 154%: means per run are model 28.0 s against 23.0 s, tool 17.9 s against 8.9 s. Tool time is mostly `do` (8.7 s a run, about 4.7 s a call under the batch's load; 1.5 s for a warm verb `do` and 3.3 s cold at idle) and `purity` (5.1 s a run; 8 to 13 s a call under load, 5.7 s at idle). Each `do` launches the browser twice, once for the still and once for the plan.

### P7 paired re-runs on movas 0.3.6, 0.3.7 and 0.3.8 (2026-11-28)

Same design as the 0.3.3 round: `bench/lean/cheap036.sh`, `cheap037.sh` and `cheap038.sh` (seeds 360, 370 and 380 + rep), both arms shuffled together, 6 at a time. movas starts from `templates/movas/ref-036`, `ref-037` and `ref-038`; each template's render equals `ref/out/master.mp4` in decoded frames. What each build changed is in `CHANGELOG.md`. The 0.3.6 and 0.3.7 runs were archived to `bench/evidence/cheap-v036` and `cheap-v037` (score, stream and prompt files; renders trashed); the 0.3.8 runs are in `lean-runs/cheap-v038`. Tables: `bench/lean/table_v036.py`, `table_v037.py` (pointed at the evidence folders) and `table_v038.py`. Written up on 2026-11-29.

| Setting | Round | Remotion paired | movas | Dollars | Output tokens | Wall | Tool calls |
|---|---|---|---|---|---|---|---|
| sonnet-low | 0.3.6 | 18/18 | 18/18 | 99% (tie) | 86% (tie) | 73% | 93% (tie) |
| sonnet-low | 0.3.7 | 18/18 | 17/18 | 107% (tie) | 78% | 123% | 92% (tie) |
| sonnet-low | 0.3.8 | 17/18 | 18/18 | 96% (tie) | 77% | 111% (tie) | 100% (tie) |
| haiku-medium | 0.3.6 | 16/18 | 16/18 | 77% | 91% (tie) | 83% (tie) | 92% (tie) |
| haiku-medium | 0.3.7 | 15/18 | 17/18 | 79% | 92% (tie) | 80% (tie) | 87% (tie) |
| haiku-medium | 0.3.8 | 15/18 | 16/18 | 92% (tie) | 97% (tie) | 103% (tie) | 100% (tie) |
| haiku-low | 0.3.6 | 17/18 | 17/18 | 93% (tie) | 99% (tie) | 116% (tie) | 86% (tie) |
| haiku-low | 0.3.7 | 18/18 | 16/18 | 92% (tie) | 92% (tie) | 109% (tie) | 90% (tie) |
| haiku-low | 0.3.8 | 16/18 | 18/18 | 83% (tie) | 101% (tie) | 106% (tie) | 112% (tie) |

Shares are of the paired Remotion median of the same round and setting. Below 80% movas leads; above 120% it trails.

- **Failures.** Every movas failure in all three rounds is on N6. On 0.3.8 there are 2 of 54, both haiku-medium. One 0.3.7 sonnet-low run failed N6 on the loop and peak checks, not only on the label. Paired Remotion failed N6 in every round (2 to 4 of 54), plus N2 once at haiku-low in 0.3.8.
- **Movement between rounds.** Paired Remotion's own medians moved between rounds (sonnet-low wall 41.5 s in 0.3.6 against 28 s in 0.3.7 and 0.3.8), so the 0.3.6 wall leads partly reflect a slow Remotion batch.
- **In-sample.** These rounds re-ran the same six cards after builds designed from earlier rounds' failures, so they are in-sample evidence (`audit-0.4.0.md` finding 3). The 0.3.8 `texts moved` line targets the N6 failure directly.

### P7 paired re-run on movas 0.4.1 (2026-11-29)

Same design as the 0.3.3 round: `bench/lean/cheap041.sh` (seed 410 + rep), both arms shuffled together, 6 at a time, on `bench/tools/movas-0.4.1`. movas starts from `templates/movas/ref-041`, whose render uses `--final` ([render-final.md](render-final.md)). Runs in `lean-runs/cheap-v041`; table `bench/lean/table_v041.py`.

- **Void first attempt.** The first batch used a `ref-041` whose saved version 0.3.8 had made. Under 0.4.x the first `do` reported 198 changed frames that no edit caused. This was a setup error, not a run result. Those runs are set aside in `lean-runs/cheap-v041-void` and none of their numbers count. The template was re-saved under 0.4.1, a plain `do` showed 0 changed frames, and the batch ran again. The tool fix that re-derives such a baseline is in 0.4.2.
- **Scoring.** The first 61 runs were scored with `engine/score.py` and the other 47 with `engine/score_par.py`. `score_par.py` runs the same rules concurrently. It wrote a `score.json` identical to `score.py`'s on all 28 runs checked, across every card and both arms (`bench/engine/score_par.md`).

| Setting | Remotion paired | movas | Dollars | Output tokens | Wall | Tool calls |
|---|---|---|---|---|---|---|
| sonnet-low | 18/18 | 16/18 | 100% (tie) | 82% (tie) | 110% (tie) | 93% (tie) |
| haiku-medium | 16/18 | 15/18 | 80% | 96% (tie) | 92% (tie) | 83% (tie) |
| haiku-low | 17/18 | 17/18 | 80% | 90% (tie) | 94% (tie) | 90% (tie) |

Shares are of the paired Remotion median of the same setting. Below 80% movas leads; above 120% it trails; 80% is counted as a lead.

- **Failures.** movas failed 6 of 54 runs and paired Remotion 3 of 54:
  - movas, N6 (5 runs): 3 at haiku-medium, 1 at haiku-low and 1 at sonnet-low. All 5 failed `T1:s5.bdc`, the label ambiguity of earlier rounds. The sonnet-low run also failed `N6:eff_text`.
  - movas, N5 (sonnet-low rep 1): the only movas failure off N6 in the 0.3.4 to 0.4.1 rounds. The agent's new label tick sounds 247 ms early, and its text does not read at frame 490. The agent reported DONE, and its last `do` reported no new defects.
  - Remotion: all 3 failures are on N6.
- **Wall.** Wall ties at every setting. It was 111% (tie) to 123% at sonnet-low in the 0.3.7 and 0.3.8 rounds.
- **In-sample.** As in the 0.3.6 to 0.3.8 rounds, these are the same six cards after builds designed from earlier failures.
