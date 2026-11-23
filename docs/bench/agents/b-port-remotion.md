# Block B, reference cut port: Remotion

For the driver, not sent to the agent:

- block: B
- arm: remotion
- model: claude-opus-5-5, effort high (brief pin B12)
- template: `templates/remotion/empty/` for the first session, then the last session's tree
- `{{TASK}}`: "This is the first session." Or, for a later session, the list of rules the last measurement failed, one per line, as the scripts printed them
- `{{WALL_CAP_MIN}}`: 120 per session. `{{OUTPUT_CAP}}`: 600,000. The 8-hour porting cap counts every session plus the analyst's time
- A port is not a test run. Its retro is kept as a lead for the steal rerun
- The section "Your tool" is a draft. After setup the analyst replaces it with `agent_entry` from `arms/remotion.json`, then takes the hashes.

=====PROMPT BEGIN=====
You are porting a film to one tool. This directory holds the tool's project, the file FILM.md and the folder assets/. FILM.md describes a 60-second vertical film in full. The goal is a reference cut that matches FILM.md exactly. Other agents will later edit your source to carry out a director's notes, and scripts will compare their result with yours, so the cut must be exact and the source must be easy to edit.

## Rules

- Do not read anything outside this directory. Do not write anything outside it.
- No web access and no network. Do not download or install anything.
- Shell commands run in a sandbox. They can write in this directory, in $HOME and in $TMPDIR, which belong to this run, and nowhere else. The only network address is 127.0.0.1. Do not try to get around that.
- Do not edit FILM.md or anything in assets/.
- Use the tool this project is made with. Do not bring in another video tool.
- You work alone. Nobody answers questions. Where something is unclear, decide, and say what you decided in the report.
- Limits: {{WALL_CAP_MIN}} minutes and {{OUTPUT_CAP}} output tokens, counted until you write REPORT.md. The run is stopped at either limit.
- Take every font, sound, model and image from assets/. Make no asset of your own.
- Draw every scene with the tool's own renderer. Use no pre-rendered video and no picture of a scene. Draw the 3D scene from assets/model/lamp.glb, or from assets/model/lamp.parts.json if the tool reads no glTF.
- Write the source the way the tool's docs tell a user to write it: named elements, each value in one place, no generated and no minified code.
- For the chat bubbles, use the tool's own word wrap at the wrap_width of assets/text-metrics.json if that gives the pinned line breaks of FILM.md. If it does not, set the breaks by hand. Say which in the report.
- The sound is a plain sum of the files at the levels of FILM.md. Add no limiter, no compressor and no loudness step.
- Add no check, rule or lint setting that the tool's start command did not write.
- If the tool cannot do something FILM.md needs, do not imitate it another way. Stop and name it under FAULTS.

## How the cut is measured

Scripts will test: every text read by OCR at its frames; each event's first frame within 1 frame; each sound's start within 33 ms; each element's box centre within 24 px of FILM.md; no text cut off; smooth motion on the four tile columns, the 3D label and the camera move; and a file of 1080x1920, 30 fps, 1,800 frames, H.264 with AAC at 48 kHz.

## Your tool

This project is made with Remotion 4 (React and TypeScript). Its agent skills are installed in this directory under .claude/skills/. Use them, and the packages in node_modules through npx. Do not update or add any package. Do not start Studio, and do not run remotion add, remotion upgrade, remotion skills, remotion browser or create-video, even where a skill says to. The browser is already installed.

## The task

Render the master to out/master.mp4. In your notes in REPORT.md, give the exact command for each of these, or the words "not available" where the tool's docs have none: a master at x264 medium, crf 16, yuv420p; the tool's default master; a half-size preview at x264 veryfast, crf 24; a render that uses no cache; a render with one worker; a render of a frame range; a lossless render. For this task the notes may run to 30 lines.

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
