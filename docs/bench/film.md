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
