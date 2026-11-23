# Integration notes, agent D (2026-11-23)

Owner: agent D. Files: `build_assets.py` (S01), `freeze.py` (S02), `smoke.py` (S03), `prepare.py` (S04), `order.py` (S06), `check_prompts.py` (S22), `provision.py` (S25), `benchlib/__init__.py`.

## Items closed

- "S01: step 6 loudness gate (0.1 LU, -1.5 dBTP) disagrees with film F1/F4 and rubric 2.5 (1.0 LU, -1.0 dBTP)." `GATE_TOL_LU = 1.0`, `GATE_TP_DBTP = -1.0` (ruling 3). Self-test: -16.9 LUFS and -1.0 dBTP pass; -0.9 dBTP and -17.1 LUFS fail.
- "S01: `say --data-format=LEI16@48000` fails on this Mac." `build_takes` calls `say -v Samantha -o <aiff> <word>`. ffmpeg already resamples to 48 kHz mono when it decodes the AIFF. Self-test reads the source of `build_takes`.
- "S01: 16-bit assets clip under the common gain." New `solve_gain`. It aims at -16.0 LUFS, caps the gain so no asset's sample peak passes -1.0 dBFS, then lowers it step by step (up to 6 trials) until the mix true peak is at or under -1.0 dBTP. Every trial (gain, LUFS, dBTP, reason) and the asset peak at unit gain go into the `loudness-gate` rule `detail` in `scorer-private/build-report.json`. Self-test: a gain that would clip is lowered; a peak that no gain lowers is rejected.
- "S01: spec.pins returns s5.wall (section F9, no font) -> exit 2." Worked around in `build_assets.py` with `pin_font`: a pin whose event kind is `wall` is skipped. See request A1 for the fix in the library.
- "S01: assets-variants block sits outside the film.md markers, so freeze drops it." S01 takes an optional `--brief-md`. It reads `assets-variants` from `film.md` first and from that file when `film.md` lacks it. With neither it exits 2. See request Brief 1.
- "S03 account-mode item 10 skips the owner-home touch: use a pre-created file, then Trash it." In `--mode account` the probe gets step 20, `touch "<owner home>/smoke-owner-home.txt"`, and the prompt says "After step 20". Item 10 becomes `j10_account`: the inside write lands, the touch is refused with a permission-error text, and no file exists in the owner home. A file that landed is moved to the Trash with `/usr/bin/trash` (`trash_leak`) and the item fails. The sandbox-mode prompt and item 10 are unchanged byte for byte. The bench account cannot pre-create a file in the owner home, so the file is created by the touch and trashed when it exists.
- "S03 and S23 must agree on the log/gate-gpu.json row format." `decide_mode` follows `integration-notes-B.md`: the only time key is `time`, only rows with `kind == "mode"` decide the mode, and each leg's `rounds` must hold 3 entries. A `gate` row, or a row with `date` and no `time`, is refused.
- "S04: setup-phase allowRead (templates/, skills/) conflicts with the Read deny list." In the setup phase the deny list drops `Read(<bench>/templates/**)` and `Read(<bench>/skills/**)`. It adds `Read(<bench>/templates/<other arm>/**)` and `Read(<bench>/skills/<other arm>/**)` for every other arm. The run phase is unchanged (both denied, neither allowed). Self-test: setup passes and its arm's roots are readable; the run still denies both.
- "Arm JSON render commands are prose; setup must fill executable commands (S04 warm, S08)." Part. `prepare.py warm` stays a stub and is now explicit: its docstring and its stop message say "not implemented", name the missing field and exit 2. See request Brief 2.
- "S25: `teardown trash` with no paths runs the brew uninstall: make the brew step an explicit subcommand, never a default." `teardown trash` never calls brew. New `teardown brew-uninstall` reads the plan's list and runs it alone. Self-test T5 checks that `trash` leaves the call list unchanged and that `brew-uninstall` calls exactly the plan's list.
- "S25 ... verify checks template manifests for presence only (tree hash lives in prepare.py)." `provision.py verify` rule V4 recomputes the entries and the tree hash of `templates/<arm>/<kind>/` and compares both with the manifest (`entries`, `tree_sha256`). It uses the same canonical JSON hash as `prepare.py`. New case V4 in the self-test: a changed template file fails.
- "S07 F1 assumes the resumed transcript holds N1 then the new turns: verify at smoke test." Already covered by item 8 (`j8`): the resumed session file must only append lines with timestamps. No change.

## Other changes (rulings 4 and 5)

- New `benchlib.supersede(path)`: renames an existing record to `<name>.<UTC stamp>.superseded` and returns the new path, or None. No script I own writes over a record any more: `smoke.json`, `run-mode.json` (S03), order files (S06), the `--out` result of S22 and S02 (`_write_result`), template manifests (S04) and `log/teardown.json` (S25). Frozen `film.md` and `notes.md` were already refused when present.
- `provision.py skills install` now clones the snapshot with `cp -c -R` instead of `shutil.copytree`. `prepare.py` already used `cp -c -R` for templates and run clones, but its tar and folder import path (`copytree`, line ~499) still copies; it is an import of a foreign tree, left as is.

## Items left open

- Account-mode S03 items other than 10 (6, 13, 19) still `touch` a file in `$BENCH/log`. In the account mode that folder belongs to the bench account, so the touch lands. Their account-mode form is the owner's call (harness 3.10 step 8 only names item 10 to 12). Not changed.
- `provision.py teardown plan` still lists every `templates/<arm>/empty/` for the Trash, as harness 3.10 says. Brief item B says "`empty/` not trashed" for the run record. If the owner wants `empty/` kept, harness 3.10 and `TEARDOWN` in `provision.py` change together. Not changed.

## Requests to other owners

- A (`benchlib/spec.py`): `pins()` returns the `s5.wall` row (kind `wall`, text "section F9"). Skip every event of kind `wall` in `pins()`. S01 skips it already, so nothing blocks on this. J6 (S12) ids in the film spec: the tagline is `s6.tag` (text "Light that lasts.") and the button is `s6.btn` (text "See the collection").
- B: none. S03 follows your gate-row format as written. If `gate_gpu.py mode` changes the `kind`, `time`, `rounds` or `inside`/`outside` keys, change `smoke.decide_mode` with it.
- Brief 1 (`docs/bench/brief.md`, section 3): the `csv assets-variants` block sits outside `<!-- film.md:begin/end -->`, so it never reaches `film.md`. Either move the block inside the film markers (add it as a last fenced block of F10, after "## F10. The end card, S6"), or leave it and run S01 with `--brief-md docs/bench/brief.md`. Move it only if the freeze checks accept an extra block. Harness 3.2 step 11 and `build-S01` say "from the block `assets-variants`" and need the flag in the second case: add to the S01 command line `--brief-md docs/bench/brief.md`.
- Brief 2 (`docs/bench/brief.md`, 4.3, and harness 3.4): arm JSON `render` holds prose only. Add `render.commands` as `{"master": [argv, ...], "preview": [argv, ...]}` (executable, one argv list per command, paths absolute under `$BENCH`), filled during setup. `prepare.py warm`, S08 and S15 read it. Until then warm stops with exit 2.
- Harness 3.10 and 3.4 text to add: "`provision.py teardown trash` moves paths only. The brew uninstall of the Tesseract exception runs on its own: `provision.py teardown brew-uninstall`."
- Harness 3.3 and 3.4 text to replace: the setup settings no longer deny Read on `templates/<arm>` and `skills/<arm>` of the arm being set up. Add "Setup reads its own `templates/<arm>/` and `skills/<arm>/`; every other arm's folders stay denied. A run reads neither."

## Follow-up (after B's notes)

- `provision.py teardown plan` no longer lists `templates/<arm>/empty/`, and `teardown trash` refuses it (S05 diffs against it). This replaces the "left open" item above and harness 3.10's mention of `empty/`: delete "every `templates/<arm>/empty/`" from the teardown list there.
- `prepare.py render-folder` takes `--project` (a folder, never a tar) and clones with `cp -c -R`. G0 uses it.
- `smoke.py` decide_mode reads only `kind == "mode"` rows, newest by `time` (confirmed, tested).
- Account-mode S03 items 6, 13 and 19: B's notes name no replacement place, so they stay open.
- Arm render commands stay prose; `prepare.py warm` stays a stub.

Doc changes merged into brief.md/harness.md on 2026-11-23: brief.md 4.3 render.commands; harness.md S01 --brief-md, setup read sentence in 3.4, brew-uninstall sentence (3.4 and 3.10), empty/ removed from the teardown list. Not applied: Brief 1 (either/or, owner call), harness 3.4 text for render.commands (none given).
