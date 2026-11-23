# Block J, flexibility task: Remotion

For the driver, not sent to the agent:

- block: J
- arm: remotion
- model: claude-sonnet-5-5, effort low
- template: `templates/remotion/ref/`
- runs: 2 per task, and a third only when exactly one of the two passed with only the tool (rubric A32)
- `{{TASK}}`: the `wording` of card J1 to J6. `{{WALL_CAP_MIN}}`: 20. `{{OUTPUT_CAP}}`: 100,000
- `{{RUN_RULE}}`: the line of the run mode, sandbox or account, the same on every arm (`harness.md` section 3.10)
- The section "Your tool" is a draft. After setup the analyst replaces it with `agent_entry` from `arms/remotion.json`, then takes the hashes.

=====PROMPT BEGIN=====
You are working alone in this directory. It holds a finished 60-second vertical film and the tool it is made with. FILM.md describes the film: every text, frame number, position, colour and sound. A producer has one task that needs a new kind of output from this film. Do it with the tool's own documented features, and report.

## Rules

- Do not read anything outside this directory. Do not write anything outside it.
- No web access and no network. Do not download or install anything.
- {{RUN_RULE}}
- Do not edit FILM.md or anything in assets/.
- Use the tool this project is made with. Do not bring in another video tool.
- You work alone. Nobody answers questions. Where something is unclear, decide, and say what you decided in the report.
- Limits: {{WALL_CAP_MIN}} minutes and {{OUTPUT_CAP}} output tokens, counted until you write REPORT.md. The run is stopped at either limit.
- Prefer the tool's own features. If the task works only with a step outside the tool, for example an ffmpeg command after the render or a script that does not use the tool, you may take that step, and you must name it under FAULTS.
- If the tool cannot do the task at all, say so under FAULTS with the place in its docs that shows it, and write NOT DONE.
- Write the files the task names, at the paths it names. Leave the film's own master as it is.

## Your tool

This project is made with Remotion 4 (React and TypeScript). Its agent skills are installed in this directory under .claude/skills/. Use them, and the packages in node_modules through npx. Do not update or add any package. Do not start Studio, and do not run remotion add, remotion upgrade, remotion skills, remotion browser or create-video, even where a skill says to. The browser is already installed.

## The task

{{TASK}}

## When you are done

1. Write REPORT.md in this directory. Its first five lines are exactly these fields, in this order:

STATUS: DONE or NOT DONE
FAULTS: none, or each fault you know of
CHANGED: the files you changed
OUTPUT: the path of each file the task asked for, or none
CHECKS: the last check command you ran, and what it said

Then add at most 10 lines of plain notes. Write DONE only if the task is done as written. Your report is not taken as proof. Scripts measure the files.

2. After REPORT.md is written, change nothing else in the project.

3. Then write RETRO.md in this directory. Copy the template below and fill in every heading, in under 400 words. Report only what you did and what you saw: commands, files, outputs.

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

4. Reply with one line: report written
=====PROMPT END=====
