# Builder: S12 score_flex.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S12. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/score_flex.py`, and test inputs under `scripts/testdata/S12/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/score_flex.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

The J cards in `~/git/movas/docs/bench/brief.md` between the notes markers, and `~/git/movas/docs/bench/rubric.md` section 2.7 with amendments A6 and A32.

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

Block J, rubric 2.7. `--task J1..J6`, `--work` (the saved tree), the card.

- J1: both files exist at their size with 1,800 frames. T1 and T4 pass, with boxes found by OCR over the whole frame, since no spec box holds at a new aspect. Every pinned element found is inside the frame. Rows or columns at the frame's edge that are pure black (every pixel 16 or under) cover at most 2% of the frame at frames 100, 700 and 1700.
- J2: 2160x3840, 60 fps, 360 frames. T1 passes on the three headline groups and the sub-line at frames 359 and 300, with boxes scaled by 2. Inside each span of `animated_spans_60fps`, at most 5% of consecutive frame pairs are identical (mean absolute difference 0).
- J3: codec tag `ap4h`, a pixel format with alpha, 240 frames. At `measure_frame` the mean alpha is at most 1% in `empty_box` and at least 99% in `logo_box`, the two boxes that the card pins (rubric A6).
- J4: in each output, for each caption, the first frame at which `ocr.contains(caption_region, text)` holds is within 3 frames of `600 + onset_sample / 1600` for its word, with the onset from `scorer-private/vo-words.json` for that take.
- J5: at each of `sample_frames`, SSIM in `box` against source frame `f - 1560` is 0.90 or more. For each film frame of the span, the best-matching source frame by mean absolute difference in `box` gives a sequence, and that sequence repeats or skips at most 1 source frame.
- J6: five files. In each, the row's `tag` and `cta` read exactly at frame 1780 in the tagline region and the button box, and T4 passes. The tree diff shows no per-variant source file edited after the one command, which the analyst confirms from `external_commands`.

Output: pass or fail per run. S21 turns runs into the 0, 1 or 2 of rubric 2.7, with 2 runs per task and arm and a third only on a split (rubric A32).

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
