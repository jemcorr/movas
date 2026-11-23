# Integration pass: shared brief (2026-11-23)

Four agents fix the benchmark scripts in parallel. Each owns a disjoint set of files. Read this whole file, then your own section.

## Inputs every agent reads
- `bench/log/integration-todo.md`: 44+ items logged by the Haiku builders. Each item names its script.
- `docs/bench/capture-audit.md`: what the single benchmark pass must record (it runs once; results will become public material for movas, so raw data must be kept, not only derived numbers).
- `docs/bench/rubric.md` (frozen; amendments A1 to A34 are part of it), `docs/bench/brief.md`, `docs/bench/harness.md`: the contract. When a script disagrees with the rubric, the rubric wins. When brief or harness disagrees with the rubric, the rubric wins.
- The scripts in `bench/scripts/` and their spec prompts in `docs/bench/agents/build-S<nn>-*.md`.

## Owner rulings for this pass
1. `claude` is removed from the busy-process list of the machine gate (`benchlib/machine.py`). Load average and the other busy processes still gate. The driver's own ancestors stay excluded.
2. Note N4: the rubric's U rule (2 low frames per scene allowed) governs, not the note card's "on every frame".
3. Loudness tolerances follow the rubric and film spec F1/F4 (1.0 LU, -1.0 dBTP), not the 0.1 LU / -1.5 dBTP in the S01 spec.
4. Keep raw data. Never keep only a median, a pass flag or a share when the samples, the measured value or the inputs can be kept. Never `rmtree`, overwrite or truncate a record; move superseded records aside with a suffix. Deletion, where unavoidable, uses `/usr/bin/trash`.
5. Clones of templates and trees use APFS clones (`cp -c`) where the script copies.
6. Decision rules of rubric section 6 do not change. You change how data is captured and scored correctly, not what decides.

## Rules
- Edit only the files your section owns. If a fix needs a change in a file you do not own, write it under "Requests to other owners" in your notes file and work around it in your own file only if the workaround is harmless.
- Do not edit `docs/bench/rubric.md`, `brief.md` or `harness.md`. Write every doc change the fix needs into your notes file: `docs/bench/integration-notes-<your letter>.md`, as exact text to add or replace, with the section.
- Keep every self-test passing, and add a pass case and a fail case for each fix. Run your scripts' self-tests at the end, then the shared library's (`uv run benchlib/selftest.py --self-test`).
- Environment: run uv from `bench/scripts/` with `UV_CACHE_DIR=/Users/eduardocorrea/git/movas/bench/tools/_scorer/uv-cache` and `TESSDATA_PREFIX=/Users/eduardocorrea/git/movas/bench/tools/_scorer/tessdata`. Install nothing. Use no network. Run no video tool under test, no `srt`, no `claude` and no agent session: mock them.
- Do not commit. Do not touch `bench/scripts/testdata/` of scripts you do not own.
- Mark each item of `integration-todo.md` you close in your notes file (quote it, then say what you did). Do not edit the todo file itself.

## Ownership

### A: scoring correctness (Opus)
Files: `score_base.py` (S09), `score_note.py` (S10), `score_first_cut.py` (S11), `score_flex.py` (S12), `measure_boxes.py` (S13), `calibrate.py` (S14), `quality.py` (S16), `plants.py` (S17), and in the shared library `benchlib/spec.py`, `benchlib/media.py`, `benchlib/audio.py`, `benchlib/ocr.py`, `benchlib/vis.py`, `benchlib/chat.py`.
Scope: every HIGH item (notes scored wrong on correct work: F1, N8, N3/N5 timing, N4 per ruling 2), the time-to-frame float bug everywhere (use exact rational arithmetic), a public lag function in `benchlib/audio.py`, the output-shape reconciliation between S09 and its callers S10, S11, S14 (one documented result schema), the plate/shade risk, S12's J6 element ids (find them in the film spec), S13 and S17 gaps, S16's thread label and the 98.9 VMAF on identical inputs (find the cause), and every capture-audit item about raw scoring data (per-frame VMAF, SSIM, OCR and sampled frames kept).

### B: run and render records (Opus)
Files: `run_agent.py` (S05), `metrics.py` (S07), `score_render.py` (S08), `bench_render.py` (S15), `determinism.py` (S18), `blind.py` (S19), `seal_ids.py` (S20), `gate_gpu.py` (S23), `schedule.py` (S24), and in the shared library `benchlib/machine.py`, `benchlib/record.py`, `benchlib/stream.py`, `benchlib/sandbox.py`, `benchlib/lock.py`.
Scope: one `artifacts.json` schema used by every writer and by S21; the gate-row format shared by S03, S05, S15, S23 (`time` vs `date`, rounds per A34 with a 3-round mode command); rerun ids `<id>.2`; F1 tree names and the N1 scorer master; hand-back detection shared by S05 and S07; F1 tokens and peak; tool-results copied into the run record; template diff kept and `empty/` not trashed; G0 recorded; CPU time, peak RSS, load trace and before/after machine state for every render and run; hardware model, ffmpeg and x264 build, `uv.lock` hash; review session start and end times; a disk gate before each run (stop when free space is under a threshold you set from the capture audit's estimate); the account-mode list cap; the lost-for-good items of the capture audit (gate state, re-gate `rmtree`); S18's machine gate; S19's gate manifest producer; S20's H/K arm source and named paths; ruling 1.

### C: report (Opus), starts after A and B finish
Files: `report.py` (S21) only. It is launched separately.

### D: mechanical (Sonnet)
Files: `build_assets.py` (S01), `freeze.py` (S02), `smoke.py` (S03), `prepare.py` (S04), `order.py` (S06), `check_prompts.py` (S22), `provision.py` (S25), and `benchlib/__init__.py`.
Scope: S01's five items (rulings 3; `say` flag; 16-bit clipping headroom; `assets-variants` outside the film markers, which is a brief fix to request; the s5.wall pin, which may need a request to A for `benchlib/spec.py`); S03's account-mode home test (create a file, check the write is refused elsewhere, trash it) and its gate-row reader (follow B's format: read B's notes when it exists, else request); S04's setup-phase allowRead conflict (allow `templates/` and `skills/` in setup, deny them in test runs) and its warm stub left explicit; S25's teardown (the brew uninstall becomes its own explicit subcommand, never a default) and template tree hash; any remaining item of the todo list for these files.
