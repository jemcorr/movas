# Retro

## What I did
1. Read SKILL.md, references/api.md, references/audio.md and FILM.md.
2. Probed the fframes API with deliberate compile errors (`cargo build`) to find `fframes::ttf_parser`, `fframes::rayon`, `usvgr::PreloadedImageData`, `EncoderOptions` fields and `YuvMatrix`.
3. Wrote src/audio.rs (F5 synthesis and mix to audio/mix.wav) and src/film.rs (CPU renderer for all scenes and transitions); src/lib.rs passes each frame as one image; src/main.rs loads the mix at runtime and sets BT.709 + 48 kHz.
4. Checked parity frames with `R frame ... -o frames` and ffmpeg contact sheets; checked audio with ffmpeg ebur128 and a Python sample scan of a test render.
5. `R render -o out/master.mp4`, then ffprobe.

## Where the tool helped
- `R frame 60,135,205,247,300,450 -o frames` rendered six full-size PNGs in about 6 s.
- `R timeline` printed `audio mix.wav 0.000s..90.000s`, confirming the runtime-loaded track.
- Compiler errors exposed the API: `ImageKind::DATA(Arc<PreloadedImageData>)`, fields `data, width, height, id`.
- `render_frame panicked at frame 860 (28.667s)` in the log named the exact frame.

## Where the tool got in the way
- `cargo doc` failed ("fetch failed"), so the API was only discoverable through compile errors.
- Default render: `color_space=smpte170m`, audio `sample_rate=44100`; I expected F1-style defaults and had to set `color_matrix`, x264-params and `audio_encoder_options.sample_rate`.
- `render` printed no progress into a redirected log, so I could not see how far it was.
- Full render took 1294 s; CPU use was low compared to wall time (test: user 12.8 s, real 35 s for 60 frames).

## Errors and recoveries
- `cp` to scratchpad: "Operation not permitted" → kept temp files inside the project.
- `main.rs`: expected `&EmptyMedia`, found `&CombinedMediaProvider` → passed the static media to the video.
- `sample_rate: Some(48000)`: expected `usize` → used `48000`.
- First full render: panic "index out of bounds: len 1080, index 1080" at frame 860 (card shadow layer starting off-screen) → clamped Layer origin, re-tested frames 860/861 and 28 boundary frames, re-rendered.
- My wait loop matched the linker's "tapi error" text → tightened the pattern.

## What I would want from the tool
- A documented raw RGBA frame source (`Svgr::from_rgba`) — would have saved the API probing step.
- Progress output when stdout is not a TTY — would have shown the render's state.
- BT.709 and 48 kHz as defaults or one CLI flag — would have saved the encoder probing.

## Time and tokens
About 105 minutes. Longest step: the two full renders (about 25 minutes of waiting), then writing film.rs.

## Confidence
medium. I did not compare frames numerically against a float64 reference, nor OCR the texts.
