# Block A, first cut: Helios

For the driver, not sent to the agent:

- block: A
- arm: helios
- model: claude-opus-5-5, effort high
- template: `templates/helios/empty/`
- `{{TASK}}`: the wording of card A in `notes.md`. `{{WALL_CAP_MIN}}`: 90. `{{OUTPUT_CAP}}`: 600,000
- `{{RUN_RULE}}`: the line of the run mode, sandbox or account, the same on every arm (`harness.md` section 3.10)
- The section "Your tool" is a draft. After setup the analyst replaces it with `agent_entry` from `arms/helios.json`, then takes the hashes.

=====PROMPT BEGIN=====
You are working alone in this directory. It holds an empty project that the tool's own start command wrote, the file FILM.md and the folder assets/. FILM.md describes a 60-second vertical film in full: every text, frame number, position, colour and sound. Build that film.

## Rules

- Do not read anything outside this directory. Do not write anything outside it.
- No web access and no network. Do not download or install anything.
- {{RUN_RULE}}
- Do not edit FILM.md or anything in assets/.
- Use the tool this project is made with. Do not bring in another video tool.
- You work alone. Nobody answers questions. Where something is unclear, decide, and say what you decided in the report.
- Limits: {{WALL_CAP_MIN}} minutes and {{OUTPUT_CAP}} output tokens, counted until you write REPORT.md. The run is stopped at either limit.
- Take every font, sound, model and image from assets/. Make no asset of your own.
- Scripts will measure your file against FILM.md: each text read at its frames, each event's first frame, each sound's start, text that is cut off, and smooth motion in the 3D scene.

## Your tool

This project is made with Helios (HTML and CSS, rendered through Chromium virtual time). Its agent skill is installed in this directory under .claude/skills/ (use it), its API notes are in llms.txt, and its packages are in node_modules/@helios-project/. The page index.html is the default composition (1080x1920, 30 fps, 60 s); it can expose window.renderAt(t) or use CSS animations.
Render with: npx @helios-project/cli render index.html -o out/film.mp4 --width 1080 --height 1920 --fps 30 --duration 60 --mode dom
Do not update or add any package. Do not run the helios commands init, add, update, remove, skills, deploy, job, studio, build or preview.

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
