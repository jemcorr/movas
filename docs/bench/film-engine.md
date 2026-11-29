# Base film: "Four strokes"

A 60 s vertical explainer: how a four-stroke petrol engine works.

The motion is pinned by formulas, not keyframes: every moving part follows from one crank angle per scene. The drawing is a teaching diagram, not to scale: the 2D cylinder's clearance is larger than a real 10:1 engine's, and the P-V diagram uses an ideal cycle.

## F1. Constants

```json film-constants
{
  "width": 1080, "height": 1920, "fps": 30, "frames": 1800,
  "bpm": 120, "frames_per_beat": 15, "frames_per_bar": 60,
  "audio_rate": 48000, "samples_per_frame": 1600,
  "video": "H.264, yuv420p", "audio": "AAC, 48 kHz, stereo",
  "loudness_target_lufs": -23.0, "loudness_tolerance_lu": 1.0, "true_peak_max_dbtp": -1.0,
  "scenes": {"S1": [0, 179], "S2": [180, 599], "S3": [600, 899], "S4": [900, 1259], "S5": [1260, 1559], "S6": [1560, 1799]},
  "parity_frames": [90, 150, 300, 450, 590, 650, 780, 1000, 1200, 1400, 1520, 1790]
}
```

Frame numbers count from 0. Coordinates are pixels from the top-left corner of the 1080x1920 frame, x to the right and y down. A span "first to last" includes both frames. Angles are in degrees.

## F2. Rules for the whole film

1. Scenes change by hard cut.
2. Every scene has the background `ink` over the full frame.
3. No element is drawn before its first frame. At its first frame it is at full opacity. No element fades.
4. An element leaves at the cut that ends its scene, unless its row gives an earlier last frame.
5. Easing: `outCubic(t) = 1 - (1 - t)^3`. Every `t` is clamped to 0..1.
6. Entrance `cut`: the element appears in its final state. Entrance `pop`: the element scales about the centre of its box, `s(f) = 1 + 0.12 * (1 - outCubic((f - a) / 6))`, where `a` is its first frame.
7. Text is Inter 4.1, static files only: Regular (400), SemiBold (600), ExtraBold (800). Default kerning and features, no letter spacing. The `font` column reads weight/size/line height in px.
8. Text position `L<x> T<y>` gives the left edge and the top of the first line box. `C<x> T<y>` centres each line on `x`. A `|` inside a text is a pinned line break and is not drawn.
9. Shapes: `rect x y w h` with an optional corner radius `rN`; `circle cx cy r`; `line x0 y0 x1 y1 wN` with round caps. Fills are solid, with no stroke unless a row says so.
10. Draw order inside a scene is the order of its rows in F5 and of its parts in the scene's section, first drawn first.

## F3. Colours

```csv film-colours
name,hex,hue_deg,use
ink,#1B2030,,background of every scene
card,#262D40,,chips at rest and gauge track
block,#3A4258,,cylinder walls and head
steel,#B8C0CC,,"piston, rod, valves, spark plug, 3D pistons and rods"
crank,#7F8AA0,,crank disc and 3D crankshaft
paper,#F5F6F7,,light text and label plates
ink_text,#111418,,dark text
mute,#9AA3B2,,secondary text and axes
accent,#FFB020,39,"accent word, active chip, spark, dots, gauge fill, firing plate"
fresh,#4C7DF0,222,fresh air and fuel (intake and compression)
burn,#FF5A36,11,burning gas (power)
exhaust,#6B7280,,spent gas (exhaust)
```

Hue rules read only pixels with HSV saturation of 0.10 or more and value of 0.2 or more. `accent` has saturation 0.87, `fresh` 0.68 and `burn` 0.79.

The gas colour is never the only cue: the stroke's name is on screen whenever the gas is drawn in S3 and S5, and S2 labels its parts.

## F4. Sound

The mix is the sum of the music and every sound effect, each multiplied by its level, sample for sample. No limiter, compressor, normalisation or pan. A sound at frame `f` starts at sample `f * 1600` and plays to the end of its asset, across cuts.

The music is `music/bed.wav` at level 0.50 from frame 0, 60.000 s long, its fade-out in the file. Sound effects, unchanged files from `assets/sfx/`:

```csv film-sfx-assets
name,file
pop,sfx/pop.wav
tick,sfx/tick.wav
click_a,sfx/click_a.wav
click_b,sfx/click_b.wav
impact,sfx/impact.wav
end_hit,sfx/end_hit.wav
whoosh,sfx/whoosh.wav
riser,sfx/riser.wav
```

 Loudness target of the mix: -23.0 LUFS integrated within 1.0 LU, true peak at or under -1.0 dBTP. The mix of this section, with the levels as written, measures -22.4 LUFS and -1.6 dBTP. No arm adds a gain stage.

## F5. Events

One row per element or sound. `first` is the event's frame for rule T2 and the sound's frame for rule T3.

```csv film-events
id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level
s1.g1,S1,15,179,text,How a,800/96/120,paper,L90 T620,pop,impact,0.70
s1.g2,S1,45,179,text,four-stroke,800/96/120,accent,L90 T740,pop,impact,0.70
s1.g3,S1,75,179,text,engine works.,800/96/120,paper,L90 T860,pop,impact,0.90
s1.sub,S1,105,179,text,Four strokes. Two turns of the crank.,600/44/56,mute,L90 T1010,cut,tick,0.50
s1.riser,S1,120,179,sound,,,,,,riser,0.35
s2.caption,S2,180,599,text,Inside one cylinder,800/64/80,paper,C540 T110,cut,whoosh,0.40
s2.engine,S2,180,599,cutaway,,,,section F6,cut,,
s2.l_piston,S2,225,599,label,Piston,600/34/42,ink_text on paper,section F6,cut,tick,0.40
s2.l_rod,S2,270,599,label,Connecting rod,600/34/42,ink_text on paper,section F6,cut,tick,0.40
s2.l_crank,S2,315,599,label,Crankshaft,600/34/42,ink_text on paper,section F6,cut,tick,0.40
s2.l_intake,S2,360,599,label,Intake valve,600/34/42,ink_text on paper,section F6,cut,tick,0.40
s2.l_exhaust,S2,405,599,label,Exhaust valve,600/34/42,ink_text on paper,section F6,cut,tick,0.40
s2.l_spark,S2,450,599,label,Spark plug,600/34/42,ink_text on paper,section F6,cut,tick,0.40
s3.caption,S3,600,899,text,"Four strokes, two turns",800/64/80,paper,C540 T110,cut,whoosh,0.40
s3.engine,S3,600,899,cutaway,,,,section F6,cut,,
s3.stroke,S3,600,899,stroke_title,section F7,800/80/96,paper,C540 T260,cut,tick at each stroke start,0.30
s3.chips,S3,600,899,chips,Intake|Compression|Power|Exhaust,600/30/38,section F7,section F7,cut,,
s3.spark1,S3,660,663,spark,,,accent,section F6,cut,click_b,0.60
s3.burn1,S3,660,660,sound,,,,,,impact,0.50
s3.spark2,S3,780,783,spark,,,accent,section F6,cut,click_b,0.60
s3.burn2,S3,780,780,sound,,,,,,impact,0.50
s4.caption,S4,900,1259,text,"Four cylinders, one crank",800/64/80,paper,C540 T110,cut,whoosh,0.40
s4.model,S4,900,1259,model,,,,section F8,cut,,
s4.plates,S4,900,1259,plates,1|2|3|4,800/36/44,section F8,section F8,cut,,
s4.order,S4,930,1259,text,Firing order 1-3-4-2,800/64/80,paper,C540 T1480,cut,tick,0.50
s4.fire,S4,960,1235,firing,,,burn and accent,section F8,cut,click_b and impact at each firing,0.50 and 0.30
s5.caption,S5,1260,1559,text,Pressure follows the piston,800/64/80,paper,C540 T110,cut,whoosh,0.40
s5.axes,S5,1260,1559,axes,,,mute,section F9,cut,,
s5.ylabel,S5,1260,1559,text,Pressure,400/36/44,mute,L150 T420,cut,,
s5.xlabel,S5,1260,1559,text,Volume,400/36/44,mute,C565 T1580,cut,,
s5.tdc,S5,1260,1559,text,TDC,400/30/36,mute,C224 T1516,cut,,
s5.bdc,S5,1260,1559,text,BDC,400/30/36,mute,C886 T1516,cut,,
s5.trace,S5,1290,1559,trace,,,section F9,section F9,cut,,
s5.stroke,S5,1290,1529,stroke_title,section F9,600/48/58,paper,C540 T1660,cut,,
s5.combust,S5,1410,1410,sound,,,,,,click_b,0.60
s5.combust2,S5,1410,1410,sound,,,,,,impact,0.50
s5.blowdown,S5,1470,1470,sound,,,,,,whoosh,0.40
s5.cycle,S5,1530,1559,text,"Ideal Otto cycle, 10:1",600/48/58,paper,C540 T1660,cut,tick,0.40
s5.eff,S5,1530,1559,text,Ideal efficiency: 60%,400/40/50,mute,C540 T1740,cut,,
s6.gauge,S6,1560,1799,gauge,,,card and accent,section F10,cut,whoosh,0.40
s6.counter,S6,1575,1799,counter,section F10,800/150/170,paper,C540 T780,cut,,
s6.unit,S6,1575,1799,text,rpm,400/44/52,mute,C540 T960,cut,,
s6.min,S6,1575,1799,text,0,400/32/40,mute,C280 T1080,cut,,
s6.max,S6,1575,1799,text,"7,000",400/32/40,mute,C800 T1080,cut,,
s6.riser,S6,1590,1650,sound,,,,,,riser,0.35
s6.top,S6,1680,1680,sound,,,,,,click_a,0.60
s6.fact,S6,1695,1799,text,Each cylinder now fires|25 times a second.,600/48/60,paper,C540 T1180,cut,tick,0.40
s6.w1,S6,1710,1799,text,Suck.,800/72/88,paper,C300 T1440,pop,impact,0.60
s6.w2,S6,1725,1799,text,Squeeze.,800/72/88,paper,C780 T1440,pop,impact,0.60
s6.w3,S6,1740,1799,text,Bang.,800/72/88,accent,C300 T1560,pop,impact,0.80
s6.w4,S6,1755,1799,text,Blow.,800/72/88,paper,C780 T1560,pop,end_hit,1.00
```

Every span of 60 frames holds a picture change or a sound onset: S2 to S5 move on every frame, and in S1 and S6 no gap between onsets reaches 60 frames.

## F6. The 2D cutaway, S2 and S3

One cylinder seen in section. Both scenes draw it the same; S2 adds labels, S3 adds the spark.

Crank angle `θ(f)`: S2 `θ = 2 * (f - 180)`, S3 `θ = 6 * (f - 600)`. `θ = 0` is top dead centre at the start of intake. The cycle angle is `c = θ mod 720`. The stroke index is `n = floor(c / 180)`: 0 intake, 1 compression, 2 power, 3 exhaust.

Kinematics, crank centre `(540, 1380)`, crank radius 110, rod length 352:

- Crank pin `P = (540 + 110 sin θ, 1380 - 110 cos θ)`.
- Piston pin `y_p = 1380 - (110 cos θ + sqrt(352^2 - (110 sin θ)^2))`, at x 540. It is 918 at top dead centre and 1138 at bottom dead centre.
- Intake valve lift `L_i = 40 sin(c)` for `0 <= c <= 180`, else 0. Exhaust valve lift `L_e = 40 sin(c - 540)` for `540 <= c <= 720`, else 0. Lift is downward, in px.

Parts, in draw order:

| Part | Shape | Colour |
|---|---|---|
| gas | rect x 380 to 700, y 768 to `y_p - 90` | `fresh` for n 0 and 1, `burn` for n 2, `exhaust` for n 3 |
| piston | rect 382, `y_p - 90`, 316, 150, r8 | `steel` |
| crank disc | circle 540 1380 140 | `crank` |
| rod | line 540 `y_p` to `P`, w36 | `steel` |
| crank pin | circle `P` 22 | `steel` |
| crank bolt | circle 540 1380 16 | `ink` |
| left wall | rect 340 640 40 590 | `block` |
| right wall | rect 700 640 40 590 | `block` |
| head | rect 340 690 400 78 | `block` |
| intake valve | stem rect 454 600 12 `154 + L_i`; head rect 415 `754 + L_i` 90 14 r4 | `steel` |
| exhaust valve | stem rect 614 600 12 `154 + L_e`; head rect 575 `754 + L_e` 90 14 r4 | `steel` |
| spark plug | rect 528 620 24 148 | `steel` |

The spark (S3 only): a circle at 540 790, radius 30, in `accent`, on frames 660 to 663 and 780 to 783. These are the frames where `c` reaches 360, the end of compression. The cutaway is a diagram: the spark fires at top dead centre, not with the ignition advance of a real engine.

Labels (S2 only). Each label is a dot of radius 8 in `accent` at its anchor, a line 3 px wide in `paper` from the anchor to its plate, and a plate 300 x 64, radius 16, in `paper`, with the text centred on both axes.

| Label | Anchor | Plate centre | Line ends at |
|---|---|---|---|
| Piston | (698, `y_p - 15`) | anchor + (190, 0) | plate's left edge |
| Connecting rod | midpoint of (540, `y_p`) and `P` | (180, anchor y) | plate's right edge |
| Crankshaft | `P` | anchor + (190, 0) | plate's left edge |
| Intake valve | (415, `761 + L_i`) | (200, 520) | plate's bottom centre |
| Exhaust valve | (665, `761 + L_e`) | (880, 520) | plate's bottom centre |
| Spark plug | (540, 620) | (540, 420) | plate's bottom centre |

The labels are drawn after all parts. The Connecting rod plate sits left of the left wall (x 30 to 330), so its line crosses the wall and the piston. Every label text fits its plate with 15 px or more on each side (measured with the pinned font).

## F7. Stroke names, S3

`s3.stroke` shows the name of stroke `n`: `Intake`, `Compression`, `Power`, `Exhaust`. With `θ = 6 * (f - 600)` a stroke lasts 30 frames (2 beats), so the name changes at frames 630, 660, ..., 870, and a `tick` at level 0.30 plays at every stroke start from 600 to 870 (10 ticks).

`s3.chips`: four chips, each 228 x 72, radius 36, at y 1560, with left edges at x 60, 304, 548 and 792, labelled `Intake`, `Compression`, `Power`, `Exhaust`, text centred. The chip of stroke `n` is filled `accent` with `ink_text` text; the other three are filled `card` with `mute` text.

## F8. The 3D inline four, S4

Units are metres, Y up. The crankshaft axis is the X axis. Four cylinders, numbered 1 to 4 from left to right at `x_k` = -1.5, -0.5, 0.5, 1.5.

```json film-s4
{
  "crank_angle": "theta(f) = 6 * (f - 900)",
  "cycle_offset_deg": {"1": 0, "3": 180, "4": 360, "2": 540},
  "cylinder_angle": "alpha_k = theta - cycle_offset_deg[k]",
  "crank_radius": 0.25, "rod_length": 0.8,
  "parts": [
    {"part": "main shaft", "shape": "cylinder", "axis": "x", "radius": 0.09, "x": [-2.0, 2.0], "colour": "crank"},
    {"part": "crank pin k", "shape": "cylinder", "axis": "x", "radius": 0.07, "length": 0.36, "centre": "(x_k, 0.25 cos alpha_k, 0.25 sin alpha_k)", "colour": "crank"},
    {"part": "web k", "shape": "box", "size_x": 0.08, "from": "(x_k ± 0.22, 0, 0)", "to": "pin centre", "width": 0.22, "colour": "crank", "note": "two webs per throw, at x_k - 0.22 and x_k + 0.22"},
    {"part": "rod k", "shape": "cylinder", "radius": 0.045, "from": "pin centre", "to": "(x_k, y_k, 0)", "colour": "steel"},
    {"part": "piston k", "shape": "cylinder", "axis": "y", "radius": 0.3, "y": "[y_k - 0.12, y_k + 0.28]", "colour": "steel", "top_cap_firing_colour": "burn"}
  ],
  "piston_pin_height": "y_k = 0.25 cos alpha_k + sqrt(0.8^2 - (0.25 sin alpha_k)^2)",
  "material": {"metalness": 0.0, "roughness": 0.6},
  "lights": [{"type": "ambient", "intensity": 0.45}, {"type": "directional", "intensity": 2.0, "from": [3, 4, 5], "to": [0, 0, 0]}],
  "shadows": false,
  "camera": {"position": [2.6, 2.4, 10.4], "target": [0.0, 0.55, 0.0], "up": [0, 1, 0], "vfov_deg": 40},
  "focal_px": 2637.58,
  "basis": {"right": [0.9701, 0.0, -0.2425], "up": [-0.0412, 0.9854, -0.165], "forward": [-0.239, -0.1701, -0.956]},
  "model_bounds_px": [93, 755, 1028, 1218],
  "plate_point": "(x_k, y_k + 0.73, 0)",
  "plate": {"size": [64, 64], "radius": 32, "colour": "paper", "firing_colour": "accent", "text_colour": "ink_text"},
  "firings": [[960, 1], [990, 3], [1020, 4], [1050, 2], [1080, 1], [1110, 3], [1140, 4], [1170, 2], [1200, 1], [1230, 3]]
}
```

- A point `p` projects to `sx = 540 + 2637.58 * (rel · right) / (rel · forward)` and `sy = 960 - 2637.58 * (rel · up) / (rel · forward)`, with `rel = p - camera.position`.
- Cylinder `k` fires when `alpha_k` reaches 360 + 720m, the end of its compression: the frames in `firings`, one every 30 frames, in the order 1-3-4-2. Cylinders 1 and 4 move together, as do 2 and 3.
- Each cylinder has a number plate whose centre is the projection of `plate_point`, so it rides with its piston: plate 1 moves between about (192, 655) at top dead centre and (195, 775) at bottom dead centre.
- On a firing frame `a` and the 5 frames after it, the firing cylinder's piston top cap is `burn` and its plate is `accent`. At each firing, `click_b` plays at 0.50 and `impact` at 0.30.

## F9. The P-V diagram, S5

The ideal Otto cycle of the S4 engine: compression ratio 10, γ 1.4, peak pressure 3 times the end-of-compression pressure.

Crank angle `θ(f) = 3 * (f - 1290)` for frames 1290 to 1529, one cycle in 240 frames (a stroke lasts 60 frames). Stroke index `n` and names as in F6 and F7.

- Volume `V(θ) = 1 + 9 * (1 - x)`, where `x = (y(θ) - y(180)) / (y(0) - y(180))` and `y(θ) = 0.25 cos θ + sqrt(0.8^2 - (0.25 sin θ)^2)`, the S4 piston pin height.
- Pressure: intake `P = 1`; compression `P = (10 / V)^1.4`, reaching 25.12 at θ 360; power `P = 75.36 * V^-1.4`, from 75.36 to 3.00; exhaust `P = 1`. At θ 360 the pressure jumps from 25.12 to 75.36 at constant volume (combustion), and at θ 540 it drops from 3.00 to 1 (blowdown).
- Screen: `x = 150 + 73.636 * V`, `y = 1500 - 12.5 * P`.
- Axes (`s5.axes`): lines 3 px wide in `mute`, from (150, 1500) to (980, 1500) and from (150, 1500) to (150, 480).
- Trace: from frame 1290, the path of the point `(V(θ), P(θ))` from θ 0 to `θ(f)`, sampled once per frame and joined by straight segments, with the two jumps drawn as vertical segments. Width 6, round joins. Each segment takes the colour of its stroke: `fresh` for intake and compression, `burn` for power, `exhaust` for exhaust. Later segments draw over earlier ones. From frame 1530 the whole loop stays.
- Dot: circle of radius 14 in `accent` at the current point, frames 1290 to 1529.
- `s5.stroke` shows the stroke name, frames 1290 to 1529: changes at 1350, 1410 and 1470.
- `s5.eff`: 1 - 1/10^0.4 = 0.602, shown rounded as 60%.

## F10. The rev counter, S6

- `s6.gauge`: an arc centred at (540, 900), radius 300, 28 px wide, with butt ends. Angles run clockwise from 12 o'clock. The track runs from -120 to +120 in `card` from frame 1560. The fill runs from -120 to `-120 + 240 * rpm(f) / 7000` in `accent` from frame 1575.
- `rpm(f)`: 800 for frames 1575 to 1589; `round(800 + 2200 * outCubic((f - 1590) / 90))` for 1590 to 1679; 3000 from 1680.
- `s6.counter` shows `rpm(f)` with a comma as thousands separator: `800`, then the count, then `3,000`.
- The 0 and 7,000 marks label the arc ends. 7,000 is the scale's end, not a redline.

## F11. Pinned strings and sample frames

Every `text` and `label` in F5, the stroke names of F7 and F9, the chip labels, the plate numbers and the counter values are pinned strings. Rule T1 reads each at `first + 10`, the middle of its span and `last - 2`, with these exceptions:

- `s3.stroke` is read at frame `a + 15` of each stroke start `a`, and `s5.stroke` at `a + 30`.
- The counter reads `800` at 1580, and `3,000` at 1700, 1760 and 1797.
- S4 plates are read at frames 945, 1095 and 1245, when no cylinder is firing.

## F12. Smooth paths

Rule T5 measures four paths, each alone: the S2 Crankshaft label's plate centre (a circle), the S2 Piston label's plate centre (vertical), the S4 plate of cylinder 1 (both axes) and the S5 dot (both axes, excluding the frames 1410 and 1470 of the two jumps).
