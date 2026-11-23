# Builder: S09 score_base.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S09. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/score_base.py`, and test inputs under `scripts/testdata/S09/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/score_base.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md` between the film markers, and `~/git/movas/docs/bench/rubric.md` section 3.1 with amendments A5, A7 and A8.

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

Rules T1 to T6 and U of rubric 3.1 on one video. Arguments: `--video`, `--film-md`, `--arm-json` or `--spec-boxes 48` for block A, `--reference` (the arm's `ref-render/master.mp4`), `--window-frames a b`, `--window-audio a b`, `--scenes S2,S3`, `--skip-columns 1`, and `--t1-mode equals|contains`. The mode `contains` is allowed only with `--spec-boxes` (rubric A8).

- T1: for each pin of the listed scenes, at its three sample frames, `ocr.equals` on the element's box. S2 bubbles use `chat.locate` and the bubble's place counted from the bottom of the list (rubric A7). Tile boxes follow the formula of F9 with the arm's measured offset. With `--spec-boxes 48` the box is `spec.spec_box` grown by 48 px on each side, tile boxes use no offset, and `chat.locate` runs with `arm=None`. With `--t1-mode contains`, `ocr.contains` takes the place of `ocr.equals` (rubric A8).
- T2: for each event with an entrance, `vis.first_visible` on its box must be within 1 frame of `first`. S2 list arrivals use `chat.arrivals` against the list of arrival frames (rubric A7).
- T3: `audio.remove_bed`, then `audio.onset` for every sound row. The found time must be within 33 ms. The music's alignment lag must be within 33 ms of 0.
- T4: at the three sample frames each string reads whole, the union of its word boxes is inside the frame, and it is inside its container: the located bubble, the card, the chip, the button or the tile. A bubble that crosses y 420 is skipped.
- T5: `vis.smooth` on each path of F11. A column's series is the `dy` of `vis.shift` between consecutive frames on the column's crop. The label's series are the `dx` and `dy` of its plate centre, found with `vis.mask` on the paper colour and a component 300 to 420 px wide and 60 to 110 px high. The dolly's series is the `dx` on `dolly_crop` (rubric A5).
- T6: `media.probe` gives 1080x1920, 30 fps, 1,800 frames, H.264 and AAC at 48 kHz.
- U: with `--reference`, `vis.ssim_frames` over the film. Outside the frame window, each scene may hold at most 2 frames under 0.98. `audio.diff_db` outside the audio window must be at or under -40. A `null` window means the whole track is tested.

Output: one JSON with a result per rule and per scene.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
