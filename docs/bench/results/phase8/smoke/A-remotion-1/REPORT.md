STATUS: DONE
FAULTS: none known; frames are float16 GPU approximations of the float64 reference (allowed by F2 rule 19), and parity was not scored against a reference render
CHANGED: src/Root.tsx, src/Film.tsx (new), src/engine.ts (new), src/glsl.ts (new), src/scenes.ts (new), src/text.ts (new), src/math.ts (new), src/Composition.tsx (deleted), scripts/audio.mjs (new), public/mix.wav (new, generated), out/render.log
OUTPUT: out/master.mp4
CHECKS: ffprobe out/master.mp4 -> h264 High 1080x1920 yuv420p bt709/bt709/bt709 tv range 30/1 2700 frames; aac LC 48000 Hz 2 ch; ffmpeg ebur128 -> I -22.9 LUFS, peak -4.7 dBFS

Notes:
- Picture: one Remotion composition "Film" draws each frame into a WebGL2 canvas with RGBA16F buffers. Shaders do the ray tracer, the dream, the CRT, the glitch, the automaton and all transitions. Canvas 2D draws the shapes and Inter text, which are uploaded as premultiplied layers.
- Audio: scripts/audio.mjs synthesizes the F5 bed and effects in float64, mixes all F5.5 events and writes public/mix.wav (float32). One <Audio> plays it from frame 0. Measured before encoding: bed peak 0.6545, -22.8 LUFS, mix max in frames 2150-2174 at sample 3456000, digital silence 3456385-3479999.
- Decoded AAC cross-correlates with mix.wav at lag 0 (checked at 1152000, 3360000 and 3552000). The decoded sample maximum near the cut sits 608 samples early: this is the AAC peak swap that F5.1 describes.
- Hash and mulberry32 test vectors from F4.2 and F4.3 match exactly.
- Decisions: text glyph pen positions use width(prefix incl. glyph) - width(glyph). Shadows of all rows in a scene share one blurred layer. Canvas layers are 8-bit, so values above 1 inside a layer clamp. The render used --image-format=png --crf=14 --gl=angle --color-space=bt709.
- Spot checks: PSNR of the encoded frames against their PNG stills was 38.6 dB at frame 300, 36.6 dB at 1040 and 24.7 dB at 2150 (the glitch frame, which loses detail in yuv420 chroma).
