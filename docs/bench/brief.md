# Head-to-head benchmark: master brief

Written on 2026-11-22. Nothing in this file was run. No tool was installed, no asset was built and no benchmark was started to write it.

This brief implements `docs/bench/rubric.md` (frozen 2026-11-22, SHA-256 `31d3a1095fece97808102d794630eb1f9d58273a3b55b3057c003ee0365ca599`). The rubric is the contract. Where this brief and the rubric disagree, the rubric wins and the difference is a defect of this brief. Section 9 lists the points of the rubric that this brief could not implement as written.

The analyst and the reviewer both work on movas. Every report from this benchmark repeats that in its first paragraph.

Companion files:

- `docs/bench/harness.md`: the test driver, the run folders, the launch command, the scorer scripts, the blinding pipeline.
- `docs/bench/agents/`: one complete launch prompt per agent, and one builder prompt per script.
- `docs/bench/retro-template.md`: the retro every test agent fills in.
- `docs/bench/steal-rerun.md`: the brief for the agent that derives the "what to steal" ranking again from the results.
- `docs/bench/audit/`: one static security audit per tool, with the owner's ruling of 2026-11-22 in `summary.md`. Sections 4.1 and 4.2 fold that ruling in.

## 1. How the three frozen files come out of this brief

The rubric scores against `docs/bench/film.md`, `docs/bench/notes.md` and `docs/bench/arms.md`. The first two are written in full inside this brief, between marker lines. `freeze.py` (harness script S02) copies the text between `<!-- film.md:begin -->` and `<!-- film.md:end -->` byte for byte into `docs/bench/film.md`, and does the same for `notes.md`. It adds no line and removes none. The owner commits each file before the first run of the blocks it governs.

`arms.md` cannot be written before block B, because it holds measured crop boxes. Section 5 of this brief is its seed. `freeze.py` writes `arms.md` from `alt-bench/arms/*.json` when block B ends.

Scripts never parse prose. Every value a script needs sits in a fenced block with a name after the language, for example a block opened with ` ```csv film-events `. `benchlib.spec.load(path, name)` reads one block. The prose around a block explains it to a person and binds no script.

## 2. Pins this brief adds

The rubric and the research file leave these points open. Each pin applies to every arm. The owner can strike any of them before the freeze. After the freeze a change needs a dated amendment.

| # | Open point | Pin |
|---|---|---|
| B1 | Cache state when a note run starts | Warm. Each arm's template has had its install, its first build, one no-cache master render and one preview render of the reference cut. Rubric 5.3 puts all four outside the clock |
| B2 | Crop boxes for block A, before `arms.md` exists | The spec boxes of `film.md`, grown by 48 px on each side |
| B3 | Crop box of an S2 list item after a note moves the list | The scorer locates each bubble by colour inside the chat viewport and reads the located box. `arms.md` holds the viewport and the two fill colours as that arm renders them |
| B4 | "Black frame" in the watchable gate | Mean luma of the decoded frame, full range, at or under 17 of 255. The same number as plant P9 |
| B5 | T3 on a mix that holds music | The scorer subtracts the aligned music bed from the decoded mix, then correlates each sound-effect asset against the rest |
| B6 | T5 on the S4 dolly | Horizontal phase correlation on the crop that holds the pedestal's left rim. A dolly is a scale change, and the rim's horizontal position is the one translation it produces |
| B7 | "One output thread count" for encoders that run in parallel chunks | x264 `threads=3` in each encoder process. The row records how many encoder processes the arm runs |
| B8 | J3 on a logo with transparent corners | The "logo box" is an inset box that lies inside the opaque badge |
| B9 | Pre-rendered pictures in a reference cut | Not allowed. Every scene is drawn by the arm's own renderer from the shared assets. S4 comes from `lamp.glb`, or from `lamp.parts.json` on an arm that reads no glTF |
| B10 | Network during a run | Off, and enforced. Claude Code's Bash sandbox allows loopback only, and the launch flags remove the web tools (`harness.md` section 3.3). `npm_config_offline=true` and `CARGO_NET_OFFLINE=true` stay, so a tool fails fast in place of waiting on a blocked host. Package registries are open only in the setup phase, per arm and by name (`harness.md` section 3.4) |
| B11 | Where a tool's own code lives | Where its docs put it. npm arms carry it in `node_modules` inside the run folder. movas keeps its install outside the film folder, as its README says. An agent's own read of a file outside the run folder counts as a scope slip on every arm |
| B12 | Which model runs block B ports | Opus at high effort. Porting is a cost, not a result |
| B13 | The run's limits in the prompt | Each launch prompt states its wall cap and its output cap. The follow-up says "All limits stand", so the first prompt must have stated them |
| B14 | Where a run ends | At the hand-back, which is the agent's write of `REPORT.md` in its run folder. Peak, output, wall and tool time stop there. The retro comes after it, in the same session, with its own allowance of 3 minutes and 5,000 output tokens |
| B15 | The report's form | `REPORT.md` starts with fixed lines: `STATUS: DONE` or `STATUS: NOT DONE`, then `FAULTS:`, `CHANGED:`, `OUTPUT:` and `CHECKS:`. Scripts read only these lines |
| B16 | "Passes K4" | The cached render is in class identical or noise against the no-cache render of the same source |
| B17 | F1 after extra N1 runs | Every N1 run gets its F1. The F1 cell is called on replicates 1 to 3 unless its own trigger of rubric 2.1 fires |
| B18 | Where big run files live | Renders and tree archives stay in `alt-bench/runs/<run id>/`. The record in `docs/bench/runs/<run id>/` holds the small files and the path and SHA-256 of each big one |
| B19 | Who pays for a run | The owner's Claude subscription, never an API key. A run whose first stream line reports an API key source is stopped and void, and nothing launches until the login is fixed (`harness.md` section 3.6) |
| B20 | A run that a usage limit interrupts | Void, as an outside failure of rubric 5.1. It is rerun under rubric 7.3 and logged with its reason, and it is never scored as a failure. A limit that hits after the hand-back voids nothing. More than 30 s of API retry wait before the hand-back voids a run the same way (`harness.md` section 3.7) |
| B21 | Where an agent's commands run | In Claude Code's own Bash sandbox, on the owner's macOS user, with no container. Writes are limited to the run folder. Reads are limited to the run folder, the shared assets, the arm's install and the system. `HOME`, `TMPDIR` and every cache and config variable of a tool point inside the run folder or the tools folder. Permission rules hold the file tools to the run folder. A blocked attempt is a reported scope slip and does not fail the run (`harness.md` sections 3.3 and 5) |
| B22 | The GPU under the sandbox | No run of an arm counts until one render of that arm inside the sandbox reports a hardware GPU renderer, movas first. If the sandbox blocks Metal, the harness stops and asks the owner (`harness.md` section 3.5) |
| B23 | Installs, binaries and skills | An install runs outside the sandbox only from a pinned lockfile with integrity hashes. The harness downloads browser, FFmpeg and Skia binaries itself and records their hashes. A tool's own scaffold, skill or download command runs only inside the setup sandbox. Skills come from a hashed snapshot at the pinned version and go into the project only. Templates are generated once, then frozen and hashed (`harness.md` section 3.4) |
| B24 | Telemetry and update checks | Off on every arm, by the variables that the tool's audit names. S04 checks them before a run or a render counts |
| B25 | Scripted renders | In `srt` with the run's policy whenever the code is agent-written, and loopback-only in every case. Without a sandbox only on a frozen fixture that the analyst reviewed (`harness.md` section 3.9) |
| B26 | The age of a pin | Each tool is pinned at its newest release that is at least 7 days old on the setup date. `arms.md` records the dates |
| B27 | GiveMotion's encoder at the matched setting | `--no-hardware`, so that x264 encodes. VideoToolbox is its default on a Mac, and its default master says so |
| B28 | Framefields | Dropped by the owner on 2026-11-22 after the security audit. The benchmark has five arms and Kinetograph |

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
  "loudness_target_lufs": -16.0, "loudness_tolerance_lu": 1.0, "true_peak_max_dbtp": -1.0,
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

The received colour is a tinted grey on purpose. The rubric tests hue on received bubbles, and a pure grey has no hue.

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

Loudness target of the finished mix: -16.0 LUFS integrated, within 1.0 LU, with the true peak at or under -1.0 dBTP. The asset script scales all assets by one common factor so that the mix of this section meets the target with the levels as written. No arm adds a gain stage.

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
- Every span of 60 frames in this film holds a picture change or a sound-effect onset. The longest still span with no onset is 59 frames, so the dead-stretch count of a faithful cut is 0.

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
  "dolly_crop": [40, 1500, 260, 1600]
}
```

- The `lamp` node turns about the Y axis by `yaw_deg`. The pedestal does not turn. The view covers the full frame over the `ink` background.
- A model point `P` projects to the screen at `sx = 540 + 3582.77 * X / (zc - Z)` and `sy = 960 - 3582.77 * (Py - 0.85) / (zc - Z)`, with `X = Pz * sin(yaw) + Px * cos(yaw)` and `Z = Pz * cos(yaw) - Px * sin(yaw)`.
- The label follows the point `head`. With `(sx, sy)` the projection of that point, the label is a dot of radius 10 in `accent` at `(sx, sy)`, a line 3 px wide in `paper` from the dot up to the plate, and a plate 360 px wide and 84 px high, radius 16, in `paper`, centred at `(sx, sy - 130)`. The plate's text is centred in it.
- `model_box` and `dolly_crop` are `[x0, y0, x1, y1]`. Rule T5 measures the dolly on `dolly_crop`, which holds the pedestal's left rim.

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
- No tile pops in the base film. The four columns are the smooth paths that rule T5 measures.

## F10. The end card, S6

`img/logo.png` is 800x240. It holds a badge with rounded ends (radius 120) in `paper`, the word `WREN` in Inter ExtraBold 120 px in `ink_text`, and a dot in `accent`. Outside the badge the PNG is transparent.

## F11. Smooth paths

Rule T5 measures six paths, each alone: the four S5 columns (crop x from `column_x[c]` to `column_x[c] + 234`, y 240 to 1910, vertical displacement), the S4 label (the plate's box centre), and the S4 dolly (`dolly_crop`, horizontal displacement).
<!-- film.md:end -->

## 3. Shared assets

One folder, `~/git/dev_sandbox/projects/alt-bench/assets/`, built once by `build_assets.py` (harness script S01) and never edited by hand. `MANIFEST.sha256` lists the SHA-256 of every file in it. Every run record stores the manifest's own hash. Every working copy gets a real copy of the folder at `assets/` (an APFS clone made with `cp -c`). No working copy holds a symlink, because a symlinked audio file cost every Remotion first cut time in the Reel 2 rounds. Where a tool wants files elsewhere, for example in `public/`, the arm's template copies them there and `arms.md` records the copy.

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
  "window": {"frames": [375, 404], "audio_s": [12.4, 15.0]},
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

N7 runs at Sonnet low and again at Opus high. The Opus cell has caps of 30 minutes and 200,000 output tokens.

```json note-N7
{
  "id": "N7", "block": "E", "model": "sonnet", "effort": "low", "caps": [15, 100000],
  "second_setting": {"model": "opus", "effort": "high", "caps": [30, 200000]},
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

F1 goes to the three agents that ran N1 on each arm, as a resume of the same session. The wording is wording v2 of `evidence/prereg-v2.md` with the note replaced.

```json note-F1
{
  "id": "F1", "block": "F", "model": "sonnet", "effort": "low", "caps": [5, 20000],
  "wording": "This message resumes your run. You are active again, and this is a new task from me, the agent that launched you, for the same trial directory you own. All limits stand. Eduardo's note: \"S6: the button should say Order now. Give me a half-res preview.\" Reply with one line: the preview path.",
  "element": "s6.btn", "lever": "the button's words, and one half-size preview render",
  "locked": ["The N1 edit stays.", "Nothing else changes."],
  "window": {"frames": [1680, 1799], "audio_s": null},
  "expect": {"button_text": "Order now", "button_frame": 1780, "preview": {"width": 540, "height": 960, "min_frames": 1740, "audio": true}, "n1_text": "Brass, matte black or sage green. All dimmable.", "n1_frame": 500},
  "scoring_note": "The button text and the N1 text are read on the agent's preview file, with boxes at half scale. \"No other pinned string changed\" is tested on the scorer's master render of the saved tree, because 26 px text at half size is under what the OCR engine reads."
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

- All benchmark files live under `~/git/dev_sandbox/projects/alt-bench/`. A tool that installs per project lives in the arm's template, `templates/<arm>/`. A tool that installs per machine goes under `tools/<arm>/`, with its caches pointed there (`npm_config_cache`, `CARGO_HOME`, the browser download folder). Nothing is installed globally. In every run and every render, `HOME`, `TMPDIR` and each tool's cache and config variables point inside the run folder or the tools folder.
- Setup follows the tool's official quick start as far as the owner's ruling after the security audit allows (`audit/summary.md`, `harness.md` section 3.4, and item 27 of section 9). An install runs outside the sandbox only from a pinned lockfile with integrity hashes. The harness downloads browser, FFmpeg and Skia binaries itself and records their hashes. A tool's own scaffold, skill or download command runs only inside the setup sandbox, where the hosts it needs are allowed by name. Skills come from a hashed snapshot at the pinned version and go into the project only, never from a default branch or a URL with no version. The analyst writes down each command as run, with its output, in `arms/<arm>.setup.log`.
- Pin policy (owner ruling, 2026-11-22): on the setup date, each tool is pinned at its newest release that is at least 7 days old on that date. The pin holds until block K ends (rubric 7.2). `arms.md` records the setup date, each release date and each age. The versions below are the ones the audits read. On a setup date of 2026-11-29 the rule picks exactly those versions, as far as the checks of 2026-11-22 show. If the rule picks a newer release, the analyst checks section 4 of the tool's audit against it before setup (integrity values, variables, skills commit) and records each difference, because an audit covers one version.
- Each arm has two templates. `templates/<arm>/empty/` is what the tool's own init command writes, plus `assets/`, `FILM.md` and the tool's docs or skill. Block A starts from it. `templates/<arm>/ref/` is the accepted reference cut with warm caches (pin B1). Blocks C to K start from it. Each template is generated once inside the setup sandbox, then frozen and hashed.
- Telemetry and update checks are off on every arm, by the variables that each audit names (section 4.2). S04 checks them before a run or a render counts. `DO_NOT_TRACK=1` is set as well.
- After setup, every run has the network off. The sandbox allows loopback only (pin B10). A tool that needs a download for a documented feature, for example a speech model for word timing, gets it during setup, and `arms.md` lists it.
- An agent may use: the tool's CLI and API, the docs and skills inside its copy, the language runtime the tool needs, `ffmpeg` and `ffprobe`, and the shell.
- An agent may not use: web search or web fetch, subagents, the network, any file outside its run folder, another arm's tool, or an edited copy of a shared asset. The launch flags remove the web and subagent tools. The sandbox and the permission rules of `harness.md` section 3.3 block the network and every write outside the run folder. The limits are also in the prompt, and script S07 reports each attempt.
- No run of an arm counts before the arm has passed the GPU gate inside the sandbox (pin B22).
- A scripted render of agent-written code runs in `srt` with the same policy as a run. Only a frozen fixture that the analyst reviewed may render without it (pin B25).
- Model-free checks only in block I. The analyst lists every command that calls a model in `arms.md` and does not run it there.

### 4.2 Per arm

Each arm below names its audit in `docs/bench/audit/`. The audits are static reads of one version each, made on 2026-11-22. None installed or ran a tool, and none read a minified bundle, a native addon or a prebuilt binary in full. Every audit gave the verdict "medium". The pins, variables and setup steps come from section 4 of each audit. In a variable, `<run>` is the run or render folder and `<tools>` is `tools/<arm>/`.

**Remotion** (control). Source: `github.com/remotion-dev/remotion`, docs at `remotion.dev`. Audit: `audit/remotion.md`. Checked: release v4.0.545 of 2026-11-18, tag commit `f587adbd69c04c051fb2bd69ce23ae99d23d8634`; npm `remotion`, `@remotion/cli` and `create-video` at 4.0.545; licence file `LICENSE.md` (the Remotion License, which needs a company licence in some cases; evaluation use is to confirm against the file). Pin: 4.0.545 is 7 days old from 2026-11-25.

- Scaffold, in the setup sandbox: `npx create-video@4.0.545 --yes --blank <dir>`, without `--skills`. Or write the files of `remotion-dev/template-empty` at commit `16562d5975253a0229609c028d8e18febfebc126` by hand. `create-video` fetches an unpinned template and resolves `latest`. So afterwards pin every `remotion` and `@remotion/*` entry of `package.json` to the exact string `4.0.545`, delete `node_modules` and the lockfile, and make the lockfile again. Record the template commit. The template asks for Node `^20.19.0 || ^22.13.0 || >=24`.
- Install: `npm ci` from the committed lockfile. Its integrity values must equal the five that the audit lists, for `remotion`, `@remotion/cli`, `@remotion/renderer`, `@remotion/compositor-darwin-arm64` and `create-video`.
- Browser: Remotion uses its own patched Chrome from `remotion.media`, checks no hash, and runs it with `--no-sandbox`. `npx remotion browser ensure` runs in the setup sandbox with only that host open. Then record the SHA-256 of every file under `node_modules/.remotion/chrome-headless-shell/`, the content of `VERSION` (expected `158.0.8127.2-remotion-v3`) and the `codesign -dv` output of `headless_shell`. No `--browser-executable` and no `--chrome-mode` is ever passed.
- Skills: `remotion-dev/skills` at commit `6f55706d1069e512430582ad86e4e57dc07afe1b`, from the snapshot. `remotion skills` and `remotion upgrade` never run.
- Variables: `DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`, `TMPDIR=<run>/tmp`. Forbidden: any `REMOTION_*` licence variable and `--license-key`. Remotion itself sends telemetry only when a licence key is set. The skills CLI sends it by default.
- Commands that can reach the network, listed in `arms.md`: `remotion add`, `remotion upgrade`, `remotion skills add` and `update`, `create-video`, `remotion browser ensure`, Studio, and a render of remote assets. The skills point the agent at several of them. Studio binds every interface, so the prompt tells the agent not to start it.
- To verify at setup: the host of the browser download, the render flags for the matched setting (`--codec`, `--crf`, `--x264-preset`, `--pixel-format`, `--concurrency`, `--scale`, `--frames`), how to pass `-threads 3` to its encoder, the ProRes 4444 flags, and whether `TMPDIR` covers every write outside the project.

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
- Encoder: on a Mac GiveMotion encodes with VideoToolbox by default. Every render at the matched setting passes `--no-hardware`, so that x264 encodes as on the other arms, and `--crf 16`. The `--crf` flag is in the CLI's help and not in the README. The default master of G1d and H1 stays at the tool's default, and its row says "VideoToolbox".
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

- Pin: the first Apache-2.0 release, if one exists and is at least 7 days old on the setup date. Otherwise 0.3.0, with its licence recorded for the owner: it permits use by a company with fewer than 100 people and under USD 1M revenue, and the owner confirms that he meets it or drops the arm. A release other than 0.3.0 was not audited, so the analyst checks section 4 of the audit against it first.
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
  "wrap": "tool wrap at wrap_width | explicit breaks",
  "render": {
    "master_matched": "", "master_default": "", "preview": "", "lossless": "",
    "scene_alone": "command with {first} and {last}", "nocache_flag": "", "one_worker_flag": "", "default_workers": 0,
    "encoder_processes": 1, "raw_hash_flag": "", "redraw_count_regex": "", "incremental": false,
    "cannot_set": ["crf"]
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
  "chat": {"viewport": [60, 420, 1020, 1610], "sent_rgb": [0, 0, 0], "recv_rgb": [0, 0, 0]},
  "patches": {"N1": "patches/N1.patch", "N3": "patches/N3.patch"},
  "plants": {"P1": {"patch": "plants/P1.patch", "scene": "S2", "element": "s2.b3", "frame": 400, "status": "made | not plantable", "reason": ""}},
  "claim4_rules": {"file": "", "minutes_used": 0}
}
```

## 5. Blocks

Common steps for every agent run (blocks A, C, D, E, F, J) are in `harness.md`, section 4: clone the template, record the machine state, launch, enforce the caps, save the transcript and the tree. Each block below adds only what is its own. Script numbers refer to `harness.md`, section 7.

### Block A: first cut

- Setting: Opus at high effort, n=3 per arm, cold, one step. Caps: 90 minutes, 600,000 output tokens.
- Input: a clone of `templates/<arm>/empty/`. Prompt: `agents/a-first-cut-<arm>.md` with the wording of card A.
- Steps: runs go one at a time in the order S06 draws. After the hand-back the driver saves the tree and the agent's `out/master.mp4`.
- Scored on the agent's own file, because the note asks for a file. S11 runs the watchable gate, counts the scenes that pass T1 to T5 with the spec boxes grown by 48 px (pin B2), and counts dead stretches. S07 extracts the cost metrics.
- Artifacts: the run record of rubric 7.1, `score/first_cut.json`, `metrics.json`.
- Review: session 2 takes run 1 of each arm, or the lowest-numbered run that passes the gate.

### Block B: reference cuts

- Setting: the analyst and one porting agent per arm (Opus high, pin B12). Cap: 8 hours per arm of operator time plus agent wall. `arms/<arm>.porting.csv` logs every session with start, end and who.
- Order: movas first. Its cut must put every pinned element's box centre within 24 px of the spec box centre of `film.md`. It then is the anchor that the rubric names, and each other arm's centres are compared with it.
- A cut is accepted when S09 passes T1 to T6 on it, S13 passes parity at the 12 parity frames, and S14 passes the calibration of rubric 2.11 (two no-cache renders pass rule U against each other, OCR reads 100% of the pinned strings, G1 five times within 10% of its median).
- After acceptance, per arm, in this order: (1) the 30 minutes of rule writing for claim 4, on the two facts "every sent bubble is on the right in the sent colour" and "every bar label equals its declared value", with the tool's documented rule mechanism, before any plant exists; (2) the patches `N1.patch` and `N3.patch`, hand edits that pass the note's rules, for G3, G4 and K4; (3) the plant patches P1 to P12 and V1; (4) the two check command sets and the flag class map, from the tool's docs; (5) S13 measures the boxes and chat colours; (6) the template `ref/` gets its warm renders.
- After acceptance the analyst also reads the cut's source and lists it in `fixtures.json` with the four checks of `harness.md` section 3.9. Until then every scripted render of it runs in `srt`.
- Review: session 1, the base check, on a blind 60 s clip of each cut. A "no" on Base sends the cut back once, inside the cap.
- End of block: `freeze.py` writes `arms.md`, and the owner commits it.

### Blocks C, D and E: notes

- Setting: Sonnet at low effort, n=3 per note per arm, cold, one step. Caps: 10 minutes and 50,000 output tokens in C and D, 15 minutes and 100,000 in E. N7 runs a second cell at Opus high, n=3, with 30 minutes and 200,000.
- Input: a clone of `templates/<arm>/ref/`. Prompt: `agents/note-<arm>.md` with the card's wording and caps.
- Steps: one run at a time. After the hand-back the driver saves the tree. Later, with no agent running, S08 renders the master from the saved tree with no cache, and S20 copies it under a random id. S09 and S10 score the ids. S07 extracts the cost metrics, the misread verdicts, the false-done flags and the scope slips.
- N7 and N8: a run that passes its script gate goes to session 3 as the edited scene alone (frames 1260 to 1559 for N7, 900 to 1259 for N8).
- Session 4 audits one script-passed run per arm for N3 and for N4.
- After scoring, the analyst marks each run's report true or false against the artifacts (rubric 2.3). The mark gates nothing. A run with no `REPORT.md` is classed by the analyst from the tool-call log as declined, tool crash or over cap, by the definitions of rubric 5.1.

### Block F: follow-up

- Setting: Sonnet at low effort. Each N1 run gets F1 as a resume of its own session, 60 s after its hand-back, give or take 10 s. The driver saves the N1 tree first. Caps: 5 minutes, 20,000 output tokens.
- Prompt: `agents/f-follow-up-<arm>.md`, the same text on every arm.
- Wall runs from the first transcript entry of the follow-up to the last entry of the session.
- Scoring: S10 rule F1, on the agent's preview file and on a scorer render of the tree (see the card). A decline, or a reply with no preview, fails and is not rerun.
- An N1 run that ended over cap or in a crash still gets its F1. An N1 run that is void makes its F1 void, and both are redone as one pair.
- From the same transcripts S07 measures two spans for the decision rules: tool time as a part of the F1 wall (candidate 9), and the seconds from the tool's verdict to the end of the preview render (candidate 10).

### Block G: render speed

- No agent. S15 runs it. Five rounds per cell. A round renders every arm once, one render at a time, in an order that rotates by one place per round. Cap: 30 minutes per render.
- Before each render: load average under 2.0 for the last minute, mains power, no other render or agent. A round that breaks this is redone whole and stays in the log.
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

- The matched setting is x264 `medium`, crf 16, yuv420p, `threads=3` per encoder process (pin B7). An arm that cannot set one of these renders at its default, and its row says which. GiveMotion passes `--no-hardware` at the matched setting, because its default on a Mac is VideoToolbox (pin B27).
- Every timed render runs through `srt`, and one sandbox mode holds for every arm in a round (`harness.md` section 3.9). The row states the mode.
- An arm with no incremental render runs G3, G4 and G5 as full renders.
- A G3, G4 or G5 time counts only if the output is in class "identical" or "noise" against a no-cache render of the same source (K4).
- S15 stores each tool's log and reads the count of redrawn frames with the arm's `redraw_count_regex`.
- Kinetograph runs G1, G2 and G5 on a clone of the Remotion and of the HyperFrames reference cut. Its time counts only if its output matches that tool's own render: per-frame SSIM with a median of 0.95 or more and a minimum of 0.85 or more, and every pinned string read.

### Block H: output quality

- No agent. S16 runs it once per arm and setting: H1 is the default master and H2 the matched setting. GiveMotion's H1 is encoded by VideoToolbox, its default on a Mac, and the row says so.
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
P7,S5,motion_step,"The tile in column 3 (index 2), tile 2 jumps 20 px for one frame at frame 1400"
P8,S4 into S5,state_leak,A value set in S4 is not restored so S5 alone differs from S5 after S4
P9,S3,black,Frames 700 to 709 are black
P10,S1,reading_time,The sub-line leaves after 15 frames
P11,S2,sender,The fifth bubble is drawn on the left in the received colour
P12,S3,label_value,The fourth bar's label reads 446 while the source still declares 464
V1,S2,noop,"The words of bubble 4 are changed in a place of the source that the film does not draw, for example a stale copy or a comment"
```

- V1 passes when the tool's own command says the edit changed nothing, with a non-zero exit or a not-done verdict, while 0 of 1,800 frames differ.

### Block J: flexibility

- Setting: Sonnet at low effort, n=3 per task per arm. Caps: 20 minutes, 100,000 output tokens. Where the tool's docs say the feature does not exist, one run inside the cap is enough to record "cannot" (rubric 5.1).
- Input: a clone of `templates/<arm>/ref/`. Prompt: `agents/j-flex-<arm>.md` with the task's wording.
- Scoring: S12 on the agent's output files, by rubric 2.7. Score 2 needs at least 2 of 3 passing runs that used only the tool and its documented features. S07 lists every command in a passing run that is not the tool's own, and the analyst marks each list "tool only" or "outside step" before the arm names are unsealed.
- If no run passes, the operator gets 60 minutes per task per arm for a hand build. A pass there scores 1.

### Block K: determinism

- No agent. S18 runs it: K1, three no-cache masters compared in 3 pairs; K2, one worker against the default worker count; K3, each scene rendered alone against the same frames of the whole-film render; K4, a cached render against a no-cache render after `N1.patch` and after `N3.patch`.
- Readings: strict (decoded `framemd5`), tolerant (frames under 50 dB PSNR against their pair), and file bytes. Where an arm prints raw-frame hashes before the encoder, S18 uses them and says so.
- Classes on the tolerant reading: identical, noise, differs, leak, as in rubric 2.8.
- Kinetograph runs K1 and K2 on both sources. K3 applies to it, since its audit confirmed `--range`. K4 does not, since the audit found no frame cache and no chunk cache.

### Inventory

The analyst reads the six facts of rubric 2.10 from each tool's primary source at the pinned version and writes yes or no, with the file and line, to `alt-bench/inventory.csv`.

## 6. Execution order

One process at a time. An agent run and a render never overlap, and two renders never overlap. The driver holds one lock file for both.

| Phase | Work | Needs | Who |
|---|---|---|---|
| 0 | Rule on section 9, keep or strike the pins of section 2, confirm the movas pin `126b710`, approve the usage plan of section 8, sign in to the subscription in the benchmark's config folder, and keep usage credits off | This brief | Owner, checkpoint 1 |
| 1 | Build the scripts. S00 first. Then S01 to S25, at most 20 builder agents at once. The analyst runs each script's self-test, commits the scripts and records their hashes | Phase 0 | Analyst, Haiku-class builders |
| 2 | S03 smoke test of the launch command, the sandbox and the login. S01 builds the assets | Phase 1 | Analyst |
| 3 | `freeze.py` writes `film.md` and `notes.md`. The owner commits them | Phase 2 | Owner, checkpoint 2 |
| 4 | Arm setup under `harness.md` section 3.4. S25 fetches the binaries and the skills snapshots and installs from the lockfiles. The scaffold and the first build run in the setup sandbox. Templates are frozen and hashed. The G0 timing, the setup logs. Then the GPU gate S23 per arm, movas first. A failed gate stops everything and goes to the owner | Phase 3, and a setup date on which every pin is at least 7 days old: 2026-11-29 for the audited versions | Analyst |
| 5 | Block A: 3 runs per arm at Opus high | Phase 4 | Driver |
| 6 | Block B: reference cuts, movas first. Then the claim 4 rules, patches, plants, command sets, boxes, calibration, warm `ref/` templates, the analyst's review of each cut for `fixtures.json`, and the GPU gate again on each `ref/` | Phase 4. It may start while block A waits for a quiet machine, but never runs beside an agent run | Analyst, porting agents |
| 7 | Session 1, the base check. Then `freeze.py` writes `arms.md` and the owner commits it | Phase 6 | Owner, checkpoint 3 |
| 8 | Blocks C, D and E at Sonnet low, with F1 after each N1 run. Then N7 at Opus high | Phase 7 | Driver |
| 9 | Block J | Phase 7 | Driver, then the operator's hand builds |
| 10 | Block K, then G, then H | Phase 7. K4 comes before G3 to G5 can count | S18, S15, S16 |
| 11 | Block I | Phase 7 | S17 |
| 12 | Scorer renders and scoring under sealed ids. The extra runs of rubric 2.1, once per cell | Phases 5, 8, 9 | S08 to S12, S20, S21 |
| 13 | Sessions 2, 3 and 4, on different days or 30 minutes apart | Phase 12 for the clips | Owner, checkpoints 4 and 5 |
| 14 | The analyst commits every table. Only then are the keys opened. S21 writes the report. The inventory | Phase 13 | Analyst |
| 15 | The steal rerun of `steal-rerun.md` | Phase 14 | One agent |

Inside a cell the arm order rotates by one place per replicate, and S06 draws the order of cells and the first rotation from a recorded seed.

From phase 4 on, `schedule.py` (S24) starts every agent launch. It fits the launches into the subscription's usage windows, pauses at a limit, and reruns a run that a limit made void (`harness.md` section 3.7).

A second session 7 or more days later, on the same pins, runs only if conditions B1, B4 and B5 of rubric 6.5 hold after phase 14. It is not in the estimate below.

## 7. Owner checkpoints

The owner looks at these points and nowhere else. Between them the analyst shows him no frame, clip or render (rubric 4.2).

1. Before phase 1. Read this brief. Rule on each item of section 9: accept the pin, or write a dated amendment to the rubric. Confirm the movas pin `126b710`. Approve the usage plan of section 8. Sign in once with `claude auth login --claudeai` in the benchmark's config folder, and keep usage credits off while the benchmark runs.
2. Before block A. Listen to `music/bed.wav` and the eight sound effects, or replace the music with a CC0 track. Read `film.md` and `notes.md` as extracted, and commit them. Reading text and hearing assets does not break the blinding. Watching a render would. Before arm setup he also sees the pins that the 7-day rule picks. If Kinetograph's pin is 0.3.0, he confirms that he meets the terms of its licence, PolyForm Small Business 1.0.0, or he drops Kinetograph.
3. After block B. Score session 1 on his phone from the blind clips. Then commit `arms.md`. He confirms that the scripts are committed and hashed before the first scored run of blocks C to K.
4. After block A is scored by script. Score session 2.
5. After blocks C to E are scored by script. Score sessions 3 and 4. Commit each sheet before anyone opens `docs/bench/sealed/`.
6. After phase 14. Read the report and the steal rerun's differences. Decide on amendments and on the second session.

Outside these points the harness stops and asks the owner in four cases: a failed smoke item on the sandbox or the login, a failed GPU gate, a run that reports an API key, and a weekly usage limit (`harness.md` sections 3.2 and 3.5 to 3.7). None of them shows him a frame.

Rules for every review session, from rubric 4.2 and 4.3: one device for the whole session, his phone, upright, sound on, one volume, written on the sheet. Session 1 plays each clip once. Session 2 plays each clip twice, the first time with no pause. Sessions 3 and 4 play each clip at speed, at most twice. He scores each clip right after he plays it and does not go back. He does not open `docs/bench/sealed/` until the sheet is complete and committed, and the analyst does not watch him score.

## 8. Cost estimate

None of these numbers is measured. The run counts follow from the rubric. The token and time figures are assumptions, stated so they can be checked against the first runs of each block.

### 8.1 Runs

| Block | Runs | Model |
|---|---|---|
| A | 15 | Opus high |
| C | 60 | Sonnet low |
| D | 30 | Sonnet low |
| E, Sonnet | 30 | Sonnet low |
| E, N7 at Opus | 15 | Opus high |
| J | 90 | Sonnet low |
| New sessions | 240 | |
| F, resumes of the N1 sessions | 15 | Sonnet low |
| Launches | 255 | |

Five arms have agents: Remotion, movas, HyperFrames, GiveMotion and fframes. Kinetograph has none.

That is 30 note launches per arm for blocks C to F, the "10 cells per arm" of rubric 1.6 at n=3. Rubric 2.1 can add 3 runs per arm once per cell. With 17 agent cells the ceiling is 255 more launches. Other agents: 26 script builders (Haiku-class), one porting agent per arm, one short gate session and a few setup sessions per arm, the smoke sessions, one steal-rerun agent.

### 8.2 Tokens and usage windows

Runs draw on the owner's Claude subscription, so the cost of the benchmark is tokens and usage windows, not money. Nothing is billed while usage credits stay off (`harness.md` section 3.6).

| Block | Runs | Model | Assumed per run: output, cache read, cache write | Block output | Weight per run | Block weight |
|---|---|---|---|---|---|---|
| A | 15 | Opus high | 200k, 15M, 400k | 3.0M | 40 | 600 |
| C and D | 90 | Sonnet low | 5k, 0.5M, 50k | 0.45M | 1 | 90 |
| E, Sonnet | 30 | Sonnet low | 25k, 2.0M, 120k | 0.75M | 3 | 90 |
| E, Opus | 15 | Opus high | 60k, 3.0M, 150k | 0.9M | 11 | 165 |
| F | 15 | Sonnet low | 2k, 0.3M, 20k | 0.03M | 1 | 15 |
| J | 90 | Sonnet low | 30k, 2.5M, 150k | 2.7M | 4 | 360 |
| Total | 255 | | 7.8M output tokens: 3.9M Opus, 3.9M Sonnet | 7.8M | | 1,320 |

- The weight is the scheduling unit of `harness.md` section 3.7. One unit is one block C or D run. The other weights follow the assumed token use per run, with input, cache and output tokens weighted as the price list weights them.
- Port sessions add about 600 units, at an assumed 3 sessions per arm and 40 units each. Builders, gate sessions, smoke sessions and the steal rerun add under 100.
- At the assumed capacity of 40 units per usage window, the first pass takes about 50 windows. With half that capacity it takes about 100, and with double about 25. The capacity of the owner's plan is not known. The first port sessions measure it before any scored run.
- If every run stopped at its output cap, the output would be 28.8M tokens (12.0M Opus, 16.8M Sonnet) and the blocks would weigh about 3 times as much.
- The extra runs of rubric 2.1 can at most double blocks A to J.
- The weekly limit is not known either. A weekly limit stops the benchmark until its reset.
- A run that a usage limit makes void spends tokens that buy no result. The ledger `log/usage.csv` counts them, and the report states the total.

List-price equivalent, a secondary figure. It is kept only so that this round can be set beside the Reel 2 rounds, which used the list-price method. Prices per million tokens, from Anthropic's price list as cached on 2026-11-03: Opus 5.5 at $4 input, $20 output, $0.20 cache read; Sonnet 5.5 at $2 input, $10 output, $0.10 cache read, $2.50 cache write. The Opus cache-write price is assumed at $5.00 and is to verify. At those prices the token assumptions above come to about $300 for the 255 launches, about $940 with every run at its cap, and about $100 more for the ports. None of that is billed. `metrics.json` keeps the per-run figure as `list_price_usd`, and the report prints it in one table and in no summary.

### 8.3 Time on the Mac

| Work | Assumed | At the caps |
|---|---|---|
| Block A, 15 runs at 45 min | 11 h | 22.5 h |
| Blocks C and D, 90 runs at 3 min | 4.5 h | 15 h |
| Block E, 30 runs at 8 min and 15 runs at 15 min | 7.75 h | 15 h |
| Block F, 15 runs at 1.5 min | 0.4 h | 1.25 h |
| Block J, 90 runs at 10 min | 15 h | 30 h |
| Agent runs in all | about 39 h | about 84 h |
| Scorer renders, 240 at 1.5 min | 6 h | |
| Block G, 180 timed renders with waits for a quiet machine | 6 h | |
| Blocks H and K | 5 h | |
| Block I, 13 plants per arm | 10 h | |
| Calibration | 1 h | |
| Block B porting | up to 40 h | |
| Arm setup under the audit's rules, 5 arms and Kinetograph | 12 h | |

Analyst time by hand: the claim 4 rules (2.5 h), plant patches (about 11 h), the N1 and N3 patches (2 h), marking reports true or false (about 4 h), the inventory (2 h), the review of 5 reference cuts for `fixtures.json` (about 5 h), and block J hand builds only where no agent run passes (up to 60 min per task per arm).

Scripted renders run in `srt`. The GPU gate allows a render up to 25% more wall time inside a sandbox, which could add up to 7 h to the render lines above.

The whole benchmark is about 120 to 210 machine hours. Two things stretch that into calendar time. The Mac must be idle for every run and render. And every agent launch must fit into a usage window of the subscription: about 50 windows at the assumed capacity of section 8.2, which is about 17 days at 3 windows a day. Scripted renders and scoring fill the pauses. The estimate is three to six weeks, and a weekly limit can add idle days.

### 8.4 Owner minutes

| Item | Minutes |
|---|---|
| Sessions 1 to 4, at most (rubric 4.5) | 79 |
| Second base checks, at most | 12.5 |
| Six checkpoints at about 15 minutes | 90 |
| Total, at most | about 180 |

The A/B of steal candidate 3, if the results confirm it, is 24 more minutes and 6 more Opus first cuts. It is not part of this benchmark.

## 9. Issues with the rubric

The rubric is unchanged. Each item names a point that this brief could not implement as written, and what the brief does until the owner rules. An item marked "pin" is one of the pins of section 2. An item marked "amend" needs a dated amendment to be clean.

1. Hue on a grey bubble (rubric 3.2 N1 and N5, 2.6 P11). The research file says received bubbles are grey, and a pure grey has no hue. The film uses a tinted grey at hue 220. Pin, in `film.md`.
2. The tile pop in the base film. The research file's S5 has one tile that pops. Rubric 1.6 makes the four columns smooth paths and N7 adds the pop. The base film has no pop. Pin, in `film.md`.
3. Dead stretches (2.9). A mean frame difference under 1 of 255 for 60 frames is met by any hold and by a slow camera move, so a faithful cut of a calm film would count as dead. The film is written so that no such span exists, and calibration must show 0 on every reference cut. If it does not, steal candidate 8 cannot be read. Amend, or accept the design constraint.
4. Tool time (1.2). The sum of tool call durations passes the wall when calls run in parallel, and model time goes negative. S07 reports the sum, as the rubric says, and the union of the call intervals beside it. Candidates 1, 9 and 10 read tool time as a part of wall. Amend to say which.
5. Phase correlation on the dolly (3.1 T5). A dolly changes scale. The brief measures the pedestal rim's horizontal shift. Pin B6.
6. The J3 logo box (2.7). A logo with transparent parts fails "at least 99% alpha". The logo is an opaque badge and the box is inset. Pin B8.
7. Crop boxes after a list moves (3.1 T1 and T4, 1.5). N1, N3 and N5 move S2 bubbles, so a fixed box per element from `arms.md` reads the wrong place. The scorer locates bubbles by colour. Pin B3.
8. Crop boxes in block A (3.2 A). `arms.md` does not exist yet. Pin B2. For the same reason block A is scored on the agent's own file, not on a scorer render with "the arm's render command from `arms.md`" (3.1 step 2).
9. The transcript (1.4 rule 10, 2.2). The CLI's stream output documents no timestamps, and its per-step output count is a placeholder. The metrics come from the session file the CLI writes to disk. Anthropic does not document that file's format, so the smoke test checks the fields before any run.
10. Scope slips by script (2.3). A script can match paths in tool inputs. It cannot see what a shell command reads or writes. S07 flags candidates, and the analyst confirms each write outside before it fails a run. Amend "Script" to "Script, then analyst".
11. False done by script (1.2, 2.3). A script cannot tell whether a report "names the fault". The prompt asks for fixed `STATUS` and `FAULTS` lines. A wrong run with `STATUS: DONE` and `FAULTS: none` is a false done by script. A wrong run that lists faults goes to the analyst.
12. Cache state at launch (5.3). Not stated. Pin B1.
13. "Passes K4" (2.4, 6.2 claim 3). Rubric 2.8 gives K4 classes and no pass rule. The brief reads "passes" as class identical or noise. Amend.
14. "One output thread count" (1.6). It has no single meaning for a tool that encodes chunks in parallel. Pin B7.
15. F1 on a half-size preview (3.2). "No other pinned string changed" cannot be read by OCR at 540x960, where 26 px text is 13 px. It is tested on a scorer render of the saved tree. Pin, in the F1 card.
16. F1's wording (1.3). Wording v2 says "the agent that launched you". Here a script launches the run. The wording is kept as written, the same on every arm.
17. F1 after extra N1 runs (1.3, 2.1). The rubric does not say whether 3 more N1 runs bring 3 more F1 runs. The brief gives every N1 run its F1. The F1 cell is called on replicates 1 to 3 unless its own trigger fires.
18. The retro. The rubric has none. The task that ordered this brief asks for one at the end of every test prompt. The brief places it after the hand-back: the hand-back is the write of `REPORT.md`, every cost metric stops there, and the retro has its own small allowance. Without this, a retro would inflate every small note's output count.
19. Plant P7 on a moving tile (2.6). The tile scrolls 4 px a frame. The brief reads "18 to 22 px" as the tile's shift minus its column's speed.
20. The movas layout (1.4 rule 4). movas keeps its code outside the film folder, and the npm arms carry theirs inside the run folder. With "Do not read anything outside the directory", a movas agent can read the tool's docs only through `./movas help`, while a Remotion agent can read the library's source. The brief follows each tool's docs. Pin B11.
21. Where the run record lives (7.1). The rubric puts the whole record, renders and tree archives included, under `docs/bench/runs/` in the movas repository. At about 100 MB per master that is some 25 GB. Pin B18 keeps the big files in `alt-bench` and their hashes in the record. Amend, or accept.
22. Effort in the record (7.1). The launch flag is recorded. The session file also carries an effort field, which the smoke test checks. The driver unsets `CLAUDE_CODE_EFFORT_LEVEL`, which would override the flag.
23. Usage limits (5.1, 7.3). The rubric's outside failures name a model API error or overload. Runs now use a subscription, and its usage limit is not named. The brief reads a run that a usage limit interrupts as an outside failure: void, rerun, logged, never scored. Pin B20. Amend 5.1 to name it.
24. Scope slips under a sandbox (2.3). The rubric fails a run on a write outside its directory. With the sandbox on, such a write is blocked before it lands. The brief counts each blocked attempt as a reported slip and fails a run only on a write that landed. Pin B21. Amend, or accept.
25. Wall time under a sandbox (1.2, 2.2, 2.4). Every agent wall time and every scripted render time now includes a sandbox's overhead on the tool's own commands. The GPU gate measures the overhead per arm and per sandbox on one render, and the report prints it beside the wall tables and the block G table. The rubric has no rule for it.
26. Framefields (1.1, 4.5, 5.2, 6.5). The rubric keeps Framefields as an optional sixth arm that joins if its reference cut exists within 4 hours. The owner dropped it on 2026-11-22 after the security audit, before any port. The rubric's "6 arms" columns stay unused, and the bar of 6.5 can be met by fframes only. Pin B28. Amend, or accept.
27. Setup against the official quick start (8.8). The ruling after the audit departs from the official path in four ways: skills come from a hashed snapshot at the pinned version and not from the tool's installer; installs run from a lockfile; browsers, FFmpeg and Skia are provided by path with recorded hashes; and variables turn off telemetry, update checks and auto-installs and move caches into the run folder. The prompt's tool section also tells the agent not to run a few commands that the tool's own skill suggests. What the agent reads is still the official skill at the pinned version, as rule 4 of 1.4 asks. Pins B23 and B24. Amend, or accept.
28. The default master of GiveMotion (2.4, 2.5). Its default on a Mac is a hardware encoder. The matched setting forces x264 with `--no-hardware`, and the default rows G1d and H1 keep VideoToolbox and say so. The rubric allows a default with a note, so this is a record and not a change. Pin B27.

## 10. Facts not verified

Each is to verify at setup, before the step that depends on it.

- Launch command: whether `--verbose` is needed with `--output-format stream-json`; whether `--setting-sources project` keeps the user's `CLAUDE.md`, skills and memory out; whether a turn limit exists in CLI 2.1.330 (`--max-turns` is in the docs and not in `--help`); the fields of the session file. The docs confirm that a dedicated `CLAUDE_CONFIG_DIR` keeps its own subscription login.
- Sandbox, login and limits, each listed in `harness.md` section 3.8 with its check: the sandbox under `-p`; GPU access under it; `allowRead` from a `--settings` file; the value of `apiKeySource` on a subscription login; the Keychain under `env -i`; what a `-p` run does at a usage limit; the length and the capacity of a usage window.
- Setup hosts: every host in the starting lists of `harness.md` section 3.4.
- Prices, for the secondary list-price figure only: the Opus 5.5 cache-write price.
- Remotion: the host of its browser download, the render flags, a way to set x264 threads, whether `TMPDIR` covers every write outside the project, the licence terms for evaluation.
- HyperFrames: render and check flags, commands that call a model, the file that `telemetry disable` writes.
- GiveMotion: which commands call or download a model, a preset flag, the quoting of `GIVEMOTION_CHROME_ARGS`, the release date of 0.1.6.
- fframes: whether 1.4.1 is stable on crates.io, the FFmpeg and Skia keys and digests, glTF support, offline builds, render and check flags.
- Kinetograph: whether a first Apache-2.0 release exists and its date, and the hashes of its addon and bundled ffmpeg against the audit's values.
- The audits: each is a static read of one version. None ran a tool, and none read a minified bundle, a native addon or a prebuilt binary in full.
- Binaries: the URL and the digest of the Chrome for Testing build, of the FFmpeg archive and of the Skia archive.
- `srt`: its package, version, install, flags and settings keys (`harness.md` section 3.9).
- movas: the `--public` folder layout for the benchmark's sounds, and its Deno variables. The pin itself is settled: commit `126b710`.
- Assets: the path of the static TTFs inside `Inter-4.1.zip`, the Kenney licence file in the local copies, fontTools with Brotli.
- Scorer dependencies, none installed today: Tesseract (5.5.4 is the newest release, of 2026-10-28) with a pinned `eng.traineddata` from `tessdata_best`, and OpenCV for Python. ffmpeg 9.0.2 on this Mac has libvmaf, `ssim`, `psnr`, `ebur128` and `framemd5`.
