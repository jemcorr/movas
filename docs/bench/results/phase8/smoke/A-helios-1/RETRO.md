# Retro

## What I did
1. Read FILM.md, llms.txt, the renderer skill, and the renderer dist (seek-shim.js, FFmpegBuilder.js, DomStrategy.js) to learn how renderAt and audio work.
2. Wrote tools/audio.mjs, which builds audio/mix.wav (`node tools/audio.mjs`; ebur128 printed -22.8 LUFS, -4.7 dBFS).
3. Wrote film.js (WebGL2 + Canvas2D) and index.html, then checked the parity frames with `node tools/shot.cjs 60 135 ...` and a montage.
4. Rendered with `npx @helios-project/cli render ... --quality 12 --concurrency 4` to out/raw.mp4.
5. Ran `tools/master.sh` to make out/master.mp4 (High, BT.709, AAC 48k), then ran `tools/check.sh`.

## Where the tool helped
- seek-shim.js:8 `PAGE_SEEK_HOOKS = ['renderAt', '__render', 'seek']`, and async hooks are awaited, so one async renderAt drove everything.
- DOM mode found the `<audio>` tag: the log printed "[DomScanner] Discovered 1 audio/video tracks" and the mp4 had aac 48000 Hz stereo.
- WebGL2 with EXT_color_buffer_float worked in the bundled browser, so per-pixel scenes rendered in about 30 ms of CPU time each.
- `--concurrency 4` split the job into 4 chunks of 675 frames and joined them into exactly 2700 frames.

## Where the tool got in the way
- render.sh/CLI give `-preset ultrafast` with no profile choice and no colour tags (FFmpegBuilder.js:235), and the DOM capture goes through JPEG q90 (DomStrategy.js). I expected High/BT.709 to be settable. I re-encoded with ffmpeg instead.
- Plain Playwright could not launch: "Executable doesn't exist ... chromium_headless_shell-1255". I used PUPPETEER_EXECUTABLE_PATH, which the CLI picks up.
- Chunks ran unevenly: one worker went at about 4 fps and three at about 0.7 fps.

## Errors and recoveries
- `node $SCRATCHPAD/probe.cjs`: "Operation not permitted". I moved the scripts to tools/.
- `node tools/probe.cjs`: "Executable doesn't exist". I passed executablePath from PUPPETEER_EXECUTABLE_PATH.
- `render --duration 0.2`: "Starting capture for 0 frames", then ffmpeg failed. I used --duration 1.
- The first full render was killed by my Bash background timeout (10 min) at about 80%. I reran it with a 60 min timeout, and it exited 0.

## What I would want from the tool
- CLI flags for x264 profile, preset and colour tags, which would remove the master.sh re-encode.
- A PNG/lossless intermediate option on the CLI for DOM mode, which would remove the JPEG loss.
- A `render --frames 60,135,...` stills command, which would replace my Playwright shot harness.

## Time and tokens
About 45 minutes of work plus about 30 minutes of rendering. The longest step was writing film.js.

## Confidence
medium. I did not compare any frame against a float64 reference of FILM.md's formulas, and I did not cross-correlate the riser in the decoded AAC.
