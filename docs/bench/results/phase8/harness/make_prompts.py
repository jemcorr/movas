#!/usr/bin/env python3
"""Writes the tricky round's prompts (docs/bench/tricky-prereg.md, section 3, prerequisite 3).

For each tool arm, docs/bench/agents/tricky-a-<arm>.md and tricky-note-<arm>.md are the simple round's
a-first-cut-<arm>.md and note-<arm>.md with only the substitutions in SHARED and TOOL applied. The control arm's
prompts are movas's with the tool section and the tool rule replaced (CONTROL). Every substitution must hit exactly
once, or the script stops. --diff prints the diff of every prompt body against its simple-round source.

Usage: tricky/make_prompts.py [--diff]
"""
import difflib
import sys
from pathlib import Path

AG = Path(__file__).resolve().parents[2] / "docs" / "bench" / "agents"
ARMS = ["fframes", "framefields", "givemotion", "helios", "hyperframes", "movas", "remotion", "revideo"]
BEGIN, END = "=====PROMPT BEGIN=====\n", "=====PROMPT END====="

MEASURE_OLD = ("- Scripts will measure your file against FILM.md: each text read at its frames, each event's first frame, "
               "each sound's start, text that is cut off, and smooth motion in the 3D scene.")
MEASURE_NEW = ("- Scripts will measure your file against FILM.md: frames compared with a render of FILM.md's formulas, each "
               "text read at its frames, the effects' counts and shapes, each sound's start, the riser's peak, loudness "
               "and silence.")

# (old, new) pairs applied to the prompt body; each must occur exactly once.
SHARED = {
    "a": [("FILM.md describes a 60-second vertical film in full: every text, frame number, position, colour and sound.",
           "FILM.md describes a 90-second vertical film in full: every formula, text, frame number, position, colour and sound."),
          (MEASURE_OLD, MEASURE_NEW)],
    "note": [("It holds a finished 60-second vertical film and the tool it is made with. FILM.md describes the film: every "
              "text, frame number, position, colour and sound.",
              "It holds a finished vertical film and the tool it is made with. FILM.md describes the film as it was first "
              "made: every formula, text, frame number, position, colour and sound. Earlier notes may have changed the "
              "film since; the project, not FILM.md, is the film as it is now.")],
}
TOOL = {
    "helios": [("The page index.html is the default composition (1080x1920, 30 fps, 60 s); it can expose window.renderAt(t) "
                "or use CSS animations.\nRender with: npx @helios-project/cli render index.html -o out/film.mp4 --width "
                "1080 --height 1920 --fps 30 --duration 60 --mode dom",
                "The page index.html is the default composition (1080x1920, 30 fps); it can expose window.renderAt(t) or "
                "use CSS animations.\nRender with ./render.sh, which writes out/film.mp4 (or the path you give it). "
                "DURATION in render.sh is the film's length in seconds: keep it equal to the film's length. The bench "
                "renders your film with this script.")],
}
CONTROL_TOOL = ("There is no video tool in this project. Make the film with your own code: Python 3 at "
                "{{CONTROL_PYTHON}} ({{CONTROL_PACKAGES}}, nothing else) and ffmpeg. Draw the frames and the mixed WAV "
                "yourself and mux them with ffmpeg. Keep a script render.sh in this directory: run from this directory, "
                "it makes out/master.mp4 from your code. After you finish, the bench runs render.sh again and measures "
                "what it makes. Do not install anything.")
CONTROL_RULE = [("- Use the tool this project is made with. Do not bring in another video tool.",
                 "- Use no video, animation or graphics tool or library beyond those named under \"Your tool\". Draw every "
                 "pixel and every sample with your own code.")]
CONTROL_NOTE = [("It holds a finished vertical film and the tool it is made with.",
                 "It holds a finished vertical film and the code it is made with.")]


def split(text):
    head, rest = text.split(BEGIN, 1)
    body, tail = rest.split(END, 1)
    return head, body, tail


def sub(body, pairs, where):
    for old, new in pairs:
        n = body.count(old)
        if n != 1:
            sys.exit(f"{where}: expected 1 occurrence, found {n}: {old[:70]!r}")
        body = body.replace(old, new)
    return body


def tool_section(body, new):
    a, b = body.split("## Your tool\n\n", 1)
    _, c = b.split("\n\n## The ", 1)
    return f"{a}## Your tool\n\n{new}\n\n## The {c}"


def header(kind, arm):
    card = "card A" if kind == "a" else "the note card"
    tmpl = f"templates/{arm}/tricky-empty/" if kind == "a" else "a copy of the arm's reference project (tricky-prereg.md §4)"
    caps = "120 and 600,000" if kind == "a" else "the card's `caps`"
    model = "claude-opus-5-5, effort high" if kind == "a" else "claude-sonnet-5-5, effort low"
    return (f"# Tricky round, {'first cut' if kind == 'a' else 'one note'}: {arm}\n\n"
            "For the driver, not sent to the agent:\n\n"
            f"- arm: {arm}\n- model: {model}\n- template: {tmpl}\n"
            f"- `{{{{TASK}}}}`: the `wording` of {card} in `notes-tricky.md`. `{{{{WALL_CAP_MIN}}}}` and `{{{{OUTPUT_CAP}}}}`: {caps}\n"
            "- `{{RUN_RULE}}`: as phase 7 (`bench/lean/run.sh`)\n"
            f"- Generated by `bench/tricky/make_prompts.py` from `{'a-first-cut' if kind == 'a' else 'note'}-{'movas' if arm == 'control' else arm}.md`. Do not edit by hand.\n\n")


def main():
    diffs = []
    for kind, src in (("a", "a-first-cut"), ("note", "note")):
        for arm in ARMS + ["control"]:
            source = AG / f"{src}-{'movas' if arm == 'control' else arm}.md"
            _, body, _ = split(source.read_text())
            new = sub(body, SHARED[kind], f"{kind}/{arm}")
            if arm == "control":
                new = tool_section(new, CONTROL_TOOL)
                new = sub(new, CONTROL_RULE, f"{kind}/control")
                if kind == "note":
                    new = sub(new, CONTROL_NOTE, "note/control")
            else:
                new = sub(new, TOOL.get(arm, []), f"{kind}/{arm}")
            out = AG / f"tricky-{kind}-{arm}.md"
            out.write_text(header(kind, arm) + BEGIN + new + END + "\n")
            diffs.append("".join(difflib.unified_diff(body.splitlines(True), new.splitlines(True),
                                                      f"{source.name}", f"{out.name}", n=0)))
    if "--diff" in sys.argv:
        print("\n".join(diffs))
    print(f"wrote {len(diffs)} prompts", file=sys.stderr)


main()
