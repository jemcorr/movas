STATUS: DONE
FAULTS: Helios DOM capture passes every frame through a JPEG q90 intermediate, so fine detail loses about 35 dB PSNR (22.5 dB on the 3 px automaton cells at f1700). Blurs and blooms with σ > 6 run at half resolution, and Canvas2D layers (grains, text, sparks, wires) are 8-bit and clamped before they are composited. render.sh's own output (out/film.mp4 if run) stays ultrafast Constrained Baseline, BT.601 and untagged: only out/master.mp4 is High and BT.709-tagged. No frame was checked against a float64 reference of the formulas.
CHANGED: index.html, film.js (new), audio/mix.wav (new, generated), tools/audio.mjs, tools/master.sh, tools/check.sh, tools/shot.cjs, tools/probe.cjs (new), out/raw.mp4, out/master.mp4, out/frames/*.png, out/montage.png, out/m2.png, out/render.log
OUTPUT: out/master.mp4
CHECKS: ffmpeg ebur128=peak=true on out/master.mp4 printed I -22.9 LUFS, Peak -4.7 dBFS, duration 90.000000; before that, tools/check.sh printed h264 High 1080x1920 yuv420p bt709/tv 30/1 2700 frames, aac 48000 Hz 2 ch, and a PSNR of 22.5 to 58.3 dB for the 26 parity/test frames against the harness screenshots

Notes:
- Picture: film.js draws with WebGL2 RGBA16F buffers (ray tracer, dream, automaton, CRT, glitch, transitions, bloom, vignette) and Canvas2D layers uploaded as premultiplied textures. index.html exposes window.renderAt(t) with f = round(30 t).
- Sound: tools/audio.mjs synthesizes the F5 bed and effects and mixes them with the sfx assets in float64, writing audio/mix.wav (float32). The mix measured -22.8 LUFS, -4.7 dBTP and bed peak 0.6545, all equal to FILM.md. The riser starts at sample 3,360,385 and the samples 3,456,385 to 3,479,999 are exactly 0.
- Decision: the generated mix.wav is the synthesis FILM.md prescribes, not a new asset. index.html loads it through an <audio> tag, so render.sh includes it.
- Master: the Helios CLI rendered out/raw.mp4 (--quality 12 --concurrency 4, 2700 frames). tools/master.sh re-encodes it to x264 High CRF 14, converts the BT.601 matrix to BT.709, tags it, and muxes audio/mix.wav as AAC 48 kHz.
- Text uses the assets' Inter TTFs through FontFace and canvas fillText. Per-word and per-character pen positions come from measureText of the line prefix. The equation is shaped as one line and split by clipping into its two colours.
- render.sh is unchanged (DURATION=90 already).
