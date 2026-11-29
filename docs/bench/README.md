# Benchmark evidence

This folder holds the evidence of a benchmark study that compared movas with Remotion, fframes, HyperFrames, GiveMotion, Helios, Revideo, Framefields and a plain-code control arm. This page is an index for a reader who wants to audit that evidence. It says what is here, what was frozen and how to check it, how the hash history fits together, what changed after freezing and why, and what is not public. The public summary of the results is [`docs/benchmarks.md`](../benchmarks.md).

## Overview

The study that ran is the lean study in `lean-study.md`. Line 3 of that file says it replaced the run plan of a fuller pre-registered harness. Its "Why lean" section says that plan ran no agent in three days. The phases, and where each record lives:

- **P1, first cuts.** Each arm made a first cut of the base film (`film-engine.md`, with `engine-facts.md`). Record: `lean-study.md`, "Phase 1". Prompts: `agents/a-first-cut-*.md`. Data: `results/runs.json`, `results/telemetry-phase1-3.json`. The parity frames of phase 2 are in `phase1-parity.png`.
- **P3, notes.** Notes N1 to N6 (`notes-engine.md`) at Sonnet low, n=3. Record: `lean-study.md`, "Phase 3". Prompts: `agents/note-*.md`. Data: `results/phase3-table.json`.
- **P4, render timing.** Full redraw, two incremental notes and a no-op render. Record: `lean-study.md`, "Phase 4" and the later "P4 re-run" sections. Data: `results/phase4*.json`, `results/phase4-table.txt`, `results/speed-encoder-times.txt`. Rule changes: `p4-matched-quality.md` (results in `p4-matched-quality-results.md`) and `render-final.md`.
- **P5, planted defects.** Six planted defects per arm, checked with each tool's own checks. Record: `lean-study.md`, "Phase 5". Data: `results/phase5-plants.json`, `results/phase5-scores.json`.
- **P7, cheap notes.** P3's notes for movas and Remotion at three cheaper model settings. Prereg: `cheap-notes-prereg.md`. Record: `cheap-notes-run.md`. Data: `results/phase7/`.
- **P8, tricky film.** A larger film and a six-note chain. Prereg: `tricky-prereg.md`. Spec: `film-tricky.md`, agent copy `film-tricky-agent.md`, notes `notes-tricky.md`. Record: `tricky-run.md`. Spec check: `tricky-consistency.md`. Prompts: `agents/tricky-*.md`. Data: `results/phase8/`.

`audit-0.4.0.md` is an independent audit of movas v0.2.2 to v0.4.0 against this study. Its verdict per phase decides how each result may be described. Read its "Verdict per phase" table before you read any figure. Other files here are diagnosis and planning notes (`diag-*.md`, `plan-*.md` and others).

## Frozen files

A hash file proves that a file is unchanged since its hash was taken. It does not prove when the hash was taken. Each prereg states its own freeze date in its text. In the original repository, `rubric.md` and `rubric.sha256` were first committed on 2026-11-22. The phase-7, phase-8 and engine-film files and their hash files were first committed on 2026-11-29, after their runs.

| File | Hash file | Path form in the hash file |
|---|---|---|
| `rubric.md` | `rubric.sha256` | bare filename |
| `cheap-notes-prereg.md` | `cheap-notes-prereg.sha256` | bare filename |
| `film-engine.md`, `notes-engine.md`, `engine-facts.md` | `engine.sha256` | repository root |
| `film-tricky.md`, `film-tricky-agent.md`, `notes-tricky.md`, `tricky-prereg.md` | `tricky-prereg.sha256` | repository root |
| `agents/tricky-a-*.md`, `agents/tricky-note-*.md` (18 prompts) | `tricky-prereg.sha256` | repository root |
| `p4-matched-quality.md` | none | not hashed |

`p4-matched-quality.md` has no hash file. Its text says it was recorded before any matched-quality measurement. Only the session record supports that claim. The audit (finding 8) notes that the file times cannot prove it, and its triage says the measuring agent later rewrote the file's Status line.

Every line in the hash files has the form `<sha256>  <path>`. `engine.sha256` also has two comment lines that start with `#`. Some lines in `tricky-prereg.sha256` name a folder and end with a note in brackets, such as `(tree)`. Those lines are not in `shasum` format, and the commands below skip them.

Run these commands from the repository root:

```sh
(cd docs/bench && shasum -a 256 -c rubric.sha256 cheap-notes-prereg.sha256)
grep '  docs/' docs/bench/engine.sha256 | shasum -a 256 -c
grep '  docs/' docs/bench/tricky-prereg.sha256 | shasum -a 256 -c
```

On 2026-11-29 these printed `OK` for all 27 files: 2, 3 and 22.

The other lines name files under `bench/`: 2 in `engine.sha256` and 37 in `tricky-prereg.sha256`. `bench/` is not published, so a public reader cannot check those lines against the files. Some harness scripts have public copies under `results/`. You can check those copies against the frozen hashes:

```sh
(cd docs/bench/results/phase8/harness && grep -E '  bench/tricky/[^ /]+$' ../../../tricky-prereg.sha256 | sed 's#  bench/tricky/#  #' | shasum -a 256 -c)
(cd docs/bench/results/phase7/harness && grep '  bench/lean/seatbelt_run.py$' ../../../tricky-prereg.sha256 | sed 's#  bench/lean/#  #' | shasum -a 256 -c)
(cd docs/bench/results/harness/engine && grep '  bench/engine/derive.py$' ../../../engine.sha256 | sed 's#  bench/engine/#  #' | shasum -a 256 -c)
```

On 2026-11-29 the first command printed `OK` for 9 scripts and `FAILED` for `chain.sh` and `rerender.sh`. Those two changed after the freeze; see the next sections. The second and third commands printed `OK`. The public `results/phase7/harness/telemetry.py` does not match the frozen `bench/lean/telemetry.py`. It is the phase-7 copy, and `tricky-run.md` records a telemetry fix on 2026-11-26, after phase 7.

The `(tree)` lines hash folders as sorted file hashes, hashed again (`tricky-run.md`, line 7). They are not git tree ids, so you cannot compare them with the provenance table below.

## Hash history of the rubric

The rubric was written for the full harness. Rule 1 of its section 8 says: a change is a dated amendment at the end of the file, it states its reason, it applies to every arm, and it leaves the old text in place. Three files cite three different hashes of it:

- `amendments-draft.md`, line 8, cites `31d3a1095fece978…`. That is the rubric as first committed (`126b710`), with no amendments.
- `brief.md`, line 5, cites `9965ad5637a17026…`. That is the rubric at `674ca78`, whose last amendment is A34. The text of that line names amendments A1 to A33 only, so the line's prose is one amendment behind its hash. `brief.md` is in the archive only.
- `rubric.sha256` holds `5cd5ceb094f7325e…`, the rubric at `2e70058`, after A40. The check above confirms it.

Every commit that changed `rubric.md` also wrote its new hash into `rubric.sha256`:

| Commit | Commit date | Last amendment | sha256 of `rubric.md` (prefix) |
|---|---|---|---|
| `126b710` | 2026-11-22 | none | `31d3a1095fece978` |
| `9f289e2` | 2026-11-22 | A28 | `8a791b267f399913` |
| `cea426b` | 2026-11-23 | A29 | `e9e1ff61921a93b0` |
| `791f0c6` | 2026-11-23 | A33 | `62f0d7d32ab15f94` |
| `674ca78` | 2026-11-23 | A34 | `9965ad5637a17026` |
| `640a03c` | 2026-11-23 | A36 | `0070d0dbd01ad3a4` |
| `0880e19` | 2026-11-24 | A37 | `8a15dae5dd5a0f3c` |
| `f05c49a` | 2026-11-24 | A38 | `4ab0f34d1d25898e` |
| `347aa42` | 2026-11-24 | A39 | `58697011b5e2a867` |
| `2e70058` | 2026-11-24 | A40 | `5cd5ceb094f7325e` |

The rubric dates A1 to A28 2026-11-22 and A29 to A40 2026-11-23. A40 says that it was made after the A39 gate results were seen. A reader with archive access can rebuild this table:

```sh
for c in $(git log --reverse --format=%h -- docs/bench/rubric.md); do echo "$c $(git show $c:docs/bench/rubric.md | shasum -a 256 | cut -c1-16)"; done
```

## Changed after freezing

- **`bench/tricky/rerender.sh` and `bench/tricky/chain.sh`** no longer match `tricky-prereg.sha256`. Amendment 2 (`tricky-run.md`, line 83) changed both during the chains. `rerender.sh` now kills a render that makes no progress for 30 minutes and runs it once more. `chain.sh` now resumes a note whose session already ran. The owner ruled that this applies to every arm.
- **`chain.sh` again** (`tricky-run.md`, line 137). For the movas 0.3.0 re-run, `chain.sh` reads `TRICKY_ROOT`, with the default unchanged. The public copy in `results/phase8/harness/` differs from the bench copy used for the re-runs only in that line.
- **`film-engine.md`, S4 basis line.** A comment in `engine.sha256` says the S4 basis line was corrected on 2026-11-24 to match the camera position and target. It says that no run used the old line.
- **P4 matched quality** (`p4-matched-quality.md`, 2026-11-28). P4's full render is also judged at matched encode quality. An arm may move its crf only, and both times are reported.
- **P4 `--final`** (`render-final.md`, 2026-11-29). From movas 0.4.0 on, every bench render that makes movas's scored file runs `./movas render --final` (x264 `veryfast` crf 13, H.264 High). The plain default became an iterate mode (`ultrafast` crf 10, Constrained Baseline), and timing it against the other arms' shipping encodes compared unlike outputs (audit findings 1 and 2). The 0.4.0 run of the default stays in the record as iterate mode only. With `--final`, movas's full render took 98% of fframes' time (a tie under the 80 to 120% band) and 24% of Remotion's.

Amendment records, one line each:

- Rubric A1 to A40 (`rubric.md`, "Amendments"): full-harness rules. The lean study uses some of them, for example A38, the Seatbelt profile.
- P7 A1 (`cheap-notes-run.md`): the launcher sources `.movasrc` after the environment, so `lean/run.sh` writes each run's port into the run copy's `.movasrc`.
- P7 A2: the template also runs `./movas save "baseline"` and a plain `./movas do` before agents start, so the first `do` does not report stale defects.
- P7 A3: two runs got Chrome's unsafe ports 5060 and 5061. They were moved to `void/`, kept unscored, and run again on ports 5200 and 5201.
- P8 amendment 1 (before any scored run): the spec pins the glyphs `plus.case` and `equal.case` in the S4 equation. The reference, scorer and calibration are unchanged.
- P8 telemetry fix (before any scored run): `lean/telemetry.py` sums usage over every result event of a session.
- P8 rule (owner, 2026-11-26): every fix to the scorer, telemetry, spec or harness is followed by a rescore of every run it can affect.
- P8 amendment 2: kill a hung bench render and retry it once, for every arm (the `rerender.sh` and `chain.sh` change above).
- P8 amendment 3: `chain-control-3/C1` lost its master to an outside SIGTERM. It was re-rendered once, alone, after all chains finished.
- P8 amendment 4 (post hoc): a secondary C6 score on the 17 scene-caption rows only. The frozen C6 result stays primary.

## What is not public

- **`bench/`.** It holds the run folders, the scorers, the reference renderer of P8, the frozen tool copies (`bench/tools/movas-*`) and the per-arm templates. The P8 scorer (`bench/tricky-score/`) has no public copy. The engine-film scripts in `results/harness/engine/` are copies of `bench/engine/`.
- **Agent transcripts.** The telemetry in `results/` was computed from them by `lean/telemetry.py`.
- **Renders.** Masters, references and re-encodes are not kept here. `results/phase7/sheets/` and `results/phase8/reads*/` hold the frame sheets and frame reads.
- **The unrun full-harness plan.** Its brief, harness design and build prompts are kept only in the private archive.

The main caveat is audit finding 3: most later movas gains come from movas-only reruns on the same films and notes, while every other arm stayed frozen at one round, so those gains are in-sample.

## Provenance

The frozen files and the run records cite commits and tags of the original repository. The original repository is now a private archive. It keeps every original commit and tag. The public repository starts at a new root commit, so these SHAs do not exist in it.

The table lists every cited string that resolves to a commit in `docs/**/*.md`, `CHANGELOG.md` and `README.md`, plus the release tags the records cite (`v0.1.0` to `v0.4.0`). Tree columns give the first 12 characters of `git rev-parse <commit>:<folder>`. A dash means the folder is absent.

| Commit | Author date | Tag | `tool` | `runtime` | `programs` |
|---|---|---|---|---|---|
| `46d3dfb` | 2026-11-03 | contained in v0.1.0 | `b63ba05070aa` | `8994586de9f3` | `29436cad7e2c` |
| `afdfc3d` | 2026-11-03 | contained in v0.1.0 | `05b25dcd947e` | `5dcd7f46ab4a` | `29436cad7e2c` |
| `ec7d14c` | 2026-11-08 | contained in v0.1.0 | `d1c3911d902d` | `386d354aa3af` | `29436cad7e2c` |
| `ad03b2b` | 2026-11-08 | contained in v0.1.0 | `09a98c783da5` | `e3eb40d26600` | `29436cad7e2c` |
| `17b9c82` | 2026-11-08 | contained in v0.1.0 | `09a98c783da5` | `e3eb40d26600` | `29436cad7e2c` |
| `da3593b` | 2026-11-08 | contained in v0.1.0 | `66af77859ba5` | `e3eb40d26600` | `29436cad7e2c` |
| `274f1f0` | 2026-11-08 | contained in v0.1.0 | `aa260e03be78` | `e3eb40d26600` | `29436cad7e2c` |
| `0cd7e1a` | 2026-11-08 | contained in v0.1.0 | `aa260e03be78` | `ac4d57e422b3` | `29436cad7e2c` |
| `8b2f0c3` | 2026-11-08 | contained in v0.1.0 | `24d85b8feadb` | `ac4d57e422b3` | `29436cad7e2c` |
| `dbbd39d` | 2026-11-08 | contained in v0.1.0 | `24d85b8feadb` | `ac4d57e422b3` | `29436cad7e2c` |
| `38c1b9c` | 2026-11-18 | contained in v0.1.0 | `e15a9536330f` | `bf9e7b6db62c` | `29436cad7e2c` |
| `5fddad0` | 2026-11-22 | v0.1.0 | `54ac660213c3` | `2345f6a7b410` | `29436cad7e2c` |
| `126b710` | 2026-11-22 | contained in v0.2.0 | `54ac660213c3` | `2345f6a7b410` | `29436cad7e2c` |
| `98b7f3d` | 2026-11-24 | contained in v0.2.0 | `54ac660213c3` | `2345f6a7b410` | `29436cad7e2c` |
| `e11777d` | 2026-11-24 | contained in v0.2.0 | `c3e4e3f643dd` | `451acffbd558` | `29436cad7e2c` |
| `6d0dce8` | 2026-11-24 | contained in v0.2.0 | `c3e4e3f643dd` | `f3cb5ffea228` | `29436cad7e2c` |
| `b57c017` | 2026-11-24 | contained in v0.2.0 | `7e2bc14bfa0e` | `f3cb5ffea228` | `29436cad7e2c` |
| `7a95f0d` | 2026-11-24 | contained in v0.2.0 | `21ba9789df4f` | `f3cb5ffea228` | `29436cad7e2c` |
| `7f9d170` | 2026-11-24 | contained in v0.2.0 | `2664234fc840` | `f3cb5ffea228` | `29436cad7e2c` |
| `5bf15e5` | 2026-11-24 | contained in v0.2.0 | `488d03b902c3` | `01034d8422dc` | `29436cad7e2c` |
| `00483eb` | 2026-11-24 | contained in v0.2.0 | `6e55a06bc711` | `01034d8422dc` | `29436cad7e2c` |
| `409fc8e` | 2026-11-24 | contained in v0.2.0 | `257e8c956cb2` | `01034d8422dc` | `29436cad7e2c` |
| `9f21cb3` | 2026-11-24 | contained in v0.2.0 | `1bd9671e4382` | `01034d8422dc` | `29436cad7e2c` |
| `a802b12` | 2026-11-24 | contained in v0.2.0 | `7f1569763509` | `ceeb8a68a3cb` | `29436cad7e2c` |
| `d9886cd` | 2026-11-24 | contained in v0.2.0 | `ecd150672825` | `f8f807008359` | `29436cad7e2c` |
| `210e013` | 2026-11-24 | contained in v0.2.0 | `0599b6ec2df6` | `c075058ec429` | `29436cad7e2c` |
| `5c2d641` | 2026-11-24 | contained in v0.2.0 | `efcb00a74045` | `c075058ec429` | `29436cad7e2c` |
| `1e25868` | 2026-11-25 | contained in v0.2.0 | `40d0748db5a5` | `b44d56523c27` | `29436cad7e2c` |
| `6bbe804` | 2026-11-25 | v0.2.0 | `40d0748db5a5` | `b44d56523c27` | `29436cad7e2c` |
| `a7e1793` | 2026-11-25 | v0.2.1 | `40d0748db5a5` | `17862f355abb` | `29436cad7e2c` |
| `3566965` | 2026-11-25 | contained in v0.2.2 | `40d0748db5a5` | `a651e54e18c5` | `29436cad7e2c` |
| `8d3fce2` | 2026-11-25 | v0.2.2 | `40d0748db5a5` | `a651e54e18c5` | `29436cad7e2c` |
| `a28ce44` | 2026-11-29 | v0.3.5 | `90176da4c4b4` | `4c7d3ce130ce` | `0930524c393f` |
| `832568a` | 2026-11-29 | v0.3.6 | `7f1b9fcc9089` | `e3bf48a9c08f` | `0930524c393f` |
| `4dc2818` | 2026-11-29 | v0.3.8 | `e3f3e3fbbfd1` | `ff6fef7ad3e5` | `0930524c393f` |
| `517cfee` | 2026-11-29 | contained in v0.4.0 | `797687675248` | `19f21f50bbb7` | `0930524c393f` |
| `95b7edd` | 2026-11-29 | v0.4.0 | `797687675248` | `19f21f50bbb7` | `0930524c393f` |

"Contained in" names the first release tag that contains the commit. The six tag rows without a cited SHA (`6bbe804`, `a7e1793`, `a28ce44`, `832568a`, `4dc2818`, `95b7edd`) are cited by tag name only.

A reader with archive access can match every row with `git rev-parse <commit>:tool` and the same for `runtime` and `programs`. A reader with only the public repository can run the same commands on the public release and compare the result with the last row, `v0.4.0`. The public release is 0.4.1. On 2026-11-29 the 0.4.1 candidate's `programs` tree equalled the `v0.4.0` row. Its `tool` and `runtime` trees differed, because 0.4.1 changes six files there (see `CHANGELOG.md`, 0.4.1). The bench's frozen tool copies are 0.4.0 and earlier; the audit found that `bench/tools/movas-{0.3.5,0.3.6,0.3.8,0.4.0}` equal their tags.

## Layout

- `agents/`: the agent prompts of the lean study, one file per arm and task (`a-first-cut-*`, `note-*`, `tricky-a-*`, `tricky-note-*`).
- `results/`: the raw numbers, tables, frame sheets and frame reads of each phase, and public copies of harness scripts (`results/harness/`, `results/phase7/harness/`, `results/phase8/harness/`).
- `tricky-consistency/`: the scripts behind `tricky-consistency.md`, which rechecked the derived numbers of `film-tricky.md`.

The full-harness plan that never ran (its brief, harness design, integration notes, build prompts and scripts), with its security audits of each tool and its review diffs, is kept only in the private archive.
