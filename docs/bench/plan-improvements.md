# Plan: movas improvements from the lean study

2026-11-24. Plan only: nothing here is built. Source: `docs/bench/lean-study.md` (Results, Phases 3 to 6) and the raw runs in `bench/lean-runs/`. The tool in the bench (`master` 5fddad0) has the same `tool/`, `runtime/` and `programs/` as this branch (no commits touch them since 5fddad0), so the file:line references below are to this repository.

Out of scope, planned elsewhere as bugs: the `purity` hash count (1770 against 1800), the `craft.sync` false warning, the `MOVAS_PORT` clash, `doctor` absolute paths, the S6 counter `text.unregistered` noise. Where an item here touches one of them, it says so.

Rulings applied: movas stays a general tool (every check below is generic, nothing film-specific); the browser stays; perf items are profiled first, state their expected gain, and land as one batch; shares of Remotion, never ratios.

## What the evidence says

### Where the note cost goes (phase 3, 18 movas and 18 Remotion runs, Sonnet low)

Medians per card from `lean-runs/phase3-table.json` and `N*-<arm>-*/metrics.json`. Tool calls and tool time come from each run's `stream.jsonl` (time from the tool_use timestamp to its tool_result).

| Card | movas output tokens (share of Remotion) | movas calls / Remotion calls | movas wall / Remotion wall | What the movas runs did that the Remotion runs did not |
|---|---|---|---|---|
| N1 text | 1,224 (74%) | 7 / 7 | 35 s / 51 s | nothing: one `do` landed it |
| N2 regroup | 3,250 (159%) | 16 / 8 | 82 s / 42 s | 3/3 ran `do s1.g1 "How a four-stroke / *engine* / works."` first. It wrote all three groups into `s1.g1` and printed DONE WITH NEW DEFECTS (off-frame). Each run then needed `do undo`, a read of `four.js`, and per-line edits |
| N3 retime | 2,351 (155%) | 10 / 6 | 118 s / 28 s | 3/3 ran `do s2.l_spark at=@start+240f`, which printed `DONE` and "picture: 0 of 1800 frames change, only the sound does". The program draws the label from the literal `F >= 450` (four.js:296 in the reference). Each run spent 2 to 4 calls finding it, then ran `purity` |
| N4 add sound | 1,958 (144%) | 10 / 6 | 40 s / 30 s | 2/3 hand edits lost a space (`text stroke2@start+90f`). The compiler accepted it; the plan failed with `no text s5.stroke2 @…/programs/lib.js:39`, twice (the pass retries), and the agent had to find the score line itself |
| N5 add label | 3,154 (107%) | 13 / 11 | 126 s / 63 s | `do insert` refused with the program line (good); hand edit; `purity` |
| N6 ratio | 2,503 (120%) | 8 / 6 | 91 s / 56 s | program-only edit; `purity` |

- Across all 144 phase-3 runs, output tokens track tool calls: out ≈ 456 + 202 × calls, r² 0.61. This is a correlation across arms and cards, used below only to size expectations: one avoided call is worth about 200 output tokens.
- `purity` ran in 9 of 18 movas runs: exactly the runs that edited `film/programs/` (N3, N5, N6), because `brief` and `do` (do.ts:1169, 1259) tell agents to. Tool time in `purity` per run: 35 to 99 s, median 63 s, in 1 to 4 calls. The median movas wall with `purity` time taken out is 42.2 s; Remotion's median wall is 42.0 s. So in this phase `purity` accounts for the whole wall gap (204% of Remotion) and model time does not.
- These `purity` calls all stopped early: the 1770/1800 bug exits after the full render (tool/purity.py:47), before any scene-alone render. A fixed `purity` renders the full film and then all six scenes, so one call will cost more than one of these calls did. The bug fix will cut the repeat calls (agents re-ran it after the false FAIL) and lengthen each call. Expected net: still the largest wall item in program-edit notes.
- `do` calls took 0.2 to 27 s under six-run contention (median about 5 s); the phase-4 note render alone is 1.6 to 1.7 s. A plan-cache miss starts a new renderer process (cli.ts:131-158), and one `do` can miss two to four times (after-edit plan, scan pass for the meaning delta, the look frame). Not profiled.
- `./movas brief` is 3,000 characters read once per run: input tokens, not output tokens. It is not where the output gap is.

### What the checks missed (phase 5)

| Plant | movas | Why it was missed (code) |
|---|---|---|
| d2 sound 4 frames late (`click_b:0.60+4f`) | missed | The score diff compares sound rows by scene, file and volume only, not frame (tool/movas.ts:695-697), so `check` saw no change. `film` measures one whole-film lag (tool/film_px.py:183-188) and per-cue rise; the impact that stays on the same cue keeps the rise at 35 dB, so the late click cannot show |
| d5 10 black frames (decor rect, f1400-1409) | missed (hint: `report` lists 6 texts cut 0.33 s) | Dead air counts only frames that draw nothing but `fill` and `shadow` (runtime/page.js:121-126); a full-frame `rect` counts as content. Its minimum is 1.5 s (page.js:128) |
| d1 text over its plate | caught only as off-frame | The plan pass checks text boxes against the frame edge (page.js:151) and against rects with an id that cover them (page.js:155-160), never against the plate it sits in |
| d3 +9 dB clip | warn (unvalidated) in `film` only | `craft.clipping` reads the encoded file and carries "Limit set on one film", so `do` and `report` never mark it. The mix itself is plain float arithmetic with no limiter (runtime/mix.ts:34-40), so the clip is known exactly before the encoder |

HyperFrames and fframes show the useful output form: the element, the time, the measured size against the container, and the size that would fit (`text_box_overflow`: "Text is 596px x 41px inside 300px x 64px… widen the container to at least ~596px or shrink font-size from 34px to ~17px"); fframes `audio analyze` gives per-scene peak and a clipped-sample count. GiveMotion's `short-hold` and HyperFrames `line_unread` cover d6, which movas already catches (`craft.read`). HyperFrames `measure cuts` and GiveMotion `analyze` list the black span only as a 0.33 s shot, with no flag.

## Ranked list

Gain per cost, highest first. Costs are estimates of work, not measurements. Gains are expectations.

| # | Item | Area | Gap it closes | Cost | Expected gain |
|---|---|---|---|---|---|
| 1 | `do`: a retime whose picture does not move is NOT DONE, with the program line | B | N3 155% tokens, 3/3 runs | small | about −3 calls, −600 tokens per retime note on a program-drawn line |
| 2 | Sound rows diffed by frame, plus `sound.offset` | A | d2 missed by every arm | small | d2 caught by `check`, `report` and `do`; no new output on a clean film |
| 3 | `do`: group markup on a one-group line is refused with the per-line commands; literal `*` flagged | B | N2 159% tokens, 3/3 runs | small | about −5 calls, −1,000 tokens per regroup note of this shape |
| 4 | Score errors point at the score line; the plan pass retries only transient failures | B | N4 144% tokens, 2/3 runs | tiny | about −2 calls, −400 tokens when a hand edit breaks an id; one plan pass less per deterministic failure |
| 5 | Purity for notes: one hash-only render against the cache's own pixel hashes (perf batch, profile first) | B/C | `purity` 63 s median tool time in 9/18 runs | medium | hypothesis: purity wall per program-edit note down by roughly half or more; needs an owner ruling on coverage |
| 6 | Blank spans and text gaps in the plan pass; flat-frame runs in `film` | A | d5 missed by every arm | small | d5 caught by `report`/`do` (plan) and `film` (pixels) |
| 7 | Mix-level clipping as a defect in `do` and `report` | A | d3 only a warn | small to medium | d3 reaches the `do` verdict |
| 8 | Text against its container in the plan pass | A | d1 away from the frame edge (not planted: hypothesis) | medium | overflow inside the frame caught, with the size that fits |
| 9 | Profile `do`'s fixed cost (perf batch) | C | `do` about 5 s per call against a 1.6 s note render (contended, unprofiled) | small to profile | hypothesis: 2 to 4 s per `do` call if renderer starts dominate |
| 10 | `do` word confirmation on program-drawn multi-line text | B | "Not confirmed on screen" on all N1 and N2 text edits | small | the verdict covers words; small token effect |

Render speed (area C) gets no engine item: see the last section.

---

## 1. `do`: a retime whose picture does not move is NOT DONE

**Gap.** N3 movas runs used 155% of Remotion's median output tokens and 10 calls against 6. In 3 of 3 runs, `do s2.l_spark at=@start+240f` moved the score event and its tick and printed `DONE … picture: 0 of 1800 frames change, only the sound does`. The program draws the label from a literal frame (`if (F >= 450) L.push(label(v, "l_spark", …))`), against the rule in tool/programs.md:23 ("Times come from `v.ev`"). The DONE also left picture and sound 30 frames apart, which is a sync defect `do` itself created.

**Design.**
- tool/do.ts:1124 refuses an edit with no picture change only when the edit is about the picture or the sound did not change. Add a third case: a time edit (`at=`, `hold=`, `insert` timing) on a line whose id the saved plan draws (`plan.drawn` and `checks.texts` carry `first` per id, runtime/page.js:139-147), where the edit moved the event but the id's first drawn frame did not move.
- Refuse with rollback, as the current branch does, and name the place: reuse `readersOf(run, id)` (do.ts:1131, already used for `insert`) to print the program line that names the id, then: "s2.l_spark moved to f420 in the score, but four.js:296 draws it from f450. Read the time with v.ev("l_spark"), then run plain ./movas do."
- Also scan that program line for the old frame number (absolute 450 or scene-local 270) to point at the literal; `wordsCheck` already walks program lines (do.ts:955-960).
- Hand edits: plain `do` (the hand-edit path, do.ts:1251) gets the same comparison per moved event, printed as a new defect `sync.drawn s2.l_spark: score f420, drawn from f450`.

**Cost.** About 40 to 60 lines in do.ts and one `test-rules` fixture (a program with a literal frame). No new pass: both plans are already computed.

**Expected gain.** On N3-type notes (retime a line a program draws), the agent learns the file and line from the first `do` and skips 2 to 4 exploring calls. By the 202-tokens-a-call fit, about −600 tokens a run, which would bring N3 from 155% toward 115 to 120% of Remotion. Wall: N3's extra wall is mostly `purity` (item 5), not this.

**Test.**
1. Replay the N3 rep-1 first command on a fresh copy of `bench/templates/movas/ref`: expect NOT DONE naming four.js:296. Apply the program change by hand, plain `do`: expect DONE with 30 frames changed.
2. False flag: the same retime on a line drawn from `v.ev` (fixtures/chat, a `text` line drawn by `programs/film.js`) must still print DONE with its frame count. Run `./movas test-rules` (78 tests) unchanged.
3. Re-run N3 ×3 at Sonnet low, each run on its own port, and compare calls and output tokens with the phase-3 rows. n=3 sees large gaps only; within 20% is a tie.

**Would not catch.** A program that draws a picture element with no text id (a dot, a flash) from a literal frame; a sound and a picture that drift apart in a film whose programs never matched the score to begin with (the comparison is against the saved version).

**Optional second step (first cuts).** A `check` warning `program.time_literal` when a program compares the frame against a number equal to the frame of an event whose id it draws. On the reference film this prints about ten true positives (S1 rows at 15/45/75, the six S2 labels), which is the point at first-cut time and noise at note time, so it belongs in `check`, not in the `do` delta. Hypothesis: it would have pushed the phase-1 agent to `v.ev` and made N3 a one-command note.

## 2. Sound rows diffed by frame, plus `sound.offset`

**Gap.** d2 (the S3 spark `click_b` 4 frames late) was missed by all eight arms. In movas the plant is a score fact, `fx/click_b:0.60+4f`, and the score diff cannot see it: `sfxSig` is scene, file and volume (tool/movas.ts:695), so `check`'s "what moved since the last save" and `impactText` (movas.ts:710) print nothing.

**Design.**
- Give each sound row its cause and offset at solve time. Attached sounds already have a stable key `${eid}#${i}` and a parsed offset (movas.ts:444-450); store `cause: eid` and `offsetFrames` on the `SfxRow`. `sfx` lines get `cause` = the event named in their `@` expression, else the scene start.
- In `impact` (movas.ts:695-700): match rows by scene, file, volume and cause (keys of `sfx` lines renumber on inserts, which is why the key is not used today), then report frame changes: `sound s3.spark1#0 fx/click_b: f660 -> f664 (+4f), now 4f after s3.spark1`.
- A new warning in `analyse` (tool/cli.ts:227-290), from the score, no pass needed: `sound.offset <row>: lands N f after/before its cause`, for attached sounds with a non-zero offset. It is keyed by row, so it is "known" once saved and "new" when an edit adds or changes an offset. `do` prints it among `new:` lines (do.ts:1165-1166).
- No change to `film`'s whole-film lag: that is the `craft.sync` bug owner's code. Note for them: the per-cue rise (film_px.py:189-195) cannot see one late sound when another sound stays on the same cue, as in d2.

**Cost.** About 40 lines in movas.ts and cli.ts, plus a `test-rules` case. Zero render cost.

**Expected gain.** d2 caught by `check` (moved-sound line), `report` and `do` (new `sound.offset`). On the clean engine film: no new lines, because its score attaches no sound with an offset (grep of `bench/templates/movas/ref/film/*.movas` for `sfx=…:vol+/-` finds none). The benchmark film is unchecked.

**Test.** Plant d2 on a copy of the reference: `check` prints the moved sound, `report` prints NEW WARNING `sound.offset`. Clean reference and the approved benchmark film (`patio-film`, read-only): count `sound.offset` rows; every row must be an offset written in the score. Re-plant with `-4f` (early) and with a moved cause event whose sound follows it: the second must print no offset change.

**Would not catch.** A sound on time against a late picture (item 1 covers text ids only); a clip with leading silence in its file. For the second, an optional addition: measure each clip's onset once at decode (runtime/mix.ts:7-17 already caches every clip as f32) and print "starts N frames after its cue: leading silence in <file>" when N ≥ 2. Hypothesis that this happens in practice; no plant tested it.

## 3. `do`: group markup on a one-group line

**Gap.** N2 movas runs used 159% of Remotion's median output tokens and 16 calls against 8. In 3 of 3 runs the first command was `do s1.g1 "How a four-stroke / *engine* / works."`. The brief tells agents to write ` / ` and `*` "only when the director spells out which words go in which group" (tool/brief_short.md), and this director did. In this film the three groups are three `text` lines (`g1`, `g2`, `g3`), drawn by `four.js`, which takes the accent colour from its own row table (four.js:278) and draws `*` as typed. `do` put all three groups into `s1.g1` and said DONE WITH NEW DEFECTS (off-frame). One run then tried `do s1.g2 "*engine*"`, which draws literal asterisks.

**Design.**
- In `do`'s text form, before any write: if the new words hold ` / ` or `*` and the target line's verb has no word groups (not `punch`/`dock`; the shape code in tool/do_edit.ts already knows the group count), refuse with NOT DONE and nothing changed.
- When the next k−1 lines in the scene have the same verb (the `g1`, `g2`, `g3` case), print the exact commands: `./movas do s1.g1 "How a four-stroke"`, `./movas do s1.g2 "engine"`, `./movas do s1.g3 "works."`, and "`*` is markup for punch and dock lines. On a text line the program draws it as typed; the accent comes from the program."
- A cheap generic backstop in `analyse`: a drawn text (page.js `drawn`) holding a literal `*` that its score text also holds is a new defect `text.markup`. Delta only.
- Brief: change the markup sentence to "…on a punch or dock line. When the groups are separate lines, run do on each line." (one line; the brief stays about 3 KB).

**Cost.** About 30 lines in do.ts, 10 in cli.ts, one brief line, one fixture.

**Expected gain.** Regroup notes on separate lines land in three `do` calls with no undo or program read: about −5 calls, about −1,000 tokens a run, which would bring N2 from 159% toward 110 to 120%. The size rests on the call fit and n=3.

**Test.** Replay the N2 first command on the reference: expect NOT DONE with the three commands; run them: DONE, accent unchanged on frame 95. False flag: a `punch` line with ` / ` in fixtures/chat must still split as today; `test-rules` unchanged. Re-run N2 ×3 at Sonnet low on own ports.

**Would not catch.** A note that also moves the accent to a line the program does not colour (still a program edit, which the refusal now says).

## 4. Score errors point at the score line

**Gap.** N4 movas: 144% of Remotion's tokens, 10 calls against 6. In 2 of 3 runs a hand edit produced `text stroke2@start+90f "Compression"`. The compiler took `stroke2@start+90f` as an id; the plan then failed in `programs/lib.js:39` with `no text s5.stroke2`, and `planPass` waited 1.5 s and ran the same failing pass again (do.ts:265-277).

**Design.**
- Compiler: an id holding `@`, `=` or a quote is an error `score.id` with `file:line` and the likely fix ("no space before the time?"). The score parser in tool/movas.ts emits `P.push({level:"error", …, loc})` for other syntax (movas.ts:447); same form.
- Plan errors of the form `no text <scene>.<id>` are mapped to the score: "the program asks for s5.stroke2; the score has no such line. Nearest id: stroke2@start+90f at s5.movas:10."
- `planPass` retries only failures that can pass a second time (`Failed to fetch`, `AddrInUse`, timeouts, per the known first-pass flake in CLAUDE.local.md). A program exception or a missing id fails once.

**Cost.** About 30 lines in movas.ts, do.ts and cli.ts.

**Expected gain.** About −2 calls (about −400 tokens) in runs where a hand edit breaks an id; about 1.5 s plus one plan pass less per deterministic failure. N4-sized notes would move toward 110 to 120% of Remotion.

**Test.** Fixture with the missing space: `check` exits 1 with `s5.movas:10`. False flag: every score in fixtures and the two films compiles unchanged (`check` 0 errors). Timing of a forced program throw: one pass, not two.

**Would not catch.** Other agent edit slips (BSD `sed -i` without `''`, which cost Remotion runs too).

## 5. Purity for notes (perf batch; profile first; owner ruling needed)

**Gap.** `purity` ran in the 9 movas runs that edited a program, at 35 to 99 s of tool time a run (median 63 s). Without it, the median movas wall equals Remotion's (42.2 s against 42.0 s). Each of those calls stopped after the full render because of the count bug; a fixed `purity` renders the full film and then every scene alone, each `--nocache` with its own renderer start (tool/purity.py:38-50, 66-68), "about as long as two full renders". This film keeps all six scenes in one module (`four.js`), so `--scenes=` cannot scope it: any program edit touches every scene.

**Design (for the perf batch).**
1. Profile first, alone on the machine: the fixed `purity` on the clean engine film (full and each scene, `MOVAS_TRACE` stamps in tool/cli.ts:66-73 and purity's own per-render times); a full `--nocache --noaudio` render with the encoder removed. State the expected gain from those numbers before building.
2. `render.ts --hashonly`: draw and read back as now, hash at the existing point (runtime/render.ts:214), skip the ffmpeg encoders and concat. Store each drawn chunk's per-frame pixel hashes beside its cache entry (the cache check is render.ts:257).
3. `purity --since-save` (and `do` calling it when `programsChanged`, do.ts:1169): one `--hashonly --nocache` render of the whole film, compared frame by frame with the stored hashes of the cached chunks whose keys match. A chunk drawn by a note render started on a fresh page, so it stands for "drawn alone"; a chunk from an earlier full render stands for "drawn after its history". A difference beyond `--noise` is a defect, reported as today.
4. Keep the full scene-alone `purity` for first cuts, runtime changes and before a master. Changing what a note-time purity proves is a safety trade, so it needs Eduardo's ruling.

**Cost.** Medium: a render flag, a cache sidecar, a purity mode, about 150 lines, plus re-running the class of bug it guards (the WebGL unpack leak, `46d3dfb`) as a regression plant.

**Expected gain (hypothesis until step 1).** On the benchmark film the page alone was about 19.4 s of a 34 to 39 s full redraw (CLAUDE.local.md), so a hash-only full pass may cost about half a full redraw, against about two full redraws plus six renderer starts today. Expected: purity wall in a program-edit note down by roughly half or more, and one `purity` call fewer when `do` runs it. With the movas note wall at 204% of Remotion's and purity carrying the whole gap here, this is the largest wall item.

**Profile (2026-11-24).** Clean engine film (1,800 frames), fresh copy, M3 Pro, no other render running (one idle Remotion headless shell from an earlier run, 0% CPU; load average about 4 from desktop apps). Two runs of each; the runs agree within 0.2 s.
- Measured, fixed `purity` (PASS, 0 frames differ): 17.3 s and 17.1 s wall. Per render (purity's own times, run 1 / run 2): full 7.2 / 7.1 s, s1 1.0 / 1.0, s2 2.0 / 1.9, s3 1.5 / 1.5, s4 2.0 / 1.9, s5 1.9 / 1.9, s6 1.5 / 1.5. The six scene renders take 9.9 s, 58% of the wall.
- Measured, fixed cost per render (`MOVAS_TRACE`): shell up at about 0.2 s, plan done at about 0.33 s, concat and read-back about 0.1 s. Over seven renders that is about 3 s of the 17 s.
- Measured, the full render alone (`--nocache --noaudio --preset=ultrafast --pixhash`, as purity runs it): 7.4 s wall both runs; `ms.frames` 6.76 s, `ms.concat` 0.08 s, plan 0.4 s. Page: draw 1.2 s, readback 4.7 s, send 0.09 s, loop 6.7 s, waiting on Deno's acks 0.63 s. CPU was about 20% idle in the frames phase (rough `top` samples). At ultrafast the render is page-bound, not encoder-bound.
- Inferred, encoder removed: the page could gain at most its ack wait (0.63 s) plus concat and read-back (about 0.15 s), so a `--hashonly` full pass costs about 6.5 to 7.3 s, 88 to 100% of today's full render. Skipping the encoder buys at most 0.8 s.
- Inferred, the design (one `--hashonly --nocache` full pass, compared with stored chunk hashes): about 6.5 to 7.5 s against 17.1 to 17.3 s today, 38 to 44% of fixed purity's wall, about 10 s saved a call. Nearly all of the saving comes from dropping the six scene-alone renders, not from skipping the encoder: the same comparison on a normal `--nocache --pixhash` render would cost about 7.4 s, 43%. Assumptions: the stored hashes exist for every chunk the note drew, the comparison costs well under 0.1 s, and the machine is quiet.
- Not reproduced: the benchmark's 35 to 99 s of `purity` tool time (median 63 s), which stopped after the full render. Alone, that full render takes 7.4 s. The rest of that time was not measured here (contention from parallel arms is the likely cause, not checked).

**Test.** Plant the unpack leak (set `UNPACK_FLIP_Y_WEBGL` in a GL program and do not restore it) and confirm `--since-save` fails after a note render that started mid-film. Clean film: `--since-save` passes three times in a row at `--noise=2`. Timing: paired runs, one render at a time, with `render.lock`.

**Would not catch.** A latent leak in code the note did not touch, in a scene no render has yet started alone (the full purity still covers it); leaks that change only encoded output (none known).

## 6. Blank spans and text gaps (d5)

**Gap.** No arm flagged 10 black frames. movas printed only a hint: six S5 texts "full 9.67s (was 10.00s)".

**Design.**
- Plan pass (runtime/page.js, in the frame loop at 131-170): a frame is flat when the last opaque op that covers the whole frame (a `fill`, or a `rect` at `0,0,W,H` with opacity ≥ 0.99, decor or not) has nothing with opacity > 0.05 drawn after it. Collect runs of flat frames. Add `blank` to the `say` payload (page.js:212).
- Per text id, record gaps: frames where an id that was drawn is absent and then returns within 1 s (`textStats` already has `first`, `last`, `frames`, page.js:147; add the run).
- `analyse` (cli.ts): `blank.span <scene>: f1400-1409 (10 frames) inside the scene, 6 texts vanish and return` as a defect when the run is shorter than the dead-air floor (page.js:128), has non-flat frames on both sides, and does not start on a scene's first frame. A gap that is not flat prints `text.gap <id>: absent f…-f…` as a warning. Keys by scene and count, like `dead.air` (cli.ts:279-283).
- `film` (tool/film_px.py:56-70 already decodes every frame to gray at 270x480): flat frames (standard deviation under 1.5 levels), in runs that start and end on a hard cut (MAD jump), shorter than 1 s, as a `craft.blank` flag. This also sees a GL stage that draws black, which the plan cannot.

**Cost.** About 40 lines in page.js and cli.ts, 15 in film_px.py. Plan-pass cost: one walk of the list per frame, which the loop already does for `drawsSomething`.

**Expected gain.** d5 caught by `report` and `do` (plan) and by `film` (pixels).

**Test.** d5 plant: `report` prints NEW DEFECT `blank.span s5 f1400-1409`. False flags: clean reference (S1 opens on its background for 15 frames from film start: bounded on one side, so not flagged), the approved benchmark film, fixtures/chat and fixtures/debt; target zero raw hits, each hit read on a frame. A dip to black with a ramp must not flag in `film`.

**Would not catch.** A black flash at a scene's first frame (excluded on purpose); a frame that is near-black but not flat (a dim overlay); one-frame drops of a picture element with no text id.

## 7. Mix-level clipping as a defect (d3)

**Gap.** `film` saw d3 (325 samples at full scale, f75-77) as `warn (unvalidated)`, exit 0, and `do` would not mark it. The movas mix is a plain float sum with no limiter (runtime/mix.ts:34-40), so the clip exists before the encoder and its frames are known exactly.

**Design.**
- After the sum (mix.ts:40, or in runtime/audio_worker.ts:10), count samples with |x| ≥ 1.0 and group them into frame runs; return peak dBFS and the runs.
- `do`: when the score diff (item 2) shows a sound row added, moved or with a new volume, run the mix in process (clips come from the decode cache, mix.ts:10-11) and print `sound: peak -1.6 -> +3.0 dBFS; clips f75-77` with a new defect `sound.clip`. Over 1.0 in the float mix is a fact of the format, not a taste limit, so it is a defect, not an unvalidated rule. Peak above −1 dBFS but under 0 is a warning (encoder overshoot; EBU R128 sets −1 dBTP).
- `report` gets the same from the last render's mix if one exists. Write only `peakDb` and `clipRuns` to the manifest (the 2026-11-08 cut removed other manifest fields; do not bring them back).

**Cost.** About 40 lines. Hypothesis: the in-process mix costs tens to a few hundred ms on a 60 s film (5 stems of 5.76 M floats); measure it inside the perf profile.

**Expected gain.** d3 reaches the `do` verdict (DONE WITH NEW DEFECTS). N4-type notes get a sound line in `do` instead of only "not checked: sound".

**Test.** d3 plant: `do` on the volume edit prints `sound.clip f75-77`. False flag: float-mix peak of the clean engine film and of the benchmark film must be under 1.0; if either is not, the threshold is wrong and the item stops. Timing of the in-process mix.

**Would not catch.** Clipping made by the AAC encoder on a mix that peaks just under 0 dBFS (only the warning covers it); anything audible that is not clipping.

## 8. Text against its container (d1 away from the edge)

**Gap.** movas caught d1 only as off-frame, because that plate sits 0 px from the right edge after the overflow. HyperFrames and fframes name the overflow itself and the size that fits. An overflow inside the frame was not planted, so the miss is a hypothesis.

**Design.**
- In the plan loop (page.js:142-161), for each text item with opacity ≥ 0.9: its container is the last `rect` drawn before it, id or not, opacity ≥ 0.5, area under a quarter of the frame, whose box holds the text's centre and whose height is at least the text box's height. Overflow when the text box passes the container by more than 4 px on a side, in frames where the text is not scaling (the S1 pop overshoots for 6 frames). Record id, container box, text box and frame count.
- `analyse`: defect `text.overflow s2.l_crank: 596 px wide in a 300x64 plate, over by 148 px left and right, f315-599; widen the plate to at least 600 px or use size 17 px or less`. Computing the fitting size is one division (the plan has `px` per text).

**Cost.** About 50 lines. False-flag risk is the real cost: highlight bars behind one word, progress bars, underlines.

**Expected gain.** Overflow inside the frame caught with the fix stated, in `report` and `do`.

**Test.** Plant `l_spark` = "Spark plug and ignition coil" (about 450 px on a 300 px plate centred at x 540, inside the frame): NEW DEFECT `text.overflow`, and no off-frame defect. Re-plant d1: both lines. False flags: clean reference, benchmark film (chat bubbles shrink to fit; Eduardo ruled them correct), fixtures; target zero raw hits before it ships. If any remain after the rules above, ship it as a warning.

**Would not catch.** Text in `html` ops (the bake clips at its box, programs.md); text over a container drawn as an image or a GL stage; a container drawn after the text.

## 9. Profile `do`'s fixed cost (perf batch)

**Gap.** Under six-run contention, single `do` calls took about 5 s (0.2 to 27 s); a note render alone is 1.6 to 1.7 s (phase 4). Each plan-cache miss runs `render.sh --planOnly` as a new process (cli.ts:131-158), which pays the renderer start (about 0.2 s shell, 0.38 s module installs, 0.8 s plan, from CLAUDE.local.md). A text `do` misses for the edited plan, the scan pass for the meaning delta (cli.ts:181) and the look frame.

**Design.** Profile only, in the same batch as item 5: `MOVAS_TRACE` on one N1 and one N3 `do`, alone on the machine. If renderer starts are most of it, the candidate is one renderer process per `do` that serves the plan, the scan and the still in turn. State the expected gain from the profile before building.

**Cost.** Under an hour to profile.

**Expected gain.** Hypothesis: 2 to 4 s per `do` call; at 1.6 `do` calls a run, about 3 to 6 s of a 42 s Remotion-median note.

**Profile (2026-11-24).** Clean engine film (1,800 frames), current working tree, M3 Pro. One fresh copy per run, each re-baselined with `save` and one plain `do`, then the timed `do` with `MOVAS_TRACE` in the copy's `.work`. No other movas render ran; one idle Remotion headless shell from an earlier run sat at 0% CPU; load average about 3.8 from desktop apps. `do` no longer runs a note render (no preview chunks): its renderer starts are plan passes, scan passes and one still. The in-process mix (`mix.level`) costs 1 ms on the text note and 51 to 53 ms on the retimes.

| `do` (runs) | Wall, measured | Renderer starts, measured (ms each, as `render.cli` sees them) | Starts' share | Rest |
|---|---|---|---|---|
| N1 text, `s1.g2 "motor"` (3 fresh) | 2.31 to 2.35 s | 3: edited plan 485 to 496, still 521 to 535, scan of the edited film 952 to 973 | 85% | 0.31 to 0.35 s |
| N1 warm repeat, same copy after `do undo` (1) | 0.85 s | 1: still 496 (plan and scan cache hits) | 58% | 0.35 s |
| N3 refused, `s2.l_spark at=@start+240f` (3 fresh) | 0.64 to 0.65 s | 1: edited plan 487 to 493 | 76% | 0.15 s |
| N3 landing (3 fresh) | 3.41 to 3.45 s | 4: edited plan 531 to 533, still 538 to 549, scan of the edited film 946 to 956, scan of the saved film 948 to 952 | 87% | 0.40 to 0.47 s |

Every `at=` retime in this film is refused now (s1.g2, s1.sub, s2.caption, s4.order, s5.stroke2, s6.w1 were tried; each program draws from a literal frame), so the landing N3 run is the path the refusal names: the score line `l_spark @start+270f` set to `+240f` and the literal `F >= 450` in `four.js:296` set to `420` by hand, then plain `./movas do`. The program edit is what adds the fourth start (the saved film's scan).

- Measured, inside one start (`render.ts` laps): launching Deno for `render.ts` 50 to 70 ms (the `render.cli` time less the render's own end); compile and cache keys about 10 ms; shell boot to the page's hello about 190 to 205 ms; hello to plan 230 to 270 ms on a plan pass (the page's plan pass itself 125 to 127 ms), 670 to 680 ms on a scan pass (plan pass also 126 ms), 100 to 115 ms on a still, then 75 to 90 ms to draw the still and about 70 ms to write it.
- Inferred from those laps: module installs about 0.1 to 0.15 s a start; the extra 0.45 s of a scan pass is the scan rows and their per-row file appends. The fixed cost of one start (Deno launch, shell boot, installs) is about 0.35 to 0.4 s; the rest of each start is work a shared process would still do.
- Measured, by hand with `render.sh` on one copy (3 rounds): the scan pass and the still run one after the other in 1.52 to 1.58 s and side by side in 1.03 to 1.05 s.

**Expected gain of the candidate (inferred).** One renderer process per `do` removes every start but the first: 2 on N1, 3 on the landing N3, none on the refused N3 or the warm repeat. At 0.25 s a start (if the page reloads for each job, keeping the program state isolation that `purity` guards) to 0.4 s (if the page and its installed modules are reused across jobs): 0.5 to 0.8 s on N1, 21 to 34% of its wall; 0.75 to 1.2 s on the landing N3, 22 to 35%. At 1.6 `do` calls a run that is about 0.8 to 1.9 s, 2 to 5% of a 42 s Remotion-median note. The hypothesis of 2 to 4 s a call does not hold: all renderer starts together take 2.0 s of the N1 `do`, and most of each start is pass work, not fixed cost. Assumptions: this film (the benchmark film's plan pass is about 6 times longer, 0.8 s, which raises the pass work but not the fixed cost a shared process removes); a quiet machine (the benchmark's 5 s `do` calls ran under six-run contention, not reproduced here).

Cheaper alternatives with a similar or larger gain (inferred, not built): run the still beside the scan pass (measured above: 0.5 s off N1, about 21% of its wall, with no change to the renderer); start the scan passes beside the edited plan pass, which would bring N1 near 1.4 s and the landing N3 near 1.5 s if four concurrent starts scale like two (only two were measured); or let one pass write both the plan and the scan of the edited film, which drops one start and one duplicate plan pass, about 0.5 s.

**Would not catch.** n/a (speed only).

## 10. `do` word confirmation on program-drawn text

**Gap.** Every N1 and N2 text edit printed "Not confirmed on screen: … is drawn by a program. Check the frame", although the reference's program gives its text ops the score id (four.js:30). For N1, `wordsProof` compares the new words with the `|` line-break marker (`now = lower(newWords)`, tool/do_edit.ts:317, 326) against drawn texts that the program has split at `|` into lines. That explains N1; why N2's "How a four-stroke" is not confirmed is not known.

**Design.** Compare against the drawn lines of an id joined in draw order, with `|` and markup removed on both sides. Find the N2 cause before changing anything.

**Cost.** Small once the cause is known.

**Expected gain.** `do` confirms words on screen. Token effect small: agents read the frame anyway, and Remotion agents read a still too.

---

## Render speed (area C)

No engine change is proposed. The evidence does not support one:
- Notes and no-ops already cost 8% and 5% of Remotion's render time, and in phase 3 no agent ran a full redraw (the harness re-rendered after the run). Note cost was model time and `purity`, not rendering.
- The full redraw (46% of Remotion's) is bound by x264 CPU on the master preset (`docs/perf-full-redraw.md`); page-side moves did not shift it. fframes (27%) and Kinetograph (43% on the Remotion reference) are browserless, which the standing ruling rules out.
- The two speed items that bear on agents are items 5 and 9. Both start with a profile and land together as one perf batch.

## Not confirmed

- The token savings in items 1, 3 and 4 come from a calls-to-tokens fit (r² 0.61, 144 runs, all arms) and n=3 per card. They are expectations until the notes are re-run.
- Item 5's gain: how long a fixed `purity` takes on this film, and what a hash-only render costs, were not measured. The 63 s median is from calls that stopped early.
- Item 8: no plant tested overflow inside the frame.
- Item 9: where `do`'s time goes was not profiled; contention inflates every number in phase 3.
- Item 10: the cause for N2.
- Whether the float-mix peak of the clean films is under 1.0 (item 7), and whether the benchmark film attaches sounds with offsets (item 2; the engine reference has none).
- Phase 6's per-sound onset measure on the encoded file is replaced here by a score-level check (item 2), because the movas mix places every sound where the score says. If the `craft.sync` fix finds a real offset in the mux, the encoded-file measure comes back.
