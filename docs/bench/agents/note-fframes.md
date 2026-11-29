# Blocks C, D and E, one note: fframes

For the driver, not sent to the agent:

- blocks: C, D, E
- arm: fframes
- model and effort: from the note card, which is `claude-sonnet-5-5` at low for every note (rubric A31)
- template: `templates/fframes/ref/`
- `{{TASK}}`: the `wording` of the card. `{{WALL_CAP_MIN}}` and `{{OUTPUT_CAP}}`: the card's `caps`
- `{{RUN_RULE}}`: the line of the run mode, sandbox or account, the same on every arm (`harness.md` section 3.10)
- The section "Your tool" is a draft. After setup the analyst replaces it with `agent_entry` from `arms/fframes.json`, then takes the hashes.

=====PROMPT BEGIN=====
You are working alone in this directory. It holds a finished 60-second vertical film and the tool it is made with. FILM.md describes the film: every text, frame number, position, colour and sound. A director has one note on it. Make the change, check it, and report.

## Rules

- Do not read anything outside this directory. Do not write anything outside it.
- No web access and no network. Do not download or install anything.
- {{RUN_RULE}}
- Do not edit FILM.md or anything in assets/.
- Use the tool this project is made with. Do not bring in another video tool.
- You work alone. Nobody answers questions. Where something is unclear, decide, and say what you decided in the report.
- Limits: {{WALL_CAP_MIN}} minutes and {{OUTPUT_CAP}} output tokens, counted until you write REPORT.md. The run is stopped at either limit.
- Change only what the note asks. Everything else stays as it is, frame for frame and sound for sound.
- You do not have to hand over a rendered file unless the note asks for one. After you finish, the film is rendered again from your files and measured.

## Your tool

This project is made with fframes 1.4.0 (Rust, SVG scenes, no browser). Read its agent skill first: .claude/skills/fframes-video/SKILL.md and references/. The video is src/lib.rs (1080x1920, 30 fps, a 6 s placeholder you must replace).
Fonts and sounds from assets/ are already copied into media/ (compiled into the binary). Add other files there and rebuild.
Use `R() { cargo run --release --offline --locked -- "$@"; }`, then `R timeline`, `R inspect`, `R strip`, `R frame`, `R onion`, `R audio analyze`, `R render -o out.mp4` (add --draft for a quick half-size sample). The first build here is already warm.
Do not update or add any crate. Do not run the curl or cargo install lines of the skill, `cargo fframes new`, or `preview` (it opens a window and waits). Do not write tests.

## The note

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
