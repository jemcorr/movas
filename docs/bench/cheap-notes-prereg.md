# Pre-registration: phase 7, cheap notes (movas against Remotion on cheaper model settings)

Status: approved and frozen, 2026-11-24. The owner's words, relayed by the coordinating session: "Pre-approved". The approval covers this file as drafted, including the 108 runs and the Seatbelt read-deny over all of `bench/lean-runs`. Its sha256 is in `cheap-notes-prereg.sha256`. The run record and any amendment, each with its date and reason, go in `cheap-notes-run.md`; an amendment is written before the data it affects is read. Nothing runs until the fix batch is verified (section 2).

## 1. Question and hypotheses

Phase 3 (Sonnet low, n=3) had movas at 18/18 correct, the same as Remotion, at 127% of Remotion's median output tokens (118% without the 4 port-clash runs) and 204% of its median wall. The owner's hypothesis: with the fix batch in, movas keeps Remotion's correctness on a cheaper model and effort, for fewer dollars and output tokens than Remotion.

- H1 (Design A, same setting). At Haiku low, movas is correct on at least as many runs as Remotion, and its median dollars and median output tokens are each below 80% of Remotion's.
- H2 (Design B, each arm's cheapest 18/18). movas's cheapest setting with 18/18 correct is the same as Remotion's or cheaper, and at that setting its median dollars are below 80% of Remotion's median dollars at Remotion's cheapest 18/18 setting.
- Reported either way: whether the cost gap of phase 3 (movas above Remotion) is still there at Sonnet low after the fixes, and which command families account for it.

What would count against the hypothesis: movas below Remotion in correct runs at any shared setting, or movas dollars or output tokens above 120% of Remotion's at the setting where both are 18/18.

## 2. Prerequisites (each must hold before the first agent run)

1. The fix batch is in and verified. At least `docs/bench/plan-fixes.md` items 1 (`purity` on identical chunks) and 2 (port clash) must be in, with each item's own Verify steps passed. The coordinating session says when; the commit goes in `cheap-notes-run.md`. If the batch also carries the other `plan-fixes.md` and `plan-improvements.md` items, list each one there too. Those items are scored as part of "movas", not apart.
2. The bench install is refreshed from that commit. `bench/tools/movas` is a `git archive` copy of commit `126b710` (2026-11-22), not the working tree, so the fixes do not reach the bench on their own. The refresh steps, in order:
   1. Move the old install aside: rename `bench/tools/movas` to `bench/tools/movas.p3`.
   2. Run `git archive <commit>` into a new `bench/tools/movas`, then delete its `docs/`.
   3. Copy `vendor/`, `deno-dir/`, `chrome-no-sandbox` and `setup-home/` back in from `movas.p3`.
   4. Record the new install's `VERSION`, commit and the sha256 of each of `tool/`, `runtime/` and `programs/` in `cheap-notes-run.md`.
3. The movas reference is still the reference.
   1. Re-render `templates/movas/ref` untouched with `templates/movas/render.sh` and the refreshed install. Compare the result with the phase 3 reference master: U must pass and SSIM must be 1.000.
   2. Then run plain `./movas do` and `./movas doctor --freeze` in the template. A changed defect key (plan-fixes item 5) must not show up as a NEW DEFECT on an agent's first `do`. The lock must name the new install.
   3. Confirm `./movas report` on the template prints `0 new`.
   4. If the picture changed, stop. Re-score the reference with `engine/score.py`, replace the movas T1 calibration with that score, record it in `cheap-notes-run.md`, and ask the owner before going on.
4. Remotion's template is unchanged since phase 3 (its `ref/out/master.mp4` sha256 equals the phase 3 one).
5. One smoke call per model setting, not scored, checks that the CLI takes `--model claude-haiku-5-5 --effort medium` and `--effort low`. The smoke's `stream.jsonl` must name `claude-haiku-5-5` in `modelUsage`. If Haiku does not take an effort level, stop and ask.
6. One movas smoke run of N1 at Haiku low through `lean/cheap.sh`, then deleted, not scored. It confirms three things: `MOVAS_PORT` reaches the agent's shell and the re-render, the sandbox denies reads of `lean-runs/` outside the run, and `telemetry.json` fills every field.

## 3. Design

Cards N1 to N6 of `docs/bench/notes-engine.md`, unchanged: wording, caps (10 min, 50,000 output tokens), locked lists and windows. Arms: movas and Remotion. n=3 per card and setting.

| Setting | Model | Effort | Runs |
|---|---|---|---|
| sonnet-low | `claude-sonnet-5-5` | low | 36 |
| haiku-medium | `claude-haiku-5-5` | medium | 36 |
| haiku-low | `claude-haiku-5-5` | low | 36 |

- Design A is the haiku-low row (36 runs), both arms at the same setting.
- Design B walks each arm down the rows in order: sonnet-low, then haiku-medium, then haiku-low. The walk stops at the first row below 18/18. The arm's "cheapest 18/18 setting" is the last row before the stop. If an arm is below 18/18 at sonnet-low, it has none; this is reported as is.
- All three rows run in one batch, 108 runs, though Design B alone could stop early. Reason: one batch shares one machine state and one install, and the rows interleave in time, so a drift over the session hits every row alike. A row that a walk-down would have skipped is reported as data, never as a cheapest setting. The extra rows cost about $5 to $10 (estimate from phase 3's $0.08 to $0.20 per Sonnet run).
- Sonnet low is re-run, not reused from phase 3, because the movas tool changed. Phase 3 stays on file as the before-fix baseline.
- Order: rep-major. Inside a rep, the 36 (setting, arm, card) jobs are shuffled with seed 70 + rep. Six jobs run at a time, as in phase 3. Every movas job gets its own port, `MOVAS_PORT` = 5000 + job index, for the agent's shell and for the re-render. The environment wins over `.movasrc`.
- Each run: `lean/run.sh` with `BENCH_MODEL`, `BENCH_EFFORT` and `LEAN_RUNS=bench/lean-runs/cheap/<setting>`, then `lean/rerender.sh`. The prompt comes from `docs/bench/agents/note-<arm>.md`, the same files as phase 3. Every Bash command runs in the run's Seatbelt profile (`lean/seatbelt_run.py`), whose read-deny now covers all of `bench/lean-runs`, not only the run's parent folder. Driver: `bench/lean/cheap.sh run`.
- No other condition changes from phase 3: the prompt wrapper, tools, disallowed tools, caps, re-render script and scorer stay the same.

## 4. Scoring (fixed before any run)

- Correct: exactly as `bench/lean/table3.py`. The card's checks, U against `templates/<arm>/ref` and the base rules must pass. Two kinds of failing read are exempt: the reads in `NOTE_EXEMPT`, and the T1 reads that already fail on the arm's reference (calibration from `lean-runs/A-<arm>-1/score.json`). Scorer: `engine/score.py --card <card> --ref templates/<arm>/ref/out/master.mp4`, as `lean/score3.sh`.
- Eye check, as phase 3: the analyst reads a frame of the changed span for every run, on one sheet per setting and card. A run that the scorer fails on OCR alone, but that reads correct on screen, is written to `lean-runs/cheap/eye.json` with the frame and the reason. So is a run that passes the scorer but reads wrong. Both counts are reported.
- Report truth: `STATUS: DONE` in REPORT.md against correct.
- Figures: each arm's share of Remotion's median at the same setting (Design A and the per-setting rows). For Design B, movas at its cheapest 18/18 setting against Remotion at Remotion's cheapest 18/18 setting. Never "Nx". A share within 80 to 120% is a tie. n=3 per card sees large gaps only.
- Primary measures: correct runs, median dollars (`total_cost_usd` of the run's result event, list prices), median output tokens. Secondary measures: median wall, model time, tool time, peak context, tool calls.

## 5. Telemetry (`bench/lean/telemetry.py`, per run, both arms)

From each run's `stream.jsonl`, written to `<run>/telemetry.json`. Tested on the 36 phase 3 movas and Remotion runs before this file was written: replayed through `table_cheap.py`, they give table3's figures (18/18 each; movas output tokens 127%, wall 204%, peak context 92%), and movas dollars at 126% of Remotion's ($0.126 against $0.100 median). The same replay puts movas tool time at 213% of Remotion's and model time at 130%. `purity` is the largest family, a median 19 s and 2 calls per movas run, and 10 of 18 movas runs spent calls on a reported fault (Remotion: 1 of 18).

- Money and tokens: dollars, input, cache-read, cache-write, output and thinking tokens, peak context (the largest input + cache-read + cache-write of one assistant message).
- Turns: assistant messages, the result's `num_turns`, tool calls, tool errors (`is_error` results).
- Time: wall (`wall_s.txt`) splits into model time (the result's `duration_api_ms`), tool time (the union of every tool call's interval, from the assistant event carrying the `tool_use` to the user event carrying its result) and the rest (startup, hooks, gaps).
- Per command family: calls, seconds, errors. A Bash command is put in the first family whose pattern it matches, in this order. movas families: purity, render, film, report, check (`check`, `verify`, `doctor`), look, do (`do`, `undo`), brief (`brief`, `help`). Remotion families: render (`remotion render` or `still`), tsc, lint. Both arms: wait (`sleep`); files (Read, Edit, Write, Grep, Glob, and Bash `cat`, `ls`, `grep`, `sed` and similar); other. A family's seconds sum each call's own interval. Parallel calls count in full in each family, so family seconds can add up to more than tool time.
- Fault calls: the calls whose command or result (first 4,000 characters) matches the fault named in REPORT.md's FAULTS line. The match uses that line's distinctive words: words of 5 letters or more that are not in a stop list (which includes the arm and tool names) and not in the card's wording. Known signatures are added when the line names their class (`purity`, a port clash). This is a heuristic. The analyst checks every run with a non-empty FAULTS line and may override it in `<run>/faults.json` with a pattern and a reason; each override is listed in the results.
- Done against correct, and whether the run hit a cap.

Reported per setting, both arms: medians, and movas as a share of Remotion's median, overall and per card (dollars and output tokens). A short "where movas spends more" breakdown: median seconds and calls per family against Remotion's, and median fault calls. A cost gap then points at a family, not at "movas" in general. Each claim about a cause there is a correlation across runs, not a measured per-call cost, unless it is a per-call time.

## 6. Known threats

- In-sample cards. The fix batch was planned from these same N1 to N6 runs (`plan-improvements.md` items 1, 3 and 4 target N3, N2 and N4 by name). A gain on N1 to N6 is therefore an in-sample gain. It does not show that movas is cheaper on notes it was not tuned to. A held-out set would need new cards with the same exactness, written and scored on both references before the run. This file leaves them out unless the owner adds them.
- One film, one machine, one session. Parallel runs share the machine; wall times are compared only within this batch, never with phase 3.
- Dollars come from the CLI's list-price `total_cost_usd`. Prices are those of 2026-11-24.
- Haiku's results may hinge on the prompt wrapper, which was written for Sonnet and Opus. It is not changed for Haiku, on purpose: that would change a test condition.

## 7. Outputs

- `bench/lean-runs/cheap/<setting>/<card>-<arm>-<rep>/` per run: `stream.jsonl`, `score.json`, `metrics.json`, `telemetry.json` and the rest, as phase 3.
- `bench/lean/table_cheap.py` writes `lean-runs/cheap/table.json` and prints the tables. The table "Phase 7: cheap notes" is added to `docs/bench/lean-study.md`: correct runs, median output tokens, median dollars and median wall, each as a share of Remotion, per setting, plus Design B and the spend breakdown.
- Raw numbers go to `docs/bench/results/phase7/` the way `bench/lean/archive.py` does: `runs.json` (telemetry and score summary per run), `table.json`, and a copy of the harness files (`lean/cheap.sh`, `lean/telemetry.py`, `lean/table_cheap.py`, `lean/run.sh`, `lean/seatbelt_run.py`).

## Sonnet-low baseline (phase 3 before the fixes, telemetry read 2026-11-24)

`bench/lean/telemetry_baseline.py` ran `telemetry.py` read-only over the 152 phase 1 and phase 3 runs (`A-*-1`, `N1..N6-*-1..3`). Per-run fields are in `docs/bench/results/telemetry-phase1-3.json`. Correct comes from `table3.py`. Shares are of Remotion's median. The Remotion row gives its medians: dollars, output tokens, seconds and calls.

| Arm | Correct | Dollars | Output tokens | Wall | Model time | Tool time | Tool calls | Runs with fault calls |
|---|---|---|---|---|---|---|---|---|
| Remotion (control) | 18/18 | $0.100 | 1,858 | 42 s | 22 s | 20 s | 8 | 1/18 |
| movas | 18/18 | 126% | 127% | 204% | 130% | 213% | 133% | 10/18 |
| GiveMotion | 18/18 | 113% (tie) | 105% (tie) | 176% | 103% (tie) | 252% | 93% (tie) | 0/18 |
| HyperFrames | 17/18 | 135% | 96% (tie) | 243% | 85% (tie) | 406% | 87% (tie) | 0/18 |
| Framefields | 17/18 | 121% | 103% (tie) | 298% | 103% (tie) | 515% | 107% (tie) | 1/18 |
| Helios | 17/18 | 98% (tie) | 101% (tie) | 257% | 97% (tie) | 431% | 93% (tie) | 3/18 |
| fframes | 18/18 | 137% | 126% | 171% | 113% (tie) | 199% | 120% (tie) | 2/18 |
| Revideo | 17/18 | 104% (tie) | 102% (tie) | 338% | 104% (tie) | 552% | 93% (tie) | 4/18 |

Where movas spends more (medians per run): `purity` 19 s in 2 calls; `do` 8 s in 2 calls; `brief` 1 s; file work 1 s in 4 calls. Remotion's median run spends 14 s on renders (2 calls), 5 s on `tsc` (2 calls) and 2 s on file work. In 10 of 18 movas runs, calls went to a fault the agent reported; in 9 of those runs the fault was the false `purity` failure. Model time sits at 130% of Remotion's, so the dollar gap is not only tool waiting: movas agents also write more.

What the old transcripts lack: no field is missing on any of the 152 runs. Every run has a result event with `duration_api_ms`, every tool call has both timestamps, and every run has `wall_s.txt`. Two limits hold for all runs, old and new alike. First, event timestamps are set when the CLI writes the event, so a tool call's interval also holds the Seatbelt hook and the permission time. Second, `rest_s` (wall minus model minus tool) absorbs startup and any overlap. Fault calls on these runs come from the automatic matcher only; nobody has checked them by hand.
