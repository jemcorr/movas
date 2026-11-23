# Builder: S01 build_assets.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/movas/bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S01. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/movas/bench/`. Write `scripts/build_assets.py`, and test inputs under `scripts/testdata/S01/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/build_assets.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md`, section 3 and the part between `<!-- film.md:begin -->` and `<!-- film.md:end -->`.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, except S25 for the downloads of section 3.4. No script deletes a file or reads reasoning text from a transcript. Only `provision.py teardown trash` and the account-mode step of S05 move a file to the Trash (section 3.10).
- A script that runs a tool's command builds the environment with `sandbox.env` and the command with `sandbox.wrap` (S00), in a folder that `prepare.py render-folder` made. It never calls a tool any other way (section 3.9).
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

Build `$BENCH/assets/` and `$BENCH/scorer-private/` as `brief.md` section 3 lists them. Rubric: 1.5 (`film.md` assets). Arguments: `--inter-dir` (the unzipped Inter 4.1 folder), `--kenney-interface-dir`, `--kenney-impact-dir`, `--film-md` (the brief, until the freeze), `--out`. The script refuses to write into a folder that already has a manifest.

1. Fonts: copy the three static TTFs. Write the three WOFF2 files with fontTools (`flavor = "woff2"`), full glyph set.
2. `text-metrics.json`: shape every line of every pinned string with uharfbuzz at its font and size and store the advance in px. Compute `wrap_width` as F6 defines it, or `null` when no width fits.
3. Sound effects from Kenney: convert each ogg with ffmpeg to 48 kHz stereo 16-bit WAV, then cut leading samples under -50 dBFS so the sound starts at sample 0.
4. `whoosh.wav`, 0.600 s: white noise from `numpy.random.default_rng(1)`, first-difference high-pass, times a Hann window, peak 0.8. `riser.wav`, 2.000 s: an exponential sine sweep from 200 Hz to 1,600 Hz plus 0.3 of noise from `default_rng(2)`, times `(t / 2)^2`, with a 5 ms fade at the end, peak 0.8.
5. `bed.wav`, 2,880,000 samples, both channels equal. Kick on every beat (every 0.5 s): a sine whose frequency is `45 + 65 * exp(-t / 0.03)` Hz, amplitude `exp(-t / 0.12)`, 0.30 s, gain 0.9. Hat on every off-beat eighth: noise from `default_rng(20261122)`, first-difference high-pass, amplitude `exp(-t / 0.02)`, 0.08 s, gain 0.15. Bass on every eighth: a sine plus 0.3 of its second harmonic, amplitude `exp(-t / 0.18)`, 0.24 s, gain 0.35, with the root per bar cycling 55.0, 55.0, 65.41, 49.0 Hz. Pad per bar: three sines at gain 0.06 each, with 0.05 s attack and release, cycling the chords (220.0, 261.63, 329.63), the same again, (261.63, 329.63, 392.0), (196.0, 246.94, 293.66). Sum, multiply the last 2.0 s by a linear ramp to 0, and set the peak to 0.8.
6. Common factor: mix the film as F4 and F5 state, measure the integrated loudness `L`, multiply the music and every effect by `10^((-23.0 - L) / 20)`, mix again, and require -23.0 LUFS within 1.0 LU and a true peak at or under -1.0 dBTP (F4; owner ruling of 2026-11-23: -16.0 was out of reach with the levels as written, whose mix reaches -1.0 dBTP at -22.8 LUFS). On failure stop with the two numbers and write nothing. Save the mix as `scorer-private/reference-mix.wav`.
7. `lamp.glb` and `lamp.parts.json`: write a binary glTF 2.0 by hand from the primitives of F8, with 48 segments per cylinder and frustum and a 24 by 16 sphere, two root nodes named `lamp` and `pedestal`, base colours from F3 converted to linear, metallic 0, roughness 0.6, and an emissive bulb. Check the chunk lengths and a size under 2 MB.
8. `logo.png`, 800x240 RGBA: a rounded rectangle of radius 120 in `paper` over a transparent canvas, `WREN` in Inter ExtraBold 120 px in `ink_text` centred on (400, 120), and a dot of radius 16 in `accent` centred on (690, 160).
9. Voice: for each of the 17 words run `say -v Samantha -o <word>.aiff --data-format=LEI16@48000 "<word>"`, cut silence under -45 dBFS at both ends, and join the words for take 1 and take 2 with the gaps of the brief. Write each word's onset sample per take to `scorer-private/vo-words.json`.
10. Footage: `ffmpeg -f lavfi -i testsrc2=size=1080x1920:rate=30:duration=4 -c:v libx264 -g 1 -crf 10 -pix_fmt yuv420p -an clip.mp4`, then its 120 frames as PNG into `scorer-private/footage-frames/`.
11. `data/variants.csv` from the block `assets-variants`. `LICENSES.md` with the OFL text, the Kenney licence text and a CC0 dedication for the generated files. `MANIFEST.sha256` last.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
