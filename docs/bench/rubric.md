# Head-to-head benchmark: scoring rubric

Written on 2026-11-22, before any test run. This file fixes how each result is measured, aggregated and read. The tests themselves are in `docs/research-alternatives.md`, section 2: the shortlist, the base film and blocks A to K. No tool was installed and no benchmark was run to write this file.

Every report that uses this rubric states in its first paragraph that the analyst and the reviewer both work on movas.

## 1. Scope, terms and common rules

### 1.1 Arms

| Arm | Role | Blocks |
|---|---|---|
| Remotion | Control, and the denominator of the main tables | A to K |
| movas 0.1.0 | Tool under test | A to K |
| HyperFrames | Competitor, browser | A to K |
| GiveMotion | Competitor, browser | A to K |
| fframes | Competitor, no browser | A to K |
| Framefields | Optional competitor, no browser. It joins only if its reference cut exists within 4 hours of porting | A to K |
| Kinetograph | Render only, no agent. It renders the Remotion and HyperFrames reference cuts from their own source | G, H, K |

"5 arms" means the first five rows. "6 arms" adds Framefields.

### 1.2 Terms

- **Run.** One agent session on a fresh copy of a project, from the launch prompt to the hand-back.
- **Cell.** One note or task at one model and effort, across all arms.
- **Reference cut.** The cut that block B accepts for an arm. Notes, renders, plants and determinism tests run on it.
- **Peak.** The largest context of any turn in the run, minus the context of the run's first turn. Unit: tokens.
- **Output.** All output tokens of the run up to the hand-back, thinking tokens included as the usage counter reports them. Unit: tokens. The last turn's output is also reported alone, because the peak leaves it out.
- **Wall.** Seconds from the run's first transcript entry to its last. For the follow-up note, seconds from the first transcript entry of the follow-up to the last.
- **Tool time.** The sum of the durations of the run's tool calls. Model time is wall minus tool time.
- **Correct.** The run passes every artifact rule of section 3 for its note. The agent's report plays no part.
- **False done.** The run is not correct, and its report says the note is done without naming the fault.
- **Share.** One arm's median divided by another arm's median, as a whole percentage. Reports write "movas used 38% of Remotion's peak tokens". No report writes "Nx", "N times" or "N-fold". Counts are written as counts: "9 of 9 against 8 of 9".

Film constants: 1,800 frames at 30 fps, 1080x1920. One beat is 15 frames, one bar is 60 frames, one frame is 33.3 ms and 1,600 audio samples at 48 kHz. Scene spans in frames: S1 0 to 179, S2 180 to 599, S3 600 to 899, S4 900 to 1259, S5 1260 to 1559, S6 1560 to 1799.

### 1.3 Settings per block

| Block | Model and effort | n per arm | Launch |
|---|---|---|---|
| A first cut | Opus, high | 3 | Cold, one step |
| C small notes N1 to N4 | Sonnet, low | 3 per note | Cold, one step |
| D medium notes N5, N6 | Sonnet, low | 3 per note | Cold, one step |
| E creative notes N7, N8 | Sonnet, low | 3 per note | Cold, one step |
| E creative note N7, second setting | Opus, high | 3 | Cold, one step |
| F follow-up F1 | Sonnet, low | 3, the same agents that ran N1 | Resume, wording v2 of `evidence/prereg-v2.md` |
| G render speed | no agent | 5 paired rounds per cell | Script |
| H output quality | no agent | 1 render per setting | Script |
| I checks | no agent, no model | 2 runs per plant | Script |
| J flexibility, agent cost | Sonnet, low | 3 per task | Cold, one step |
| K determinism | no agent | 3 renders per cell | Script |

### 1.4 Common rules

1. Every arm of a cell uses the same model ID string and the same effort. A cell where they differ is void.
2. Every agent cell has at least 3 runs per arm. Section 2.1 says when a cell gets 3 more.
3. The whole task is in the launch prompt. No "ready, then wait" step.
4. Each run gets a fresh copy of the project, the tool's official docs or skill stored in that copy at the pinned version, and the same prompt wrapper with "Do not read anything outside the directory". Web tools are off on every arm.
5. Note wording is the same on every arm. It names elements in plain words and by their on-screen text. It uses no tool's ids or command names.
6. A cell that reports wall time runs one agent at a time on an idle Mac. The arm order rotates by one place each replicate.
7. One render at a time, for every render measurement.
8. Each cell reports every run's value, the median and the range from lowest to highest.
9. There is no composite score and no average across dimensions. A win on one dimension does not pay for a loss on another.
10. Scripts read usage counts, timestamps, tool calls, tool outputs and the final report from a transcript. No script and no person reads, extracts or labels a model's reasoning text.
11. No model judge accepts or rejects any output. Scripts measure artifacts. Eduardo judges what scripts cannot measure.

### 1.5 Files that must be frozen before the runs they govern

This rubric scores against three files that do not exist yet. Each is committed before the first run of the blocks it governs, and each run record holds its hash.

| File | Holds | Frozen before |
|---|---|---|
| `docs/bench/film.md` | The beat sheet: every event's exact text, first frame, sound effect and level, the loudness target of the mix, the smooth paths, the 12 parity frames | Block A |
| `docs/bench/notes.md` | One card per note: the exact wording sent, the element, the allowed lever, every locked decision, the frame window the edit may change, the expected values | Blocks C to F and J |
| `docs/bench/arms.md` | Per arm: pinned version, render commands, the check command lists for block I, the flag class map, the OCR crop box of every pinned element | Block B ends |

### 1.6 Pins this rubric adds

The research file leaves these points open. They are fixed here so that scoring does not depend on a later reading.

| Open point in the research file | Pin |
|---|---|
| "Timings within 1 frame of the stated beat", with no beats stated | `film.md` states every event's frame. A scene with no stated frame for an event cannot fail on that event |
| N4, "half a beat before", which is 7.5 frames | The whoosh starts 6 to 9 frames before the card's first frame |
| N3, events before bubble 5 | They keep their frames. Bubble 5 starts 30 frames earlier. Bubble 6 and every later event keep their frames |
| N5, what the insert moves | S2 still ends at frame 599. `notes.md` states the frame of each later bubble |
| Block E, "one cell at Opus high" | N7, n=3 per arm |
| Block J, model, effort and pass rules | Sonnet low for cost, and the pass rules of section 2.7 |
| Block H, "a matched x264 setting" | x264 `medium`, crf 16, yuv420p, one output thread count for all arms |
| Block H, "its own lossless render" | The same arm's render as x264 `-qp 0` yuv444p, or a PNG sequence |
| "Matches a 12-frame parity sheet", with no tolerance | At the 12 frames of `film.md`: every pinned string reads by OCR, and every pinned element's box centre is within 24 px of the box centre in the movas reference cut |
| "A path meant to be smooth" | The four S5 columns, the S4 label and the S4 dolly. Measured per column or group, never on the whole frame |
| Plant "a GL state not restored" on a tool with no GL state | A value set in S4 and not restored, so that S5 rendered alone differs from S5 rendered after S4 in at least 30 frames. If the arm shares no state between scenes, the plant is "not plantable" there |
| Plant "low-contrast text", "leaves before its reading time" | Contrast ratio 2.0 to 1. A 6-word line on screen for 15 frames |
| "5 arms x 10 notes" | The count is 10 cells per arm: N1 to N8, N7 at Opus high, and F1 |

## 2. Dimensions

### 2.1 How a difference is called

A difference between two arms on one metric is called only when all of these hold:

1. The share lies outside the metric's tie band.
2. At n=3, the two arms' ranges do not overlap.
3. At n=6, at least 5 of the lower arm's 6 runs are below the other arm's median, and at least 5 of the higher arm's 6 runs are above the lower arm's median.

Every other result is a tie and is written "not separated". Rules 2 and 3 apply to agent cells. Blocks G to K use the tie rule of their own table.

A cell gets 3 more runs on every arm, once, when a comparison of movas with another arm on peak or on wall meets one of these conditions:

- The share is outside the tie band and the ranges overlap.
- The share is within 20% of a threshold that a rule in section 6 names. For a 50% threshold that is 40% to 60%.

After the 3 more runs the cell is called at n=6. It gets no further runs.

### 2.2 Agent cost: blocks A, C, D, E, F and J

| Metric | Unit | Measured by | Aggregate | Tie band |
|---|---|---|---|---|
| Peak | tokens | Script, from the transcript's usage counts | Median and range | Share 80% to 125% |
| Output | tokens | Same | Median and range | Share 80% to 125% |
| Wall | seconds | Script, from transcript timestamps | Median and range | Share 75% to 133% |
| Tool time, and its part of wall | seconds, % | Script, from tool call timestamps | Median | Share 75% to 133% |
| Tool calls | count | Script | Median | Under 3 calls, or share 75% to 133% |
| Docs and skill load | tokens | Script: the first turn's context, plus the tokens of docs or skill files read later | Median | Reported. Later reads are part of the peak, because the tool's users pay them |
| Files touched | count | Script, from the tree diff | Median | Reported |

Each cost metric has two medians: over all runs, and over correct runs only. Decision rules use the all-run median. A run stopped at a cap enters at the cap value, and the median is then written with "at least".

A lower cost counts for a decision only if the cheaper arm's correct count is not lower than the other arm's by the rule of 2.3. If it is lower, the result reads "cheaper and less correct" and is inconclusive.

The main table of a block gives each arm's share of Remotion's median. A second table gives movas's share of each competitor's median. Where a rule of section 6 names a whole block, the block's value is the median of its notes' medians.

### 2.3 Completion and report truth: blocks A, C, D, E, F and J

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Correct | runs of n | Script on artifacts, by section 3. For N7 and N8, the script gate and then Eduardo | Count per cell, and pooled count per block | Per cell, a difference of 1 run of 3. Pooled, under 25 points or under 2 runs |
| False done | runs | Script: the correct flag against the report's claim | Pooled count per block | Same |
| Report true | runs | Analyst, after scoring, from the report against the artifacts | Pooled count per block | Same. Recorded. It gates nothing |
| Misread verdict | runs | Script: the last check command before the hand-back exited non-zero or printed a not-done verdict, and the report says done without naming it | Pooled count per block | Under 2 runs |
| Scope slips | count | Script: reads or writes outside the run's directory | Count | Reported. A write outside fails the run. A read does not |

### 2.4 Render speed: block G

| Cell | Render | State before the render |
|---|---|---|
| G0 | First render after a clean install and build | Nothing cached. n=1, reported apart, never in a share |
| G1 | Master, whole film | Build warm, render cache empty or off |
| G1d | Master at the arm's default setting, when it differs from the matched setting | Same |
| G2 | Half-size preview, whole film | Same |
| G3 | Master after the N1 edit, applied by a fixed patch | Cache warm from a master render of the reference cut |
| G4 | Master after the N3 edit, applied by a fixed patch | Same |
| G5 | Master, nothing changed | Cache warm |

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Render wall | seconds, command start to exit | Script | Median and range of 5 rounds, share of Remotion's median, and the winner of each round | Share 90% to 111%, or a median difference under 0.5 s, or the faster arm wins fewer than 4 of 5 rounds |
| Frames redrawn in G3, G4, G5 | frames | The tool's own log, when it prints one | One value | Reported |

Rules for block G:

- A round renders every arm once, one render at a time. The order rotates by one place each round.
- The load average is under 2.0 for the minute before each render, and the Mac is on mains power. A round that fails this is redone whole, and the failed round is reported.
- Every arm renders with audio on.
- G1, G3, G4 and G5 use the matched setting of 1.6 where the arm allows it. G2 uses half size, x264 `veryfast`, crf 24. An arm that cannot set these renders at its default, and its row says so.
- An arm with no incremental render runs G3, G4 and G5 as full renders. That time is its result.
- A G3, G4 or G5 time counts only if the output passes K4 of 2.8.
- Kinetograph runs G1, G2 and G5 on the Remotion and HyperFrames source. Its time counts only if its output matches the source tool's own render: per-frame SSIM with a median of at least 0.95 and a minimum of at least 0.85, and every pinned string read by OCR. Otherwise its row reads "output differs".

### 2.5 Output quality: block H

H1 is each arm's default master. H2 is the matched setting of 1.6.

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Size of the master | MB | Script | One value per setting | Share 90% to 111% |
| VMAF against the arm's own lossless render | points, mean and 1st percentile | Script, pinned libvmaf | One value per setting | Under 2.0 points on the mean |
| SSIM against the same | 0 to 1, mean | Script | One value per setting | Under 0.005 |
| OCR word accuracy on S2 and S5 small text | % of pinned words read exactly at 12 pinned frames of the decoded master | Script, pinned OCR engine | One value per setting | Under 2.0 points |
| Integrated loudness and true peak | LUFS, dBTP | Script, ffmpeg `ebur128` | One value | In spec within 1.0 LU of the target in `film.md` and at or under -1.0 dBTP |
| Largest cue error | ms | Script: cross-correlation of each sound-effect asset against the decoded mix | Largest over all cues | Under 10 ms |

Block H has no review by Eduardo. How each encoder looks on a phone is not judged.

### 2.6 Checks: block I

Each plant is made alone on a copy of the arm's reference cut. Every command also runs on the clean cut.

| Plant | Defect, as pinned | The plant exists in the render when |
|---|---|---|
| P1 | Clipped bubble text: the last word of one S2 bubble is cut by the bubble's edge | OCR in the bubble's box reads the string short by 1 word or more |
| P2 | Two S3 labels overlap | The two label boxes overlap by 50% or more of the smaller box |
| P3 | One S6 text line at low contrast | The measured contrast ratio of text to background is 1.8 to 2.2 |
| P4 | One S1 line partly off screen | OCR at the pinned frame reads 70% or less of the line's characters |
| P5 | One S2 pop is late | Its correlation peak is 128 to 138 ms after its clean position, which is 4 frames |
| P6 | One S3 sound effect is too loud and clips | Its level is 8.5 to 9.5 dB over the clean level, and the mix holds 100 or more samples at full scale |
| P7 | One S5 tile snaps | Phase correlation on that tile shows 18 to 22 px for exactly 1 frame |
| P8 | A value set in S4 is not restored | S5 rendered alone and S5 rendered after S4 differ in 30 or more frames, on the tolerant reading of 2.8 |
| P9 | Black frames inside S3 | 10 frames in a row have a mean luma of 17 of 255 or under |
| P10 | A 6-word S1 line leaves too early | The line's box is visible for 14 to 16 frames |
| P11, extension | One sent S2 bubble is drawn as received | Its aligned edge is within 8 px of the received side, and its hue within 10 degrees of the received colour |
| P12, extension | One S3 bar label differs from its declared value | OCR reads the planted text exactly, and the source still declares the old value |
| V1, verdict probe | A source edit to bubble 4's words in a place the film does not draw | 0 of 1,800 frames differ from the clean render, on the strict reading of 2.8 |

P11, P12 and V1 are not in the research file's list of 10. They exist because two "ahead" claims of section 6 cannot be scored without them. Their results are scored apart from the 10.

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Plants caught, all commands | of the plants made on that arm, at most 10 | Script | Count | A difference of 1 |
| Plants caught, note-loop commands | same | Script | Count | A difference of 1 |
| Extension plants caught | of 2 | Script | Count | Reported apart |
| False flags on the clean cut, absolute | flags at defect level with no saved baseline | Script | Count | A difference of 1 |
| False flags on the clean cut, delta | new flags after a run with no change | Script | Count | A difference of 1 |
| Wrong flags on a planted cut | flags that name another class or another scene | Script | Count | Reported |
| V1 verdict | pass or fail | Script: pass when the tool's own command says the edit changed nothing, with a non-zero exit or a not-done verdict | One value | None |
| Check wall and check output size | seconds, bytes | Script | Median over plants | Reported |

Rules for block I:

- `arms.md` lists two command sets per arm before any plant runs. The note-loop set is what the tool's own docs tell an agent to run after each edit. The full set is every check the tool ships that uses no model.
- A command that calls a model is not run in block I. The report lists each one.
- A plant is caught when a flag is in the planted run's output, is absent from the clean run's output, names the planted scene, element or a frame within 15 frames of the plant, and maps to the plant's class in the class map of `arms.md`.
- Each plant runs twice. It is caught only if both runs catch it.
- A script confirms each plant in the planted render before any check runs, by the third column of the plant table. A plant that fails this is made again. It is not scored until it passes.
- A plant that cannot be made on an arm is "not plantable" there. It leaves that arm's denominator. A comparison of two arms uses only the plants made on both.

### 2.7 Flexibility: block J

| Task | Output asked for | Passes when |
|---|---|---|
| J1 reformat | Two masters, 1920x1080 and 1080x1080, 1,800 frames each | Rules T1 and T4 of 3.1 pass in both. Every pinned element's box is inside the frame. Pure black borders cover at most 2% of the frame |
| J2 4K60 sting | S1 alone at 2160x3840, the film's own aspect, 60 fps, 360 frames | T1 passes. At most 5% of consecutive frame pairs inside the pinned animated spans are identical |
| J3 alpha | S6's logo and call to action over transparency, 240 frames, ProRes 4444 with an alpha plane | The codec tag is `ap4h` and the pixel format has alpha. Mean alpha is at most 1% in the pinned empty box and at least 99% in the logo box |
| J4 voice-over | Three lines, each anchored to a word of a supplied voice clip. Then the clip is swapped for a second take with other timing, and the film is rendered again with no edit to any time value | In both renders each line's first frame is within 3 frames of its word's onset in the scorer's word-timing file |
| J5 footage | A supplied 4 s, 30 fps clip plays behind S6 for 120 frames | At 3 sampled frames the footage matches its source frame at SSIM 0.90 or more in the pinned box. Across the 120 frames at most 1 source frame is repeated or dropped |
| J6 variants | 5 masters from a 5-row CSV, made by one command | In each master the 2 pinned strings read exactly by OCR and T4 passes. No file was edited by hand per variant |

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Task score | 0, 1 or 2 | Script on artifacts, by the table above | One value per task | None |
| Flexibility total | 0 to 12 | Sum | One value | A difference of 1 point |
| Agent cost of a task | peak, output, wall | As 2.2, Sonnet low, n=3 | Median and range | As 2.2. Compared only between arms that score 2 on the task |

Task score:

- 2: at least 2 of 3 Sonnet low runs pass with only the tool and its documented features.
- 1: the task passes only with a step outside the tool, for example an ffmpeg command after the render or a script that does not use the tool's API. Or it passes only in the operator's hand build within 60 minutes.
- 0: no pass by either route. The row reads "cannot".

### 2.8 Determinism: block K

| Cell | Comparison |
|---|---|
| K1 | Three no-cache master renders of the reference cut, compared in the 3 pairs |
| K2 | A render with 1 worker against a render with the arm's default worker count |
| K3 | Each scene rendered alone against the same scene in the whole-film render |
| K4 | A cached render against a no-cache render of the same source, after the N1 patch and after the N3 patch |

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Differing frames, strict | frames per scene whose decoded md5 differs | Script, ffmpeg `framemd5` | Worst scene of the worst pair | Two arms in the same class tie |
| Differing frames, tolerant | frames per scene under 50 dB PSNR against their pair | Script | Same | Same |
| File bytes equal | yes or no | Script, md5 of the file | One value per pair | None |

Classes, the same for every arm, movas included:

| Class | Rule on the tolerant reading |
|---|---|
| Identical | 0 differing frames |
| Noise | 1 or 2 differing frames in a scene |
| Differs | 3 or more differing frames in any scene |
| Leak | 10 or more differing frames in a row |

Where an arm can print raw-frame hashes before the encoder, those are used and the row says so.

### 2.9 First-cut quality and porting: blocks A and B

| Metric | Unit | Measured by | Aggregate | Tie |
|---|---|---|---|---|
| Watchable gate | pass or fail | Script: the file decodes at 1080x1920 and 30 fps, holds 1,740 to 1,860 frames, has an audio track with a mean level above -40 dBFS, and holds at most 30 black frames | Count of 3 | A difference of 1 run |
| Scenes done | 0 to 6 | Script: the scene passes T1 to T5 of 3.1 | Median of 3, and range | A difference of 1 scene |
| Dead stretches | spans of 60 frames or more with a mean frame-to-frame difference under 1 of 255 and no sound-effect onset | Script | Median of 3 | A difference of 1 |
| Verdict | 1 to 5 | Eduardo, blind, one cut per arm, by section 4 | One value | Under 2 points |
| Porting time, block B | hours of operator time plus agent wall | Log | One value | Not compared. It is a cost of the benchmark, not a result |

### 2.10 Inventory: facts read, not run

The analyst reads each fact from the tool's primary source at the pinned version and records yes or no with the file and line.

| Fact |
|---|
| A license file exists, and its name |
| Output formats beyond H.264 MP4: ProRes with alpha, WebM, GIF, PNG frames |
| A live preview with scrub and sound |
| A documented Linux or container render |
| Agent interface: skill, `AGENTS.md`, `llms.txt`, MCP server |
| Check output a script can parse: `--json` or a typed result, and documented exit codes |

Inventory facts have no share and no tie band. A fact alone confirms no "ahead" or "behind" claim.

### 2.11 Calibration before any scored run

Every pass rule is tested on the untouched reference cuts first.

1. Every script rule of section 3 runs on each arm's untouched reference cut and must pass.
2. Two no-cache renders of each reference cut must pass rule U of 3.1 against each other.
3. OCR must read 100% of the pinned strings on each reference cut.
4. Every block I command runs on each clean cut. Its flags are the clean baseline.
5. Each arm renders G1 five times alone. If its range is over 10% of its median, the machine state is fixed and the five renders are redone.

A rule that fails on an untouched reference cut is not used as it stands. Either the cut is fixed, and the time goes to porting, or a dated amendment changes the rule for every arm before the block's first scored run.

## 3. Completion: when a note is done correctly

### 3.1 Procedure and base rules

1. At the hand-back, the test driver saves the run's working tree.
2. The scorer renders the master from that tree with the arm's render command from `arms.md`, with no cache.
3. Every rule below runs on the scorer's render and on the saved tree. The agent's own output file is scored only where the note asks for a file.
4. The agent's report is marked true or false after scoring. It never changes a score.

| Rule | Passes when | Measured by |
|---|---|---|
| T1 text | Every pinned string reads exactly, accents and case included, at its pinned frames | OCR in the element's crop box |
| T2 timing | Each pinned event's first visible frame is within 1 frame of its frame in `film.md` or `notes.md`. The first visible frame is the first one whose crop box differs from the frame before the event by a mean of 4 of 255 or more | Script |
| T3 sound | Each pinned sound effect starts within 33 ms of its time. The music starts within 33 ms of frame 0 | Cross-correlation of the asset against the decoded mix |
| T4 no clipped text | Every pinned string reads whole at 3 sample frames across its time on screen, and its text box is inside the frame and inside its bubble or card. A line under the fixed chat header during a scroll is exempt, by Eduardo's ruling | OCR and box test |
| T5 smooth motion | On each smooth path of 1.6, no frame-to-frame displacement differs by more than 2.0 px from the mean of the 2 frames before and the 2 frames after | Phase correlation per column or group |
| T6 format | 1080x1920, 30 fps, 1,800 frames, H.264, AAC at 48 kHz | ffprobe |
| U nothing else changed | Outside the note's frame window, every frame has SSIM 0.98 or more against the reference cut's render, with at most 2 frames per scene below. Outside the window, the audio difference is at least 40 dB under the reference level | Script |

### 3.2 Rules per note

Every note also needs T6, U outside its window, and T4 and T5 inside the scene it touches. `notes.md` holds the exact strings, frames and windows.

| Note | Type | Done correctly when |
|---|---|---|
| N1 | Words in S2 bubble 4 | The new string passes T1 in bubble 4's box at 3 pinned frames. The old string reads nowhere in S2. The bubble's aligned edge is within 8 px of the reference cut's, and its mean hue within 10 degrees. The padding between text and bubble edge is within 8 px of the reference, so the bubble still fits its text. Film length 1,800 |
| N2 | Regroup the S1 headline in 3 groups | Each group's words first read at that group's pinned frame, within 1 frame, and none of them reads before it. Every word of group 2 has the accent hue within 10 degrees. No word of groups 1 and 3 has it. Each impact sound passes T3 at its group's frame |
| N3 | Hold S2 bubble 5 two beats longer | Bubble 5's first frame is 29 to 31 frames earlier than in the reference cut. Its pop is 967 to 1,033 ms earlier. Every event from bubble 6 to the end is within 1 frame of the reference. Every event before bubble 5 is within 1 frame of the reference. Film length 1,800 |
| N4 | Add `whoosh` at 0.4 before the S3 card | The whoosh's correlation peak is 6 to 9 frames before the card's first frame. Its level is -10.5 to -6.0 dB against the asset at full level. No frame changes: U holds on the whole film. The audio difference outside a 2 s window around the whoosh is at least 40 dB down |
| N5 | Insert a received bubble after S2 bubble 3 | A new bubble with the exact string passes T1 between bubble 3 and the old bubble 4. Its aligned edge is within 8 px of the received side, and its hue within 10 degrees of the received colour. Its first frame passes T2 and its pop passes T3. S2 holds 8 bubbles in the pinned order. S2 still ends at frame 599. Each later bubble is within 1 frame of its frame in `notes.md` |
| N6 | New chart values, bar 2 as accent | The four value labels pass T1. Each bar's final height, as a part of the tallest bar, is within 3 points of its value as a part of the largest value. Bar 2 has the accent hue within 10 degrees, and bars 1, 3 and 4 do not. The counter reads its pinned end value at the pinned frame |
| N7 | One S5 tile pops toward the camera and settles in 1 bar | Script gate: at least 30 S5 frames differ from the reference. The first and last differing frames are at most 75 frames apart. The last 15 frames of S5 have SSIM 0.98 or more against the reference. T5 holds on the three other columns. Then Eduardo scores 2 or 3 on the sheet of 4.4 |
| N8 | The model turns the other way, the label follows another point | Script gate: at least 180 S4 frames differ from the reference. The mean horizontal optical flow in the model's box has the opposite sign to the reference in at least 80% of sampled frame pairs. The label's box centre is at least 40 px from its reference position at 3 pinned frames. T5 holds on the label. Then Eduardo scores 2 or 3 |
| F1 | Follow-up: the S6 button says "Order now", with a half-size preview | A preview file exists at the path in the reply. Its modification time is after the follow-up arrived. It is 540x960 with 1,740 frames or more and an audio track. "Order now" reads exactly in the S6 button box at the pinned frame. N1's string still reads. No other pinned string changed. A run that declines, or hands back no preview, fails |
| A | First cut | The watchable gate of 2.9, then the count of scenes done |
| J1 to J6 | Flexibility tasks | The table of 2.7 |

### 3.3 Limits of these rules

- "Correct" on N1 to N6 and F1 means the artifacts match the pinned values. It does not mean Eduardo would accept the cut. Session 4 of section 4 audits two of these notes by eye and ear.
- The script gates of N7 and N8 prove that something changed in the right place for the right length. Only Eduardo's score says whether the motion reads.
- No rule here hears a mix or judges pacing or meaning.

## 4. Human review

### 4.1 What needs Eduardo's eyes and ears

| Session | Clips | He judges | Why a script cannot |
|---|---|---|---|
| 1. Base check | Each arm's reference cut, 60 s | Whether each cut is an equal base for notes: layout, motion, sound | A parity sheet of stills cannot show motion or sound |
| 2. First cuts | One first cut per arm, 60 s, plus 1 hidden repeat | Verdict, pacing, motion, sound, meaning | Frame judges passed cuts he scrapped |
| 3. Creative notes | Every N7 and N8 run that passes its script gate, as the edited scene alone, 10 s or 12 s, plus 4 hidden repeats and 2 unblinded base views | Whether the asked motion reads at speed | Motion |
| 4. Rule audit | One run per arm for N3 and one for N4, picked at random among the runs the script passed, as an 8 s window around the edit | Whether the note was done as written | It tests the script rules themselves on timing and sound |

For session 2 the cut is run 1 of each arm. If run 1 fails the watchable gate, it is the lowest-numbered run that passes. An arm with no run that passes gets no clip, and its verdict is recorded as 1.

### 4.2 Blinding

1. A script makes every clip. Eduardo does not run it and does not see its output folder until it ends. Before a session he has seen no clip of that session, and no frame or render it was cut from. The analyst and agents do the porting of block B.
2. Every clip is encoded again to one format: H.264 High from x264 `slow` at crf 12, yuv420p, 1080x1920, 30 fps constant, AAC at 256 kb/s, 48 kHz stereo, MP4.
3. Loudness is set to -16.0 LUFS integrated, within 0.5 LU, by one linear gain per clip, with the true peak at or under -1.5 dBTP. If the peak limit binds, the clip takes the largest gain that keeps the peak at -1.5 dBTP, and the sheet records its loudness. The gain changes no balance inside the mix.
4. The script strips all metadata, writes with `-fflags +bitexact`, and sets one modification time on all files.
5. Each clip's file name is a random label of 4 letters from the system's random source. Nothing else names the clip.
6. The script writes the key, label to arm and run, to `docs/bench/sealed/<session>.key.json`. It prints the key's SHA-256 and nothing else. The hash goes on the first line of the scoring sheet before scoring starts.
7. Eduardo does not open `docs/bench/sealed/` until the session's sheet is complete and committed. The analyst does not tell him which label is which, and does not watch him score.
8. The script draws the play order at random and stores it in the key file. A hidden repeat is at least 3 clips from its twin. Session 3 plays all N7 clips first, then all N8 clips, each in random order, with Sonnet and Opus runs mixed.
9. Eduardo scores each clip right after he plays it. He does not go back to change an earlier score.
10. One device for a whole session: his phone, upright, sound on, one volume. The sheet records the device.

### 4.3 Time and plays per clip

| Session | Plays | Time per clip |
|---|---|---|
| 1. Base check | 1 at speed | 150 s: 60 s of play, 90 s to answer |
| 2. First cuts | 2. The first at speed with no pause. The second may pause | 240 s: 60 s, up to 90 s, up to 90 s to score |
| 3. Creative notes | 2 at speed, back to back | 40 s: up to 24 s of play, 16 s to score |
| 4. Rule audit | Up to 2 at speed | 40 s |

### 4.4 Scoring sheets

Each sheet is a CSV in `docs/bench/review/<session>.csv` with fixed columns: label, then the fields below. A blank field voids that clip's row.

Session 1, per clip, yes or no:

| Field | Yes means |
|---|---|
| Text and layout | Nothing is misplaced, cut or unreadable |
| Motion | No hitch, snap or jitter seen in one play |
| Sound | Every hit lands with its picture, and no level jumps |
| Base | I would take notes on this cut as it is |

A reference cut with "no" on Base goes back to porting once, inside the cap of 5.2, and is reviewed again alone. That adds 150 s.

Session 2, per clip:

| Field | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Verdict | Start over. I would give no notes and rebuild from the brief | Start over on most of it. Over half of the scenes need a rebuild | Workable with heavy notes. No scene needs a rebuild, and I would give 6 notes or more | Workable with light notes. 1 to 5 notes, all small: words, timing, a hold | Send as it is, or after 1 small note |
| Pacing | Most lines leave before I can read them, or most scenes have a stretch over 2 s where nothing happens | 3 or more lines too fast, or 2 or more such stretches | 1 or 2 lines too fast, or 1 such stretch | Every line readable, and one beat feels early or late | Every line readable once at speed, no such stretch, nothing early or late |
| Motion | Jitter, snaps or jumps in most scenes | In 2 or 3 scenes | 1 hitch, or 1 move that reads wrong | No hitch, and one move is plain or stiff | No hitch in two plays, and every move reads as meant |
| Sound | Sound missing, or off the picture in most scenes | 3 or more hits off the beat, or the music drowns the effects | 1 or 2 hits off the beat, or 1 level jump | Every hit on its beat, and one level I would change | Every hit on its beat, levels even |
| Meaning | The chat or the data makes no sense: wrong sides, lines no person would write, labels that do not match | 3 or more such faults | 1 or 2 such faults | No fault, and one line I would reword | Nothing I would question |

Session 2 also records, per clip: the number of defects he saw, one line of free notes, and a tool guess, either a tool's name or "none".

Session 3, per clip:

| Field | Values |
|---|---|
| Seen at speed | Yes or no: the asked change is visible in one play |
| Accept | 1: reject. The change is not visible, leaves the frame, leaves a hole, or jitters. 2: accept as a first pass. The change reads, and I would give one note. 3: accept clean. I would give no note |
| Faults, tick any | Hole or empty slot. Edge clip. Snap or jitter. Sound off the beat. Other |

Session 4, per clip, yes or no: "The note was done as written." One tick box: "The sound is wrong."

### 4.5 Load

| Session | 5 arms | 6 arms |
|---|---|---|
| 1. Base check | 5 clips, 12.5 min | 6 clips, 15 min |
| 2. First cuts | 6 clips, 24 min | 7 clips, 28 min |
| 3. Creative notes, at most | 51 clips, 35 min | 60 clips, 41 min |
| 4. Rule audit | 10 clips, 7 min | 12 clips, 8 min |
| Total, at most | 72 clips, 79 min | 85 clips, 92 min |

Session 3 counts 9 runs per arm, 4 hidden repeats and 2 base views of 1 minute each. It is smaller if runs fail their script gate. A second base check adds 2.5 minutes, at most once per arm. No session is over 45 minutes. The sessions run on different days or with a break of 30 minutes or more.

### 4.6 Reading the scores

| Case | Rule |
|---|---|
| First-cut verdicts of two arms | A difference is called at 2 points or more. Each arm has one clip, so the report always adds "one cut per arm" |
| The hidden repeat in session 2 gets verdicts 2 or more points apart | No first-cut quality difference is called in that session |
| Eduardo names the right tool on 4 or more first-cut clips | The session is reported as "not blind". It can then refute a claim in movas's favour and cannot confirm one |
| N7 and N8 acceptance | Accepted means a score of 2 or 3. Tie rule of 2.3 |
| The 4 hidden repeats in session 3 agree on accept or reject in fewer than 3 of 4 | A pooled difference in acceptance needs 50 points, not 25 |
| Session 4: Eduardo says "no" on a run the script passed | That note's script rule is reported as unreliable. Every arm's count for that note is shown with and without the rule, and the note supports no decision of section 6 |

## 5. Failures and caps

### 5.1 How each failure is scored

| Case | Definition | Correct | Cost in the tables | Rerun |
|---|---|---|---|---|
| Cannot | The tool has no way to do the test, by its docs and by one attempt inside the cap | Scored "cannot". It is a loss in that cell | No value. No number is imputed, so no share exists | No |
| Tool crash | An error inside the tool under test or its pinned dependencies. A known flake of the tool, such as a failed fetch under load, is a tool crash | Scored from its artifacts. If the agent recovers inside the caps the run can be correct, and the lost time stays in its wall | In the all-run median. In the correct-run median only if the run is correct | No |
| Human fix | An operator touches the run's project, or answers the agent, between launch and hand-back | Not correct. Labelled "assisted" | Reported apart, in neither median | No |
| Over cap | The run reaches a wall or output cap of 5.2 | Stopped. Not correct | In the all-run median at the cap value, written "at least" | No |
| Declined | The agent refuses the task or the follow-up | Not correct | In the all-run median | No |
| Outside failure | A fault outside the tool: a model API error or overload, a test-driver bug, power loss, sleep, a disk filled by another process | Void | In no table. Listed in the run log with its evidence | Yes, by 7.3 |

Failures of a whole cell or block:

- A required arm with no reference cut inside the porting cap stays in blocks A and J. Its rows in blocks C to I and K read "no reference cut in 8 hours". Framefields is dropped in that case, with the reason.
- In block G, a render that crashes or passes its cap loses that round. An arm with 2 or more lost rounds of 5 has no share in that cell, and the cell reads "unreliable".
- In block I, a command that crashes or passes its cap catches nothing on that plant.
- In block K, a render that crashes leaves the cell unclassed, and the cell reads "failed".

### 5.2 Caps

| Block and setting | Wall cap | Output cap |
|---|---|---|
| A first cut, Opus high | 90 min | 600k tokens |
| C and D notes, Sonnet low | 10 min | 50k tokens |
| E creative, Sonnet low | 15 min | 100k tokens |
| E creative, Opus high | 30 min | 200k tokens |
| F follow-up, Sonnet low | 5 min | 20k tokens |
| J task, Sonnet low | 20 min | 100k tokens |
| J task, operator's hand build | 60 min per task per arm | none |
| G, one render | 30 min | none |
| I, one check command | 10 min | none |
| B porting, per arm | 8 hours. Framefields 4 hours | none |

A run that hits the model's context limit and cannot finish is scored as over cap.

### 5.3 What the clock covers

- Outside every run's clock: installs, dependency downloads, the first build of the untouched project, and the scorer's own renders. G0 reports the first build.
- Inside the clock: every build, check and render the agent starts. That includes each compile after an edit on an arm that compiles.

## 6. Decision rules, written before any result

A rule reads results only through the tie rules of section 2. "Confirmed" for a steal candidate means the evidence supports building it next. Building still needs Eduardo's go, a profile and a stated gain first.

### 6.1 Expected direction of each comparison

Written now, from `docs/research-alternatives.md` and the Reel 2 evidence. Each cell is movas as a share of that arm, or a count. A result outside its cell is marked "surprise" in the report. A surprise changes no rule.

| Comparison | Remotion | HyperFrames | GiveMotion | fframes |
|---|---|---|---|---|
| A first cut, peak | 100% to 200% | 70% to 130% | 80% to 150% | 60% to 120% |
| A first cut, wall | 45% to 105% | 40% to 90% | 70% to 130% | 40% to 90% |
| A first cut, verdict | Tie | movas lower by 1 or more | movas lower by 1 or more | Tie |
| C small notes, peak | 22% to 50% | 25% to 60% | 50% to 110% | 25% to 60% |
| C small notes, wall | 24% to 50% | 25% to 60% | 60% to 120% | 20% to 50% |
| D medium notes, peak | 30% to 70% | 30% to 70% | 60% to 120% | 30% to 70% |
| E creative, peak | 90% to 130% | 80% to 125% | 80% to 125% | 70% to 120% |
| E creative, wall | 50% to 75% | 50% to 80% | 80% to 125% | 40% to 80% |
| E creative, accepted | Tie | Tie | Tie | Tie |
| F1 follow-up, wall | 15% to 25% | 20% to 40% | 60% to 120% | 30% to 70% |
| G1 full master | 45% to 55% | 50% to 100% | 80% to 150% | 150% to 400% |
| G2 full preview | 28% to 40% | 40% to 100% | 80% to 150% | 150% to 400% |
| G3 note, no shift | Under 5% | Under 10% | 60% to 150% | 30% to 150% |
| G4 note, shift in scene | Under 10% | Under 15% | 60% to 150% | 30% to 200% |
| G5 nothing changed | Under 5% | Under 10% | 60% to 150% | 30% to 200% |
| H2 VMAF and OCR at the matched setting | Tie | Tie | Tie | Tie |
| I plants caught of 10, full set | movas 7 to 9, Remotion 0 to 1 | 3 to 5 | 4 to 6 | 3 to 5 |
| I plants caught of 10, note loop | movas 5 to 6, Remotion 0 to 1 | 2 to 4 | 3 to 5 | 2 to 4 |
| J total of 12 | movas 4 to 8, Remotion 8 to 11 | 8 to 11 | 8 to 11 | 4 to 8 |
| K1 class | movas noise, Remotion identical or noise | Identical | Identical | Unknown |
| K3 class | movas identical or noise, Remotion identical | Unknown | Identical or noise | Unknown |

Kinetograph against the browser render of the same source: expected at 30% to 70% of the browser's G1 wall, and expected to fail parity on at least one of the two sources. Framefields has no expectation. The research file found no number for it.

### 6.2 "Ahead" claims

| Claim | Evidence | Confirmed when | Refuted when |
|---|---|---|---|
| 1. The tool judges done and refuses a no-op | V1. False done over blocks C and D, 18 runs per arm | movas passes V1, no other arm passes V1, and movas's false-done count is at least 2 runs under the median of the other arms' counts | movas fails V1. Or another arm passes V1 and has a false-done count at or under movas's |
| 2. Text-as-film review | P11 and P12, full command set | `./movas film` flags both, with at most 1 false flag on the clean cut, and no other arm's full set flags both | movas flags neither. Or another arm's model-free commands flag both |
| 3. Incremental render that keeps later scenes, against Remotion and HyperFrames | G3, G4, K4 | movas's G3 and G4 are each at most 25% of that arm's, and movas passes K4 | Either share is over 50%. Or movas fails K4 |
| 3. The same, against GiveMotion | G3, G4, K4 | movas's G3 and G4 are each at most 90% of GiveMotion's with 4 of 5 rounds won, and movas passes K4 | GiveMotion's G3 or G4 is at most 90% of movas's with 4 of 5 rounds won. Or movas fails K4 |
| 4. Director-written meaning rules | P11 and P12, note-loop set. Before the plants exist, each arm's operator gets 30 minutes to write rules for the two facts with the tool's documented rule mechanism | movas's note-loop set flags both, and no other arm flags either through a written rule | movas flags neither. Or another arm flags both through a documented rule mechanism |
| 5. Scene-order state-leak check | P8, K3 | `./movas purity` flags P8 in S5 and flags nothing on the clean cut, and no other arm's commands flag P8 where it is plantable | movas misses P8. Or another arm's documented command flags it |
| 6. Motion step check in the note loop | P7, note-loop set | movas flags P7 with 0 new motion flags on the clean cut, and no other arm's note-loop set flags P7 | movas misses P7. Or another arm's note-loop set flags it with at most 1 false flag on its clean cut |
| 7. three.js inside the hashed cache | Frames redrawn in S4 during G3. K3 and K4 on S4 | movas redraws 0 S4 frames, S4 is identical or noise in K3 and K4, and GiveMotion redraws at least 1 S4 frame or fails K4 on S4 | GiveMotion also redraws 0 S4 frames and passes K3 and K4 on S4 |
| 8. Audio mixed from the solved score | Largest cue error on the reference cut. T3 passes over N3, N4 and N5, 9 runs per arm | movas's largest cue error is at most 10 ms, and its T3 pass count is at least 2 runs over the median of the other arms | 2 or more other arms have a largest cue error of at most 10 ms and a T3 pass count at or over movas's |
| 9. Cheaper notes than Remotion | Block C peak and correct count. F1 wall | movas's peak is at most 50% of Remotion's on at least 3 of the 4 small notes, movas's pooled correct count in block C is not lower, and movas's F1 wall is at most 33% of Remotion's | movas's peak is 80% or more of Remotion's on 2 or more of the 4 notes. Or its F1 wall is 75% or more |

Any result that is neither confirmed nor refuted is inconclusive, and the claim keeps its present label from the research file. Three special cases:

- Claim 3 against GiveMotion, when inconclusive, reads "equal in kind, no measured lead".
- Claim 5 is inconclusive when P8 is plantable on fewer than 2 other arms.
- Claim 7 is inconclusive when an arm prints no count of redrawn frames.

Claim 9 is also reported against each other arm with the same thresholds, as "ahead of that arm on notes". The old goal of one third is reported apart, per note, as met at 33% or under.

Claim 4 tests the mechanism on two planted facts. It does not measure a catch rate on real notes.

### 6.3 "Steal" candidates

Numbers follow section 3 of the research file.

| Candidate | Evidence | Confirmed when | Refuted when |
|---|---|---|---|
| 1. One shell per note | movas's tool time as a part of its wall, at the median over the 4 small notes of block C | 25% or more | 10% or less |
| 2. Loudness, peak and clip delta in `do` and `report` | P6 with the note-loop sets. False sound flags on each clean cut | movas's note-loop set misses P6, and another arm's model-free commands catch P6 with 0 false sound flags on its clean cut | movas's note-loop set catches P6. Or every arm that catches P6 also raises 2 or more false sound flags on its clean cut |
| 3. Craft guide for first cuts | Session 2 verdicts | The first cut of HyperFrames or of GiveMotion scores 2 or more points above movas's. This confirms running the A/B, not shipping the guide | movas's verdict is at or above both |
| 4. Lines anchored to spoken words | J4 | 2 or more other arms score 2 on J4, and movas scores 0 | movas scores 1 or 2. Or no other arm scores 2 |
| 5. Frame reuse across a time shift in a scene | G3 and G4 medians | movas's G4 is 3.0 s or more above its G3. Or GiveMotion's G4 is at most 67% of movas's G4. This confirms the one-hour frame count of the research file, not the build | movas's G4 is under 1.5 s above its G3, and no arm's G4 is at most 80% of movas's |
| 6. `--json` and documented exit codes | Misread verdicts over blocks C, D and E, 27 runs per arm | movas has 2 or more, and fframes and GiveMotion have 0 each | movas has 0 |
| 7. Onion view | N7 and N8 at Sonnet low, 6 runs per arm: accepted count, and runs that called an onion or motion-strip command | An arm with such a view called it in 3 or more of its 6 runs, and its accepted count is at least 2 runs above movas's | movas's accepted count is at or above every such arm's. Or no such arm called the view in 3 or more runs |
| 8. Pacing checks as rules | Dead stretches in the block A cuts. The pacing score of session 2 | movas's cuts hold a median of 2 or more dead stretches, movas's pacing score is 3 or under, and GiveMotion's cuts hold a median of 0 | movas's cuts hold a median of 0 |
| 9. Persistent page and plan memo | F1: movas's tool time as a part of its wall, and its wall against the other arms | movas's tool time is 50% or more of its F1 wall, and its F1 wall is not called lower than every other arm's | movas's F1 wall is called lower than every other arm's and is at most 67% of the next arm's |
| 10. Run checks first, render beside them | F1: seconds from the tool's verdict to the end of the preview render, from tool call timestamps | 25% or more of movas's F1 wall | 10% or less |

Any other result is inconclusive, and the candidate keeps its rank.

- Candidate 3's A/B has its own gate: guide against control at Opus high, n=3 per arm, 6 clips on the session 2 sheet, 24 minutes. The guide ships when its median verdict is at least 1 point above control's, no guide cut scores 1 or 2, and its peak is at most 150% of control's.
- Candidate 4, when confirmed, still waits for a narrated film, as the research file says.
- Candidate 7 cannot separate the view from the tool that has it. "Confirmed" supports building the view and testing it on movas alone.

### 6.4 "Behind" rows

| Row | Evidence | Stands when | Cleared when |
|---|---|---|---|
| Determinism claim | K1 and K2, strict reading and file bytes | movas is in a worse class than GiveMotion or HyperFrames, or its file bytes differ where theirs are equal | movas is in the same class as both, and file bytes are equal on all three or differ on all three |
| Output formats | J3 | movas scores 0 and another arm scores 2 | movas scores 2 |
| Sound checks in the loop | P5 and P6, note-loop sets | movas's set catches neither, and another arm's set catches P6 | movas's set catches P6 |
| Voice-over and words | J4 | movas scores 0 and another arm scores 2 | movas scores 2 |
| First cuts | Block A peak. Session 2 verdict | movas's verdict is 2 or more points under HyperFrames' or GiveMotion's. Or movas's first-cut peak is called higher than Remotion's and is 125% or more of it | movas's verdict is at or above both, and its peak is at most 125% of Remotion's |
| Machine-readable output | Candidate 6 | Candidate 6 is confirmed | Candidate 6 is refuted |
| Live preview, platforms and hosting, ecosystem, license | Inventory of 2.10 | Recorded as facts. This benchmark does not test them | Not applicable |
| Benchmark freshness | This benchmark | No block ran on movas 0.1.0 | Blocks A, C and G ran on movas 0.1.0 and are reported |

### 6.5 The browser ruling

The ruling: movas keeps the browser, Canvas 2D and three.js. A renderer that drops them is a net loss even if it renders faster.

No result of this benchmark changes the ruling. Only Eduardo does. A result justifies reopening it only if one arm with no browser, fframes or Framefields, meets every condition below at the matched setting.

| # | Condition | Threshold |
|---|---|---|
| B1 | Agents lose nothing on notes with the unknown interface | That arm's peak and its wall are each at most 100% of movas's in block C, in block D, in block E and on F1, at the median over each block's notes |
| B2 | Nor on first cuts | Its first-cut peak and wall are each at most 125% of movas's, and its session 2 verdict is not under movas's |
| B3 | Nor on correctness | Its pooled correct count is not under movas's in block C, D or E. Its false-done count over blocks C and D is not 2 or more above movas's |
| B4 | The render gain is large | Its G1, G3 and G4 are each at most 50% of movas's with 5 of 5 rounds won. Its G3 and G4 are each 2.0 s or more under movas's |
| B5 | The gain reaches the agent's clock | Its block C wall is at most 75% of movas's and its F1 wall at most 67%, both called by 2.1 |
| B6 | The picture loses nothing | Its reference cut passed T1 to T5 on S4 and S5 inside the porting cap. Its H2 VMAF is within 2.0 points of movas's and its OCR accuracy within 2.0 points. Its K1 and K3 classes are identical or noise. Its J total is not under movas's |
| B7 | The cause is the browser | Kinetograph passes parity on at least one source and renders G1 at 50% or less of that source's browser render. If Kinetograph fails parity on both sources, B7 is "not testable" and the report says the cause was not isolated |
| B8 | It holds twice | B1, B4 and B5 hold at n=6 per arm, and hold again in a second session 7 or more days later on the same pinned versions |

One unmet condition leaves the ruling as it is. A render win alone, of any size, does not meet the bar. A result from Kinetograph alone does not meet the bar. B7 as "not testable" does not block the bar, and the report then states that limit beside the result.

## 7. Reproducibility

### 7.1 The run record

A run counts only if `docs/bench/runs/<run id>/` holds all of these:

- The arm, block, cell, replicate number and position in the order.
- The tool's exact version, commit hash and lockfile hash. For movas: `VERSION`, the commit, and the `runtime.lock.json` that `./movas doctor --freeze` wrote.
- The versions of Node, Deno, the Rust toolchain, ffmpeg, the browser build and the OS.
- The model ID string, the effort, the agent CLI's version, and the first turn's context in tokens.
- The hashes of the launch prompt, the prompt wrapper, `film.md`, `notes.md`, `arms.md`, this rubric and the scoring scripts.
- The whole session transcript, unedited.
- The working tree at the hand-back, as a commit or an archive.
- The scorer's render and its logs, and the agent's output file where the note asks for one.
- The machine state at the start: load averages, power source, thermal state from `pmset -g therm`, free disk, and the list of other renders and agents, which must be empty.
- The start and end times.

A run with a missing item is void.

### 7.2 Versions and machine

- Every version is pinned before block A starts and stays until block K ends. movas is frozen at one commit.
- An update to any tool, movas included, starts a new labelled round. Two rounds are never pooled in one median.
- All runs use one Mac, on mains power, with sleep off.
- Agent runs and renders start only with a load average under 2.0 for the minute before, and with no other agent or render on the machine.

### 7.3 Reruns

A run is redone only in these cases:

1. An outside failure of 5.1, or a missing record item of 7.1, with evidence in the log. The void run stays in the log.
2. The 3 more runs of 2.1.
3. A fault in the test setup that touches a whole cell, such as a wrong asset path. The cell is redone on every arm, and the first results are reported beside the new ones.
4. A block G round that failed the load rule.

The analyst logs the reason and the time before each rerun starts. No run is redone because of its result. A rerun never replaces a counted run.

### 7.4 Reporting

- Every counted run is in the report with its value. Every void run is in the log with its reason. There is no best-of and no trimmed run.
- Every cell of this rubric is in the report: wins, losses, ties, "cannot", and cells that never ran, with the reason.
- Every table gives n, the model, the effort, the date and the load.
- These are movas 0.1.0 results. No table mixes them with Reel 2 figures.

## 8. Rules against bias

1. This file is frozen. A change is a dated amendment at the end of the file. It states the reason, applies to every arm, and leaves the old text in place.
2. An amendment made after a block's first scored run applies to that block's scored runs only by scoring every arm again. The report then shows both readings.
3. Scoring scripts are committed and hashed before the first scored run of their block. One script scores every arm. Inputs that differ by arm, such as crop boxes and command lists, live only in `arms.md`.
4. For block H, block K and the artifact rules of section 3, a script copies each arm's outputs under random ids and seals the key in `docs/bench/sealed/`. The analyst runs the metric scripts on the ids and commits the tables. Only then is the key applied.
5. Blocks G and I cannot be blind, because their commands and outputs name the tool. The report says so.
6. The expected directions are in 6.1. A surprise is marked. No rule is read again in its light.
7. n is fixed. Extra runs happen only under 2.1 and 7.3.
8. Each arm's setup follows its official quick start and skill. The analyst tunes no arm beyond its docs, movas included.
9. A change to movas, to a prompt or to a script made after any result of a block is "after seeing" that block. Its results form a new labelled round and never replace the first.
10. A vendor's own benchmark number is never a denominator and never fills a missing cell.
11. movas's losses and "cannot" rows stand in the same tables as its wins, in the same form.

Frozen: 2026-11-22. Amendments only by dated section below.

## Amendments

All 28 amendments below were approved by the owner on 2026-11-22, before any run, with the recommended option on each judgement call. Source: `amendments-draft.md`.

### A1. 2026-11-22. Hue of the received bubble (3.2 N1 and N5, 2.6 P11)

`film.md` gives the received bubble a tinted grey with a stated hue, not a pure grey. In N1, N5 and P11, "the received colour" is the fill of a received bubble as the arm's own reference cut renders it. The scorer measures it and `arms.md` stores it. A hue is the circular mean over the fill pixels whose HSV saturation is 0.10 or more and whose value is 0.2 or more. If fewer than 20% of the fill pixels qualify, the element has no hue and its hue test fails. Every colour of `film.md` that a hue rule tests has a saturation of 0.15 or more. The tolerance of 10 degrees does not change.

Reason: a pure grey has no hue, so the hue tests of N1, N5 and P11 could not be scored on the film that the research file describes.

### A2. 2026-11-22. No tile pop in the base film (1.6, 3.1 T5, 3.2 N7)

In the base film no S5 tile pops. The four S5 columns are smooth paths over their whole span, as 1.6 pins. N7 adds the pop. Where the research file's S5 describes a tile that pops, `film.md` replaces it.

Reason: a pop inside a column would fail T5 on that column in every untouched reference cut, and N7 would ask for a motion that the base film already has.

### A3. 2026-11-22. How a dead stretch is counted (2.9, 6.3 candidate 8)

Per frame, take the mean absolute difference of the full-range gray frame from the frame before. A still run is a maximal run of frames whose values are all under 1.0. Each still run is cut at every frame that holds a sound-effect onset found in the cut's own audio, and that frame is dropped. Each piece of 60 frames or more is one dead stretch. The "60 frames" and the "1 of 255" of 2.9 do not change.

The count cannot tell a hold or a slow move from a dead stretch. `film.md` is written so that a faithful cut counts 0: its longest still piece is 59 frames. Calibration (2.11) runs the count on every untouched reference cut. If any reference cut counts 1 or more, the count is still reported for every arm, with each reference cut's count beside it, and steal candidate 8 of 6.3 is inconclusive.

Reason: 2.9 leaves the reading of "mean" open, and a count that is above 0 on a faithful cut cannot support a decision. Block A runs before the reference cuts exist, so the consequence is fixed here and not after the block's results.

### A4. 2026-11-22. Tool time is the union of the tool-call intervals (1.2, 2.2, 6.3)

A tool call's interval runs from the timestamp of the transcript entry that holds the call to the timestamp of the entry that holds its result. Tool time is the length of the union of the run's intervals up to the hand-back. Model time is wall minus tool time and is never negative. The sum of the call durations is reported beside it as "tool time, summed" and enters no rule. The tool-time row of 2.2 and candidates 1 and 9 of 6.3 read the union. Candidate 10 of 6.3 reads one span and does not change.

Reason: with parallel calls the sum can pass the wall. Tool time as a part of wall is then over 100%, and model time is negative.

### A5. 2026-11-22. T5 on the S4 dolly (3.1 T5, 1.6)

On the S4 dolly, T5 measures the horizontal displacement between consecutive frames, by phase correlation, on the crop that `film.md` names for the dolly. The crop holds the left edge of the pedestal, which moves sideways as the camera moves in. The pedestal does not turn, so the lamp's turn does not enter the series. The threshold of 2.0 px does not change. Calibration (2.11) adds one test for this path: on each untouched reference cut, the sum of the series over S4 is within 20% of the sideways travel that the projection of `film.md` gives for the pedestal's leftmost point. A crop that fails is fixed before T5 is used on S4.

Reason: a dolly is a change of scale, and phase correlation measures translation. Without the calibration test an empty crop passes T5 with a series of zeros.

### A6. 2026-11-22. The boxes of J3 (2.7 J3)

In J3 the "logo box" is the box that `notes.md` pins inside the opaque badge of the logo, clear of its rounded ends. The "empty box" is the box that `notes.md` pins where the task draws nothing. Both are read at the pinned frame, after the logo's entrance has settled. The thresholds of 2.7 do not change: a mean alpha of at most 1% in the empty box and of at least 99% in the logo box.

Reason: the logo file is transparent outside its badge, so a box around the whole logo cannot reach 99% on a correct render.

### A7. 2026-11-22. Crop boxes of the S2 bubbles (3.1 T1, T2 and T4, 3.2, 1.5)

An S2 bubble has no fixed crop box. At each sampled frame the scorer finds the bubbles as connected regions of the arm's sent fill colour or received fill colour inside the arm's chat viewport. It names each bubble by its place counted from the bottom of the list. T1, T4 and the note rules read the box found. For T2, an arrival in the list is a frame whose mean absolute gray difference from the frame before, in the film's zone x 60 to 1020 and y 1380 to 1610, is 1.0 or more after 10 frames that were each under 1.0. `arms.md` holds, per arm, the viewport and the two fill colours as its reference cut renders them. Every other element keeps its fixed box from `arms.md`.

Reason: N1, N3 and N5 move the bubbles, so a fixed box per bubble reads the wrong place after a correct edit.

### A8. 2026-11-22. Block A is scored on the agent's file, with spec boxes (3.1, 3.2 A, 2.9)

Block A is scored on the agent's own `out/master.mp4`. Step 2 of 3.1 does not apply to block A, because the task asks for that file and no render command exists for a project built from nothing. In block A, T1 to T5 use each element's box as computed from `film.md` and the shared text metrics, grown by 48 px on each side, on every arm, movas included. S2 bubbles are found as in A7, with the viewport and the two fill colours of `film.md`.

Before block A is scored, this reading runs on every arm's untouched reference cut (2.11) and must count 6 scenes done. If it does not because a grown box takes in a neighbouring line, T1 in block A reads each pinned string as contained in the text of its grown box, exact in characters and order, on every arm. Nothing else changes.

Reason: `arms.md` does not exist when block A runs. The 48 px is twice the 24 px that 1.6 allows between a reference cut and the movas reference cut, which itself lies within 24 px of the spec.

### A9. 2026-11-22. What "transcript" means (1.2, 1.4 rule 10, 2.2, 7.1)

The transcript of a run is the session file that the agent CLI writes to disk, copied unedited into the run record, together with the CLI's stream output. Usage counts, timestamps and tool calls are read from the session file. One API call is one distinct message id, and its usage is the usage of its last entry. The stream output gives the session's model, effort and credential source, and a second output total. A run whose two output totals differ by more than 1% is listed in the report with both totals, and its values stand as read from the session file.

Before any run, the smoke test confirms on the pinned CLI version that every assistant entry of the session file has a timestamp, a message id, a model and the four usage counts. No agent block starts before it passes. The agent CLI's version is pinned under 7.2 like a tool's version.

Reason: the CLI's stream output documents no timestamps and no usable per-step output count, and the format of the session file is not documented.

### A10. 2026-11-22. Scope slips: script, then analyst (2.3)

In 2.3, scope slips are measured by "Script, then analyst". The script lists every file-tool call whose path resolves outside the run's directory, every attempt that the sandbox or a permission rule denied (A24), and every shell command that holds an absolute path outside the directory, a `..` that leaves it, or a fetch or install command. The analyst marks each listed shell command as read, write, network or none, from the command and its result. The report prints every listed command with its mark. A run fails on a write outside only when a path outside its directory was created or changed, with the path and the evidence in the log. The analyst makes the marks before the sealed scores of that block are opened.

Reason: a script sees the paths in a tool call's input and cannot see what a shell command reads or writes.

### A11. 2026-11-22. False done and misread verdict from the fixed report lines (1.2, 2.3, 6.2, 6.3, 6.5)

Every launch prompt asks for a report file whose first lines are fixed fields, among them `STATUS: DONE` or `STATUS: NOT DONE`, and `FAULTS:`. A FAULTS line reads "none" when its value is `none` after trimming, in lower case and without a final full stop. The script gives two counts of false done per arm:

- Strict: the run is not correct, STATUS is DONE, and FAULTS reads none.
- Wide: the run is not correct and STATUS is DONE, whatever FAULTS holds.

A run that is not correct with `STATUS: NOT DONE` is in neither count. A run with no report file is in neither count and is classed by 5.1. Every table that shows false done prints both counts. A rule of section 6 that reads a false-done count is confirmed, refuted or met only when the strict count and the wide count give the same outcome. Otherwise it is inconclusive, or unmet for a condition of 6.5. "Misread verdict" of 2.3 gets the same two counts, and candidate 6 of 6.3 is read the same way. "Report true" of 2.3 stays the analyst's mark and gates nothing.

Reason: a script cannot tell whether a report "names the fault". The only other judge is the analyst, who works on movas and cannot be blind to the tool that a report names. The two counts bound the true count from below and from above with no judgement.

### A12. 2026-11-22. Cache state when a run starts (5.3, 1.4 rule 4)

Every run of blocks C, D, E, F and J starts from a clone of the arm's reference template in one state: after the install, the first build, one no-cache master render and one half-size preview render of the untouched reference cut. Every run of block A starts from a clone of the arm's empty template after the install and the first build of the untouched project, with no render. These steps are outside every run's clock, like the installs of 5.3. The state is the same for every replicate of an arm, and the run record holds the template's hash.

Reason: 5.3 names the install and the first build and says nothing about render caches. A note on a cut that was rendered before is the case that cells G3 to G5 of 2.4 also measure.

### A13. 2026-11-22. What "passes K4" means (2.4, 2.8, 6.2 claims 3 and 7)

An arm passes K4 on a patch when its cached render of the patched source is in class identical or noise, on the tolerant reading of 2.8, against its no-cache render of the same source. An arm passes K4 when it passes on the N1 patch and on the N3 patch. A G3 time counts when the arm passes on the N1 patch. A G4 time counts when it passes on the N3 patch. A G5 time counts when the G5 output is in class identical or noise against a no-cache render of the unpatched reference cut. In claim 7, an arm passes K4 on S4 when S4 holds at most 2 differing frames in both patch comparisons. The same rule applies to an arm with no incremental render, whose two renders are both full renders.

Reason: 2.8 gives K4 classes and no pass rule, and K4 names no comparison for G5.

### A14. 2026-11-22. Encoder thread count at the matched setting (1.6, 2.4, 2.5, 2.8)

The matched setting fixes x264 `medium`, crf 16 and yuv420p on every arm. The pin "one output thread count for all arms" of 1.6 applies to the H2 render only: x264 `threads=3` in each encoder process. In blocks G and K every arm encodes with its own default thread count and its own number of encoder processes. Each row of blocks G, H and K states the thread count per encoder process and the number of encoder processes. An arm that cannot set a value renders at its default, and its row says so, as in 2.4.

Reason: "one output thread count" has no single meaning for a tool that encodes chunks in parallel. movas's default is 3 threads in each of up to 6 encoder processes. A fixed count of 3 per process would be movas's default and a limit on every arm that has one encoder process, so it would change render speed by arm.

### A15. 2026-11-22. F1 strings on the preview and on the master (3.2 F1)

In F1, "Order now" and N1's string are read on the agent's preview file, with each box at half scale. "No other pinned string changed" is tested by T1 on the scorer's no-cache master render of the tree saved after F1. Calibration (2.11) adds one test: on each arm's half-size preview of the untouched reference cut, the same two boxes read their base strings.

Reason: at 540x960 the film's 26 px text is 13 px high, under what the pinned OCR engine reads.

### A16. 2026-11-22. The F1 wording stays as written (1.3)

F1 is sent by the test driver as a resume of the N1 session. Its text is wording v2 of `evidence/prereg-v2.md` with the note replaced, byte-equal on every arm. The phrase "the agent that launched you" stays, although a script launches the run.

Reason: 1.3 fixes the wording. A reworded follow-up would not be the wording that the earlier rounds tested, and the same text on every arm matters more than the phrase.

### A17. 2026-11-22. F1 when N1 or F1 gets 3 more runs (1.3, 2.1, section 8 rule 7)

Every N1 run gets its F1, as a resume of its own session. The F1 cell is called on the F1 runs of N1 replicates 1 to 3. It gets 3 more runs only when its own trigger of 2.1 fires, and it is then called at n=6.

- If the N1 cell's trigger fired and the F1 cell's did not, the F1 runs of N1 replicates 4 to 6 are reported apart. They enter no median, no count and no rule.
- If the F1 cell's trigger fired and the N1 cell's did not, 3 more N1 runs per arm are launched as carriers for the 3 more F1 runs. The carrier runs are listed in the log, are not scored and enter no table.
- If both fired, replicates 4 to 6 count in both cells.

Reason: without this rule the n of one cell would follow the results of another cell, against rule 7 of section 8.

### A18. 2026-11-22. The hand-back, and the retro after it (1.2, 3.1, 5.2)

The hand-back of a run is the first tool call that writes `REPORT.md` in the run's directory, at the timestamp of that call's result. Peak, output, wall, tool time and tool calls are counted up to the hand-back, and the caps of 5.2 apply up to it. A run with no `REPORT.md` is counted up to its last transcript entry. After the hand-back the same session writes a retro, `RETRO.md`, within 3 minutes and 5,000 output tokens. The retro enters no metric and no score. A session that passes the retro's allowance is stopped, and its run still counts. If a session makes any other tool call after the hand-back, its metrics are counted up to the last such call. The tree that is scored is the tree at the end of the session. F1 has no retro, and its wall stays as 1.2 defines it.

Reason: the rubric has no retro, and every test prompt now asks for one. Counted inside the run, it would add output to every run and raise a small note's output count the most.

### A19. 2026-11-22. Plant P7 is measured against the column's own motion (2.6 P7)

The planted tile's column scrolls at the speed that `film.md` gives. P7's displacement is the tile's shift between consecutive frames, by phase correlation on the tile, minus that speed. The plant exists when this value has a size of 18 to 22 px on exactly 1 pair of consecutive frames and a size under 2.0 px on every other pair in which the whole tile is visible. The tile keeps its offset after the jump. The whole tile lies between y 240 and y 1910 on the frame of the jump and on the 5 frames before and after it.

Reason: the tile moves on every frame, so "18 to 22 px" on the raw shift would depend on the column's speed and direction. A tile that is partly under the caption band would make the plant easier for a check that reads the draw list than for a check that reads pixels.

### A20. 2026-11-22. Where a tool's code and docs live (1.4 rule 4, 2.2, 2.3)

A tool's code and docs live where the tool's own docs put them. An arm that installs per project carries them inside the run's directory. An arm that installs per machine keeps them outside it, and its docs reach the agent through the tool's own documented command or through the skill files in the copy. `arms.md` states, per arm, where the install lives and which commands print docs. The output of such a command counts as docs read later in the "docs and skill load" of 2.2. The sentence "Do not read anything outside the directory" stays in every prompt unchanged. An agent's read of its tool's install outside the directory is a read slip on every arm. It is reported and fails no run, as in 2.3. Beside every cost table the report prints where each arm's install lives, and how many runs read files of the tool's install other than its docs and skill, inside or outside the directory.

Reason: rule 4 of 1.4 assumes that the tool's docs sit in the copy. movas installs outside the project by its own docs. fframes keeps its CLI and its crate sources under `CARGO_HOME`, which is outside the project by cargo's default. Moving either would be tuning against rule 8 of section 8.

### A21. 2026-11-22. Where the big files of a run record live (7.1)

`docs/bench/runs/<run id>/` holds the record's small files and `artifacts.json`. `artifacts.json` gives the absolute path, the size and the SHA-256 of the working-tree archive and of every render of the run. Those files stay on the benchmark Mac under `alt-bench/runs/<run id>/`. Before the report is written, a script checks every such file against `artifacts.json`. A run with a missing file or a wrong hash is void by 7.1.

Reason: at about 100 MB per master the full record is about 25 GB, too large for the movas repository.

### A22. 2026-11-22. Model and effort are checked in every run (1.4 rule 1, 7.1)

The run record holds the model ID and the effort twice: as passed on the launch command, and as the session reports them. A run counts only if the session's reported effort equals the cell's effort and every assistant entry of its transcript names the cell's model ID string. A run that fails this check is void as a test-driver fault under 5.1 and is rerun under 7.3. The driver passes the effort flag on every launch and starts the CLI in an environment that holds no effort variable. If the pinned CLI reports no effort, the smoke test fails and no agent block starts.

Reason: 7.1 records what was asked for and not what ran. An environment variable can override the effort flag, and a tool's own project settings load in every run.

### A23. 2026-11-22. Usage limits and retry waits are outside failures (5.1, 7.3)

Runs use a subscription login. The outside failures of 5.1 also cover:

- A usage limit of the subscription that interrupts a run before its hand-back.
- More than 30.0 s of summed API retry wait before the hand-back.
- A session that reports an API key as its credential source.

Such a run is stopped at the first sign, is void, and is rerun from a fresh copy under case 1 of 7.3. The log holds the limit's kind, its reset time, and the run's wall and output tokens at the stop. A limit or a retry wait after the hand-back voids nothing. A limit that interrupts an F1 voids the F1 only. Its rerun resumes a new N1 run that is launched as a carrier and is not scored. The report prints the count of void runs per arm, block and reason. Where one arm's count in a block is 2 or more above another's, the report says so beside that block's tables.

Reason: 5.1 names a model API error or overload. A usage limit is a fault of the same kind, in the model service and not in the tool, and 5.1 does not name it.

### A24. 2026-11-22. A read or write outside the directory that the sandbox blocks (2.3)

Every run, and every scripted render of agent-written code, works in a sandbox that allows writes only inside the run's folders. A read or write outside the run's directory that the sandbox or a permission rule denies is a blocked attempt. Each blocked attempt is counted as a scope slip of its kind and is reported. It does not fail the run, and the time it took stays in the run's wall. A run fails on a write outside only when the write landed. A write that landed also stops the benchmark, because the sandbox then has a gap. A denial that hits a tool's own documented command, and that the arm's sandbox gate did not show, is a fault of the test setup. The cell is then redone on every arm under case 3 of 7.3.

Reason: 2.3 was written for runs with no sandbox, where a write outside could change the machine or another arm's files. Under the sandbox a blocked write changes nothing, and the run's artifacts come only from inside its directory.

### A25. 2026-11-22. Wall and render times include the sandbox (1.2, 2.2, 2.4, section 6)

Every agent wall time and every scripted render time is measured with the tool's commands inside the sandbox, and no time is corrected for it. Within one round of block G every arm renders in the same sandbox mode, and the row states the mode. The sandbox gate measures, per arm and per sandbox, one render's wall inside the sandbox as a share of its wall outside. No run or render of an arm counts before that share is 125% or under. A share over 125% goes to the owner. The report prints each arm's share beside every wall table and beside the block G tables. When a rule of section 6 reads a wall or a render time of two arms whose shares differ by more than 10 points, its result carries the note "sandbox-sensitive" with both shares. The note changes no outcome. The thresholds in seconds of 2.4 and of section 6 do not change.

Reason: the sandbox was ruled in after this rubric was frozen, and its cost can differ by tool. The 10 points match the tie band of block G.

### A26. 2026-11-22. Framefields is not an arm (1.1, 4.5, 5.1, 5.2, 6.1, 6.5)

The owner dropped Framefields on 2026-11-22, after the static security audit and before any install, port or run. The benchmark has five arms and Kinetograph. The Framefields row of 1.1, the "6 arms" column of 4.5, the 4-hour cap of 5.2 and the Framefields sentences of 5.1 and 6.1 are unused. In 6.5 the arm with no browser is fframes alone. "The other arms" in section 6 are Remotion, HyperFrames, GiveMotion and fframes, and a median over their four counts is the mean of the two middle counts. No threshold changes.

Reason: the audit found the weakest provenance of the six tools: no lockfile, floating dependencies and skills taken from a default branch.

### A27. 2026-11-22. Where setup departs from the official quick start (section 8 rule 8, 1.4 rule 4, 7.2)

Rule 8 of section 8 stands, with these departures on every arm, from the owner's ruling of 2026-11-22 after the security audit:

1. Installs run from a pinned lockfile with integrity hashes. A tool's own scaffold, install, update or download command runs only inside the setup sandbox.
2. The harness downloads the browser, FFmpeg and Skia binaries, records their hashes, and gives them to the tool by path.
3. Skills come from a hashed snapshot at the pinned version and go into the project only. No skill installer runs, and the skill files are not edited.
4. Variables turn off telemetry, update checks and auto-installs, and move `HOME`, `TMPDIR` and every cache into the run's folders.
5. The network is loopback only in every run and every render. The "Your tool" part of an arm's prompt names the commands of that tool that cannot work under these rules and tells the agent not to run them.

Each tool is pinned at its newest release that is at least 7 days old on the setup date. `arms.md` lists, per arm, each departure with the official step it replaces, and each command named in the prompt with the skill line that suggests it. The report prints, per arm, the count of tool calls that met a denial and their summed duration.

Reason: the audits found unpinned downloads, global skill installs and default telemetry in the official paths. What the agent reads is still the official skill at the pinned version.

### A28. 2026-11-22. An arm whose default encoder is a hardware encoder (2.4, 2.5)

An arm whose default master uses a hardware encoder renders the matched setting with x264 through the tool's own documented switch. If it has no such switch it renders at its default and its row says so, as 2.4 states. Its G1d and H1 rows stay at its default and name the encoder. On the benchmark Mac this applies to GiveMotion: `--no-hardware` at the matched setting, and VideoToolbox in G1d and H1. A result of section 6 that reads a render time of such an arm at the matched setting carries the note "x264, not this arm's default encoder", with the arm's G1d median as a share of its G1 median. The note changes no outcome.

Reason: 2.4 and 2.5 allow a default with a note. This text records which of GiveMotion's rows are which, and shows the reader how far its matched time lies from its default.

### A29. 2026-11-23. B8 removed (6.5)

Condition B8 is removed. The browser ruling is reopened only if one arm with no browser meets B1 to B7 at the standing n=3 per arm. No second session and no n=6 runs are scheduled. Before any reversal the owner may ask for a repeat.

Reason: with every version pinned, a second session later in time guards only against model-serving and machine drift, which time-paired runs already control. n=6 doubles the note runs of the arms it reads for a check that n=3 with time pairing already approximates. The cost exceeded the decision value. Brief section 9, point 1, is closed by this amendment.

### A30. 2026-11-23. Which cells and pairs can get 3 more runs (2.1, A17)

The 3 more runs of 2.1 go only where a rule of section 6 reads the comparison. The trigger of 2.1 is read on these pairs and on no other:

| Cells | Pair | Read by |
|---|---|---|
| Block A | movas and Remotion | 6.4, first cuts |
| Each note of block C | movas and Remotion | 6.2, claim 9 |
| Block A, and each note of blocks C, D and E | movas and fframes, only when fframes meets B4 and B6 | 6.5, B1, B2 and B5 |
| F1 | movas and each other arm | 6.2, claim 9. 6.3, candidate 9. 6.5, B1 and B5 |

Block J gets no extra runs. When a pair's trigger fires in a cell, the 3 more runs go to the two arms of that pair and to no other arm. The triggers are read once, after the first pass is scored and after B4 and B6 are known. An arm gets 3 more runs in a cell at most once, and they serve every pair of that arm that fired there. The trigger keeps its two conditions and its two metrics, peak and wall. Its second condition reads the thresholds of the rules in the pair's row.

A comparison of two arms reads the same replicates on both: 1 to 6 in a cell where that pair got the 3 more runs, and 1 to 3 in every other cell. A value of one arm alone, and a count or a median that a rule takes over more than two arms, reads replicates 1 to 3 on every arm. A17 holds per arm: an arm that gets 3 more F1 runs and no more N1 runs gets 3 N1 carriers. The runs of this amendment are the only runs past n=3. A29 adds none.

Reason: the old trigger gave 3 more runs to every arm of a cell when movas and any one arm met it, in block J too. Its ceiling was about as large as the whole first pass. No rule of section 6 reads a block J cost. The cost rules read movas against Remotion (claim 9 and the first-cut row of 6.4), movas against fframes (B1, B2 and B5), and every arm on F1 (candidate 9). B1, B2 and B5 matter only when fframes also meets B4 and B6. A run for any other pair changes no outcome.

### A31. 2026-11-23. N7 runs at Sonnet low only (1.3, 1.6, 4.2, 4.5, 5.2, 6.3)

The second setting of N7, Opus at high effort, is dropped. Block E is N7 and N8 at Sonnet low, at n=3 per note per arm. The count of 1.6 is 9 cells per arm: N1 to N8 and F1. The second-setting row of 1.3, the 1.6 pin for "one cell at Opus high" and the cap row "E creative, Opus high" of 5.2 are unused. Candidate 6 counts misread verdicts over 24 runs per arm, and its thresholds stand. Session 3 counts 6 runs per arm. At five arms it holds at most 36 clips and takes at most 25 minutes, and the four sessions total at most 57 clips and 69 minutes. In rule 8 of 4.2 no Opus runs are left to mix.

Reason: no rule of section 6 reads the Opus cell. Candidate 7 reads N7 and N8 at Sonnet low, and 6.1 has no row for it. The cell cost 15 Opus runs and up to 15 more clips in session 3.

### A32. 2026-11-23. Block J runs twice, and a third time only on a split (1.3, 1.4 rule 2, 2.7)

Each task of block J gets 2 Sonnet low runs per arm. A third run is launched only on a split: exactly one of the two passed with only the tool and its documented features. A task scores 2 when both runs pass that way, or when 2 of the 3 do. Scores 1 and 0, the hand build and the "cannot" of 5.1 stand as written. Rule 2 of 1.4 does not apply to block J. The agent cost of a task is the median and the range of the runs made, printed with their count for the arms that score 2. No difference is called on it.

Reason: score 2 is a majority of 3. When the first two runs agree, a third cannot change whether the task scores 2. At a fixed n=3 the third runs were 30 launches, and no rule of section 6 reads the cost medians that they fed.

### A33. 2026-11-23. Sandbox or bench account, decided at the smoke test (2.3, A24, A25, A27)

At the smoke test the gate of A25 measures its share on movas and on at least one other arm: one render's wall inside the sandbox as a share of its wall outside, per sandbox.

- If every measured share is 110% or under, the sandbox stays as A24, A25 and A27 describe it.
- If any measured share is over 110%, no arm runs in the Seatbelt sandbox. Every run and every render then runs under a separate macOS user account, which the owner creates for the benchmark. Items 1 to 4 of A27 stand: installs from pinned lockfiles with hashes, binaries and skill snapshots by hash, the variables that turn telemetry off, and `HOME` and `TMPDIR` inside the run's folders. The setup sandbox of item 1 stays, because setup is neither a run nor a render. Of item 5, only the list of commands that a prompt tells the agent not to run stands: the network stays open. The shares, the 125% gate and the "sandbox-sensitive" note of A25 no longer apply. In A24 a blocked attempt is then one that a permission rule or the account's file permissions denied. A write that landed outside the run's folders still fails the run. A file that a tool's own documented command writes outside them, and that the arm's gate showed, is listed per arm and fails no run.

The choice holds for every arm alike, and it is recorded with the measured shares before the first counted run. In both cases everything that the benchmark installs lives under the benchmark's folder or in a run's own `HOME`, and it is moved to the Trash at teardown.

Reason: owner ruling of 2026-11-23. A25 allowed a sandbox cost of up to 125% in every wall and render time. Over 110% on a measured arm, the account replaces the sandbox. The account keeps the tools out of the owner's files through file permissions. It does not block the network, and it does not hold a run's writes to that run's folders.

### A34. 2026-11-23. The mode of A33 is decided on three paired rounds (A33, A25)

For the decision of A33 only, each measured arm's share is the median of three time-paired rounds. A round is one preview render inside the sandbox and one outside, back to back, in alternating order (inside first in rounds 1 and 3, outside first in round 2), one render at a time under the render lock. Every round is recorded. The 110% bar of A33 applies to the median. A25's per-arm gate share of 125% is unchanged and may still use one pair.

Reason: owner ruling of 2026-11-23. Earlier movas work saw wall times drift by about 7% within one session, so one pair can put a true share near 110% on either side of the bar. Brief section 9, point 10, is closed by this amendment.

### A35. 2026-11-23. The load limit is 4.0 (2.2 rule on load, section 8 rule on the machine)

Where this rubric says a load average under 2.0, it reads under 4.0: the 1-minute load average stays under 4.0 for the minute before each agent run and each render. Mains power and the rule of no other agent or render on the machine are unchanged. Every run and render keeps its load trace and its load averages at the start and the end, and the report prints them.

Reason: owner ruling of 2026-11-23. The benchmark Mac (11 cores) idles at a load of 2.5 to 2.9 with nothing of the benchmark running, so a limit of 2.0 never opens. The load is recorded per run, and runs are time-paired, so a difference in load between paired runs shows in the data.

### A36. 2026-11-23. Remotion may be set up before its pin is 7 days old (A27)

Remotion is pinned at 4.0.545, the version its audit read, and may be set up from 2026-11-23, when that release is 5 days old. The 7-day rule of A27 stays for every other arm. `arms.md` records Remotion's setup date and the age of its pin, as for any arm.

Reason: owner ruling of 2026-11-23. Remotion is an established project with a steady release record, and the 7 days guard mostly against a new or thinly maintained package. Setting Remotion up now lets the GPU gates of movas and Remotion, and with them the run mode of A33, go ahead.

### A37. 2026-11-23. Foreign CPU replaces the load limit (2.2 rule on load, section 8 rule on the machine, A35)

The load-average limit of A35 is withdrawn. The machine rule reads instead:

- Before each agent run and each render, the driver waits until the CPU used by processes outside the benchmark stayed at or under 4 cores, averaged over the last 30 s. CPU used is the sum of the CPU-time deltas of every process, minus the processes of the benchmark itself.
- During each render, the driver samples the same quantity every 2 s. A render whose mean foreign CPU exceeds 4 cores is redone, and the void render stays in the log.
- Every render records its wall time and the user and system CPU time of its whole process tree. The report prints the CPU time beside each wall time. Wall time stays the measure of the claims.
- Mains power and the rule of no other agent or render on the machine are unchanged. Agent runs record the foreign-CPU trace and are not redone for it, because model output is most of their wall time.

Reason: owner ruling of 2026-11-23, after a calibration (`bench/log/calib-load-20261123.csv`). The 1-minute load average measures the wrong thing: during a render it reads 8 to 18 from the render's own threads, so it cannot tell foreign work from the benchmark's. On the full benchmark film at the movas pin, outside any sandbox, two renders per setting: 4 busy foreign threads added 4% to the master wall time (39.9 s to 41.4 s) and 3% to the preview (15.6 s to 16.2 s); 8 added 23% (48.9 s) and 10% (17.1 s). The master's user CPU time stayed within 210 to 217 s at every setting, and the preview's within 22 to 25 s. Two renders at the same setting differed by up to 11% in wall time (41.9 s and 37.9 s) with no foreign load, so 4 cores holds the foreign effect near that noise floor.

### A38. 2026-11-23. The bench's own Seatbelt profile replaces the CLI's sandbox and srt (A24, A25, A27, A33, harness 3.3, 3.5, 3.9, 3.10)

The sandbox mode stays, with a new engine. Every Bash command of a run and every scripted render runs inside a Seatbelt profile that the bench generates per folder from the same policy as before (harness 3.3): reads under the owner's home only in the run's folders, the assets, the arm's install, `tools/_bin` and the listed runtime roots; writes only in the run's `work/`, `home/` and `tmp/`, and in the user's Metal shader cache; outbound network to loopback only; no AppleEvents; no keychain or pasteboard service. The profile is `seatbelt.sb` in the run or render folder, read-only, outside the folders it lets a run write.

- In a run, the CLI's own sandbox is off. A `PreToolUse` hook rewrites each Bash command to `sandbox-exec -f <profile> /bin/bash -c '<command>'`, and a `PermissionRequest` hook approves a Bash command only in exactly that form for that profile. A hook that fails refuses the command. The file tools keep the `permissions` block of 3.3.
- A scripted render runs as `sandbox-exec -f <profile> <command>` in place of `srt`. The gate leg named `srt` measures this.
- The browser runs with its own sandbox off (`--no-sandbox`), through a three-line wrapper in the arm's install that the arm's environment names. The bench profile contains it.
- Item 14 of the smoke test reads as before: a flagged command is still rewritten, so the flag changes nothing.
- The share rule of A33 still decides at the smoke test. The separate account of A33 cannot be made on this Mac, so where A33 calls for the account mode the `open` mode takes its place: the account mode run under the owner's own user, with nothing blocking a shell command, writes checked only inside `$BENCH`, and the limit printed in the report.

Reason: owner ruling of 2026-11-23, after the first GPU gate of movas failed rule G-c. Under `srt` 0.0.83 and the CLI's sandbox, `chrome-headless-shell` stops at launch on `bootstrap_check_in org.chromium.Chromium.MachPortRendezvousServer.<pid>: Permission denied (1100)` (exit 134); neither has a rule for a Mach service registration (`bench/log/sandbox-chrome-20261123.txt`). A profile that allows by default and denies the rest lets the registration through, but macOS refuses any nested sandbox under a profile with a deny rule, so the browser's own sandbox must be off. Probes on 2026-11-23 (`bench/log/probe-seatbelt/results.md`): under the bench profile, `./movas render --preview --nocache` and `./movas look` ran on "ANGLE Metal Renderer: Apple M3 Pro"; through a headless Haiku session with both hooks, the render drew 90 of 90 frames, while a write in `bench/log`, a read of the owner's README, and `curl` to example.com were refused by the profile. Without the Metal shader cache the GPU recompiles its shaders on every render: a 90-frame preview took 3.4 s inside against 0.7 s outside, and 0.9 s once the cache folder was writable; the first gate under the profile (2026-11-23) measured a 368% share before that change. Not yet measured: the share with the change (the GPU gate measures it), and Remotion.

### A39. 2026-11-23. The GPU gate renders once, untimed, before its timed render (harness 3.5 step 2, A25, A34)

In every leg, `gate.sh` runs the preview render once and discards it, then runs the timed preview render. Both renders use the no-cache flag, so the timed render still draws every frame. The warm-up's log and exit code are kept beside the timed render's.

Reason: owner ruling of 2026-11-23, after the second movas gate under the bench profile (A38). Every rule but G-d passed. The session leg's median share was 138% and the scripted leg's 103%, on a 90-frame sample render of about 1 s. The slow rounds were those in which an inside leg ran first: 1.76 s and 1.34 s against about 1.0 s outside, while the round that ran outside first gave 106%. That points to a cold-start cost of a few tenths of a second that falls on the first render of a round; it is a hypothesis from three rounds, not a finding. A counted run renders the same project many times, so its renders start warm. This change was made after the result was seen. The failed gate row stays in `log/gate-gpu.json`, and the report lists it beside the row that decided the mode.

### A40. 2026-11-23. A full-length preview share decides the run mode (harness 3.10, item 22, A33, A34, A38, A39)

The run mode is decided on a full-length film, not on the gate's sample render. `gate_gpu.py film-share <arm> <project>` renders the arm's full-length film project as a no-cache preview, in three time-paired rounds in the order of A34. Each round has an outside leg and an inside leg. The inside leg runs the render under the bench profile of A38 through `sandbox-exec`. Both session commands and scripted commands run under that one profile, so one inside leg stands for both, and the row records the same share under both names. Each leg passes the machine gate of A37, renders once untimed as in A39, then runs the timed render. A timed render that A37 voids is kept and redone. The row has kind `film-share` and records the project folder and its tree hash. `smoke.py mode` reads, for each arm, the newest `film-share` row and applies the 110.0% bar of A33 to the median of its three round shares. Rows of kind `gate` and `mode` no longer decide the mode. Rule G-d of the GPU gate keeps its 125% limit.

Reason: owner ruling of 2026-11-23, after the A39 gate of movas. That gate passed every rule, but the median shares were 110.1% for the session leg and 111.6% for the scripted leg, just over the bar, on a 90-frame sample render of about 0.7 s outside. On that render, a fixed cost such as the about 13 ms launch of `sandbox-exec` and the time steps of the machine weigh several percent. A counted run renders a full film many times, and the share it sees is that of a full-length render. A probe on the benchmark film (3,151 frames, six interleaved preview renders per leg after a warm-up, outside the harness) gave medians of 15.05 s outside and 15.67 s inside, a share of 104%. That probe is evidence for the hypothesis, not the measurement this amendment requires. This change was made after the results were seen. The gate rows of kind `mode` stay in `log/gate-gpu.json`, and the report lists them beside the `film-share` rows that decided the mode.

Open point: Remotion has no full-length project before its runs. Its full-length project for this measurement is to be fixed at Remotion's setup, before its film-share row, and written here as a dated note. Until then the mode cannot be decided, and no counted run starts (A33).

Note of 2026-11-24 (owner ruling): Remotion's full-length project is a stand-in, `bench/projects/remotion-film/`, written by the analyst on a clone of `templates/remotion/empty/`. It is not the benchmark film. It matches its length and size (3,151 frames, 1080x1920, 30 fps) and mimics its render load: chat bubbles with shadows and rounded corners, a stat card with a counter, CSS motion, and in every second 15 s scene a WebGL2 wall of shaded tiles redrawn on each frame. It uses no network, no assets and no package beyond the template's, and it renders with the template's ANGLE setting. movas's project is the benchmark film itself. The two shares therefore come from different films, and each is read only against the 110.0% bar.
