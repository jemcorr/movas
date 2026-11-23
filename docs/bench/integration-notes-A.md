# Integration notes, agent A: scoring correctness (2026-11-23)

Owner: agent A. Files: `score_base.py` (S09), `score_note.py` (S10), `score_first_cut.py` (S11), `score_flex.py` (S12), `measure_boxes.py` (S13), `calibrate.py` (S14), `quality.py` (S16), `plants.py` (S17), and in `benchlib/`: `spec.py`, `media.py`, `audio.py`, `ocr.py`, `vis.py`, `chat.py`.

## Shared result schema `bench-rules/1` (S09, S10, S11; read by S14 and S21)

```json
{"schema": "bench-rules/1", "script": "S09",
 "results": [{"rule": "T1", "scene": "S2", "pass": true, "measured": 0, "expected": 0, "detail": ""}],
 "items": {"reads": [], "skipped_reads": [], "t2": [], "t3": [], "t5": [], "t6": {}, "u": [], "sampled_frames": []}}
```

- Each `(rule, scene)` pair appears once in `results`. `scene` is a scene name, or `"film"` for a film-wide result (T6, the audio part of U). T3's music lag is part of S1's T3 (`measured: {cues_failing, music_lag_ms}`).
- `items` keeps the raw data: each read with its crop box, box source, OCR text and union box; each T2 first-visible frame; each T3 cue (time, peak, level); each T5 series; U's per-frame SSIM; and the sampled frames.
- S10 adds `correct` (the note's verdict), `note`, `patch` (the note's expected state), and the whole S09 object under `s09`. Its own rules are named `<note>.<rule>`, for example `N3.b5_arrival`.
- S11 adds `onset_frames`, `cues` (every sfx cue with found time and peak), `dead_stretch_pieces`, `watchable.results` and the S09 object under `s09`.
- `--out` is optional in all three. Without it the JSON goes to stdout. An existing `--out` file is moved aside with `benchlib.supersede` and never overwritten.

## Items closed (`bench/log/integration-todo.md`)

- "HIGH S10 scoring would fail correct notes:"
  - "F1 mtime: no argument carries the follow-up's first-entry time, rule fails closed. Pass it from run.json/stream." S10 now takes `--run-metrics runs/<id>/metrics.json` and reads `f1.first_entry` (B's field). `--f1-start T` still works. `F1.mtime` compares the preview's mtime with that time. Self-test MTIME: a time read from a record passes; a record with no `f1.first_entry` is refused (exit 2).
  - "F1 U: window 1680-1799 compared to the base reference, so the N1 edit in S2 fails U. Reference must be base + N1 edit (or exclude S2)." F1 needs `--n1-master runs/<id>/score/master.mp4`. U runs against it. The other pins come from S09's own `items.reads`.
  - "N8 T5: S09 reads label_follows=head, so the moved label (the note's own change) fails T5. Expected state must follow the note." The N8 patch sets S4 to `{label_follows: base, yaw_sign: -1}`. S09 projects the label with that state, and N8's own label check uses the turned projection and the arm's paper colour. Self-test YAW in S09.
  - "N4 says 'U holds on every frame' but rubric U allows 2 low frames per scene: decide which governs." Ruling 2: the rubric's U governs. N4 uses S09's U unchanged, and its detail cites ruling 2. Audio uses `audio.aligned_difference`.
  - "S09 T4 uses base-film pins; may misread N3/N5 timing changes. Notes that move timing need note-adjusted pins." S10 builds a patch per note (`note_patch`): N1 and F1 texts, N2 group texts, N3 frames (`s2.b5` at 375), N5 frames plus the inserted row, N6 values with label boxes from the new bar heights and the counter, N7 skipped reads of its tile over the window, N8 S4 state. S09 applies the patch (`spec.apply_patch`) before pins and sample frames are computed. Self-tests PATCH, PATCH_TEXT (S09), PATCH_N6, PATCH_NOTES (S10).
- "Float bug: floor(time*30) gives frame-1 on 22 of 1,800 sample-exact times (e.g. 4.1*30=122.999). Use exact rational math (Fraction or round to 1e-9 before floor) everywhere time->frame is computed (benchlib + S11 + any other)." New `media.exact`, `media.frame_of`, `media.sample_of` and `media.frame_of_sample`. They work in `Fraction`, and a float goes through `limit_denominator(1_000_000)`. Used in S09 (U keep-out, T3), S10 (`touched_scenes`), S11 (onsets, W2 fps), S14 (through S11), S16 (cue times), S12 (J4 frame, fps as Fraction) and S17 (P5, P6). Self-test TIME in S09 includes 4.1 s, which gives frame 123.
- "S11 assumes S09 output: stdout JSON {"results":[{rule,scene,pass,measured,expected,detail}]}. Reconcile." S11 calls S09 with `--out` (a temp file) and `--rules T1..T5`, then reads `bench-rules/1`. Self-test S09-WIRE.
- "S11 result goes to stdout (no --out flag); --metrics unused." S11 has `--out` (moved aside, never overwritten). `--metrics` must be byte-equal to the metrics file S09 reads. Otherwise exit 2.
- "S14 calibrate assumes S09/S10 output shapes (built in parallel): reconcile after S09 and S10 exist." `rule_gates` reads S10's `correct` for N7 and N8. A nested S09 rule no longer counts as a gate. S09 calls use `--out`.
  - Other fixes in the same pass:
    - The A5 dolly series starts at S4's first frame (900). It used to start at 899, which took in the cut.
    - A7 arrivals are read over S2 only, from film-constants. They used to cover 0 to 1799.
    - A3 onsets are S11's own `sound_onsets`, so both cut the same pieces. `--sfx-dir` became `--assets-dir`.
    - Each render goes through `machine.timed_run`, so stdout and stderr stay apart, with the gate state and CPU/RSS. The record is kept as `render.json`, and the output goes in `artifacts.json`.
    - `write_json` moves an old record aside.
- "S09: uses private audio._best_shift (benchlib has no public lag function): promote to public API." Public `audio.best_lag(x, y, max_lag)`, with its sign documented. Also `audio.lag_seconds`, `audio.aligned_difference(a, b, max_lag)` and `audio.shift_to`. The private name is gone.
- "S09: plate filter risk: shade #F2EDE4 within tolerance 28 of paper, may match the shade. Verify on reference cut." The plate mask now uses tolerance 12 on the arm's measured paper colour, then a 5x5 open (it removes the 3 px leader line that joins the plate to the shade top) and a 9x9 close. Self-test PLATE: a plate under the shade with a leader line gives the plate's own box; a shade alone gives none. The reference-cut part is still open (see below).
- "S09 output: --out results file; reconcile S10/S11/S14 assumptions against it." See the schema above.
- "S09: tile offset read from arm 'boxes' (no offset field in schema)." It stays derived: the offset is the measured tile-text box at its first measured frame minus the F9 formula box. S13 now measures every tile message per frame, so the data exists. No schema field is needed.
- "S01: spec.pins returns s5.wall (section F9, no font) -> exit 2. benchlib or film spec fix." `spec.pins` skips kinds `sound` and `wall` (D's request 1). It also takes the counter values from the row text (`counter_values`) and accepts patched rows. S01's local workaround can go.
- "S12: J6 not scored: spec names no film.md element ids for the tagline and the button (exits 2). Tree-diff check left to analyst via external_commands." The ids are `s6.tag` and `s6.btn` (brief film-events, confirmed with D). J6 reads the variants CSV: `--variants`, defaulting to `<work>/assets/data/variants.csv`, with its SHA-256 recorded. Per variant it checks:
  - the master exists at `out/j6-<id>.mp4`;
  - the frame count is 1800;
  - T1 reads the tag in its row box: full width, y 848 to 940;
  - T1 reads the cta in the button box without its rounded ends: x 306 to 774, because OCR reads the ends as brackets;
  - T4 puts the tag inside the frame and the cta inside the button, 240 1040 840 1172. When the grown search finds nothing, T4 searches inside the container.

  "One command, no hand edit" stays with the analyst: the result says so in `analyst`. Self-test: two 1080x1920 variants. One case passes. A wrong cta fails T1. Text off-frame fails T4. A missing master fails `output`.
- "S16: H2 thread count is a label only, not verified in the file; arms that cannot set threads unhandled." `x264_threads(path)` reads every x264 SEI options string in the file (one per encoded chunk). H2's row gets `threads_seen` and `threads_verified`, which is true only when every value is 3. `render.cannot_set` containing `threads` gives `threads_per_encoder: "cannot set"`. Self-test: `-threads 3` reads [3], `-threads 1` reads [1].
- "S16: VMAF of identical synthetic inputs = 98.9 (expected ~100): check the libvmaf call (model, pixel format, scaling) on real frames." Cause: the model, not the call. With vmaf_v0.6.1 an identical frame scores 100 when the reference moves (motion2 > 0) and 97.428 when it is still (motion2 = 0). The self-test clip has 5 still frames of 12: mean 98.93. New self-test "vmaf identical": every per-frame value of a file against itself is 100 or 97.428, and the per-frame log is kept. Consequence for block H: long still stretches lower VMAF on every arm alike. This is documented in the S16 docstring.
- "S13: added arm-JSON key "colours" (not in schema 4.3); added --movas-json flag; not implemented: counter values, pins with no spec box (s4.label, s2.seen, S5 tiles), movas bubble centres (listed in parity.json not_checked)." These are now implemented:
  - per-value counter boxes;
  - the S4 label plate (projection);
  - `Seen` (rest layout);
  - each tile message per frame (F9 formula);
  - movas bubbles, against the F6 rest layout (`chat.rest_boxes`).

  A bubble mid-slide, or one whose lines lack metrics, goes to `not_checked` with the reason. The arm JSON and `parity.json` are moved aside before a rewrite. The schema keys `colours` and `--movas-json` are doc requests (below). Self-test: per-frame boxes pass on the bench film; a film without `film-s4` is refused; slide guard.
- "S17: plants P2 needs `partner`, P12 needs `text` and `old`, P2 boxes from arm `boxes`: none in the arms schema. Extend schema or plant spec." `PLANT_DEFAULTS` from brief Block I fills the gaps: P2 is `s3.val2` onto `s3.val1`; P12 is `s3.val4`, which reads `446` while the source keeps `464`. Values in the arm JSON win. P2 overlap is now measured on glyphs:
  - the moved label is the planted-minus-clean difference inside the partner's box grown 48, excluding the label's own clean box;
  - the partner is its glyph bbox in the clean frame.

  Other S17 changes:
  - Every `make` is a new attempt `a<n>/`, with `tree/` cloned by `cp -c -R`, `master.mp4` cloned by `cp -c`, `machine.timed_run` logs apart, `make.json` (start, end, wall, exit, render record), and `artifacts.json`. A failed attempt keeps `make.failed.json`.
  - `confirm`, `check` and `score` read the latest made attempt.
  - Check runs go to `a<n>/checks-r<k>/`, and the clean cut's runs to `plants/<arm>/clean/r<k>/`.
  - The S5-alone render goes to `a<n>/s5_alone-r<k>/`.
  - No `rmtree` or `copytree` remains, and every JSON record is moved aside before a rewrite.
  - P5 and P6 use the row's cue (`spec.sounds`, including `at` frames).

  Self-tests: P2 on glyphs, defaults, attempts.
- Capture-audit raw scoring data:
  - S16 keeps `<out stem>.raw/<H1|H2>/vmaf.json` (libvmaf per-frame log), `ssim.txt` (per-frame stats) and `ocr.json` (every pinned word at every OCR frame, read or not, with the crop's OCR words). It records each input's path, size and SHA-256, and lists the raw files in `artifacts.json`.
  - S09 keeps every read, OCR text, box and sampled frame in `items`.
  - S16 cue errors cover every sfx cue, not only `sound` rows. The self-test fixture had bubble rows with an unplaced `pop`; it was fixed.

## Doc text requests (I do not edit these files)

- `docs/bench/brief.md`, note-N3 card, `window`: in the base reference `s2.b5` arrives at 405, so the list slides on frames 405 to 412; in a correct edit it arrives at 375 and nothing slides at 405 to 412. Those 8 frames differ from the reference because of the note's own change, outside the window. Replace `"frames": [375, 404]` with `"frames": [375, 412]` so that U does not count the note's own slide as a change. Owner's call; S10 reads the card as is.
- `docs/bench/brief.md` 4.3 (arm JSON schema): add
  - `"colours": {"accent": [r,g,b], "bar": [r,g,b], "paper": [r,g,b]}`: "written by S13: the rendered fills; S09 reads `paper` for the S4 plate."
  - `"chat": {..., "sent_hue_deg", "recv_hue_deg"}`.
  - In `plants.<P>`: optional `partner` (P2), and `text` and `old` (P12), "default from Block I when left out".
  - `render.cannot_set`: a list, which may name `threads`.
- `docs/bench/brief.md` note cards: N8's expected state is a scorer patch, not a card key. No card change is needed. If the owner wants it in the card: `"expect": {..., "label_follows": "base", "yaw_sign": -1}`.
- `docs/bench/harness.md` 3.9: replace "S13 renders" with "S13 measures the reference render that the warm step made (`templates/<arm>/ref-render/master.mp4`); it renders nothing."
- `docs/bench/harness.md`, the command lines:
  - S09 adds `[--rules T1,T4] [--patch P.json] [--out O]`.
  - S10 F1 is `--preview P --reply T --run-metrics runs/<id>/metrics.json --n1-master runs/<id>/score/master.mp4 [--out O]`.
  - S11 adds `[--out O]`.
  - S12 J6 adds `[--variants CSV]`.
  - S14 `run` takes `--assets-dir $BENCH/assets` in place of `--sfx-dir`.
  - S16 writes `<out stem>.raw/` beside `--out`.
  - S17 plant folders are `plants/<arm>/<plant>/a<n>/`.

## Requests to other owners

- B (S08, S05): call S10 F1 with `--run-metrics runs/<id>/metrics.json` and `--n1-master runs/<id>/score/master.mp4`, and N1 to N8 with `--out`. Read `correct` and `results`.
- C (S21 report): read `bench-rules/1`. S09 results are keyed by `(rule, scene)`, and S10's verdict is `correct`. S16 adds `threads_seen` and `threads_verified` to H2 and an `inputs` block. S17's `score.json` is unchanged in shape, but its plant records now live in `a<n>/`.
- B or D: `benchlib.supersede` (D) and `record.keep_aside` (B) do the same job under two names. My files use `supersede` for records and `keep_aside` only in a self-test. Pick one and alias the other.
- S01 (D): the local `pin_font` workaround for `s5.wall` can go, because `spec.pins` skips it.

## Items left open

- The plate/shade fix is proven on synthetic frames only. "Verify on reference cut" needs an arm's reference render, and none exists yet. Run S09 T5 on S4 of the first warm render and check that `items.t5` for S4 has the plate box near the projection.
- The J6 T4 fallback (search inside the container when the grown search finds nothing) was needed on a synthetic pill button. S09 T4 on `s6.btn` uses the grown search only, and it may hit the same OCR layout miss on a real render. Check at the first reference render.
- S13 compares movas bubbles with the F6 rest layout, which uses `chat.rest_boxes` and real metrics. This was not run end to end with real metrics: `bench/assets/text-metrics.json` does not exist yet.
- S14's per-measure "no change" table (2.11) is not built. That belongs to the report, not to S14.
- N7 neighbour occlusion: N7 skips its own tile's reads over the window. A neighbour tile that the note's change covers would still fail T1. That has not been seen; check it at the first N7 calibration.

## Self-tests (2026-11-23, run from `bench/scripts` with the scorer's uv cache and tessdata)

| Script | Lines | Exit | Checks |
|---|---|---|---|
| `score_base.py` (S09) | 1184 | 0 | 15 of 15 |
| `score_note.py` (S10) | 1132 | 0 | 21 of 21 |
| `score_first_cut.py` (S11) | 480 | 0 | 20 of 20 |
| `score_flex.py` (S12) | 876 | 0 | 23 of 23 |
| `measure_boxes.py` (S13) | 830 | 0 | 19 of 19 |
| `calibrate.py` (S14) | 868 | 0 | 16 of 16 |
| `quality.py` (S16) | 765 | 0 | 11 of 11 |
| `plants.py` (S17) | 1657 | 0 | 31 of 31 |
| `benchlib/selftest.py` | n/a | 0 | 42 of 42 |

The `machine.state` failure seen earlier in the lib self-test (B's file) is gone in this run.

Doc changes merged into brief.md/harness.md on 2026-11-23: brief.md N3 window [375, 412]; brief.md 4.3 additions (colours, chat hues, plants partner/text/old, cannot_set threads); harness.md S09, S10, S11, S12, S16, S17 argument and output notes. Not applied: S14 --assets-dir (no --sfx-dir text), 3.9 "S13 renders" (text not found).
