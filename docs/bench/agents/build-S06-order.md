# Builder: S06 order.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S06. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/order.py`, and test inputs under `scripts/testdata/S06/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/order.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md`, section 2.1, and amendments A17, A26, A30 and A32.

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

Section 6. `order.py draw <round> <block>`, `order.py extra <round>` and `order.py third <round> <task>`. Output: `order/<round>.json`. `draw` uses five arms: remotion, movas, hyperframes, givemotion and fframes (rubric A26). For block J it draws replicates 1 and 2 only. `third` adds replicate 3 of one task for the arms that `report.py j-split` lists (rubric A32). `extra` reads the list of `report.py triggers` and adds 3 runs for each arm of each pair that fired, once per arm and cell. It applies rubric A17 per arm and marks each added run `counted`, `apart` or `carrier` (rubric A30). Rubric: 1.4 rule 6, 2.4, 8.7, A17, A26, A30, A32.

## Sections of the driver's spec that your script implements

## 6. Run order, pairing and reruns

- `order.py` (S06) draws the order from `random.Random(seed)` and writes the seed, the date and the full list to `order/<round>.json` before the first run of a block. The seed comes from the system's random source once and is then fixed.
- Agent blocks run cell by cell, in the drawn order of cells. Inside a cell, replicate 1 runs every arm, then replicate 2, then replicate 3. The arm order of replicate 1 is drawn, and each next replicate rotates it by one place (rubric 1.4 rule 6). F1 follows its N1 run at once. A block J task has replicates 1 and 2 on every arm. Its replicate 3 holds only the arms that split, in the same rotation, and it is drawn after the first two are scored (rubric A32).
- Block G runs round by round. A round renders every arm once for one cell, one render at a time, and the arm order rotates by one place per round. Times are compared inside a round first (the winner of each round), then by median. Every arm of a round renders in the same sandbox mode (rubric A25).
- Every render in blocks G, H, I and K, and every scorer render, takes the same lock as agent runs and passes the same machine gate.
- A rerun happens only for the four cases of rubric 7.3. Before it starts, the analyst adds a line to `log/reruns.csv`: time, run id, case, evidence. The first run keeps its folder and its row in the report's log. The rerun gets the id of the void run with `.2` added, or `.3` for a second rerun, and `rerun_of` in its `run.json`. No run is redone because of its result.
- A run voided by a usage limit, by API retries, by the auth check or by the session check of rubric A22 is case 1 of rubric 7.3. S05 writes its line to `log/reruns.csv` itself, and S24 launches the rerun first when the window opens (section 3.7). A void F1 is rerun on a new N1 carrier run, which is not scored (rubric A23).
- The 3 extra runs of rubric 2.1 follow rubric A30. `report.py triggers` reads every trigger once, from the committed tables of the first pass, on the pairs of the table below and on no other. It reads the pairs with fframes only when it finds B4 and B6 met. For each cell, `order.py extra` adds 3 runs for each arm of a pair that fired, once per arm, one group per replicate, with the arms in the drawn rotation. They are appended to the order file with their own seed. Block J gets none.

| Cells | Pair | Second condition of 2.1: metric and threshold |
|---|---|---|
| Block A | movas, Remotion | Peak, 125% (6.4, first cuts) |
| N1 to N4 | movas, Remotion | Peak, 50% and 80% (claim 9) |
| Block A | movas, fframes | Peak and wall, 125% (B2) |
| N1 to N8 | movas, fframes | Peak and wall, 100% (B1). In block C also wall, 75% (B5) |
| F1 | movas, Remotion | Wall, 33% and 75% (claim 9) |
| F1 | movas, fframes | Peak and wall, 100% (B1). Wall, 67% (B5) |
| F1 | movas, each other arm | The first condition alone. For the arm with the next-lowest median wall also wall, 67% (candidate 9) |

The first condition of 2.1, a share outside the tie band with ranges that overlap, is read on peak and on wall for every pair of the table. For the second condition a share is written as its rule writes it: movas as a share of Remotion, and fframes as a share of movas. It is within 20% of a threshold when it lies between 80% and 120% of that threshold.

- Which replicates a number reads (rubric A30). A comparison of two arms reads replicates 1 to 6 in a cell where that pair got the 3 more runs, and replicates 1 to 3 in every other cell. A value of one arm alone, and a count or a median over more than two arms, reads replicates 1 to 3 on every arm.
- N1 and F1 follow rubric A17, per arm (rubric A30). Every N1 run gets its F1. For an arm that got 3 more N1 runs while none of its F1 pairs fired, the F1 runs of replicates 4 to 6 are marked `apart`: they are reported apart and enter no median, no count and no rule. For an arm that gets 3 more F1 runs and no more N1 runs, `order.py extra` adds 3 N1 runs marked `carrier`: they are listed in the log, are not scored and enter no table. Where both fired for an arm, its replicates 4 to 6 count in both cells, each for the pairs that fired there.
- A change to movas, to a prompt, to an arm's setup or to a script after any result of a block starts a new round label for that block (rubric 8.9). Rounds are never pooled.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
