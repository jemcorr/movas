# Retro

## What I did
1. Read FILM.md, AGENTS.md, SKILL.md, references/javascript.md, output.md and media-audio.md. Ran `givemotion doctor` (it reported Chromium headless shell, ffmpeg 9.1 and x264).
2. Wrote tools/mkaudio.js to build audio/mix.wav (F5 bed, effects and events). `ffmpeg ebur128` measured -22.8 LUFS and -4.7 dBTP.
3. Wrote index.html with one `<canvas>` and one `<audio>`, and film.js, a WebGL2 pipeline that draws frame f in `gm.onFrame`.
4. Checked the 24 parity frames with `givemotion still --frame N` in parallel, plus contact sheets.
5. Fixed speed, then ran `givemotion render index.html -o out/master.mp4`. Verified the result with ffprobe, a riser cross-correlation and ebur128.

## Where the tool helped
- `gm.log` in a probe page printed the WebGL renderer during `check` ("ANGLE … SwiftShader", "cbf true"). That told me float buffers work.
- `still --frame N` gave exact frames, and 8 ran in parallel in about 33 s.
- `--props '{"skip":…}'` with `render --frames 30-59 --no-cache` let me ablate parts of the scene. Turning off grains raised speed from 0.4 to 1 fps.
- Audio muxing was exact. The riser landed at delta 0 samples, and the output was AAC at 48 kHz.

## Where the tool got in the way
- `check index.html` ran for more than 2 minutes without output (piped through tail), so I stopped it. The final `check` finished, but it flagged the intended holds as `[still]`.
- The first full render ran at 0.8 fps. Render logs give no time per stage, and `performance.now` is virtual, so I could not profile inside the page.
- The colour transfer tag is hardcoded to `iec61966-2-1` (src/ffmpeg.js:75). The film asks for BT.709.
- The render line says "the page uses requestAnimationFrame". My code does not call it.

## Errors and recoveries
- `sleep 90; …` was blocked by the harness. I switched to until-loops.
- The first full render was too slow (0.8 fps, ETA 55 min). I stopped it, moved large blurs to half resolution (no gain) and moved grains to instanced GL (5.8 fps in S1). Then I re-rendered: 1488 s in total.
- Background waits hit the 600 s limit twice. I re-armed them.

## What I would want from the tool
- Per-frame timing in the render or check log, split by script and capture. It would have saved the ablation runs.
- A `--color-trc` render option. It would have fixed the transfer tag.
- A `render --frames` list of single frames to a PNG folder. It would have replaced the parallel `still` calls.

## Time and tokens
About 60 minutes. The longest step was the full render (about 25 min), then writing film.js.

## Confidence
Medium. I did not compare frames numerically against a float64 render of the formulas. I checked parity only by eye.
