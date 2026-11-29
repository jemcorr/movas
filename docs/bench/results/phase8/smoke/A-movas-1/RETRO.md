# Retro

## What I did
1. Read FILM.md. Ran `./movas brief`, `./movas help` and `./movas help programs`.
2. Wrote `film/audio/make_mix.py` (numpy) to render the F5 mix to `film/audio/mix.wav`. Measured it with ffmpeg ebur128: -22.8 LUFS, -4.7 dBTP.
3. Wrote `film/programs/scenes/s01.js` and `film/programs/sand-shaders.js`: one scene, a WebGL2 float pipeline, Canvas2D layers. Set up `film/s01-open.movas` (text rows, `end @start+2700f`) and `film/film.movas` (`music bed file=../film/audio/mix.wav`).
4. Checked the parity frames with `./movas look <frames>` and ffmpeg contact sheets.
5. Ran `./movas save`, `./movas do`, `./movas render` and `./movas purity`. Copied `.work/out/master.mp4` to `out/master.mp4`.

## Where the tool helped
- `./movas look 135 205 247 ...` gave 8 frames in 9 s, and each was the real encoded frame.
- `./movas render` drew 2,700 frames in 90 parallel chunks in about 4-5 min. Its JSON reported `"conformance": {"ok": true ... "frames": 2700}`.
- The `music bed` line took my float WAV unchanged: the decoded master measured -22.8 LUFS, the same as my mix, with lag 0.
- `./movas purity` printed "PASS purity: 2700 frames ... 0 frames differ".
- An OffscreenCanvas WebGL2 context with EXT_color_buffer_float worked inside a program, on ANGLE Metal.

## Where the tool got in the way
- I expected the second `./movas render` to redraw after my shader edit. It printed `"chunksDrawn": 0`: the cache keys on the display list, which did not change. I added a VERSION token to the image key.
- `./movas do` printed "NOT DONE: there is no saved version to compare with. Run ./movas save first."
- The render went to `.work/out/master.mp4`, not `out/`.
- Text drawn inside my image gives 34 `text.notdrawn` warnings. The checks only read text ops.

## Errors and recoveries
- ffmpeg contact sheet to the scratchpad: "Operation not permitted" (sandbox). I wrote it to `.work/` instead.
- `./movas help gl`: "no scene gl". I used `help programs`.
- `./movas render` (second run): it drew 0 chunks. I versioned the image key and rendered again.
- ffmpeg `-vsync`: "Unrecognized option". I used `-fps_mode passthrough`.

## What I would want from the tool
- A cache key that includes the program source hash. That would have saved one wasted render and the debugging.
- `render --out <path>`. That would have saved the copy step.
- A documented way to register text drawn inside a GL or image op, so `text.notdrawn` can be checked.

## Time and tokens
About 45 minutes. The longest step was writing the engine and shaders (about 15 minutes), then the renders (about 5 minutes each).

## Confidence
medium. I did not compare frames numerically against an independent float64 reference render.
