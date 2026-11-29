# Retro

## What I did
1. Read FILM.md, node_modules/framefields/README.md, and the .d.mts types to find `Layer.shader`, `FontManager.measure` and `LayerAnimation.keys`.
2. Prototyped a shader layer plus text (`npm run frames -- 10 15 25`) and checked the pixels, the layer-local key frames and the CSS half-leading baseline with tools/px.py.
3. Wrote tools/mix.ts → build/mix.wav (`npx tsx tools/mix.ts`, "bed peak 0.6545").
4. Wrote src/wgsl.ts (all scenes and transitions in WGSL) and src/film.ts (texts, overlays, audio), then checked a contact sheet of 9 parity frames.
5. Ran `npx framefields render film` (twice) and `cp output/film.mp4 out/master.mp4`.

## Where the tool helped
- `Layer.shader` takes arbitrary WGSL: a 7,875-entry const u32 array indexed at runtime rendered a frame in 27 ms (tools/catest.ts printed "ms 27").
- `FontManager.measure` returned the shaped glyph x positions ("x: 37.5625" for 'a'), so per-word and per-character layers keep the whole-line pen positions.
- Shader output is written without colour management: 25/60 came out as pixel 106.
- The render log reported loudness ("-22.9 LUFS") and frame counts.

## Where the tool got in the way
- Shader layers cannot read other layers or textures, so transitions, bloom and blurs cannot read a scene buffer. I recomputed scenes inside the transition shader and approximated the blurs.
- Uniforms are only named f32 values (renderer-CUcXlTbC.mjs `preamble`), so there are no arrays.
- I expected an H.264 High profile; ffprobe shows "Constrained Baseline", and I found no option for it.
- The render exits 1 on "QA FAILED" for intentional black frames.

## Errors and recoveries
- `python3 tools/px.py` written into the scratchpad: "Operation not permitted". I moved the helper scripts into tools/.
- `npx tsc`: TS2345 on `anim.keys(prop: string ...)`. I typed `prop` as any.
- The first `npx framefields render film` in the background was killed at the 600 s limit, at 80%. I reran it with a longer timeout, and it completed in 12m39s.

## What I would want from the tool
- A shader effect that samples the layer's input texture, which would make exact transitions, bloom and blur possible.
- Storage-buffer or array uniforms, which would let per-frame grain and spark data come from JS.
- An encoder profile option (High), which would fix the profile without another tool.

## Time and tokens
About 100 minutes. The longest step was writing src/wgsl.ts (about 25 min), then the two renders (about 23 min).

## Confidence
low. I did not check any frame of the encoded master against the formulas, the event onsets in the decoded AAC, or the transitions frame by frame.
