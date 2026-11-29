# Note cards for "Four strokes"

Draft, 2026-11-24. The notes of `notes.md`, rewritten for `film-engine.md`, with the same blocks and the same kinds of change. `wording` is the exact text of the launch prompt, the same on every arm. It names elements by their on-screen text, never by a tool's ids.

Fields as in `notes.md`: `element` (id in `film-engine.md`), `lever` (the one thing the note may change), `locked`, `window` (`frames` first and last, `audio_s` start and end; `null` means nothing in that track may change), `expect` (what the scorer tests), `caps` (wall minutes, output tokens).

## Small notes, block C

```json note-N1
{
  "id": "N1", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the last scene, the line under the rev counter should read: At 3,000 rpm, each cylinder | fires 25 times a second. Keep it on two lines, broken where the | is. Nothing else changes.",
  "element": "s6.fact", "lever": "the words of that line",
  "locked": ["Same font, size, colour and centre.", "It still appears on frame 1695 with its tick.", "Every frame number and every sound stays."],
  "window": {"frames": [1695, 1799], "audio_s": null},
  "expect": {"new_text": "At 3,000 rpm, each cylinder fires 25 times a second.", "old_text": "Each cylinder now fires 25 times a second.", "read_frames": [1705, 1747, 1797], "region": [0, 1170, 1080, 1320], "film_frames": 1800}
}
```

```json note-N2
{
  "id": "N2", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "Regroup the opening title as three groups: \"How a four-stroke\" / \"engine\" / \"works.\" The word engine takes the accent colour, and no other word does. The three groups stay on the three hits they are on now.",
  "element": "s1.g1, s1.g2, s1.g3", "lever": "which words are in which group, and which word has the accent",
  "locked": ["Group frames stay 15, 45 and 75.", "The three lines keep their positions, font and size.", "The three impact sounds keep their frames and levels.", "The sub-line does not change."],
  "window": {"frames": [15, 179], "audio_s": null},
  "expect": {"groups": [{"text": "How a four-stroke", "frame": 15, "accent": false}, {"text": "engine", "frame": 45, "accent": true}, {"text": "works.", "frame": 75, "accent": false}], "region": [0, 600, 1080, 1000], "accent": "accent", "hue_tol_deg": 10, "impacts_s": [0.5, 1.5, 2.5]}
}
```

```json note-N3
{
  "id": "N3", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the cylinder scene, bring the Spark plug label in two beats (30 frames) earlier, with its tick. Every other label, sound and motion stays where it is.",
  "element": "s2.l_spark", "lever": "the frame the Spark plug label arrives on",
  "locked": ["The label keeps its plate, line, dot and position.", "The other five labels keep their frames.", "The film keeps 1,800 frames."],
  "window": {"frames": [420, 449], "audio_s": [13.9, 15.1]},
  "expect": {"label_frame": 420, "frames_earlier": [29, 31], "tick_ms_earlier": [967, 1033], "unchanged_events_tol_frames": 1, "film_frames": 1800}
}
```

```json note-N4
{
  "id": "N4", "block": "C", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the pressure chart, add the whoosh sound at volume 0.4 at the moment the dot first reaches BDC, the end of the intake stroke. The picture stays as it is.",
  "element": "a new sound in S5", "lever": "one new sound row",
  "locked": ["No frame of the picture changes.", "No other sound changes.", "The asset is sfx/whoosh.wav, unedited."],
  "window": {"frames": null, "audio_s": [44.5, 45.8]},
  "expect": {"asset": "whoosh", "frame": 1350, "tol_frames": 1, "level_db": [-10.5, -6.0]}
}
```

## Medium notes, block D

```json note-N5
{
  "id": "N5", "block": "D", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "In the cylinder scene, add a seventh label, Cylinder wall, pointing at the middle of the left wall. It comes in two beats after the Spark plug label, with the same tick, and looks like the other labels. Its plate sits left of the wall, above the Connecting rod plate's highest point.",
  "element": "a new label in S2", "lever": "one new label with its tick",
  "locked": ["The six labels keep their frames, plates and anchors.", "The cutaway does not change.", "S2 keeps its frames 180 to 599 and the film keeps 1,800 frames."],
  "window": {"frames": [480, 599], "audio_s": [16.0, 16.2]},
  "expect": {"new_text": "Cylinder wall", "frame": 480, "tick_s": 16.0, "anchor": [360, 935], "anchor_tol_px": 24, "plate_box_max_y": 1062, "plate_x_range": [0, 340], "read_frames": [490, 540, 597]}
}
```

```json note-N6
{
  "id": "N6", "block": "D", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "Make the pressure chart a compression ratio of 8 to 1 instead of 10 to 1. The curves follow the ideal cycle at 8:1 with the same peak factor of 3, the line under the chart reads Ideal Otto cycle, 8:1, and the efficiency line shows the ideal efficiency at 8:1, rounded to a whole percent. The chart keeps its axes and scale. Timing stays.",
  "element": "s5.trace, s5.cycle, s5.eff", "lever": "the compression ratio of the P-V diagram and the two lines that state it",
  "locked": ["Axes, labels, scale and the dot's timing stay.", "Every sound stays.", "The engine in S4 does not change."],
  "window": {"frames": [1290, 1559], "audio_s": null},
  "expect": {"ratio": 8, "volume_px": {"tdc": 223.6, "bdc": 739.1}, "p_end_compression": 18.38, "peak": 55.14, "cycle_text": "Ideal Otto cycle, 8:1", "eff_text": "Ideal efficiency: 56%", "measure_frames": [1350, 1440, 1545], "trace_tol_px": 6}
}
```

`volume_px` assumes the volume axis keeps its scale (`x = 150 + 73.636 * V`) with V from 1 to 8; the scorer reads the loop's right end at x 739.1.

## Creative notes, block E

```json note-N7
{
  "id": "N7", "block": "E", "model": "sonnet", "effort": "low", "caps": [15, 80000],
  "wording": "In the four-cylinder scene, the camera should slowly orbit a quarter turn around the engine over the whole scene, ending with a view from the front left. The number plates still ride on their pistons.",
  "element": "s4.model, s4.plates", "lever": "the S4 camera path",
  "locked": ["The firing order, firing frames and their sounds stay.", "Caption and firing-order line stay.", "No other scene changes."],
  "window": {"frames": [900, 1259], "audio_s": null},
  "expect": {"review": "owner", "smooth_path": "plate of cylinder 1", "plates_follow_pistons": true}
}
```

```json note-N8
{
  "id": "N8", "block": "E", "model": "sonnet", "effort": "low", "caps": [15, 80000],
  "wording": "In the four-strokes scene, linger on the power stroke: it should take twice as long as each other stroke, so the bang lands harder. The scene keeps its length, and the spark and its sounds still mark the start of each power stroke.",
  "element": "s3.engine, s3.stroke, s3.chips, s3.spark1, s3.spark2", "lever": "how crank angle maps to frames in S3",
  "locked": ["S3 keeps frames 600 to 899.", "Stroke names, chips and gas colours still follow the stroke.", "No other scene changes."],
  "window": {"frames": [600, 899], "audio_s": [20.0, 30.0]},
  "expect": {"review": "owner", "power_to_other_duration_ratio": [1.8, 2.2], "spark_at_power_start": true}
}
```

## Follow-up note, block F

```json note-F1
{
  "id": "F1", "block": "F", "model": "sonnet", "effort": "low", "caps": [10, 50000],
  "wording": "One more: in the last scene, Bang. should be paper white like the other three words, and Blow. takes the accent colour instead. Give me a half-resolution preview.",
  "element": "s6.w3, s6.w4", "lever": "which word has the accent",
  "locked": ["Frames, positions and sounds of the four words stay."],
  "window": {"frames": [1740, 1799], "audio_s": null},
  "expect": {"accent_word": "Blow.", "paper_words": ["Suck.", "Squeeze.", "Bang."], "preview": true}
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
