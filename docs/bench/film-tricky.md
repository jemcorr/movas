# Tricky film: "Sand That Thinks"

## Treatment

A computer is a handful of sand that was taught to remember. The film follows that sand from dust to dream in nine scenes and ninety seconds, and every image in it is computed, like the thing it is about. The tone is awe, not lecture: few words, big light, and one crash.

1. **Sand.** Two thousand grains drift through warm darkness with depth of field. They glow red, then white, in a heat haze, and snap into a perfect lattice: order out of noise.
2. **The die.** The lattice burns away in a noise dissolve and becomes a chip seen from straight above. The camera dives and flies low down an avenue of towers. The towers are lit, the floor reflects them, and packets of light race along the streets. This is an analytic ray-traced city with fog and a reflective floor.
3. **The switch.** An iris opens on one transistor. Electrons wait in the source. The gate fires: 800 sparks burst, a shock ring spreads, the channel floods with current, and the giant 0 becomes 1.
4. **Logic.** A glass card with a backdrop blur slams in on a spring, so hard that it crosses the safe margin. It wires itself into a half adder, and the equation counts up to 1 + 1 = 10.
5. **The clock.** An oscilloscope inside a curved CRT, with scanlines, aperture grille and phosphor persistence. A square wave speeds up to three billion ticks a second and folds into a Lissajous knot.
6. **Rules.** An elementary cellular automaton, integer-exact, writes itself down the screen. Rule 30 makes chaos, then the view pulls back and Rule 110, the universal one, takes over the newest rows.
7. **The dream.** A six-fold kaleidoscope of domain-warped noise, with contour filaments and a glowing core. Every colour is arithmetic.
8. **The crash.** The dream freezes and tears. Bands slide, channels split, macroblocks rot, colours lose their bits. A riser climbs and peaks exactly on a hard cut to black. One beat of silence. A cursor. `rebooting`.
9. **Sand that thinks.** A CRT powers off and on again and shows the lattice. Memory lights up row by row with a boot chime. Then the grains break free and swirl around the title.

**The look.** Near-black void. Warm sand against electric cyan. Amber always means a 1. Violet and magenta live in the dream. Bloom wherever there is light, CRT physics wherever there is a screen. One typeface, Inter, in three weights.

**The sound.** A fully synthesized 90 s score in A minor at 120 BPM, with sidechain ducking written as a gain formula, a beat-repeat stutter at the crash, and one beat of true silence after the riser.

**Why it is hard.** Every scene uses a different rendering discipline, and every one is pinned to the pixel: ray traced 3D with a DDA grid walk, reflection and fog; per-pixel fbm domain warping; an integer cellular automaton seen through a zoom; a 2,000-grain field in three depth-of-field layers; an 800-spark burst with drag and gravity; a backdrop-blurred glass card on an underdamped spring; phosphor persistence over 8 past frames; barrel distortion; sub-frame motion blur inside a transition; a hash-seeded datamosh; and a score whose riser peak is placed to the sample.

## F1. Constants

```json
{
  "title": "Sand That Thinks",
  "width": 1080, "height": 1920, "fps": 30, "frames": 2700,
  "bpm": 120, "frames_per_beat": 15, "frames_per_bar": 60, "bars": 45,
  "audio_rate": 48000, "samples_per_frame": 1600, "samples": 4320000,
  "video": "H.264 High, yuv420p, BT.709 matrix, primaries and transfer, limited range, tagged in the stream", "audio": "AAC, 48 kHz, stereo",
  "loudness_target_lufs": -23.0, "loudness_tolerance_lu": 1.0, "true_peak_max_dbtp": -1.0,
  "safe_margin_px": 64,
  "scenes": {"S1": [0, 255], "S2": [240, 617], "S3": [600, 855], "S4": [840, 1159], "S5": [1140, 1453],
             "S6": [1440, 1755], "S7": [1740, 2051], "S8": [2040, 2297], "S9": [2280, 2699]},
  "transitions": {"X1": [240, 255], "X2": [600, 617], "X3": [840, 855], "X4": [1140, 1159],
                  "X5": [1440, 1453], "X6": [1740, 1755], "X7": [2040, 2051], "X8": [2280, 2297]},
  "parity_frames": [60, 135, 205, 247, 300, 450, 608, 700, 728, 847, 869, 1040,
                    1149, 1300, 1380, 1446, 1635, 1700, 1747, 1880, 2045, 2150, 2290, 2420]
}
```

Frame numbers count from 0. A span "first to last" includes both frames. Coordinates are pixels from the top-left corner of the 1080x1920 frame, x to the right and y down. Pixel `(px, py)` is the square `[px, px+1) x [py, py+1)`; its centre is `(px + 0.5, py + 0.5)`. Angles are in radians unless they carry a `°` sign. Times inside a scene use the scene clock `τ = f - first(S)`. Frame numbers in F1, in the F6 tables and in prose place scenes, rows and events on the film; the picture formulas themselves read only a scene clock `τ`, a transition clock `jj` (F16) or a text row's offset `f - a` (F2 rule 14), never the absolute film frame `f`.

## F2. Rules for the whole film

1. **Scenes and transitions.** A scene draws its own picture, the scene image `I_S(f)`, on every frame of its span. Scenes overlap only inside transitions. Transition `Xk` from scene A to scene B covers its span in F1; on those frames the output is the transition's formula (F16) applied to `I_A(f)` and `I_B(f)`, both computed at the same frame `f`, each at its own scene clock. On every other frame the output is the image of the one scene whose span holds `f`. `I_S(f)` is the scene's final buffer as real values, before the output clamp and rounding of rule 3; transitions read it unclamped, and only the transition's own output is clamped and rounded.
2. **Scene clock.** Every formula in a scene's section is a function of that scene's `τ`; text rows use their own offset `f - a` (rule 14) and transitions their own clock `jj` (F16). No picture formula names the absolute film frame `f`, so a scene drawn at the same `τ` is the same picture wherever the scene sits in the film. A scene's content does not depend on its own last frame: only its out-transition does.
3. **Colour values.** A colour is three channels in 0..1, the hex value divided by 255. All colour arithmetic (mixing, adding, multiplying, blending, blurring, shading, lighting) works directly on these encoded values. There is no linearisation, no gamma step, no tone mapping and no colour management anywhere, the 3D scene included. `c * k` multiplies each channel by the scalar `k`. `c + k` with a scalar `k` adds `k` to each channel. The output pixel is `round(255 * clamp(v, 0, 1))` per channel, with no dithering. Intermediate buffers hold unclamped real values unless a step says "clamp". The video stream encodes these RGB pixels as F1 states (BT.709 matrix, limited range, tagged); parity is judged on the decoded frame converted back to RGB with that matrix.
4. **Buffers and layers.** A scene buffer is opaque RGB and starts as the scene's background. A layer is an RGBA buffer with premultiplied alpha that starts transparent black. Rows and steps draw in the order written, first drawn first.
5. **Compositing ops.** For a source colour `s` with alpha `a` (after coverage) over a destination `d`:
   - `over`: `d' = s * a + d * (1 - a)`.
   - `add`: `d' = d + s * a`.
   - `screen`: `d' = 1 - (1 - d) * (1 - s * a)`.
   - Compositing a premultiplied layer `(P, A)` with `over`: `d' = P + d * (1 - A)`; with `add`: `d' = d + P`.
   - Drawing into a layer `(P, A)`: `over` sets `P' = s a + P (1 - a)`, `A' = a + A (1 - a)`; `add` sets `P' = P + s a`, `A' = min(1, A + a)`.
   - The op is `over` unless a row says otherwise.
6. **Shapes.** `rect x y w h` with optional corner radius `rN`; `circle cx cy r`; `line x0 y0 x1 y1 wN` with round caps; `polyline (x,y) -> (x,y) ... wN` with round caps and round joins, stroked as one path; `path` uses SVG path syntax (`M`, `L`, `Q`, `A`, `Z`) in absolute coordinates; `ring cx cy r wN` is a circle stroked with width N centred on radius r. Vector shapes and text are drawn with area-coverage anti-aliasing: a pixel's coverage is the area of the pixel square inside the shape. A stroke of a path is one region (overlaps inside one stroke do not add up). Fills are solid unless a row gives a gradient. Every stroke, `path` strokes included, has round caps and round joins. Each glyph of a text line is its own shape, composited `over` in pen order.
7. **Gradients.** `vgrad c0@y0 c1@y1` is `mix(c0, c1, clamp((y - y0) / (y1 - y0), 0, 1))` evaluated at the pixel centre. A radial gradient is written out where used.
8. **Per-pixel effects** (shaders, warps, dissolves, glitches) are evaluated once at each pixel centre, unless a section names other sample points. Where several samples are taken, the pixel is their plain mean.
9. **Bilinear sampling.** `sample(I, x, y)` reads image `I` at a real position: `x' = x - 0.5`, `y' = y - 0.5`, `i = floor(x')`, `j = floor(y')`, `a = x' - i`, `b = y' - j`; the result is the bilinear mix of pixels `(i, j)`, `(i+1, j)`, `(i, j+1)`, `(i+1, j+1)`, each index clamped to `0..1079` and `0..1919`. A section that says "black outside" returns `#000000` when `x < 0`, `x >= 1080`, `y < 0` or `y >= 1920`, before any clamping.
10. **Gaussian blur** `blur_σ(I)`: separable. Kernel `w_k = exp(-k^2 / (2 σ^2))` for integer `k` from `-K` to `K`, `K = ceil(3 σ)`, normalised to sum 1. Horizontal pass, then vertical pass. A tap outside the buffer reads the nearest edge pixel. A layer is blurred in premultiplied RGBA. `σ < 0.3` means no blur.
11. **Bloom** `bloom(θ, σ, g)`: on the scene buffer `I`, `B = blur_σ(max(0, I - θ) / (1 - θ))` per channel, then `I' = I + g * B`. Bloom acts on the buffer as it stands at that step.
12. **Vignette** `vignette(a, e0, e1)`: multiply the buffer by `1 - a * smoothstep(e0, e1, ρ)`, with `ρ = sqrt(((x - 540) / 540)^2 + ((y - 960) / 960)^2)` at the pixel centre.
13. **Text.** Inter 4.1 static TTF files only (`fonts/Inter-Regular.ttf` 400, `fonts/Inter-SemiBold.ttf` 600, `fonts/Inter-ExtraBold.ttf` 800). Default kerning and default OpenType features, no letter spacing, no synthetic bold. The `font` column reads weight/size/line height in px. Each line is one line box of the line height. The baseline sits at `top + (lineheight - (asc + desc) * size / upm) / 2 + asc * size / upm`, using the font's hhea ascender `asc`, descender `desc` (as a positive number) and units per em `upm`, which is the CSS half-leading model. All three Inter 4.1 files have `upm` 2048, `asc` 1984 and `desc` 494, so the baseline is `top + lineheight / 2 + 745 * size / 2048` (0.36376953125 · size). Position `L<x> T<y>` puts the left edge of the line's advance box at x and the top of the line box at y. `C<x> T<y>` centres the line's total advance width on x. A `|` in a text is a line break and is not drawn; the second line's box starts one line height lower. Glyph positions inside a line are the pen positions of the whole line shaped at once; per-word and per-character animations move glyphs from those positions and never reshape. Glyph outlines are unhinted and placed at the exact (unrounded) shaped pen positions.
14. **Text entrances and exits** (`a` is the row's first frame, `b` its last frame):
    - `cut`: drawn in its final state from `a`.
    - `rise`: word `w` (0-based, words split at spaces) has `t_w = (f - a - 4 w) / 10`, alpha `outCubic(t_w)` and a downward offset `28 * (1 - outCubic(t_w))` px.
    - `pop`: the whole line scales about the centre of its line box by `s = 1 + 0.25 * (1 - outCubic((f - a) / 8))`, with alpha `outCubic((f - a) / 4)`.
    - `decode`: character slot `j` (0-based over the string, spaces counted) is not drawn while `f < a + 0.75 j`; it shows a scramble glyph while `a + 0.75 j <= f < a + 6 + 1.5 j`; from `a + 6 + 1.5 j` it shows its own glyph. A space slot never draws anything. The scramble glyph is the character `"0123456789ABCDEF"[hash2(j, f - a, 0xDEC0) mod 16]` in the row's font, drawn in `cyan` at alpha 0.9 times every alpha factor the row's own glyphs get (row alpha, entrance, exit), with the same baseline, horizontally centred on the centre of the slot's own advance box.
    - `fade` exit: alpha is multiplied by `1 - smoothstep(-8, 0, f - b)`. `cut` exit: the row is drawn to `b` at full alpha.
15. **Text shadow** (rows marked `shadow`): just before the text, draw the same text with the same transforms and alpha, in `#000000` at opacity 0.55, offset by (0, 6) px, into its own layer; blur that layer with σ 10 and composite it `over`. For a `decode` row the shadow layer holds every glyph drawn on that frame, scramble glyphs included, each at its own alpha times 0.55. The (0, 6) offset is applied after the row's transforms (scale, word offsets), so it is always 6 px.
16. **Sound.** The rules of F5 apply. A sound at frame `f` starts at sample `f * 1600` unless its row gives a start sample.
17. **Precision.** Integer formulas (hashes, the PRNG, the cellular automaton, the counter, every `mod`, `floor` of an integer expression) are exact and must match bit for bit. Real formulas define exact real values; the reference evaluates them in IEEE 754 float64.
18. **No element is drawn before its first frame or after its last frame.** An element without a last frame lasts to the end of its scene.
19. **Conformance.** The formulas define a float64 reference. A build need not reproduce it bit for bit: it passes when the scorer's thresholds, fixed in the pre-registration, are met. Native primitives are allowed, for example a browser or canvas Gaussian blur, a backdrop blur, the platform's text rasteriser and anti-aliasing, and float32 GPU shaders, as long as the frames meet those thresholds. Integer formulas (hashes, the PRNG, the cellular automaton, the counter, every string) must still match exactly, because they decide what is drawn, not how smoothly.

## F3. Colours

```csv
name,hex,use
void,#05060A,background of most scenes and of empty space
black,#000000,the crash and the reboot terminal
paper,#F2F5FF,light text
mute,#7F8AA3,secondary text and wires at 0
sand,#E3B878,sand grains (lit)
sand_dark,#7A4E24,sand grains (shade)
sand_hot,#FFE9C4,white-hot grains and the "Melt it." line
ember,#FF7A1A,red-hot grains
silicon,#9FB2D9,the crystal lattice and its bonds
cyan,#38E8FF,"signal: electrons, chip pads, floor traces, dissolve edge, scramble glyphs"
blue,#2F6BFF,automaton code 2
violet,#7B5CFF,automaton code 3
magenta,#FF3D9A,automaton code 4 and glitch blocks
amber,#FFB020,"a logical 1: gate on, sparks, wires at 1, results"
lime,#B8FF3D,automaton code 7
red,#FF3344,the error bar
phosphor,#4DFF88,oscilloscope trace and scope text
term,#E8ECF5,terminal text and cursor
spark_hot,#FFF4E0,hot end of the spark colour range
fog,#0E1230,3D fog and horizon
horizon,#3A1E7A,3D horizon glow
packet,#E8FBFF,data packets on the 3D floor and dream filaments
```

Colours written as hex inside a section are literal values in the same encoding.

## F4. Functions

Every function below is exact as written. `dist(p, q)` is the Euclidean distance. `x mod m = x - m * floor(x / m)`, in `[0, m)` for `m > 0`. `frac(x) = x - floor(x)`. `round(x) = floor(x + 0.5)`. `clamp(x, lo, hi)`, default `0..1`. `mix(a, b, t) = a + (b - a) * t`, with `t` not clamped unless written. `smoothstep(e0, e1, x) = t^2 (3 - 2t)` with `t = clamp((x - e0) / (e1 - e0))`. `sign(x)` is -1, 0 or 1. `atan2(y, x)` returns `(-π, π]`. `Rot(α)(x, y) = (x cos α - y sin α, x sin α + y cos α)`.

### F4.1 Easing

Every `t` is clamped to `0..1` before use.

- `outCubic(t) = 1 - (1 - t)^3`
- `inOutCubic(t) = 4 t^3` for `t < 0.5`, else `1 - (2 - 2t)^3 / 2`
- Underdamped spring, the fraction of the distance still to travel at time `t` frames after release (1 at `t = 0`, with zero velocity, settling to 0):
  `spring(t; ζ, ω) = exp(-ζ ω t) * (cos(ω_d t) + (ζ / sqrt(1 - ζ^2)) * sin(ω_d t))`, `ω_d = ω sqrt(1 - ζ^2)`, for `t >= 0`.

### F4.2 Integer hash

All values are unsigned 32-bit integers. `*` is multiplication mod 2^32, `>>` is a logical shift, `^` is XOR. A signed integer argument enters as its two's-complement value mod 2^32 (so -1 is 4294967295).

```
hash32(x):
  x = x ^ (x >> 16)
  x = x * 0x7FEB352D
  x = x ^ (x >> 15)
  x = x * 0x846CA68B
  x = x ^ (x >> 16)
  return x

hash1(i, s)       = hash32(i ^ hash32(s))
hash2(i, j, s)    = hash32(i ^ hash32(j ^ hash32(s)))
hash3(i, j, k, s) = hash32(i ^ hash32(j ^ hash32(k ^ hash32(s))))
u01(h)            = h / 4294967296          (a real in [0, 1))
nzL(n)            = 2 * u01(hash32(n ^ 0x9E3779B9)) - 1
nzR(n)            = 2 * u01(hash32(n ^ 0x85EBCA6B)) - 1
```

In JavaScript, `*` is `Math.imul(a, b)` and the result is taken `>>> 0`. Test vectors: `hash32(1) = 1753845952`, `hash32(2) = 3507691905`, `hash32(123456789) = 2834422664`, `hash32(4294967295) = 1734902346`, `hash1(7, 0xF00D) = 1506631846`, `hash2(3, -1, 0xC0DE) = 132639609`, `hash3(1, 2, 3, 0xDEC0) = 3790729567`.

### F4.3 PRNG: mulberry32

State `s` is an unsigned 32-bit integer, set to the seed. Each draw:

```
next():
  s = (s + 0x6D2B79F5) mod 2^32
  t = s
  t = (t ^ (t >> 15)) * (t | 1)
  t = t ^ ((t + (t ^ (t >> 7)) * (t | 61)) mod 2^32)
  return (t ^ (t >> 14)) / 4294967296
```

This is the common JavaScript one-liner `a|=0; a=a+0x6D2B79F5|0; var t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296;`. Test vectors (first four draws, 10 decimals): seed 1001: 0.1411749786, 0.2674036080, 0.1110962653, 0.3328943625. Seed 2827: 0.3634076172, 0.2299557920, 0.3035412978, 0.6178881044. Seed 4242: 0.5467061335, 0.2786087892, 0.9312369172, 0.5072224664.

The film uses three generators, each created fresh with its seed and drawn in the order its section states: grains (seed 1001, F7), sparks (seed 2827, F9), electrons (seed 4242, F9).

### F4.4 Value noise and fbm

```
fade(t) = t^3 (t (6t - 15) + 10)
vnoise(x, y, seed):
  i = floor(x), j = floor(y), fx = x - i, fy = y - j
  a = u01(hash2(i, j, seed)),     b = u01(hash2(i + 1, j, seed))
  c = u01(hash2(i, j + 1, seed)), d = u01(hash2(i + 1, j + 1, seed))
  ux = fade(fx), uy = fade(fy)
  top = a + (b - a) ux, bottom = c + (d - c) ux
  return top + (bottom - top) uy        (a real in [0, 1))
```

`i` and `j` enter `hash2` as signed integers (F4.2). Test vectors: `vnoise(0.3, 0.7, 0xD5EA) = 0.5982033229817756`, `vnoise(-2.25, 5.5, 0x0D15) = 0.4677507987357785`.

Two sums are used:

- `fbm4(x, y) = (Σ_{o=0..3} 0.5^o * vnoise(2^o x + 3.7 o, 2^o y + 1.9 o, 0x0D15)) / 1.875`, a real in `[0, 1)`. Used by X1.
- `fbm5(x, y) = (Σ_{o=0..4} 0.5^o * (2 vnoise(2^o x + 19.1 o, 2^o y + 7.3 o, 0xD5EA) - 1)) / 1.9375`, a real in `(-1, 1)`. Used by S7. For a 2D point `v`, `fbm5(v)` means `fbm5(v_x, v_y)`.

## F5. Sound

### F5.1 The mix

The mix is the sum, sample by sample and channel by channel, of the music bed and every sound event, each multiplied by its level. There is no limiter, compressor, normaliser, pan law or gain stage beyond the levels written here. A sound event plays its whole file from its start sample, across cuts and scene ends; samples past 4,319,999 are dropped. Mono-looking assets are stereo files with equal channels and are mixed as stereo. 16-bit asset samples are read as `value / 32768`.

Any method may produce the mix, including rendering a mixed WAV with your own code and muxing it. The scorer checks the riser peak and every event onset on the decoded output, within a tolerance in samples that the scorer states; it compensates the AAC encoder's priming delay. The riser peak is checked as the riser's placement: the scorer aligns the decoded mix against `sfx/riser.wav` and reads where file sample 95,615 lands. It does not take the decoded mix's largest sample, because the riser's second-highest peak is within 1.4% of its highest and AAC can swap them.

The bed `music/tricky_bed.wav` is synthesized by F5.2 and plays at level **0.44** from sample 0. The synthesized effects of F5.3 and the asset effects of F5.4 are placed by the event table F5.5.

Loudness target: -23.0 LUFS integrated within 1.0 LU, true peak at or under -1.0 dBTP. The mix of this section, with the levels as written and the bed and synthesized sounds rendered in float64 and stored as 32-bit float, measures **-22.8 LUFS integrated and -4.7 dBTP** (ffmpeg 9.1 `ebur128=peak=true`).

### F5.2 The bed (synthesis)

Render once to a stereo 32-bit float WAV at 48 kHz with exactly 4,320,000 samples. `n` is the sample index from 0, `t = n / 48000` in seconds. Bar `b` (0 to 44) is `n` in `[96000 b, 96000 b + 96000)`. Its beats start at `96000 b + 24000 q` (`q` 0 to 3), its eighths at `96000 b + 12000 e` (`e` 0 to 7), its sixteenths at `96000 b + 6000 k` (`k` 0 to 15). `freq(m) = 440 * 2^((m - 69) / 12)` for a MIDI note `m`.

Each note below is a window that starts at sample `n0` and lasts `len` samples; inside it, `tl = (n - n0) / 48000`, and outside it the note is 0. Notes may overlap the next bar; they add up. All notes of all bars are summed into `M(n) = (ML, MR)`.

Chord of bar `b`, by `b mod 4`:

| `b mod 4` | chord | pad notes | bass | arp notes, index 0 to 3 |
|---|---|---|---|---|
| 0 | Am | 57, 60, 64 | 45 | 69, 72, 76, 81 |
| 1 | F | 57, 60, 65 | 41 | 69, 72, 77, 81 |
| 2 | C | 55, 60, 64 | 48 | 67, 72, 76, 79 |
| 3 | G | 55, 59, 62 | 43 | 67, 71, 74, 79 |

Arrangement. Each row gives the instrument factors `P` (pad), `B` (bass), `A` (arp), `K` (kick), `S` (snare), `H` (offbeat hat) and `H16` (sixteenth hat) for its bars:

| bars | frames | row | P | B | A | K | S | H | H16 |
|---|---|---|---|---|---|---|---|---|---|
| 0-1 | 0-119 | intro | 1.0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2-3 | 120-239 | intro_arp | 1.0 | 0 | 0.6 | 0 | 0 | 0 | 0 |
| 4-5 | 240-359 | driveA | 0.8 | 1 | 0.8 | 1 | 0 | 1 | 0 |
| 6-9 | 360-599 | drive | 0.8 | 1 | 0.8 | 1 | 1 | 1 | 0 |
| 10-11 | 600-719 | break | 1.0 | 0 | 0.5 | 0 | 0 | 0 | 1 |
| 12-28 | 720-1739 | full | 0.8 | 1 | 0.8 | 1 | 1 | 1 | 0 |
| 29-33 | 1740-2039 | dream | 1.0 | 1 | 1.0 | 1 | 1 | 1 | 0 |
| 34 | 2040-2099 | stutter | 0.8 | 1 | 0.8 | 1 | 1 | 1 | 0 |
| 35-37 | 2100-2279 | mute | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 38-39 | 2280-2399 | boot | 0.9 | 0 | 0 | 0 | 0 | 0 | 0 |
| 40-43 | 2400-2639 | full | 0.8 | 1 | 0.8 | 1 | 1 | 1 | 0 |
| 44 | 2640-2699 | outro | 1.0 | 0 | 0 | 0 | 0 | 0 | 0 |

An instrument with factor 0 in bar `b` plays no note that starts in bar `b`.

Sidechain duck, a gain over time: `duck(n) = 1 - 0.6 * exp(-tk / 0.10)` when the bar holding `n` has `K > 0`, with `tk = (n - nbeat) / 48000` and `nbeat` the start of the beat holding `n`; `duck(n) = 1` in bars with `K = 0`. The duck multiplies pad, bass and arp, at the sample `n` being written (a pad tail inside the next bar uses the next bar's duck).

Instruments (`f = freq(m)`):

- **Pad.** One window per bar with `P > 0`: `n0 = 96000 b`, `len = 115200` (2.4 s). `env = smoothstep(0, 0.30, tl) * (1 - smoothstep(2.0, 2.4, tl))`. For each pad note `m` of the bar's chord, with the note time `tl`:
  `ML += 0.060 P env duck(n) (sin(2π 0.997 f tl) + 0.25 sin(2π 2f tl) + 0.08 sin(2π 3f tl))`
  `MR += 0.060 P env duck(n) (sin(2π 1.003 f tl) + 0.25 sin(2π 2f tl + 0.5) + 0.08 sin(2π 3f tl + 1.0))`
- **Bass.** Eight windows per bar with `B > 0`: `n0 = 96000 b + 12000 e`, `len = 12000`, note `m = bass + [0, 0, 12, 0, 0, 12, 0, 12][e]`. `env = min(1, tl / 0.003) * exp(-tl / 0.16) * (1 - smoothstep(0.19, 0.25, tl))`. `v = 0.11 B env duck(n) * Σ_{h=1..6} sin(2π h f tl) / h`. `ML += v`, `MR += v`.
- **Arp.** Sixteen windows per bar with `A > 0`: `n0 = 96000 b + 6000 k`, `len = 14400`, note = arp note `[0, 1, 2, 3, 2, 1, 2, 3, 0, 1, 2, 3, 2, 3, 2, 1][k]` of the bar's chord. `env = min(1, tl / 0.002) * exp(-tl / 0.09)`. `v = 0.050 A duck(n) env (sin(2π f tl) + 0.3 sin(2π 2f tl) exp(-tl / 0.03))`. `ML += gL v`, `MR += gR v`, with `(gL, gR) = (1.0, 0.55)` for even `k` and `(0.55, 1.0)` for odd `k`.
- **Kick.** Four windows per bar with `K > 0`: `n0 = 96000 b + 24000 q`, `len = 21600`. `v = 0.40 K sin(2π (48 tl + 3.6 (1 - exp(-tl / 0.03)))) exp(-tl / 0.22) (1 - smoothstep(0.38, 0.45, tl))`, a sweep from 168 Hz to 48 Hz. `ML += v`, `MR += v`.
- **Snare.** Two windows per bar with `S > 0`, beats `q = 1` and `q = 3`: `n0 = 96000 b + 24000 q`, `len = 12000`. `g = 0.16 S (1 - smoothstep(0.20, 0.25, tl))`, `tone = 0.45 sin(2π 185 tl) exp(-tl / 0.04)`. `ML += g (0.55 nzL(r) exp(-tl / 0.06) + tone)`, `MR += g (0.55 nzR(r) exp(-tl / 0.06) + tone)`. `nzL` and `nzR` (F4.2) take the note's local sample index `r = n - n0`, so every snare hit is the same.
- **Hat.** In bars with `H = 1`, sixteenths `k` = 2, 6, 10, 14 with `amp = 1.0`. In bars with `H16 = 1`, all sixteenths, `amp = 1.0` for `k mod 4 = 2` and `0.6` otherwise. `n0 = 96000 b + 6000 k`, `len = 2400`. `e = 0.10 * 0.5 * amp * exp(-tl / 0.012)`. `ML += e (nzL(r) - nzL(r - 1))`, `MR += e (nzR(r) - nzR(r - 1))`, with the local index `r = n - n0` (at `r = 0`, `r - 1 = -1` enters as 4294967295, F4.2).

No bed formula reads the absolute sample index or the absolute time: every note uses its own `tl` or `r`, the duck uses the beat start, and the beat repeat and the fade below are placed by the bars of their rows. Moving a row or inserting a bar moves its sound with it.

Beat repeat in the bar `bs` of the `stutter` row (bar 34, the crash): for beats `q` = 1, 2, 3 of that bar, with `nq = 96000 bs + 24000 q` (3,288,000, 3,312,000, 3,336,000) and `Λ` = 6000, 3000, 1500 samples respectively, `bed(n) = M(nq + ((n - nq) mod Λ))` for `n` in `[nq, nq + 24000)`. Beat 0 of that bar and every other sample: `bed(n) = M(n)`. The repeat reads `M`, the bed before the repeat.

Fade over the bar `bo` of the `outro` row, the last bar (bar 44, 88.0 s to 90.0 s): `bed(n) = bed(n) * (1 - smoothstep(96000 bo, 96000 bo + 96000, n))` for all `n`.

The rendered bed has a sample peak of 0.6545 (before the mix level).

### F5.3 Synthesized effects

Render each once to a stereo 32-bit float WAV at 48 kHz. `r` is the sample index inside the effect, from 0, and `t = r / 48000`.

- `chime`, 144,000 samples: `x = (1 / 3.2) min(1, t / 0.005) Σ a (sin(2π f t) exp(-t / 1.2) + 0.2 sin(2π 2.76 f t) exp(-t / 0.3))` over `(m, a)` = (48, 1.0), (55, 0.7), (60, 0.6), (64, 0.5), (67, 0.4), `f = freq(m)`. Left = right = `x`.
- `bitcrush`, 25,600 samples: `j = floor(r / 1600)`, `f_j = 1760 * 2^(-j / 4)`, `ph = frac((f_j * r) / 48000)` (the product `f_j * r` first, then the division), `x = 0.5 s (1 - r / 25600)` with `s = 1` if `ph < 0.5`, else `s = -1` (a square wave with no zero case). Left = right = `x`.
- `burst`, 2,880 samples: left `0.8 nzL(r) exp(-t / 0.02)`, right `0.8 nzR(r) exp(-t / 0.02)`, with `nzL` and `nzR` taking the local index `r`.

### F5.4 Asset effects and the riser peak

Unchanged files from `sfx/`: `pop` (4,778 samples), `tick` (2,160), `click_a` (4,662), `click_b` (1,045), `impact` (31,132), `end_hit` (83,562), `whoosh` (28,800), `riser` (96,000). The `music/bed.wav` asset is not used.

**The riser peak.** The largest absolute sample value of `sfx/riser.wav` is 0.5930 (equal in both channels) at sample index **95,615** inside the file. The film plays the riser once, at level 0.50, starting at absolute sample **3,360,385** (frame 2100 plus 385 samples). Its peak therefore plays at absolute sample 3,456,000, which is the first sample of frame 2160, the hard cut to black in S8 (F14). The riser's last sample plays at 3,456,384. From 3,456,385 to 3,479,999 the mix is digital silence: the bed is muted in bars 35 to 37 and no event sounds until frame 2175. From frame 2150 to the cut no other sound plays (the last burst, at frame 2148, ends inside frame 2149), so the riser peak is also the largest sample of the mix from frame 2150 to frame 2174.

### F5.5 Sound events

`level` multiplies the file. `start` is the start sample; it is `frame * 1600` except for the riser.

```csv
id,frame,start,sound,level,cue
s1.melt,112,179200,impact,0.32,"""Melt it."" appears"
s1.gather,150,240000,whoosh,0.18,grains start to gather
s1.lock,225,360000,click_a,0.28,the lattice is complete
x1.sfx,240,384000,whoosh,0.28,X1 noise dissolve starts
s2.title,370,592000,tick,0.25,"""Print a city on it."" appears"
s2.decode,410,656000,click_b,0.25,"""Streets thinner than light."" starts to decode"
x2.sfx,600,960000,pop,0.38,X2 iris starts
s3.cap1,620,992000,tick,0.25,"""Teach it one trick."" appears"
s3.on,720,1152000,impact,0.60,the gate switches on and the sparks burst
s3.on_click,720,1152000,click_a,0.42,the gate switches on
s3.cap2,760,1216000,tick,0.25,"""Off, or on. Nothing else."" appears"
x3.sfx,840,1344000,click_b,0.42,X3 tile flip starts
s4.card,860,1376000,whoosh,0.25,the card is released on its spring
s4.a,990,1584000,tick,0.32,input A becomes 1
s4.b,1035,1656000,impact,0.35,"input B becomes 1, the sum reads 10"
x4.sfx,1140,1824000,whoosh,0.32,X4 zoom push starts
s5.cap,1170,1872000,tick,0.25,"""Give it a heartbeat."" appears"
s5.morph,1340,2144000,whoosh,0.21,the square wave starts to fold into the Lissajous figure
s5.count,1360,2176000,click_a,0.28,"the counter reaches 3,000,000,000"
x5.sfx,1440,2304000,click_a,0.35,X5 chromatic slide starts
s6.cap1,1460,2336000,tick,0.25,"""Simple rules."" appears"
s6.cap2,1620,2592000,tick,0.25,"""Endless worlds."" appears"
s6.rule,1686,2697600,click_b,0.35,the first Rule 110 row appears
x6.sfx,1740,2784000,bitcrush,0.18,X6 mosaic starts
s7.cap1,1770,2832000,tick,0.25,"""Then let it dream."" appears"
s7.cap2,1910,3056000,tick,0.25,"""Every colour here is arithmetic."" starts to decode"
x7.sfx,2040,3264000,impact,0.42,X7 band tear starts
s8.b01,2052,3283200,burst,0.21,glitch spike
s8.b02,2060,3296000,burst,0.21,glitch spike
s8.b03,2067,3307200,burst,0.21,glitch spike
s8.b04,2073,3316800,burst,0.21,glitch spike
s8.b05,2079,3326400,burst,0.21,glitch spike
s8.b06,2085,3336000,burst,0.21,glitch spike
s8.b07,2090,3344000,burst,0.21,glitch spike
s8.b08,2095,3352000,burst,0.21,glitch spike
s8.b09,2100,3360000,burst,0.21,glitch spike
s8.b10,2108,3372800,burst,0.21,glitch spike
s8.b11,2115,3384000,burst,0.21,glitch spike
s8.b12,2121,3393600,burst,0.21,glitch spike
s8.b13,2127,3403200,burst,0.21,glitch spike
s8.b14,2132,3411200,burst,0.21,glitch spike
s8.b15,2137,3419200,burst,0.21,glitch spike
s8.b16,2141,3425600,burst,0.21,glitch spike
s8.b17,2145,3432000,burst,0.21,glitch spike
s8.b18,2148,3436800,burst,0.21,glitch spike
s8.riser,2100,3360385,riser,0.50,peak at sample 3456000 = frame 2160 (the hard cut)
s8.cursor,2175,3480000,click_b,0.35,the cursor appears
s8.k1,2220,3552000,tick,0.21,typed r
s8.k2,2224,3558400,tick,0.21,typed e
s8.k3,2228,3564800,tick,0.21,typed b
s8.k4,2232,3571200,tick,0.21,typed o
s8.k5,2236,3577600,tick,0.21,typed o
s8.k6,2240,3584000,tick,0.21,typed t
s8.k7,2244,3590400,tick,0.21,typed i
s8.k8,2248,3596800,tick,0.21,typed n
s8.k9,2252,3603200,tick,0.21,typed g
x8.sfx,2280,3648000,pop,0.35,X8 CRT power cycle starts
s9.chime,2298,3676800,chime,0.25,the boot chime
s9.title,2400,3840000,end_hit,0.63,the title starts to decode and the grains break free
s9.sub,2490,3984000,tick,0.21,"""Every frame of this film was computed."" appears"
```

The glitch spikes of F14 fall on 22 frames; the first 18 of them carry a `burst`. The last four spikes (2151, 2154, 2156, 2158; S8 τ 111, 114, 116, 118) are silent so that the riser rises alone into the cut.

## F6. Timeline and text rows

| scene | frames | bars | own picture alone | in | out | name |
|---|---|---|---|---|---|---|
| S1 | 0-255 | 0-3 | 0-239 | | X1 | Sand |
| S2 | 240-617 | 4-9 | 256-599 | X1 | X2 | The die (the 3D scene) |
| S3 | 600-855 | 10-13 | 618-839 | X2 | X3 | The switch |
| S4 | 840-1159 | 14-18 | 856-1139 | X3 | X4 | Logic |
| S5 | 1140-1453 | 19-23 | 1160-1439 | X4 | X5 | The clock |
| S6 | 1440-1755 | 24-28 | 1454-1739 | X5 | X6 | Rules |
| S7 | 1740-2051 | 29-33 | 1756-2039 | X6 | X7 | The dream |
| S8 | 2040-2297 | 34-37 | 2052-2279 | X7 | X8 | The crash |
| S9 | 2280-2699 | 38-44 | 2298-2699 | X8 | | Sand that thinks |

| transition | from, to | frames | length | effect | sound on its first frame |
|---|---|---|---|---|---|
| X1 | S1, S2 | 240-255 | 16 | noise dissolve with a burning edge | `whoosh` |
| X2 | S2, S3 | 600-617 | 18 | iris opening with a glowing ring | `pop` |
| X3 | S3, S4 | 840-855 | 16 | tile flip in a diagonal wave | `click_b` |
| X4 | S4, S5 | 1140-1159 | 20 | zoom push with 8-sample motion blur | `whoosh` |
| X5 | S5, S6 | 1440-1453 | 14 | chromatic slide | `click_a` |
| X6 | S6, S7 | 1740-1755 | 16 | mosaic dissolve | `bitcrush` |
| X7 | S7, S8 | 2040-2051 | 12 | band tear | `impact` |
| X8 | S8, S9 | 2280-2297 | 18 | CRT power cycle | `pop` |

In the base film every transition starts on a bar line; a note may move a transition off the bar grid (C5 does, F18), and that is allowed. A scene's out-transition starts at its last frame minus the transition length plus one.

Text rows. `read` lists frames where the row is fully settled and at full alpha. Positions marked `card` are relative to the S4 card's top-left corner (F10). Rows of S5 are drawn into the scope image and so pass through the CRT warp (F11).

```csv
id,scene,first,last,text,font,colour,position,entrance,exit,shadow,read
s1.t1,S1,24,104,Take a handful of sand.,600/64/76,paper,C540 T1660,rise,fade,yes,"52, 73, 94"
s1.t2,S1,112,164,Melt it.,800/120/132,sand_hot,C540 T1620,pop,fade,yes,"122, 138, 154"
s1.t3,S1,180,255,Grow a crystal.,600/64/76,paper,C540 T1660,rise,cut,yes,"200, 220, 239"
s2.t1,S2,370,470,Print a city on it.,800/80/92,paper,C540 T260,rise,fade,yes,"398, 429, 460"
s2.t2,S2,410,590,Streets thinner than light.,600/52/64,cyan,C540 T1660,decode,fade,yes,"457, 518, 580"
s3.n0,S3,600,719,0,800/360/360,mute,C540 T240,cut,cut,no,"620, 670, 717"
s3.n1,S3,720,855,1,800/360/360,paper,C540 T240,section F9,cut,no,"732, 785, 839"
s3.src,S3,600,855,SOURCE,600/30/36,mute,C280 T1240,cut,cut,no,"620, 780, 839"
s3.drn,S3,600,855,DRAIN,600/30/36,mute,C800 T1240,cut,cut,no,"620, 780, 839"
s3.gate,S3,600,855,GATE,600/30/36,mute,C540 T700,cut,cut,no,"620, 780, 839"
s3.t1,S3,620,710,Teach it one trick.,600/56/68,paper,C540 T1640,rise,fade,yes,"644, 672, 700"
s3.t2,S3,760,845,"Off, or on. Nothing else.",600/52/64,paper,C540 T1640,rise,fade,yes,"788, 811, 835"
s4.eq,S4,900,1159,section F10,800/120/132,paper and amber,card C452 T56,section F10,cut,no,"960, 1010, 1100"
s4.sub,S4,900,1159,A half adder: two gates.,400/40/52,mute,card C452 T210,cut,cut,no,"910, 1020, 1139"
s4.la,S4,910,1159,A,800/56/64,paper,card C70 T468,cut,cut,no,"920, 1020, 1139"
s4.lb,S4,910,1159,B,800/56/64,paper,card C70 T728,cut,cut,no,"920, 1020, 1139"
s4.lxor,S4,910,1159,XOR,600/34/40,mute,card C470 T592,cut,cut,no,"920, 1020, 1139"
s4.land,S4,910,1159,AND,600/34/40,mute,card C470 T832,cut,cut,no,"920, 1020, 1139"
s4.lsum,S4,910,1159,SUM,600/34/40,mute,card L712 T480,cut,cut,no,"920, 1020, 1139"
s4.lcar,S4,910,1159,CARRY,600/34/40,mute,card L712 T720,cut,cut,no,"920, 1020, 1139"
s4.va,S4,910,1159,section F10,800/44/52,section F10,card C140 T474,cut,cut,no,"960, 1010, 1100"
s4.vb,S4,910,1159,section F10,800/44/52,section F10,card C140 T734,cut,cut,no,"960, 1010, 1100"
s4.vsum,S4,910,1159,section F10,800/56/64,section F10,card C860 T468,cut,cut,no,"960, 1010, 1100"
s4.vcar,S4,910,1159,section F10,800/56/64,section F10,card C860 T708,cut,cut,no,"960, 1010, 1100"
s4.t1,S4,880,1000,Wire the tricks together.,600/56/68,paper,C540 T1590,rise,fade,yes,"904, 947, 990"
s4.t2,S4,1040,1135,Now it can count.,600/56/68,paper,C540 T1590,rise,fade,yes,"1064, 1095, 1125"
s5.t1,S5,1170,1300,Give it a heartbeat.,600/60/72,phosphor,C540 T200,rise,fade,no,"1194, 1243, 1290"
s5.count,S5,1200,1453,section F11,800/104/116,phosphor,C540 T1480,cut,cut,no,"1200, 1300, 1430"
s5.unit,S5,1200,1453,ticks every second,400/44/56,phosphor at alpha 0.7,C540 T1610,cut,cut,no,"1210, 1300, 1430"
s6.r30,S6,1440,1685,RULE 30,800/44/52,paper,L92 T120,cut,cut,no,"1460, 1560, 1675"
s6.r110,S6,1686,1755,RULE 110,800/44/52,paper,L92 T120,decode,cut,no,"1705, 1720, 1739"
s6.t1,S6,1460,1590,Simple rules.,800/96/108,paper,C540 T1640,rise,fade,yes,"1476, 1529, 1580"
s6.t2,S6,1620,1745,Endless worlds.,800/96/108,paper,C540 T1640,rise,fade,yes,"1636, 1685, 1735"
s7.t1,S7,1770,1890,Then let it dream.,800/88/100,paper,C540 T1620,rise,fade,yes,"1794, 1837, 1880"
s7.t2,S7,1910,2035,Every colour here is arithmetic.,600/48/60,paper,C540 T1640,decode,fade,yes,"1965, 1995, 2025"
s8.hex,S8,2070,2159,section F14,400/34/42,term at alpha 0.85,section F14,cut,cut,no,"2070, 2115, 2159"
s8.err,S8,2110,2159,FATAL: STACK OVERFLOW,800/64/76,paper,section F14,cut,cut,no,"2120, 2135, 2149"
s8.type,S8,2220,2297,rebooting,600/56/68,term,L100 T900,section F14,cut,no,"2256, 2265, 2279"
s9.t1,S9,2400,2699,Sand that,800/160/160,paper,C540 T740,decode,cut,yes,"2420, 2525, 2630"
s9.t2,S9,2410,2699,thinks.,800/160/160,amber,C540 T900,decode,cut,yes,"2427, 2528, 2630"
s9.t3,S9,2490,2699,Every frame of this film was computed.,400/40/52,mute,C540 T1110,rise,cut,yes,"2526, 2578, 2630"
```

Every text above fits inside x 64 to 1016 on every frame where it is settled (measured with the pinned font: the widest is `s8.err` at 833 px, then the counter `3,000,000,000` at 808 px; `s9.t1` is 757 px). Card texts fit inside the card with 20 px or more to spare.

## F7. S1, Sand (frames 0-255, τ = f)

### F7.1 The grains

2,000 grains, index `i` from 0 to 1999. Draws from mulberry32 seed 1001: five per grain, grain 0 first, in the order `u0, u1, u2, u3, u4` (10,000 draws). The same grains, with the same draws, return in S9.

- Start point `X0 = -80 + 1240 u0`, `Y0 = -80 + 2080 u1`.
- Depth `d = u2` (0 near, 1 far). Phase `φ = 2π u3`. Tone `k = u4`.
- Lattice cell: `col = i mod 40`, `row = floor(i / 40)` (0 to 49). Lattice point `Lp = (540 + 24 (col - 19.5), 960 + 24 (row - 24.5))`, so the lattice spans x 72 to 1008 and y 372 to 1548.

Swirl position for a swirl clock `g` (S1 uses `g = τ` of S1; S9 uses `g = τ + 165` with τ of S9):

```
ω   = 0.0030 + 0.0045 (1 - d)                 (radians per frame)
s   = 1 + 0.035 sin(2π g / 120 + φ)
P_swirl(i, g) = (540, 960) + s * Rot(ω g)(X0 - 540, Y0 - 960)
                + (7 sin(0.050 g + φ), 7 cos(0.043 g + 1.7 φ))
```

Gathering (S1): `e_i(τ) = inOutCubic((τ - 150 - 0.6 row) / 45)`, from 0 to 1; grain row 0 starts at τ 150 and row 49 finishes at τ 224.4. Position `P_i(τ) = mix(P_swirl(i, τ), Lp, e_i(τ))`. Radius `r_i(τ) = mix(1.2 + 3.4 (1 - d)^2, 3.0, e_i(τ))`.

Colour of grain `i` at scene clock `τ` (S1):

```
base   = mix(sand, sand_dark, 0.7 k)
tw(g)  = 0.25 + 0.75 sqrt(1 - d) (0.6 + 0.4 sin(φ + 0.11 g))      (twinkle)
cold(g)= base * tw(g)
h      = smoothstep(100, 160, τ)                                  (heat)
hot    = mix(ember, sand_hot, smoothstep(130, 175, τ))
heat   = mix(cold(τ), hot * (0.75 + 0.25 tw(τ)), h)
c      = smoothstep(190, 235, τ)                                  (cooling to silicon)
sh     = max(0, 1 - |col + row - 1.6 (τ - 200)| / 6)              (diagonal glint)
colour = clamp(mix(heat, silicon, c) + 0.55 c sh)
```

### F7.2 Draw steps

1. Background: radial gradient, `q = clamp(dist((x, y), (540, 860)) / 1500)`, colour `mix(#1C130A, void, q^2 (3 - 2q))`.
2. Three depth layers, each a layer of F2 rule 4: **F** holds grains with `d >= 0.7`, **M** grains with `0.2 <= d < 0.7`, **N** grains with `d < 0.2`. Into **M** first, the bonds: a line of width 1.5 in `silicon` at alpha `0.35 c(τ)` from `P_a` to `P_b` for every lattice neighbour pair, all right neighbours first (`b = a + 1` where `col_a < 39`, by ascending `a`), then all down neighbours (`b = a + 40` where `row_a < 49`, by ascending `a`); 1,950 + 1,960 = 3,910 lines. Then each layer gets its grains by ascending `i`: a filled circle at `P_i(τ)`, radius `r_i(τ)`, colour `colour_i(τ)`, alpha 1, `over` inside the layer.
3. Depth of field: `D(τ) = 1 - inOutCubic((τ - 150) / 75)`. Blur layer **F** with σ `2.0 D(τ)` and layer **N** with σ `5.0 D(τ)`; layer **M** is not blurred. Composite **F**, then **M**, then **N** onto the background with `add`.
4. `bloom(0.55, 10, 0.9)`.
5. Heat haze: resample the whole buffer, `I'(x, y) = sample(I, x + A(τ) sin(0.045 y + 0.35 τ), y)` at pixel centres, with `A(τ) = 6 smoothstep(100, 140, τ) (1 - smoothstep(175, 215, τ))`. Where `A(τ) = 0` the buffer is unchanged.
6. `vignette(0.45, 0.55, 1.25)`.
7. Texts `s1.t1`, `s1.t2`, `s1.t3` (F6), each with its shadow.

The picture: frames 0 to 99, cold sand drifting in a slow clockwise vortex with near grains soft and big. 100 to 175, the grains go red, then white, and the air shimmers. 150 to 225, they gather row by row into the lattice and come into focus. 190 to 239, the lattice cools to silicon blue, its bonds appear, and a glint runs diagonally across it.

## F8. S2, The die (frames 240-617, τ = f - 240), the 3D scene

A ray-traced chip city. One primary ray per pixel through the pixel centre, one reflection ray for floor hits, no other rays. All geometry is analytic: a floor plane and axis-aligned boxes on a unit grid.

### F8.1 World

Units are abstract, Y up. The floor is the plane `y = 0`. Cell `(i, k)`, for integers `i` and `k`, is the square `[i, i+1] x [k, k+1]` in x and z. A cell holds at most one block, the box `x in [i + 0.12, i + 0.88]`, `z in [k + 0.12, k + 0.88]`, `y in [0, H(i, k)]`, when `H(i, k) > 0`.

```
H(i, k):
  if i == 0: return 0                                     (the avenue)
  u = u01(hash2(i, k, 0xC0DE))
  if u < 0.12: return 0                                   (an empty lot)
  return 0.20 + 2.40 * ((u - 0.12) / 0.88)^2.2            (0.20 to 2.60)
class(i, k): v = u01(hash2(i, k, 0xBEEF))
  silicon if v < 0.72, pad if 0.72 <= v < 0.90, core if v >= 0.90
```

The avenue keeps x from -0.12 to 1.12 free of blocks for every `k`; the floor grid lines x = 0 and x = 1 (F8.4) run along it.

### F8.2 Camera

For `τ` from 0 (the formulas hold for any `τ >= 0`, see F18 hook 2):

```
z_c(τ) = -2.0 + 0.075 τ
y_c(τ) = 0.45 + 8.55 (1 - inOutCubic(τ / 120))                for τ < 120
       = 0.45 + 0.04 (1 - cos(2π (τ - 120) / 120))            for τ >= 120
x_c(τ) = 0.5 + 0.12 sin(2π τ / 240) smoothstep(60, 140, τ)
β(τ)   = -88° + 83° inOutCubic(τ / 120)                       for τ < 120   (pitch)
       = -5° + 0.75° (1 - cos(2π (τ - 120) / 240))            for τ >= 120
ρ(τ)   = -4° sin(2π τ / 240) smoothstep(60, 140, τ)                          (roll)
```

Basis: `F = (0, sin β, cos β)`, `R0 = (1, 0, 0)`, `U0 = (0, cos β, -sin β)`, `R = cos ρ R0 + sin ρ U0`, `U = -sin ρ R0 + cos ρ U0`. Focal length `foc = 960 / tan(40°) = 1144.083` px (vertical field of view 80°). The ray for pixel `(px, py)` starts at `o = (x_c, y_c, z_c)` with direction `d = normalize(F + a R - b U)`, `a = (px + 0.5 - 540) / foc`, `b = (py + 0.5 - 960) / foc`.

At `τ = 0` the camera hangs 9 units above the avenue, looking almost straight down at the die. By `τ = 120` it has dived to 0.45 units, far below the tower tops, looking 5° down the avenue, and from there it flies forward through the canyon, weaving and banking gently. The camera's x stays between 0.38 and 0.62, at least 0.5 units from every block.

### F8.3 Ray cast

`trace(o, d, t_lim)` returns the first block hit, or none:

1. Start in cell `i = floor(o_x)`, `k = floor(o_z)`.
2. Grid walk (Amanatides-Woo): `sx = sign(d_x)`, `tDx = 1 / |d_x|`, `tMx = ((i + 1 - o_x) if d_x > 0 else (o_x - i)) / |d_x|`; the same for z with `k`. If `|d_x| < 1e-9`, `tMx = tDx = ∞`; the same for z.
3. Repeat at most 96 times: if `H(i, k) > 0`, intersect the block by the slab method. For each axis with `|d| >= 1e-9`, `t1 = (lo - o) / d`, `t2 = (hi - o) / d`; for an axis with `|d| < 1e-9`, the interval is all reals if `lo <= o <= hi`, else empty. `tn = max of the per-axis minima`, `tf = min of the per-axis maxima`. It is a hit if `tn <= tf`, `tn > 0` and `tn <= t_lim`; return it with the cell, `t = tn`, and the face normal of the axis that gave `tn` (ties: y before x before z), pointing against `d`. Otherwise, let `t_next = min(tMx, tMz)`; if `t_next > t_lim`, stop with none. Step: if `tMx <= tMz`, `i += sx`, `tMx += tDx`; else `k += sz`, `tMz += tDz`.
4. After 96 cells, stop with none.

Primary ray: `t_floor = -o_y / d_y` if `d_y < 0`, else `∞`. `t_lim = min(t_floor, 40)`. Cast `trace(o, d, t_lim)`. A block hit is shaded as a block. Otherwise, if `t_floor <= 40`, the ray hits the floor at `p = o + t_floor d`. Otherwise it sees the sky.

### F8.4 Shading

`L = (-0.50065, 0.75098, 0.43056)` (the unit vector of (-0.5, 0.75, 0.43)), ambient `Am = 0.16`, `diff(n) = Am + (1 - Am) max(0, n · L)`. `p` is the hit point, `t` its distance along the ray, `τ` the scene clock.

Block faces, by the cell's class:

| class | base | emissive on top `Et` | rim colour `Er` |
|---|---|---|---|
| silicon | #1C2742 | 0 | 0 |
| pad | #10303E | `cyan * (0.55 + 0.45 (0.5 + 0.5 sin(2π (τ / 30 + 7 v))))` | `cyan` |
| core | #3A2612 | `amber * 0.85` | `amber` |

- Top face (`n = (0, 1, 0)`): local `aa = (p_x - i - 0.12) / 0.76`, `bb = (p_z - k - 0.12) / 0.76`. Micro grid `δa = |frac(6 aa + 0.5) - 0.5|`, `δb = |frac(6 bb + 0.5) - 0.5|`, `ln = max(1 - smoothstep(0.04, 0.09, δa), 1 - smoothstep(0.04, 0.09, δb))`. Colour `base * diff(n) + Et + 0.10 ln (1 - smoothstep(4, 14, t)) * silicon`.
- Side faces: `along = (p_z - k - 0.12) / 0.76` on faces whose normal is along x, `(p_x - i - 0.12) / 0.76` on faces whose normal is along z. Window strips `wy = |frac(8 p_y + 0.5) - 0.5|`, `wa = |frac(4 along + 0.5) - 0.5|`, `win = (1 - smoothstep(0.06, 0.12, wy)) * smoothstep(0.10, 0.16, wa)`. Window colour `Ew = silicon * 0.14` for silicon towers and `Er * 0.30` for pad and core towers. Colour `base * diff(n) * (0.40 + 0.60 p_y / H) + 0.25 Er * (1 - smoothstep(0, 0.06, H - p_y)) + Ew * win * (1 - smoothstep(4, 16, t))`: lit window strips every 1/8 unit of height, and a glowing rim along the top edge of pad and core towers.
- Floor (`n = (0, 1, 0)`): `lx = 1 - smoothstep(0.012, 0.028, |p_x - round(p_x)|)`, `lz = 1 - smoothstep(0.012, 0.028, |p_z - round(p_z)|)`, `fd = 1 - smoothstep(6, 26, t)`. Packets run along the x lines: `ph = frac(0.25 p_z - 0.045 τ + u01(hash1(round(p_x), 0xF00D)))`, `pk = smoothstep(0.80, 0.97, ph) (1 - smoothstep(0.97, 1.0, ph))`. Colour `#070B16 * diff(n) + cyan * (0.30 lx + 0.22 lz) fd + packet * 1.1 pk lx (1 - smoothstep(10, 34, t)) + 0.55 refl`.
- Reflection `refl`: cast `trace(p + (0, 0.0001, 0), r, 40 - t_floor)` with `r = (d_x, -d_y, d_z)`. A block hit is shaded as above (no further reflection) and fogged by its own distance `t_r`: `mix(c_r, fog, fogA(t_r)) + fogA(t_r) glow(r_y)`. In that block shading, `t` is `t_r`, the distance along the reflected ray. No hit: `sky(r)`.

Fog and sky:

```
fogA(t)  = max(1 - exp(-0.07 t), smoothstep(26, 40, t))
glow(y)  = horizon * 0.6 * exp(-(y / 0.08)^2)
sky(d)   = mix(fog, void, smoothstep(0, 0.45, max(d_y, 0))) + glow(d_y)
```

A primary block or floor hit at distance `t` gets `mix(c, fog, fogA(t)) + fogA(t) glow(d_y)`. A primary ray that sees the sky gets `sky(d)`.

### F8.5 Draw steps

1. The ray-traced image (F8.3, F8.4) is the background.
2. `bloom(0.62, 14, 0.8)`.
3. `vignette(0.35, 0.6, 1.3)`.
4. Texts `s2.t1` and `s2.t2`, each with its shadow.

## F9. S3, The switch (frames 600-855, τ = f - 600)

A transistor in cross-section. The gate switches on at `τ = 120`, frame 720, the downbeat of bar 12. `on(τ) = outCubic((τ - 120) / 8)` (0 before frame 720). `G(τ) = mix(#3A4258, amber, on(τ))` is the gate colour.

### F9.1 Draw steps

1. Background `void`. Dot grid: circles of radius 1.5 in #161D30 at `(20 + 40 m, 20 + 40 n)` for `m` 0 to 26 and `n` 0 to 47.
2. Substrate: `rect 90 1060 900 440 r28`, fill `vgrad #2A1F5C@1060 #120D2E@1500`.
3. Source well `rect 150 1060 260 150 r24` and drain well `rect 670 1060 260 150 r24`, fill #1F4FD1.
4. Channel `rect 410 1060 260 30`, colour `cyan * (0.75 + 0.25 sin(2π ((x - 410) / 65 - τ / 10)))` per pixel, alpha `0.85 smoothstep(120, 150, τ)`.
5. Oxide `rect 380 1034 320 26`, fill #C9D3E8 at alpha 0.85.
6. Gate `rect 380 900 320 134 r12`, fill `G(τ)`. Gate lead `line 540 900 540 790 w8` in `G(τ)`. Terminal `circle 540 770 20` in `G(τ)`.
7. Labels `s3.src`, `s3.drn`, `s3.gate`.
8. Electrons, a layer composited with `add`, then the layer blurred with σ 6 is added once more (`add`).
9. The numeral: `s3.n0` for `τ < 120`. From `τ = 120`, `s3.n1`: its glow first (the text in `amber`, blurred with σ 24, composited with `add`), then the text in `paper` over it; both scale about (540, 420), the centre of the line box, by `1 + 0.18 (1 - outCubic((τ - 120) / 10))`.
10. Shock ring, `τ` 120 to 143, `t = τ - 120`: `ring 540 967 (40 + 18 t) w(6 (1 - t / 24))` in `amber` at alpha `1 - t / 24`, `add`.
11. Sparks (F9.3), a layer composited with `add`, then the layer blurred with σ 8 is added once more (`add`).
12. Flash, `τ` 120 to 125: the whole frame `add` `#FFFFFF` at alpha `0.5 (1 - (τ - 120) / 6)`.
13. `bloom(0.6, 12, 0.8)`.
14. Texts `s3.t1`, `s3.t2`, each with its shadow.

### F9.2 Electrons

140 electrons, index `e` 0 to 139. Draws from mulberry32 seed 4242, four per electron, electron 0 first, in the order `a, b, c, φ` (560 draws).

- Rest position in the source well: `W = (170 + 220 a, 1080 + 110 b) + 5 (sin(0.31 τ + 2π c), cos(0.27 τ + 2π c))`.
- Path, a polyline (280, 1120) -> (420, 1075) -> (660, 1075) -> (800, 1120), segment lengths 147.054, 240, 147.054, total `Λ = 534.109`. `path(s)` is the point at arclength `s Λ`.
- Flow: `w(τ) = 0` for `τ < 120`; `w(τ) = 0.018 (t - 12 (1 - exp(-t / 12)))` with `t = τ - 120`. `s = frac(φ + w(τ))`.
- `m = smoothstep(120, 136, τ)`. Position `mix(W, path(s), m)`. Alpha `mix(1, smoothstep(0, 0.06, s) (1 - smoothstep(0.94, 1, s)), m)`. Colour `cyan * (0.5 + 0.5 m)`.
- Each electron is a filled circle of radius 5, by ascending `e`, `over` inside its layer.

### F9.3 The spark burst (hook 3)

**800 sparks**, index `j` 0 to 799, born at frame 720 at the gate centre (540, 967). Draws from mulberry32 seed 2827, **six per spark, spark 0 first**, in the order `u0, u1, u2, u3, u4, u5` (4,800 draws). Spark `j` uses draws `6j + 1` to `6j + 6`, so a burst of `N` sparks is always sparks 0 to `N - 1` of this sequence.

```
θ  = 2π u0                         direction
v0 = 4 + 26 u1^2                   launch speed, px per frame
Ls = 36 + 54 u2                    life, frames
rs = 1.5 + 3.5 u3                  radius, px
cs = mix(amber, spark_hot, u4)     colour
ψ  = 2π u5                         flicker phase
kd = 0.06                          drag per frame
Gv = 0.18                          gravity, px per frame^2
D(t)  = (v0 / kd) (1 - exp(-kd t))
P(t)  = (540 + D(t) cos θ, 967 + D(t) sin θ + 0.5 Gv t^2)
```

At scene clock `τ`, the spark's age is `t = τ - 120` (frame 720 is `t = 0`). It is drawn while `0 <= t <= Ls`: `line P(max(0, t - 1.5)) -> P(t)` with round caps, width `2 rs sqrt(1 - t / Ls)`, colour `cs * (0.75 + 0.25 sin(0.9 t + ψ))`, alpha `(1 - t / Ls)^2`, `add` inside the spark layer. At `t = 0` the line has zero length and draws a dot. Sparks are drawn by ascending `j`. The last spark dies by frame 810.

## F10. S4, Logic (frames 840-1159, τ = f - 840)

### F10.1 Binary rain (background)

Background `void`. 18 columns, `c` 0 to 17, centred at `x_c = 30 + 60 c`. Per column: speed `vc = 1.5 + 3.5 u01(hash1(c, 0xA11))` px per frame, offset `oc = 1920 u01(hash1(c, 0xA12))`. 35 slots per column, `n` 0 to 34. For slot `n`: `Y = n * 56 + oc + vc τ`, cycle `m = floor(Y / 1960)`, top `y = (Y mod 1960) - 40`. The slot shows the glyph `1` if `hash2(c, n + 35 m, 0xA13)` is odd, else `0`, in font 600/40/48 at `C x_c T y`, colour `#2A4C8F * (0.25 + 0.75 u01(hash2(c, n + 35 m, 0xA14)))`. Slots draw by ascending `c`, then `n`.

### F10.2 The card (hook 4)

A glass card 904 x 980 px with corner radius 40. Its top edge is at y 470. Its left edge follows a spring released at `τ = 20` (frame 860):

```
x_left(τ) = 88 + 1092 * spring(τ - 20; ζ = 0.70, ω = 0.50)      for τ >= 20
```

`ω` is in radians per frame, `ω_d = 0.357071`. The card is not drawn before `τ = 20`; at `τ = 20` it is at x 1180, fully off the right edge. It comes to rest with its left edge at 88 and its right edge at 992, 88 px from each side. On its way it overshoots to the left:

| frame | τ - 20 | x_left | past the 64 px margin |
|---|---|---|---|
| 867 | 7 | 67.850 | inside by 3.850 |
| **868** | 8 | 42.576 | **21.424** |
| **869** | 9 | 38.025 | **25.975** |
| **870** | 10 | 44.566 | **19.434** |
| **871** | 11 | 55.463 | **8.537** |
| 872 | 12 | 66.604 | inside by 2.604 |
| 878 | 18 | 90.267 | the second, rightward overshoot peak: 2.267 px right of rest |

So the card's left edge is closer than 64 px to the frame's left edge on exactly 4 frames, 868 to 871, by 21.4, 26.0, 19.4 and 8.5 px. This is on purpose. From frame 867 on, its right edge is never closer than 88 - 2.267 = 85.733 px to the right side (frame 878).

Card drawing, in order, at the card's position on that frame:

1. Drop shadow: the card's rounded rectangle in `#000000` at alpha 0.5, offset (0, 24), in its own layer blurred with σ 30, `over`.
2. Glass: inside the rounded rectangle, the pixel becomes `0.45 * blur_18(J) + 0.55 * #141C33 + 0.035`, where `J` is the S4 buffer after the binary rain (and the shadow), and `blur_18(J)` is taken at the same pixel. Edge coverage mixes this over the buffer.
3. Top sheen: inside the card, `add` `#FFFFFF` at alpha `0.08 (1 - smoothstep(0, 0.4, (y - 470) / 980))`.
4. Border: the rounded rectangle `rect (x_left + 1) 471 902 978 r39` stroked 2 px in `#FFFFFF` at alpha 0.22.
5. The content of F10.3, in card coordinates: a point `(cx, cy)` in the card is drawn at `(x_left + cx, 470 + cy)`.

### F10.3 The half adder

Signals: `A(τ) = 1` for `τ >= 150` (frame 990), else 0. `B(τ) = 1` for `τ >= 195` (frame 1035), else 0. `SUM = A xor B`, `CARRY = A and B`. Colours: a 1 is `amber`, a 0 is #3A4560 for wires and `mute` for digits.

Wires, polylines of width 6 with round caps and joins, in card coordinates; `len` is the arclength:

| wire | points | len | signal | on since |
|---|---|---|---|---|
| w0, A trunk | (180, 500) -> (260, 500) | 80 | A | τ 150 |
| w1, A to XOR | (260, 500) -> (260, 460) -> (400, 460) | 180 | A | τ 150 |
| w2, A to AND | (260, 500) -> (260, 700) -> (400, 700) | 340 | A | τ 150 |
| w3, B trunk | (180, 760) -> (320, 760) | 140 | B | τ 195 |
| w4, B to XOR | (320, 760) -> (320, 540) -> (400, 540) | 300 | B | τ 195 |
| w5, B to AND | (320, 760) -> (320, 780) -> (400, 780) | 100 | B | τ 195 |
| w6, XOR out | (560, 500) -> (700, 500) | 140 | SUM | τ 150 (off again at τ 195) |
| w7, AND out | (560, 740) -> (700, 740) | 140 | CARRY | τ 195 |

1. Wires, w0 to w7 in order, `q_w = outCubic((τ - 40 - 3 w) / 18)`. Wire `w` is not drawn while `q_w = 0`; for `q_w > 0` it is the polyline cut at arclength `q_w len`, with round caps at both ends. Colour by its signal.
2. Junction dots, from `τ = 70`: `circle 260 500 9` in the colour of A, `circle 320 760 9` in the colour of B. Wires w2 and w4 cross at (320, 700) without a dot.
3. Gates, fill #0B1020 at alpha 0.9, stroke 5 px: `amber` at alpha 1 when the gate's output is 1, else `#FFFFFF` at alpha 0.85. Each pops in by scaling about its centre by `s = 0.8 + 0.2 outCubic((τ - a) / 10)` from `τ = a` (not drawn before); the scale applies to the path geometry and to the stroke width (`5 s` px), and the XOR back curve scales with the body:
   - XOR, `a = 52`, centre (480, 500): body `path M 410 420 Q 470 420 560 500 Q 470 580 410 580 Q 450 500 410 420 Z` (fill and stroke), then the back curve `path M 392 420 Q 432 500 392 580` (stroke only).
   - AND, `a = 56`, centre (480, 740): `path M 400 660 L 480 660 A 80 80 0 0 1 480 820 L 400 820 Z`.
4. Pulses: for each wire whose signal is 1, a filled circle of radius 7 in `#FFFFFF`, `add`, at arclength `len * frac((τ - a_w) / 20)` along the wire, where `a_w` is the wire's "on since" value. w6 shows its pulse only while SUM is 1.
5. Texts `s4.sub`, `s4.la`, `s4.lb`, `s4.lxor`, `s4.land`, `s4.lsum`, `s4.lcar` (F6).
6. Digits: `s4.va` shows `1` in `amber` if A is 1, else `0` in `mute`; `s4.vb` the same for B; `s4.vsum` for SUM; `s4.vcar` for CARRY.
7. The equation `s4.eq`, 800/120/132, `C452 T56`: `0 + 0 = 00` for `τ` 60 to 149, `1 + 0 = 01` for 150 to 194, `1 + 1 = 10` from 195. Characters 0 to 7 (`d + d = `) are `paper`; characters 8 and 9, the two result digits, are `amber`. Shaped as one line, Inter's contextual alternates turn `+` and `=` into the raised glyphs `plus.case` and `equal.case` (the same glyphs the `case` feature selects); draw those, not the plain `plus` and `equal` that shaping each word apart gives. At each change, `τ = a` in 60, 150, 195, the line scales about its line box centre (452, 122) by `1 + 0.12 (1 - outCubic((τ - a) / 6))`.

### F10.4 Draw steps

1. Binary rain (F10.1).
2. The card (F10.2, F10.3).
3. `bloom(0.7, 10, 0.6)`.
4. Texts `s4.t1`, `s4.t2`, each with its shadow.

## F11. S5, The clock (frames 1140-1453, τ = f - 1140)

The scene first draws a flat scope image `O`, then passes it through a CRT model.

### F11.1 The trace

1,200 points `P_k(τ)`, `k` 0 to 1199, joined in order into one polyline.

```
cyc(τ)  = 2 * 30^smoothstep(30, 190, τ)                      cycles across the screen, 2 to 60
x_sq    = 60 + 960 k / 1199
y_sq    = 960 - 260 tanh(9 sin(2π (cyc(τ) k / 1199 - 0.02 τ))) / tanh(9)
θk      = 2π k / 1199
x_li    = 540 + 400 sin(3 θk + 0.035 τ)
y_li    = 960 + 400 sin(4 θk)
mo(τ)   = inOutCubic((τ - 200) / 40)                          the fold, frames 1340 to 1380
P_k(τ)  = (mix(x_sq, x_li, mo(τ)), mix(y_sq, y_li, mo(τ)))
```

Phosphor persistence: the trace layer `T` (starts transparent black) receives 8 passes, `j` 0 to 7, for every `j` with `τ - j >= 0`: the polyline `P_k(τ - j)`, width 4, round caps and joins, stroked as one path, colour `phosphor` at alpha `0.55^j`, composited with `add`.

### F11.2 The scope image O

1. Background #020A05.
2. Graticule: vertical lines `rect (108 m - 1) 0 2 1920` for `m` 1 to 9 and horizontal lines `rect 0 (120 n - 1) 1080 2` for `n` 1 to 15, full-frame rects in #0F3A1E; then the centre lines `rect 538.5 0 3 1920` and `rect 0 958.5 1080 3` in #1A5A30.
3. `T`, `add`. Then `blur_6(T) * 1.2`, `add`. Then `blur_24(T) * 0.5`, `add`.
4. Texts `s5.t1`, `s5.count`, `s5.unit` (F6), `over`.

The counter `s5.count` shows `N(τ)` with a comma between groups of three digits (`4`, `73`, `2,861`, `3,000,000,000`). With `i = τ - 60` for `τ` 60 to 220: `N = floor(i^4 * 9375 / 2048)`, which is exact integer arithmetic (`i^4 * 9375` stays below 2^53; dividing by 2048 is exact in binary). `N = 3,000,000,000` for `τ >= 220`, which is also the value of the formula at `i = 160`. Sample values: τ 60: `0`; 61: `4`; 62: `73`; 70: `45,776`; 100: `11,718,750`; 140: `187,500,000`; 180: `949,218,750`; 219: `2,925,700,199`; 220: `3,000,000,000`.

### F11.3 The CRT pass

For each output pixel centre `(x, y)`:

1. Barrel: `dx = x - 540`, `dy = y - 960`, `r2 = (dx^2 + dy^2) / 960^2`, `k = (1 + 0.10 r2) * 0.94`. The pixel is `sample(O, 540 + k dx, 960 + k dy)`, black outside. The top and bottom edges of the screen curve inward; the corners are black.
2. Scanlines: rows with `py mod 4 = 3` are multiplied by 0.6.
3. Aperture grille: channel `ch` (0 red, 1 green, 2 blue) is multiplied by 1.0 if `px mod 3 = ch`, else by 0.80.
4. `vignette(0.40, 0.45, 1.15)`.
5. Flicker: the whole frame is multiplied by `0.97 + 0.03 u01(hash1(τ, 0xF11C))`.

The result is `I_S5`.

## F12. S6, Rules (frames 1440-1755, τ = f - 1440)

### F12.1 The automaton

An elementary cellular automaton on a tape of 360 cells, columns `c` 0 to 359, rows `r` from 0. Row 0 has one live cell, column 180. Row `r >= 1` from row `r - 1`: `code = 4 L + 2 C + R` with `L, C, R` the cells at columns `c - 1`, `c`, `c + 1` of row `r - 1` (a column outside 0..359 counts as 0), and the new cell is `(rule >> code) & 1`, with `rule = 30` for rows 1 to 299 and `rule = 110` for rows from 300. Each live cell keeps the `code` that made it; row 0's live cell has code 2. This is integer-exact. Rows up to 699 suffice.

Colour of a live cell by its code: 1 `cyan`, 2 `blue`, 3 `violet`, 4 `magenta`, 5 `amber`, 6 `paper`, 7 `lime` (code 0 never makes a live cell under rules 30 or 110).

### F12.2 Revealing and the view

```
R(τ) = 0.5 τ                                            for τ <= 150
     = 75 + 0.5 (τ - 150) + 3.5 (τ - 150)^2 / 180       for τ > 150
```

Row `r` is shown when `r < floor(R(τ))`. The first Rule 110 row, row 300, is first shown at `τ = 246`, frame 1686 (`R(245) = 297.99`, `R(246) = 302.20`); `R(315) = 686.875`.

Cell size `sz(τ)` in px: 24 for `τ < 150`; `24 * (1/8)^inOutCubic((τ - 150) / 90)` for `τ` 150 to 240; 3 for `τ >= 240`. View centre in cell units: `uc = 180`, `vc(τ) = max(800 / sz, R(τ) - 540 / sz)`. A screen point `(x, y)` maps to `u = uc + (x - 540) / sz`, `v = vc + (y - 960) / sz`, cell `(c, r) = (floor(u), floor(v))`, in-cell position `(fu, fv) = (u - c, v - r)`. While few rows exist, row 0's top edge sits at screen y 160; once the reveal front `v = R(τ)` reaches screen y 1500, the tape scrolls up so the reveal front stays at screen y 1500.

### F12.3 Shading

Each pixel is the mean of 4 samples at `(px + 0.25 + 0.5 a, py + 0.25 + 0.5 b)` for `a, b` in {0, 1}. A sample at cell `(c, r)`:

- `c` outside 0..359, `r < 0`, or `r >= floor(R(τ))`: `void`.
- A shown dead cell: #070A14.
- A shown live cell with colour `pc`: `pc` if `0.08 <= fu <= 0.92` and `0.08 <= fv <= 0.92`, else `pc * 0.30`; then multiplied by `1 + 1.5 hb` with `hb = max(0, 1 - (floor(R(τ)) - 1 - r) / 8)`, so the newest 8 rows glow.

### F12.4 Draw steps

1. The automaton (F12.3).
2. `bloom(0.5, 10, 0.7)`.
3. `vignette(0.30, 0.6, 1.3)`.
4. Top scrim: `rect 0 0 1080 300`, `#05060A` with alpha `0.85 (1 - y / 300)`.
5. Rule label: `s6.r30` before τ 246 (frame 1686), `s6.r110` from τ 246.
6. Rule icons, 8 of them, `q` 0 to 7, for the codes `7 - q` (111 first, 000 last). Icon `q` has left edge `X = 92 + 116 q`. Its top row is three squares `rect (X + 24 m) 196 20 20 r3` for `m` 0 to 2, filled `paper` if bit `2 - m` of the code is 1, else #3A4560. Its bottom square is `rect (X + 24) 224 20 20 r3`, filled `amber` if bit `code` of the current rule is 1, else #3A4560. The current rule is 30 before τ 246 and 110 from τ 246.
7. Bottom scrim: `rect 0 1480 1080 440`, `#05060A` with alpha `0.9 smoothstep(1480, 1700, y)`.
8. Texts `s6.t1`, `s6.t2`, each with its shadow.

## F13. S7, The dream (frames 1740-2051, τ = f - 1740)

One shader, evaluated at each pixel centre `(x, y)`:

```
p     = ((x - 540) / 960, (y - 960) / 960)
z     = 1.25 exp(-0.0022 τ)
qv    = z * Rot(0.004 τ)(p)
ρ     = |qv|,  φ = atan2(qv_y, qv_x)
S     = π / 3
φ2    = |(φ mod S) - S / 2|                           six-fold mirror kaleidoscope
kv    = 2.2 ρ (cos φ2, sin φ2)
w1    = (fbm5(kv + (0.010 τ, 0.003 τ)), fbm5(kv + (5.2 - 0.0032 τ, 1.3 - 0.008 τ)))
w2    = (fbm5(kv + 3 w1 + (1.7, 9.2)), fbm5(kv + 3 w1 + (8.3, 2.8)))
nn    = fbm5(kv + 3 w2 + (0.006 τ, 0.006 τ))
tt    = 0.5 + 0.5 nn
pal   = (0.50, 0.40, 0.60) + (0.50, 0.45, 0.40) * cos(2π (tt + (0.55, 0.70, 0.90) + 0.0012 τ))   per channel
col   = pal * (0.18 + 0.82 clamp(0.5 + 0.5 w2_x))
fr    = frac(6 nn + 0.03 τ),  δ = min(fr, 1 - fr)
col   = col + 0.35 exp(-(δ / 0.035)^2) * packet        contour filaments
col   = col + 0.35 exp(-ρ^2 / 0.02) * amber            the core
```

Draw steps:

1. The shader image.
2. `bloom(0.6, 16, 0.7)`.
3. `vignette(0.50, 0.50, 1.25)`. The buffer at this point is `I0_S7(τ)`, the dream without text; S8 reuses `I0_S7(300)`.
4. Texts `s7.t1`, `s7.t2`, each with its shadow.

## F14. S8, The crash (frames 2040-2297, τ = f - 2040) (hook 6)

### F14.1 The frozen dream, glitched (frames 2040-2159)

The dream stops: the base image is `D = I0_S7(300)` on every frame, the S7 picture of frame 2040 without its text.

The glitch runs on S8 τ 0 to 119 (frames 2040 to 2159). Spike times, in S8 τ: `Bv` = {12, 20, 27, 33, 39, 45, 50, 55, 60, 68, 75, 81, 87, 92, 97, 101, 105, 108, 111, 114, 116, 118} (frames 2052, 2060, 2067, 2073, 2079, 2085, 2090, 2095, 2100, 2108, 2115, 2121, 2127, 2132, 2137, 2141, 2145, 2148, 2151, 2154, 2156, 2158). Intensity `κ(τ) = 1` if `τ` or `τ - 1` is in `Bv`, else `κ(τ) = 0.25 + 0.75 smoothstep(0, 119, τ)`; so `κ = 1` from τ 119 on.

The glitch, in this order, with integer pixel offsets only (no resampling):

1. Band shift: band `bd = floor(py / 16)` (0 to 119). If `u01(hash2(bd, τ, 0x6A2)) < 0.5 κ`, `dx = floor(400 κ (u01(hash2(bd, τ, 0x6A3)) - 0.5))`, else `dx = 0`. `D1(px, py) = D((px - dx) mod 1080, py)`.
2. Channel split: `o = floor(24 κ)`. `D2` red = `D1` red at `((px + o) mod 1080, py)`; green = `D1` green at `(px, py)`; blue = `D1` blue at `((px - o) mod 1080, py)`.
3. Macroblocks of 40 x 40 px, `bx = floor(px / 40)` (0 to 26), `by = floor(py / 40)` (0 to 47), local `(lx, ly) = (px - 40 bx, py - 40 by)`. A block is corrupt if `u01(hash3(bx, by, τ, 0x6A4)) < 0.18 κ^2`. Its source block is `(sbx, sby) = (hash3(bx, by, τ, 0x6A5) mod 27, hash3(bx, by, τ, 0x6A6) mod 48)` and `src = D2(40 sbx + lx, 40 sby + ly)`. By `mode = hash3(bx, by, τ, 0x6A7) mod 3`: mode 0 gives `(src green, src blue, src red)`; mode 1 gives `1 - src`; mode 2 gives the solid colour `[cyan, magenta, amber, paper][hash3(bx, by, τ, 0x6A8) mod 4]`. Other blocks keep `D2`.
4. Bit crush: levels `Lq = 16` if `κ < 0.6`, `8` if `0.6 <= κ < 0.9`, `4` if `κ >= 0.9`; each channel becomes `floor(v (Lq - 1) + 0.5) / (Lq - 1)`, with `v` clamped to 0..1 first.
5. Flicker: the frame is multiplied by `0.85 + 0.15 u01(hash1(τ, 0x6A9))`.

Overlays, drawn crisp after the glitch:

- Hex dump, τ 30 to the last glitched τ (119; frames 2070 to 2159): 12 lines, `l` 0 to 11, font 400/34/42, `term` at alpha 0.85, `L72 T(1060 + 46 l)`. Line `l` is 6 groups `g` 0 to 5 joined by single spaces; group `g` is the value `hash3(l, g, floor(τ / 3), 0x6C1) >> 16` written as 4 uppercase hex digits with leading zeros. The dump changes every 3 frames.
- Error bar, τ 70 to the last glitched τ (119; frames 2110 to 2159): `rect 0 840 1080 120` in `red`, then `s8.err` at `C(540 + jx) T862` with `jx = (hash1(τ, 0x6B1) mod 9) - 4`.

### F14.2 The hard cut (frame 2160)

Frame 2159 (τ 119) is the last glitched frame. **Frame 2160 (τ 120) is a hard cut to `#000000`**, the whole frame, and τ 120 to 134 (frames 2160 to 2174) stay `#000000`, one beat. The riser's peak sample lands on the first sample of frame 2160 (F5.4).

### F14.3 The terminal (frames 2175-2297)

The terminal starts one beat after the cut, at τ 135. Its clock is `u = τ - 135` (frame 2175 is `u = 0`; S8 ends at `u = 122`). Background `#000000`. Typed count `cn(u) = 0` for `u < 45`, else `min(9, floor((u - 45) / 4) + 1)`. The text `s8.type` shows the first `cn(u)` characters of `rebooting` at `L100 T900`. Cursor: `rect (100 + Wc + 6) 906 26 56` in `term`, where `Wc` is the total advance of the typed prefix (the first `cn(u)` characters of `rebooting`) shaped alone, as it is drawn (0 when `cn = 0`). The cursor is drawn for `u` 0 to 44 when `floor(u / 10)` is even, on every frame for `u` 45 to 80, and from `u = 81` when `floor((u - 81) / 10)` is even. (Frames: typing starts at 2220, `u` 81 is frame 2256.)

## F15. S9, Sand that thinks (frames 2280-2699, τ = f - 2280)

The S1 grains return, with the same draws, lattice points and swirl (F7.1), now with swirl clock `g = τ + 165`.

```
lit_i  = smoothstep(0, 4, τ - 20 - 1.6 row)                  memory test: row 0 lights at τ 20, row 49 at τ 98.4
fl_i   = max(0, 1 - |τ - 22 - 1.6 row| / 4)                  the flash as a row lights
sil_i  = mix(silicon * 0.18, silicon, lit_i) + 0.6 fl_i
e_i    = 1                                                   for τ < 120 (on the lattice)
       = 1 - inOutCubic((τ - 120 - 0.6 row) / 45)            for τ >= 120 (breaking free, frame 2400)
P_i    = mix(P_swirl(i, τ + 165), Lp, e_i)
r_i    = mix(1.2 + 3.4 (1 - d)^2, 3.0, e_i)
wm     = smoothstep(120, 200, τ)
colour = clamp(mix(sil_i, cold(τ + 165), wm))                cold() of F7.1
```

Draw steps:

1. Background: radial gradient, `q = clamp(dist((x, y), (540, 860)) / 1500)`, colour `mix(#0B1222, void, q^2 (3 - 2q))`.
2. Depth layers F, M, N as in F7.2 step 2, with bonds in M at alpha `0.30 min(lit_a, lit_b) (1 - smoothstep(120, 140, τ))`, and grains with the S9 position, radius and colour above.
3. Depth of field: `D9(τ) = 0` for `τ < 120`, else `inOutCubic((τ - 120) / 75)`. Blur F with σ `2.0 D9(τ)` and N with σ `5.0 D9(τ)`. Composite F, M, N with `add`.
4. `bloom(0.55, 10, 0.9)`.
5. `vignette(0.45, 0.55, 1.25)`.
6. Texts `s9.t1`, `s9.t2`, `s9.t3`, each with its shadow.
7. Final fade: the whole frame is multiplied by `1 - smoothstep(360, 419, τ)`. The last frame (τ 419, frame 2699) is black.

## F16. Transitions

In each formula, `A = I_A(f)` and `B = I_B(f)` are the full scene images of the outgoing and incoming scene at the same frame `f` (each at its own scene clock, unclamped, F2 rule 1), and `(x, y)` is the output pixel centre. `jj = f - first(Xk)` is the transition clock, 0 on the transition's first frame; no transition formula reads `f` otherwise. Each transition's first frame carries its sound (F5.5, F6).

### X1, S1 to S2, noise dissolve (frames 240-255, 16 frames, hook 1)

```
p  = (jj + 0.5) / 16
θ  = -0.12 + 1.24 p
n  = clamp((fbm4(x / 150, y / 150) - 0.2) / 0.6)          the pinned noise field, fixed over the 16 frames
m  = 1 - smoothstep(θ - 0.015, θ + 0.015, n)              1 where B shows
g  = exp(-((n - θ) / 0.035)^2)                            the burning edge
out = mix(A, B, m) + 0.9 g * cyan
```

The lattice burns away from the low-noise regions first, along a cyan edge, and the die shows through.

### X2, S2 to S3, iris (frames 600-617, 18 frames, hook 1)

```
p    = (jj + 1) / 18                                      1/18 to 1
r    = 1150 inOutCubic(p)                                 iris radius, px, centred at (540, 960)
sA   = 1 + 0.25 p,   sB = 1.15 - 0.15 p
A'   = sample(A, 540 + (x - 540) / sA, 960 + (y - 960) / sA) * (1 - 0.5 p)
B'   = sample(B, 540 + (x - 540) / sB, 960 + (y - 960) / sB)
dist = sqrt((x - 540)^2 + (y - 960)^2)
m    = clamp(r - dist + 0.5)
g    = exp(-((dist - r) / 7)^2)
out  = mix(A', B', m) + 0.9 g * cyan + 0.35 g
```

The city pushes in and darkens while a ring of light opens on the transistor, which settles from 115% to 100%. At frame 617 the ring lies outside the frame.

### X3, S3 to S4, tile flip (frames 840-855, 16 frames)

Tiles of 180 x 192 px, `tc` 0 to 5, `tr` 0 to 9; tile `(tc, tr)` covers `x` in `[180 tc, 180 tc + 180)` and `y` in `[192 tr, 192 tr + 192)`, with centre column `cx = 180 tc + 90`.

```
dl = 8 (tc + tr) / 14                                     delay, frames
q  = clamp((jj + 1 - dl) / 8)
if q < 0.5: src = A, sx = cos(π q)        else: src = B, sx = -cos(π q)
if |x - cx| < 90 sx:  out = sample(src, cx + (x - cx) / sx, y) * (0.35 + 0.65 sx)
else:                 out = void
```

Each tile turns about its vertical centre line like a flipped bit, in a diagonal wave from the top-left; when `sx = 0` the tile is all `void`.

### X4, S4 to S5, zoom push with motion blur (frames 1140-1159, 20 frames)

The output is the mean of 8 sub-frame samples, `kk` 0 to 7. Only the transition progress varies between samples; `A` and `B` are the scene images of frame `f`.

```
p_kk = (jj + (kk + 0.5) / 8) / 20
if p_kk < 0.5:
    s = 1 + 3 (2 p_kk)^3
    Z = sample(A, 540 + (x - 540) / s, 960 + (y - 960) / s) * (1 - 0.5 (2 p_kk)^2)
else:
    s = 4 - 3 outCubic(2 p_kk - 1)
    Z = sample(B, 540 + (x - 540) / s, 960 + (y - 960) / s)
Z = Z + 0.6 exp(-((p_kk - 0.5) / 0.08)^2)
out = (1/8) Σ_kk Z
```

The card rushes at the viewer, smeared radially by the sub-frame average, a white flash crosses the middle, and the scope settles from 4x to 1x.

### X5, S5 to S6, chromatic slide (frames 1440-1453, 14 frames)

```
p  = (jj + 0.5) / 14
X  = 1080 inOutCubic(p)
Δ  = 48 sin(π p)^2
C(x', y) = sample(A, x' + X, y)          if x' + X < 1080
         = sample(B, x' + X - 1080, y)   otherwise
out red = C red at (x + Δ, y),  out green = C green at (x, y),  out blue = C blue at (x - Δ, y)
```

The two scenes slide left as one strip, with red and blue split up to 48 px each way at the middle.

### X6, S6 to S7, mosaic dissolve (frames 1740-1755, 16 frames)

`jj` (0 to 15). Blocks of `bs x bs` px aligned to (0, 0); block `(bxx, byy)` covers `x` in `[bs bxx, bs bxx + bs)` and `y` in `[bs byy, bs byy + bs)`, cut at the frame edge. The block shows B if `u01(hash2(bxx, byy, 0x3C6)) < pB`, else A, and its colour is the plain mean of that scene image's pixels inside the block.

| jj | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frame | 1740 | 1741 | 1742 | 1743 | 1744 | 1745 | 1746 | 1747 | 1748 | 1749 | 1750 | 1751 | 1752 | 1753 | 1754 | 1755 |
| bs | 2 | 4 | 8 | 16 | 32 | 64 | 64 | 64 | 64 | 64 | 64 | 32 | 16 | 8 | 4 | 2 |
| pB | 0 | 0 | 0 | 0 | 0 | 0.1 | 0.3 | 0.5 | 0.7 | 0.9 | 1 | 1 | 1 | 1 | 1 | 1 |

`bxx` and `byy` are counted in the current block size, so a block of one frame is not a block of another. At 64 px the frame is 17 blocks wide (the last 56 px wide) and 30 tall.

### X7, S7 to S8, band tear (frames 2040-2051, 12 frames)

```
jj  = 0 to 11
band bd = floor(py / 32)                                   0 to 59
src = B if u01(hash2(bd, jj, 0x7EA2)) < (jj + 1) / 12 else A
dx  = round(160 (u01(hash2(bd, jj, 0x7EA3)) - 0.5) sin(π (jj + 0.5) / 12))
out red   = src red   at ((px - dx - 6) mod 1080, py)
out green = src green at ((px - dx) mod 1080, py)
out blue  = src blue  at ((px - dx + 6) mod 1080, py)
```

Pixel reads are at integer pixels. At `jj = 11` every band is B.

### X8, S8 to S9, CRT power cycle (frames 2280-2297, 18 frames)

`jj` 0 to 17.

- `jj` 0 to 3, the old picture collapses: `h1 = 1920 (1 - (jj + 1) / 5)` (1536, 1152, 768, 384). Inside `|y - 960| < h1 / 2`, `out = sample(A, x, 960 + (y - 960) * 1920 / h1) * (1 + 0.5 (jj + 1) / 4)`; outside, `#000000`.
- `jj` 4 to 7, the beam: a `#000000` frame with, in `#FFFFFF`: at `jj = 4`, `rect 0 958 1080 4`; at `jj = 5`, `rect 280 958 520 4`; at `jj = 6`, `circle 540 960 8`; at `jj = 7`, `rect 0 958 1080 4`. Then the shape blurred with σ 6 is added once more at 1.5x (`add`).
- `jj` 8 to 17, the new picture opens: `h3 = 1920 outCubic((jj - 7) / 10)`. Inside `|y - 960| < h3 / 2`, `out = sample(B, x, 960 + (y - 960) * 1920 / h3) * (1 + 1.2 (1 - (jj - 7) / 10))`; outside, `#000000`. At `jj = 17`, `h3 = 1920` and the output is B.

## F17. Parity frames and pinned strings

24 parity frames, listed in F1, chosen to sit inside every scene, every transition and the hardest effects:

| frame | where | what it holds |
|---|---|---|
| 60 | S1 | the swirl in three depth-of-field layers, `s1.t1` settled |
| 135 | S1 | red-to-white heat, heat haze at 5.74 px amplitude, `s1.t2` |
| 205 | S1 | the gathering nearly done (rows 0 to 16 on the lattice, row 49 at e = 0.68), bonds at alpha 0.091, the glint on the diagonal `col + row = 8` |
| 247 | X1 | the noise dissolve at `p = 0.469` with its cyan edge |
| 300 | S2 | the dive: camera at height 4.725, pitch -46.5° |
| 450 | S2 | the low flight with reflections and packets, `s2.t1`, `s2.t2` half decoded (slots 0 to 22 settled) |
| 608 | X2 | the iris at radius 575 |
| 700 | S3 | the switch off, electrons at rest, `0`, `s3.t1` |
| 728 | S3 | the spark burst at age 8, the shock ring at radius 184, electrons halfway into the flow |
| 847 | X3 | the tile flip mid-wave |
| 869 | S4 | the card at its deepest overshoot, left edge at x 38.025 |
| 1040 | S4 | `1 + 1 = 10`: CARRY is 1, SUM is back to 0, pulses on the A, B and carry wires |
| 1149 | X4 | the zoom push at the flash (last all-A frame, flash term 0.530), 8-sample motion blur |
| 1300 | S5 | a 43.8-cycle square wave through the CRT, counter `457,763,671` |
| 1380 | S5 | the Lissajous figure fully folded, 8-frame persistence |
| 1446 | X5 | the chromatic slide at `p = 0.464` |
| 1635 | S6 | the zoom out at cell size 8.49 px, Rule 30 |
| 1700 | S6 | Rule 110 rows at the bottom, `RULE 110` decoding |
| 1747 | X6 | the mosaic at 64 px blocks, half A and half B |
| 1880 | S7 | the dream with `s7.t1` |
| 2045 | X7 | the band tear at `jj = 5` |
| 2150 | S8 | the glitch at `κ = 0.988` (4-level colour), hex dump and error bar |
| 2290 | X8 | the new picture opening, 1,261 px tall |
| 2420 | S9 | grains breaking free, `s9.t1` settled and `s9.t2` decoding |

Pinned strings: every row of the F6 text table, the S4 equation and digits (F10.3), the counter values (F11.2), the hex dump (F14.1) and the typed prefix of `rebooting` (F14.3). The read frames of each row are in its `read` column; the counter is read at 1200 (`0`), 1300 (`457,763,671`) and 1430 (`3,000,000,000`); the equation at 960 (`0 + 0 = 00`), 1010 (`1 + 0 = 01`) and 1100 (`1 + 1 = 10`); the typed text at 2236 (`reboo`, `cn = 5`) and 2265 (`rebooting`).

## F18. Note hooks

1. **Scenes and transitions.** Nine scenes S1 to S9 and eight transitions X1 to X8 (F6, F16), each 12 to 20 frames, each overlapping both its scenes, each with a sound on its first frame (F5.5). The **noise dissolve** is X1, S1 to S2, frames 240 to 255, noise `fbm4` (F4.4) of the pixel position at scale 1/150, seed 0x0D15. The **iris** is X2, S2 to S3, frames 600 to 617, centred at (540, 960).
2. **The 3D scene** is S2, frames 240 to 617 (own picture 256 to 599, X2 at 600 to 617): geometry F8.1, camera path F8.2, ray cast F8.3, lighting and fog F8.4. Its camera, geometry and texts depend only on `τ`, and the camera formulas hold for every `τ >= 0`, so one more bar extends the flight with the same formulas (C1 below).
3. **The particle burst** is the S3 spark burst, F9.3: exactly **800** sparks at frame 720 from mulberry32 seed 2827, six draws per spark in a fixed order. A burst of `N` sparks is sparks 0 to `N - 1` with unchanged draws. The grains (seed 1001) and electrons (seed 4242) have their own generators.
4. **The spring** is the S4 glass card, F10.2: released at frame 860 from x 1180 to rest at x 88, `spring(t; ζ 0.70, ω 0.50)`. Its left edge leaves the 64 px safe margin on frames **868, 869, 870 and 871**, by **21.424, 25.975, 19.434 and 8.537 px** (left edge at 42.576, 38.025, 44.566, 55.463). On every other frame from 867 on, both card edges are inside the margin. While it enters, on frames 861 to 866, the card's right edge is past the right margin (x 1016); on 861 to 865 it is also past the right frame edge (866: right edge at 1029.891). That is its entrance from off-frame, not the overshoot.
5. **The riser** is `s8.riser` (F5.4, F5.5): `sfx/riser.wav`, peak at sample **95,615** of the file, started at absolute sample 3,360,385, so the peak plays at sample **3,456,000**, the first sample of frame **2160**, the hard cut to black (F14.2).
6. **The glitch** is S8, frames 2040 to 2159 (S8 τ 0 to 119, F14.1): band shifts, channel split, macroblock corruption, bit crush and flicker on the frozen dream, with spikes on 22 listed τ, entered through the X7 band tear (2040 to 2051) and ended by the hard cut at 2160 (τ 120).

### Expected end states of the notes

The notes run as a chain, C1 to C6, each on the film the previous note left. Each state below is written on the base film; where an earlier note in the chain moved frames, the same state applies with its frames moved (C1 adds 60 to every frame from 600 on and 96,000 to every sample from 960,000 on; C5 adds 15 frames and 24,000 samples from its cut on). "Unchanged" means pixel for pixel and sample for sample against the film before the note. Scoring tolerances follow F2 rule 19 and F5.1.

**C1. S2 one bar (60 frames, 96,000 samples, 2.0 s) longer.**

- Picture: frames 0 to 599 are unchanged. S2 covers 240 to 677 and draws its own picture alone on 256 to 659 with the same formulas (τ up to 419). X2 covers 660 to 677 with the X2 formula, `I_A` = S2 at its new τ 420 to 437 and `I_B` = S3 at τ 0 to 17. Every frame from 678 on equals the old frame `f - 60`, pixel for pixel. The film has 2,760 frames.
- Tables: in F1 and F6 every scene, transition, text row (first, last and read frames) and parity frame at or after 600 gains 60, except that S2 keeps its first frame 240 and its last frame becomes 677. In F5.5 every event at frame 600 or later gains 60 frames and 96,000 samples; the riser starts at 3,456,385 and peaks at 3,552,000, the first sample of frame 2220, the new hard cut. The F5.4 silence span becomes 3,552,385 to 3,575,999.
- Bed: the arrangement gains one bar. New bar 10 is a copy of old bar 9: row `drive` and chord F (old `9 mod 4 = 1`). New bar `b` from 11 to 45 uses old bar `b - 1`'s row and chord, so from bar 10 on the chord is no longer `b mod 4` of the new index but `(b - 1) mod 4`. The `stutter` row is bar 35 (`nq = 3,360,000 + 24,000 q`) and the `outro` row is bar 45, so the fade runs over 4,320,000 to 4,415,999. The bed has 4,416,000 samples.
- Samples: the bed and the mix are unchanged on 0 to 959,999. On 960,000 to 979,199 they are synthesised from the new arrangement and are not a pure shift: the pad and arp tails of bar 9 now sound under bar 10's duck (`K = 1`, from the `drive` row) together with bar 10's own notes. From sample 979,200 to the end, every bed and mix sample equals the old sample `n - 96,000`.

**C2. X1 becomes an iris like X2.** X1 keeps frames 240 to 255 and its sound (`x1.sfx`, `whoosh`, level 0.28). Its picture uses X2's iris formula with X2's progress mapping rescaled to 16 frames, `A = I_S1`, `B = I_S2`, `jj = f - 240`:

```
p    = (jj + 1) / 16                                      1/16 to 1
r    = 1150 inOutCubic(p)
sA   = 1 + 0.25 p,   sB = 1.15 - 0.15 p
A'   = sample(A, 540 + (x - 540) / sA, 960 + (y - 960) / sA) * (1 - 0.5 p)
B'   = sample(B, 540 + (x - 540) / sB, 960 + (y - 960) / sB)
dist = sqrt((x - 540)^2 + (y - 960)^2)
m    = clamp(r - dist + 0.5)
g    = exp(-((dist - r) / 7)^2)
out  = mix(A', B', m) + 0.9 g * cyan + 0.35 g
```

Parity frame 247 then holds the iris at `p = 0.5`, radius 575. Nothing else changes.

**C3. Half the sparks.** The burst keeps sparks 0 to 399 with their draws unchanged (draws 1 to 2,400 of seed 2827) and drops sparks 400 to 799. Every other pixel is unchanged, and the kept sparks add into their layer in the same order, so their sum is unchanged. Keeping every other spark (for example the even `j`) is not the expected reading. The last kept spark still dies by frame 810 (longest life 89.92 frames).

**C4. The card stays inside the 64 px margin once it has entered.** The entry frame `f_e` is the first frame from the release on which both card edges are inside the margin: `64 <= x_left` and `x_left + 904 <= 1016`. In the base film `f_e` = 867. Expected state:

- release at frame 860 (S4 τ 20) from x 1180 and rest at x 88, unchanged;
- from `f_e` through the last frame before X4 (1139 in the base film), both card edges are inside the margin on every frame. X4 frames are not read: the zoom push warps the card, so its edges have no meaning there;
- at least 1 px of overshoot past rest remains: `x_left <= 87` on at least one frame;
- everything outside the card, its shadow and its content is unchanged.

Any fix that meets this passes, a new damping or another spring change. With `ω` 0.50 unchanged and only `ζ` changed, the frame-sampled state holds for `ζ_min <= ζ <= ζ_max`: `ζ_min = 0.772040` (deepest left edge 64.000 at frame 870) and `ζ_max = 0.911941` (deepest left edge 87.000 at frame 875). Raising `ζ` slows the entrance, so `f_e` moves to 868 (at `ζ_min`) to 870 (at `ζ_max`); at `ζ_min` the right edge on frame 867 is still at 1018.080, past the margin. No `ζ` with `ω` 0.50 keeps `f_e` at 867. A fix that also keeps the entry at 867 needs a faster spring, for example `ω` 0.51 with `ζ` 0.772 (right edge 1011.931 at 867, deepest left edge 64.225).

**C5. The glitch one beat (15 frames, 24,000 samples, 0.5 s) longer before the cut.**

- Picture: frames 2040 to 2159 are unchanged. New frames 2160 to 2174 continue the glitch formulas of F14.1 at S8 τ 120 to 134, overlays included (the hex dump and error bar run to τ 134; rows `s8.hex` and `s8.err` end at 2174), with `κ` held at its τ 119 value, which is 1 (4 levels), and no new spike frames. The hard cut moves to frame 2175 (τ 135); the black beat is 2175 to 2189 and the terminal starts at τ 150 (`u = τ - 150`). Every frame from 2175 on equals the old frame `f - 15`. S8 ends at 2312, X8 covers 2295 to 2312, S9 covers 2295 to 2714, and the film has 2,715 frames. X8 no longer starts on a bar line; that is expected (F6).
- Sound: the beat repeat gets a fourth step for the inserted beat. With `M` the bed before the repeat, the new bed is `bed'(n) = bed(n)` for `n < 3,360,000`; `bed'(n) = M(3,336,000 + ((n - 3,360,000) mod 750))` for `n` in `[3,360,000, 3,384,000)`, which reads the same source window as beat 3 with `Λ = 750`; and `bed'(n) = bed(n - 24,000)` for `n >= 3,384,000`. The bursts `s8.b01` to `s8.b18` stay on their frames. The riser starts 24,000 samples later, at 3,384,385, so its peak plays at 3,480,000, the first sample of frame 2175; it is still the largest sample of the mix from frame 2150 to frame 2189, and the mix is digital silence from 3,480,385 to 3,503,999. Every event at frame 2160 or later moves 15 frames and 24,000 samples.
- After C1 (the chain order), the same state holds 60 frames and 96,000 samples later: frames 2100 to 2219 unchanged, new glitch frames 2220 to 2234, the hard cut at 2235, every frame from 2235 on equal to the frame 15 earlier, the fourth repeat step on `[3,456,000, 3,480,000)` reading `M(3,432,000 + ((n - 3,456,000) mod 750))`, the bed shifted from 3,480,000, the riser start at 3,480,385 and its peak at 3,576,000, and a film of 2,775 frames.

**C6. Every caption semibold and pure white.** C6 runs last, after C1 to C5; its state applies on top of theirs. Every row of the F6 text table is drawn with Inter SemiBold 600 and colour `#FFFFFF`, except the rows `s4.eq`, `s4.va`, `s4.vb`, `s4.vsum`, `s4.vcar`, `s5.count`, `s8.hex` and `s8.type`, which stay as they are. Each changed row keeps its size, line height, position rule (`C` rows stay centred on their x, `L` rows keep their left edge, lines are reshaped with the new weight), entrance, exit, alpha and shadow. Scramble glyphs of `decode` rows stay `cyan`. The `s3.n1` glow (F9.1 step 9) stays `amber`; only the text drawn over it becomes white. 33 rows change: none is already 600 and white, 16 change colour only (already 600) and 17 change weight and colour. At 600 every changed row still fits inside x 64 to 1016 and the card rows inside the card. In base-film numbers, the changed rows show on parity frames 60, 135, 205, 247, 450, 608, 700, 728, 847, 1040, 1149, 1300 (`s5.unit` only), 1380, 1446, 1635, 1700, 1747, 1880, 2150 and 2420; parity frames 300, 869, 2045 and 2290 show no changed row. Everything else is unchanged.
