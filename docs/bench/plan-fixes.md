# Fix plan: movas defects from the lean study (2026-11-24)

Scope: the six movas defects that `docs/bench/lean-study.md` (phases 3 to 5) exposed. Plan only; nothing here is built. Evidence paths are under `bench/lean-runs/`. Line numbers are as of `98b7f3d` on branch `bench`.

Ranked by expected gain per cost. Gains are expectations from the study's numbers, not measurements.

| Rank | Defect | Cause | Cost | Expected gain |
|---|---|---|---|---|
| 1 | `purity` fails on identical chunks | confirmed | about 20 lines | no false FAULTS line: 9 of 18 phase 3 movas reports, 7 of 7 phase 5 variants |
| 2 | port clash between films | confirmed | about 15 lines | the 4 of 18 phase 3 runs that hit `AddrInUse`; output tokens 127% to about 118% of Remotion, wall 204% to about 162% |
| 3 | `craft.sync` false warn; no per-sound onset | confirmed by recomputation | about 120 to 150 lines | 1 false warn gone on the clean film; catches d2, which no arm caught (movas phase 5 4/6 to 5/6, hypothesis) |
| 4 | `doctor` lock holds absolute paths | confirmed | about 25 lines | a copied or moved film verifies its own files (6 of 6 phase 5 plants failed doctor) |
| 5 | 83 `text.unregistered` on the S6 counter; 1 `motion.step` in S5 | confirmed; the step is a true detection | about 40 lines | 84 known defects become 2; no new false defects on a counter retime (hypothesis) |
| 6 | label time held in a program (N3) | confirmed; authoring issue | about 30 lines | `do` names the program on the first try (3 of 3 N3 runs searched for it by hand) |

## 1. `./movas purity` fails when two chunks are identical

Status: confirmed by reading the code.

Cause. The renderer draws each distinct chunk once. In `runtime/render.ts:247-256` the chunk list `all` keeps every chunk, but a chunk whose id was already `seen` is not pushed to `need` ("Identical frames share one chunk file"). `--nocache` does not change this. The `--pixhash` list is filled per drawn frame (`render.ts:214`), so it holds hashes for the frames in `need` only. The manifest (`render.ts:348-356`) lists every chunk in `all`. `tool/purity.py:51-54` expands the manifest's chunks into frame numbers and exits when the two counts differ. In the benchmark film, frames 120 to 149 and 150 to 179 hash the same, so the full render draws 1,770 frames against 1,800 in the manifest (`P5-movas-clean/checks/purity.txt`).

A second fault sits behind the first: `purity.py:55` zips manifest frames with hashes by position. With a skipped chunk, every hash after it would map to the wrong frame even if the counts matched.

Fix.
- `runtime/render.ts`: record each pixel hash with its frame. In `onFrame`, take the frame from `chunks[ci].frames[fi]` before `fi` advances and store `pix[frame] = hash`. After the frames finish, for every chunk in `all` that was not drawn, copy the hashes of the first chunk with the same id, frame by frame by position (same id means the same display-list hash for each position). Write `--pixhash` as a `{frame: hash}` object that covers every frame in the manifest. About 12 lines.
- `tool/purity.py:51-56`: read the object, convert keys to int, and keep the count check against the manifest's frames (it now guards a real fault). About 5 lines.
- Only `purity.py` reads `--pixhash` (checked with grep over `tool/`, `runtime/`, `checks/`, the launcher). Update the format line in any doc that names it.

Note: a deduplicated chunk is never drawn in either render, so `purity` cannot test it. That is acceptable: the chunk cache would serve the same file for it in any render.

Verify.
1. `cp -Rc bench/lean-runs/P5-movas-clean/work /private/tmp/claude-501/movas-fix/clean` (APFS clone).
2. `MOVAS_FILM=/private/tmp/claude-501/movas-fix/clean /Users/eduardocorrea/git/movas/movas purity` must print `PASS purity` (or noise lines only) where it printed the 1770/1800 error.
3. On the same copy, `./movas render --nocache --pixhash=<abs path>`: the file must have 1,800 keys, and keys 150..179 must equal 120..149.
4. On the approved benchmark film (no identical chunks), `./movas purity` must still pass, unchanged.
5. `./movas test-rules` (78 tests) passes.

Risk: low. The render path changes only under `--pixhash`. Get the frame index before `fi++`, or every hash shifts by one.

## 2. Parallel renders in separate films clash on one port

Status: confirmed by reading the code and the stream (`N2-movas-1/stream.jsonl:46`, `AddrInUse ... os error 48` at `Object.serve`).

Cause. `tool/new_film.py:44` writes `MOVAS_PORT=4871` into every new film's `.movasrc`, and the launcher exports it (`movas:13`). `tool/cli.ts:12` passes it to every render (`cli.ts:71`, `cli.ts:562`). `runtime/render.ts:80` binds it with `Deno.serve` and no fallback, so a second film rendering at the same time fails. The page needs no fixed port: it loads `http://127.0.0.1:${PORT}/` and the CSP allows `ws://127.0.0.1:*` (`render.ts:76`). The `--remote-debugging-port=${DBG}` flag (`render.ts:100`) has no reader in movas; a busy debug port is a second clash point.

Decision: free-port fallback inside `render.ts`, not a per-run port in the harness only. Two films on one machine is ordinary use, and the harness fix would leave agents in the real world with the same fault.

Fix (`runtime/render.ts`).
- Try the requested port. On `Deno.errors.AddrInUse`, bind `port: 0` and read the bound port from `server.addr.port`. Use that port in the shell URL. About 8 lines.
- Key the shell profile by the bound port (`render.ts:99`), so two renders in one work folder never share a profile lock. Profiles accumulate only on fallback.
- Drop `--remote-debugging-port`, or pass it only when `--dbg` is given. Check first that nothing outside `tool/` and `runtime/` attaches to it (grep showed no reader inside them).
- Leave `checks-${PORT}-${tag}.json` (`cli.ts:132`) alone: separate films have separate work folders.
- Harness, separately: give each parallel bench run its own `MOVAS_PORT` (the environment wins over `.movasrc`), as the study already says.

Verify.
1. Two clones of the clean film, A and B, both with `MOVAS_PORT=4871`.
2. Start `./movas render --nocache` in A and in B at the same time (two background shells). Both must exit 0. The second must report a different bound port in its trace or stderr.
3. Each output must match a render made alone: `./movas render --pixhash=<file>` hashes equal (allow the 2-frame noise ruling).
4. `./movas do <scene>.<id> ...` still draws its still beside a running preview (`tool/do.ts:886` uses `PORT+20000`).

Risk: low. If the shell needs the debug port for anything undocumented, dropping it breaks startup; the verify step catches that at once. Expected gain: 4 of 18 phase 3 movas runs; without them output tokens were 118% of Remotion, not 127%, and wall 162%, not 204%. That is a correlation across runs, not a measured per-run cost.

## 3. `./movas film` warns `craft.sync` on a clean film

Status: cause confirmed by recomputing the statistic from `P5-movas-clean/work/out/master.mp4` and its spec (`.work/film-px-8e2d9408e21afd36b97807ee.json.spec`). Scratch script: `/private/tmp/claude-501/movas-plan/lag.py`.

Cause. `tool/film_px.py:181-188` scans one lag for the whole film: the mean, over all 62 events, of a broadband energy rise (`envelope()`, `film_px.py:136-140`: first difference, 400-sample hops, rise over 3 hops) at each lag from -10 to +10 frames. The recomputed curve has three peaks of the same height: -8 frames 30.9 dB, 0 frames 27.3 dB, +7 frames 27.4 dB. The spacing is 7.5 frames, the eighth note of the 120 BPM bed (15 frames per beat). Every cue in this film sits on the 15-frame grid, so a bed transient sits about 7.5 frames before and after every cue. At -8 frames the rise is a near-constant 30 to 33 dB on all 62 events: that is the bed. At 0 frames, soft-attack sounds pull the mean down (riser 7 dB, the first whoosh -26 dB, `end_hit` 25 dB). So the argmax lands on a bed transient, and `film.ts:271` reports `cue_lag_frames` 8 because the -8 peak beats lag 0 by 3.6 dB, over `sync.over0_db` 3 (`tool/packs/craft.meaning:11`). The per-event best rise in -1 to +3 frames (`film_px.py:190-191`) is 35 dB median: the sounds are on cue. The statistic cannot tell an event sound from the bed's own beat, and it cannot name an event, so it also misses d2 (one sound 4 frames late out of 62).

Fix: replace the whole-film lag with a per-event onset, after the bench scorer's T3 (`bench/engine/score.py:238-272`).
- `tool/cli.ts:641` (the spec): add each event's key, clip path and gain, and the path of a bed-only stem. Build the stem with `mix()` from `runtime/mix.ts:18`, which already returns `stems.bed` with gain, trim, fade and ducks. Write it once to `$WORK`, keyed by the score's sound rows and the bed file's hash, like the audio cache. Do not reimplement the bed in Python.
- `tool/film_px.py`: subtract the bed stem from the decoded mix; low-pass at 11 kHz (AAC drops the band above about 15 kHz); for each event, cross-correlate its clip (low-passed) within ±10 frames of its cue and take the peak; then a second pass that subtracts the other found sounds within 90 frames at their found time and gain, so a tick under a click does not mask it. Output per event: key, cue frame, found offset, peak. About 80 to 100 lines.
- `tool/film.ts:271-278`: `cue_lag_frames` becomes the largest absolute offset among events with a confident peak, and the detail names the worst events by key and offset. Drop `sync.over0_db`. Keep the limit at 1.99 frames until the new check runs on more than one film; mark it `note="set on one film"` until then.
- Cost note: one cross-correlation per event over a ±10 frame window is small next to the existing decode. `film` is a review step, not a render path, so the perf rulings do not apply; still state its time on the bench film before and after.

Verify.
1. On the clean clone: `./movas film` prints no `craft.sync` flag; the cue line names 62 events with offsets within ±1 frame.
2. On a clone of `P5-movas-d2/work` (`click_b` at 664, 4 frames late): `./movas film` flags `craft.sync` and names that event with about +4 frames.
3. Cross-check against the bench: `python3 bench/engine/score.py` T3 offsets and the new offsets agree within 1 frame on both films.
4. `./movas test-rules` passes; add a fixture case with a planted late sound if the fixtures carry audio.

Risk: medium. The bed stem must match the encoded bed in time; an AAC delay error would shift every event the same way (check that the clean film reads offset 0, not a constant). A film with no bed skips the subtraction. Gain: one false warn gone on clean films with a beat bed; d2 becomes catchable (no arm caught it; the bench's T3 does with the same method), so movas phase 5 would go from 4 of 6 to 5 of 6. That last figure is a hypothesis until step 2 runs.

## 4. `./movas doctor` fails on a copied film

Status: confirmed by reading the code.

Cause. `freeze()` writes each item's `path` as an absolute path (`tool/doctor.ts:72` and `:81`), built from `MOVAS_PUBLIC`, which the launcher expands from `$FILM/assets`. `problems()` checks those stored paths verbatim (`doctor.ts:98-99`) and never recomputes them for the current film. In phase 5 the lock was frozen in `P5-movas-clean/work` and copied into d1 to d6, so each copy checked the clean folder's assets. Those read as MISSING inside the runs' Seatbelt sandbox (the files exist on disk; the sandbox did not allow the read). Outside a sandbox, a copy would read the original's files and print OK without checking its own: a false OK. `--restore` would try to write into the other film's folder, which the launcher's `--allow-write="$FILM"` refuses.

Fix (`tool/doctor.ts`).
- In `freeze()`, store film-relative items with a placeholder: a path under `MOVAS_PUBLIC` as `$PUBLIC/...`, a path under `MOVAS_FILM` as `$FILM/...`. Machine items (shell, ffmpeg, ffprobe, deno, three) stay absolute: they are machine-wide.
- In `problems()`, expand the placeholders from the current environment before checking. A lock with no placeholders reads as today, so old locks keep working. Re-freeze to convert.
- Also print, in the `doctor` OK line, the root each placeholder expanded to, so a wrong `.movasrc` shows.
- About 25 lines.

A second observation, a hypothesis only: in the bench install `MOVAS_SHELL` is a wrapper in the tool's root (`bench/tools/movas/chrome-no-sandbox`), so the `shell` folder item locks the whole tool folder, including `deno-dir/` caches (`P5-movas-clean/work/runtime.lock.json`, 5,653 files stored). Those caches change on their own, so doctor would report CHANGED over time. Not observed in the study. If it shows, lock the shell binary's own folder only, or skip `deno-dir/` like `.DS_Store`.

Verify.
1. In clone A: `./movas doctor --freeze`, then `./movas doctor` prints OK.
2. `cp -Rc A B`; move A aside with `/usr/bin/trash` or rename it; in B `./movas doctor` prints OK and names B's assets folder.
3. In B, rename one sfx file; `./movas doctor` prints MISSING with B's path; `./movas doctor --restore` restores it from B's `.work/store`; `./movas doctor` prints OK.
4. An old lock (absolute paths) still verifies in its own folder.

Risk: low. Gain: correctness for any film that is copied or moved; the study counted the 6 of 6 doctor failures as a harness artifact, so no scored number moves.

## 5. Baseline noise on the clean film: 83 `text.unregistered`, 1 `motion.step`

Status: both confirmed by reading the code and the film. Neither is a tool bug in the narrow sense; the counter's fan-out is a defect in how the check keys its findings.

The counter. `film/programs/scenes/four.js:364` draws `fmtRpm(rpm)` under the score id `s6.counter`, whose score text is `"3,000"` (`film/s6.movas`). The check in `tool/cli.ts:248-269` passes a drawn string only when it is a substring of some score text, so every intermediate value from 800 to 2,9xx is unregistered, and the defects are keyed `text.unregistered|<id>|<n>`, one per distinct string (`cli.ts:262-267`). By the check's own rule (every string on screen comes from the score) the counter's values really are not in the score, so the finding is correct. The fault is the fan-out: one counter gives 83 known defects, and a note that changes how many distinct values the counter passes through adds or removes keys under that id. That would surface as new defects in `do` and `report` (hypothesis: no phase 3 note touched S6's counter).

Fix.
- `tool/cli.ts:255-268`: when a drawn string sits under a score text id and both are numbers (digits with separators), collapse all such strings under that id into one defect keyed `text.unregistered|<id>|numeric`, with the count and the range (`s6.counter draws 83 numbers, 800 to 2,999, the score holds 3,000`). About 15 lines.
- Let the score state the range: a general `from=<number>` key on a `text` line (here `text counter @start+15f from=800 "3,000"`). The check then passes numbers between `from` and the text's number. The program reads `v.kv` for its start value instead of the hard-coded 800, so `from` has a reader and does not warn `key.dead`. About 20 lines in `cli.ts` and one line in `tool/syntax.md`. This is general (any count-up), not product-specific.

The S5 step. `motion.step s5 -: 1 element steps 25 px off a still path at f1470` (`P5-movas-clean/work/.movas/known_issues.json`). FILM.md F9 specifies a blowdown at θ 540 (frame 1470): pressure drops from 3.00 to 1 at constant volume, `y = 1500 - 12.5 P`, a 25 px drop of the dot. The bench's own path rule skips frames 1410 and 1470 for `s5.dot` (`bench/engine/score.py:296`). So the check is right: a real 25 px step on a near-still path, by design. No tool change. The film may carry an `exempt` line (`tool/rules.md:25`) if its author wants it out of the known list.

Verify.
1. On the clean clone, `./movas report` after the change: known defects go from 84 to 2 (1 numeric counter, 1 motion step).
2. With `from=800` added and the program reading it: 1 known defect (the step). The picture must not change: `./movas do` reports 0 frames change.
3. Retime the counter on a clone (`./movas do s6.counter at=@start+30f`): `report` prints 0 new defects.
4. `./movas test-rules` passes; add a fixture with a numeric count-up under one id.

Risk: low. A real wrong number inside a counter's range would pass once `from=` is declared; that is the author's statement, as with any score text.

## 6. N3: a label's time held in a program

Status: confirmed from `N3-movas-{1,2,3}/stream.jsonl`. It is a first-cut authoring issue: the first cut's program hard-codes every S2 label's frame (`four.js:291-296`, `F >= 225` ... `F >= 450`) instead of reading `v.ev("l_spark")` as `tool/programs.md:18` documents.

What movas already did: `./movas do s2.l_spark at=@start+240f` printed `DONE` with `picture: 0 of 1800 frames change, only the sound does` (`tool/do.ts:1162`). All three agents read that, grepped the program and edited `F >= 450` to `F >= 420` by hand; all 3 runs were correct. The cost was the search.

Fix (small, general): a plan-pass fact `text.offcue`: for each score text, its first drawn frame (`checks.texts[].first`, `runtime/page.js:147`) against its compiled event frame. In `do`, when the edited text's event frame moves but its first drawn frame does not, print one line naming the id, the drawn frame and the program that draws it (the motion check already resolves drawing programs). In `report`, list a text drawn more than 1 frame away from its cue as a warning. On the clean benchmark film all 32 spec'd texts and labels draw first exactly at their spec frame (checked against `.work/film-checks-45f1....json`), so the warning should be quiet there; that is one film. About 30 lines in `tool/cli.ts` and `tool/do.ts`.

Verify: on a clone of the clean film, `./movas do s2.l_spark at=@start+240f` prints the new line naming `film/programs/scenes/four.js`; `./movas report` on the clean film prints no `text.offcue`.

Risk: texts with an entry animation that starts before their cue would warn; check the fixtures with `./movas test-rules` first. Gain: fewer turns on any note against a program that ignores the score's times; not measured.

## Order of work

1. and 2. in one batch (small, independent, both remove false failures agents hit in phase 3). Re-run `./movas purity` and a parallel pair after.
3. next (largest gain, medium cost; needs the d2 clone to validate).
4., 5. and 6. after, in any order.

None of these is a perf change, so the batching ruling for perf does not apply. Item 2 touches the render path's startup only; time a no-op render before and after (1.0 s median in phase 4) to confirm it costs nothing.
