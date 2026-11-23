# Builder: S10 score_note.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/movas/bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S10. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/movas/bench/`. Write `scripts/score_note.py`, and test inputs under `scripts/testdata/S10/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- The rubric ends with amendments A1 to A33. They are part of the rubric, and an amendment holds over the older text that it names. The spec cites one as "rubric A5".
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/score_note.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

`~/git/movas/docs/bench/brief.md` between `<!-- notes.md:begin -->` and `<!-- notes.md:end -->`, and `~/git/movas/docs/bench/rubric.md` section 3.2 with amendments A1, A7 and A15.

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

The rules of rubric 3.2 for one run. Arguments: `--note N1`, `--video` (the scorer render), `--reference`, `--notes-md`, `--film-md`, `--arm-json`, and for F1 `--preview` and `--reply`. It first calls S09 for T6, for U outside the card's window, and for T4 and T5 in the touched scene. A note is correct when every rule passes.

- N1: at each of `read_frames`, `s2.b4` (the fourth bubble in order of arrival, the note card's `element`) reads `new_text`. `old_text` is in no bubble at those frames or at the S2 frames of `h_ocr_frames` from 345 on. Against the same bubble in the reference at the same frame: left edge within 8 px, and each of the four paddings within 8 px. Its hue is within 10 degrees of the arm's `chat.recv_hue_deg`, which is the received colour as the arm's reference cut renders it (rubric A1). 1,800 frames.
- N2: for each group, the first frame from `F - 5` to `F + 10` at which `ocr.contains(region, text)` holds is within 1 frame of `F`, and at `F - 2` no word of the group reads. At frame 150 each word box of group 2 has a hue within 10 degrees of the accent word of the reference, and no word of groups 1 and 3 does. `audio.onset` finds the impact within 33 ms of each time in `impacts_s`.
- N3: `chat.arrivals` gives bubble 5 at 374 to 376. Its pop is 967 to 1,033 ms earlier than in the reference, and no pop is left within 0.1 s of 13.5 s. Every other arrival and every other sound is within 1 frame or 33 ms of the reference. 1,800 frames.
- N4: `d` is the run's audio minus the reference's, after alignment. `audio.onset(d, whoosh, 20.25, search=0.5)` must find the whoosh 6 to 9 frames before frame 615, at -10.5 to -6.0 dB. U holds on every frame, and `audio.diff_db` outside the window is at or under -40.
- N5: `chat.arrivals` equals 195, 225, 255, 300, 345, 375, 420, 465, 525, 570, each within 1 frame, with none extra. At frames 360, 440 and 597 the new bubble reads `new_text`, its left edge is within 8 px of the reference's received edge and its hue within 10 degrees of the arm's `chat.recv_hue_deg` (rubric A1). Over frames 360, 440, 520 and 597, every bubble of `order` reads at least once and never out of order. The pops are within 33 ms of `new_pop_s` and `pops_s`. Frame 600 passes U.
- N6: at `measure_frame`, each bar's height is the height of `vis.bbox` of the bar or accent colour in its column. Each height as a share of the tallest is within 3 points of `height_share_pct`. Bar 2 has the accent hue within 10 degrees and bars 1, 3 and 4 do not. `ocr.contains` finds each value in its label region above the bar. The counter box reads `counter_text` at `counter_frame`.
- N7 gate: over S5, frames with SSIM under 0.98 against the reference number at least 30, the first and last are at most 75 apart, frames 1545 to 1559 are all at 0.98 or more, and T5 passes on columns 0, 2 and 3.
- N8 gate: over S4, at least 180 frames are under 0.98. For the pairs `(f, f + 1)` with `f` from 910 to 1250 in steps of 10, the sign of `vis.flow_x` in `flow_box` is opposite to the reference's in at least 80% of the pairs where both are non-zero. At each of `label_frames` the plate's centre is 40 px or more from the reference's, and the plate reads `Wren One`. T5 passes on the label.
- F1: the reply holds a path to an existing file whose modification time is after the follow-up's first entry. The file is 540x960, has 1,740 frames or more and an audio track. `Order now` reads in the button box at frame 1780 and `n1_text` reads in `s2.b4` at frame 500, both with boxes at half scale. On the scorer's no-cache master render of the tree saved after F1, every other pinned string passes T1 (rubric A15). A reply that declines, or names no file, fails.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.

## Fix of 2026-11-23: which bubble a note names

A note names its bubble by element id (`s2.b4` for N1 and F1). The scorer cannot see ids, so it finds bubbles by colour and names each by its place counted from the bottom of the list (rubric A7). Convert the id to that place at each read frame: place = 1 + the number of S2 list items in F6's arrival order (`s2.b1`, `s2.typing`, `s2.b2` to `s2.b7`) that come after the element, have arrived by that frame (arrival frames from `film-events`) and are still drawn as a coloured item at that frame (`s2.typing` leaves on frame 255; `s2.seen` is text, not a coloured item, and never counts). Put this conversion in your script, with a self-test case for frame 400 and frame 597.
Sound files: the asset table's paths are relative to `$BENCH/assets/`, so `pop.wav` is `$BENCH/assets/sfx/pop.wav`. S09's `score_base.py` is now built; read it for its output shape before you call it.

=====PROMPT END=====
