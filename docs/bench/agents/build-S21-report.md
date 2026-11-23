# Builder: S21 report.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S21. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/report.py`, and test inputs under `scripts/testdata/S21/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/report.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md` sections 2, 5.1, 6 and 7.4, in full.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, except S25 for the downloads of section 3.4. No script deletes a file or reads reasoning text from a transcript.
- A script that runs a tool's command builds the environment with `sandbox.env` and the command with `sandbox.wrap` (S00), in a folder that `prepare.py render-folder` made. It never calls a tool any other way (section 3.9).
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

Reads every `run.json`, `metrics.json` and score file and writes the tables of the report as Markdown and CSV. Rubric: 2.1 to 2.9, 5.1, 6, 7.4.

- Per cell: every run's value, the median and the range, over all runs and over correct runs. A run stopped at a cap enters at the cap and the median reads "at least".
- Shares as whole percentages of Remotion's median, and movas's share of each competitor. The words "times" and "fold", and a number followed by "x", never appear in the output. The script fails its self-test if they do.
- Difference calls by 2.1 with each metric's tie band. The list of cells that get 3 more runs, by the two triggers of 2.1.
- Pooled counts for correct, false done, report true (entered by the analyst), misread verdict and scope slips.
- Each rule of rubric 6.2, 6.3, 6.4 and 6.5 as confirmed, refuted, inconclusive, stands, cleared or not testable, with the numbers it read. Each result outside its cell of 6.1 is marked "surprise".
- Every table states n, the model, the effort, the dates and the load averages. Void runs and reruns are listed with their reasons, with a count per arm and per reason, and each replicate group that was split over two usage windows is marked.
- Cost is stated in tokens, in time and in usage windows. The list-price equivalent of `metrics.json` appears in one table, headed "list price, not billed", and in no summary line.
- Per arm, the share of G-d from `log/gate-gpu.json`: the render's wall time inside the sandbox as a percentage of its wall time outside.
- The first paragraph states that the analyst and the reviewer both work on movas, and that blocks G and I were not blind.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
