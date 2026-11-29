# Retro

## What I did
1. Read FILM.md and probed assets, encoders and the uharfbuzz API (`ffprobe` on assets/sfx, `draw_glyph_with_pen` test).
2. Wrote film/core.py, text.py, rows.py, scenes.py, audio.py and render.py, plus render.sh.
3. Checked the test vectors (`python -c ... hs(1) ... mulberry(1001,4)`): all matched F4.
4. Rendered the F17 parity frames to PPM and PNG contact sheets with `python -m film.render frame N`, then inspected them.
5. Ran the chunked parallel render (`python -m film.render video`), muxed it with the concat demuxer plus f32le audio, and checked the result with ffprobe and ebur128.

## Where the tool helped
- numpy plus Accelerate BLAS: a 5760x1080 by 1080x1080 matmul took 0.021 s, so Gaussian blur became exact banded matrix products.
- uharfbuzz `draw_glyph_with_pen` returned TrueType outlines directly (`('M', ((83.0, 1265.0),))...`), so text needed no extra library.
- ffmpeg `ebur128=peak=true` on out/mix.f32 printed `I: -22.8 LUFS`, `Peak: -4.7 dBFS`, which matches F5.1 exactly.

## Where the tool got in the way
- There is no rasteriser or ray tracer, so every primitive is hand-written. S2 took 12-22 s per frame single-threaded, and 53 s per frame once the shared machine reached load 70-120.
- The libx264 `-color_primaries/-color_trc` flags did not appear in the stream: ffprobe showed `color_transfer=unknown`. I fixed it with `-bsf:v h264_metadata` and `setparams`.
- The sandbox blocked writing to the scratchpad (`Operation not permitted`), `ps` and `top`, so I used out/test and pgrep.

## Errors and recoveries
- `bonds_alpha`: `ValueError: operands could not be broadcast` (I indexed the wrong array). Fixed by indexing `dm[bid]`.
- Writing out/test/trace_new.py into the scratchpad: `Operation not permitted`. I rewrote it under out/test.
- Video run 1: `IndexError: index 213 is out of bounds` in `trace`. The skip above y=2.6 jumped past t_lim. I capped t0 at tlim and restarted.
- Run 2 was too slow under load (790 s per chunk). I stopped it, added banded blur, float32 S7 and faster S6 shading, and resumed from the .done markers.

## What I would want from the tool
- A vectorised polygon/stroke rasteriser with area coverage: it would have saved writing the SDF and scanline code.
- A GPU or compiled shader path for per-pixel loops (ray DDA, fbm): it would have saved the restart for speed.
- An encoder preset that tags colour in the stream: it would have saved the h264_metadata step.

## Time and tokens
About 65 minutes. The longest step was the full render, about 35 minutes over two runs on a heavily loaded machine.

## Confidence
medium. I did not measure against the float64 reference or the scorer's thresholds, and I did not re-run render.sh end to end after the final edits.
