STATUS: DONE
FAULTS: video transfer is tagged iec61966-2-1 (sRGB), not BT.709 (givemotion 0.1.6 hardcodes this tag; matrix, primaries and limited range are BT.709); blurs with sigma >= 9 (bloom, glow, glass) run at half resolution, so they approximate the F2 rule 10 kernel; text, vector shapes and canvas shadows use Chrome's rasteriser, and decode rows draw each glyph on its own
CHANGED: index.html, film.js, tools/mkaudio.js, audio/mix.wav, out/master.mp4, REPORT.md
OUTPUT: out/master.mp4
CHECKS: npx --no-install givemotion check index.html -> 0 errors, 2 warnings ([still] 20.53-23.53 s and 72.13-75.73 s, the intended S3 hold and the S8 black beat/terminal), 1 style note

Notes:
- Render: `npx --no-install givemotion render index.html -o out/master.mp4` -> 2700 frames, h264 High yuv420p 1080x1920 30 fps, AAC LC 48 kHz stereo (ffprobe).
- Audio: tools/mkaudio.js synthesizes the F5.2 bed and F5.3 effects in float64, mixes every F5.5 event with the asset sfx, and writes audio/mix.wav (float32). One <audio> plays it at volume 1.
- Decision: FILM.md names music/tricky_bed.wav, but that file is not in assets/, so the bed is computed from F5.2. I read this as computed output, not a hand-made asset.
- Measured: mix.wav is -22.8 LUFS and -4.7 dBTP, with bed peak 0.6545. The decoded master is -22.9 LUFS and -4.7 dBTP. Cross-correlation puts the riser start at sample 3,360,385 (delta 0), so its peak lands at 3,456,000.
- In the decoded master, the 3,456,585-3,478,999 silence window still reads up to 0.0039 (AAC residue). The WAV is exactly 0 there.
- Picture: WebGL2 (SwiftShader) with RGBA16F buffers. The 3D city, dream, CRT, automaton, glitch and every transition are fragment shaders that follow FILM.md. Integer decisions (glitch bands/blocks, band tear) are computed in JS with exact uint32 hashes.
- Grains and bonds are instanced GL capsules with analytic coverage. Electrons, sparks, card and text use a 2D canvas that is uploaded as a premultiplied layer.
- Checked by eye: all 24 parity frames as stills, plus boundary frames 240, 617, 1159, 1755, 2159, 2160 (black), 2297 and 2699 (black) taken from the master. I made no numeric comparison against a float64 reference.
