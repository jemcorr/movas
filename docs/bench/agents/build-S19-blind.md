# Builder: S19 blind.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S19. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/blind.py`, and test inputs under `scripts/testdata/S19/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/blind.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/rubric.md` sections 4.1 to 4.6, with amendments A26 and A31.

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

Section 8.

## Sections of the driver's spec that your script implements

## 8. Blinding pipeline, S19

`blind.py make <session>` builds one session's clips. The owner does not run it and does not see `review/<session>/` until it has ended (rubric 4.2). It builds clips for five arms, which is the "5 arms" column of rubric 4.5 (rubric A26). Session 3 holds at most 36 clips, since N7 runs at Sonnet low only (rubric A31).

| Session | Clips |
|---|---|
| 1 | Each arm's `ref-render/master.mp4`, 60 s |
| 2 | Run 1 of block A per arm, or the lowest-numbered run that passes the gate, 60 s. One hidden repeat of one clip, drawn at random |
| 3 | Every N7 run that passes its gate, as frames 1260 to 1559. Every N8 run that passes, as frames 900 to 1259. Four hidden repeats. Two unblinded base views, named `BASE-N7` and `BASE-N8`, cut from the Remotion reference render and played before their group |
| 4 | Per arm, one N3 run and one N4 run drawn at random among those the script passed. N3 as frames 270 to 509, N4 as frames 480 to 719 |

Steps for each clip:

1. Cut by decoding, frame-exact, with `trim` and `atrim`.
2. Measure integrated loudness `L` and true peak `P` of the cut. The gain is `g = -16.0 - L`. If `P + g > -1.5`, the gain is `-1.5 - P` and the clip is marked peak-limited.
3. Encode once: `-c:v libx264 -preset slow -crf 12 -profile:v high -pix_fmt yuv420p -vf scale=1080:1920:flags=lanczos,fps=30 -c:a aac -b:a 256k -ar 48000 -ac 2 -af volume=<g>dB -map_metadata -1 -map_chapters -1 -fflags +bitexact -flags:v +bitexact -flags:a +bitexact -movflags +faststart`.
4. Measure the loudness again and store it. It must be -16.0 within 0.5 LU unless the clip is peak-limited.
5. Name the file with 4 capital letters drawn with Python's `secrets` module. Set one modification time on every file.

Then, for the session:

6. Draw the play order with `secrets.SystemRandom`. Draw again until every hidden repeat is 3 or more places from its twin. Session 3 plays all N7 clips, then all N8 clips, each group in random order. Every clip there is a Sonnet low run (rubric A31).
7. Write the key to `docs/bench/sealed/<session>.key.json`: per label the arm, the run id, the kind (clip, repeat or base), the twin, the source's SHA-256, the gain and the loudness after; and the play order. Print the key's SHA-256 and nothing else.
8. Write the sheet `docs/bench/review/<session>.csv`. Line 1 is `# key sha256: <hash>`. Line 2 is `# device:`. Then the header and one row per label in play order, with every score field blank.

Sheet columns: session 1 `label,text_layout,motion,sound,base`; session 2 `label,verdict,pacing,motion,sound,meaning,defects,notes,tool_guess`; session 3 `label,seen_at_speed,accept,fault_hole,fault_edge_clip,fault_snap_jitter,fault_sound,fault_other`; session 4 `label,done_as_written,sound_wrong`.

`blind.py open <session>` refuses to read the key unless the sheet is committed in git, has no blank score field and its first line matches the key's hash. It then joins labels to arms and applies rubric 4.6: the hidden-repeat checks, the "not blind" rule for 4 or more right tool guesses, and the session 4 audit.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
