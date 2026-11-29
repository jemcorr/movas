# Run record: phase 8, the tricky round

Rules: `tricky-prereg.md`. Every amendment goes here with its date and reason, written before anyone reads the data it affects.

## 2026-11-26: harness build

- movas bench install: `bench/tools/movas-0.2.2`, a `git archive` of tag `v0.2.2` (8d3fce2), with `vendor/`, `chrome-no-sandbox`, `deno-dir` and `setup-home` cloned from the phase-7 install. The archive's `docs/` and `bench/` folders were moved to the Trash: they hold the bench's own documents and scorer, which the 0.1.0 install did not carry. sha256 of each tree (sorted file hashes, hashed again):
  - `tool`: `7987d6bdd071ab578d008903cf2c1b953aea04340f42b99223bf3c58dc105deb`
  - `runtime`: `ab9f4aed35258797eb5f24becb200e6c555d19b75d72f3e41738ac294fcfaa0c`
  - `programs`: `544b64d4d26e18c459d3a66bd5add21dc1dcaa2b9c2456d167e18ad57db9a7af`
- Templates: `bench/tricky/make_templates.sh`; tree hashes in `bench/templates/tricky-templates.sha256` (taken again at freeze, after `./movas check` wrote the movas template's `.movas/`).
- Prompts: `bench/tricky/make_prompts.py`, 18 files `docs/bench/agents/tricky-{a,note}-<arm>.md`; diff `bench/tricky/prompts.diff`, approved by the owner.
- Owner rulings of this day, applied in the prereg: the control arm gets numpy 2.5.5 and uharfbuzz 0.57.0; sessions stop at the wall cap; a reference must reproduce on a bench re-render.
- Found while building: phase 7's Seatbelt profile denied reads only under `bench/lean-runs`. From Bash, an agent could have read `bench/tricky-ref` (a full solution of the film), the scorer and `docs/bench` (F18, the note cards). `tricky/seatbelt.py` denies the whole repo but `bench/tools` and the run's own folder. Checked from inside a run: docs, reference, scorer, git and other runs denied; FILM.md and the installs readable. Claude's Read tool was already refused outside the run folder.
- Placeholder renders under `tricky/seatbelt.py`, 2026-11-26: fframes, givemotion, helios (2,700 frames) and hyperframes wrote `out/master.mp4`; revideo, framefields and remotion rendered to their placeholders' own path or composition, which card A has the agent set. The JS arms' shared browser sits in `templates/remotion/empty/node_modules/.remotion/chrome-headless-shell`; the profile allows reads of that folder only.

## 2026-11-26: amendment 1, the S4 operators (before any scored run)

- Found in the smoke runs: the movas and HyperFrames cuts failed only `strings` on `s4.eq` (0.439 against 0.509, same frames, same value). The reference shapes the line whole, as F-text item 13 says, so Inter's `calt` gives `plus.case` and `equal.case`; Chromium shapes word by word and draws `plus` and `equal`, about 8 px lower. Of the 40 pinned texts only the equation differs between the two shapings.
- Owner ruling: pin the glyphs in the spec. F10.3 item 7 of `film-tricky.md` now names `plus.case` and `equal.case`. The reference, the scorer and the calibration are unchanged. `film-tricky-agent.md` was regenerated and copied into every `tricky-empty` template. The smoke runs used the old text; they give costs only.
- fframes' smoke cut failed on the same `s4.eq` reads (0.445): its SVG text path also shapes word by word. Amendment 1 covers it.

## 2026-11-26: telemetry fix (before any scored run)

- A session that a background task wakes again writes one `result` event per segment (fframes' smoke cut wrote 3). `total_cost_usd` and `duration_api_ms` are cumulative, but `usage` and `duration_ms` are per segment, and `lean/telemetry.py` read only the last event: 2,720 output tokens instead of 97,531. It now sums `usage` and `duration_ms` over all result events and records `result_events`. Runs with one result event give the same figures as before (checked on `cheap/sonnet-low/N1-movas-1`). No scored phase-7 run had more than one result event; the two cheap-notes runs that did are void.

## Rule (owner, 2026-11-26): rescore after every fix

Any amendment or fix to the scorer, the telemetry, the spec or the harness is followed by a rescore of every run it can affect, before any figure is read. The record lists the runs rescored and what changed. Amendment 1 changed only the agent's FILM.md, so it changes nothing a rescore can show: its effect needs new runs. The telemetry fix is applied by rerunning `lean/telemetry.py` on every run at the end of each block (done for the first three smoke cuts).

## 2026-11-26: smoke runs (prereg §3.5)

One first cut per arm, rep 1 order, Opus 5.5 high, 20:30 to 22:22, the agent FILM.md before amendment 1. Telemetry rerun on every run after the telemetry fix. Scores, telemetry, REPORT.md and RETRO.md kept in `docs/bench/results/phase8/smoke/`.

| Arm | Cost | Output tokens | Wall | Score | Failed checks |
|---|---|---|---|---|---|
| control | $6.87 | 126,617 | 61 min | PASS | none |
| movas | $5.15 | 95,559 | 28 min | FAIL | strings (s4.eq) |
| fframes | $5.64 | 97,531 | 47 min | FAIL | strings (s4.eq) |
| hyperframes | $4.15 | 76,026 | 27 min | FAIL | strings (s4.eq), sparks |
| remotion | $3.97 | 82,818 | 16 min | FAIL | dense.q, sparks |
| revideo | $6.51 | 108,763 | 49 min | FAIL | parity.y, dense.q, sparks |
| helios | $5.22 | 81,816 | 44 min | FAIL | parity.y, parity.chroma, dense.q, strings (s4.eq), sparks |
| givemotion | $5.80 | 90,744 | 58 min | FAIL | parity.y, dense.q, strings (s4.eq), sparks |
| framefields | $5.50 | 91,952 | 40 min | FAIL | format.profile, parity, dense.q, timing, strings, sparks, automaton |

- Total $48.81, median $5.50 a cut. Projection: 27 first cuts about $150 (at the highest cut, $186); 162 Sonnet-low notes at $0.20 to $1.00, $32 to $162. Round total about $180 to $350, under the $1,000 gate. Wall: about 1.9 h a rep for first cuts (two blocks), plus scoring.
- The `sparks` failures at frame 729 are a clamped 8-bit spark layer before the σ 8 blur; F2.3 says buffers are unclamped, so they stand. `parity.y` at 2150 and `dense.q` at 1340 split arms of the same kind, so they are implementation differences, not the spec.

## 2026-11-26: freeze

Frozen with the owner's go-ahead after the smoke runs. `tricky-prereg.sha256` holds 59 hashes: the spec and its agent copy, the note cards, the prereg, the 18 prompts, the scorer and calibration, the harness, telemetry, the reference mp4, the tree hashes of the reference renderer and of the movas 0.2.2 install, and the nine template trees. Checks at freeze: `tests.py` all passed; `make_agent_film.py` reproduces the agent copy with no F18, hook, C1 to C6 or margin-flag text; every template's FILM.md equals it; `make_prompts.py` reproduces the approved diff. The smoke run folders were moved to the Trash (their results are in `results/phase8/smoke/`).

## Follow-ups after the round (owner, 2026-11-27)

- Study the fframes cuts: 2 of 2 passed in reps 1 and 2. What its agents did, which fframes commands they leaned on (telemetry families, RETRO.md), and why its frames land so close to the reference. Read after the round, not before, so nothing feeds back into running cuts.

## 2026-11-27: first cuts done (22:25 to 03:06)

27 cuts, $142.64. Medians as a share of Remotion's median ($4.35, 88k output tokens):

| Arm | Passing | Median $ | Share of Remotion $ | Median output | Share | Median wall |
|---|---|---|---|---|---|---|
| fframes | 3/3 | $5.66 | 130% | 95k | 108% | 28 min |
| control | 2/3 | $4.73 | 109% | 96k | 109% | 46 min |
| hyperframes | 1/3 | $4.46 | 103% | 83k | 95% | 20 min |
| movas | 1/3 | $5.42 | 125% | 101k | 114% | 24 min |
| revideo | 1/3 | $5.70 | 131% | 103k | 117% | 35 min |
| framefields | 0/3 | $6.35 | 146% | 99k | 112% | 44 min |
| givemotion | 0/3 | $4.74 | 109% | 88k | 100% | 40 min |
| helios | 0/3 | $5.89 | 136% | 96k | 109% | 39 min |
| remotion | 0/3 | $4.35 | 100% | 88k | 100% | 25 min |

- Telemetry rerun on all 27 runs with the fixed `telemetry.py` before this table.
- Remotion has no passing cut, so by §4 it gets no chain. H2, H3 and H4 compare movas's chains with Remotion's and cannot be tested as written; they are reported as "not testable: no Remotion reference". Other arms' chains run and are reported in absolute terms.
- References: `pick_refs.py`, then `confirm_refs.py` (re-render and `--state base`), started 03:10.
- References confirmed (all five re-renders pass `--state base`): control rep 1 (re-render 643 s), fframes rep 2 (157 s), hyperframes rep 3 (339 s), movas rep 3 (2.7 s: every chunk hit the project's own cache), revideo rep 3 (273 s). Chains started about 03:45: 15 chains, 90 notes.
- Chain timing caveat (04:40): with 6 chains at a time the machine runs at load average 180 to 205 on 11 cores (fframes renders at 250 to 340% CPU each, the control's six numpy workers, encoders, the scorer). The control's bench re-render of one note takes about an hour under this load, against 643 s alone. Chain render and wall times therefore depend on which jobs overlap and are reported as measured, not compared across arms. Agent time, tokens and dollars are not affected. Two orphaned phase-7 browser processes (`N1-remotion-1`, 0% CPU) were left alone.

## 2026-11-27: amendment 2, hung bench renders (owner ruling, during the chains)

- revideo chain 1, C1: the bench re-render stopped at "67%" (browser at 0% CPU, log repeating) and made no progress for 73 min. The prereg had no rule for it. Owner ruling: kill and retry once, for every arm.
- `tricky/rerender.sh` now kills a render with no progress for 30 min (the last lines of render.log and the size of work/out unchanged) and runs it once more; a second failure or hang leaves render_rc nonzero and the note is scored without a master. Attempts go to `render_attempts.txt`. `tricky/chain.sh` now resumes a note whose session already ran (wall_s.txt) by re-rendering and scoring only. Both files were replaced by an atomic move so running chains kept the old copies.
- The hung attempt was killed by hand at 05:13. The chain driver survived the first kill and scored C1 without a master and copied C2's folder before it was stopped; no C2 session started. That score and the C2 folder were moved to the Trash, the hung log kept as `render.attempt1-hung.log`, and C1 re-rendered with one attempt left, then the chain resumed. Runs already scored are unaffected: no other render had hung. One other note has no master, for a different cause: see "Renders stopped by an outside TERM" below.

## Renders stopped by an outside TERM (2026-11-27, open)

- At 08:08:52 three `render.py out/master.mp4 build/mix.f32` processes in three control runs got SIGTERM together: the bench re-render of `chain-control-3/C1` (rc 143 after 512 s, at frame 300; ffmpeg then found `out/master.mp4` gone), and the agents' own renders in `chain-control-1/C4` (pid 66178) and `chain-control-2/C3` (pid 66081).
- The watchdog did not send it (it would log "hung" and return 124; the render had run 512 s of a 1,800 s stall limit). The driver session sent no kill in that window. No agent session live at 08:08:52 ran `kill`, `pkill` or `killall`; the agents that ran `pkill -f render.py` earlier (`chain-control-1/C3` at 06:46 to 06:58, `chain-control-3/C1` before 08:00:19) were not running then. The macOS log keeps nothing for that second.
- Cause: unknown. Hypothesis, not tested: a kill matched by command line, since every control project runs the same command line and a `pkill -f` in one run reaches every run (Seatbelt does not isolate signals between runs).
- Effect: `chain-control-3/C1` is scored without a master (FAIL, no master). C2 to C6 of that chain start from the C1 project, not its master, so they are not affected. The two agent renders were the agents' own checks; the bench re-renders of those notes passed.
- Not a hang under amendment 2, so no retry ran.
- Owner's decision (amendment 3, 2026-11-27 ~12:00): re-render `chain-control-3/C1` once after all chains finish, with no other render running, and score C1 from that render. The note's session is not rerun.
- Done 2026-11-27 16:59 to 17:10: all 15 chains had finished and no other render ran. One attempt, rc 0, 663 s. C1 scores PASS (`score_rc` 0). The TERM'd render's log and old score files are kept beside it as `*.term-0808`.

## C6 secondary score (amendment 4, owner 2026-11-27 ~12:00, post hoc)

- Finding: all 7 C6 runs finished by 11:50 (fframes 1 to 3, HyperFrames 1 and 2, movas 1 and 2) leave the same rows at their old colour and weight: `s3.n0`, `s3.src`, `s3.drn`, `s3.gate`, `s4.land`, `s4.lsum`, `s4.lcar`, `s4.lxor`, `s6.r30`, `s6.r110` and `s8.err`. The note says "every caption"; F18 C6 counts every F6 row. The agents read labels, headings and the error line as not captions. This is a flaw in the note's wording, shared by every arm.
- The frozen C6 pass/fail stays the primary result, unchanged.
- Secondary score, labelled post hoc: `caption.colour` and `strings` on the scene caption rows only, chosen by id with no judgement per row: the rows named `sN.tK` (17 rows: `s1.t1` to `s1.t3`, `s2.t1`, `s2.t2`, `s3.t1`, `s3.t2`, `s4.t1`, `s4.t2`, `s5.t1`, `s6.t1`, `s6.t2`, `s7.t1`, `s7.t2`, `s9.t1` to `s9.t3`). Same thresholds: each run's own calibrated `strings` and `caption.colour` thresholds from its score.json. Script: `bench/tricky/c6_secondary.py`, output `lean-runs/tricky/c6-secondary.json`. Applied to every arm's C6. The row set was fixed at 12:00, before the control and Revideo C6 runs finished.
- C6 secondary, all chains (16:59): 11 of 13 pass. Fails: control-1 (colour `s1.t1`), fframes-2 (strings and colour `s9.t1`, `s9.t2`).


## Hung Revideo renders without the watchdog (2026-11-27 12:49)

- The amendment-2 `rerender.sh` (watchdog plus one retry) went in at 11:47:50, not at 05:10. Every re-render started before then ran the old script with no watchdog.
- At 12:48 two such renders had sat at 0% CPU for hours: `chain-revideo-2/C4` (started 06:01, stuck at 85%) and `chain-revideo-3/C2` (started 07:00, stuck at 30%). The first hung attempt of `chain-revideo-1/C1` (killed by hand at 05:13) was also still alive at 0% CPU. All three were killed at 12:49.
- Under amendment 2 each note got one more attempt (`TRICKY_ATTEMPTS=1`), was scored from it, and its chain resumed (scratchpad `relaunch.sh`: rerender, score, `chain.sh` resume).
- Driver slip: the first relaunch at 12:49 passed shifted arguments (a zsh loop). It wrote stray `render*`/`score*` files at the top of both chain folders and an empty `bench/out`, all moved to the Trash. It also started two renders, killed within a minute; those overwrote both notes' hung `render.log`. No session ran, no score of a note was written, and the agents' `agent-master.mp4` files are untouched.
- Re-renders that started on the old script and are still running: `chain-control-2/C5` (11:33, progressing at frame 2600 at 12:47). The two other control re-renders started after 11:47:50.

## Two chains never started (found 2026-11-27 17:20)

- `chain-hyperframes-3` and `chain-movas-3` (jobs 14 and 15 of `chain_jobs`) never ran. `chains.sh` feeds the jobs through `xargs -P 6`, and xargs stops launching new jobs once a child dies by a signal. The 05:13 hand kill of the hung `chain-revideo-1/C1` render killed its `chain.sh` with signal 9 (`chains.log` line 189); the 12:49 kills added two more (signal 15). The jobs already running finished, and "chains finished" was logged at 15:39 with 13 of 15 chains.
- Both chains started 17:20 with their planned ports (5313, 5314), the same reference, prompts, model and caps, 2 at a time instead of 6. Render and wall times are reported as measured (as the 04:40 caveat); tokens and dollars are not affected by load. The late start is the only difference from the design.

## Analyst frame reads (prereg §5, 2026-11-27 17:30 to 18:30)

- Frame rule, fixed before any frame was looked at: for note Cn, the middle frame of the first contiguous run of the note's changed frames in state C1+…+Cn (`states.State.window`). Frames: C1 639, C2 248, C3 825, C4 1070, C5 2227, C6 64. Script `bench/tricky/frame_reads.py`; triptychs (reference before, reference after, the run's bench master) in `lean-runs/tricky/reads/`. Six Sonnet readers, one per note, got the note and the panels, not the scorer's verdicts.
- These frames separate before from after on C1, C2 and C5 (66 to 90% of pixels change) but barely on C3 (1.3%) and C6 (at most 13 code values), and not at all on C4 (frame 1070 is identical before and after: the card is at rest).
- Second read, labelled post hoc, for C3, C4 and C6 (`bench/tricky/frame_reads2.py`, `lean-runs/tricky/reads2/`). Frame and crop chosen from the references only, never from agent output: C3 and C6 the sampled frame with the most changed pixels, cropped to them at full resolution (C3 f795, C6 f2625); C4 f929, where the spec's base spring puts the card's left edge at 38 px, past the 64 px margin, with the margin drawn in red. A first C4 crop used a wrong S4 tau origin (f933, card at rest) and was trashed before any read.
- Analyst override (`reads2/analyst-overrides.json`): the C6 reader called movas-1 and hyperframes-2 heavier than SemiBold. Ink coverage against the reference is 1.05 (title) and 1.17 (subtitle) on all 7 hyperframes, movas and revideo runs, identical to 3 decimals, including the runs the reader passed; Bold would give 1.26 on the title. This is the browser arms' rasterisation of Inter 600, so both read agree.
- Result: the reads agree with every note the scorer passed. The reads fail only control-2 C5 and fframes-2 C6 (title still bold and orange), and the scorer fails both. Every other scorer fail reads correct on its frame because the failure is outside one frame: audio onsets (hyperframes-1 C1, C5), the C2 iris away from f248 (fframes-3, movas-2), `dense.q` and the cut on other frames (control-3 C5), and the C6 rows outside the crop. The scorer's verdict stands in the tables (§5); `tables.py` lists each disagreement with its reason.

## movas 0.3.0 re-run (owner 2026-11-27: "Why can't we freeze the scores for the other tools?", then "Start it")

Only the movas arm runs again, on the 0.3.0 build. Every other arm keeps its phase-8 result; their tools did not change.
Harness, prompts (`docs/bench/agents/tricky-*-movas.md`), cards, models, efforts, caps and the scorer are phase 8's,
unchanged. The tool is a frozen copy, `bench/tools/movas-0.3.0` (the working tree's tracked tool files at 0.3.0, plus
`runtime/canvas-defaults.js`, and the 0.2.2 copy's browser wrapper, vendor, deno-dir and setup-home). Its only
differences from `movas-0.2.2` are the 0.3.0 changes in `CHANGELOG.md`.

- First cuts: 3 reps of `tricky/run.sh movas A` on `templates/movas/tricky-empty-030` (`tricky-empty` with MOVAS_HOME
  at the 0.3.0 copy), 3 at a time (phase 8 ran movas beside 4 to 8 other arms).
- Chains: 3 of `tricky/chain.sh` from phase 8's movas reference (`ref-movas-1`), copied to
  `lean-runs/tricky-v030/ref-movas-1` with MOVAS_HOME at the 0.3.0 copy, so the chains start from the same film.
- `tricky/chain.sh` reads `TRICKY_ROOT` (default unchanged). Driver: `tricky/v030.sh`. Runs: `lean-runs/tricky-v030`.
- Wall times are not time-paired with the frozen arms (other day, other load); comparisons lean on correctness,
  tokens and dollars, and wall comparisons are marked unpaired.
- Results (finished 2026-11-27 21:12): first cuts 2 of 3 PASS (A-movas-3 fails `sparks` at 46.9 against 36.8, frame 729: its sparks are summed on an 8-bit Canvas 2D layer that clips at white, where FILM.md F2 rule 3 keeps buffers unclamped); median cost $5.04. Chains: C1 to C5 pass on all 3 (15 of 15); C6 fails the frozen primary score on all 3, as on every arm in phase 8. C6 secondary (amendment 4, `c6_secondary.py lean-runs/tricky-v030`): 2 of 3 pass; chain 3 left `s9.t1` and `s9.t2` at weight 800 (read as titles, not captions). Median note cost $0.16.
- Known 0.3.0 bug found during the re-run (fixed in 0.3.1): `do`'s line "K of M score texts are drawn by no text op" counted every text as unchecked. On the chain reference film all 40 score texts are drawn inside programs, so the line it printed there was true; the chains are not affected.

## movas 0.3.1 re-run (2026-11-27, owner: "If we have to research, rerun, retest ... that's but expected")

Same design as the 0.3.0 re-run above, on `bench/tools/movas-0.3.1` (0.3.0 plus the 0.3.1 section of `CHANGELOG.md`):
template `templates/movas/tricky-empty-031`, chain reference `lean-runs/tricky-v031/ref-movas-1`, driver `tricky/v031.sh`,
runs in `lean-runs/tricky-v031`. Started while the 0.3.0 chains were still running, so the machine carried both.
- Results so far: first cuts 0 of 3 PASS (median cost $4.90). A-movas-1 and A-movas-3 fail `sparks` (45.7 and 45.9 against 36.8, frame 729), the same 8-bit `lighter` clipping as 0.3.0's A-movas-3. A-movas-2 fails `strings` on all 12 `s8.hex` lines: its hex dump is drawn with a `textAlign = "center"` left over on a reused canvas, so each line is centred on x 72 and runs about 200 px past the left edge. movas had no check for either; both are agent errors on a generic hazard, which 0.3.2 now warns about.

## movas 0.3.2 re-run (2026-11-27, same approval)

Same design on `bench/tools/movas-0.3.2` (0.3.1 plus the 0.3.2 section of `CHANGELOG.md`: a page warning for program text cut at a canvas's left or right edge, a note on the first `lighter` 2D canvas, precision guidance in `help gl`, `sfx nudge=`, `render` progress lines, the `purity` duration line, and `do`'s unchanged-`film/` notice). The changes were chosen from the 0.3.0 and 0.3.1 failures and retros, and each is generic: none reads the bench film, its spec or its scorer. Template `templates/movas/tricky-empty-032`, chain reference `lean-runs/tricky-v032/ref-movas-1`, driver `tricky/v032.sh` (ports 5641-5643 and 5741-5743), runs in `lean-runs/tricky-v032`. Started 2026-11-27 while the 0.3.1 chains were still running.

- First cuts (finished 21:39): 3 of 3 PASS. Median $4.35 (100% of phase 8's Remotion median, a tie), output tokens 92.1k (105%, a tie), wall 21 min (unpaired: other day and load, and the 0.3.1 chains ran beside it). Phase 8's best first-cut arm, fframes, passed 3 of 3 at 130% of Remotion's dollars. All three agents' transcripts show the new `page log: canvas:` and `page log: text:` lines; the sparks of A-movas-1 score 6.2 against a 36.8 threshold.
- (0.3.1) Chains finished 21:46: C1 to C5 pass on all 3 (15 of 15); C6 fails the frozen primary score on all 3, as on every arm in phase 8, and passes the secondary score (amendment 4) on all 3. Median note cost about $0.17.
- Chains (finished 22:32): C1 to C5 pass 13 of 15. Both misses are chain 1 and one defect: its C1 agent rebuilt the hand-written premix (`film/audio/build_mix.py`) for the +60-frame shift and placed `s9.sub` about 1,080 samples early; C1 fails `audio.onsets` on it, and C5, the next note whose scored range covers S9's sound, fails on the same carried error (-1,059 samples). The film's sound is a premix, not score rows, so movas's sound checks had no cue to compare. C6 fails the frozen primary score on all 3 (as every arm) and passes the secondary score on all 3. Median note cost $0.17.

## movas 0.3.4 re-run (2026-11-28, same approval)

Same design on `bench/tools/movas-0.3.4` (0.3.3 plus the 0.3.4 section of `CHANGELOG.md`: the bed-follow check, a faster `do`, the program lines in the markup refusal, the `sed` note in the brief). Template `templates/movas/tricky-empty-034`, chain reference `lean-runs/tricky-v034/ref-movas-1`, driver `tricky/v034.sh` (ports 5651-5653 and 5751-5753), runs in `lean-runs/tricky-v034`. It ran while the 0.3.4 P7 batch was being scored.

- First cuts (finished 02:46): 3 of 3 PASS. Median $4.69 (108% of phase 8's Remotion median, a tie).
- Chains (finished 03:33): C1 to C5 pass 14 of 15. The miss is chain 3's C5 (the glitch made 15 frames longer): its agent also moved the S8 and S9 rows in the program's own frame table (`film/programs/sand/rows.js`), and `dense.q` fails at 0.945 against 0.973, worst frame 2770. C6 fails the frozen primary score on all 3 (as every arm) and passes the secondary score on 1 of 3: chains 1 and 3 read the S9 title as not a caption. Median note cost $0.177.
- Every C5 agent changed the bed on purpose (the beat repeat's fourth step), and the new bed check printed it, which kept that `do` from saving its version. The C6 agents then saw C5's changes in their own `do` ("+15f and a bed change I did not cause"). In the next build, `bed:` lines no longer block the save.

## movas 0.3.6 re-run (2026-11-28, same approval)

Same design on `bench/tools/movas-0.3.6` (0.3.5 plus the 0.3.6 section of `CHANGELOG.md`). Template `templates/movas/tricky-empty-036`, driver `tricky/v036.sh` (ports 5661-5663 and 5761-5763), runs in `lean-runs/tricky-v036`.

- First cuts (finished 14:37): 3 of 3 PASS. Median $4.45 (102% of phase 8's Remotion median, a tie), output tokens 85.9k, wall 19.6 min (unpaired).
- Test-condition change (owner 2026-11-28, "Pick"): phase 8's movas chain reference (`lean-runs/tricky/ref-movas-1`) was trashed in a storage cleanup and the Trash was emptied. Its scores and film text are in `bench/evidence/tricky/ref-movas-1`, but its sound premix (`film/audio/`) is gone, so it cannot be rebuilt. The 0.3.6 chains start from a new reference picked by phase 8's own procedure (`pick_refs.py`, then `confirm_refs.py`, run inline on `lean-runs/tricky-v036`): the passing 0.3.6 cut with the highest `parity.y`, A-movas-1 (0.96324), copied to `lean-runs/tricky-v036/ref-movas-1`, re-rendered by the bench and passing `--state base` on the first candidate. The notes C1 to C6, prompts, caps and scorer are unchanged. These chains are not from the same starting film as phase 8 and the 0.3.0 to 0.3.4 re-runs; compare them with care.
- First chain attempt void: the bench's Claude login expired, every note agent stopped in about 3 s on "Failed to authenticate", and the bench rendered the untouched reference for each note. Those runs were trashed (their log is `lean-runs/tricky-v036/run-void-chains.log`) and the chains re-ran after the owner signed in again.
- Chains (finished 17:2x): C1 to C5 pass 14 of 15. The miss is chain 1's C5: its agent moved every row from frame 2175 on by +15, including the glitch's 8 burst sounds `s8.b11` to `s8.b18` (frames 2175 to 2208, before the cut), which the note keeps in place; `audio.onsets` fails on them (1 to 3 frames off) and `audio.bars` on bar 45. Its `do` printed "5 events move" and no sound rows. C6 fails the frozen primary score on all 3 (as every arm) and passes the secondary score on 2 of 3 (chain 2 read the S9 title rows as not captions). Note costs (C3) $0.09 to $0.12.

## movas 0.3.7 re-run (2026-11-28, same approval)

Same design on `bench/tools/movas-0.3.7` (0.3.6 plus the 0.3.7 section of `CHANGELOG.md`: the `sounds:` line in `do`, the `--preview` cost in the brief). Template `templates/movas/tricky-empty-037`, chain reference `lean-runs/tricky-v037/ref-movas-1` (the 0.3.6 reference, MOVAS_HOME at the 0.3.7 copy), driver `tricky/v037.sh` (ports 5671-5673 and 5771-5773), runs in `lean-runs/tricky-v037`. The first cuts ran while the 0.3.7 P7 batch was scored beside them.

- First cuts (finished 18:23): 3 of 3 PASS. Median $5.02 (115% of phase 8's Remotion median, a tie), output tokens 88.1k, wall 22.4 min (unpaired).
- Chains: C1 to C5 pass 15 of 15. C6 fails the frozen primary score on all 3 (as every arm) and passes the secondary score on all 3. Median note cost $0.197.

## movas 0.3.8 re-run (2026-11-28, same approval)

Same design on `bench/tools/movas-0.3.8` (0.3.7 plus the 0.3.8 section of `CHANGELOG.md`: the `texts moved` line, the saved picture in a verb `do`). Template `templates/movas/tricky-empty-038`, chain reference `lean-runs/tricky-v038/ref-movas-1` (the 0.3.6 reference, MOVAS_HOME at the 0.3.8 copy, then `./movas save` once so that its saved version carries the text rest boxes; the film is unchanged), driver `tricky/v038.sh` (ports 5681-5683 and 5781-5783), runs in `lean-runs/tricky-v038`. The first cuts and chains ran while the 0.3.8 P7 batch was scored beside them.

- First cuts (finished 20:50): 3 of 3 PASS. Median $6.02 (138% of phase 8's Remotion median), output tokens 100.6k, wall 28.6 min (unpaired, under load). Neither new `do` line printed in any first cut; the agents made 75 to 82 `do` calls (66 to 73 on 0.3.7).
- Chains: C1 to C5 pass 14 of 15. The miss is chain 1's C2: `iris` fails at frames 246 and 247 (error -11.5 against 9.1), the progress spread over X1's 16 frames. C6 fails the frozen primary score on all 3 (as every arm) and passes the secondary score on all 3. Median note cost $0.192.

## movas 0.4.1 re-run (2026-11-29, same approval)

Same design on `bench/tools/movas-0.4.1`. Template `templates/movas/tricky-empty-041`. The chain reference is `lean-runs/tricky-v041/ref-movas-1`: the 0.3.6 reference, copied from `lean-runs/tricky-v036/A-movas-1`, with MOVAS_HOME at the 0.4.1 copy. The header of the driver `tricky/v041.sh` calls it "phase 8's movas reference", which is wrong: that reference is gone (see the 0.3.6 re-run). Ports 5691-5693 and 5791-5793. Runs are in `lean-runs/tricky-v041`. The bench renders with `--final` ([render-final.md](render-final.md)).

- Void first attempt: every first cut and chain hit the account usage limit. The runs are set aside in `lean-runs/tricky-v041-void`, and none of their numbers count.
- First cuts (finished 2026-11-29): 3 of 3 PASS. Median $4.60, which is 106% of phase 8's Remotion median, a tie. Output tokens were 93.9k and wall 24.0 min. Wall is unpaired, measured while the 0.4.1 P7 batch ran and was scored beside it.
- Chains:
  - C1 to C5 pass 14 of 15. The miss is chain 3's C2, where `iris` fails, as chain 1's C2 did on 0.3.8.
  - C6 fails the frozen primary score on all 3, as on every arm. It passes the secondary score (`tricky/c6_secondary.py`) on 1 of 3: chains 1 and 3 fail rows `s9.t1` and `s9.t2` on strings and caption colour.
  - The median note cost is $0.20 over all 18 notes. No note hit a cap.
