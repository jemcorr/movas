# Retro

## What I did
1. Read FILM.md, package.json, remotion.config.ts, and checked public/ against MANIFEST.sha256 with `shasum -c`.
2. Wrote the math, the WebGL2 engine, the shaders, the text and the scenes: src/math.ts, src/engine.ts, src/glsl.ts, src/text.ts, src/scenes.ts, src/Film.tsx, src/Root.tsx.
3. Wrote scripts/audio.mjs, which synthesizes the mix to public/mix.wav, then measured it with `ffmpeg -af ebur128=peak=true`.
4. Ran `npx remotion still` and `npx remotion render --sequence --frames=<24 parity frames>`, then looked at the frames on a contact sheet.
5. Ran `npx remotion render Film out/master.mp4 --image-format=png --crf=14 --color-space=bt709 ...`, then checked the result with ffprobe, ebur128, AAC cross-correlation and PSNR.

## Where the tool helped
- `--gl=angle` (already set in remotion.config.ts) gave WebGL2 with EXT_color_buffer_float in headless Chrome. The first still rendered in 8 s.
- The render with `--frames=60,135,...` and `--sequence` wrote 24 PNGs in about 4 s, which made the visual check fast.
- The full master of 2,700 frames rendered and encoded in roughly 2 minutes at concurrency 6. The log ended with "+ out/master.mp4 313.9 MB".
- `--color-space=bt709` produced streams tagged bt709/bt709/bt709 with tv range (shown by ffprobe).

## Where the tool got in the way
- remotion.config.ts sets `setVideoImageFormat("jpeg")`. I expected lossless frames by default; to get them I had to pass `--image-format=png`.
- Remotion has no float pipeline, so I wrote every layer, blur and bloom myself in raw WebGL2.

## Errors and recoveries
- `mkdir` in the system scratchpad failed with "Operation not permitted" because of the sandbox. I used out/st instead.
- Combined PSNR/riser check command: exit 1 (bad ffmpeg select quoting). I split it into separate commands, quoting `select='eq(n,F)'`.

## What I would want from the tool
- A documented float/HDR offscreen compositing helper (blur, add, over on float buffers). It would have saved writing engine.ts.
- A note in the render skill that the template config uses JPEG frames. It would have saved checking the config for quality loss.

## Time and tokens
About 60 minutes. The longest step was writing src/scenes.ts and src/glsl.ts (about 25 minutes).

## Confidence
medium. I did not compute a float64 reference render, so per-frame parity against the scorer's thresholds is unmeasured.
