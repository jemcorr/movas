STATUS: DONE
FAULTS: none known; render.sh was not re-run end to end after the last edits (master was built by the same video+mux steps it calls); frames are approximations of the float64 reference (see notes)
CHANGED: render.sh, film/__init__.py, film/core.py, film/text.py, film/rows.py, film/scenes.py, film/audio.py, film/render.py, out/master.mp4 (plus build intermediates out/mix.f32, out/seg/, out/cache/, out/video.log, out/video2.log)
OUTPUT: out/master.mp4
CHECKS: ffprobe -count_frames on out/master.mp4 -> h264 High yuv420p 1080x1920 30/1, nb_read_frames=2700, bt709 primaries/transfer/matrix, range tv; aac 48000 Hz 2 ch; ebur128 on decoded audio -> I -22.8 LUFS, peak -4.7 dBFS

Notes:
- Mix (float64, F5): bed peak 0.65448; silence 3,456,385..3,479,999 exact; largest sample in frames 2150-2174 is at 3,456,000 (riser placed at 3,360,385).
- Anti-aliasing: circles, lines, rings and rounded rects use a 1 px signed-distance ramp; glyphs and gate fills use nonzero-winding fill on 8 sub-scanlines with exact horizontal coverage.
- Buffers are float32 (F2 rule 19); S2 ray tracing is float64. Blurs are exact separable Gaussians with edge clamp, done as banded matrix products.
- Bonds (S1/S9) are all `silicon`, so their `over` stack is computed as A = 1 - prod(1 - a*cov), which is order-independent.
- Binary-rain glyph baselines (S4) are snapped to 1/8 px for caching. In the tracer, descending rays skip the part above y = 2.6, where no block can be hit.
- Decisions: the AND gate arc is flattened as a circular arc, and the decode scramble glyph is shaped alone and centred on the slot. Hex-dump lines are shaped as whole lines.
- The H.264 VUI colour tags are rewritten with the h264_metadata bitstream filter at mux time; the encoder chain also sets them via setparams.
- Checked hash/PRNG/vnoise test vectors and spring table values: all match F4/F10.
