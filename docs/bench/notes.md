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
