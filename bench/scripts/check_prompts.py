#!/usr/bin/env python3
"""Check the launch prompts of `docs/bench/agents/` (harness S22).

Run from `scripts/`: `uv run check_prompts.py AGENTS_DIR RETRO_TEMPLATE --out RESULT.json`.
Self-test: `uv run check_prompts.py --self-test`.

The prompt body is the text between the lines `=====PROMPT BEGIN=====` and
`=====PROMPT END=====`. The section "## Your tool" is removed before any
comparison. Rules (rubric 1.4 rules 4, 5 and 10, A11, A16, A18):

  P1  the bodies of each block type are byte-equal once "## Your tool" is removed
  P2  a-first-cut, b-port, note and j-flex bodies hold the sentence
      "Do not read anything outside this directory."
  P3  those four block types hold the placeholders {{TASK}}, {{WALL_CAP_MIN}},
      {{OUTPUT_CAP}} and {{RUN_RULE}}
  P4  those four block types hold the five report lines, in order
  P5  those four block types hold the retro template between its markers
  P6  those four block types hold neither the word "thinking" nor "reasoning"
  P7  each f-follow-up body is the placeholder {{TASK}} alone

Exit 0 when the script ran, whatever the rules say. Exit 2 for bad input.
Exit 3 for an internal error.
"""
import argparse
import hashlib
import json
import re
import sys
import traceback
from pathlib import Path

import benchlib
from benchlib import record

BLOCKS = ("a-first-cut", "b-port", "note", "f-follow-up", "j-flex")
FULL_BLOCKS = ("a-first-cut", "b-port", "note", "j-flex")
SENTENCE = "Do not read anything outside this directory."
PLACEHOLDERS = ("{{TASK}}", "{{WALL_CAP_MIN}}", "{{OUTPUT_CAP}}", "{{RUN_RULE}}")
REPORT_LINES = [
    "STATUS: DONE or NOT DONE",
    "FAULTS: none, or each fault you know of",
    "CHANGED: the files you changed",
    "OUTPUT: the path of each file the task asked for, or none",
    "CHECKS: the last check command you ran, and what it said",
]
BEGIN = "=====PROMPT BEGIN====="
END = "=====PROMPT END====="
RETRO_BEGIN = "<!-- retro:begin -->"
RETRO_END = "<!-- retro:end -->"
BANNED = re.compile(r"\b(thinking|reasoning)\b", re.IGNORECASE)
TOOL_HEADING = "## Your tool"
TESTDATA = Path(benchlib.BENCH) / "scripts" / "testdata" / "S22"

RULE_TEXT = {
    "P1": "bodies byte-equal per block type after Your tool is removed",
    "P2": "sentence 'Do not read anything outside this directory.' present",
    "P3": "four placeholders present",
    "P4": "five report lines present in order",
    "P5": "retro template present between its markers",
    "P6": "no 'thinking' or 'reasoning' word",
    "P7": "f-follow-up body is {{TASK}} alone",
}


class InputError(Exception):
    """A missing folder or file, or a prompt file without exactly one marker pair."""


def block_of(name):
    """Return the block type of a prompt file name such as `note-movas.md`, or None."""
    if not name.endswith(".md"):
        return None
    for block in BLOCKS:
        if name.startswith(block + "-"):
            return block
    return None


def body_of(text, name):
    """Return the text between the PROMPT BEGIN and PROMPT END lines."""
    lines = text.split("\n")
    begins = [i for i, line in enumerate(lines) if line.rstrip() == BEGIN]
    ends = [i for i, line in enumerate(lines) if line.rstrip() == END]
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        raise InputError(f"{name}: expected one '{BEGIN}' line before one '{END}' line")
    return "\n".join(lines[begins[0] + 1:ends[0]])


def strip_tool(body):
    """Return the body without the lines from "## Your tool" up to the next "## " heading."""
    kept = []
    skipping = False
    for line in body.split("\n"):
        if line.rstrip() == TOOL_HEADING:
            skipping = True
            continue
        if skipping and line.startswith("## "):
            skipping = False
        if not skipping:
            kept.append(line)
    return "\n".join(kept)


def sha_text(text):
    """Return the SHA-256 hex digest of the UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_prompts(agents_dir):
    """Return {file name: {block, body, wrapper, file_sha}} for every prompt file in `agents_dir`."""
    root = Path(agents_dir)
    if not root.is_dir():
        raise InputError(f"not a folder: {root}")
    prompts = {}
    for path in sorted(root.glob("*.md")):
        block = block_of(path.name)
        if block is None:
            continue
        body = body_of(path.read_text(encoding="utf-8"), path.name)
        prompts[path.name] = {
            "block": block,
            "body": body,
            "wrapper": strip_tool(body),
            "file_sha": record.sha256(path),
        }
    return prompts


def retro_inner(template_path):
    """Return the text between the retro markers of the template, without the blank lines at its ends."""
    path = Path(template_path)
    if not path.is_file():
        raise InputError(f"not a file: {path}")
    lines = path.read_text(encoding="utf-8").split("\n")
    begins = [i for i, line in enumerate(lines) if line.strip() == RETRO_BEGIN]
    ends = [i for i, line in enumerate(lines) if line.strip() == RETRO_END]
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        raise InputError(f"{path.name}: expected one retro begin and one retro end marker")
    inner = "\n".join(lines[begins[0] + 1:ends[0]]).strip("\n")
    if not inner:
        raise InputError(f"{path.name}: the retro markers enclose no text")
    return inner


def _result(rule, passed, measured, expected, detail):
    """Return one rule result in the shared shape."""
    return {"rule": rule, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


def _names(prompts, blocks):
    """Return the sorted file names whose block is in `blocks`."""
    return [n for n in sorted(prompts) if prompts[n]["block"] in blocks]


def _per_file(rule, prompts, blocks, ok, expected, detail):
    """Return a rule result that passes when every file of `blocks` satisfies `ok`."""
    names = _names(prompts, blocks)
    failing = [n for n in names if not ok(prompts[n])]
    return _result(rule, names and not failing, failing, expected, detail)


def rule_p1(prompts):
    """P1: the wrappers of each block type are equal, and each block type has a file."""
    measured = {}
    bad = []
    for block in BLOCKS:
        names = _names(prompts, (block,))
        distinct = {prompts[n]["wrapper"] for n in names}
        measured[block] = {"files": len(names), "distinct_bodies": len(distinct)}
        if len(names) < 1 or len(distinct) != 1:
            bad.append(block)
    return _result("P1", not bad, measured,
                   {block: {"files": ">= 1", "distinct_bodies": 1} for block in BLOCKS},
                   "block types with no file or with differing bodies: " + (", ".join(bad) or "none"))


def rule_p2(prompts):
    """P2: the sentence is in every full-block body."""
    return _per_file("P2", prompts, FULL_BLOCKS, lambda p: SENTENCE in p["body"], [],
                     "files without the sentence, listed")


def rule_p3(prompts):
    """P3: the four placeholders are in every full-block body."""
    return _per_file("P3", prompts, FULL_BLOCKS,
                     lambda p: all(ph in p["body"] for ph in PLACEHOLDERS), [],
                     "files missing a placeholder, listed")


def rule_p4(prompts):
    """P4: the five report lines are consecutive, exact and in order in every full-block body."""
    want = list(REPORT_LINES)

    def ok(p):
        lines = [line.rstrip() for line in p["body"].split("\n")]
        return any(lines[i:i + len(want)] == want for i in range(len(lines)))

    return _per_file("P4", prompts, FULL_BLOCKS, ok, [],
                     "files without the five report lines in order, listed")


def rule_p5(prompts, retro):
    """P5: the retro template text is in every full-block body."""
    return _per_file("P5", prompts, FULL_BLOCKS, lambda p: retro in p["body"], [],
                     "files without the retro template, listed")


def rule_p6(prompts):
    """P6: no full-block body holds the word "thinking" or "reasoning"."""
    return _per_file("P6", prompts, FULL_BLOCKS, lambda p: not BANNED.search(p["body"]), [],
                     "files that hold the banned word, listed")


def rule_p7(prompts):
    """P7: every f-follow-up body is the placeholder {{TASK}} alone."""
    return _per_file("P7", prompts, ("f-follow-up",), lambda p: p["body"].strip() == "{{TASK}}",
                     [], "f-follow-up files whose body is not {{TASK}} alone, listed")


def evaluate(prompts, retro):
    """Return the seven rule results, in order P1 to P7."""
    return [rule_p1(prompts), rule_p2(prompts), rule_p3(prompts), rule_p4(prompts),
            rule_p5(prompts, retro), rule_p6(prompts), rule_p7(prompts)]


def main(argv):
    """Run the checks on AGENTS_DIR and RETRO_TEMPLATE, or the self-test. Return the exit code."""
    parser = argparse.ArgumentParser(description="Check the launch prompts of docs/bench/agents/ (S22).")
    parser.add_argument("agents_dir", nargs="?", help="folder of the prompt files")
    parser.add_argument("retro_template", nargs="?", help="retro-template.md")
    parser.add_argument("--out", help="JSON result file")
    parser.add_argument("--self-test", action="store_true", help="run the self-test and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if not (args.agents_dir and args.retro_template and args.out):
        parser.error("AGENTS_DIR, RETRO_TEMPLATE and --out are required")
    try:
        print(f"reading {args.agents_dir}", file=sys.stderr)
        prompts = load_prompts(args.agents_dir)
        retro = retro_inner(args.retro_template)
    except (InputError, OSError, ValueError) as exc:
        print(f"check_prompts: {exc}", file=sys.stderr)
        return 2
    try:
        rules = evaluate(prompts, retro)
        files = {name: prompts[name]["file_sha"] for name in sorted(prompts)}
        wrappers = {}
        for block in BLOCKS:
            names = _names(prompts, (block,))
            wrappers[block] = sha_text(prompts[names[0]]["wrapper"]) if names else None
        result = {"files": files, "wrappers": wrappers, "rules": rules,
                  "all_rules_pass": all(r["pass"] for r in rules)}
        benchlib.supersede(args.out)
        Path(args.out).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        for name in sorted(files):
            print(f"{files[name]}  {name}")
        for block in BLOCKS:
            print(f"{wrappers[block]}  wrapper {block}")
        for r in rules:
            print(f"{r['rule']} {'pass' if r['pass'] else 'FAIL'}: {r['detail']}", file=sys.stderr)
    except Exception:
        traceback.print_exc()
        return 3
    return 0


# ---------------------------------------------------------------- self-test

ARMS = ("alpha", "beta")
RETRO_INNER_FIXTURE = (
    "# Retro\n\n## What I did\n(3 to 6 lines.)\n\n"
    "This retro is not evidence that the work is correct. The artifacts are."
)


def _full_body(arm):
    """Return a full-block body with an arm-specific "Your tool" section."""
    lines = [
        "You are working alone in this directory. Build the film.",
        "",
        "## Rules",
        "",
        "- " + SENTENCE,
        "- {{RUN_RULE}}",
        "- Limits: {{WALL_CAP_MIN}} minutes and {{OUTPUT_CAP}} output tokens.",
        "",
        TOOL_HEADING,
        "",
        f"This film is made with the {arm} tool. Run its brief first.",
        "",
        "## The task",
        "",
        "{{TASK}}",
        "",
        "## When you are done",
        "",
        *REPORT_LINES,
        "",
        "Then write RETRO.md in this directory.",
        "",
        RETRO_INNER_FIXTURE,
        "",
    ]
    return "\n".join(lines)


def _file_text(block, arm, body):
    """Return a prompt file with the marker pair around `body`."""
    return f"# Block {block}: {arm}\n\nFor the driver, not sent to the agent:\n\n{BEGIN}\n{body}\n{END}\n"


def build_set(name, edit=None):
    """Write the fixture set `name` under testdata/S22 and return its folder.

    `edit` is (file name, old text, new text): one replacement made in that file.
    """
    dest = TESTDATA / name
    agents = dest / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (dest / "retro-template.md").write_text(
        f"# Run retro: template\n\n{RETRO_BEGIN}\n{RETRO_INNER_FIXTURE}\n{RETRO_END}\n", encoding="utf-8")
    for block in BLOCKS:
        for arm in ARMS:
            body = "{{TASK}}" if block == "f-follow-up" else _full_body(arm)
            text = _file_text(block, arm, body)
            fname = f"{block}-{arm}.md"
            if edit is not None and edit[0] == fname:
                if edit[1] not in text:
                    raise RuntimeError(f"fixture edit did not apply to {fname}")
                text = text.replace(edit[1], edit[2], 1)
            (agents / fname).write_text(text, encoding="utf-8")
    return dest


FAIL_EDITS = {
    "P1": ("note-beta.md", "You are working alone in this directory.",
           "You are working alone in this directory now."),
    "P2": ("j-flex-alpha.md", SENTENCE, "Do not read the rest."),
    "P3": ("b-port-beta.md", "- {{RUN_RULE}}\n", ""),
    "P4": ("a-first-cut-alpha.md",
           "FAULTS: none, or each fault you know of\nCHANGED: the files you changed",
           "CHANGED: the files you changed\nFAULTS: none, or each fault you know of"),
    "P5": ("note-alpha.md", "This retro is not evidence that the work is correct.",
           "This retro is evidence that the work is correct."),
    "P6": ("note-alpha.md", "You are working alone in this directory.",
           "You are reasoning alone in this directory."),
    "P7": ("f-follow-up-alpha.md", "{{TASK}}", "{{TASK}}\nPlease add more."),
}


def _run_set(folder):
    """Return {rule id: rule result} for the fixture set in `folder`."""
    prompts = load_prompts(folder / "agents")
    retro = retro_inner(folder / "retro-template.md")
    return {r["rule"]: r for r in evaluate(prompts, retro)}


def self_test():
    """Check each rule on one passing and one failing fixture set. Return 0 when all hold, else 1."""
    good = _run_set(build_set("good"))
    ok_all = True
    for rule_id, desc in RULE_TEXT.items():
        passing = good[rule_id]["pass"] is True
        failing = _run_set(build_set(f"{rule_id}-fail", FAIL_EDITS[rule_id]))[rule_id]["pass"] is False
        ok_all = ok_all and passing and failing
        print(f"{rule_id} {desc}: passing case {'pass' if passing else 'FAIL'}, "
              f"failing case {'fail' if failing else 'FAIL'}")
    print(f"self-test: {len(RULE_TEXT)} rules, {'all hold' if ok_all else 'a check did not hold'}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
