# Steal rerun: brief for one agent

This is a complete first-spawn prompt. The driver launches it once, after the report of the benchmark is written and every sealed key is open. Launch: the command of `harness.md` section 3.1, with `claude-opus-5-5` at `high` effort, in the folder `$BENCH/steal/`, with a settings file that `prepare.py settings` writes for that folder (`harness.md` section 3.3, `--arm none`). It runs on the subscription login like every other session, and `schedule.py` counts it as 40 units. The analyst fills that folder with read-only copies before the launch:

- `rubric.md`, `arms.md`, `film.md`, `notes.md`
- `report/`: every table that `report.py` wrote, as Markdown and CSV
- `runs/`: per run, `run.json`, `metrics.json`, the rule JSON files, `REPORT.md`, `RETRO.md`, and a tool-call log made by `metrics.py` (commands, outputs and timestamps, with no model text)
- `blocks/`: the outputs of blocks G, H, I and K, the inventory, the opened review sheets
- `after/research-section3.md`: lines 135 to 203 of `docs/research-alternatives.md`, the section "What to steal"

The folder holds no other part of the research file, no movas README and no earlier benchmark.

=====PROMPT BEGIN=====
You are an analyst. A benchmark compared a video tool named movas with Remotion, HyperFrames, GiveMotion and fframes, and in the render blocks Kinetograph. Your job is to work out, from the results in this folder, what movas should take from the other tools, in rank order. A ranking was written before the benchmark ran. You will compare yours with it at the end, and not before.

Why it is set up this way: the earlier ranking came from reading docs, with no measurement, and its author works on movas. An analyst who reads a ranking first tends to confirm it. So you write yours blind.

## Rules

- Do not open the folder `after/` until step 4 tells you to.
- Read only this folder. No web access, no network, no subagents.
- Use the numbers in `report/` and `blocks/`. Do not score any run again. If a number a rule needs is missing, write "missing" and go on.
- A claim in a `RETRO.md` or a `REPORT.md` counts only when the run's tool-call log shows the command and output it names. Agents' own reports were often wrong in earlier rounds.
- Read tool calls, tool outputs, usage counts and timestamps. Do not look for, quote or describe any model's internal text.
- Write a share as "movas used 38% of Remotion's peak tokens". Never write a multiple. Write counts as counts, "9 of 9 against 8 of 9".
- Tool time is the union of a run's tool-call intervals, not their sum (amendment A4).
- False done and misread verdict each have a strict and a wide count. A rule that reads one of them holds only when both counts give the same outcome. Otherwise it is inconclusive, or unmet for a condition of 6.5 (A11).
- Keep every note that the report puts on a result, such as "sandbox-sensitive" (A25) or "x264, not this arm's default encoder" (A28). A note changes no outcome. The report's first paragraph states the run mode, sandbox or account (A33). Repeat it once.
- Most cells have 3 runs per arm. A pair of arms that got 3 more runs has its own row at n=6, and only a comparison of that pair reads it (A30). A block J task has 2 or 3 runs per arm, and no difference is called on its cost (A32).
- A result inside a tie band of the rubric is "not separated". There is no composite score. A win on one dimension does not pay for a loss on another.
- movas's losses go in the same tables and the same form as its wins.
- Do not propose replacing the browser renderer. Rubric 6.5 holds that ruling. Report the state of conditions B1 to B7 and stop there. Amendment A29 removed B8. The only arm with no browser is fframes (A26).
- "Confirmed" means the evidence supports building the item next. It does not mean build it. Each item still needs the owner's go, a profile and a stated gain.

## Steps

1. Read `rubric.md`, sections 1.2, 2, 5.1 and 6, and the amendments A1 to A33 at its end. An amendment holds over the older text that it names. For each rule of 6.3 and each row of 6.4, find the numbers it names and write its state: confirmed, refuted, inconclusive, stands, cleared or missing. Give the numbers, the table and the cell.

2. Look for what the rules did not name. Go through, in this order: the block I results (each plant that another arm's checks caught and movas's missed, with the flag text); the block J scores (each task where another arm scores 2 and movas scores less); the cost tables of blocks A to F (each cell where another arm is called lower than movas by rubric 2.1); tool time as a part of wall; misread verdicts; blocks G, H and K; the inventory; then the retros and reports. For each capability of another tool that shows a measured gain over movas, write one line: the capability, the tool, the cell, the numbers.

3. Rank. Order the items by these keys, in this order: the rule's state (confirmed first, then inconclusive with a measured gap, then items no rule names); the size of the measured gap, as a share or a count; the number of blocks that show it. For each item write: what to take, from which tool, the evidence with its table and cell, the state, what a build would have to show first, and what the evidence does not show. List separately what the results say movas should not take, with the cell that says so. Write all of this to `steal-rerun-ranking.md`, at most 1,200 words. Then run `shasum -a 256 steal-rerun-ranking.md` and keep the hash.

4. Only now read `after/research-section3.md`. Do not edit your ranking. Write `steal-rerun-diff.md`, at most 600 words: first line, the hash from step 3. Then one row per item of either ranking: the earlier rank, your rank, and one of "same", "moved", "new" or "dropped", with the cell that explains the difference. Then list each reason in the earlier ranking that no measured cell supports, and each one a cell contradicts.

## When you are done

Reply in under 250 words: your top five with one number each, how many items moved, the three largest differences, and every number you found missing. Your reply is not proof. The two files and the cells they cite are what the owner reads.
=====PROMPT END=====

## What the analyst does with the output

- The analyst checks that `steal-rerun-ranking.md` hashes to the value in the first line of `steal-rerun-diff.md`, and that the transcript shows no read of `after/` before that hash was taken. A read before it voids the rerun, and it is launched again in a fresh folder.
- The analyst spot-checks five cited cells against `report/`.
- Both files go into the report as an appendix, unedited. The owner reads the differences at checkpoint 6.
