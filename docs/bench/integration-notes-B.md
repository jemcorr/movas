# Integration notes B: run and render records (2026-11-23)

Owner: agent B. Files: `run_agent.py` (S05), `metrics.py` (S07), `score_render.py` (S08), `bench_render.py` (S15), `determinism.py` (S18), `blind.py` (S19), `seal_ids.py` (S20), `gate_gpu.py` (S23), `schedule.py` (S24), `benchlib/machine.py`, `benchlib/record.py`, `benchlib/stream.py`, `benchlib/sandbox.py`, `benchlib/lock.py`.

## Shared formats (agents C and D read these)

### `artifacts.json`

One schema for every writer (S05, S08, S15, S16, S17, S18, any later one) and for every reader (`report.py verify-artifacts`, `provision.py teardown`).

```json
{
  "schema": 1,
  "files": [
    {"path": "/abs/resolved/path", "size": 123, "sha256": "64 hex", "kind": "tree", "writer": "S05", "time": "2026-11-23T09:00:00Z"}
  ]
}
```

- `path` is absolute and resolved. `size` is bytes. `sha256` is the hex digest of the whole file. These three are the only keys a verifier needs.
- `kind` is one of: `tree`, `tree-f1`, `session`, `session-f1`, `session-file` (a file of the session folder, full tool results), `agent-output` (a file the task asked the agent for, copied out of `work/`), `scorer-master` (S08), `render-output` (S15, S18, S17), `render-log`, `lossless-ref` (block H), `probe`.
- `writer` is the script id (`S05`, `S08`, ...). `time` is UTC, ISO 8601, seconds, `Z`.
- Write with `benchlib.record.add_artifacts(folder, [(path, kind), ...], writer)`. It adds entries by path. The same path with the same SHA-256 is left as it is. The same path with another SHA-256 raises `ValueError`: a recorded file never changes; the writer moves the old file aside first with `benchlib.record.keep_aside(path)` (rule 4) and records the new one.
- Where they live: `runs/<run id>/artifacts.json` (S05 then S08), `render/<block>/<arm>/<...>/artifacts.json` (S15, S18, the H render step), `plants/<arm>/<plant>/a<n>/artifacts.json` (S17, owner A).
- A reader reads `files` and nothing else. The old shapes (`{"tree.tar": {...}}`, `{"artifacts": [...]}`) are gone; `record.load_artifacts` still reads them so that a half-migrated test folder fails loudly in `verify-artifacts` instead of silently.

### Gate rows: `log/gate-gpu.json`

A JSON list of rows (readers also accept `{"rows": [...]}`; writers write the list). Rows are only appended, never edited.

```json
{
  "arm": "movas",
  "time": "2026-11-23T09:00:00Z",
  "kind": "gate",
  "mode": "sandbox",
  "pass": true,
  "rules": [{"rule": "G-d", "pass": true, "expected": "...", "detail": "",
             "measured": {"session": {"rounds": [{"round": 1, "order": "inside-first", "inside": 3.1, "outside": 3.0}],
                                      "median_pct": 103.3},
                          "srt": {"rounds": [...], "median_pct": 106.7}}}],
  "shares": {"session": 103, "srt": 107},
  "legs": {"r1": {"session": {...}, "srt": {...}, "outside": {...}}},
  "hashes": {"cli_version": "", "macos_version": "", "arm_json": "", "settings": ""},
  "settings_path": "/abs/runs/GATE-movas-1/settings.json",
  "run_folder": "/abs/runs/GATE-movas-1",
  "gate_folder": "/abs/gate/movas/20261123T090000Z",
  "account_files": []
}
```

- `time` is the only time key: UTC, ISO 8601, seconds, `Z`, the start of the gate. No row has `date`. Newest means the largest `time`.
- `kind` is `gate` (`gate_gpu.py run <arm>`: one round) or `mode` (`gate_gpu.py mode <arm>`: the three time-paired rounds of A34, inside first in rounds 1 and 3, outside first in round 2). A `mode` row also carries every rule G-a to G-e, so it is a full gate row too.
- G-d `measured` is per leg (`session`, `srt`); each leg holds `rounds` (one per round, with `inside` and `outside` wall seconds) and `median_pct` (the median of the round shares, exact). G-d passes when every leg's median is at most 125% (A25). `shares` holds the same medians rounded half up to whole percent.
- A33 and A34 mode decision (S03, `smoke.py mode`): for each of movas and Remotion, read the newest row with `kind == "mode"`; each leg's `rounds` has 3 entries; the share is `100 * inside / outside` per round and the median decides. Rows of kind `gate` are never read by the mode decision.
- Currency (S05, S24): `gate_gpu.py status <arm>` exits 0 only when the arm's newest row (any kind) passed and its four hashes are current. S05 calls it before each launch; S24 before each group.
- Raw leg output is kept per row under `gate/<arm>/<time stamp>/r<n>/<leg>/` (stamp is `time` without `-` and `:`). Nothing under `gate/` is deleted on a re-gate.

### Render record (`row.json`, `score/row.json`, determinism rows)

Every scripted render (S08, S15, S18; S17 by request to A) goes through `benchlib.machine.timed_run`, which returns and the caller stores:

`start`, `end` (UTC ISO), `wall_s`, `exit_code`, `user_s`, `sys_s`, `max_rss_bytes` (from `/usr/bin/time -l`; covers the waited process tree only, `time_scope` says so), `trace` (`[[seconds since start, load1], ...]` every 5 s), `stdout` and `stderr` paths (kept apart), `argv`, and `machine_start`, `machine_end` (file names of the two `machine.state()` files beside the row; the start file holds the gate's samples).

### Machine state (`machine.state()`) adds

`time`, `hardware` (`hw.model`, `hw.ncpu`, `hw.memsize`, `machdep.cpu.brand_string`), `sleep` (`kern.sleeptime`, `kern.waketime`), `free_gb` (parsed from `df -k` of the bench root), and `disk_gate_gb`. `machine.gate()` adds `gate_samples` (`[{t, load1, ac, busy, ok}]`, every 5 s sample of the wait).

## Disk gate

`machine.gate()` raises `machine.DiskLow` when the bench volume has less than 30 GB free (`DISK_FREE_MIN_GB = 30`). It does not wait: space does not come back by itself. S05 exits 2 (bad input, no run folder state changed beyond the prompt and manifest), S08, S15 and S18 exit 2, S24 stops the round with exit 4.

Why 30 GB: the capture audit estimates 95 to 210 GB for a full pass against 147 GB free, so the high case runs out. The gate only has to stop before the next unit can fill the disk. The largest single unit is a block H source (two masters plus a 0.5 to 2 GB lossless reference) or a scorer render with its unpacked tree and cache (under 1 GB). macOS needs free space of its own for swap and APFS snapshots (about 10 to 20 GB on an 18 GB Mac under load). 30 GB covers both with a margin of about 10 GB, and it is the value the audit proposes. When the gate trips, the owner moves closed blocks' `render/` folders to an external disk (audit section 5, step 4) and runs `report.py verify-artifacts` after the move.

## Requests to other owners

- D, `smoke.py` (S03) `decide_mode`: read only rows with `kind == "mode"`, newest by `time`; read G-d `measured[leg]["rounds"]` (3 entries) and `median_pct`. A row of kind `gate` has 1 round and must not decide the mode. Drop any read of `date`.
- D, `provision.py` (S25) teardown: never trash `templates/<arm>/empty/` (S05 diffs the run tree against it for `diff.patch`). Read artifacts through `files` (schema above).
- D, `prepare.py` (S04): `render-folder` should accept a project folder, so that `bench_render.py g0 <arm> --project DIR` can render G0. Fill `render.master_matched`, `render.build`, `render.preview_output` and `output_globs` in `arms/<arm>.json` with executable commands: S08 and S15 now refuse a command whose first word is not an executable.
- A, `plants.py` (S17), `quality.py` (S16), `calibrate.py` (S14): write `artifacts.json` with `record.add_artifacts`, time each render with `machine.timed_run`, keep attempts in `a<n>/` folders (`record.next_attempt`), move superseded files aside with `record.keep_aside`, keep per-frame raw data. S10 reads the scorer masters at `runs/<id>/score/master.mp4` (N1 state) and `runs/<id>/score/f1/master.mp4` (F1 state), and the F1 first-entry time at `metrics.json` `f1.first_entry` (closes the "F1 mtime" item of todo line 38).
- C, `report.py` (S21): read artifacts through `files` only; read scope marks at `docs/bench/scope-marks.csv`; read G0 rows at `render/G/<arm>/G0-a<n>/row.json` (`total_wall_s`); pick gate rows by `kind` and newest `time`.
- No owner: `benchlib/selftest.py` should also run the module self-tests of `machine`, `record` and `stream` (`python -m benchlib.<module>`). They pass alone today (11, 10, 12 checks); selftest.py does not call them.

## Items closed

Quoted from `log/integration-todo.md`.

- "S08 reads arms/<arm>.json, not --arm-json (convention: rubric 8.3)." Kept: S08 reads `arms/<arm>.json`, as rubric 8.3 states. No change.
- "S03 and S23 must agree on the log/gate-gpu.json row format." S23 writes the format above (`time`, `kind`, per-round G-d). S03's side is a request to D.
- "S07 F1 assumes the resumed transcript holds N1 then the new turns: verify at smoke test." S07 now finds the follow-up by the N1 prefix, else by the F1 launch time in `run.json` (`f1.start`); with neither it refuses (exit 2). F1 tokens, peak, output and first and last entry are in `metrics.json` `f1`.
- "S05: GPU gate currency not checked; small-file copy to docs/bench/runs skipped; artifacts.json lists tars only; account-mode tool-state exemption missing." S05 runs `gate_gpu.py status <arm>` before launch and refuses a stale gate; copies the small records to `docs/bench/runs/<id>/` (`repo_copy` in run.json); lists trees, sessions, session files, agent outputs and the diff in `artifacts.json`; exempts the gate row's `account_files` in `outside-changes.json` (full list, no 200 cap, `counted` voids).
- "machine.gate: `claude` in BUSY_PROCESSES blocks while any other session runs (owner decision pending). Ancestors now excluded." Removed per ruling 1.
- "S15 assumes S18 output render/K/<arm>/determinism.json key k4, and `determinism.py compare` JSON key `class`; gate-gpu rows carry shares keyed by sandbox. Reconcile with S18 and S23." S18 writes that path with `k4` (`pass_n1`, `pass_n3`) and `compare` prints `class`; S15 picks each arm's newest gate row by `time`.
- "S15 gate failure = AC lost or busy process outside the render's process tree (5 s watcher)." Kept; the watcher's samples are now the row's `trace`, and the disk gate runs before each render.
- "S18: holds the lock but skips the machine gate (harness 533 says every render passes it). compare treats the file as one scene; reconcile output path/keys with S15." Every S18 render passes `machine.gate()` under the lock; `compare` works per scene with `--film-md` and keeps framemd5 lists and per-frame PSNR (`--keep`); output path and keys match S15.
- "S20: open refuses when log/scope-marks.csv is not tracked and clean in git ($BENCH git status to settle); arm source for H and K outputs (render/<block>/<arm>/) undefined; table and marks paths not named in spec; reduced arm JSON drops "patches' frame data" (not in schema)." Marks now live at `docs/bench/scope-marks.csv` (tracked; `bench/log` is gitignored), and a working copy at `$BENCH/log/scope-marks.csv` must equal it. H and K sources read from `render/<H|K>/<arm>/`. Paths are named in the docstring. Reduced arm JSON keeps `boxes`, `chat`, `colours`; plants keep scene, element and frame.
- "S23: decide_mode needs 3 rounds per leg (A34), one gate run writes 1: add a `gate_gpu.py mode` that runs 3 rounds. run_agent.gate_ok reads "date", rows write "time": align. Invented keys: bench-path.json "account_roots", arm render.gate_output. Missing: scripts/gate/gpu-probe.html." `gate_gpu.py mode <arm>` runs 3 rounds in A34 order; `time` everywhere; account roots are the home and temp folders; the preview path comes from `render.preview_output`; `scripts/gate/gpu-probe.html` exists. Re-gating never deletes: raw legs are kept per round.
- "S24: run_agent.py RUN_ID regex rejects rerun ids <id>.2 (harness section 6): fix S05. S24 takes no lock (S05 locks per launch). A limit with zero finished units sets capacity to 0." S05 accepts `.2` to `.9` and records `rerun_of`. The lock stays in S05 (documented in S24). A limit with no finished unit sets the capacity to one launch of the block. S24 also runs the disk gate before each group (exit 4).
- "S19: the gate-result manifest (--manifest, passed per source, model, effort) has no producer; build it from S10 output or add a writer." `blind.py manifest <session> --out FILE [--table ...]` writes it from run records, S11's `first_cut.json` and the opened S10 tables.
- Section B scope beyond the todo: rerun ids; F1 tree name `tree-f1.tar` and scorer master `score/f1/`; tool results (`session-files/`), template diff, agent outputs copied; G0 recorded (`bench_render.py g0`); CPU time, peak RSS, load trace and machine state before and after every render and run; hardware, ffmpeg and x264 build, tessdata and `uv.lock` hashes (`log/env-<round>.json`); review start and end times on the S19 sheet; disk gate; account-mode list cap removed; loudness before the gain in the S19 key; no `rmtree` anywhere in owned scripts.

## Items left open

- "S19: ... Session 4 'without the rule' counts cannot come from the sheet (reported gap)." Open: the sheet has no field for it, and adding one changes the section 8 protocol, which is the owner's call.
- "Arm JSON render commands are prose; setup must fill executable commands (S04 warm, S08)." Half: S08 and S15 now refuse prose (exit 2). Filling the commands is S04 (D).
- GPU utilisation during renders: needs `powermetrics` with sudo. Not proposed.
- `sandbox.py` and `lock.py`: no change needed. The account-mode exemption lives in S05, which reads the gate row.

## Doc changes (exact text)

- brief.md, arm schema (section on `arms/<arm>.json`), add under `render`: "`preview_output`: the file the preview render writes, relative to the project (read by S23). `build`: an optional command run before the G0 render (S15 `g0`)." and at top level: "`output_globs`: globs, relative to `work/`, of the files the task asks the agent for; S05 copies them to `outputs/` and `outputs-f1/`."
- harness.md 3.5, after the leg list: "Raw output of each leg is kept under `gate/<arm>/<time stamp>/r<n>/<leg>/`. `gate_gpu.py mode <arm>` runs the three time-paired rounds of A34 and writes one row of kind `mode`; `gate_gpu.py run <arm>` writes one round, kind `gate`."
- harness.md 3.10, the decision: "S03 reads, for each arm, the newest row with `kind` `mode` and takes the median of its three round shares per leg."
- harness.md 3.7, Capacity, after "80% of the units that finished in that window": "If no unit finished in that window, it becomes the weight of one launch of the block."
- harness.md S08: "`score_render.py <run id> [--part main|f1|all]` renders `tree.tar` to `score/master.mp4` and `tree-f1.tar` to `score/f1/master.mp4`. Logs are `render.stdout.log` and `render.stderr.log`, with `render.time.txt` and the two machine-state files."
- harness.md S15, add: "`bench_render.py g0 <arm> --project DIR` runs `render.build` if set, then the matched master, and writes `render/G/<arm>/G0-a<n>/row.json` with `total_wall_s`."
- harness.md line 40 (scope marks): replace `log/scope-marks.csv` with "`docs/bench/scope-marks.csv` (tracked; a working copy at `log/scope-marks.csv` must equal it)".
- harness.md section 8 sheet: "Lines 3 and 4 of the sheet are `# start: <ISO time>` and `# end: <ISO time>`, filled by the owner. `open` refuses them blank and records the 4.5 length and break rules."
- harness.md section 4, step 10, add: "Also kept: `session-files/` (the session folder with full tool results), `diff.patch` and `diff-stat.json` against `templates/<arm>/empty/`, `outputs/`, `time.txt` (CPU time and peak RSS), the load trace in run.json, and `log/env-<round>.json`."
- bench-path.json: document the optional key `repo_runs` (default `~/git/movas/docs/bench/runs`).

Doc changes merged into brief.md/harness.md on 2026-11-23: brief.md 4.3 (preview_output, build, output_globs); harness.md 3.5 leg output, 3.7 capacity, 3.10 decision, S08, S15, section 4 step 10, section 8 sheet lines, line 40 scope marks, bench-path.json repo_runs. Not applied: scope-marks path in section 5 and section 9 (not requested).
