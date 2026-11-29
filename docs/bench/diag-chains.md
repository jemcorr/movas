# Note-chain diagnosis: why movas does not win

Source: `bench/lean-runs/tricky/chain-{movas,revideo,hyperframes,fframes}-{1,2,3}/C1..C6` (telemetry.json, score.txt, stream.jsonl, work/REPORT.md, work/RETRO.md) and the tool copy in `bench/tools/movas-0.2.2/tool/`. Sonnet 5.5, low effort, 3 chains per arm. Read 2026-11-27.

## Short answer

movas loses one note (chain-movas-2/C2) to a note-reading fork that the tool could not have caught. Its cost is level with the other arms ($4.23 for 18 notes; Revideo $3.87, fframes $4.25, HyperFrames $4.98), and its base context is the smallest (34k tokens on the first turn; Revideo 41k, HyperFrames 44k). Four things keep it from winning, and all four are generic:

1. The baseline never moves. `do` compares every note against the first build, so each note sees the whole chain's change as its own.
2. `purity` takes 90% of movas tool time (2,420 s of 2,684 s), passes 18 of 18, and catches nothing.
3. The film keeps its timing outside the score: frame tables sit in 4 to 5 files, so the cascade notes C1 and C5 are hand edits in 5 to 6 files.
4. `do` and `look` cannot aim at what a program note changed. `do` shows the same unrelated frame on every note, and `look` refuses or crashes on transition and scene ids.

## C2 failure (chain-movas-2/C2)

The failing check is `iris {"worst_err": -11.5, "worst_mad": 1.5}`, against a limit of `err 9.125`, on frames 246 and 247. Every other check passes.

The note: "X2's progress spread over X1's 16 frames". X2's shader uses `p = (jj + 1) / 18`.

- chain-movas-2 wrote `p = (1 + jj*17/15) / 18`, a linear remap of X2's 18 samples onto 16 frames, with both endpoints kept (1/18 to 1). REPORT.md: "Decision: ... p runs from 1/18 (jj=0) to 1 (jj=15), linear in jj".
- chain-movas-1 and chain-movas-3 wrote `p = (jj + 1) / 16`. So did all 3 Revideo runs, all 3 HyperFrames runs and fframes-1.
- chain-fframes-3/C2 made the same remap as chain-movas-2 (`p = 1/18 + (17/18)*jj/15`) and failed with the same `-11.5`.

At frame 246, p is 0.433 instead of 0.4375. The slope of `inOutCubic` there is about 2.3, so the radius comes out about 11 px small.

**Cause:** the agent read the note differently. It was not a tool fault, and it happened on two tools (2 of 15 C2 runs). The edit itself was clean: one shader line, `do` DONE, `purity` PASS.

**Could the tool have caught it?** No. No generic check knows the intended progress law. A frame or sheet would not show an 11 px difference in a 1150 px iris either. The agent also never looked at X1: `do` printed the frame `00680.png`, which is the stale-baseline focus (see I1), not a frame in 240 to 255. A tool that pointed at the changed frames would have shown X1, but the reading fork would still have passed.

## Per-note cost (median of 3 chains)

$ = cost per note, cr = cache-read tokens, out = output tokens, calls = tool calls, tool = tool seconds, wall = wall seconds, purity = movas purity seconds.

| Note | movas $ / cr / out / calls / tool / wall (purity) | Revideo $ / cr / out / calls / tool / wall | HyperFrames $ / cr / out / calls / tool / wall |
|---|---|---|---|
| C1 shift 60f | 0.353 / 769k / 7.3k / 13 / 128 / 182 (108) | 0.283 / 585k / 5.4k / 10 / 604 / 657 | 0.446 / 960k / 6.2k / 12 / 60 / 115 |
| C2 iris | 0.156 / 421k / 2.6k / 9 / 128 / 161 (107) | 0.133 / 274k / 1.7k / 6 / 375 / 394 | 0.174 / 405k / 1.9k / 7 / 50 / 69 |
| C3 sparks | 0.109 / 250k / 1.8k / 7 / 170 / 191 (166) | 0.118 / 345k / 1.7k / 8 / 381 / 416 | 0.123 / 315k / 1.5k / 7 / 52 / 67 |
| C4 margin | 0.127 / 297k / 2.5k / 7 / 178 / 203 (176) | 0.126 / 349k / 2.3k / 8 / 430 / 463 | 0.142 / 283k / 2.1k / 6 / 47 / 74 |
| C5 glitch +15f | 0.394 / 886k / 10.1k / 15 / 115 / 232 (86) | 0.405 / 1015k / 12.0k / 13 / 509 / 616 | 0.563 / 1342k / 12.1k / 17 / 103 / 198 |
| C6 captions | 0.197 / 373k / 3.1k / 9 / 105 / 137 (97) | 0.204 / 714k / 4.0k / 12 / 393 / 434 | 0.214 / 620k / 2.8k / 12 / 82 / 113 |

Where movas spends more:

- **C1 (+$0.07 against Revideo).** movas needs 1.9k more output tokens and 3 more calls. The shift touched 5 to 6 files (`s01-open.movas`, `film.js` SCENES and TRANS, `rows.js`, `scenes/s01.js`, `build_mix.py`, `mix.wav`); Revideo touched 3 to 4. chain-movas-3/C1 took 23 calls: two BSD `sed` failures, then `purity` ran past the 120 s Bash timeout, went to the background, hit a blocked `sleep`, and needed a ToolSearch for Monitor.
- **C2 (+$0.02, 3 more calls).** The extra calls went to investigating the stale "+60f": 3 calls in chain-movas-1, 1 in chain-movas-2, 2 in chain-movas-3.
- **C3 to C6.** movas is level with or cheaper than the others. The dollars come from turns, not tools. Each extra turn re-reads 35k to 50k cached tokens, about $0.015.
- **Wall time.** On every note, movas wall time is mostly `purity` (median about 107 s against a median wall of 3.1 min). HyperFrames's `tool_check` takes 30 to 160 s.
- **Calls by family over 18 runs.** `do` used 88 s, file reads 191 s, `purity` 2,420 s.

## Friction seen in the transcripts

- **Stale baseline, 18 of 18 runs.** Every `do` printed `film 2700f -> 2760f (+60f). 36 events move` (or `-> 2775f (+75f)`), whatever the note. 15 of 18 RETRO.md files complain. Quotes: "comes from an earlier note and looks like my change" (movas-3 C2); "The +60f is a stale baseline, not my edit" (movas-2 C2).
  - Cause: plain `do` writes only `.movas/do-last.json`. The baseline is `.movas/history` HEAD, and only `./movas save` or `undo` moves it. Neither the brief nor `do` names `save`. The history in chain-movas-2/C2 still holds the 2 first-build commits.
- **Same verdict on every note, 18 of 18.** `do` answers `DONE s01.s3_n0 hand edits checked` and shows frame `00680.png`, the first event that moved against the stale base. That frame has nothing to do with C2 (frames 240 to 255), C3 (sparks), C4 (card) or C6 (captions).
- **`purity` on every note, 18 of 18.** `programs changed since the last save: run ./movas purity` fires on every note, because the save never moves. With a one-scene film, purity runs "1 fresh pages": one forward pass and one shuffled pass.
- **Duplicate `purity` runs.** chain-movas-1/C4 and chain-movas-2/C4 chained `sed ...; ./movas do; ./movas purity` with `;`. The `sed` failed, so `purity` ran on the unedited file, then ran again after the fix: 176 s and 217 s.
- **`look` refuses or crashes on ids that are not events.** `./movas look X1` gave "no event X1" (movas-1 C2). `./movas look s04` crashed with a stack trace at `cli.ts:568` (movas-2 C4).
- **Every note is a hand edit.** All 18 runs edited `film/programs/` or `film/audio/`. The `do` verbs applied to no note: the film is one scene, `@start+Nf` offsets, absolute `last=`, and a prebuilt `mix.wav` with the sfx baked in by `build_mix.py`. The retros ask for verbs that would only work if timing lived in the score: "A `do` verb to lengthen a scene ... that also moves hardcoded program frames" (movas-2 C1, and similar asks in 5 of the 6 C1 and C5 retros).
- **The mix is rebuilt by hand, 6 of 6 C1 and C5 runs.** chain-movas-1/C5 hit an index error past the last bar. chain-movas-2/C1 asks for "A check that compares mix.wav length with the film length".
- **No style keys, C6 3 of 3.** The C6 runs asked for `do <id> weight=600 color=#FFFFFF`. Row style lives in `rows.js`, outside the score.
- **Not movas-specific.** BSD `sed -i` failures happened in 11 movas runs, 10 Revideo, 12 HyperFrames and 8 fframes. A lowercase `bash` tool call happened too. Both are host and model faults, so I do not count them.

## Generic improvements, ranked

### I1. Give each note its own baseline

- **Change:** keep a `last-do` ref in `.movas/history`. A DONE from `do`, plain or keyed, moves it. Report the length, moved events, defect deltas and focus frame against `last-do`, and print the saved-version delta on a second line ("since save 748b7f8: +60f"). `programsChanged` should compare against `last-do` as well. Also name `./movas save` in `brief_short.md`.
- **Evidence:** the stale "+60f/+75f" in 18 of 18 runs; complaints in 15 of 18 RETROs; 1 to 3 investigation calls per C2/C3 run; focus frame 00680 on every note; the `purity` reminder on every note.
- **Expected effect:** 1 to 3 fewer turns on notes that do not move timing (about $0.015 to $0.05 a note). The `do` frame and verdict now describe the edit. `purity` is requested only when this note touched programs.
- **Why generic:** any multi-session or multi-note workflow on any film has a save that lags the work.

### I2. Make `purity` cheaper when nothing new can fail

- **Change:**
  1. Memoize the verdict by a content key: `film/`, the film's programs, `runtime/` and `programs/`. A rerun on identical inputs prints the cached PASS in under 1 s.
  2. Finish under a 120 s shell timeout, or print progress and say up front how long it will take.
  3. When the film has fewer scenes than lanes, start the fresh pages at chunk boundaries inside the frames this note changed, not only at scene starts.
- **Evidence:** 2,420 s of 2,684 s of movas tool time; 18 of 18 PASS; the duplicate runs in chain-movas-1/C4 and chain-movas-2/C4 (176 s and 217 s); the timeout cascade in chain-movas-3/C1 (4 extra calls); "1 fresh pages" on a one-scene film.
- **Expected effect:** about 100 s less wall time on each duplicate run and each data-only note (with I1). Point 3 gives more test power for about the same cost. Dollar cost changes little.
- **Why generic:** the input key and the page split depend only on file contents and scene count.
- **Limits:** keep purity mandatory after a real program change. It caught the FLIP_Y and text-bake leaks. This proposal does not touch the rejected design that trusts stored hashes after an edit (CLAUDE.local.md): the memo holds only for byte-identical inputs.

### I3. Warn when timing lives outside the score

- **Change:** add a `check`/`report` warning when files in `film/programs/` or the film's audio scripts hold integer literals equal to solved event or scene frames, for example "film.js:7 holds 12 frame numbers of score events; a shift in the score will not move them". Show the API for reading spans from the plan (`v.ev(id)` exists; add a documented `v.span(id)` / scene first and last) in `programs.md` and in the first-cut brief.
- **Evidence:** C1 and C5 changed 5 to 6 files in 6 of 6 runs and are the costliest notes ($0.35 and $0.39 median). movas-1 C5 RETRO: "Frame numbers are repeated in film.js, rows.js, s01.js, s01-open.movas and build_mix.py, so one shift touched five files."
- **Expected effect:** on films built after the change, a cascade note becomes a score edit (`do ... hold=` or `at=`) that moves every reader. On existing films, the warning is a list of the places to edit. Not measured.
- **Why generic:** duplicated frame constants are a failure mode of any program-driven film.

### I4. Let the mixer own a generated bed

- **Change:** add `music bed build="<cmd>"` (or a sound-row hook) so that `do` rebuilds the bed when its inputs or the length change. Check that the bed length matches the film length.
- **Evidence:** 6 of 6 C1 and C5 runs ran `build_mix.py` by hand; the index error in movas-1 C5; the ask in movas-2 C1.
- **Why generic:** any film whose music is generated, not a fixed file.

### I5. Aim `do` and `look` at what changed

- **Change:**
  1. After a hand edit, print the frame ranges whose picture hash changed ("picture changed: 240-255") and pick the focus frame inside them.
  2. Make `look` accept scene ids and the ids a program declares, such as transitions.
  3. Return an error, not a stack trace, for an unknown id.
- **Evidence:** frame 00680 on C2, C3, C4 and C6; "no event X1"; the stack trace at `cli.ts:568`; movas-3 C3 asked for "a `./movas do` summary line that says which scene's frames changed".
- **Expected effect:** one less `look` round on each program note, and scope proof for "nothing else changes" notes. It would not have fixed C2.
- **Why generic:** picture-hash diffs are already computed for `do` refusals.

### I6. Put row style in the score

- **Change:** let `text` lines carry `weight=` and `color=`, so `do <id> weight=600` works.
- **Evidence:** asked in 3 of 3 C6 RETROs.
- **Why generic:** style is the most common kind of text note.
- **Limit:** lower rank. C6 failed on wording for every arm, and the gain is about 1 turn.

**Not proposed:** a C2-specific progress rule, a "keep the formula's form" hint in the brief, or any check of iris radius. Each would be tuned to this note or this scorer.
