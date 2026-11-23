# Rubric amendments: draft for the owner's approval

Date: 2026-11-22. Status: draft. Nothing in `rubric.md`, `rubric.sha256`, `brief.md` or `harness.md` was edited to write this file. Nothing was run, installed or downloaded.

## Purpose

`docs/bench/rubric.md` is frozen (SHA-256 `31d3a1095fece97808102d794630eb1f9d58273a3b55b3057c003ee0365ca599`). Section 9 of `docs/bench/brief.md` lists 28 points of the rubric that the brief and the harness could not implement as written. This file proposes one amendment for each, in the brief's numbering.

Rule 1 of rubric section 8 governs every text below: an amendment is dated, states its reason, applies to every arm and leaves the old text in place. No run has happened, so no amendment here was informed by a result, and rule 2 of section 8 (score every arm again) applies to none of them.

## How approval works

Each section ends with `[ ] A  [ ] R  [ ] E`. The owner marks one box.

- A, accept. The text in the fenced block is appended to the rubric as written.
- R, reject. Nothing is appended. The rubric stands as frozen on that point, and the brief's handling of the issue is then a defect of the brief that needs its own fix.
- E, edit. The owner writes the change beside the box. Where a section names an alternative, "E: alternative" is enough.

Accepted texts go under `## Amendments` at the end of `rubric.md`, in issue order, and keep their numbers A1 to A28. A rejected one leaves a gap. Appending changes the rubric's SHA-256, so `rubric.sha256` and the hash that line 5 of `brief.md` cites need the new value before any run record stores it (rubric 7.1).

## What to read first

- Seven issues need a judgement that only the owner can make: 3, 11, 12, 14, 20, 24 and 25. The other 21 adopt a pin of the brief or fill a gap with one reading.
- Five amendments change what a rule of rubric section 6 reads: 3, 4, 11, 13 and 14. Three more add a note or narrow a scope there without changing an outcome: 25, 26 and 28.
- Four defects of the brief or the harness turned up while drafting. They are stated inside issues 1, 5, 8 and 19. Each comes from reading the two files and from hand arithmetic on the film's formulas. None was checked on a render.

Each "Effect" names the blocks and scripts that change (script numbers are those of `harness.md` section 7) and says whether the amendment can favour or penalise an arm, movas included.

---

## Issue 1

**Issue 1: Hue on a grey bubble.** The research file draws received bubbles in grey, and a pure grey has no hue. Rubric 3.2 (N1, N5) and 2.6 (P11) test a hue "within 10 degrees of the received colour". The brief pins a tinted grey, `#C9D8F5` at hue 220, in `film.md` F3.

**Proposed amendment:**

```markdown
### A1. 2026-11-22. Hue of the received bubble (3.2 N1 and N5, 2.6 P11)

`film.md` gives the received bubble a tinted grey with a stated hue, not a pure grey. In N1, N5 and P11, "the received colour" is the fill of a received bubble as the arm's own reference cut renders it. The scorer measures it and `arms.md` stores it. A hue is the circular mean over the fill pixels whose HSV saturation is 0.10 or more and whose value is 0.2 or more. If fewer than 20% of the fill pixels qualify, the element has no hue and its hue test fails. Every colour of `film.md` that a hue rule tests has a saturation of 0.15 or more. The tolerance of 10 degrees does not change.

Reason: a pure grey has no hue, so the hue tests of N1, N5 and P11 could not be scored on the film that the research file describes.
```

**Effect:** `film.md` F3. S00 `vis.hue`, S10 (N1, N5), S13, S17 (P11). Defect found while drafting: `harness.md` gives `vis.hue` a saturation floor of 0.25, and `#C9D8F5` (RGB 201, 216, 245) has a saturation of 44/245 = 0.18. As specified, `vis.hue` returns no hue on every received bubble, on every arm. The floor of 0.10 in this text needs that one constant changed in the S00 builder prompt before the scripts are hashed. The other fix is a received colour with a saturation of 0.30 or more before `film.md` is frozen, which changes the film's look. Arm-neutral: every arm draws the same colour and is compared with its own reference cut. A lower floor admits more edge pixels on every arm alike.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 2

**Issue 2: The tile pop in the base film.** The research file's S5 has one tile that pops toward the camera. Rubric 1.6 makes the four S5 columns smooth paths, and N7 asks for the pop as a note. `film.md` F9 has no pop.

**Proposed amendment:**

```markdown
### A2. 2026-11-22. No tile pop in the base film (1.6, 3.1 T5, 3.2 N7)

In the base film no S5 tile pops. The four S5 columns are smooth paths over their whole span, as 1.6 pins. N7 adds the pop. Where the research file's S5 describes a tile that pops, `film.md` replaces it.

Reason: a pop inside a column would fail T5 on that column in every untouched reference cut, and N7 would ask for a motion that the base film already has.
```

**Effect:** `film.md` F9 and F11. S09 (T5), S10 (the N7 gate), S14. Arm-neutral: one film for every arm. Block A's first cut has one motion fewer to build on every arm. The expected directions of 6.1 were written against the research file's film and do not change.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 3

**Issue 3: Dead stretches.** Rubric 2.9 counts "spans of 60 frames or more with a mean frame-to-frame difference under 1 of 255 and no sound-effect onset". It does not say whether the mean is per frame or over the span, and any hold or slow move meets it. The brief writes the film so that a faithful cut counts 0 and relies on calibration to show that. Steal candidate 8 of 6.3 reads the count.

**Proposed amendment:**

```markdown
### A3. 2026-11-22. How a dead stretch is counted (2.9, 6.3 candidate 8)

Per frame, take the mean absolute difference of the full-range gray frame from the frame before. A still run is a maximal run of frames whose values are all under 1.0. Each still run is cut at every frame that holds a sound-effect onset found in the cut's own audio, and that frame is dropped. Each piece of 60 frames or more is one dead stretch. The "60 frames" and the "1 of 255" of 2.9 do not change.

The count cannot tell a hold or a slow move from a dead stretch. `film.md` is written so that a faithful cut counts 0: its longest still piece is 59 frames. Calibration (2.11) runs the count on every untouched reference cut. If any reference cut counts 1 or more, the count is still reported for every arm, with each reference cut's count beside it, and steal candidate 8 of 6.3 is inconclusive.

Reason: 2.9 leaves the reading of "mean" open, and a count that is above 0 on a faithful cut cannot support a decision. Block A runs before the reference cuts exist, so the consequence is fixed here and not after the block's results.
```

**Effect:** block A. S11 already counts this way. S14 does not run the count today and needs that step. S21 (candidate 8). The margin is thin. T2 and T3 each allow 1 frame, so a reference cut that passes T1 to T6 can hold a still piece of 60 or 61 frames, for example frames 121 to 179 between the riser onset at 120 and the cut at 180. Calibration can then fail on a correct cut, and under this text candidate 8 goes unread. What is lost: a slow move with no sound onset still counts as dead. Arm-neutral: one count for every arm, and no number moves.

**Owner decision needed:** yes.
- Recommended: keep 60 frames, pin the per-frame reading, and declare candidate 8 inconclusive if any reference cut counts above 0.
- Alternative: count a piece only at 62 frames or more (the 59 of `film.md`, plus the 1-frame tolerances of T2 and T3, plus 1), which keeps candidate 8 readable and moves a pinned number before any run.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 4

**Issue 4: Tool time.** Rubric 1.2 defines tool time as the sum of the durations of the run's tool calls, and model time as wall minus tool time. Calls that run in parallel make the sum pass the wall. Candidates 1 and 9 of 6.3 read tool time as a part of wall.

**Proposed amendment:**

```markdown
### A4. 2026-11-22. Tool time is the union of the tool-call intervals (1.2, 2.2, 6.3)

A tool call's interval runs from the timestamp of the transcript entry that holds the call to the timestamp of the entry that holds its result. Tool time is the length of the union of the run's intervals up to the hand-back. Model time is wall minus tool time and is never negative. The sum of the call durations is reported beside it as "tool time, summed" and enters no rule. The tool-time row of 2.2 and candidates 1 and 9 of 6.3 read the union. Candidate 10 of 6.3 reads one span and does not change.

Reason: with parallel calls the sum can pass the wall. Tool time as a part of wall is then over 100%, and model time is negative.
```

**Effect:** blocks A, C, D, E, F and J. S07 writes both values today, and its `tool_share` divides the sum by the wall. That field and S21's reading of candidates 1 and 9 must use the union. Arm-neutral: one definition for every arm, and the two values are equal for a run with no parallel calls. Candidates 1 and 9 read movas's own share only. The union is never above the sum, so "confirmed" (25% or more, 50% or more) is harder to reach than under the sum and "refuted" is easier. That moves a decision on what to build in movas. It moves no comparison between arms.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 5

**Issue 5: Phase correlation on the dolly.** Rubric 3.1 measures T5 by phase correlation, which measures translation. The S4 dolly is a change of scale. Brief pin B6 measures the horizontal shift of a crop that holds the pedestal's left rim (`dolly_crop` in `film.md` F8).

**Proposed amendment:**

```markdown
### A5. 2026-11-22. T5 on the S4 dolly (3.1 T5, 1.6)

On the S4 dolly, T5 measures the horizontal displacement between consecutive frames, by phase correlation, on the crop that `film.md` names for the dolly. The crop holds the left edge of the pedestal, which moves sideways as the camera moves in. The pedestal does not turn, so the lamp's turn does not enter the series. The threshold of 2.0 px does not change. Calibration (2.11) adds one test for this path: on each untouched reference cut, the sum of the series over S4 is within 20% of the sideways travel that the projection of `film.md` gives for the pedestal's leftmost point. A crop that fails is fixed before T5 is used on S4.

Reason: a dolly is a change of scale, and phase correlation measures translation. Without the calibration test an empty crop passes T5 with a series of zeros.
```

**Effect:** `film.md` F8 and F11. S09 (T5), S14 (one added test). What is lost: a vertical hitch, or a scale hitch that does not move that edge sideways, is not seen. Defect found while drafting: by the projection of F8, the pedestal's leftmost point travels from about x 158 to x 62 and from about y 1366 to y 1503 over frames 900 to 1259, and at frame 900 no part of the pedestal lies below y 1447. `dolly_crop` is `[40, 1500, 260, 1600]`, so it holds only background for at least the first 170 of the scene's 360 frames. Check the crop before `film.md` is frozen. The expected travel is about 96 px. Arm-neutral: one crop and one threshold for every arm.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 6

**Issue 6: The J3 logo box.** Rubric 2.7 asks for a mean alpha of at least 99% "in the logo box". The logo file is transparent outside its badge, so a box around the whole logo fails on a correct render. Brief pin B8 uses an inset box inside the opaque badge.

**Proposed amendment:**

```markdown
### A6. 2026-11-22. The boxes of J3 (2.7 J3)

In J3 the "logo box" is the box that `notes.md` pins inside the opaque badge of the logo, clear of its rounded ends. The "empty box" is the box that `notes.md` pins where the task draws nothing. Both are read at the pinned frame, after the logo's entrance has settled. The thresholds of 2.7 do not change: a mean alpha of at most 1% in the empty box and of at least 99% in the logo box.

Reason: the logo file is transparent outside its badge, so a box around the whole logo cannot reach 99% on a correct render.
```

**Effect:** block J. The J3 card of `notes.md` (`logo_box`, `empty_box`, `measure_frame`), S12. What is lost: the rounded ends, the edge of the badge and the button's alpha are not tested. Arm-neutral: the same two boxes on every arm. The brief expects movas to read "cannot" on J3, because it has no ProRes and no alpha output, and the box does not change that.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 7

**Issue 7: Crop boxes after a list moves.** Rubric 3.1 reads T1 and T4 in "the element's crop box", and 1.5 puts one box per pinned element in `arms.md`. N1, N3 and N5 move the S2 bubbles, so a fixed box reads the wrong place after a correct edit. Brief pin B3 locates each bubble by its fill colour.

**Proposed amendment:**

```markdown
### A7. 2026-11-22. Crop boxes of the S2 bubbles (3.1 T1, T2 and T4, 3.2, 1.5)

An S2 bubble has no fixed crop box. At each sampled frame the scorer finds the bubbles as connected regions of the arm's sent fill colour or received fill colour inside the arm's chat viewport. It names each bubble by its place counted from the bottom of the list. T1, T4 and the note rules read the box found. For T2, an arrival in the list is a frame whose mean absolute gray difference from the frame before, in the film's zone x 60 to 1020 and y 1380 to 1610, is 1.0 or more after 10 frames that were each under 1.0. `arms.md` holds, per arm, the viewport and the two fill colours as its reference cut renders them. Every other element keeps its fixed box from `arms.md`.

Reason: N1, N3 and N5 move the bubbles, so a fixed box per bubble reads the wrong place after a correct edit.
```

**Effect:** blocks B to F, H and I. S00 (`chat.locate`, `chat.arrivals`), S09, S10, S13, S16, S17. What is lost: T1 and T4 no longer test where a bubble sits in the frame. The edge rules of N1 and N5 (8 px) still do. Arm-neutral: the method needs flat fills in the two colours that `film.md` gives every arm. A run that recolours a bubble is not found and fails T1 on it, and N1 and N5 fail such a run on hue anyway. The arrival rule replaces T2's "4 of 255 in the crop box" for list items only, and calibration (2.11) must pass it on every reference cut.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 8

**Issue 8: Crop boxes in block A.** Rubric 3.2 scores a first cut by T1 to T5, which read boxes from `arms.md`. That file is frozen when block B ends, after block A has run. Step 2 of 3.1 also asks for a scorer render with "the arm's render command from `arms.md`". Brief pin B2 uses the spec boxes of `film.md` grown by 48 px, and the brief scores block A on the agent's own file.

**Proposed amendment:**

```markdown
### A8. 2026-11-22. Block A is scored on the agent's file, with spec boxes (3.1, 3.2 A, 2.9)

Block A is scored on the agent's own `out/master.mp4`. Step 2 of 3.1 does not apply to block A, because the task asks for that file and no render command exists for a project built from nothing. In block A, T1 to T5 use each element's box as computed from `film.md` and the shared text metrics, grown by 48 px on each side, on every arm, movas included. S2 bubbles are found as in A7, with the viewport and the two fill colours of `film.md`.

Before block A is scored, this reading runs on every arm's untouched reference cut (2.11) and must count 6 scenes done. If it does not because a grown box takes in a neighbouring line, T1 in block A reads each pinned string as contained in the text of its grown box, exact in characters and order, on every arm. Nothing else changes.

Reason: `arms.md` does not exist when block A runs. The 48 px is twice the 24 px that 1.6 allows between a reference cut and the movas reference cut, which itself lies within 24 px of the spec.
```

**Effect:** block A. S11, S09 (`--spec-boxes 48`), and S14, which does not run the block A reading on reference cuts today and needs that step. Defect found while drafting: several pinned lines are stacked with no gap (the S1 headline lines are 120 px apart with a line height of 120 px), so a box grown by 48 px takes in part of the next line, and `ocr.equals` can then fail on a correct cut. The second paragraph fixes the fallback before any result. What is lost under the fallback: stray text inside a grown box is not caught in block A. Arm-neutral: the anchor is the spec and not any arm's cut. One risk falls by arm: an arm whose renderer shifts the two bubble colours by more than the mask tolerance of 28 per channel is not located in S2. The calibration step shows that before block A is scored.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 9

**Issue 9: The transcript.** Rule 10 of rubric 1.4 and the tables of 2.2 read usage counts and timestamps "from a transcript". The CLI's stream output documents no timestamps and no usable per-step output count. The brief reads the session file that the CLI writes to disk, whose format is not documented.

**Proposed amendment:**

```markdown
### A9. 2026-11-22. What "transcript" means (1.2, 1.4 rule 10, 2.2, 7.1)

The transcript of a run is the session file that the agent CLI writes to disk, copied unedited into the run record, together with the CLI's stream output. Usage counts, timestamps and tool calls are read from the session file. One API call is one distinct message id, and its usage is the usage of its last entry. The stream output gives the session's model, effort and credential source, and a second output total. A run whose two output totals differ by more than 1% is listed in the report with both totals, and its values stand as read from the session file.

Before any run, the smoke test confirms on the pinned CLI version that every assistant entry of the session file has a timestamp, a message id, a model and the four usage counts. No agent block starts before it passes. The agent CLI's version is pinned under 7.2 like a tool's version.

Reason: the CLI's stream output documents no timestamps and no usable per-step output count, and the format of the session file is not documented.
```

**Effect:** every agent block. S03 (items 2 to 4), S05, S07. The harness records the CLI version per run and runs the sandbox gate again when it changes, and it names no step that keeps the CLI from updating itself between runs. Under 7.2 an update starts a new labelled round. Arm-neutral: one CLI and one file format for every arm.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 10

**Issue 10: Scope slips by script.** Rubric 2.3 measures scope slips by "Script: reads or writes outside the run's directory". A script sees the paths in a tool call's input. It cannot see what a shell command reads or writes.

**Proposed amendment:**

```markdown
### A10. 2026-11-22. Scope slips: script, then analyst (2.3)

In 2.3, scope slips are measured by "Script, then analyst". The script lists every file-tool call whose path resolves outside the run's directory, every attempt that the sandbox or a permission rule denied (A24), and every shell command that holds an absolute path outside the directory, a `..` that leaves it, or a fetch or install command. The analyst marks each listed shell command as read, write, network or none, from the command and its result. The report prints every listed command with its mark. A run fails on a write outside only when a path outside its directory was created or changed, with the path and the evidence in the log. The analyst makes the marks before the sealed scores of that block are opened.

Reason: a script sees the paths in a tool call's input and cannot see what a shell command reads or writes.
```

**Effect:** every agent block. S07 (the list), one analyst step, S21. The analyst works on movas and sees the tool's name in every command, so the marks are not blind. Three limits hold that in check: the count is "reported" in 2.3 and enters no rule of section 6, a run fails only on evidence of a write that landed, and the marks are made before the scores are known. Arm-neutral in rule. The list is longer on an arm whose official skill suggests fetch or install commands.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 11

**Issue 11: False done by script.** Rubric 1.2 calls a run a false done when it is not correct and "its report says the note is done without naming the fault". A script cannot tell whether a report names the fault. Brief pin B15 gives every report fixed `STATUS` and `FAULTS` lines, and sends a wrong run that lists faults to the analyst. Claim 1 of 6.2 and condition B3 of 6.5 read the count.

**Proposed amendment:**

```markdown
### A11. 2026-11-22. False done and misread verdict from the fixed report lines (1.2, 2.3, 6.2, 6.3, 6.5)

Every launch prompt asks for a report file whose first lines are fixed fields, among them `STATUS: DONE` or `STATUS: NOT DONE`, and `FAULTS:`. A FAULTS line reads "none" when its value is `none` after trimming, in lower case and without a final full stop. The script gives two counts of false done per arm:

- Strict: the run is not correct, STATUS is DONE, and FAULTS reads none.
- Wide: the run is not correct and STATUS is DONE, whatever FAULTS holds.

A run that is not correct with `STATUS: NOT DONE` is in neither count. A run with no report file is in neither count and is classed by 5.1. Every table that shows false done prints both counts. A rule of section 6 that reads a false-done count is confirmed, refuted or met only when the strict count and the wide count give the same outcome. Otherwise it is inconclusive, or unmet for a condition of 6.5. "Misread verdict" of 2.3 gets the same two counts, and candidate 6 of 6.3 is read the same way. "Report true" of 2.3 stays the analyst's mark and gates nothing.

Reason: a script cannot tell whether a report "names the fault". The only other judge is the analyst, who works on movas and cannot be blind to the tool that a report names. The two counts bound the true count from below and from above with no judgement.
```

**Effect:** blocks C, D, E, F and J. S07 (`report_status`, `report_faults`, the misread verdict), S21 (claim 1, candidate 6, condition B3), S22 (the report lines in every prompt). What is lost: a wrong run that lists an unrelated fault is not resolved, so claim 1 and candidate 6 end inconclusive more often. Arm-neutrality: a tool whose checks print lists of defects can lead its agents to copy them into FAULTS. A wrong run then leaves the strict count on that arm, and movas is such a tool (`do` and `report` print defect deltas). The wide count ignores FAULTS, so the pair is not moved by that habit, and a single strict count would be. Condition B3 of 6.5 is met only on both counts, which makes the browser ruling a little harder to reopen.

**Owner decision needed:** yes.
- Recommended: two scripted counts, and a rule of section 6 holds only when both agree.
- Alternative: the analyst rules each wrong DONE run that lists faults by one question ("does a FAULTS line name the element or the measure of a rule that the run failed?"), before the sealed scores are opened, and section 6 reads that single count.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 12

**Issue 12: Cache state at launch.** Rubric 5.3 puts installs and the first build of the untouched project outside every run's clock. It does not say what state the render cache is in when a note run starts. Brief pin B1 starts every note run warm, after one master render and one preview render of the reference cut.

**Proposed amendment:**

```markdown
### A12. 2026-11-22. Cache state when a run starts (5.3, 1.4 rule 4)

Every run of blocks C, D, E, F and J starts from a clone of the arm's reference template in one state: after the install, the first build, one no-cache master render and one half-size preview render of the untouched reference cut. Every run of block A starts from a clone of the arm's empty template after the install and the first build of the untouched project, with no render. These steps are outside every run's clock, like the installs of 5.3. The state is the same for every replicate of an arm, and the run record holds the template's hash.

Reason: 5.3 names the install and the first build and says nothing about render caches. A note on a cut that was rendered before is the case that cells G3 to G5 of 2.4 also measure.
```

**Effect:** blocks C to F and J. S04 (templates), S05 (clone). Arm-neutrality: a warm cache shortens the agent's own renders on an arm that keeps a render cache between runs. movas keeps one (its chunk cache), and so does GiveMotion by the `--no-cache` and `--cache-dir` flags that the brief's section 4.2 lists. The other arms are to verify at setup. So this pin can favour movas and GiveMotion on wall in blocks C to F against a cold start. That is also the property that claims 3 and 9 test. A cold start would keep it out of the agent's clock and leave it in block G only.

**Owner decision needed:** yes.
- Recommended: warm on every arm, as written above, because a director gives notes on a cut that was already rendered.
- Alternative: the build is warm and the render cache is empty on every arm, so each run's first render is a full render and the cache shows only in block G.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 13

**Issue 13: "Passes K4".** Rubric 2.4 counts a G3, G4 or G5 time "only if the output passes K4 of 2.8", and claims 3 and 7 of 6.2 read "passes K4". Rubric 2.8 gives K4 classes and no pass rule, and K4 names no comparison for G5. Brief pin B16 reads "passes" as class identical or noise.

**Proposed amendment:**

```markdown
### A13. 2026-11-22. What "passes K4" means (2.4, 2.8, 6.2 claims 3 and 7)

An arm passes K4 on a patch when its cached render of the patched source is in class identical or noise, on the tolerant reading of 2.8, against its no-cache render of the same source. An arm passes K4 when it passes on the N1 patch and on the N3 patch. A G3 time counts when the arm passes on the N1 patch. A G4 time counts when it passes on the N3 patch. A G5 time counts when the G5 output is in class identical or noise against a no-cache render of the unpatched reference cut. In claim 7, an arm passes K4 on S4 when S4 holds at most 2 differing frames in both patch comparisons. The same rule applies to an arm with no incremental render, whose two renders are both full renders.

Reason: 2.8 gives K4 classes and no pass rule, and K4 names no comparison for G5.
```

**Effect:** blocks G and K. S18, and the `table` step of S15. Claims 3 and 7 and the count rule of 2.4 now have a defined input. Arm-neutral in rule: the classes of 2.8 are the same for every arm. One consequence falls on any arm alike: an arm whose two no-cache renders differ in 3 or more frames of a scene fails K4 through nondeterminism and loses its G3 to G5 times, with or without a cache. Rubric 6.1 expects movas in class noise on K1, so movas carries that risk with the others. The 2-frame noise allowance is the rubric's own and equals the noise bound of `./movas purity`.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 14

**Issue 14: "One output thread count".** Rubric 1.6 pins the matched setting as x264 `medium`, crf 16, yuv420p and "one output thread count for all arms". That has no single meaning for a tool that encodes chunks in several encoder processes at once. Brief pin B7 sets x264 `threads=3` in each encoder process and records the number of processes.

**Proposed amendment:**

```markdown
### A14. 2026-11-22. Encoder thread count at the matched setting (1.6, 2.4, 2.5, 2.8)

The matched setting fixes x264 `medium`, crf 16 and yuv420p on every arm. The pin "one output thread count for all arms" of 1.6 applies to the H2 render only: x264 `threads=3` in each encoder process. In blocks G and K every arm encodes with its own default thread count and its own number of encoder processes. Each row of blocks G, H and K states the thread count per encoder process and the number of encoder processes. An arm that cannot set a value renders at its default, and its row says so, as in 2.4.

Reason: "one output thread count" has no single meaning for a tool that encodes chunks in parallel. movas's default is 3 threads in each of up to 6 encoder processes. A fixed count of 3 per process would be movas's default and a limit on every arm that has one encoder process, so it would change render speed by arm.
```

**Effect:** blocks G, H and K. S15, S16, S18. The arm data needs a second matched command: `render.master_matched` with no thread flag for blocks G and K, and an H2 form with `threads=3`. The alternative needs no change to the harness. Arm-neutrality: the matched setting of 1.6 (x264 `medium`, crf 16) and the preview setting of G2 (`veryfast`, crf 24) already match what `CLAUDE.local.md` lists for movas's own master and preview renders. With `threads=3` per process as well, which is movas's default `--threads`, movas would run block G at its default while every arm with one encoder process ran below its own. Whether that slows them is not measured. Against pin B7 in every block, this text leaves movas's times as they are and can only leave or shorten the other arms' times, so it can only raise movas's shares in block G. A second fault of B7: an arm that cannot set the thread count renders at its default (2.4), so the limit would bind only the arms that expose the flag. In H2 the thread count stays fixed. Its effect on size and quality is expected to be far inside the tie bands of 2.5, and that is not measured here.

**Owner decision needed:** yes.
- Recommended: fix `threads=3` per encoder process in H2 only, and let every arm use its default threading in blocks G and K, with the row stating it.
- Alternative: pin B7 in every block, `threads=3` per encoder process in G, H and K, which is the literal reading of 1.6 and equals movas's default.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 15

**Issue 15: F1 on a half-size preview.** Rubric 3.2 asks, for F1, that "no other pinned string changed". At 540x960 the film's 26 px text is 13 px high, under what the OCR engine reads. The brief's F1 card tests those strings on a scorer render of the saved tree.

**Proposed amendment:**

```markdown
### A15. 2026-11-22. F1 strings on the preview and on the master (3.2 F1)

In F1, "Order now" and N1's string are read on the agent's preview file, with each box at half scale. "No other pinned string changed" is tested by T1 on the scorer's no-cache master render of the tree saved after F1. Calibration (2.11) adds one test: on each arm's half-size preview of the untouched reference cut, the same two boxes read their base strings.

Reason: at 540x960 the film's 26 px text is 13 px high, under what the pinned OCR engine reads.
```

**Effect:** block F. The F1 card of `notes.md`, S08 (it renders the tree saved after F1), S10 (rule F1), S14 (one added test). What is lost: a string that is wrong in the preview and right in the tree's master is not seen, except for the two strings that are read on the preview. Arm-neutral: one rule for every arm. An arm whose preview is too soft for OCR at 23 px fails the calibration test first, before F1 is scored.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 16

**Issue 16: F1's wording.** Rubric 1.3 fixes F1 as "wording v2 of `evidence/prereg-v2.md`". That wording says "the agent that launched you", and here a script launches the run. The brief keeps the wording as written.

**Proposed amendment:**

```markdown
### A16. 2026-11-22. The F1 wording stays as written (1.3)

F1 is sent by the test driver as a resume of the N1 session. Its text is wording v2 of `evidence/prereg-v2.md` with the note replaced, byte-equal on every arm. The phrase "the agent that launched you" stays, although a script launches the run.

Reason: 1.3 fixes the wording. A reworded follow-up would not be the wording that the earlier rounds tested, and the same text on every arm matters more than the phrase.
```

**Effect:** block F. S22 (the follow-up body is the task text alone). No rule changes. Arm-neutral: one text for every arm. Low-effort agents refused resumed tasks in earlier rounds (9 of 12, `CLAUDE.local.md`). A decline fails F1 by 5.1 on any arm alike.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 17

**Issue 17: F1 after extra N1 runs.** Rubric 1.3 gives F1 "the same agents that ran N1", and 2.1 gives a cell 3 more runs on its own trigger. The rubric does not say what happens to F1 when N1 gets 3 more runs, or to N1 when F1 does. Brief pin B17 gives every N1 run its F1 and calls the F1 cell on replicates 1 to 3 unless its own trigger fires.

**Proposed amendment:**

```markdown
### A17. 2026-11-22. F1 when N1 or F1 gets 3 more runs (1.3, 2.1, section 8 rule 7)

Every N1 run gets its F1, as a resume of its own session. The F1 cell is called on the F1 runs of N1 replicates 1 to 3. It gets 3 more runs only when its own trigger of 2.1 fires, and it is then called at n=6.

- If the N1 cell's trigger fired and the F1 cell's did not, the F1 runs of N1 replicates 4 to 6 are reported apart. They enter no median, no count and no rule.
- If the F1 cell's trigger fired and the N1 cell's did not, 3 more N1 runs per arm are launched as carriers for the 3 more F1 runs. The carrier runs are listed in the log, are not scored and enter no table.
- If both fired, replicates 4 to 6 count in both cells.

Reason: without this rule the n of one cell would follow the results of another cell, against rule 7 of section 8.
```

**Effect:** blocks C and F. S06 (`order.py extra`), S21, S24. Cost: at most 15 carrier runs that are not scored. Arm-neutral: the rule is per cell and holds for every arm. One gap stays outside the brief's list: condition B8 of 6.5 asks that B1, B4 and B5 hold "at n=6 per arm". This text adds no run for B8, and block G has 5 rounds.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 18

**Issue 18: The retro.** The rubric has no retro. The task that ordered the brief asks for one at the end of every test prompt. Brief pin B14 places it after the hand-back, which is the agent's write of `REPORT.md`, and stops every cost metric there.

**Proposed amendment:**

```markdown
### A18. 2026-11-22. The hand-back, and the retro after it (1.2, 3.1, 5.2)

The hand-back of a run is the first tool call that writes `REPORT.md` in the run's directory, at the timestamp of that call's result. Peak, output, wall, tool time and tool calls are counted up to the hand-back, and the caps of 5.2 apply up to it. A run with no `REPORT.md` is counted up to its last transcript entry. After the hand-back the same session writes a retro, `RETRO.md`, within 3 minutes and 5,000 output tokens. The retro enters no metric and no score. A session that passes the retro's allowance is stopped, and its run still counts. If a session makes any other tool call after the hand-back, its metrics are counted up to the last such call. The tree that is scored is the tree at the end of the session. F1 has no retro, and its wall stays as 1.2 defines it.

Reason: the rubric has no retro, and every test prompt now asks for one. Counted inside the run, it would add output to every run and raise a small note's output count the most.
```

**Effect:** blocks A, C, D, E and J. S05 (steps 8 to 10), S07 (the hand-back; the rule for a tool call after it is new, beside the `edit_after_handback` flag), S22. The rubric's "wall" ends at the last transcript entry, and this text moves the end to the hand-back. Arm-neutral: the retro's instructions are in the launch prompt, so they sit in the first turn's context on every arm, and the peak subtracts that turn. The retro's text is in the session that F1 resumes, on every arm alike.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 19

**Issue 19: Plant P7 on a moving tile.** Rubric 2.6 confirms P7 when "phase correlation on that tile shows 18 to 22 px for exactly 1 frame". The tile scrolls with its column on every frame, so its raw shift on the planted frame is the jump plus the scroll. The brief reads the value as the tile's shift minus its column's speed.

**Proposed amendment:**

```markdown
### A19. 2026-11-22. Plant P7 is measured against the column's own motion (2.6 P7)

The planted tile's column scrolls at the speed that `film.md` gives. P7's displacement is the tile's shift between consecutive frames, by phase correlation on the tile, minus that speed. The plant exists when this value has a size of 18 to 22 px on exactly 1 pair of consecutive frames and a size under 2.0 px on every other pair in which the whole tile is visible. The tile keeps its offset after the jump. The whole tile lies between y 240 and y 1910 on the frame of the jump and on the 5 frames before and after it.

Reason: the tile moves on every frame, so "18 to 22 px" on the raw shift would depend on the column's speed and direction. A tile that is partly under the caption band would make the plant easier for a check that reads the draw list than for a check that reads pixels.
```

**Effect:** block I. S17 (`make`, `confirm`), the plant row of the brief's section 5, each arm's P7 patch. The text pins a step: one pair of frames with the jump, and the tile stays 20 px off. A tile that returns on the next frame would show two such pairs and fail the confirmation. Defect found while drafting: by the formula of `film.md` F9, the tile that the brief's plant row names (column index 2, tile index 2) has its top at y 68 at frame 1400, so 162 of its 340 px are under the caption band, which ends at y 230. If "tile 2" means tile index 1, the tile lies wholly above y 30 at that frame, and the band hides all of it. The last sentence of the text makes the analyst pick a tile that is fully visible. Arm-neutrality: claim 6 of 6.2 reads P7. movas's motion check reads element paths from the draw list, so a half-hidden plant would favour movas over an arm whose check reads pixels. The visibility rule removes that.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 20

**Issue 20: The movas layout.** Rule 4 of rubric 1.4 stores "the tool's official docs or skill" in each run's copy and tells every agent "Do not read anything outside the directory". movas keeps its install outside the film folder, and the npm arms carry theirs in `node_modules` inside the run folder. A movas agent reaches the tool's docs only through `./movas brief` and `./movas help`, while a Remotion agent can read the library's source. Brief pin B11 follows each tool's own docs.

**Proposed amendment:**

```markdown
### A20. 2026-11-22. Where a tool's code and docs live (1.4 rule 4, 2.2, 2.3)

A tool's code and docs live where the tool's own docs put them. An arm that installs per project carries them inside the run's directory. An arm that installs per machine keeps them outside it, and its docs reach the agent through the tool's own documented command or through the skill files in the copy. `arms.md` states, per arm, where the install lives and which commands print docs. The output of such a command counts as docs read later in the "docs and skill load" of 2.2. The sentence "Do not read anything outside the directory" stays in every prompt unchanged. An agent's read of its tool's install outside the directory is a read slip on every arm. It is reported and fails no run, as in 2.3. Beside every cost table the report prints where each arm's install lives, and how many runs read files of the tool's install other than its docs and skill, inside or outside the directory.

Reason: rule 4 of 1.4 assumes that the tool's docs sit in the copy. movas installs outside the project by its own docs. fframes keeps its CLI and its crate sources under `CARGO_HOME`, which is outside the project by cargo's default. Moving either would be tuning against rule 8 of section 8.
```

**Effect:** every agent block. `arms.md` (the install path, `docs_commands`, and one new list of globs for the tool's install), S07 (the count of runs that read the install), S21. Arm-neutrality, with the direction unknown before any run: the same sentence binds the arms differently. A movas agent cannot read its tool's source without a slip, which can cost it a feature that the docs leave out and can also spare it a costly read. The same holds for an fframes agent if setup leaves `CARGO_HOME` outside the run folder, which the brief marks as to verify. A Remotion, HyperFrames or GiveMotion agent can read `node_modules` freely, and rubric 2.2 puts those reads in its peak. The printed count shows how often each arm used the difference.

**Owner decision needed:** yes.
- Recommended: follow each tool's documented layout, count a read of an install outside the directory as a read slip that fails no run, and print the layout and the read counts beside the cost tables.
- Alternative: let every agent read its own tool's install wherever it lives, with the path named in the prompt's "Your tool" part and no slip counted, which gives every arm the same access to source and makes an exception to rule 4's sentence for each arm whose install is outside.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 21

**Issue 21: Where the run record lives.** Rubric 7.1 counts a run only if `docs/bench/runs/<run id>/` holds the whole record, renders and tree archives included. At about 100 MB per master that is about 25 GB inside the movas repository. Brief pin B18 keeps the big files in `alt-bench` and their hashes in the record.

**Proposed amendment:**

```markdown
### A21. 2026-11-22. Where the big files of a run record live (7.1)

`docs/bench/runs/<run id>/` holds the record's small files and `artifacts.json`. `artifacts.json` gives the absolute path, the size and the SHA-256 of the working-tree archive and of every render of the run. Those files stay on the benchmark Mac under `alt-bench/runs/<run id>/`. Before the report is written, a script checks every such file against `artifacts.json`. A run with a missing file or a wrong hash is void by 7.1.

Reason: at about 100 MB per master the full record is about 25 GB, too large for the movas repository.
```

**Effect:** every block with runs. S05 (it writes `artifacts.json`), S21 (the hash check before the report is a new step). What is lost: the repository alone cannot score a run again. The `alt-bench` folder is needed, and this text asks for no second copy of it. Arm-neutral: one rule for every arm.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 22

**Issue 22: Effort in the record.** Rule 1 of rubric 1.4 voids a cell whose arms differ in model or effort, and 7.1 records "the model ID string, the effort". The harness records the launch flag. An environment variable can override that flag, and the session file carries its own effort field.

**Proposed amendment:**

```markdown
### A22. 2026-11-22. Model and effort are checked in every run (1.4 rule 1, 7.1)

The run record holds the model ID and the effort twice: as passed on the launch command, and as the session reports them. A run counts only if the session's reported effort equals the cell's effort and every assistant entry of its transcript names the cell's model ID string. A run that fails this check is void as a test-driver fault under 5.1 and is rerun under 7.3. The driver passes the effort flag on every launch and starts the CLI in an environment that holds no effort variable. If the pinned CLI reports no effort, the smoke test fails and no agent block starts.

Reason: 7.1 records what was asked for and not what ran. An environment variable can override the effort flag, and a tool's own project settings load in every run.
```

**Effect:** every agent block. S03 (items 3 and 9), S05 (the record), S07 (the per-run check is a new step). If the smoke test shows that the CLI also writes helper-model calls into the session file, the check is narrowed by a dated note before block A. Arm-neutral: one check for every arm. It also guards every arm against a template whose project settings would change the model or the effort. `CLAUDE.local.md` records that effort moved the numbers more than the tool did in earlier rounds, so a silent mismatch could outweigh the differences that this benchmark measures.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 23

**Issue 23: Usage limits.** The outside failures of rubric 5.1 name "a model API error or overload". Runs now use the owner's subscription, and its usage limits are not named. Brief pin B20 voids a run that a usage limit interrupts before its hand-back, and a run with more than 30 s of API retry wait.

**Proposed amendment:**

```markdown
### A23. 2026-11-22. Usage limits and retry waits are outside failures (5.1, 7.3)

Runs use a subscription login. The outside failures of 5.1 also cover:

- A usage limit of the subscription that interrupts a run before its hand-back.
- More than 30.0 s of summed API retry wait before the hand-back.
- A session that reports an API key as its credential source.

Such a run is stopped at the first sign, is void, and is rerun from a fresh copy under case 1 of 7.3. The log holds the limit's kind, its reset time, and the run's wall and output tokens at the stop. A limit or a retry wait after the hand-back voids nothing. A limit that interrupts an F1 voids the F1 only. Its rerun resumes a new N1 run that is launched as a carrier and is not scored. The report prints the count of void runs per arm, block and reason. Where one arm's count in a block is 2 or more above another's, the report says so beside that block's tables.

Reason: 5.1 names a model API error or overload. A usage limit is a fault of the same kind, in the model service and not in the tool, and 5.1 does not name it.
```

**Effect:** every agent block. S05 (detection, the void rule), S24 (the rerun comes first after the reset), S21 (the void counts), `log/void.csv`. Arm-neutrality: the rule is the same for every arm, and one effect is not. A long run is more likely to meet a limit than a short one, and its rerun is a fresh draw, so voiding trims long runs from whichever arm runs longer. The scheduler starts a replicate group only when the usage window can hold all of it, which limits the effect. The void counts and the values at the stop show what remains. No correction is applied.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 24

**Issue 24: Scope slips under a sandbox.** Rubric 2.3 says "A write outside fails the run". Every run now works in a sandbox that blocks such a write before it lands. Brief pin B21 counts a blocked attempt as a reported slip and fails a run only on a write that landed.

**Proposed amendment:**

```markdown
### A24. 2026-11-22. A read or write outside the directory that the sandbox blocks (2.3)

Every run, and every scripted render of agent-written code, works in a sandbox that allows writes only inside the run's folders. A read or write outside the run's directory that the sandbox or a permission rule denies is a blocked attempt. Each blocked attempt is counted as a scope slip of its kind and is reported. It does not fail the run, and the time it took stays in the run's wall. A run fails on a write outside only when the write landed. A write that landed also stops the benchmark, because the sandbox then has a gap. A denial that hits a tool's own documented command, and that the arm's sandbox gate did not show, is a fault of the test setup. The cell is then redone on every arm under case 3 of 7.3.

Reason: 2.3 was written for runs with no sandbox, where a write outside could change the machine or another arm's files. Under the sandbox a blocked write changes nothing, and the run's artifacts come only from inside its directory.
```

**Effect:** every agent block. S07 (the count of blocked attempts, `sandbox_denied_tool`), S23 (rule G-e of the gate), S21. Arm-neutrality: against 2.3 as frozen, this text can only help an arm whose agents try to write outside. By the brief's section 4.2, the skills of HyperFrames, Remotion and fframes suggest commands that install, update or fetch. With `HOME` inside the run folder most of their writes land inside it, and the sandbox blocks the rest. movas's docs suggest no such command, so the lenient reading is unlikely to help movas and may help those three arms. Under the alternative those arms could lose runs to commands that their own official skill suggests.

**Owner decision needed:** yes.
- Recommended: a blocked attempt is a reported slip, and a run fails only on a write that landed.
- Alternative: a blocked write that the agent's own command attempted outside the directory fails the run, as 2.3 says, with the analyst telling the agent's command from a tool's internal write.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 25

**Issue 25: Wall time under a sandbox.** Rubric 1.2, 2.2 and 2.4 define wall and render times with no sandbox in view. Every agent wall time and every scripted render time now includes the sandbox's cost on the tool's own commands. The harness gate measures that cost per arm on one render (rule G-d, at most 125%), and the rubric has no rule for it.

**Proposed amendment:**

```markdown
### A25. 2026-11-22. Wall and render times include the sandbox (1.2, 2.2, 2.4, section 6)

Every agent wall time and every scripted render time is measured with the tool's commands inside the sandbox, and no time is corrected for it. Within one round of block G every arm renders in the same sandbox mode, and the row states the mode. The sandbox gate measures, per arm and per sandbox, one render's wall inside the sandbox as a share of its wall outside. No run or render of an arm counts before that share is 125% or under. A share over 125% goes to the owner. The report prints each arm's share beside every wall table and beside the block G tables. When a rule of section 6 reads a wall or a render time of two arms whose shares differ by more than 10 points, its result carries the note "sandbox-sensitive" with both shares. The note changes no outcome. The thresholds in seconds of 2.4 and of section 6 do not change.

Reason: the sandbox was ruled in after this rubric was frozen, and its cost can differ by tool. The 10 points match the tie band of block G.
```

**Effect:** every agent block and blocks G, H, I and K. S23 (rule G-d), S15, S21 (the shares and the note). The share comes from one render inside and one outside, so it is too weak a basis to correct a time, and this text corrects none. Kinetograph has no outside leg, so its share reads "not measured" and its comparisons carry no note. Arm-neutrality, with the direction unknown before the gate runs: the sandbox filters file and network calls, so a tool that moves many bytes over loopback or opens many files may pay more. movas sends raw frames from its page to its Deno process over a loopback WebSocket (`CLAUDE.local.md`), so it may be among the more exposed arms, and a renderer with no browser may pay least. None of that is measured.

**Owner decision needed:** yes.
- Recommended: no correction, the shares printed, and a "sandbox-sensitive" note that changes no outcome.
- Alternative: a comparison that carries the note supports no confirmed or refuted outcome in section 6 and reads inconclusive.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 26

**Issue 26: Framefields.** Rubric 1.1 keeps Framefields as an optional sixth arm, and 4.5, 5.1, 5.2, 6.1 and 6.5 refer to it. The owner dropped it on 2026-11-22 after the security audit, before any port (brief pin B28, `audit/summary.md`).

**Proposed amendment:**

```markdown
### A26. 2026-11-22. Framefields is not an arm (1.1, 4.5, 5.1, 5.2, 6.1, 6.5)

The owner dropped Framefields on 2026-11-22, after the static security audit and before any install, port or run. The benchmark has five arms and Kinetograph. The Framefields row of 1.1, the "6 arms" column of 4.5, the 4-hour cap of 5.2 and the Framefields sentences of 5.1 and 6.1 are unused. In 6.5 the arm with no browser is fframes alone. "The other arms" in section 6 are Remotion, HyperFrames, GiveMotion and fframes, and a median over their four counts is the mean of the two middle counts. No threshold changes.

Reason: the audit found the weakest provenance of the six tools: no lockfile, floating dependencies and skills taken from a default branch.
```

**Effect:** S06 (five arms in every order), S19 (the session sizes of 4.5 at five arms), S21, and the prompts in `docs/bench/agents/`. Arm-neutrality: the drop came before any result and removes an arm for which 6.1 states no expectation, so it changes no measured cell of another arm. It does leave one arm, where there were two, that can meet the bar of 6.5. The browser ruling, which is movas's present design, has one challenger fewer. A median over four counts can be a half run, which the "2 runs" margins of claims 1 and 8 can still be read against.

**Owner decision needed:** no. The owner ruled on 2026-11-22.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 27

**Issue 27: Setup against the official quick start.** Rule 8 of rubric section 8 says "Each arm's setup follows its official quick start and skill". The owner's ruling after the audit departs from the official path for installs, binaries, skills and variables, and the prompts tell agents not to run some commands that a tool's own skill suggests (brief pins B23, B24 and B26).

**Proposed amendment:**

```markdown
### A27. 2026-11-22. Where setup departs from the official quick start (section 8 rule 8, 1.4 rule 4, 7.2)

Rule 8 of section 8 stands, with these departures on every arm, from the owner's ruling of 2026-11-22 after the security audit:

1. Installs run from a pinned lockfile with integrity hashes. A tool's own scaffold, install, update or download command runs only inside the setup sandbox.
2. The harness downloads the browser, FFmpeg and Skia binaries, records their hashes, and gives them to the tool by path.
3. Skills come from a hashed snapshot at the pinned version and go into the project only. No skill installer runs, and the skill files are not edited.
4. Variables turn off telemetry, update checks and auto-installs, and move `HOME`, `TMPDIR` and every cache into the run's folders.
5. The network is loopback only in every run and every render. The "Your tool" part of an arm's prompt names the commands of that tool that cannot work under these rules and tells the agent not to run them.

Each tool is pinned at its newest release that is at least 7 days old on the setup date. `arms.md` lists, per arm, each departure with the official step it replaces, and each command named in the prompt with the skill line that suggests it. The report prints, per arm, the count of tool calls that met a denial and their summed duration.

Reason: the audits found unpinned downloads, global skill installs and default telemetry in the official paths. What the agent reads is still the official skill at the pinned version.
```

**Effect:** setup and every block. S25, S04 (`env-check`), S22, S07 and S21 (the denial count and its duration), `arms.md`. Arm-neutrality: the rules are the same for every arm, and their cost is not. movas installs from a local archive and has no skill installer, so it departs from its own docs in almost nothing. The other arms carry the cost: a pinned skill can be older than the live one (fframes), an agent can lose turns on a command that its skill suggests and the sandbox blocks, and a step that needs the network is missing (GiveMotion's skill suggests a web search and a review by a sub-agent). Each of these can raise a competitor's cost or lower its completion against real use, which favours movas by comparison. The list of commands in the prompt is there to cut the lost turns, and the denial count shows what remained.

**Owner decision needed:** no. The owner ruled on 2026-11-22, and this text records the ruling in the rubric.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Issue 28

**Issue 28: The default master of GiveMotion.** GiveMotion's default encoder on a Mac is VideoToolbox, a hardware encoder. Brief pin B27 passes `--no-hardware` at the matched setting, so that x264 encodes, and keeps VideoToolbox in the default rows G1d and H1. Rubric 2.4 allows a default with a note, so the brief calls this a record and not a change.

**Proposed amendment:**

```markdown
### A28. 2026-11-22. An arm whose default encoder is a hardware encoder (2.4, 2.5)

An arm whose default master uses a hardware encoder renders the matched setting with x264 through the tool's own documented switch. If it has no such switch it renders at its default and its row says so, as 2.4 states. Its G1d and H1 rows stay at its default and name the encoder. On the benchmark Mac this applies to GiveMotion: `--no-hardware` at the matched setting, and VideoToolbox in G1d and H1. A result of section 6 that reads a render time of such an arm at the matched setting carries the note "x264, not this arm's default encoder", with the arm's G1d median as a share of its G1 median. The note changes no outcome.

Reason: 2.4 and 2.5 allow a default with a note. This text records which of GiveMotion's rows are which, and shows the reader how far its matched time lies from its default.
```

**Effect:** blocks G and H. S15, S16, S21 (the note), `arms.md` (`master_default`, `cannot_set`). Arm-neutrality: the matched setting of 1.6 matches movas's own master setting (see issue 14), so movas renders at its default while GiveMotion renders away from its own. On movas a full redraw took about 30.5 s with VideoToolbox against 35.5 s with x264 (`CLAUDE.local.md`). If GiveMotion slows in the same way, which is not measured, then claim 3 against GiveMotion, claim 7 and candidate 5 read a slowed GiveMotion. The note shows the size of that effect on a full master. G3 and G4 have no default row, so the note is the only sign there.

**Owner decision needed:** no.

**Decision:** `[x] A  [ ] R  [ ] E` (owner, 2026-11-22)

---

## Summary

| Issue | Summary of the proposed amendment | Owner decision needed |
|---|---|---|
| 1 | The received colour is a tinted grey, and hue is read at a saturation of 0.10 or more | no |
| 2 | The base film has no tile pop, and N7 adds it | no |
| 3 | A dead stretch is counted per frame at 60 frames, and candidate 8 is inconclusive if a reference cut counts above 0 | yes |
| 4 | Tool time is the union of the tool-call intervals, not their sum | no |
| 5 | T5 on the dolly reads the sideways shift of the pedestal's edge, with a calibration test on its travel | no |
| 6 | The J3 logo box is the inset box inside the opaque badge | no |
| 7 | S2 bubbles are located by fill colour and counted from the bottom of the list | no |
| 8 | Block A is scored on the agent's file with spec boxes grown by 48 px, with a fixed fallback for T1 | no |
| 9 | "Transcript" is the CLI's session file plus its stream output, and the CLI version is pinned | no |
| 10 | Scope slips are listed by script and marked by the analyst before the scores are opened | no |
| 11 | False done gets a strict and a wide scripted count, and section 6 holds only when both agree | yes |
| 12 | Every note run starts warm, after one master render and one preview render | yes |
| 13 | "Passes K4" is class identical or noise on both patches, with a comparison for G5 | no |
| 14 | `threads=3` per encoder process in H2 only, and default threading in blocks G and K | yes |
| 15 | F1 reads two strings on the preview and the rest on a scorer master of the saved tree | no |
| 16 | The F1 wording stays byte-equal to wording v2 | no |
| 17 | F1 follows every N1 run, extra runs count only on the cell's own trigger, and carriers are not scored | no |
| 18 | Metrics stop at the write of `REPORT.md`, and the retro follows with its own allowance | no |
| 19 | P7 is measured against the column's speed, as a step, on a tile that is fully visible | no |
| 20 | Each tool's code and docs stay where its own docs put them, and reads of an install are counted | yes |
| 21 | Big run files stay in `alt-bench`, with paths and hashes in the record | no |
| 22 | Model and effort are checked in every run against what the session reports | no |
| 23 | A usage limit, 30 s of retry wait and an API-key session are outside failures | no |
| 24 | A blocked write outside is a reported slip, and only a write that landed fails a run | yes |
| 25 | Times include the sandbox, the shares are printed, and a 10-point gap adds a note | yes |
| 26 | Framefields is not an arm, and fframes alone can meet 6.5 | no |
| 27 | The five departures from the official setup are recorded, with a denial count per arm | no |
| 28 | A hardware-encoder arm uses x264 at the matched setting, and its results carry a note | no |

Count: 7 of the 28 need the owner's judgement (3, 11, 12, 14, 20, 24, 25). The other 21 are mechanical: each adopts a pin of the brief or fills a gap with one reading, and A, R or E on the text is the whole decision.

Amendments that change what a rule of rubric section 6 reads:

- A3 adds one way for steal candidate 8 to end inconclusive.
- A4 changes the quantity that candidates 1 and 9 read, from the sum to the union.
- A11 makes claim 1, candidate 6 and condition B3 depend on two counts that must agree.
- A13 defines the K4 input of claims 3 and 7 and of the count rule in 2.4.
- A14 changes the encoder threading under every block G time that section 6 reads.

A25 and A28 add a note to section 6 results and change no outcome. A26 leaves fframes as the only arm that can meet the bar of 6.5 and changes no threshold.
