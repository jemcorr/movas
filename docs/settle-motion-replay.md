# Motion-delta gate replay (2026-11-08)

Verdict: **PASS on both clauses, first attempt.** Clause 1 (clean notes): 0 new flags in 12 of 12 notes. Clause 2 (defect): the 400-wrap and the 428-wrap are flagged, and the per-tile wrap is not. No second attempt was run.

Read the limits section before you rely on this result. Clause 1 passes because of the delta's "explained" rule, not because the measure is quiet. Every clean note had between 18 and 816 candidates in its touched frames.

## Detector (fixed before any note or defect render)

Code: `t2/snap.py` (`measure`, `calib`, `delta`). It reads pixels only and uses no model.

- **Input:** the full film rendered with `render --scale=0.5 --crf=0 --noaudio`. The encode is lossless, and the run uses the chunk cache. The detector decodes this file to gray at 270x480 with area scaling.
- **Cells:** a grid of 9 x 16 cells. Each cell is 30x30 px at analysis size (120x120 design px), so a cell is a piece of a column.
- **Measures:**
  - `m(f,c)` is the mean absolute difference between frame f-1 and frame f in cell c. It is computed only inside one scene, and the first frame of a scene is skipped.
  - `base(f,c)` is the median of `m` over frames f-3..f-1 and f+1..f+3, inside the same scene.
  - `excess` is `m - base`.
- **Candidate:** a cell is a candidate when all of these hold:
  - `base >= B`, which means the cell is already moving.
  - `excess >= T`.
  - `m >= R * base`.
  - At that frame, half of the cells or fewer have `excess >= T`. This drops cuts and whole-frame moves.
- **New flag:** a candidate in the after render is a new flag only when both of these hold:
  - The edit touched it: its 8-frame window of frame hashes, `h[f-4..f+3]`, does not occur anywhere in the before render.
  - The before render has no candidate that explains it. An explaining candidate is in the same scene id, in the same cell or a neighbouring cell, at any frame, with excess at least 0.5 x this one's excess.
- **Thresholds:** `B = 1.0` and `R = 3`. `T` is the 90th percentile of excess over moving cells (`base >= B`) of the clean benchmark render: **T = 10.98**. The calibration used 130,622 moving cell-frames.
  - The first calibration rule was the 99.9th percentile, which gave T = 186.7. Flashes and cuts dominate that value, and it is above any plausible displacement. I replaced it before I measured any note or defect render.
- **Noise:** two clean renders, one cached and one with `--nocache`, had 0 differing frames and a maximum cell-MAD difference of 0.
- **Clean film run in absolute mode:** without the delta, the detector gives 4,368 candidates in 11 scenes. The detector has no use without the delta.

## Clean notes

Each note ran on a fresh `cp -c` clone: `save`, then `./movas do`, then render, then delta against the clean render.

- **Touched frames:** frames whose hash window is new.
- **Raw touched candidates:** candidates in the touched frames before the "explained" rule removes any of them.

| # | Scene (kind) | Edit | Touched frames | Raw touched candidates (max excess) | New flags |
|---|---|---|---|---|---|
| n1 | s02 chat/copia | `s02.answer` words (also rewrote a repeat in the s07 wall atlas) | 465 | 816 (223.6) | 0 |
| n2 | s03 chats | `s03.b3 hold=+1b` (do moved b3 15f earlier) | 29 | 18 (51.4) | 0 |
| n3 | s03 chats | `s03.b4 "Alô?"` | 246 | 271 (75.5) | 0 |
| n4 | s03 chats | `insert s03.b3 "Tem garantia?"` | 59 | 163 (51.3) | 0 |
| n5 | s03 chats | `remove s03.a3` | 344 | 332 (75.5) | 0 |
| n6 | s07 three.js wall | `s07.c4 a="Que carro você procura?"` | 370 | 362 (185.9) | 0 |
| n7 | s07 three.js wall | `s07.sort hold=+1b` (film +60 frames, 106 events moved) | 190 | 186 (183.4) | 0 |
| n8 | s05 stage | `s05.c3` words (do exit 1: 3 new layout defects, edit applied) | 171 | 230 (96.4) | 0 |
| n9 | s09 stage | `s09.reply "Hoje à tarde!"` | 51 | 119 (144.0) | 0 |
| n10 | s01 stage/hook | `s01.slam2 "Financia direto?"` | 144 | 447 (205.7) | 0 |
| n11 | s10 stage/CTA | `s10.bar hold=+1b` (bar 15f earlier) | 467 | 70 (96.8) | 0 |
| n12 | s08 stage | `s08.temp "Comprador quente"` | 180 | 399 (244.9) | 0 |

`do` refused three earlier note attempts, so they did not count:

- `s02.q2 hold=+1b`: there was nothing to hold.
- Two edits that put digits in words: the `truth.digits` rule refused them.

These three notes were replaced by n2, n8 and n10 above.

## Defect variants

I rebuilt the wall as scene s12, appended to a benchmark clone (`t2/wallbench`). It is 180 frames long and runs the program `film/programs/scenes/tiles.js`, whose `MODE` constant selects the variant.

- **Layout:** three tile columns, tiles 190 px high, 24 px gap (pitch 214), 12 rows, a distinct colour per tile.
- **Motion:** `y = base - ((f * (3 + c * 1.5)) % 400)` and the same with `% 428`.
- **Per-tile wrap:** each tile wraps on its own over 12 rows, off screen.
- **Wrap frames:** the right column wraps at local frame 67 in the 400 variant, and the middle column at frame 89, as in the original. In the 428 variant the right column wraps at local frame 72.
- **A fixture film did not work:** the one made with `new_film.py` failed to render, even with no program, with `Uncaught @/:0` from the page. I did not chase this.

Each edit is a hand edit of `MODE`, then plain `./movas do`, against a saved previous version. "Column MAD" in the table is the mean over the three analysis-cell strips of a tile column, for comparison with the original numbers.

| Edit (before -> after) | Flagged | New flags | Peak cell excess | Peak column MAD (L/M/R) | Column median (L/M/R) |
|---|---|---|---|---|---|
| per-tile -> 400-wrap | **yes** | 132 (first at local frame 67, right column) | 96.5 | 55.0 / 53.8 / 54.5 | 4.83 / 7.22 / 9.62 |
| per-tile -> 428-wrap | **yes** | 57 (first at local frame 72, right column) | 84.6 | 37.5 / 35.4 / 38.5 | 4.84 / 7.21 / 9.61 |
| 400-wrap -> per-tile | no | 0 | 6.4 (touched) | 5.0 / 7.7 / 10.7 | 4.85 / 7.22 / 9.88 |
| 428-wrap -> per-tile | no | 0 | 6.4 (touched) | same | same |

The per-tile scene has 0 candidates even in absolute mode: its maximum cell excess is 6.4, below T = 10.98.

## Cost per run

| Step | Time | Notes |
|---|---|---|
| Extra render | 1.8 to 6.3 s with a warm cache, about 20 s cold | Half scale, lossless, no audio. The loop's normal render does not produce this file, so the step is extra. |
| `measure` | 3.2 to 3.6 s | Decode plus cell MAD for the full film (3,151 to 3,331 frames). |
| `delta` | 0.3 to 0.4 s | |

Total: about 6 to 10 s per note with a warm cache.

## Limits: what this does not show

- **The "explained" rule carries clause 1.** Each clean note had 18 to 816 raw candidates in its touched frames, with excess up to 245. All of them were excused because the same scene already had a comparable candidate in the same cell or a neighbouring cell. The defect was caught because s12 had no candidates before.
  - A snap introduced into a scene that is already busy would probably be excused. Examples are s07 (the three.js wall), the chats and the stage scenes. This case is untested, and it is the real wall-jitter setting: G1 was in the s07 wall.
  - Conversely, a clean edit that adds the first pop to a quiet scene would probably raise a new flag. This case is also untested.
- **The reconstruction was made from the brief's numbers.** The original files are gone, so I could not compare this wall to the original wall. My column MAD values (55/37 against a median of about 5 to 10) are not the original ones (31.4 and 17.2 against about 4). The defect here is a 2D wall on a flat background, which is easier than snaps inside a three.js wall.
- **The 428 variant is caught through tile content.** 428 = 2 x 214, so the geometry stays continuous; only the tile colours jump. A wall of identical tiles at 428 would not show this.
- **The sample is small.** It covers 12 notes, one film, one machine, and one lossless half-scale render path. The noise was zero only because the render is lossless and deterministic here. Preview (crf 24) or master encodes were not tested.
- **The detector sees only snaps.** It measures single-frame snaps in moving cells. It does not see slow jitter, stutter, wrong speed or sound. List-side (display-list) tracking was not built or tested.
- **Frame counts are rendered frames.** The `do` "frames change on screen" count differs from "touched frames", because a hash window that only shifted in time is treated as untouched.

## Files

- `t2/snap.py`, `t2/note.sh`, `t2/defect.sh`, `t2/mv.sh`, `t2/scenes.sh`: the detector and the run scripts.
- `t2/calib.json`: the calibration output.
- `t2/notes/n*.delta.json` and `t2/notes/n*.log`: per-note results and `do` output.
- `t2/defects/*.delta.json`: per-defect results.
- `t2/wallbench/film/programs/scenes/tiles.js`: the wall program.

## Follow-up: snaps in busy scenes (2026-11-08)

This test was run after the first result. It uses the same detector, the same T = 10.98 and the same "explained" rule. The first result above stays on record.

**Result: the detector misses both planted snaps.** Both plants raise 0 new flags. Every planted snap frame that crossed the threshold was excused by the "explained" rule, because the same scene and cell already had a comparable candidate in the clean save. In a busy scene the gate's clause 2 fails.

### Plants

Each plant is a program edit in a fresh clone of the benchmark (`t2/follow/<name>`), made through `t2/plant.py`. The sequence was: save the clean film, plant, plain `./movas do`, render, then delta against the clean save. The reverse step saved the planted film, removed the plant, ran `do`, rendered, and took the delta against the planted save.

- **wall (s07, three.js wall):** I edited `film/programs/wall/choreo.js` in `tileAt`.
  - Edit: main-layer tiles in every column with `col % 4 == 1` move by `+0.13 x PITCH.y` while `floor(f / 40)` is odd. This is a square-wave position jump of 0.13 row pitch, the same fraction as the s12 400-wrap pattern jump (28/214).
  - The wall's `f` runs 6 frames behind film frames, so the snaps fall at film frames 1834, 1874, ..., 2154: 9 snaps in s07.
  - Measured jump by phase correlation: 74 design px at frame 1850 (close framing) and 28 px at frame 2090 (wider framing).
- **stage (s05, cars):** I edited `film/programs/stage/stage.js`.
  - Edit: every car's `x` gets +0.25 world units for one frame, at frames 1080, 1160, 1240, 1320 and 1400.
  - This gives 10 snap frames: the jump out and the jump back.
  - Measured jump: 18 to 20 design px horizontally.

### Results

| Plant | Flagged | New flags | Peak excess in touched frames | Planted snap frames over T | Flagged | Excused by "explained" | Reverse (unplant): new flags |
|---|---|---|---|---|---|---|---|
| s07 wall column jump (28 to 74 px) | **no** | 0 | 190.5 (planted frames: up to 160.8) | 7 of 9 | 0 | 7 | 0 |
| s05 car one-frame jump (18 to 20 px) | **no** | 0 | 54.6 | 10 of 10 | 0 | 10 | 0 |

The pixel measure itself sees the plants: the planted frames reach an excess of 12.5 to 160.8, against T = 10.98. The delta is what drops them. The s05 scene already had comparable spikes in the same cells, and so did s07. This confirms the first limit in the main result: clause 1 passed because the "explained" rule excuses every spike in a scene that already has motion. That same rule hides G1-class snaps where G1 actually occurred.

Cost was unchanged: render with a warm cache about 3 to 6 s, plus measure and delta about 4 s.

Files:
- `t2/plant.py`, `t2/follow.sh`: the plant and its run script.
- `t2/follow/*.delta.json`, `t2/follow/*.log`: results and `do` output.
