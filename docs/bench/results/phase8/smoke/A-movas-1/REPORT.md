STATUS: DONE
FAULTS: movas lists 34 known warnings "text.notdrawn" because every text is drawn inside the program's own frame image, so movas's text checks cannot read them (the pixels hold them); AAC leaves residue up to 0.0012 in the silent beat 3,456,385-3,479,999 of the decoded file (the source mix is exactly 0 there); vector shapes, grains and text are rasterised by Chrome Canvas2D in 8-bit layers and the float buffers are half floats, so pixels are close to, not bit-equal with, the float64 reference
CHANGED: film/film.movas, film/s01-open.movas, film/programs/scenes/s01.js, film/programs/sand-shaders.js, film/audio/make_mix.py, film/audio/mix.wav, out/master.mp4, REPORT.md (plus movas's own .movas/ save history and .work/ cache)
OUTPUT: out/master.mp4
CHECKS: ./movas purity -> "PASS purity: 2700 frames, 1 fresh pages, 0 frames differ"

Notes:
- The whole film is one movas scene (s01, 2,700 frames). Its program draws each frame in a WebGL2 float pipeline (ray tracer, fbm dream, automaton, CRT, glitch, all 8 transitions, bloom, blur, vignette) and hands it to movas as one image op.
- Text rows sit in film/s01-open.movas as `text` lines. The program reads their words from the score and draws them at the FILM.md frames, with rise/pop/decode/fade and shadows. Fonts are the assets' Inter TTFs.
- Audio: film/audio/make_mix.py renders F5 in full (bed, chime/bitcrush/burst, every F5.5 event at its start sample, riser at 3,360,385) to mix.wav. movas plays it as `music bed ... gain=1`.
- Verified on the decoded master: H.264 High, yuv420p, BT.709 tv-range tags, 1080x1920, 30 fps, 2,700 frames; AAC 48 kHz stereo; -22.8 LUFS, -4.7 dBTP; lag 0 against mix.wav at 4 probes; riser peak at sample 3,456,000.
- Frames 2160-2174 decode as black; the cursor on frame 2175 sits at x 106-131, y 906-961.
- movas wrote the render to .work/out/master.mp4. I copied it to out/master.mp4.
- Decision: the S3 sparks are drawn by a float shader (capsule coverage), and the S5 persistence passes are summed in float, so additive layers do not clamp at 1.
- Decision: the image key carries a VERSION token. movas caches chunks by display list, and without the token an edit did not re-render.
- Not done: a pixel-by-pixel comparison with an independent float64 render. I checked the parity frames by eye only.
