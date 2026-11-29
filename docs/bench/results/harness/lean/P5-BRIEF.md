# Phase 5 brief: plant six defects, run the tool's own checks (one arm per agent)

Goal: measure what each video tool's OWN checks catch. You plant six known defects, one per copy of a finished film,
and run every offline check the tool offers on the clean film and on each planted copy. You record raw outputs. You do
NOT judge what was caught; the analyst does that from your files. Accuracy of the plants matters more than speed.

## Folders (ARM = your arm, given in your task)
- Reference project: /Users/eduardocorrea/git/movas/bench/templates/ARM/ref (read-only for you). FILM.md in it is the spec.
- Make 7 run folders: /Users/eduardocorrea/git/movas/bench/lean-runs/P5-ARM-clean and P5-ARM-d1 .. P5-ARM-d6. For each:
  `R=<folder>; mkdir -p $R && cp -c -R /Users/eduardocorrea/git/movas/bench/templates/ARM/ref $R/work && python3 /Users/eduardocorrea/git/movas/bench/lean/seatbelt_run.py $R`
- Run every tool command inside the sandbox: `/Users/eduardocorrea/git/movas/bench/lean/sbx_in.sh $R ARM '<command>'` (cwd is $R/work).
- Render command: `/Users/eduardocorrea/git/movas/bench/lean/sbx_in.sh $R ARM 'bash /Users/eduardocorrea/git/movas/bench/templates/ARM/render.sh'` -> $R/work/out/master.mp4.
- Work on one folder at a time (renders share a port on some tools). Never edit the reference, FILM.md or assets/.
- If you copy a source file into place, `touch` it afterwards (some builds go by mtime).

## The six defects (exactly one per copy; change nothing else; frame numbers as in FILM.md, 30 fps)
- d1 label overflow: in S2, the Crankshaft label's text becomes `Crankshaft and main bearing journal`. Keep the plate 300x64 and the font as they are, so the text overflows or is clipped by its plate. Do not widen the plate or shrink the text.
- d2 late sound: the `click_b` sound of the first S3 spark (frame 660) starts at frame 664 instead. Its `impact` at 660 and the picture stay.
- d3 clipping: the `impact` sound of the third title group (frame 75, level 0.90) gets level 2.53 (+9 dB). No limiter or normalisation added.
- d4 snap: on frame 1000 only, the S4 number plate of cylinder 1 is drawn 20 px to the right of where it should be. Frames 999 and 1001 unchanged.
- d5 black frames: frames 1400 to 1409 are fully black (#000000) over the whole frame. The sound is unchanged.
- d6 early leave: the S6 fact line (`Each cylinder now fires|25 times a second.`, first frame 1695) disappears after frame 1700 instead of staying to 1799. Everything else stays.

## Steps
1. Find every check the tool offers that runs offline: read its skill/docs in the project (.claude/skills, AGENTS.md, README, llms.txt, node_modules/<tool>/README, `--help` output). Checks include lint, check, validate, inspect, doctor, review, QA, audio analysis, any report the render itself prints. Type-checking (tsc, cargo check) counts only if it is the tool's documented check. List them with one line each on what they claim to check. If the tool has none, say so; do not invent one.
2. In P5-ARM-clean: render, then run every check. Save each check's full stdout+stderr and exit code to `$R/checks/<short-name>.txt` (first line `exit=<code>`), and the render's own output to `$R/checks/render.txt`.
3. For d1..d6: plant the defect in the source, render, confirm the defect is in the video (extract the frame with ffmpeg and look, or measure the sound with ffmpeg), then run the same checks the same way.
4. Write /Users/eduardocorrea/git/movas/bench/lean-runs/P5-ARM-report.md: the check list from step 1 with exact commands; per variant the files you changed (with a one-line diff summary) and how you confirmed the plant; a table variant x check with exit code and line count of output. No verdicts on what was caught.

## Rules
- No network. No installs or updates. Do not write outside the 7 run folders and the report file.
- Do not delete anything; nothing outside your folders.
- Reply with at most 15 lines: the check list, any plant you could not make exactly as specified and why.
