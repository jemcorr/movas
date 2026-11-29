# Architecture

This page describes how movas turns a score into a video file, and the rules a program must follow so that the render cache stays correct. It is for a developer who wants to understand or change movas. Timings and their limits are in [performance.md](performance.md). The checks are in [checks.md](checks.md).

All file references are relative to the repository root. The compositor is `runtime/reelrt.js`. Its name is historical and feeds the cache keys, so it stays.

## Overview

A render is one Deno process (`runtime/render.ts`) that drives one headless browser page (`runtime/page.js`) and a pool of ffmpeg encoders.

```
film/*.movas ──> tool/movas.ts: solve() ──> solved score (frames, times, texts, sound rows)
                                                │
runtime/render.ts ── job over /pipe ──────────> runtime/page.js (pinned headless shell)
   │                                              plan pass: frame(f) -> display list -> hash
   │ <──────── plan: hashes, text boxes, checks ──┘
   │ chunk keys -> look up .work/cache/<format>-<scale>-<preset>-<crf>/<key>.mp4
   │ ─── need: the missed chunks ──────────────>  draw: Compositor (WebGL2) -> YUV 4:2:0 -> PBO readback
   │                                              runtime/sender.js (worker): changed 16 KB blocks
   │ <──────── /frames WebSocket ─────────────────┘
   │ rebuild each frame -> loopback TCP -> ffmpeg/x264, one per chunk, at most 6 at once -> cache
   │ runtime/audio_worker.ts (runtime/mix.ts) -> audio.m4a, cached by its own key
   └─> runtime/concat.ts joins the chunks -> ffmpeg mux (+audio, +faststart) -> mp4 + manifest -> ffprobe check
```

## 1. Score and compiler

The film's source is the `.movas` files in `film/`. One line is one event: `verb id @time key=value "on-screen text"`. Times are relative to other events, in beats, seconds or frames. `tool/movas.ts` parses the lines (`parseLine`, `parseFile`), builds the film model (`loadFilm`) and solves it into frame numbers and times (`solve`). The compiler has no dependencies and runs under Deno.

The solved score holds every event's frame, the scenes with their start and end frames, the texts, the media, the panels and the sound rows. Every later stage reads this one object. On the 1,800-frame bench film, compile plus the cache keys took 0.01 s (movas 0.3.8, `docs/perf-floor.md` §3.2). `./movas check` runs the compiler and the score rules without a browser.

## 2. Launch

`./movas` is a bash launcher. It sources the film's `.movasrc`, sets `DENO_DIR` to the install's own module cache (`<install>/.deno`, filled by `./movas warm`), and runs `tool/cli.ts` under Deno. A render goes through `render.sh`, which fixes the renderer's permission set: network to `127.0.0.1` only, writes only inside the work folder, and only `ffmpeg`, `ffprobe` and the shell binary as subprocesses.

`render.ts` then does the following, in order:

1. It compiles the score and computes the chunk boundaries.
2. It starts a local HTTP server on `127.0.0.1`. The server serves the page, the runtime, the programs (the film's own first, then the tool's), the fonts and the assets. Every response carries a content security policy that allows only the page's own origin and its WebSockets. If the port is taken or is one Chromium refuses, it falls back to a free port.
3. It starts the pinned headless shell with ANGLE Metal, a window of the format's size, accelerated 2D canvas off, and one browser profile per port.
4. It hashes the runtime files, the programs, the scene modules, the fonts and the media for the cache key (section 4).

Two WebSockets connect the page to Deno. `/pipe` carries the protocol (JSON messages: `hello`, `job`, `plan`, `need`, `ack`, `done`, logs and errors). `/frames` carries only pixels. A page that reaches a socket before its handler exists is held in a queue, so a fast shell cannot hang the render.

The page bans `Math.random`, `Date.now`, `performance.now`, `crypto.getRandomValues`, `crypto.randomUUID` and a `Date` with no time. It also reports any request to another host. A blocked request fails the render and names the URL.

## 3. The plan pass

When the page says `hello`, Deno sends the job: the solved score, the fonts, the format, the scale, the frame segments, the program hashes and the list of modules to install. The page installs every module (scene functions and GL programs) and then runs the plan pass. Deno starts the audio mix at the same moment (section 8).

The plan pass draws no pixels. For each frame, the page calls `film.frame(f)`, which returns a display list: plain JSON ops such as `fill`, `rect`, `text`, `words`, `image`, `shadow`, `html`, `gl` and `group`. The page hashes the list's JSON. If the list names a GL program, the hash also takes that program's code hash, because a GL program's pixels are not in the list. In the same pass, the page measures every text box and collects the data the checks read: minimum text size, collisions, occlusion, text off the frame, text overflowing its container, dead air, flat frames, the first frame of each text, and the keys no program read. Plan-only passes also run the motion check (`runtime/motion.js`).

The page returns the hashes, the text boxes and the check data, never pixels. On the 1,800-frame bench film, the plan pass took 114 to 118 ms in a cold, sandboxed render (movas 0.3.9, `docs/perf-gap/REPORT.md` §3). The plan computed inside the page took 0.05 to 0.06 s on a warm machine (movas 0.3.8, `docs/perf-floor.md` §3.2).

## 4. Chunks and the content-addressed cache

Deno groups frames into chunks. A chunk boundary falls on every scene start and then every 30 frames inside the scene (`--chunk`, default 30). A scene that only moves in time therefore keeps the same chunks.

Each chunk's key is a SHA-256 over these inputs:

| Part | What it holds |
|---|---|
| runtime key | `runtime/reelrt.js`, `runtime/canvas-defaults.js`, `runtime/page.html`, `runtime/page.js`, `runtime/fonts.ts`, `programs/lib.js` |
| encoder settings | format id, scale, preset, crf, chunk size, fps, x264 threads |
| font key | the content of every font file in the public `fonts/` folder |
| media key | the content of every clip, image and model the score names |
| scene key | every scene module and every file it imports, transitively |
| GL renderer | the renderer string the page reports |
| frame hashes | the display-list hash of every frame in the chunk, in order |

A program's own code joins the key through the frame hashes. Its hash covers every `.js` file under the program's folder and every module those files import.

The cache lives in `.work/cache/<format>-<scale>-<preset>-<crf>/<key>.mp4`. Two chunks with the same key share one file. A chunk is written to a temporary file and renamed into the cache only after the whole render finished cleanly.

Three consequences follow from the key:

- **Preview and master never share entries.** Scale, preset and crf are in the key and in the folder name. A preview chunk is half size and encoded with other settings, so serving it to a master would be wrong. The same holds for `--final` against the default: the first `--final` render draws every frame.
- **A shift of whole chunks still hits.** The key holds the frames' hashes, not their frame numbers. If a note moves a later scene in time and its display lists stay the same, its chunks have the same keys and come from the cache. Inside the edited scene, the chunks after the edit hit only when the shift is a multiple of the chunk size (`docs/research-alternatives.md` §3.5).
- **Some inputs are not in the key.** The shell build and the ffmpeg build are not in it. A change of either does not miss the cache, so render with `--nocache` after one.

A note render therefore draws only the chunks whose display lists changed. On the bench film, a render with nothing to draw took 0.75 s in the bench sandbox (movas 0.4.0, `docs/bench/lean-study.md`, P4 re-run with `--final`).

## 5. Drawing and readback

Deno sends the page a `need` message with the missed chunks, in film order. Purity's renders can ask for a shuffled order (section 11). For each frame, the page builds the display list again and the compositor draws it on the page's one WebGL2 context, into an RGBA8 target:

- Before the first draw call of a frame, the compositor makes every texture the list needs (text bakes, shadows, images). On ANGLE Metal, a texture made between two draws of a frame moved a few pixels of that frame by one level.
- It skips ops that a later opaque full-frame fill covers, and caches GL state and uniforms between ops.
- Text is drawn on a 2D canvas and uploaded as a texture. 2D canvas runs in software (`--disable-accelerated-2d-canvas`, and `willReadFrequently` on the compositor's own canvases). With GPU 2D canvas, two readback paths once gave different pixels for the same frames.
- An `html` op is baked once per distinct HTML: the HTML and CSS go into an SVG `foreignObject`, with the fonts inside the SVG, and the decoded image becomes a texture. A hidden DOM copy of the same HTML gives the words and boxes that the checks read.
- A `gl` op runs a program the film installed. `draw(params)` gets a cleared, transparent framebuffer of the format's size. `texture(params)` lets a program with its own renderer (three.js) draw anywhere and return a texture. The compositor resets its own state after each call.

When a frame is drawn, three shader passes convert it to planar YUV 4:2:0 (one R8 plane for Y, two half-size planes for U and V). The page reads the planes into a pixel-pack buffer and sets a fence. Up to 6 reads are in flight, so the GPU can run ahead. A frame at 1080x1920 is 3.1 MB.

## 6. How frames leave the page

The page hands each frame's buffer to `runtime/sender.js`, a worker with its own WebSocket to `/frames`. On the page's main thread, the slices of a large WebSocket message waited behind every draw and readback. In the worker they run on a thread of their own.

The sender compares each frame with the previous one in 16 KB blocks. It sends a header (frame length, block size, one flag byte per block) and only the blocks that changed. On the bench film, 18.1% of 16 KB blocks change from one frame to the next (`docs/perf-gap/REPORT.md` §3). Deno rebuilds each frame whole from the frame before it, in arrival order, before it hashes or encodes it. The encoder therefore gets the same bytes as without the delta.

Flow control has two limits. The page waits for an ack once 12 frames are unacked (`--window`). Deno acks each frame once it is queued for its encoder, with at most 60 frames queued but not yet written (`--feedq`, about 187 MB at 1080x1920).

## 7. Encoding

Each chunk gets its own ffmpeg process. At most 6 run at once (`--encoders`). Each encoder reads raw `yuv420p` frames from a loopback TCP connection with a 4 MB receive buffer, not from a stdin pipe. A macOS pipe moves at most 64 KB a step, so a 3.1 MB frame cost about 50 wakeups on each side.

The x264 arguments are `-preset <p> -crf <n> -g 30 -keyint_min 30 -sc_threshold 0 -threads 3`. Every chunk is therefore one closed GOP that starts on a keyframe, and chunks can be joined without re-encoding. The output is tagged BT.709, TV range. With `--preset=vt` the encoder is `h264_videotoolbox` with `-q:v <crf>` and High profile. The render modes and their settings are in [performance.md](performance.md#render-modes).

## 8. Audio

The mix runs in a Deno worker (`runtime/audio_worker.ts`) beside the page, from the moment the page gets its job. `runtime/mix.ts` decodes each clip once to 48 kHz stereo float32 and keeps the result in `.work/clips`. It then sums the bed and the sound rows at the sample times of the solved score: one bed gain per film frame, ducking, and the stems `bed`, `impact`, `ui`, `synth` and `vo`. ffmpeg encodes the sum to AAC with `aac_at` (macOS AudioToolbox), 320 kb/s for a master and 128 kb/s for a preview.

The mix has its own cache key: the sound rows, ducks, clock, trim, duration and mix options, the clip files' names and sizes, the preview flag, and the hash of `mix.ts`. A note that moves no sound reuses the mixed file. The key holds clip sizes, not clip contents, so a clip replaced by one of the same size is not mixed again. Only the final mux waits for the mix.

## 9. Concat, mux and the read-back check

`runtime/concat.ts` joins the chunk files in Deno into one video-only mp4. It writes the same packets and timestamps that ffmpeg's concat demuxer would, without that demuxer's per-file probe (about 10 ms per chunk). Any input it does not expect makes it throw, and `render.ts` falls back to the concat demuxer. One ffmpeg call then muxes the audio with `-c copy` and moves the index to the front (`+faststart`).

Last, `ffprobe` reads the output back. The render fails (exit 5) unless the size, frame rate, frame count, video and audio durations and BT.709 colour tags match what was asked. On the bench film, concat took 72 to 80 ms and the read-back check 40 to 52 ms (movas 0.3.9, `docs/perf-gap/REPORT.md` §3).

## 10. The manifest

Each render writes `<out>.manifest.json` beside the file. It holds the movas version, the output path and size, the shell path and the GL renderer, the encoder settings (format, size, fps, scale, preset, crf, threads, chunk size, pixel format, `encKey`, `keyBase`, audio codec and bitrate), the range, whether the cache was off, the frame counts, and every chunk as `{id, from, frames}`. When the mix ran, it also holds the peak level and the clipped runs. `verify` and `purity` read it.

## 11. The state-isolation contract

The cache serves a chunk drawn in one render to every later render. That is safe only when a frame's pixels depend on its display list and nothing else. A note render can start at any chunk, on a fresh page, after a history that a full render never gives that chunk. Programs must therefore follow these rules (`./movas help gl` prints the full contract):

- **Leave no GL state behind, and set every state you depend on.** This covers blend, depth, scissor, the bound framebuffer and the unpack state (`UNPACK_FLIP_Y_WEBGL`, `UNPACK_PREMULTIPLY_ALPHA_WEBGL`, `UNPACK_COLORSPACE_CONVERSION_WEBGL`). The compositor's own `upload()` sets all three unpack values before each texture upload. A three.js program calls `renderer.resetState()`.
- **Use seeded randomness.** The page bans `Math.random` in frames. three.js calls it when it loads and when it builds objects, so programs load it through `loadThree(seed, [addons])` from `runtime/seeded.js`. Other code that needs random numbers runs inside `withSeeded(seed, fn)`. Overlapping calls are safe.
- **`params` must hold everything the picture depends on.** `params` is part of the frame's hash. A value read from a closure the hash does not see, such as a frame counter or a cache filled on another frame, makes cached frames wrong.

The FLIP_Y leak is the reason for the purity check. A program that drew a wall of tiles set `UNPACK_FLIP_Y_WEBGL` for its atlas and never reset it. In a render that started mid-film, the next compositor upload inherited it and baked an image upside down. The cache then served those frames to full renders. The fix makes `upload()` set every unpack value itself.

`./movas purity` finds this class of bug. It renders the film once in order as the reference. Then it renders one fresh page per scene: each page draws its scene's first chunk first, then a seeded random share of the other chunks in random order. It compares raw-frame hashes taken before the encoder (`render.ts --hashonly --shuffle --firsts --group`, half scale by default). Renders vary a little from run to run, so a scene with at most 2 differing frames passes as noise (`--noise`). A state leak shows as a run of frames: the FLIP_Y leak changed 462 of 465 frames in its scene (`tool/purity.py`). After an edit in `film/programs/`, the next `./movas do` runs purity itself, unless the film's last purity run took over a minute; then `do` asks for `./movas purity`. See [checks.md](checks.md).

## 12. Files

| File | Role |
|---|---|
| `movas` | Bash launcher: reads `.movasrc`, sets `DENO_DIR`, routes subcommands, runs `tool/cli.ts` |
| `render.sh` | The renderer's permission set; runs `runtime/render.ts` |
| `tool/movas.ts` | Compiler: parses the score and solves it into frames |
| `tool/cli.ts` | Command-line interface: `check`, `render`, `look`, `do`, `report`, `help` and the rest |
| `tool/do.ts`, `tool/do_edit.ts` | The `do` command: note edits and their checks |
| `tool/purity.py` | The purity check |
| `runtime/render.ts` | Render driver: server, shell, plan, cache keys, encoders, audio, concat, check, manifest |
| `runtime/page.html`, `runtime/page.js` | The page: bans, plan pass, checks data, draw loop |
| `runtime/reelrt.js` | Compositor: draws display lists on WebGL2, bakes text and HTML, YUV readback |
| `runtime/sender.js` | Frame sender worker: delta blocks over `/frames` |
| `runtime/motion.js` | Motion check, run in plan passes |
| `runtime/scan.js` | Per-frame scan that `./movas film` reads |
| `runtime/seeded.js` | `withSeeded` and `loadThree` |
| `runtime/fonts.ts` | Font faces from the public `fonts/` folder |
| `runtime/mix.ts`, `runtime/audio_worker.ts` | Audio mix and its worker |
| `runtime/concat.ts` | mp4 chunk joiner |
| `programs/film.js`, `programs/lib.js`, `programs/formats/` | The tool's generic programs |
