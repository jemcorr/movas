# Builder: S02 freeze.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S02. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/freeze.py`, and test inputs under `scripts/testdata/S02/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/freeze.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md`, sections 1 and 4.3, and the part between the film markers. `~/git/movas/docs/bench/rubric.md`, amendments A1, A5, A20 and A27.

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

`freeze.py film|notes|arms`. For `film` and `notes`, copy the text between the marker lines of `brief.md` byte for byte to `docs/bench/film.md` or `notes.md`, check that every named block parses, and print the file's SHA-256. For `arms`, write `docs/bench/arms.md` with one section per arm that holds the arm's JSON in a fenced block named `arm-<arm>`, after checking it against `arms-schema`. Refuse to overwrite a frozen file. Rubric: 1.5, 8.3, A1, A5, A20, A27.

Before it writes `film.md`, `freeze.py film` runs three checks of arithmetic on the film's own numbers and stops on a failure:

- Colours (rubric A1). Every row of `film-colours` with a `hue_deg` has an HSV saturation of 0.15 or more, and its hue is within 1 degree of the stated one.
- Dolly crop (rubric A5). For every frame from 900 to 1259, with `zc` from `film-s4`: the pedestal's leftmost point lies inside `dolly_crop` with 20 px to spare on every side. Its x is `540 - 2866.22 / sqrt(zc^2 - 0.64)`. Its y is `960 + 3582.77 * (0.85 - Py) / (zc - 0.64 / zc)`, for `Py` of 0 and of -0.06. The lamp base's leftmost point, at x `540 - 1970.52 / sqrt(zc^2 - 0.3025)`, lies right of the crop. No chip box of `film-events`, grown to scale 1.12 about its centre, meets the crop.
- Travel (rubric A5). `dolly_travel_px` equals the leftmost point's x at frame 900 minus its x at frame 1259, within 0.1 px.

`freeze.py arms` also refuses an arm whose JSON has no `install_layout`, no `departures` or no `prompt_commands`.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
