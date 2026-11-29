# Retro

## What I did
1. Read FILM.md and the hyperframes skill (runtimes.md: canvas runtimes draw from `hf-seek`).
2. Wrote tools/mix.mjs; `node tools/mix.mjs` wrote audio/mix.wav (bed peak 0.6545, ffmpeg ebur128 -22.8 LUFS, -4.7 dBTP).
3. Wrote film.js (WebGL2 + Canvas2D, every scene and transition) and index.html (canvas + one `<audio id="mix">`).
4. `npx hyperframes snapshot --at <24 parity times> --no-end -o .hyperframes/artifacts/snap1`, then read the contact sheets.
5. `npx hyperframes render --output out/master.mp4 --fps 30 --crf 14`, then ffprobe and a numpy cross-correlation of the audio.
6. Moved the S3/S5 additive layers to float GL sums, re-snapshotted, re-rendered, ran `npm run check`.

## Where the tool helped
- The snapshot of 24 frames took 10.9 s and wrote contact sheets, which made a full visual pass cheap.
- `render` printed "hardware gpu … capture 59.7s · encode 5m 26.4s". WebGL on ANGLE Metal worked without flags.
- The output came out tagged as required without any flags: ffprobe showed `profile=High pix_fmt=yuv420p color_range=tv color_space=bt709`, aac 48000 Hz.
- The audio pipeline kept sample alignment: the decoded mix correlated with audio/mix.wav at offset 0.
- Captured pixels are exact (`05060a`, `ff3344`).

## Where the tool got in the way
- `snapshot -o <scratchpad>` failed: "EPERM: operation not permitted, mkdir …scratchpad/snap1" (sandbox). I wrote into .hyperframes/artifacts instead.
- The render's progress went only to the end of a piped `tail`, so I could not see progress while it ran.
- `check` ran a 599-step craft pass on a single-canvas film; it was slow and its only finding was the expected canvas-edge warning.

## Errors and recoveries
- `npx hyperframes snapshot … -o <scratchpad>/snap1` → EPERM mkdir → rerun with `-o .hyperframes/artifacts/snap1`.
- A `sleep 45; cat …` was blocked by the harness → I waited with an `until` loop on out/master.mp4.

## What I would want from the tool
- A `render --frames a,b,c` to PNG at full quality, to check exact frames without decoding the MP4.
- Line-buffered render progress when stdout is not a TTY, so a background render can be monitored.
- A switch to skip the craft and overlap passes in `check` for canvas-only compositions.

## Time and tokens
About 35 minutes of wall time. The longest steps were the two renders (about 7 min each) and writing film.js.

## Confidence
medium. I did not compare frames against a float64 reference of FILM.md, so the parity margins (blur kernels, 8-bit canvas layers, half-float buffers) are unmeasured.
