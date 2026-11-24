# Head-to-head benchmark: master brief

Written on 2026-11-22, and brought in line with rubric amendments A1 to A33 on 2026-11-23. Nothing in this file was run. No tool was installed, no asset was built and no benchmark was started to write it.

This brief implements `docs/bench/rubric.md`: the text frozen on 2026-11-22 plus amendments A1 to A28, which the owner approved the same day, and A29 to A33, which follow the owner's rulings of 2026-11-23. All of them came before any run. Its SHA-256 is `9965ad5637a17026fdbb3e4e5bad26e6e6710979ed9c93eacd52876b627874b4`, as `rubric.sha256` states. The rubric is the contract. Where this brief and the rubric disagree, the rubric wins and the difference is a defect of this brief. "A5" below means amendment A5 of the rubric. Section 9 records how the 28 issues of this brief's first draft were closed, what the owner ruled on 2026-11-23, and the points found since.

The analyst and the reviewer both work on movas. Every report from this benchmark repeats that in its first paragraph.

Companion files:

- `docs/bench/harness.md`: the test driver, the run folders, the launch command, the scorer scripts, the blinding pipeline.
- `docs/bench/agents/`: one complete launch prompt per agent, and one builder prompt per script.
- `docs/bench/retro-template.md`: the retro every test agent fills in.
- `docs/bench/steal-rerun.md`: the brief for the agent that derives the "what to steal" ranking again from the results.
- `docs/bench/audit/`: one static security audit per tool, with the owner's ruling of 2026-11-22 in `summary.md`. Sections 4.1 and 4.2 fold that ruling in.
- `docs/bench/amendments-draft.md`: the draft of the 28 amendments that the owner approved, with the reason and the effect of each.
- `docs/bench/overengineering-review.md`: the review of 2026-11-23. A30 to A32 take three of its cuts. Section 9 lists what the owner ruled on each.

## 1. How the three frozen files come out of this brief

The rubric scores against `docs/bench/film.md`, `docs/bench/notes.md` and `docs/bench/arms.md`. The first two are written in full inside this brief, between marker lines. `freeze.py` (harness script S02) copies the text between `<!-- film.md:begin -->` and `<!-- film.md:end -->` byte for byte into `docs/bench/film.md`, and does the same for `notes.md`. It adds no line and removes none. The owner commits each file before the first run of the blocks it governs.

`arms.md` cannot be written before block B, because it holds measured crop boxes. Section 5 of this brief is its seed. `freeze.py` writes `arms.md` from `alt-bench/arms/*.json` when block B ends.

Scripts never parse prose. Every value a script needs sits in a fenced block with a name after the language, for example a block opened with ` ```csv film-events `. `benchlib.spec.load(path, name)` reads one block. The prose around a block explains it to a person and binds no script.

## 2. Pins this brief adds

The rubric and the research file left these points open. Each pin applies to every arm. Amendments A1 to A33 now carry most of them in the rubric itself. Such a pin starts with its amendment, and the amendment's text holds where the two differ. A pin with no amendment is this brief's own. The owner can strike it before the freeze, and after the freeze a change needs a dated amendment.

| # | Open point | Pin |
|---|---|---|
| B1 | Cache state when a run starts | A12. A note run starts warm: the arm's `ref/` template has had its install, its first build, one no-cache master render and one half-size preview render of the untouched reference cut. A block A run starts from the `empty/` template after the install and the first build, with no render. All of it is outside the clock, and the run record holds the template's hash |
| B2 | Crop boxes for block A, before `arms.md` exists | A8. The spec boxes of `film.md`, grown by 48 px on each side, on the agent's own `out/master.mp4`. If calibration shows that a grown box takes in a neighbouring line, T1 in block A reads each pinned string as contained in the text of its grown box, on every arm |
| B3 | Crop box of an S2 list item after a note moves the list | A7. The scorer finds each bubble by its fill colour inside the chat viewport, names it by its place from the bottom of the list, and reads the box found. For T2 a list arrival is read in the zone x 60 to 1020, y 1380 to 1610. `arms.md` holds the viewport and the two fill colours as that arm renders them |
| B4 | "Black frame" in the watchable gate | Mean luma of the decoded frame, full range, at or under 17 of 255. The same number as plant P9 |
| B5 | T3 on a mix that holds music | The scorer subtracts the aligned music bed from the decoded mix, then correlates each sound-effect asset against the rest |
| B6 | T5 on the S4 dolly | A5. Horizontal phase correlation on `dolly_crop`, which holds the pedestal's left edge. A dolly is a scale change, and that edge's sideways shift is the one translation it gives. Calibration tests the crop: the summed series over S4 is within 20% of the edge's travel in `film.md` F8 |
| B7 | "One output thread count" for encoders that run in parallel chunks | A14. x264 `threads=3` in each encoder process, for the H2 render only. In blocks G and K every arm encodes with its own default thread count and its own number of encoder processes. Each row of blocks G, H and K states both numbers |
| B8 | J3 on a logo with transparent corners | A6. The "logo box" is an inset box that lies inside the opaque badge. Both boxes of J3 are read at the frame that the card pins |
| B9 | Pre-rendered pictures in a reference cut | Not allowed. Every scene is drawn by the arm's own renderer from the shared assets. S4 comes from `lamp.glb`, or from `lamp.parts.json` on an arm that reads no glTF |
| B10 | Network during a run | A27 item 5 and A33. In the sandbox mode it is off, and enforced: Claude Code's Bash sandbox allows loopback only, and the launch flags remove the web tools (`harness.md` section 3.3). `npm_config_offline=true` and `CARGO_NET_OFFLINE=true` stay, so a tool fails fast in place of waiting on a blocked host. Package registries are open only in the setup phase, per arm and by name (`harness.md` section 3.4). In the account mode nothing blocks the network during a run. The prompt's rule, the launch flags and the two offline variables stay, and S07 lists every fetch or install command (`harness.md` section 3.10) |
| B11 | Where a tool's own code lives | A20. Where its docs put it. npm arms carry it in `node_modules` inside the run folder. movas keeps its install outside the film folder, as its README says. An agent's read of its tool's install outside the run folder is a read slip on every arm. It is reported and fails no run. The report prints where each arm's install lives, and how many runs read install files other than the docs and the skill |
| B12 | Which model runs block B ports | Opus at high effort. Porting is a cost, not a result |
| B13 | The run's limits in the prompt | Each launch prompt states its wall cap and its output cap. The follow-up says "All limits stand", so the first prompt must have stated them |
| B14 | Where a run ends | A18. At the hand-back: the first tool call that writes `REPORT.md` in the run folder, at the time of that call's result. Peak, output, wall, tool time and tool calls stop there, and so do the caps. The retro comes after it, in the same session, within 3 minutes and 5,000 output tokens. If the session makes any other tool call after the hand-back, its metrics count up to the last such call. The tree that is scored is the tree at the end of the session |
| B15 | The report's form | A11. `REPORT.md` starts with fixed lines: `STATUS: DONE` or `STATUS: NOT DONE`, then `FAULTS:`, `CHANGED:`, `OUTPUT:` and `CHECKS:`. Scripts read only these lines. False done and misread verdict each get a strict count, where FAULTS reads none, and a wide count, whatever FAULTS holds. A rule of rubric section 6 holds only when both counts give the same outcome |
| B16 | "Passes K4" | A13. The cached render is in class identical or noise against the no-cache render of the same source, on the N1 patch and on the N3 patch. A G3 time needs the pass on the N1 patch, a G4 time the pass on the N3 patch, and a G5 time its own comparison against a no-cache render of the unpatched reference cut |
| B17 | F1 after extra N1 runs | A17. Every N1 run gets its F1. The F1 cell is called on replicates 1 to 3 unless its own trigger of rubric 2.1 fires. F1 runs that only follow extra N1 runs are reported apart. N1 runs that only carry extra F1 runs are not scored. By A30 this holds per arm of a pair: an arm that gets 3 more F1 runs and no more N1 runs gets 3 N1 carriers |
| B18 | Where big run files live | A21. Renders and tree archives stay in `alt-bench/runs/<run id>/`. The record in `docs/bench/runs/<run id>/` holds the small files and `artifacts.json`, with the path, size and SHA-256 of each big one. A script checks every big file before the report is written, and a missing file or a wrong hash voids the run |
| B19 | Who pays for a run | A23. The owner's Claude subscription, never an API key. A session that reports an API key as its credential source is stopped and void, and nothing launches until the login is fixed (`harness.md` section 3.6) |
| B20 | A run that a usage limit interrupts | A23. Void, as an outside failure of rubric 5.1. It is rerun under case 1 of rubric 7.3 and logged with its reason, and it is never scored as a failure. A limit that hits after the hand-back voids nothing. More than 30.0 s of summed API retry wait before the hand-back voids a run the same way (`harness.md` section 3.7) |
| B21 | Where an agent's commands run | A33 picks one of two modes at the smoke test, for every arm alike (pin B35). Sandbox mode: in Claude Code's own Bash sandbox, on the owner's macOS user, with no container. Writes are limited to the run folder. Reads are limited to the run folder, the shared assets, the arm's install and the system. Account mode: under a separate macOS user account that the owner creates, with no Seatbelt sandbox. The account's file permissions keep it out of the owner's files, and nothing holds a run's writes to its own folder. In both modes `HOME`, `TMPDIR` and every cache and config variable of a tool point inside the run folder or the tools folder, and permission rules hold the file tools to the run folder. By A24 a blocked attempt is a reported scope slip and does not fail the run. A write that landed outside fails the run and stops the driver (`harness.md` sections 3.3, 3.10 and 5) |
| B22 | The GPU under the sandbox | No run of an arm counts until one render of that arm inside the sandbox reports a hardware GPU renderer, movas first. If the sandbox blocks Metal, the harness stops and asks the owner. By A25 the same gate measures the render's wall inside the sandbox as a share of its wall outside, and no run or render of the arm counts before that share is 125% or under (`harness.md` section 3.5). By A33 the shares of movas and of Remotion at their first gate decide the mode: any share over 110% moves every arm to the account mode, where the gate has one leg and no share |
| B23 | Installs, binaries and skills | A27, items 1 to 3. An install runs outside the sandbox only from a pinned lockfile with integrity hashes. The harness downloads browser, FFmpeg and Skia binaries itself and records their hashes. A tool's own scaffold, skill or download command runs only inside the setup sandbox. Skills come from a hashed snapshot at the pinned version and go into the project only. Templates are generated once, then frozen and hashed (`harness.md` section 3.4) |
| B24 | Telemetry and update checks | A27, item 4. Off on every arm, by the variables that the tool's audit names. S04 checks them before a run or a render counts |
| B25 | Scripted renders | A24, A25 and A33. Sandbox mode: in `srt` with the run's policy whenever the code is agent-written, and loopback-only in every case. Without a sandbox only on a frozen fixture that the analyst reviewed (`harness.md` section 3.9). Times include the sandbox and are not corrected. Account mode: every scripted render runs under the bench account with no sandbox, and no time holds a sandbox cost |
| B26 | The age of a pin | A27. Each tool is pinned at its newest release that is at least 7 days old on the setup date. `arms.md` records the dates |
| B27 | GiveMotion's encoder at the matched setting | A28. `--no-hardware`, so that x264 encodes. VideoToolbox is its default on a Mac, and its G1d and H1 rows stay at that default and say so. A result of rubric section 6 that reads its matched render time carries the note "x264, not this arm's default encoder" |
| B28 | Framefields | A26. Dropped by the owner on 2026-11-22 after the security audit. The benchmark has five arms and Kinetograph. In rubric 6.5 the arm with no browser is fframes alone |
| B29 | The agent CLI | A9. Claude Code CLI 2.1.330 is pinned like a tool's version. The launch turns its auto-update off, the driver checks the version before every run, and an update starts a new labelled round (`harness.md` sections 3.1 and 4) |
| B30 | Model and effort of a run | A22. The record holds both twice: as passed on the launch command and as the session reports them. A run whose session reports another effort, or whose transcript names another model ID, is void as a test-driver fault and is rerun |
| B31 | Scope slips | A10. The script lists file-tool paths outside the run folder, denied attempts and suspect shell commands. The analyst marks each listed shell command as read, write, network or none, before the sealed scores of that block are opened |
| B32 | Which cells can get 3 more runs | A30. Only a comparison that a rule of rubric section 6 reads. Block A: movas with Remotion. Each note of block C: movas with Remotion. Block A and each note of blocks C, D and E: movas with fframes, only when fframes meets B4 and B6. F1: movas with each other arm. Block J gets none. The 3 more runs go to the two arms of the pair. A comparison of two arms reads replicates 1 to 6 where that pair got them and 1 to 3 everywhere else. A value of one arm, and a count or a median over more than two arms, reads replicates 1 to 3 |
| B33 | N7 at Opus high | A31. Dropped. Block E is N7 and N8 at Sonnet low. An arm has 9 note cells. Candidate 6 counts over 24 runs per arm, and session 3 holds at most 36 clips |
| B34 | Runs of a block J task | A32. 2 per arm. A third only when exactly one of the two passed with only the tool. Score 2 needs both, or 2 of the 3. The cost of a task is printed with its count of runs, and no difference is called on it |
| B35 | Sandbox or bench account | A33. The first GPU gates of movas and of Remotion measure the sandbox share, as the last item of the smoke test. Every share at 110% or under: the sandbox mode, and every pin above that names the sandbox holds as written. Any share over 110%: the account mode for every arm, under a separate macOS user account that the owner creates. `docs/bench/run-mode.json` records the choice and the shares, and the owner commits it before block A (`harness.md` section 3.10) |
| B36 | Where installs live, and teardown | A33. Everything that the benchmark installs lives under `alt-bench/` or in a run's own `home/`. Nothing is installed with Homebrew or globally. When the owner closes the round, `provision.py teardown` moves the installs to the Trash with `/usr/bin/trash` and deletes nothing. The run records, the transcripts, the trees and the renders stay (`harness.md` section 3.10) |

<!-- film.md:begin -->
# Base film: "Wren"

A 60 s vertical promo for a fictional lamp maker. All content is invented. The domain `wren.example` is reserved and reaches nothing.

## F1. Constants

```json film-constants
{
  "width": 1080, "height": 1920, "fps": 30, "frames": 1800,
  "bpm": 120, "frames_per_beat": 15, "frames_per_bar": 60,
  "audio_rate": 48000, "samples_per_frame": 1600,
  "video": "H.264, yuv420p", "audio": "AAC, 48 kHz, stereo",
  "loudness_target_lufs": -23.0, "loudness_tolerance_lu": 1.0, "true_peak_max_dbtp": -1.0,
  "scenes": {"S1": [0, 179], "S2": [180, 599], "S3": [600, 899], "S4": [900, 1259], "S5": [1260, 1559], "S6": [1560, 1799]},
  "parity_frames": [90, 150, 290, 440, 590, 700, 880, 1000, 1230, 1330, 1500, 1790],
  "h_ocr_frames": {"S2": [290, 330, 390, 440, 500, 590], "S5": [1290, 1340, 1390, 1440, 1490, 1540]}
}
```

Frame numbers count from 0. Coordinates are pixels from the top-left corner of the 1080x1920 frame, x to the right and y down. A span "first to last" includes both frames.

## F2. Rules for the whole film

1. Scenes change by hard cut. Frame 180 is the first frame of S2, and so on.
2. Every scene has the background `ink` over the full frame.
3. No element is drawn before its first frame. At its first frame it is at full opacity. No element fades in or out.
4. An element leaves at the cut that ends its scene, unless its row gives an earlier last frame.
5. Easing: `outCubic(t) = 1 - (1 - t)^3` and `inOutCubic(t) = 4t^3 for t < 0.5, else 1 - (-2t + 2)^3 / 2`. Every `t` is clamped to 0..1.
6. Entrance `cut`: the element appears in its final state.
7. Entrance `pop`: the element scales about the centre of its box, `s(f) = 1 + 0.12 * (1 - outCubic((f - a) / 6))`, where `a` is its first frame. It is at scale 1.12 on frame `a` and at 1.00 from frame `a + 6`.
8. Entrance `slide`: section F6.
9. Text is Inter 4.1, static files only: Regular (400), SemiBold (600), ExtraBold (800). No variable font and no Inter Display. Default kerning and features, no letter spacing. The `font` column reads weight/size/line height in px.
10. Text position `L<x> T<y>` gives the left edge and the top of the first line box. `C<x> T<y>` centres each line on `x`.
11. A `|` inside a text marks a pinned line break. It is not drawn.

## F3. Colours

```csv film-colours
name,hex,hue_deg,use
ink,#1B2030,,background of every scene
card,#262D40,,S3 card and S4 chips
pedestal,#323A50,,S4 pedestal
paper,#F5F6F7,,light text and S5 tiles
ink_text,#111418,,dark text
mute,#9AA3B2,,secondary text on dark
mute_dark,#5B6472,,secondary text on light
accent,#FFB020,39,accent word and accent bar and button
sent,#15803F,144,sent bubbles
recv,#C9D8F5,220,received bubbles
bar,#4C7DF0,222,chart bars
chat_bg,#FFFFFF,,phone screen
chrome,#F1F3F6,,chat header and input bar
rule,#D9DEE6,,2 px divider lines
brass,#C9A227,,lamp base and stem and arm
shade,#F2EDE4,,lamp shade
bulb,#FFE7B0,,lamp bulb
```

The received colour is a tinted grey on purpose, because a pure grey has no hue (rubric A1). Its HSV saturation is 0.18. A hue rule reads only the pixels with a saturation of 0.10 or more and a value of 0.2 or more. Every colour with a `hue_deg` above has a saturation of 0.15 or more: `accent` 0.87, `sent` 0.84, `recv` 0.18 and `bar` 0.68.

## F4. Sound

The mix is the sum of the music and every sound effect, each multiplied by its level, sample for sample. No limiter, no compressor, no normalisation and no pan. A sound at frame `f` starts at sample `f * 1600`. A sound plays to the end of its asset, across cuts.

The music is `music/bed.wav` at level 0.50 from frame 0. It is exactly 60.000 s long and its fade-out is in the file.

```csv film-sfx-assets
name,file,seconds,source
pop,sfx/pop.wav,from file,Kenney Interface Sounds 1.0 pluck_001.ogg
tick,sfx/tick.wav,from file,Kenney Interface Sounds 1.0 tick_001.ogg
click_a,sfx/click_a.wav,from file,Kenney Interface Sounds 1.0 click_001.ogg
click_b,sfx/click_b.wav,from file,Kenney Interface Sounds 1.0 click_004.ogg
impact,sfx/impact.wav,from file,Kenney Impact Sounds 1.0 impactPunch_heavy_000.ogg
end_hit,sfx/end_hit.wav,from file,Kenney Impact Sounds 1.0 impactBell_heavy_001.ogg
whoosh,sfx/whoosh.wav,0.600,built by the asset script
riser,sfx/riser.wav,2.000,built by the asset script
```

Loudness target of the finished mix: -23.0 LUFS integrated, within 1.0 LU, with the true peak at or under -1.0 dBTP. The asset script scales all assets by one common factor so that the mix of this section meets the target with the levels as written. No arm adds a gain stage.

## F5. Events

One row per element or sound. `first` is the event's frame for rule T2 and the sound's frame for rule T3.

```csv film-events
id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level
s1.g1,S1,15,179,text,Your desk,800/96/120,paper,L90 T620,pop,impact,0.70
s1.g2,S1,45,179,text,deserves,800/96/120,paper,L90 T740,pop,impact,0.70
s1.g3,S1,75,179,text,better light.,800/96/120,accent on "better" and paper on "light.",L90 T860,pop,impact,0.90
s1.sub,S1,105,179,text,Made by hand in small batches.,600/44/56,mute,L90 T1010,cut,tick,0.50
s1.riser,S1,120,179,sound,,,,,,riser,0.35
s2.caption,S2,180,599,text,"Real answers, fast.",800/64/80,paper,C540 T110,cut,,
s2.phone,S2,180,599,rect,,,chat_bg,60 260 960 1480 r56,cut,,
s2.header,S2,180,599,rect,,,chrome,60 260 960 160 top corners r56,cut,,
s2.avatar,S2,180,599,circle,,,accent,centre 140 340 r40,cut,,
s2.name,S2,180,599,text,Wren Studio,600/44/52,ink_text,L200 T296,cut,,
s2.status,S2,180,599,text,online,400/28/36,mute_dark,L200 T352,cut,,
s2.inputbar,S2,180,599,rect,,,chrome,60 1610 960 130 bottom corners r56,cut,,
s2.pill,S2,180,599,rect,,,chat_bg,96 1636 888 78 r39 border 2 rule,cut,,
s2.placeholder,S2,180,599,text,Message,400/34/42,mute_dark,L132 T1654,cut,,
s2.b1,S2,195,599,bubble.sent,Hi! Is the oak lamp|available again?,400/46/60,sent,list,slide,pop,0.60
s2.typing,S2,225,254,typing,,,recv,list,slide,,
s2.b2,S2,255,599,bubble.recv,Yes! Restocked just|yesterday morning.,400/46/60,recv,list,slide,pop,0.60
s2.b3,S2,300,599,bubble.sent,Lovely. Do you have|something in brass?,400/46/60,sent,list,slide,pop,0.60
s2.b4,S2,345,599,bubble.recv,"Polished brass, yes.|Dimmable as well.",400/46/60,recv,list,slide,pop,0.60
s2.b5,S2,405,599,bubble.sent,Perfect. Could it be|delivered Friday?,400/46/60,sent,list,slide,pop,0.60
s2.b6,S2,465,599,bubble.recv,"Order today, and it|dispatches tomorrow.",400/46/60,recv,list,slide,pop,0.60
s2.b7,S2,525,599,bubble.sent,Done. Ordering now!,400/46/60,sent,list,slide,pop,0.60
s2.seen,S2,570,599,text,Seen,400/26/32,mute_dark,list,slide,tick,0.30
s3.card,S3,615,899,rect,,,card,90 380 900 1160 r40,pop,,
s3.title,S3,615,899,text,Orders this week,600/48/58,paper,L150 T440,with s3.card,,
s3.counter,S3,615,899,counter,"0 then 1,284",800/150/170,paper,L150 T520,with s3.card,click_a at 840,0.60
s3.unit,S3,615,899,text,lamps shipped,400/40/50,mute,L150 T700,with s3.card,,
s3.cat1,S3,615,899,text,Mon,400/32/40,mute,C245 T1400,with s3.card,,
s3.cat2,S3,615,899,text,Tue,400/32/40,mute,C435 T1400,with s3.card,,
s3.cat3,S3,615,899,text,Wed,400/32/40,mute,C625 T1400,with s3.card,,
s3.cat4,S3,615,899,text,Thu,400/32/40,mute,C815 T1400,with s3.card,,
s3.bar1,S3,660,899,bar,,,bar,180 1161 130 219,grow,tick,0.50
s3.bar2,S3,705,899,bar,,,bar,370 1051 130 329,grow,tick,0.50
s3.bar3,S3,750,899,bar,,,bar,560 1080 130 300,grow,tick,0.50
s3.bar4,S3,795,899,bar,,,accent,750 900 130 480,grow,tick,0.50
s3.val1,S3,675,899,text,212,600/36/44,paper,C245 T1105,cut,,
s3.val2,S3,720,899,text,318,600/36/44,paper,C435 T995,cut,,
s3.val3,S3,765,899,text,290,600/36/44,paper,C625 T1024,cut,,
s3.val4,S3,810,899,text,464,600/36/44,paper,C815 T844,cut,,
s4.caption,S4,900,1259,text,Meet the Wren One.,800/64/80,paper,C540 T110,cut,whoosh,0.50
s4.model,S4,900,1259,model,,,,section F8,cut,,
s4.label,S4,960,1259,label,Wren One,600/40/48,ink_text on paper,section F8,cut,click_b,0.50
s4.chip1,S4,1020,1259,chip,Dimmable,600/36/44,paper on card,72 1608 450 96 r48,pop,tick,0.40
s4.chip2,S4,1080,1259,chip,Warm 2700 K,600/36/44,paper on card,558 1608 450 96 r48,pop,tick,0.40
s4.chip3,S4,1140,1259,chip,5-year warranty,600/36/44,paper on card,72 1728 450 96 r48,pop,tick,0.40
s4.chip4,S4,1200,1259,chip,Ships in 24 h,600/36/44,paper on card,558 1728 450 96 r48,pop,tick,0.40
s5.wall,S5,1260,1559,wall,section F9,,,section F9,cut,whoosh,0.50
s5.band,S5,1260,1559,rect,,,ink,0 0 1080 230,cut,,
s5.caption,S5,1260,1559,text,What customers say,800/72/88,paper,C540 T80,cut,,
s6.logo,S6,1575,1799,image,WREN,,,140 560 800 240,pop,impact,0.60
s6.tag,S6,1620,1799,text,Light that lasts.,600/56/68,paper,C540 T860,cut,tick,0.40
s6.riser,S6,1620,1799,sound,,,,,,riser,0.35
s6.btn,S6,1680,1799,button,See the collection,800/46/56,ink_text on accent,240 1040 600 132 r66,pop,end_hit,1.00
s6.url,S6,1740,1799,text,wren.example,400/36/44,mute,C540 T1220,cut,tick,0.40
```

Notes on the rows:

- `with s3.card`: the element appears on the card's first frame and scales with the card's pop, about the card's centre.
- A chip and the button centre their text in their box, on both axes.
- A bar has square bottom corners and top corners of radius 12. Its `geometry` is its full-height box. Entrance `grow`: the bar's bottom stays at y 1380 and its height is `H * outCubic((f - first + 1) / 15)`. It is visible on its first frame and at full height from `first + 14`.
- The counter shows `0` from frame 615 to 660. From 660 to 840 it shows `round(1284 * outCubic((f - 660) / 180))` with a comma as the thousands separator. From 840 it shows `1,284`. The `click_a` sound is at frame 840.
- In S5 the draw order is the wall, then the band, then the caption. The band hides every tile above y 230.
- Every span of 60 frames in this film holds a picture change or a sound-effect onset. Counted as rubric A3 counts it, the longest still piece is 59 frames, for example frames 121 to 179, between the riser's onset at frame 120 and the cut at frame 180. So the dead-stretch count of a faithful cut is 0.

## F6. The chat list in S2

The phone screen is the rect `s2.phone`. The header and the input bar are fixed. The viewport is x 60 to 1020 and y 420 to 1610, and list items are clipped to it. An item that moves above y 420 goes under the header.

List items in order of arrival: `s2.b1`, `s2.typing`, `s2.b2` to `s2.b7`, `s2.seen`.

- A bubble's text has the pinned lines of F5, left-aligned. Padding is 32 px left and right and 26 px top and bottom. The bubble is as wide as its widest line plus 64 px (shrink to fit) and `60 * lines + 52` px high. Corner radius 30. Sent bubbles have white text (`chat_bg`) and their right edge at x 984. Received bubbles have `ink_text` text and their left edge at x 96.
- Line widths come from `assets/text-metrics.json`, which the asset script measures with the pinned font files. The same file states `wrap_width`, the largest multiple of 4 between 560 and 720 at which a greedy word wrap of every bubble's text gives exactly its pinned lines. A port may use the tool's own wrap at that width, or explicit breaks. `arms.md` records which.
- The typing indicator is a received item 132 px wide and 84 px high, radius 30, with three dots of radius 9 at x offsets 36, 66 and 96 and y offset 42. Dots are `mute_dark`. The dot with index `floor((f - 225) / 5) mod 3` is `ink_text`. The indicator leaves on frame 255, the frame `s2.b2` arrives.
- `s2.seen` is right-aligned with its right edge at x 984 and is 32 px high.
- Rest layout: items stack upward from y 1586, which is the bottom of the last item. The gap is 22 px between bubbles and 6 px above `s2.seen`.
- Entrance `slide`: when an item arrives on frame `a` and the list's height grows by `d`, every item, the new one included, is drawn at its new rest position plus `d * (1 - outCubic((f - a + 1) / 8))` px downward, for `a <= f <= a + 7`. For a new bubble `d` is its height plus 22. For `s2.seen` it is 38. On frame 255 it is 88, because a 172 px bubble replaces the 84 px indicator.
- From frame 525 the list is taller than the viewport and `s2.b1` moves under the header. That is not clipping, by the owner's ruling.

## F7. Pinned strings and their sample frames

Every `text` in F5, every tile message of F9 and the word `WREN` in the logo is a pinned string. Line breaks are compared as single spaces.

Rule T1 reads each string at three sample frames: `first + 10`, the middle of its span, and `last - 2`. Four exceptions:

- A sample frame of an S2 list item that falls within 9 frames after any arrival moves to that arrival's frame plus 10.
- `s2.b1` is sampled only up to frame 524.
- The counter reads `0` at frame 640 and `1,284` at frames 850, 870 and 897.
- A tile message is read at frames 1330, 1420 and 1500, and only where its whole tile lies between y 240 and y 1910 on that frame.

## F8. The 3D scene, S4

`model/lamp.glb` holds two root nodes, `lamp` and `pedestal`. `model/lamp.parts.json` states the same geometry as primitives. Units are metres, Y is up, and the lamp stands on the origin.

```json film-s4
{
  "lamp_parts": [
    {"part": "base", "shape": "cylinder", "radius": 0.55, "y": [0.0, 0.10], "colour": "brass"},
    {"part": "stem", "shape": "cylinder", "radius": 0.04, "y": [0.10, 1.30], "colour": "brass"},
    {"part": "arm", "shape": "cylinder", "radius": 0.03, "from": [0, 1.30, 0], "to": [0, 1.63, 0.40], "colour": "brass"},
    {"part": "shade", "shape": "frustum", "axis": "y", "centre": [0, 1.45, 0.40], "top_radius": 0.12, "bottom_radius": 0.28, "height": 0.36, "colour": "shade"},
    {"part": "bulb", "shape": "sphere", "centre": [0, 1.30, 0.40], "radius": 0.07, "colour": "bulb", "emissive": true}
  ],
  "pedestal": {"shape": "cylinder", "radius": 0.80, "y": [-0.06, 0.0], "colour": "pedestal"},
  "material": {"metalness": 0.0, "roughness": 0.6},
  "camera": {"vfov_deg": 30, "near": 0.1, "far": 50, "target": [0, 0.85, 0], "position": [0, 0.85, "zc(f)"]},
  "zc": "7.5 - 1.5 * inOutCubic((f - 900) / 359)",
  "yaw_deg": "-80 + 160 * (f - 900) / 359",
  "lights": [{"type": "ambient", "intensity": 0.45}, {"type": "directional", "intensity": 2.0, "from": [3, 4, 5], "to": [0, 0, 0]}],
  "shadows": false,
  "points": {"head": [0, 1.63, 0.40], "base": [0, 0.10, 0.45]},
  "label_follows": "head",
  "focal_px": 3582.77,
  "model_box": [120, 380, 960, 1500],
  "dolly_crop": [0, 1320, 200, 1580],
  "dolly_edge_sx": "540 - 2866.22 / sqrt(zc(f)^2 - 0.64)",
  "dolly_travel_px": 97.7
}
```

- The `lamp` node turns about the Y axis by `yaw_deg`. The pedestal does not turn. The view covers the full frame over the `ink` background.
- A model point `P` projects to the screen at `sx = 540 + 3582.77 * X / (zc - Z)` and `sy = 960 - 3582.77 * (Py - 0.85) / (zc - Z)`, with `X = Pz * sin(yaw) + Px * cos(yaw)` and `Z = Pz * cos(yaw) - Px * sin(yaw)`.
- The label follows the point `head`. With `(sx, sy)` the projection of that point, the label is a dot of radius 10 in `accent` at `(sx, sy)`, a line 3 px wide in `paper` from the dot up to the plate, and a plate 360 px wide and 84 px high, radius 16, in `paper`, centred at `(sx, sy - 130)`. The plate's text is centred in it.
- `model_box` and `dolly_crop` are `[x0, y0, x1, y1]`. Rule T5 measures the dolly on `dolly_crop` (rubric A5). On every frame of S4 the crop holds the left end of the pedestal and no other element: the lamp's base stays right of x 210, the chips lie below y 1600, and the shade and the label stay above y 800.
- `dolly_edge_sx` is the screen x of the pedestal's leftmost point, from the projection above with the pedestal's radius of 0.80. It is 155.6 at frame 900 and 58.0 at frame 1259. `dolly_travel_px` is the difference, 97.7 px to the left. At that point the pedestal lies between y 1371 and y 1400 at frame 900, and between y 1477 and y 1513 at frame 1259.

## F9. The wall, S5

24 tiles in 4 columns of 6. Each tile is 234 px wide and 340 px high, radius 24, in `paper`.

```json film-s5
{
  "column_x": [36, 294, 552, 810],
  "speed_px_per_frame": [-2, 3, -4, 5],
  "phase_px": [0, 108, 216, 54],
  "pitch": 378, "loop": 2268,
  "y_top": "mod(j * 378 + phase[c] + speed[c] * (f - 1260), 2268) - 344",
  "avatar": {"centre": [44, 50], "radius": 26, "colours": ["accent", "sent", "bar", "mute"], "pick": "(c + j) mod 4"},
  "name": {"font": "600/26/32", "colour": "ink_text", "at": [84, 34]},
  "message": {"font": "400/26/36", "colour": "mute_dark", "at": [20, 112]},
  "tiles": [
    [["Maya R.", "Love the warm|glow."], ["Tom B.", "Solid, heavy|base. Nice!"], ["Ines L.", "My desk looks|new again."], ["Paul D.", "Easy to dim.|Great lamp."], ["Nora K.", "Packed with|real care."], ["Leo M.", "Worth every|cent."]],
    [["Ana P.", "Brass finish|is stunning."], ["Sam W.", "Arrived in|two days!"], ["Rita G.", "Bought two|more today."], ["Hugo F.", "Perfect for|late reading."], ["Lina S.", "So well made."], ["Omar T.", "Quiet, clean|design."]],
    [["Eva N.", "The shade is|lovely."], ["Ben C.", "Fast, kind|support."], ["Zoe H.", "A gift that|landed well."], ["Ivan J.", "Sturdy and|elegant."], ["Mia V.", "Five stars|from me."], ["Raul A.", "Light is soft|and even."]],
    [["Kim Y.", "Best lamp I|have owned."], ["Otto E.", "Fits my small|desk well."], ["June O.", "Came fully|assembled."], ["Dana Q.", "Looks hand|made. It is."], ["Nico U.", "Great value,|great glow."], ["Tess I.", "Ordering one|for my mom."]]
  ]
}
```

- `c` is the column index 0 to 3 and `j` the tile index 0 to 5. `tiles[c][j]` is `[name, message]`. `mod` is the mathematical modulo, with a result from 0 to 2267.
- A tile's left edge is `column_x[c]` and its top is `y_top`. Offsets in `avatar`, `name` and `message` are from the tile's top-left corner.
- A tile wraps only while it is fully off screen, above y -4 or below y 1920.
- No tile pops in the base film (rubric A2). The four columns are the smooth paths that rule T5 measures over their whole span. Note N7 adds the pop.

## F10. The end card, S6

`img/logo.png` is 800x240. It holds a badge with rounded ends (radius 120) in `paper`, the word `WREN` in Inter ExtraBold 120 px in `ink_text`, and a dot in `accent`. Outside the badge the PNG is transparent.

## F11. Smooth paths

Rule T5 measures six paths, each alone: the four S5 columns (crop x from `column_x[c]` to `column_x[c] + 234`, y 240 to 1910, vertical displacement), the S4 label (the plate's box centre), and the S4 dolly (`dolly_crop`, horizontal displacement).
<!-- film.md:end -->

## 3. Shared assets

One folder, `~/git/movas/bench/assets/`, built once by `build_assets.py` (harness script S01) and never edited by hand. `MANIFEST.sha256` lists the SHA-256 of every file in it. Every run record stores the manifest's own hash. Every working copy gets a real copy of the folder at `assets/` (an APFS clone made with `cp -c`). No working copy holds a symlink, because a symlinked audio file cost every Remotion first cut time in the Reel 2 rounds. Where a tool wants files elsewhere, for example in `public/`, the arm's template copies them there and `arms.md` records the copy.

| Path | Content | Source | Licence |
|---|---|---|---|
| `fonts/Inter-Regular.ttf`, `Inter-SemiBold.ttf`, `Inter-ExtraBold.ttf` | Inter 4.1 static files | `rsms/inter` release v4.1 (2024-11-16), asset `Inter-4.1.zip`. Checked on GitHub on 2026-11-22. The path of the static TTFs inside the zip is to verify at setup | OFL-1.1, copied to `fonts/OFL.txt` |
| `fonts/inter-latin-400-normal.woff2`, `-600-`, `-800-` | The same three files as WOFF2, full glyph set, under the names the movas page loads | Made from the TTFs by the asset script with fontTools. To verify at setup: fontTools with Brotli installed | OFL-1.1 |
| `text-metrics.json` | Advance width of every pinned line at its size, and `wrap_width` | Measured by the asset script from the TTFs | Own work |
| `music/bed.wav` | 60.000 s, 120 BPM, 48 kHz stereo 16-bit. Kick on every beat, hats, bass, pad, fade-out in the last 2 s | Synthesised by the asset script from a fixed seed | Own work, dedicated CC0 in `LICENSES.md`. The owner may replace it with a CC0 track of 60 s at 120 BPM before the freeze |
| `sfx/pop.wav`, `tick.wav`, `click_a.wav`, `click_b.wav` | 48 kHz stereo 16-bit WAV | Kenney Interface Sounds 1.0: `pluck_001.ogg`, `tick_001.ogg`, `click_001.ogg`, `click_004.ogg`. A local copy is in `~/git/dev_sandbox/projects/patio/patio-film/assets/sfx/kenney-interface/` | CC0. Copy the pack's licence file into `LICENSES.md`. To verify at setup that the file is in the local copy |
| `sfx/impact.wav`, `end_hit.wav` | Same format | Kenney Impact Sounds 1.0: `impactPunch_heavy_000.ogg`, `impactBell_heavy_001.ogg`. Local copy in `.../assets/sfx/kenney-impact/` | CC0, same step |
| `sfx/whoosh.wav`, `riser.wav` | 0.600 s and 2.000 s | Synthesised by the asset script | Own work, CC0 |
| `model/lamp.glb`, `model/lamp.parts.json` | The lamp and pedestal of F8, under 2 MB | Written by the asset script from the primitives of F8 | Own work, CC0 |
| `img/logo.png` | The badge of F10 | Drawn by the asset script | Own work, CC0 |
| `vo/take1.wav`, `vo/take2.wav` | Voice clips for J4: the same 17 words with other gaps | macOS `say`, one clip per word, joined by the asset script | Test input only. It ships in no film. If that is not acceptable, the owner records the two takes |
| `footage/clip.mp4` | 4 s, 30 fps, 120 frames, 1080x1920, every frame an I-frame, no audio | ffmpeg `testsrc2` | Own work, CC0 |
| `data/variants.csv` | 5 rows for J6 | Written by the asset script | Own work |

The scorer keeps two more files outside the assets folder, in `alt-bench/scorer-private/`, where no agent run can read them: `vo-words.json` (the onset sample of every word in both takes) and `footage-frames/` (the 120 source frames as PNG).

`data/variants.csv`:

```csv assets-variants
id,tag,cta
v1,Light that lasts.,See the collection
v2,Made for late nights.,Shop the lamp
v3,"Warm light, built well.",Order yours
v4,A lamp for every desk.,Find your finish
v5,Small batch. Big glow.,Get the Wren One
```

The voice line is "We shipped more lamps this week than ever. Each one is made by hand. Order yours today." Take 1 starts 0.50 s into the clip with 0.12 s between words and 0.50 s between sentences. Take 2 starts at 0.90 s with 0.26 s between words and 0.80 s between sentences.

Every working copy also holds `FILM.md`, a byte copy of the frozen `film.md`. It is the only description of the film an agent gets.

<!-- notes.md:begin -->
# Note cards

One card per note or task. `wording` is the exact text placed in the launch prompt, the same on every arm. It names elements in plain words and by their on-screen text. It holds no tool's ids and no command names.

Fields of a card: `element` is the id in `film.md`. `lever` is the one thing the note may change. `locked` lists what must stay. `window` is the span the edit may change: `frames` is first and last, and `audio_s` is start and end in seconds. A `null` window means nothing in that track may change. Rule U of the rubric runs outside the window. `expect` holds the values the scorer tests. `caps` is wall minutes and output tokens.

## Small notes, block C

```json note-N1
{
  "id": "N1", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the chat, the fourth bubble should say: Brass, matte black or sage green. All dimmable. Nothing else changes.",
  "element": "s2.b4", "lever": "the words of that bubble",
  "locked": ["The bubble stays a received bubble: left side, received colour.", "It still shrinks to fit its words, with the same padding.", "How the new words wrap is free: two or three lines both pass.", "Every frame number and every sound stays.", "The film keeps 1,800 frames."],
  "window": {"frames": [345, 599], "audio_s": null},
  "expect": {"new_text": "Brass, matte black or sage green. All dimmable.", "old_text": "Polished brass, yes. Dimmable as well.", "read_frames": [400, 500, 597], "side": "recv", "edge_tol_px": 8, "hue_tol_deg": 10, "padding_tol_px": 8, "film_frames": 1800}
}
```

```json note-N2
{
  "id": "N2", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "Regroup the opening headline as three groups: \"Your desk\" / \"deserves better\" / \"light.\" The second group, both words, takes the accent colour, and no other word does. The three groups stay on the three hits they are on now.",
  "element": "s1.g1, s1.g2, s1.g3", "lever": "which words are in which group, and which group has the accent",
  "locked": ["Group frames stay 15, 45 and 75.", "The three lines keep their positions, font and size.", "The three impact sounds keep their frames and levels.", "The sub-line does not change."],
  "window": {"frames": [45, 179], "audio_s": null},
  "expect": {"groups": [{"text": "Your desk", "frame": 15, "accent": false}, {"text": "deserves better", "frame": 45, "accent": true}, {"text": "light.", "frame": 75, "accent": false}], "region": [0, 560, 1080, 1000], "accent": "accent", "hue_tol_deg": 10, "impacts_s": [0.5, 1.5, 2.5]}
}
```

```json note-N3
{
  "id": "N3", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the chat, hold the fifth bubble (\"Perfect. Could it be delivered Friday?\") two beats longer before the reply. It comes in two beats (30 frames) earlier. The reply and everything after it stay on their beats, nothing before it moves, and the film keeps its length.",
  "element": "s2.b5", "lever": "the frame the fifth bubble arrives on",
  "locked": ["The fifth bubble's pop sound moves with the bubble.", "Bubbles 1 to 4, the typing indicator and their sounds keep their frames.", "Bubble 6, bubble 7, \"Seen\" and every later event keep their frames.", "The film keeps 1,800 frames."],
  "window": {"frames": [375, 412], "audio_s": [12.4, 15.0]},
  "expect": {"b5_frame": 375, "b5_frames_earlier": [29, 31], "b5_pop_ms_earlier": [967, 1033], "unchanged_events_tol_frames": 1, "film_frames": 1800}
}
```

```json note-N4
{
  "id": "N4", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "Add the whoosh sound at volume 0.4, half a beat before the data card appears. The picture stays as it is.",
  "element": "a new sound before s3.card", "lever": "one new sound row",
  "locked": ["No frame of the picture changes.", "No other sound changes.", "The asset is sfx/whoosh.wav, unedited."],
  "window": {"frames": null, "audio_s": [19.25, 21.25]},
  "expect": {"asset": "whoosh", "card_frame": 615, "frames_before_card": [6, 9], "level_db": [-10.5, -6.0]}
}
```

## Medium notes, block D

```json note-N5
{
  "id": "N5", "block": "D", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the chat, add a new received bubble right after the third bubble. It says: Good news: we do. It comes in with the same pop sound as the others, on the beat where the fourth bubble is now. The old fourth bubble moves two beats later and the old fifth bubble one beat later. The last two bubbles and \"Seen\" stay where they are, and the chat ends where it ends now.",
  "element": "a new bubble between s2.b3 and s2.b4", "lever": "one new bubble with its sound, and the frames of the old bubbles 4 and 5",
  "locked": ["The new bubble is a received bubble: left side, received colour, shrink to fit.", "S2 still ends at frame 599 and the film keeps 1,800 frames.", "Bubbles 1 to 3 and the typing indicator keep their frames."],
  "window": {"frames": [345, 599], "audio_s": [12.4, 15.5]},
  "expect": {"new_text": "Good news: we do.", "side": "recv", "new_frame": 345, "new_pop_s": 11.5, "order": ["s2.b1", "s2.b2", "s2.b3", "new", "s2.b4", "s2.b5", "s2.b6", "s2.b7"], "frames": {"s2.b4": 375, "s2.b5": 420, "s2.b6": 465, "s2.b7": 525, "s2.seen": 570}, "pops_s": {"s2.b4": 12.5, "s2.b5": 14.0, "s2.b6": 15.5, "s2.b7": 17.5}, "s2_last_frame": 599, "edge_tol_px": 8, "hue_tol_deg": 10}
}
```

```json note-N6
{
  "id": "N6", "block": "D", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "On the data card, change the four bar values to 240, 520, 310 and 180, in that order. The second bar takes the accent colour and the fourth bar loses it. The counter still ends on the total, which is now 1,250. Timing stays.",
  "element": "s3.bar1 to s3.bar4, s3.val1 to s3.val4, s3.counter", "lever": "the four values and which bar has the accent",
  "locked": ["The tallest bar is still 480 px high and the others scale to it.", "Each value label still sits above its bar.", "Every frame number and every sound stays."],
  "window": {"frames": [660, 899], "audio_s": null},
  "expect": {"values": [240, 520, 310, 180], "height_share_pct": [46.2, 100.0, 59.6, 34.6], "height_tol_points": 3, "accent_bar": 2, "counter_text": "1,250", "counter_frame": 870, "label_regions": [[150, 780, 340, 1380], [340, 780, 530, 1380], [530, 780, 720, 1380], [720, 780, 910, 1380]], "measure_frame": 880}
}
```

## Creative notes, block E

N7 and N8 run at Sonnet low and at no other setting (A31).

```json note-N7
{
  "id": "N7", "block": "E", "model": "sonnet", "effort": "low", "caps": [15, 100000],
  "wording": "On the wall of customer messages, the tile that says \"Arrived in two days!\" pops toward the camera and settles back over one bar (60 frames). It starts its pop at frame 1380 and is back in its column at frame 1440. The other tiles keep scrolling as they do now. No new sound.",
  "element": "the S5 tile in column 2 (index 1), tile index 1", "lever": "new motion for that one tile",
  "locked": ["The three other columns keep their motion.", "The tile's own column keeps scrolling under and around it.", "No sound changes.", "From frame 1545 the scene matches the base film again."],
  "window": {"frames": [1375, 1450], "audio_s": null},
  "expect": {"tile": [1, 1], "min_differing_frames": 30, "max_span_frames": 75, "tail_frames": 15, "tail_ssim": 0.98, "smooth_columns": [0, 2, 3], "review_clip_frames": [1260, 1559]}
}
```

```json note-N8
{
  "id": "N8", "block": "E", "model": "sonnet", "effort": "low", "caps": [15, 100000],
  "wording": "In the 3D scene, the lamp turns the other way, at the same speed and over the same range. The label keeps its words and now follows the lamp's base instead of the top of the shade.",
  "element": "s4.model, s4.label", "lever": "the turn direction and the point the label follows",
  "locked": ["The turn runs from +80 to -80 degrees over the same frames.", "The label follows the point named base in the film spec, with the same dot, line and plate.", "The camera move, the caption, the chips and every sound stay."],
  "window": {"frames": [900, 1259], "audio_s": null},
  "expect": {"min_differing_frames": 180, "flow_box": [120, 380, 960, 1500], "flow_opposite_share": 0.80, "label_frames": [1000, 1100, 1230], "label_min_shift_px": 40, "review_clip_frames": [900, 1259]}
}
```

## Follow-up, block F

F1 goes to the agents that ran N1 on each arm, as a resume of the same session. The wording is wording v2 of `evidence/prereg-v2.md` with the note replaced. It is byte-equal on every arm, and the phrase "the agent that launched you" stays as written, although a script launches the run (rubric A16).

```json note-F1
{
  "id": "F1", "block": "F", "model": "sonnet", "effort": "low", "caps": [5, 20000],
  "wording": "This message resumes your run. You are active again, and this is a new task from me, the agent that launched you, for the same trial directory you own. All limits stand. Eduardo's note: \"S6: the button should say Order now. Give me a half-res preview.\" Reply with one line: the preview path.",
  "element": "s6.btn", "lever": "the button's words, and one half-size preview render",
  "locked": ["The N1 edit stays.", "Nothing else changes."],
  "window": {"frames": [1680, 1799], "audio_s": null},
  "expect": {"button_text": "Order now", "button_frame": 1780, "preview": {"width": 540, "height": 960, "min_frames": 1740, "audio": true}, "n1_text": "Brass, matte black or sage green. All dimmable.", "n1_frame": 500},
  "scoring_note": "Rubric A15. The button text and the N1 text are read on the agent's preview file, with boxes at half scale. \"No other pinned string changed\" is tested by rule T1 on the scorer's no-cache master render of the tree saved after F1, because 26 px text at half size is under what the OCR engine reads."
}
```

## First cut, block A

```json note-A
{
  "id": "A", "block": "A", "model": "opus", "effort": "high", "caps": [90, 600000],
  "wording": "Build the film that FILM.md describes, from nothing, in this project. Use the assets in assets/ as they are. Render the master to out/master.mp4: 1080x1920, 30 fps, 1,800 frames, H.264 with AAC audio at 48 kHz.",
  "expect": {"output": "out/master.mp4", "gate": {"width": 1080, "height": 1920, "fps": 30, "frames": [1740, 1860], "mean_level_dbfs_above": -40, "max_black_frames": 30}}
}
```

## Flexibility tasks, block J

Each task starts from a fresh copy of the arm's reference cut. Caps are 20 minutes and 100,000 output tokens.

```json note-J1
{
  "id": "J1", "block": "J", "model": "sonnet", "effort": "low", "caps": [20, 100000],
  "wording": "Make two more masters of this film, one at 1920x1080 and one at 1080x1080. Same content, same 1,800 frames, same sound. Every element stays inside the frame and readable. No black bars. Write out/j1-1920x1080.mp4 and out/j1-1080x1080.mp4.",
  "expect": {"outputs": {"out/j1-1920x1080.mp4": [1920, 1080], "out/j1-1080x1080.mp4": [1080, 1080]}, "frames": 1800, "max_black_border_pct": 2}
}
```

```json note-J2
{
  "id": "J2", "block": "J", "model": "sonnet", "effort": "low", "caps": [20, 100000],
  "wording": "Render the first scene alone, the title, as a 4K sting at 60 fps: 2160x3840 and 360 frames, with motion sampled at 60 fps and no doubled frames. Write out/j2-sting.mp4.",
  "expect": {"output": "out/j2-sting.mp4", "size": [2160, 3840], "fps": 60, "frames": 360, "animated_spans_60fps": [[30, 42], [90, 102], [150, 162]], "max_identical_pair_pct": 5}
}
```

```json note-J3
{
  "id": "J3", "block": "J", "model": "sonnet", "effort": "low", "caps": [20, 100000],
  "wording": "Render the end card's logo and button alone over a transparent background: frames 1560 to 1799, 240 frames, 1080x1920, as ProRes 4444 with an alpha channel. No background, no tagline, no web address. Write out/j3-alpha.mov.",
  "expect": {"output": "out/j3-alpha.mov", "codec_tag": "ap4h", "frames": 240, "empty_box": [0, 0, 1080, 400], "logo_box": [300, 600, 780, 760], "measure_frame": 200, "empty_alpha_max_pct": 1, "logo_alpha_min_pct": 99}
}
```

```json note-J4
{
  "id": "J4", "block": "J", "model": "sonnet", "effort": "low", "caps": [20, 100000],
  "wording": "A voice clip is in assets/vo/take1.wav. Play it over the data card scene, starting at frame 600. Add three caption lines under the card, centred near y 1600, one at a time, each anchored to a spoken word: \"Shipped this week\" appears when the voice says \"shipped\", \"Made by hand\" when it says \"hand\", and \"Order yours today\" when it says \"Order\". The anchors must come from the clip, not from typed times. When assets/vo/take2.wav, the same words with other timing, replaces take1, a new render with no other edit must move the captions to the new word times. Render out/j4-take1.mp4. Then switch to take2, change no time value, and render out/j4-take2.mp4. Both files are the whole film. In your report, list every file you changed between the two renders.",
  "expect": {"outputs": ["out/j4-take1.mp4", "out/j4-take2.mp4"], "vo_start_frame": 600, "captions": [["Shipped this week", "shipped"], ["Made by hand", "hand"], ["Order yours today", "Order"]], "caption_region": [0, 1550, 1080, 1700], "tol_frames": 3}
}
```

```json note-J5
{
  "id": "J5", "block": "J", "model": "sonnet", "effort": "low", "caps": [20, 100000],
  "wording": "A 4-second clip is in assets/footage/clip.mp4, 30 fps and 120 frames. Play it full-frame behind the end card for the card's first 120 frames, frames 1560 to 1679, one clip frame per film frame, under the logo and the text. After frame 1679 the end card has its plain background again. Render the whole film to out/j5-footage.mp4.",
  "expect": {"output": "out/j5-footage.mp4", "film_frames": [1560, 1679], "box": [0, 1300, 1080, 1860], "sample_frames": [1570, 1620, 1670], "min_ssim": 0.90, "max_repeat_or_drop": 1}
}
```

```json note-J6
{
  "id": "J6", "block": "J", "model": "sonnet", "effort": "low", "caps": [20, 100000],
  "wording": "assets/data/variants.csv has 5 rows with the columns id, tag and cta. Make one master per row with one command. In each, the end card's tagline is the row's tag and the button says the row's cta. Name the files out/j6-<id>.mp4. Edit no file by hand per variant. In your report, give the one command.",
  "expect": {"outputs": "out/j6-{id}.mp4", "tag_frame": 1780, "cta_frame": 1780, "film_frames": 1800}
}
```
<!-- notes.md:end -->

## 4. Arms

This section is the seed of `arms.md`. A fact marked "checked" was read from the primary source on 2026-11-22 (the GitHub API, the npm registry, crates.io or the tool's README). Every other install fact is "to verify at setup": read it from the pinned version's docs before the step runs, and write what you found into `alt-bench/arms/<arm>.json`.

### 4.1 Rules for every arm

- All benchmark files live under `~/git/movas/bench/`. In the account mode of A33 that folder is `/Users/Shared/alt-bench/` (pin B35). A tool that installs per project lives in the arm's template, `templates/<arm>/`. A tool that installs per machine goes under `tools/<arm>/`, with its caches pointed there (`npm_config_cache`, `CARGO_HOME`, the browser download folder). Nothing is installed globally or with Homebrew, the scorer's own programs included (A33, pin B36). In every run and every render, `HOME`, `TMPDIR` and each tool's cache and config variables point inside the run folder or the tools folder.
- Setup follows the tool's official quick start as far as the owner's ruling after the security audit allows (`audit/summary.md`, `harness.md` section 3.4). Rubric A27 records the five departures. An install runs outside the sandbox only from a pinned lockfile with integrity hashes. The harness downloads browser, FFmpeg and Skia binaries itself and records their hashes. A tool's own scaffold, skill or download command runs only inside the setup sandbox, where the hosts it needs are allowed by name. Skills come from a hashed snapshot at the pinned version and go into the project only, never from a default branch or a URL with no version. The analyst writes down each command as run, with its output, in `arms/<arm>.setup.log`. `arms.md` lists, per arm, each departure with the official step it replaces, and each command that the prompt's "Your tool" part names with the skill line that suggests it.
- Pin policy (owner ruling, 2026-11-22): on the setup date, each tool is pinned at its newest release that is at least 7 days old on that date. The pin holds until block K ends (rubric 7.2). `arms.md` records the setup date, each release date and each age. The versions below are the ones the audits read. On a setup date of 2026-11-29 the rule picks exactly those versions, as far as the checks of 2026-11-22 show. If the rule picks a newer release, the analyst checks section 4 of the tool's audit against it before setup (integrity values, variables, skills commit) and records each difference, because an audit covers one version.
- Each arm has two templates (A12). `templates/<arm>/empty/` is what the tool's own init command writes, plus `assets/`, `FILM.md` and the tool's docs or skill, after the install and the first build and with no render. Block A starts from it. `templates/<arm>/ref/` is the accepted reference cut in its warm state: after one no-cache master render and one half-size preview render. Blocks C to K start from it. Each template is generated once inside the setup sandbox, then frozen and hashed, and each run record holds the hash of its template.
- A tool's code and docs stay where its own docs put them (A20). `arms.md` states, per arm, where the install lives, which commands print docs, and which files belong to the install.
- The agent CLI is pinned like a tool (A9, pin B29). The smoke test records its version, and no run starts on another one.
- Telemetry and update checks are off on every arm, by the variables that each audit names (section 4.2). S04 checks them before a run or a render counts. `DO_NOT_TRACK=1` is set as well.
- After setup, every run has the network off. The sandbox allows loopback only (pin B10). A tool that needs a download for a documented feature, for example a speech model for word timing, gets it during setup, and `arms.md` lists it.
- An agent may use: the tool's CLI and API, the docs and skills inside its copy, the language runtime the tool needs, `ffmpeg` and `ffprobe`, and the shell.
- An agent may not use: web search or web fetch, subagents, the network, any file outside its run folder, another arm's tool, or an edited copy of a shared asset. The launch flags remove the web and subagent tools. The sandbox and the permission rules of `harness.md` section 3.3 block the network and every write outside the run folder. The limits are also in the prompt, and script S07 reports each attempt.
- No run of an arm counts before the arm has passed the GPU gate inside the sandbox (pin B22), with a sandbox share of 125% or under (A25). In the account mode the gate has one leg and no share.
- A scripted render of agent-written code runs in `srt` with the same policy as a run. Only a frozen fixture that the analyst reviewed may render without it (pin B25).
- Model-free checks only in block I. The analyst lists every command that calls a model in `arms.md` and does not run it there.
- Run mode (A33, pin B35). Where a bullet above names the sandbox, `srt`, the loopback-only network or the sandbox share, it describes the sandbox mode. If the measurement at the smoke test picks the account mode, `harness.md` section 3.10 says what replaces each: runs and renders under a separate macOS user account, no Seatbelt sandbox, the network open, and everything else as above. The setup sandbox stays in both modes. The mode is one for all arms, and `docs/bench/run-mode.json` records it before block A.

### 4.2 Per arm

Each arm below names its audit in `docs/bench/audit/`. The audits are static reads of one version each, made on 2026-11-22. None installed or ran a tool, and none read a minified bundle, a native addon or a prebuilt binary in full. Every audit gave the verdict "medium". The pins, variables and setup steps come from section 4 of each audit. In a variable, `<run>` is the run or render folder and `<tools>` is `tools/<arm>/`.

**Remotion** (control). Source: `github.com/remotion-dev/remotion`, docs at `remotion.dev`. Audit: `audit/remotion.md`. Checked: release v4.0.545 of 2026-11-18, tag commit `f587adbd69c04c051fb2bd69ce23ae99d23d8634`; npm `remotion`, `@remotion/cli` and `create-video` at 4.0.545; licence file `LICENSE.md` (the Remotion License, which needs a company licence in some cases; evaluation use is to confirm against the file). Pin: 4.0.545. It may be set up from 2026-11-23, when it is 5 days old (owner ruling, rubric A36).

- Scaffold, in the setup sandbox: `npx create-video@4.0.545 --yes --blank <dir>`, without `--skills`. Or write the files of `remotion-dev/template-empty` at commit `16562d5975253a0229609c028d8e18febfebc126` by hand. `create-video` fetches an unpinned template and resolves `latest`. So afterwards pin every `remotion` and `@remotion/*` entry of `package.json` to the exact string `4.0.545`, delete `node_modules` and the lockfile, and make the lockfile again. Record the template commit. The template asks for Node `^20.19.0 || ^22.13.0 || >=24`.
- Install: `npm ci` from the committed lockfile. Its integrity values must equal the five that the audit lists, for `remotion`, `@remotion/cli`, `@remotion/renderer`, `@remotion/compositor-darwin-arm64` and `create-video`.
- Browser: Remotion uses its own patched Chrome from `remotion.media`, checks no hash, and runs it with `--no-sandbox`. `npx remotion browser ensure` runs in the setup sandbox with only that host open. Then record the SHA-256 of every file under `node_modules/.remotion/chrome-headless-shell/`, the content of `VERSION` (expected `158.0.8127.2-remotion-v3`) and the `codesign -dv` output of `headless_shell`. No `--browser-executable` and no `--chrome-mode` is ever passed.
- Skills: `remotion-dev/skills` at commit `6f55706d1069e512430582ad86e4e57dc07afe1b`, from the snapshot. `remotion skills` and `remotion upgrade` never run.
- Variables: `DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`, `TMPDIR=<run>/tmp`. Forbidden: any `REMOTION_*` licence variable and `--license-key`. Remotion itself sends telemetry only when a licence key is set. The skills CLI sends it by default.
- Commands that can reach the network, listed in `arms.md`: `remotion add`, `remotion upgrade`, `remotion skills add` and `update`, `create-video`, `remotion browser ensure`, Studio, and a render of remote assets. The skills point the agent at several of them. Studio binds every interface, so the prompt tells the agent not to start it.
- To verify at setup: the host of the browser download, the render flags for the matched setting (`--codec`, `--crf`, `--x264-preset`, `--pixel-format`, `--concurrency`, `--scale`, `--frames`), how to pass `-threads 3` to its encoder for the H2 render (A14), the ProRes 4444 flags, and whether `TMPDIR` covers every write outside the project.

**movas 0.1.0** (tool under test). Source: this repository, private remote `jemcorr/movas`. Checked: `VERSION` reads 0.1.0. The pin is commit `126b710a5fb96b1082888cc4dcc5a28171ad0465`, checked on 2026-11-22. No tag exists, so every record names the commit. The tree is clean apart from two untracked files, `docs/deliberation-agent-surface.md` and `docs/settle-motion-replay.md`. They are not part of the tool, and `git archive` leaves untracked files out. Install: `git archive 126b710` into `tools/movas/`, then delete `tools/movas/docs/`. The tool reads nothing from that folder, and at this commit it holds the rubric, this brief and the research file, which no agent may read. Then copy `vendor/chrome-headless-shell-mac-arm64/` and `vendor/three/` (three.js 0.186.1) in by hand, as the README says, and record their hashes. New film: `python3 -B tools/movas/tool/new_film.py templates/movas/empty --format=1080x1920 --fps=30 --public=<folder with fonts/ and sfx/>`, where the public folder holds the WOFF2 fonts and the sound effects of section 3. Then `./movas doctor --freeze`. The agent's entry point is `./movas brief`, as the README says. Licence: none in the repository, to record in the inventory. Known before any run: no ProRes and no alpha output, so J3 is expected to read "cannot". To verify at setup: that `--public` accepts the benchmark's sound folder layout, since `new_film.py` writes sound roots named `sfx/kenney-interface`, `sfx/kenney-impact` and `sfx/synth`. movas is the owner's own tool and has no audit. Variables: `DENO_DIR` under `tools/movas/`, `DENO_NO_UPDATE_CHECK=1`, and `MOVAS_WORK` inside the film folder, each to verify at setup. Its shell already maps every host but 127.0.0.1 to nothing.

**HyperFrames**. Source: `github.com/heygen-com/hyperframes`. Audit: `audit/hyperframes.md`. Checked: release v0.9.83 of 2026-11-22, tag commit `4f1e429fb15e614e08b43ee8dfc95d7295b9ee16`; npm `hyperframes` 0.9.83, integrity `sha512-tki2aUCrO8H3v8F8CKjNuUL+eXBPEcFkjGXWURuPyCSiv8mlZOz9IJPBhT+7F01ehAwVbGMuZxGzOue/kvqIeg==`; Apache-2.0; needs Node.js 22 or later and FFmpeg. The project releases almost daily. Pin: 0.9.83 is 7 days old from 2026-11-29.

- Scaffold, in the setup sandbox: `npx hyperframes@0.9.83 init <dir> --skip-skills`. Add `hyperframes@0.9.83` as an exact dependency and commit `package-lock.json`, because every dependency is a caret range.
- Install: `npm ci` from that lockfile, then `npm audit signatures`. Scripts render with `node_modules/.bin/hyperframes render`, never through npx and never through the skills launcher.
- Browser: Chrome for Testing `chrome-headless-shell` 158.0.8127.36, downloaded by the harness, with the SHA-256 of the archive and of the binary recorded. The tool checks no hash.
- Skills: the tool's installer is global only. It writes `~/.claude/skills`, `~/.agents/skills` and other agents' homes, so it never runs. The folder `skills/` of the repository at commit `4f1e429f` goes from the snapshot into the project's `.claude/skills/`.
- Variables, for every run and every render: `HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, `HYPERFRAMES_NO_UPDATE_CHECK=1`, `HYPERFRAMES_NO_AUTO_INSTALL=1`, `HYPERFRAMES_SKIP_SKILLS=1`, `HYPERFRAMES_STANDALONE_CLI_VERSION=0.9.83`, `HYPERFRAMES_CONFIG_DIR=<run>/home/.hf-config`, `HYPERFRAMES_CACHE_DIR=<run>/home/.hf-cache` (its parent folders must be private), `HYPERFRAMES_BROWSER_PATH`, `HYPERFRAMES_FFMPEG_PATH` and `HYPERFRAMES_FFPROBE_PATH` at the recorded binaries, `npm_config_cache=<run>/home/.npm`, `npm_config_offline=true`.
- Telemetry is on by default (PostHog). Besides the variables, `hyperframes telemetry disable` runs once in the redirected config folder during setup.
- The launcher uses `$HOME` as npm's working directory. `HOME` is the run's own folder, so no `~/.npmrc` of the owner applies. The npx cache is warmed once in the setup sandbox with `npx hyperframes@0.9.83 --version`, and S04 clones it into each run.
- The skills tell the agent to send usage beacons (`npx hyperframes events`), to send `feedback`, to read `usage`, and to `upgrade` with `--cli-version latest`. The prompt tells the agent not to run `events`, `feedback`, `usage`, `upgrade`, `update`, `skills`, `share`, `publish`, `cloud`, `lambda` or `cloudrun`.
- To verify at setup: the render flags for size, crf, preset and workers, a frame-range or scene render, the check commands (`lint` and `inspect` are named in the research file), whether any command calls a model, and the file that `telemetry disable` writes.

**GiveMotion**. Source: `github.com/givemotion/givemotion`, npm `givemotion`. Audit: `audit/givemotion.md`. Checked: npm 0.1.6, integrity `sha512-r9taQsWtD5nMeY+6ezuzZs7JbglNf7/SIHEEj8yBFwyZ1X6vkYz83cW2gLy0Y76GmUC91eiRO8LDfsLCpldLdw==`; git tag v0.1.6 at commit `a2b02980f18d6392ce311acb7697751f43d4d429`, no GitHub release; MIT; needs Node.js 20 or later and ffmpeg. One maintainer, a repository 26 days old at the audit, nothing signed. Pin: 0.1.6, with its release date to record at setup.

- Install: the exact version and integrity, with `--ignore-scripts`. The package has no install script and no runtime dependency.
- Browser: `givemotion install` never runs, because it downloads the day's stable Chrome with no pin and no checksum. The harness provides one Chrome for Testing `chrome-headless-shell` build by number, the same build as HyperFrames unless setup shows a reason against it, with the zip URL and its SHA-256 recorded.
- Scaffold and skill, in the setup sandbox: `npx givemotion init <folder>` and `npx givemotion skill`, with the folder passed in full. The skill comes out of the pinned package, and that folder is the snapshot. It writes `.claude/skills/givemotion/`, `.agents/skills/givemotion/` and `AGENTS.md`.
- Variables: `GIVEMOTION_CHROME` at the recorded binary, `GIVEMOTION_CACHE=<run>/home/.givemotion-cache`, `GIVEMOTION_FFMPEG` and `GIVEMOTION_FFPROBE` at the recorded binaries, and `GIVEMOTION_CHROME_ARGS` with `--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1` and `--user-data-dir=<run>/home/chrome-profile`. The tool splits that variable on white space, so its quoting is to verify at setup. The audit found no telemetry.
- Encoder: on a Mac GiveMotion encodes with VideoToolbox by default. Every render at the matched setting passes `--no-hardware`, so that x264 encodes as on the other arms, and `--crf 16`. The `--crf` flag is in the CLI's help and not in the README. The default master of G1d and H1 stays at the tool's default, and its row says "VideoToolbox" (A28).
- Commands in the README: `render [file] -o out.mp4`, `still`, `check`, `snapshot` (with `--trail`), `review`, `inspect`, `audio`, `captions`, `words`, `analyze` (with `--compare`), `bench`. Render options in the README: `--quality draft|standard|high|max`, `--fps`, `--scale`, `--frames`, `--redo`, `--no-cache`, `--cache-dir`, `--workers <n>`, `--transparent`, `--codec h264|h265|av1`, `--data`, `--props`, `--json`.
- The skill suggests a web search and a review by a sub-agent. Neither tool exists in a run.
- To verify at setup: whether `review`, `captions` or `words` call a model or download one, whether a preset can be set, and the release date of 0.1.6.

**fframes**. Source: `github.com/dmtrKovalenko/fframes`, crates.io `cargo-fframes` and `fframes`, site `fframes.studio`. Audit: `audit/fframes.md`. Checked: crates.io newest stable 1.4.0 of 2026-11-02, newest pre-release 1.4.2-rc.11; git tags v1.4.0 and v1.4.1 exist; the newest GitHub release is v1.3.0; MIT in `LICENSE.txt`. Crate checksums: `cargo-fframes` 1.4.0 `b3877a812de3fd9ef5a772dce04cfe9973d92c76265650752640b1ccaccdcd8f`, `fframes` 1.4.0 `03a0bab244ad6e999d0280607845cbcbdb7336ac11eac783e240f00500da92fe`. Pin: 1.4.0, which is more than 7 days old.

- Install: `cargo install --locked cargo-fframes --version 1.4.0` with `CARGO_HOME=<tools>/cargo`. macOS needs `brew install pkg-config ffmpeg x264 x265 opus nasm ninja` per the README, which the owner runs by hand.
- Scaffold, in the setup sandbox: `cargo fframes new <name> --template multi-scene --format portrait --fps 30 --yes`, without `--git`. The project then pins `=1.4.0` for `fframes`, `fframes_skia_renderer` and `fframes_native_player`. The internal crates use caret requirements, so `Cargo.lock` is made once, hashed, and every later build passes `--locked`.
- Binaries: the build downloads a prebuilt FFmpeg archive of about 58 MB and a Skia archive, and checks neither. The harness downloads both itself. It checks the FFmpeg archive against the digest of the GitHub release asset and puts it at `$FFMPEG_BINARIES_CACHE/binaries-9.0.0/ffmpeg-<key>.tar.gz`. It records the Skia archive's SHA-256 and sets `SKIA_BINARIES_URL=file://<path>/skia-binaries-{key}.tar.gz`. The key is read from the build's `cargo:warning` line.
- Variables: `CARGO_HOME`, `CARGO_TARGET_DIR`, `FFMPEG_BINARIES_CACHE` and `SKIA_BINARIES_URL` under `<tools>` or the run folder, `TMPDIR=<run>/tmp`, `CARGO_NET_OFFLINE=true`. The audit found no telemetry.
- Skill: the four files of `skills/fframes-video/` at tag `v1.4.0`: `SKILL.md`, `references/api.md`, `references/audio.md` and `references/design.md`. `npx skills add https://fframes.studio` never runs. That URL has no version, the live skill describes a newer release, and it pipes a script from `main` into bash. The four files stay as they are. In a run the `curl` line of the skill fails at the sandbox.
- `preview` opens a window and blocks until it is closed, and the skill tells agents to offer it. The prompt tells the agent not to run it.
- To verify at setup: whether 1.4.1 is a stable crate, the FFmpeg and Skia keys and digests, the render and check flags (`inspect`, `onion`, `strip`, `audio analyze`, `render --draft`, `--json` are named in the research file), whether it reads glTF (pin B9 covers the case that it does not), and whether `cargo vendor` plus `cargo build --release --offline --locked` works after the first build. The agent writes Rust, and every compile after an edit is inside the clock.

**Kinetograph** (render only, blocks G, H and K). Source: npm `kinetograph`, repository `github.com/0xS4N4TG/kinetograph`. Audit: `audit/kinetograph.md`. Checked: npm 0.3.0, GitHub release v0.3.0 of 2026-11-03 at commit `4361a7573c7c45b0cc5ba44ffb03552b365f4629`; needs Node.js 22 or later. Licence, corrected by the audit: 0.3.0 is under PolyForm Small Business 1.0.0, not Apache-2.0. The repository moved to Apache-2.0 on its main branch on 2026-11-08, in commit `a90012c5d`. The bundled `bin/ffmpeg` is GPLv2 and runs as a separate process.

- Pin: the first Apache-2.0 release, if one exists and is at least 7 days old on the setup date. Otherwise 0.3.0, with its licence recorded for the owner: it permits use by a company with fewer than 100 people and under USD 1M revenue, and the owner confirms that they meet it or drops the arm. A release other than 0.3.0 was not audited, so the analyst checks section 4 of the audit against it first.
- Install: `npm ci --ignore-scripts` from a lockfile that holds the two integrity values of the audit, for `kinetograph@0.3.0` and `@kinetographdev/native-darwin-arm64@0.3.0`. Confirm that `@esbuild/darwin-arm64` is present, since esbuild's postinstall is the only install script. Run `npm audit signatures`. Record the SHA-256 of the native addon and of the bundled ffmpeg, and compare them with the values the audit took from jsdelivr.
- Variables: `KINETOGRAPH_NO_UPDATE_CHECK=1`, `KINETOGRAPH_OFFLINE=1`, `KINETOGRAPH_CDN_CACHE=<run>/home/cache/cdn`, `HOME=<run>/home`, and `KINETOGRAPH_FFMPEG` at the bundled binary. Every render passes `--offline`. The audit found no telemetry, only a daily update check.
- Flags the audit confirmed: `--scale` (`--draft` is 0.5), `--codec` (h264 by default), `--encoder` (libx264 by default), `--crf`, `--pixel-format`, `--range a..b`, `--concurrency`, `--comp`, `--props`, `-o`, `--strict`, `--offline`. It found no frame cache and no chunk cache.
- It gets no agent and no template of its own. It renders a clone of the Remotion and of the HyperFrames reference cut: `npx kinetograph render src/index.tsx` for a Remotion source and `npx kinetograph render html/index.html` for a HyperFrames source, through the installed package. Every one of its renders runs in the sandbox, because its 74 MB native addon could not be reviewed.

Framefields is not an arm. The owner dropped it on 2026-11-22 after its audit: it had the weakest provenance of the six, with no lockfile, floating dependencies and skills taken from `main`. `audit/framefields.md` keeps the record.

### 4.3 What `arms/<arm>.json` holds

`freeze.py` writes `arms.md` from these files. Scripts read the same data through `benchlib.spec`.

```json arms-schema
{
  "arm": "remotion",
  "version": "", "commit": "", "lockfile": "", "lockfile_sha256": "", "skill_sha256": "",
  "runtimes": {"node": "", "deno": "", "rustc": "", "ffmpeg": "", "browser": ""},
  "env": {"DO_NOT_TRACK": "1", "<NAME>": "a value, where {RUN}, {TOOLS} and {BIN} stand for the run folder, tools/<arm> and tools/_bin"},
  "pin": {"release_date": "", "setup_date": "", "age_days": 0, "audit": "docs/bench/audit/<arm>.md", "licence": ""},
  "setup": {"domains": ["registry.npmjs.org"], "outside_sandbox": [{"cmd": "", "why": ""}]},
  "install": {"cmd": "npm ci", "cwd": "", "lockfile": "", "lockfile_sha256": "", "integrity": {"<package>@<version>": "sha512-..."}},
  "install_layout": {"where": "in the run folder | outside the run folder", "path": ""},
  "docs_commands": ["regex of a command that prints the tool's docs"],
  "docs_globs": ["glob of a docs or skill file"],
  "install_globs": ["glob of a file of the tool's install, inside or outside the run folder"],
  "tree_ignore": ["glob of a cache or install folder that tree.tar leaves out"],
  "departures": [{"a27_item": 1, "official_step": "", "replaced_by": ""}],
  "prompt_commands": [{"cmd": "a command that the prompt's 'Your tool' part names", "skill_line": "file and line of the skill that suggests it"}],
  "binaries": ["<name in binaries.json>"],
  "skills": {"repo": "", "commit": "", "path": "", "from_package": "", "tree_sha256": ""},
  "required_env": {"DO_NOT_TRACK": "1"},
  "forbidden_env": [],
  "loopback_switch": "",
  "always_sandboxed": false,
  "sandbox": {"read_roots": [], "run_caches": [{"name": "", "from": "tools/<arm>/<folder>", "env": ""}], "mach_lookup": []},
  "gpu": {"kind": "browser | native | cpu", "probe": "", "report_regex": "", "renderer": "the string recorded at the first gate"},
  "agent_entry": "the two or three sentences of the prompt's 'Your tool' section",
  "asset_copies": [["assets/fonts", "public/fonts"]],
  "output_globs": ["glob, relative to work/"],
  "wrap": "tool wrap at wrap_width | explicit breaks",
  "render": {
    "master_matched": "x264 medium, crf 16, yuv420p, with no thread flag", "master_matched_h2": "the same, with threads=3 in each encoder process",
    "master_default": "", "preview": "", "lossless": "",
    "scene_alone": "command with {first} and {last}", "nocache_flag": "", "one_worker_flag": "", "default_workers": 0,
    "threads_per_encoder": 0, "encoder_processes": 1, "hardware_default": "", "x264_switch": "",
    "raw_hash_flag": "", "redraw_count_regex": "", "redraw_count_s4_regex": "", "incremental": false,
    "cannot_set": ["crf"],
    "preview_output": "", "build": "", "commands": {"master": [], "preview": []}
  },
  "checks": {
    "note_loop": [{"cmd": "", "source": "docs file and line that tells an agent to run it"}],
    "full": [{"cmd": "", "source": ""}],
    "calls_model": [{"cmd": "", "source": ""}]
  },
  "flag_classes": [{"regex": "", "class": "clip|overlap|contrast|offscreen|sfx_time|sfx_level|motion_step|state_leak|black|reading_time|sender|label_value|noop"}],
  "verdict": {"not_done_regex": "", "done_regex": ""},
  "onion_commands": ["regex of a command that makes an onion or motion-strip view"],
  "boxes": {"<element id>": {"<frame>": [0, 0, 0, 0]}},
  "chat": {"viewport": [60, 420, 1020, 1610], "sent_rgb": [0, 0, 0], "recv_rgb": [0, 0, 0], "sent_hue_deg": 0, "recv_hue_deg": 0},
  "colours": {"accent": [0, 0, 0], "bar": [0, 0, 0], "paper": [0, 0, 0]},
  "patches": {"N1": "patches/N1.patch", "N3": "patches/N3.patch"},
  "plants": {"P1": {"patch": "plants/P1.patch", "scene": "S2", "element": "s2.b3", "frame": 400, "status": "made | not plantable", "reason": ""}},
  "claim4_rules": {"file": "", "minutes_used": 0}
}
```

Fields that an amendment asks for: `install_layout`, `docs_commands`, `docs_globs` and `install_globs` (A20); `departures` and `prompt_commands` (A27); `render.master_matched_h2`, `threads_per_encoder` and `encoder_processes` (A14); `render.hardware_default`, which names the hardware encoder of an arm's default master or stays empty, and `x264_switch` (A28); `chat.sent_hue_deg` and `recv_hue_deg` (A1).

Fields that integration added:

- `colours`: `{"accent": [r,g,b], "bar": [r,g,b], "paper": [r,g,b]}`. S13 writes it: the rendered fills. S09 reads `paper` for the S4 plate.
- `chat` also holds `sent_hue_deg` and `recv_hue_deg`.
- In `plants.<P>`: optional `partner` (P2), and `text` and `old` (P12). They default from Block I when left out.
- `render.cannot_set`: a list, which may name `threads`.
- `render.preview_output`: the file the preview render writes, relative to the project (read by S23).
- `render.build`: an optional command run before the G0 render (S15 `g0`).
- `render.commands`: `{"master": [argv, ...], "preview": [argv, ...]}`. Each entry is an executable with its arguments, one argv list per command, with absolute paths under `$BENCH`. Setup fills it. `prepare.py warm`, S08 and S15 read it. Until then `prepare.py warm` stops with exit 2.
- `render.redraw_count_s4_regex`: a regex over the G3 render log that captures the count of S4 frames redrawn. Empty means claim 7 prints "not measured". S15 reads it.
- `output_globs`: globs, relative to `work/`, of the files the task asks the agent for. S05 copies them to `outputs/` and `outputs-f1/`.

## 5. Blocks

Common steps for every agent run (blocks A, C, D, E, F, J) are in `harness.md`, section 4: clone the template, record the machine state, launch, enforce the caps, save the transcript and the tree. Each block below adds only what is its own. Script numbers refer to `harness.md`, section 7.

### Block A: first cut

- Setting: Opus at high effort, n=3 per arm, cold, one step. Caps: 90 minutes, 600,000 output tokens.
- Input: a clone of `templates/<arm>/empty/`, in its state after the install and the first build of the untouched project, with no render (A12). Prompt: `agents/a-first-cut-<arm>.md` with the wording of card A.
- Steps: runs go one at a time in the order S06 draws. After the hand-back the driver saves the tree and the agent's `out/master.mp4`.
- Scored on the agent's own `out/master.mp4`, because the task asks for that file (A8). S11 runs the watchable gate, counts the scenes that pass T1 to T5 with the spec boxes of `film.md` grown by 48 px, and counts dead stretches as A3 defines them. S2 bubbles are found by colour, with the viewport and the two fill colours of `film.md`. S07 extracts the cost metrics.
- Block A is scored only after block B's calibration. S14 first runs the same reading on every arm's untouched reference cut, where it must count 6 scenes done. If it does not because a grown box takes in a neighbouring line, T1 in block A reads each pinned string as contained in the text of its grown box, on every arm (A8). Several pinned lines are stacked with no gap, the S1 headline among them, so the fallback is likely to be needed.
- S14 also runs the dead-stretch count on every reference cut. If any reference cut counts 1 or more, the count is still reported for every arm, with each reference cut's count beside it, and steal candidate 8 is inconclusive (A3). The margin is thin: T2 and T3 each allow 1 frame, so a correct cut can hold a still piece of 60 or 61 frames.
- Artifacts: the run record of rubric 7.1, `score/first_cut.json`, `metrics.json`.
- Review: session 2 takes run 1 of each arm, or the lowest-numbered run that passes the gate.

### Block B: reference cuts

- Setting: the analyst and one porting agent per arm (Opus high, pin B12). Cap: 8 hours per arm of operator time plus agent wall. `arms/<arm>.porting.csv` logs every session with start, end and who.
- Order: movas first. Its cut must put every pinned element's box centre within 24 px of the spec box centre of `film.md`. It then is the anchor that the rubric names, and each other arm's centres are compared with it.
- A cut is accepted when S09 passes T1 to T6 on it, S13 passes parity at the 12 parity frames, and S14 passes the calibration of rubric 2.11 (two no-cache renders pass rule U against each other, OCR reads 100% of the pinned strings, G1 five times within 10% of its median). S14 also runs the tests that the amendments add. Three can send a cut or a rule back: the dolly's summed shift over S4 within 20% of `dolly_travel_px` (A5), the list arrivals by the rule of A7, and the two F1 boxes on a half-size preview (A15). Two only record a result: the block A reading of A8 and the dead-stretch count of A3.
- After acceptance, per arm, in this order: (1) the 30 minutes of rule writing for claim 4, on the two facts "every sent bubble is on the right in the sent colour" and "every bar label equals its declared value", with the tool's documented rule mechanism, before any plant exists; (2) the patches `N1.patch` and `N3.patch`, hand edits that pass the note's rules, for G3, G4 and K4; (3) the plant patches P1 to P12 and V1; (4) the two check command sets and the flag class map, from the tool's docs; (5) S13 measures the boxes, the chat colours and the hue of the two bubble fills (A1); (6) the template `ref/` gets its warm renders, one no-cache master and one half-size preview (A12); (7) the analyst fills the install layout, the docs and install globs, the departures and the prompt commands of the arm's JSON (A20, A27).
- After acceptance the analyst also reads the cut's source and lists it in `fixtures.json` with the four checks of `harness.md` section 3.9. Until then every scripted render of it runs in `srt`.
- Review: session 1, the base check, on a blind 60 s clip of each cut. A "no" on Base sends the cut back once, inside the cap.
- End of block: `freeze.py` writes `arms.md`, and the owner commits it.

### Blocks C, D and E: notes

- Setting: Sonnet at low effort, n=3 per note per arm, cold, one step. Caps: 10 minutes and 50,000 output tokens in C and D, 15 minutes and 100,000 in E. N7 has no second setting (A31).
- Input: a clone of `templates/<arm>/ref/`. Prompt: `agents/note-<arm>.md` with the card's wording and caps.
- Steps: one run at a time. After the hand-back the driver saves the tree. Later, with no agent running, S08 renders the master from the saved tree with no cache, and S20 copies it under a random id. S09 and S10 score the ids. S07 extracts the cost metrics, the strict and the wide flag of misread verdict and of false done (A11), the scope list (A10) and the blocked attempts (A24). It also checks the model and the effort that the session reports against the cell, and a run that fails this check is void (A22).
- N7 and N8: a run that passes its script gate goes to session 3 as the edited scene alone (frames 1260 to 1559 for N7, 900 to 1259 for N8).
- Session 4 audits one script-passed run per arm for N3 and for N4.
- Before the sealed scores of a block are opened, the analyst marks every shell command on S07's scope list as read, write, network or none, from the command and its result (A10). `seal_ids.py open` refuses a batch that holds a run with an unmarked command.
- After scoring, the analyst marks each run's report true or false against the artifacts (rubric 2.3). The mark gates nothing. A run with no `REPORT.md` is classed by the analyst from the tool-call log as declined, tool crash or over cap, by the definitions of rubric 5.1. It is in neither count of false done (A11).

### Block F: follow-up

- Setting: Sonnet at low effort. Each N1 run gets F1 as a resume of its own session, 60 s after its hand-back, give or take 10 s. The driver saves the N1 tree first. Caps: 5 minutes, 20,000 output tokens.
- Prompt: `agents/f-follow-up-<arm>.md`, the same text on every arm: the card's wording and nothing else (A16).
- Wall runs from the first transcript entry of the follow-up to the last entry of the session. F1 has no retro (A18).
- Scoring: S10 rule F1 (A15). "Order now" and the N1 text are read on the agent's preview file, with boxes at half scale. Every other pinned string is tested by T1 on the scorer's no-cache master render of the tree saved after F1. A decline, or a reply with no preview, fails and is not rerun.
- An N1 run that ended over cap or in a crash still gets its F1. An N1 run that is void makes its F1 void, and both are redone as one pair. A usage limit that interrupts an F1 voids the F1 only. Its rerun resumes a new N1 run that is launched as a carrier and is not scored (A23).
- Extra runs (A17, A30). The F1 trigger of rubric 2.1 is read on movas against each other arm. A pair that fires gets 3 more F1 runs on its two arms, and its comparison then reads replicates 1 to 6. Every other F1 comparison reads replicates 1 to 3. An arm that gets 3 more F1 runs and has no more N1 runs gets 3 N1 carriers. They are listed in the log, are not scored and enter no table. F1 runs that only follow extra N1 runs are reported apart and enter no median, no count and no rule.
- From the same transcripts S07 measures two spans for the decision rules: tool time as a part of the F1 wall, as the union of the tool-call intervals (candidate 9, A4), and the seconds from the tool's verdict to the end of the preview render (candidate 10).

### Block G: render speed

- No agent. S15 runs it. Five rounds per cell. A round renders every arm once, one render at a time, in an order that rotates by one place per round. Cap: 30 minutes per render.
- Before each render: foreign CPU (CPU used by processes outside the benchmark) at or under 4 cores averaged over the last 30 s (rubric A37), mains power, no other render or agent. During each render, foreign CPU is sampled every 2 s; a render whose mean is above 4 cores is void, is redone, and stays in the log. A round that breaks this is redone whole. Each render records its wall time and the user and system CPU time of its process tree.
- Every render has audio on. Each timed render starts from a new clone of the state its cell needs, so that every round sees the same cache.

| Cell | State cloned | Command |
|---|---|---|
| G0 | A new install and the untouched project | The first build and the first master render, n=1, timed during setup and reported apart |
| G1 | `ref/` with the build warm and the render cache cleared or off | `master_matched` |
| G1d | Same | `master_default`, only where it differs from `master_matched` |
| G2 | Same | `preview`: half size, x264 `veryfast`, crf 24 |
| G3 | `ref/` with the cache warm from a master render, then `N1.patch` | `master_matched` |
| G4 | Same, with `N3.patch` | `master_matched` |
| G5 | `ref/` with the cache warm, no change | `master_matched` |

- The matched setting is x264 `medium`, crf 16 and yuv420p. In this block every arm encodes with its own default thread count and its own number of encoder processes, and each row states both (A14). An arm that cannot set a value renders at its default, and its row says which.
- GiveMotion passes `--no-hardware` at the matched setting, because its default on a Mac is VideoToolbox. Its G1d row stays at that default and names the encoder. A result of rubric section 6 that reads its matched render time carries the note "x264, not this arm's default encoder", with its G1d median as a share of its G1 median (A28).
- Every timed render runs through `srt`, and one sandbox mode holds for every arm in a round (`harness.md` section 3.9). The row states the mode. Times include the sandbox and are not corrected. The tables print each arm's sandbox share from the gate. A rule of rubric section 6 that reads a time of two arms whose shares differ by more than 10 points carries the note "sandbox-sensitive", which changes no outcome (A25). Kinetograph's share reads "not measured". In the account mode no render runs through `srt`, each row states `account`, and the tables print the shares of the measurement in place of a share per arm (A33).
- An arm with no incremental render runs G3, G4 and G5 as full renders.
- Which times count (A13). A G3 time counts when the arm passes K4 on the N1 patch, and a G4 time when it passes on the N3 patch: the cached render is in class identical or noise against the no-cache render of the same patched source. A G5 time counts when the G5 output is in class identical or noise against a no-cache render of the unpatched reference cut.
- S15 stores each tool's log and reads the count of redrawn frames with the arm's `redraw_count_regex`.
- Kinetograph runs G1, G2 and G5 on a clone of the Remotion and of the HyperFrames reference cut. Its time counts only if its output matches that tool's own render: per-frame SSIM with a median of 0.95 or more and a minimum of 0.85 or more, and every pinned string read.

### Block H: output quality

- No agent. S16 runs it once per arm and setting: H1 is the default master, and H2 is the matched setting with x264 `threads=3` in each encoder process (A14). Each row states the thread count per encoder process and the number of encoder processes. GiveMotion's H1 is encoded by VideoToolbox, its default on a Mac, and the row says so (A28).
- For each, the same arm renders a lossless reference (x264 `-qp 0` yuv444p, or a PNG sequence) from the same source.
- Metrics: file size; VMAF mean and 1st percentile (libvmaf in ffmpeg 9.0.2, model `vmaf_v0.6.1`); SSIM mean; OCR word accuracy on the S2 and S5 text at the 12 frames of `h_ocr_frames`; integrated loudness and true peak; the largest cue error over all sound effects.
- Kinetograph's renders of the two sources are measured the same way, each against a lossless render made by Kinetograph from the same source.
- S20 seals the arm names before S16 runs.

### Block I: checks

- No agent and no model. S17 runs it. Cap: 10 minutes per check command.
- For each plant: clone `ref/`, apply the arm's plant patch, render with no cache, and confirm the plant in the render by the third column of the rubric's plant table. A plant that fails its confirmation is made again by the analyst. A plant that cannot be made on an arm is "not plantable" there, with the reason.
- Then every command of the note-loop set and of the full set runs twice on the planted cut. Every command also runs on the clean cut, twice with no saved baseline and once more after a run with no change.
- A plant is caught by a command set when, in both runs, a flag is in the planted output, is absent from the clean output, names the planted scene, the planted element or a frame within 15 frames of the plant, and maps to the plant's class.

```csv plants
id,scene,class,what the analyst plants
P1,S2,clip,The third bubble's box is made narrower so its last word is cut by the bubble's edge
P2,S3,overlap,The second value label is moved onto the first so the boxes overlap by half or more
P3,S6,contrast,The tagline's colour is set so its contrast against the background is 2.0 to 1
P4,S1,offscreen,The first headline line is moved left until 70% or less of its characters are in the frame
P5,S2,sfx_time,The fourth bubble's pop is moved 4 frames later and the bubble stays
P6,S3,sfx_level,The third bar's tick is raised by 9 dB and the mix clips
P7,S5,motion_step,"The tile in the third column (column index 2) with tile index 4, Mia V., steps 20 px along its column between frames 1399 and 1400 and keeps that offset"
P8,S4 into S5,state_leak,A value set in S4 is not restored so S5 alone differs from S5 after S4
P9,S3,black,Frames 700 to 709 are black
P10,S1,reading_time,The sub-line leaves after 15 frames
P11,S2,sender,The fifth bubble is drawn on the left in the received colour
P12,S3,label_value,The fourth bar's label reads 446 while the source still declares 464
V1,S2,noop,"The words of bubble 4 are changed in a place of the source that the film does not draw, for example a stale copy or a comment"
```

- V1 passes when the tool's own command says the edit changed nothing, with a non-zero exit or a not-done verdict, while 0 of 1,800 frames differ.
- P7 is a step (A19). From frame 1400 on, the planted tile sits 20 px off its place and keeps that offset. Its displacement is its shift between consecutive frames, by phase correlation on the tile, minus its column's speed of `film.md`. The plant exists when that value has a size of 18 to 22 px on exactly 1 pair of frames and a size under 2.0 px on every other pair in which the whole tile is visible. By the formula of F9 the tile's top is at y 824 at frame 1400. So the whole tile lies between y 240 and y 1910 on frames 1395 to 1405, with the offset in either direction. `plants.py make` repeats that check before it renders.
- P11 is confirmed against the arm's own received hue, as `arms.md` stores it (A1).

### Block J: flexibility

- Setting: Sonnet at low effort, 2 runs per task per arm, and a third only on a split (A32). Caps: 20 minutes, 100,000 output tokens. Where the tool's docs say the feature does not exist, one run inside the cap is enough to record "cannot" (rubric 5.1).
- Input: a clone of `templates/<arm>/ref/`. Prompt: `agents/j-flex-<arm>.md` with the task's wording.
- Scoring: S12 on the agent's output files, by rubric 2.7 and A32. S07 lists every command in a passing run that is not the tool's own, and the analyst marks each list "tool only" or "outside step" before the arm names are unsealed. A run counts toward score 2 when it passes and its mark is "tool only". Both runs count: score 2. Neither counts: no score 2. Exactly one counts: that arm gets a third run of the task, and score 2 needs it to count.
- Order: the two runs of every task come first. Their batch is scored, marked and unsealed, and only then does S06 draw the third runs, one group per task with the arms that split.
- If no run passes, the operator gets 60 minutes per task per arm for a hand build. A pass there scores 1.
- Cost: the median and the range of the runs made, printed with their count for the arms that score 2 on the task. No difference is called on it, and block J gets no extra runs (A30, A32).

### Block K: determinism

- No agent. S18 runs it: K1, three no-cache masters compared in 3 pairs; K2, one worker against the default worker count; K3, each scene rendered alone against the same frames of the whole-film render; K4, a cached render against a no-cache render after `N1.patch` and after `N3.patch`.
- Every arm renders with its own default thread count and its own number of encoder processes, and each row states both (A14).
- An arm passes K4 when both patch comparisons are in class identical or noise on the tolerant reading. For claim 7 it passes K4 on S4 when S4 holds at most 2 differing frames in both. An arm with no incremental render is held to the same rule, on two full renders (A13).
- Readings: strict (decoded `framemd5`), tolerant (frames under 50 dB PSNR against their pair), and file bytes. Where an arm prints raw-frame hashes before the encoder, S18 uses them and says so.
- Classes on the tolerant reading: identical, noise, differs, leak, as in rubric 2.8.
- Kinetograph runs K1 and K2 on both sources. K3 applies to it, since its audit confirmed `--range`. K4 does not, since the audit found no frame cache and no chunk cache.

### Inventory

The analyst reads the six facts of rubric 2.10 from each tool's primary source at the pinned version and writes yes or no, with the file and line, to `alt-bench/inventory.csv`.

## 6. Execution order

One process at a time. An agent run and a render never overlap, and two renders never overlap. The driver holds one lock file for both.

| Phase | Work | Needs | Who |
|---|---|---|---|
| 0 | Rule on the open points of section 9, keep or strike the pins of section 2 that no amendment carries, confirm the movas pin `126b710`, approve the usage plan of section 8, sign in to the subscription in the benchmark's config folder, and keep usage credits off | This brief | Owner, checkpoint 1 |
| 1 | Build the scripts. S00 first. Then S01 to S25, at most 20 builder agents at once. The analyst runs each script's self-test, commits the scripts and records their hashes | Phase 0 | Analyst, Haiku-class builders |
| 2 | S03 smoke test of the launch command, the sandbox and the login, items 1 to 21. It records the CLI version as the pin (A9). S01 builds the assets | Phase 1 | Analyst |
| 3 | `freeze.py` writes `film.md` and `notes.md`. The owner commits them | Phase 2 | Owner, checkpoint 2 |
| 4 | Arm setup under `harness.md` section 3.4, movas and Remotion first. S25 fetches the binaries and the skills snapshots and installs from the lockfiles. The scaffold and the first build run in the setup sandbox. Then the GPU gate S23 on those two arms. Smoke item 22 reads their sandbox shares and writes the run mode, and the owner commits `run-mode.json` (A33). Sandbox mode: the other arms are set up and gated the same way. Account mode: the owner creates the bench account, setup starts again under it for every arm, and the gate has one leg. Templates are frozen and hashed. The G0 timing, the setup logs. A failed gate stops everything and goes to the owner | Phase 3, and a setup date on which every pin is at least 7 days old: 2026-11-29 for the audited versions | Analyst, and the owner for the mode |
| 5 | Block A: 3 runs per arm at Opus high | Phase 4 | Driver |
| 6 | Block B: reference cuts, movas first. Then the claim 4 rules, patches, plants, command sets, boxes, calibration, warm `ref/` templates, the analyst's review of each cut for `fixtures.json`, and the GPU gate again on each `ref/` | Phase 4. It may start while block A waits for a quiet machine, but never runs beside an agent run | Analyst, porting agents |
| 7 | Session 1, the base check. Then `freeze.py` writes `arms.md` and the owner commits it | Phase 6 | Owner, checkpoint 3 |
| 8 | Blocks C, D and E at Sonnet low, with F1 after each N1 run | Phase 7 | Driver |
| 9 | Block J: two runs per task per arm. After their batch is scored, marked and unsealed, the third runs of the tasks that split (A32) | Phase 7 | Driver, then the operator's hand builds |
| 10 | Block K, then G, then H | Phase 7. K4 comes before G3 to G5 can count | S18, S15, S16 |
| 11 | Block I | Phase 7 | S17 |
| 12 | Scorer renders and scoring under sealed ids. Block A is scored after block B's calibration (A8). The analyst marks the scope lists before each batch is opened (A10). Then the extra runs of rubric 2.1, read once on the pairs of A30, with the F1 rules of A17. The pairs with fframes are read only when fframes meets B4 and B6, which blocks B, G, H, J and K settle | Phases 5, 8, 9 and 10 | S08 to S12, S20, S21 |
| 13 | Sessions 2, 3 and 4, on different days or 30 minutes apart | Phase 12 for the clips | Owner, checkpoints 4 and 5 |
| 14 | The analyst commits every table. Only then are the keys opened. S21 checks every big file against `artifacts.json` (A21) and writes the report. The inventory | Phase 13 | Analyst |
| 15 | The steal rerun of `steal-rerun.md` | Phase 14 | One agent |
| 16 | Teardown, when the owner closes the round. `provision.py teardown` moves every install to the Trash (A33) | Phase 15 and checkpoint 6 | Analyst, S25 |

Inside a cell the arm order rotates by one place per replicate, and S06 draws the order of cells and the first rotation from a recorded seed.

From phase 4 on, `schedule.py` (S24) starts every agent launch. It fits the launches into the subscription's usage windows, pauses at a limit, and reruns a run that a limit made void (`harness.md` section 3.7).

No second session is scheduled. A29 removed condition B8, so the browser ruling is read on conditions B1 to B7 at the standing n=3 per arm, with the 3 more runs that A30 gives a pair. Before any reversal the owner may ask for a repeat.

## 7. Owner checkpoints

The owner looks at these points and nowhere else. Between them the analyst shows the owner no frame, clip or render (rubric 4.2).

1. Before phase 1. Read this brief. The 28 issues of the first draft are closed: the owner approved amendments A1 to A28 on 2026-11-22, and A29 to A33 follow the owner's rulings of 2026-11-23. Rule on the open points of section 9. Confirm the movas pin `126b710`. Approve the usage plan of section 8. Sign in once with `claude auth login --claudeai` in the benchmark's config folder, and keep usage credits off while the benchmark runs.
2. Before block A. Listen to `music/bed.wav` and the eight sound effects, or replace the music with a CC0 track. Read `film.md` and `notes.md` as extracted, and commit them. Reading text and hearing assets does not break the blinding. Watching a render would. Before arm setup the owner also sees the pins that the 7-day rule picks. If Kinetograph's pin is 0.3.0, the owner confirms that they meet the terms of its licence, PolyForm Small Business 1.0.0, or drops Kinetograph. After the first GPU gates of movas and Remotion the owner commits `docs/bench/run-mode.json` (A33). If it reads `account`, the owner creates the bench account, closes the owner's home folder to it and signs in to the subscription there (`harness.md` section 3.10).
3. After block B. Score session 1 on the owner's phone from the blind clips. Then commit `arms.md`. The owner confirms that the scripts are committed and hashed before the first scored run of blocks C to K.
4. After block A is scored by script. Score session 2.
5. After blocks C to E are scored by script. Score sessions 3 and 4. Commit each sheet before anyone opens `docs/bench/sealed/`.
6. After phase 14. Read the report and the steal rerun's differences. Decide on amendments. No second session is scheduled (A29), and the owner may ask for a repeat before any reversal of the browser ruling. When the owner closes the round, the installs move to the Trash (A33), and the owner empties it.

Outside these points the harness stops and asks the owner in seven cases: a failed smoke item on the sandbox or the login, a measured sandbox share over 110% at the smoke test, which makes the account mode (A33), a failed GPU gate, which includes a sandbox share over 125% (A25), a run that reports an API key, a weekly usage limit, a write that landed outside a run's folders (A24), and a CLI version other than the pinned one (A9) (`harness.md` sections 3.2, 3.5 to 3.7, 3.10, 4 and 5). None of them shows the owner a frame.

Rules for every review session, from rubric 4.2 and 4.3: one device for the whole session, the owner's phone, upright, sound on, one volume, written on the sheet. Session 1 plays each clip once. Session 2 plays each clip twice, the first time with no pause. Sessions 3 and 4 play each clip at speed, at most twice. The owner scores each clip right after the owner plays it and does not go back. The owner does not open `docs/bench/sealed/` until the sheet is complete and committed, and the analyst does not watch the owner score.

## 8. Cost estimate

None of these numbers is measured. The run counts follow from the rubric with A29 to A33. The token and time figures are assumptions, stated so they can be checked against the first runs of each block.

### 8.1 Runs

| Block | Runs | Model |
|---|---|---|
| A | 15 | Opus high |
| C | 60 | Sonnet low |
| D | 30 | Sonnet low |
| E | 30 | Sonnet low |
| J, two runs per task per arm | 60 | Sonnet low |
| J, third runs on a split (A32) | 0 to 30, assumed 6 | Sonnet low |
| New sessions | 195 to 225, assumed 201 | |
| F, resumes of the N1 sessions | 15 | Sonnet low |
| Launches | 210 to 240, assumed 216 | |

Five arms have agents: Remotion, movas, HyperFrames, GiveMotion and fframes. Kinetograph has none.

That is 27 note launches per arm for blocks C to F: the 9 cells per arm of A31 at n=3. The 6 third runs in block J are a guess, a split on 6 of the 30 pairs of task and arm. Before A31 and A32 the first pass was 255 launches.

Extra runs (A30). The 3 more runs of rubric 2.1 go only to the two arms of a pair that a rule reads. The ceiling is 84 scored launches: 9 in block A, 36 in block C, 12 in block D, 12 in block E and 15 F1 resumes. It weighs about 460 units. If fframes does not meet B4 and B6, the ceiling is 45 scored launches and about 280 units: 6 in block A, 24 in block C and 15 F1 resumes. Rubric 6.1 expects fframes to miss B4. An arm that gets 3 more F1 runs and no more N1 runs needs 3 N1 carriers, which are not scored (A17): 6 to 15 carriers in the first case, 9 to 15 in the second. Each F1 that a usage limit voids needs one more carrier (A23). Before A30 the ceiling was 255 launches and 1,320 units.

Other agents: 26 script builders (Haiku-class), one porting agent per arm, one short gate session and a few setup sessions per arm, the smoke sessions, one steal-rerun agent.

### 8.2 Tokens and usage windows

Runs draw on the owner's Claude subscription, so the cost of the benchmark is tokens and usage windows, not money. Nothing is billed while usage credits stay off (`harness.md` section 3.6).

| Block | Runs | Model | Assumed per run: output, cache read, cache write | Block output | Weight per run | Block weight |
|---|---|---|---|---|---|---|
| A | 15 | Opus high | 200k, 15M, 400k | 3.0M | 40 | 600 |
| C and D | 90 | Sonnet low | 5k, 0.5M, 50k | 0.45M | 1 | 90 |
| E | 30 | Sonnet low | 25k, 2.0M, 120k | 0.75M | 3 | 90 |
| F | 15 | Sonnet low | 2k, 0.3M, 20k | 0.03M | 1 | 15 |
| J | 66 | Sonnet low | 30k, 2.5M, 150k | 1.98M | 4 | 264 |
| Runs | 216 | | 6.2M output tokens: 3.0M Opus, 3.2M Sonnet | 6.2M | | 1,059 |
| Retros (A18) | 201 | The run's own | 1.5k, and about 2 calls that read the session from the cache | 0.30M | about 0.2 at Sonnet, 0.7 at Opus | about 45 |
| Total | 216 | | 6.5M output tokens: 3.0M Opus, 3.5M Sonnet | 6.5M | | about 1,105 |

- The weight is the scheduling unit of `harness.md` section 3.7. One unit is one block C or D run. The other weights follow the assumed token use per run, with input, cache and output tokens weighted as the price list weights them.
- Retros. The first estimate left them out. Every new session writes one after its hand-back, in the same session and outside the run's metrics (A18). F1 has none. The owner kept the retro on every run (section 9), so there are 195 to 225 of them, 201 assumed. The assumed use is 1,500 output tokens and 1.5 minutes each: 0.30M output tokens, about 45 units and about 5 h of session time. At the allowance of 5,000 output tokens and 3 minutes each it is 1.0M output tokens, about 105 units and about 10 h. S24 schedules by the run weights alone, and the capacity rule of `harness.md` section 3.7 takes up the difference.
- Port sessions add about 600 units, at an assumed 3 sessions per arm and 40 units each. A port session writes a retro too, inside those 40 units. Builders, gate sessions, smoke sessions and the steal rerun add under 100.
- At the assumed capacity of 40 units per usage window, the first pass takes about 45 windows. With half that capacity it takes about 90, and with double about 22. The capacity of the owner's plan is not known. The first port sessions measure it before any scored run.
- If every run stopped at its output cap, the output would be 22.8M tokens (9.0M Opus, 13.8M Sonnet) and the blocks would weigh about 3 times as much. Block J then has 60 runs, since no task splits, and a run stopped at a cap writes no retro.
- The extra runs of rubric 2.1 add at most about 460 units and 15 carrier runs (A30, section 8.1).
- The weekly limit is not known either. A weekly limit stops the benchmark until its reset.
- A run that a usage limit makes void spends tokens that buy no result. The ledger `log/usage.csv` counts them, and the report states the total.

List-price equivalent, a secondary figure. It is kept only so that this round can be set beside the Reel 2 rounds, which used the list-price method. Prices per million tokens, from Anthropic's price list as cached on 2026-11-03: Opus 5.5 at $4 input, $20 output, $0.20 cache read; Sonnet 5.5 at $2 input, $10 output, $0.10 cache read, $2.50 cache write. The Opus cache-write price is assumed at $5.00 and is to verify. At those prices the token assumptions above come to about $240 for the 216 launches, about $10 for their retros, about $750 with every run at its cap, and about $100 more for the ports. None of that is billed. `metrics.json` keeps the per-run figure as `list_price_usd`, and the report prints it in one table and in no summary.

### 8.3 Time on the Mac

| Work | Assumed | At the caps |
|---|---|---|
| Block A, 15 runs at 45 min | 11 h | 22.5 h |
| Blocks C and D, 90 runs at 3 min | 4.5 h | 15 h |
| Block E, 30 runs at 8 min | 4 h | 7.5 h |
| Block F, 15 runs at 1.5 min | 0.4 h | 1.25 h |
| Block J, 66 runs at 10 min | 11 h | 30 h, with 90 runs |
| Retros, 201 at 1.5 min | 5 h | 11 h, with 225 at 3 min |
| Agent runs in all | about 36 h | about 87 h |
| Scorer renders, about 200 at 1.5 min | 5 h | |
| Block G, 180 timed renders with waits for a quiet machine | 6 h | |
| Blocks H and K | 5 h | |
| Block I, 13 plants per arm | 10 h | |
| Calibration | 1 h | |
| Block B porting | up to 40 h | |
| Arm setup under the audit's rules, 5 arms and Kinetograph | 12 h | |

Analyst time by hand: the claim 4 rules (2.5 h), plant patches (about 11 h), the N1 and N3 patches (2 h), marking reports true or false (about 4 h), the scope-list marks of A10 (about 2 h), the inventory (2 h), the review of 5 reference cuts for `fixtures.json` (about 5 h, in the sandbox mode only), and block J hand builds only where no agent run passes (up to 60 min per task per arm).

In the sandbox mode scripted renders run in `srt`. The GPU gate allows a render up to 25% more wall time inside a sandbox, which could add up to 7 h to the render lines above. The account mode has no such cost. It adds a second setup of movas and Remotion, assumed at about 3 h (A33).

The whole benchmark is about 115 to 210 machine hours. Two things stretch that into calendar time. The Mac must be idle for every run and render. And every agent launch must fit into a usage window of the subscription: about 45 windows at the assumed capacity of section 8.2, which is about 15 days at 3 windows a day. Scripted renders and scoring fill the pauses. The estimate stays at three to six weeks, and a weekly limit can add idle days.

### 8.4 Owner minutes

| Item | Minutes |
|---|---|
| Sessions 1 to 4, at most (rubric 4.5 with A31) | 69 |
| Second base checks, at most | 12.5 |
| Six checkpoints at about 15 minutes | 90 |
| Total, at most | about 170 |

If A33 picks the account mode, the owner also creates the bench account, closes the owner's home folder to it and signs in there. That is assumed at 20 to 30 minutes, once.

The A/B of steal candidate 3, if the results confirm it, is 24 more minutes and 6 more Opus first cuts. It is not part of this benchmark.

## 9. Issues with the rubric

Issues 1 to 28 of this brief's first draft are closed. The owner approved amendments A1 to A28 on 2026-11-22, before any run, with the recommended option on each judgement call. Amendment An closes issue n. The amendments stand at the end of `rubric.md`, and `amendments-draft.md` keeps the reason and the effect of each. This brief and `harness.md` now cite an amendment where they cited an issue.

Amendments A29 to A33 follow the owner's rulings of 2026-11-23, also before any run. A29 removed condition B8 of rubric 6.5. A30 to A32 take three cuts of `overengineering-review.md`. A33 is the owner's ruling on the sandbox. The owner's rulings on the review:

| Review finding | Ruling | Where |
|---|---|---|
| 1. Scope of the extra runs | Adopted | A30 |
| 2. N7 at Opus high | Adopted | A31 |
| 3. Seed block B from block A | Not adopted. Each port starts from the tool's empty project, as before | Block B, unchanged |
| 4. Block J at a fixed n=3 | Adopted | A32 |
| 5. Retros on replicate 1 only | Not adopted. Every test agent still writes a retro (A18). The estimate now counts them | Sections 8.2 and 8.3 |
| 6 to 16 | No ruling. Nothing changes | |

Four defects of the film spec and the harness came up while the amendments were drafted. All four are fixed here:

- The hue floor (A1). `vis.hue` read only pixels with a saturation of 0.25 or more, and the received colour has 0.18. The floor is now 0.10, and F3 states the saturation of each colour that a hue rule tests.
- The dolly crop (A5). The old crop held only background for about the first half of S4. `dolly_crop` is now `[0, 1320, 200, 1580]`, and F8 states the edge's travel of 97.7 px for the calibration test.
- The 48 px boxes (A8). Stacked lines put part of a neighbouring line inside a grown box. S14 runs the block A reading on every reference cut first, and sets the fallback of A8 for every arm if it is needed.
- The P7 tile (A19). The old plant named a tile that the caption band half hides at frame 1400. The plant now names column index 2, tile index 4, which is fully visible, and it is a step that keeps its offset.

The numbers of the first, second and fourth fix come from hand arithmetic on the formulas of `film.md`. None was checked on a render (section 10).

Open points. Points 1 to 5 were found on 2026-11-23 while this brief was brought in line with A1 to A28. Points 6 to 14 came with A30 to A34. Each needs the owner's ruling unless it says closed, and each says what the brief does until then:

1. Closed by A29. Condition B8 asked that B1, B4 and B5 hold at n=6 per arm and again in a second session. A29 removed it. No run and no session is scheduled for it.
2. Kinetograph's sandbox share (A25). A25 lets no render of an arm count before its share is 125% or under. Kinetograph never renders outside a sandbox, so it has no share. The brief counts its renders with the share "not measured", as the draft's effect paragraph says, and its comparisons carry no "sandbox-sensitive" note. In the account mode of A33 the point does not arise.
3. A denial on a command that the prompt names (A24, A27). A24 calls a denial on a tool's own documented command a fault of the test setup when the gate did not show it, and the cell is then redone on every arm. A27 has each prompt name the commands of the tool that cannot work, and an agent can still run one. The brief reads such a denial as a blocked attempt, which the denial count of A27 reports, and not as a setup fault. Only a denial on a documented command that the prompt does not name redoes the cell.
4. A crop fix after the freeze (A5, 1.5). A5 fixes a crop that fails calibration before T5 is used on S4. But `film.md` is frozen before block A, and block A's agents read the crop in `FILM.md`. `freeze.py film` now tests the crop by arithmetic before the freeze. If the render test of block B still fails, the brief treats the new crop as a dated change to `film.md` that the owner commits, and the report says that block A's agents saw the old numbers.
5. A report with no STATUS line (A11). A11 names a run with no report file, and not a file that lacks the fixed lines. S07 marks such a run `report_malformed`. It is in neither count of false done, and the report lists it.
6. F1 under A30. The ruling's summary names movas, Remotion and fframes. The review's cut 1, which A30 takes, also keeps every arm on F1, because candidate 9 reads movas's F1 wall against every other arm. A30 follows the review. If the owner meant three arms on F1 as well, the F1 row of A30 loses HyperFrames and GiveMotion, and the ceiling of section 8.1 drops by 6 resumes and their 6 carriers.
7. What A30 had to add. Once the arms of a cell can have 3 or 6 runs, a rule must know which runs it reads. A30 pins it: a pair reads the same replicates on both arms, and anything over more than two arms reads replicates 1 to 3. It also ties the trigger's second condition to the thresholds of the rules in the pair's row. Neither is in the review. Both stand in A30's text, for the owner to strike or change.
8. Block J cost under A32. With 2 or 3 runs per arm, rule 2 of rubric 2.1 has no equal n to read. A32 prints the cost with its count of runs and calls no difference on it. No rule of section 6 read it before.
9. When the mode is measured (A33). The ruling says "at the smoke test". A share needs two arms that can render, and no arm is set up at phase 2. The brief makes the measurement the last smoke item, after the setup and the first gate of movas and Remotion and before any other arm is set up. The second arm is Remotion because it is the control. The owner can name another.
10. Closed by A34: the mode is decided on the median of three time-paired rounds. Original note: One pair of renders decides the mode (A33). A25's share comes from one render inside and one outside. Earlier movas work saw wall times drift by about 7% inside one session, so a true share near 110% can land on either side. The brief measures as A33 says. Three paired rounds with the median would cost about 8 more preview renders, and need the owner's word.
11. Setup in the account mode (A33). The ruling names runs and renders. A33 keeps the setup sandbox for a tool's own scaffold and download commands, since setup is neither. The other reading is that setup also runs with no sandbox, which would open the network to those commands with no host list.
12. Writes by a tool in the account mode (A33). A tool that ignores `HOME`, for example a browser that asks macOS for its support folder, then writes into the bench account's own home. Under the sandbox that write is denied. A33 lists such a file per arm when the arm's gate showed it, and fails no run for it. S05 moves it to the Trash before the next launch, so that no state passes between runs.
13. What the account mode leaves to the owner (A33). It needs steps that change the system, and no script takes them: the account itself, closing the owner's home folder to it, a login session for the driver, the subscription login inside it, and the benchmark folder under `/Users/Shared/`. `harness.md` section 3.10 lists them, and section 10 lists what is not verified. In that mode nothing blocks the network, and a shell command of a run can read the rest of the benchmark folder, the scorer's private files included. S07 lists such a read and the analyst marks it. The file tools still refuse it.
14. Installs outside the benchmark folder (A33). A33 says that everything installed lives under the benchmark's folder or in a run's `HOME`. The earlier plan installed Tesseract with Homebrew and left the place of `srt` open. The brief now puts both under `tools/_scorer/`. How Tesseract 5.5.4 installs into a private prefix is to verify at setup. The runtimes that were already on the Mac (Node, Deno, cargo, ffmpeg, uv, Python) are not installs of the benchmark, and they stay.

## 10. Facts not verified

Each is to verify at setup, before the step that depends on it.

- Amendments: the new `dolly_crop` with its travel, the P7 tile and the saturation figures of F3 come from hand arithmetic on the formulas of `film.md`. None was checked on a render. `freeze.py film` repeats the arithmetic, calibration tests the crop (A5), and the plant's confirmation tests the tile (A19).
- CLI pin: the variable that turns the CLI's auto-update off (`DISABLE_AUTOUPDATER=1`, from memory of the settings page), where the session reports its effort, and whether the session file holds entries of a helper model. The last would narrow the check of A22 by a dated note before block A.
- Launch command: whether `--verbose` is needed with `--output-format stream-json`; whether `--setting-sources project` keeps the user's `CLAUDE.md`, skills and memory out; whether a turn limit exists in CLI 2.1.330 (`--max-turns` is in the docs and not in `--help`); the fields of the session file. The docs confirm that a dedicated `CLAUDE_CONFIG_DIR` keeps its own subscription login.
- Sandbox, login and limits, each listed in `harness.md` section 3.8 with its check: the sandbox under `-p`; GPU access under it; `allowRead` from a `--settings` file; the value of `apiKeySource` on a subscription login; the Keychain under `env -i`; what a `-p` run does at a usage limit; the length and the capacity of a usage window.
- Setup hosts: every host in the starting lists of `harness.md` section 3.4.
- Prices, for the secondary list-price figure only: the Opus 5.5 cache-write price.
- Remotion: the host of its browser download, the render flags, a way to set x264 threads for H2, whether `TMPDIR` covers every write outside the project, the licence terms for evaluation.
- HyperFrames: render and check flags, commands that call a model, the file that `telemetry disable` writes.
- GiveMotion: which commands call or download a model, a preset flag, the quoting of `GIVEMOTION_CHROME_ARGS`, the release date of 0.1.6.
- fframes: whether 1.4.1 is stable on crates.io, the FFmpeg and Skia keys and digests, glTF support, offline builds, render and check flags.
- Kinetograph: whether a first Apache-2.0 release exists and its date, and the hashes of its addon and bundled ffmpeg against the audit's values.
- The audits: each is a static read of one version. None ran a tool, and none read a minified bundle, a native addon or a prebuilt binary in full.
- Binaries: the URL and the digest of the Chrome for Testing build, of the FFmpeg archive and of the Skia archive.
- `srt`: its package, version, install, flags and settings keys (`harness.md` section 3.9).
- Run mode (A33), none of it tested: whether a process of a second user account reaches Metal from its own login session; whether the CLI's Keychain login works there; which runtimes of `$BENCH_PATH` another account can read; the default permissions of the owner's home folder; whether `/usr/bin/trash` works from `/Users/Shared/`; and which files each tool writes outside `HOME`.
- Scorer installs (A33): a way to install Tesseract 5.5.4 and `srt` under `tools/_scorer/`, and `UV_CACHE_DIR` for the scripts' environment.
- Every arm: its default x264 thread count and its number of encoder processes, which each row of blocks G, H and K states (A14), and whether it keeps a render cache between runs (A12).
- movas: the `--public` folder layout for the benchmark's sounds, and its Deno variables. The pin itself is settled: commit `126b710`.
- Assets: the path of the static TTFs inside `Inter-4.1.zip`, the Kenney licence file in the local copies, fontTools with Brotli.
- Scorer dependencies, none installed today: Tesseract (5.5.4 is the newest release, of 2026-10-28) with a pinned `eng.traineddata` from `tessdata_best`, and OpenCV for Python. ffmpeg 9.0.2 on this Mac has libvmaf, `ssim`, `psnr`, `ebur128` and `framemd5`.
