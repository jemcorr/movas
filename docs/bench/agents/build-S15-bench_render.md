# Builder: S15 bench_render.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S15. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/bench_render.py`, and test inputs under `scripts/testdata/S15/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/bench_render.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md`, section 5, "Block G", and `~/git/movas/docs/bench/rubric.md` section 2.4.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, deletes a file, or reads reasoning text from a transcript.
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

Block G, rubric 2.4. `bench_render.py round <cell> <n>` renders every arm once in the order file's rotation. For each render: clone the state the cell needs, pass the machine gate, time the command from process start to exit with a monotonic clock, apply the 30-minute cap, keep the output and the tool's log, and read the redraw count with the arm's regex. It marks a round invalid when the gate failed during it. `bench_render.py table` writes medians, ranges, shares of Remotion's median, round winners and lost rounds, and applies the K4 gate from S18's output to G3, G4 and G5. For Kinetograph it also computes the SSIM and OCR parity against the source tool's render.

## Sections of the driver's spec that your script implements

## 6. Run order, pairing and reruns

- `order.py` (S06) draws the order from `random.Random(seed)` and writes the seed, the date and the full list to `order/<round>.json` before the first run of a block. The seed comes from the system's random source once and is then fixed.
- Agent blocks run cell by cell, in the drawn order of cells. Inside a cell, replicate 1 runs every arm, then replicate 2, then replicate 3. The arm order of replicate 1 is drawn, and each next replicate rotates it by one place (rubric 1.4 rule 6). F1 follows its N1 run at once.
- Block G runs round by round. A round renders every arm once for one cell, one render at a time, and the arm order rotates by one place per round. Times are compared inside a round first (the winner of each round), then by median.
- Every render in blocks G, H, I and K, and every scorer render, takes the same lock as agent runs and passes the same machine gate.
- A rerun happens only for the four cases of rubric 7.3. Before it starts, the analyst adds a line to `log/reruns.csv`: time, run id, case, evidence. The first run keeps its folder and its row in the report's log. No run is redone because of its result.
- The 3 extra runs of rubric 2.1 are drawn by S21 from the committed tables, once per cell, and appended to the order file with their own seed.
- A change to movas, to a prompt, to an arm's setup or to a script after any result of a block starts a new round label for that block (rubric 8.9). Rounds are never pooled.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
