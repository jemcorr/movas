# Run retro: template

Every test agent writes `RETRO.md` in its run folder after it has written `REPORT.md`. The launch prompts in `docs/bench/agents/` carry the text between the two marker lines below, so an agent never has to read this file.

What a retro is for: it gives the analyst and the steal-rerun agent leads about where a tool helped an agent and where it cost time. A lead is checked against the tool calls and outputs in the transcript before anyone uses it.

What a retro is not: it is not evidence that the work is correct. The artifacts are measured by scripts, and no line of a retro changes a score. In an earlier round, 5 of 9 "done" reports from one arm were true, so a retro is read with the same caution.

Rules for the agent, all stated in the prompt:

- Write the retro after `REPORT.md`, and change nothing else in the project after the report.
- Report only what you did and what you saw: commands, files, outputs. Give the command or the file for every claim.
- Keep it under 400 words. Fill in every heading. Write "none" where there is nothing.
- The retro has its own allowance of 3 minutes and 5,000 output tokens. It is outside the run's cost measures.

How the driver uses it: `run_agent.py` copies `RETRO.md` into the run record. `metrics.py` does not read it. `check_prompts.py` fails if a prompt lacks the template.

<!-- retro:begin -->
# Retro

## What I did
(3 to 6 lines. The steps in order, each with its command or its file.)

## Where the tool helped
(Each point with its evidence: the command and what it printed, or the file and line.)

## Where the tool got in the way
(Same form. Say what you expected and what happened.)

## Errors and recoveries
(Every error in order: the command, the message in one line, what you did next. Write "none" if there were none.)

## What I would want from the tool
(At most 3 items, one line each: the feature, and the step it would have saved.)

## Time and tokens
(Your estimate of the minutes you spent and of the step that took longest. These are estimates. The transcript is the measure.)

## Confidence
(One of: high, medium, low. Then one line: what you did not check.)

This retro is not evidence that the work is correct. The artifacts are.
<!-- retro:end -->
