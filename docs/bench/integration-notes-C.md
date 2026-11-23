# Integration notes, agent C (S21 report.py)

Scope: `bench/scripts/report.py` and its test data `bench/scripts/testdata/S21/`. No other file was edited. Nothing was committed. The old test data folder was moved to the Trash with `/usr/bin/trash`; the self-test does the same on every run (no `rmtree`).

## Todo items closed

Quoted from `bench/log/integration-todo.md`:

> S21 report.py is PARTIAL: missing section 6 rule results, report tables, blocks G/H/I/K, sandbox note, candidate 8 read, scope marks, list-price table. Needs a second build pass (Sonnet or Opus, since it computes the decisions). Also: score.json writer does not exist yet (assumed fields correct/pass/tool_only).

Closed:

- Section 6: every rule in 6.1 (the expected-direction table with the surprise column), 6.2 (claims 1 to 9; claim 3 per other arm, claim 9 per other arm), 6.3 (candidates 1 to 10), 6.4 (each row), 6.5 (B1 to B7 and the browser ruling).
- Report tables: blocks A, C, D, E (Sonnet low, A31), F (with the F1 apart table, A17), J (A32), G, H, I, K, pooled counts (2.3, A11), scope slips (A10, A24), human review sessions 1 to 4, extra runs read (A30), list price (not billed), usage windows (A23), sources and inputs not measured.
- The sandbox note (A25, A33): it prints the A33/A34 measured shares and the chosen mode, and "sandbox-sensitive" when two arms' shares differ by more than 10 points. Account mode prints the shares and no note.
- Candidate 8 reads `candidate8_readable` (A3).
- Scope marks are read from `docs/bench/scope-marks.csv` (see "Requests" below; the file was not created).
- The list-price table is printed once, headed "List price, not billed".
- The `score.json` assumption is gone. Correctness comes from the opened sealed tables: S10 `correct` (blocks C, D, F1), S12 `pass` plus the "tool only" mark (block J), and `score/first_cut.json` `watchable.pass` plus 6 scenes done (block A). Block E is "not measured" until session 3 counts exist.
- The capture-audit gap is closed in the reader: "The file holding the 'tool only' marks is not named in any script." `report.py` now reads `docs/bench/tool-only-marks.csv`. The doc text is requested below.
- Raw paths: `runs.csv` gives every counted unit its `run.json`, `metrics.json`, `artifacts.json` and the sealed-row source (`<file>#<arm>/<label>`). `report.md` says so in its Records section. Superseded folders (any name that is not a run id), reruns `<id>.2` to `.9`, carriers and apart runs are listed in their own table, never hidden. Two counted runs of one replicate stop the run with exit 2 (7.3), except an A23 N1 carrier.
- Missing data prints "not measured (<reason>)" through a three-valued logic. A rule with an unknown condition never prints pass or zero.
- Session 4 prints "Counts without the rule: not measured (owner decision pending)."
- `triggers` writes the JSON list that `order.py extra --triggers` reads, and `j-split` writes the object that `order.py third --split` reads. The self-test reads both back through `order.py`.

## Choices made here (owner review requested)

1. Exact percentages are compared against thresholds; whole percentages are printed.
2. A confirm condition that says "lower" also needs a 2.1 call, not only a share under the band.
3. B5: block C counts as "called" only when the call holds on all 4 notes.
4. Claim 8: the cue error is the maximum over H1 and H2.
5. Claims 2 and 5 read the full command set. S17 scores sets, not single commands, so `./movas film` cannot be isolated.
6. Claims 5 and 6 and candidate 2 need per-class and per-command false-flag counts, which S17 does not write. They are decided only when the totals bound the answer; otherwise they print "not measured".
7. Block A "correct" = `watchable.pass` and 6 scenes done.
8. Block E correctness = session 3 counts. Until they exist, block E correctness is "not measured".
9. An unreliable note (4.6 session 4 audit fails) makes every rule that reads that note "inconclusive (script rule of <note> unreliable, rubric 4.6)".
10. `report` reads triggers on replicates 1 to 3 first, then reads the fired pairs on replicates 1 to 6 (A30). When the order file's `extra` entry lists other arms than the pairs read here, the report adds an "Order file check" section.
11. Every output file is written once. An existing file is moved aside with `benchlib.supersede` before the new one is written.

## Requested doc text

### Harness, S21 command lines (owner: harness)

Replace the S21 command lines with:

```
uv run report.py verify-artifacts --records $BENCH --out $BENCH/report/artifacts-check.json
uv run report.py triggers --round R1 --out $BENCH/report/triggers.json [--fframes-b4-b6 auto|met|not-met]
uv run report.py j-split --round R1 --out $BENCH/report/j-split.json
uv run report.py counts --round R1 --out $BENCH/report/counts.json
uv run report.py report --round R1 --artifacts $BENCH/report/artifacts-check.json --out-dir $BENCH/report/R1
```

Add: "`triggers` also writes `<out stem>.rows.json` (every A30 row read, with its status). `j-split` also writes `<out stem>.detail.json` (score per task and arm). `report` writes `report.md`, `report.json` and one CSV per table; `runs.csv` links each unit to its raw records. An existing output file is moved aside, never overwritten."

### Brief or rubric 7.4, new input files (owner: brief)

Add these rows to the list of analyst files:

- "`docs/bench/scope-marks.csv`: columns `run_id,call_id,command,mark`; `mark` is one of `read`, `write`, `network`, `none` (A10, A24). One row per Bash call the analyst marks. S21 reads it."
- "`docs/bench/report-true.csv`: columns `run_id,part,mark`; `part` is `main` or `f1`; `mark` is `true` or `false`. The analyst's report-true mark (2.3)."
- "`docs/bench/tool-only-marks.csv`: columns `run_id,mark`; `mark` is `tool only` or `outside step`. The block J mark (A32)."
- "`$BENCH/log/calibration-block-a.json`: the S14 `block-a` output (`arms.<arm>.dead_stretches`, `candidate8_readable`, `t1_mode`). S21 reads it for A3."
- "`$BENCH/calibration/<arm>/calibration.json`: the B6 calibration record per arm."

`scope-marks.csv` was not created: no doc defines its rows before the runs exist.

## Requests to other owners

- A (S17 `plants.py`): write per-class and per-command false-flag counts in `summary` (for example `false_flags_by_class{full,note_loop}` and `false_flags_by_command`). Claims 5 and 6 and candidate 2 need them.
- A (S10): write T3 results for N3 to N5 in `s09.results`, so the claim 8 T3 count reads all 9 notes.
- B (S15 `bench_render.py`): add `redraw_frames_s4` to each G3 row.json. Claim 7 needs it; until then claim 7 prints "not measured".
- Owner of claim 4: record which written rule caught each plant. S17 does not attribute a catch to a rule.
- Owner of block J: record whether a J score of 1 came from a hand build. The records do not say, so J scores read only 0 or 2 from the tool-only mark.

## Still open

- Session 4 "without the rule" count: owner decision pending. The report prints it as not measured.
- Claim 4 rule attribution, the J hand-build flag, `redraw_frames_s4`, and per-class false flags (requests above).
- The self-test uses synthetic records only. No real round has run through `report`.

## Self-test results (2026-11-23)

- `uv run report.py --self-test`: 35 checks, 35 PASS, exit 0. `report.py` is 3,098 lines.
- `uv run benchlib/selftest.py --self-test`: 42 of 42 checks passed, exit 0.

Doc changes merged into brief.md/harness.md on 2026-11-23: harness.md S21 output-file sentence. Not applied: the S21 command-line replace (no command lines in harness.md), the new analyst input files (no list exists in brief.md; rubric 7.4 not edited).
