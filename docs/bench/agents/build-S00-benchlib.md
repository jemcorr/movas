# Builder: S00 benchlib

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: first and alone. Every other builder imports its output
- source: generated from `docs/bench/harness.md`, section 7, S00. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/benchlib/` (a package: `__init__.py` and one module per name before the dot, for example `spec.py`, `media.py`, `ocr.py`), and test inputs under `scripts/testdata/S00/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- You are writing the shared library. Every other script will import it, so keep each function's name, arguments and return value exactly as the spec states, and give each one a docstring.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/benchlib/selftest.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md` from the line `<!-- film.md:begin -->` to `<!-- film.md:end -->`, for the block names and formats your loaders must read.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, deletes a file, or reads reasoning text from a transcript.
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

The shared library. Build it first. Every other script imports from it and re-implements none of it.

- `spec.load(md_path, name)`: return the content of the fenced block whose opening line is three backticks, a language (`json` or `csv`) and `name`. JSON is parsed. CSV is returned as a list of dicts. Raise if the block is missing or appears twice.
- `spec.events(film_md)`: the rows of `film-events` with `first`, `last` and `level` as numbers, `text` with `|` replaced by a space in `text_flat`, and `lines` as the list split on `|`.
- `spec.pins(film_md)`: every pinned string with its element id, scene and three sample frames, by the rule of `film.md` F7.
- `spec.spec_box(event, metrics)`: the element's box from its geometry and `text-metrics.json`. For `L<x> T<y>` text the box is `[x, y, x + widest line, y + line_height * lines]`. For `C<x>` text it is centred on `x`.
- `media.probe(path)`: ffprobe JSON reduced to width, height, frame rate as a fraction, frame count from `-count_frames`, video codec, pixel format, codec tag, audio codec, sample rate, channels, duration.
- `media.frames(path, first, last, box=None, gray=False)`: yield numpy arrays, decoded by one ffmpeg process with `-vf select='between(n,first,last)'`, an optional `crop`, `format=gray` or `rgb24`, `-fps_mode passthrough -f rawvideo`. Gray is full range.
- `media.audio(path)`: float32 array of shape (n, 2) at 48 kHz, from `-vn -ac 2 -ar 48000 -f f32le`.
- `ocr.words(img)`: convert to gray, invert when the mean is under 128, scale up 3 times with Lanczos, run Tesseract 5.5.4 with `--oem 1 --psm 6 -l eng` and the pinned `tessdata_best` data, and return words with their boxes in the coordinates of `img`. `ocr.text(img)` joins the words with single spaces. `ocr.norm(s)` applies Unicode NFC and collapses whitespace, and changes nothing else. `ocr.equals(img, s)` and `ocr.contains(img, s)` compare normalised strings exactly, with case, accents and punctuation.
- `vis.first_visible(path, box, F, thr=4.0)`: with the frame `F - 6` as the base, return the first frame `f` from `F - 5` to `F + 5` whose mean absolute gray difference from the base inside `box` is at least `thr`. Return `None` when there is none.
- `vis.hue(rgb, mask)`: the circular mean hue in degrees of the masked pixels whose HSV saturation is at least 0.25 and value at least 0.2. Return `None` when fewer than 20% of the masked pixels qualify. `vis.hue_dist(a, b)` is the distance on the circle.
- `vis.mask(rgb, colour, tol=28)`: pixels within `tol` of `colour` on every channel. `vis.bbox(mask)`: the bounding box of the largest connected component after a 9x9 morphological close.
- `vis.ssim_frames(a, b, first, last)`: per-frame luma SSIM from ffmpeg's `ssim` filter with a stats file (the `Y` value). `vis.psnr_frames(a, b, ...)`: per-frame `psnr_avg` from the `psnr` filter, with identical frames as infinity. Both resize nothing and fail when sizes differ.
- `vis.shift(a, b)`: `cv2.phaseCorrelate` on float32 gray with a Hanning window. It returns `(dx, dy)` of `b` against `a`.
- `vis.smooth(series)`: rule T5 on a list of per-frame displacements. For every index with 2 neighbours on each side, the value may differ from the mean of those 4 neighbours by at most 2.0. Return pass and the worst deviation with its frame.
- `vis.flow_x(a, b, box)`: mean horizontal Farneback flow (`pyr_scale` 0.5, 3 levels, window 21, 3 iterations, `poly_n` 5, `poly_sigma` 1.1) over the pixels of `box` that differ from the background colour by more than 24 on any channel.
- `chat.locate(rgb, arm)`: crop to the arm's chat viewport, mask the sent colour and the received colour, close, and return every component of 8,000 px or more as `{box, side}`, sorted top to bottom. `chat.padding(rgb, bubble)`: the four distances between the union of the OCR word boxes inside the bubble and the bubble's box.
- `chat.arrivals(path, first, last, arm)`: in the zone `[60, 1380, 1020, 1610]`, return each frame whose mean absolute gray difference from the frame before is at least 1.0 after 10 frames that were each under 1.0.
- `audio.mono(x)`. `audio.remove_bed(mix, bed)`: align the bed to the mix by cross-correlation within 0.1 s, fit one least-squares gain, subtract. `audio.onset(signal, asset, t_expected, search=0.25)`: cross-correlate the first 0.25 s of the asset (or all of it when shorter) against `signal` within `search` seconds of the expected time, normalised. Return the time of the peak, the peak value, and `level_db = 20 * log10(g)` with `g` the least-squares gain of the whole asset at that lag. A peak under 0.3 means "not found".
- `audio.diff_db(a, b, keep_out)`: align `a` to `b` by an integer lag within 2,048 samples, then return `20 * log10(rms(a - b) / rms(b))` over the samples outside the `keep_out` windows. Two equal signals give minus infinity.
- `audio.loudness(path)`: ffmpeg `ebur128=peak=true`, parsed for integrated LUFS and true peak in dBTP.
- `record.sha256(path)`, `record.load(run_dir)`, `record.save(run_dir, obj)`, `lock.held(path)` as a context manager on `log/busy.lock`, `machine.gate()` and `machine.state()` as in section 4 step 5.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
