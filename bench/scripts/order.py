"""S06 order.py: draws and extends the run order of one round.

Harness section 6, with rubric A17, A26, A30 and A32.

  order.py draw <round> <block>               block A, C, D, E, G or J
  order.py extra <round> --triggers FILE      the 3 extra runs of rubric A30
  order.py third <round> <task> --split FILE  replicate 3 of one block J task (A32)

Output: order/<round>.json under the bench folder. Each call appends one entry
with its own seed and date. Entries are never rewritten.

Inputs that the spec does not name, and so are chosen here:
  --triggers FILE  JSON list of {"cell": "N1", "pair": ["movas", "remotion"]}, one
                   item per pair that fired in a cell (report.py triggers).
  --split FILE     JSON object {"J1": ["movas", "fframes"], "J2": []}, the arms
                   that split per task (report.py j-split).

Exit codes: 0 ran, 2 bad input, 3 internal error.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import datetime
import io
import json
import os
import random
import re
import sys
from pathlib import Path

import benchlib

ARMS = ("remotion", "movas", "hyperframes", "givemotion", "fframes")
MARKS = ("counted", "apart", "carrier")
DRAWABLE = ("A", "C", "D", "E", "G", "J")
BLOCK_CELLS = {
    "A": ["A"],
    "C": ["N1", "N2", "N3", "N4"],
    "D": ["N5", "N6"],
    "E": ["N7", "N8"],
    "J": ["J1", "J2", "J3", "J4", "J5", "J6"],
}
CELL_BLOCK = {cell: block for block, cells in BLOCK_CELLS.items() for cell in cells}
CELL_BLOCK["F1"] = "F"
TRIGGER_CELLS = ["A", "N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8", "F1"]
EXTRA_REPS = (4, 5, 6)
G_ROUNDS = 5
ROUND_RE = re.compile(r"^R[0-9]+$")


class BadInput(Exception):
    """A refusal of the input. The script exits 2."""


def rotate(seq, k):
    """Return `seq` rotated left by `k` places."""
    k %= len(seq)
    return list(seq[k:]) + list(seq[:k])


def max_rep(block):
    """Return the highest replicate that a draw of `block` holds."""
    if block == "G":
        return G_ROUNDS
    if block == "J":
        return 2
    return 3


def allowed_pairs(cell):
    """Return the pairs of rubric A30's table that `cell` can fire, as frozensets."""
    movas_remotion = frozenset({"movas", "remotion"})
    movas_fframes = frozenset({"movas", "fframes"})
    if cell in ("A", "N1", "N2", "N3", "N4"):
        return {movas_remotion, movas_fframes}
    if cell in ("N5", "N6", "N7", "N8"):
        return {movas_fframes}
    if cell == "F1":
        return {frozenset({"movas", arm}) for arm in ARMS if arm != "movas"}
    return set()


def result(rule, name, ok, measured, expected, detail=""):
    """Return one rule result in the shape of harness section 7.0."""
    return {
        "rule": rule,
        "pass": bool(ok),
        "measured": measured,
        "expected": expected,
        "detail": f"{name}. {detail}".strip(),
    }


def now():
    """Return the local date and time as an ISO string, to the second."""
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def new_seed():
    """Return a seed from the system's random source."""
    return random.SystemRandom().getrandbits(63)


def make_row(round_label, block, cell, rep, arm, group, mark=None):
    """Return one run row. Block G rows have no cell and no run id."""
    run_id = None if block == "G" else f"{round_label}-{block}-{cell}-{arm}-r{rep}"
    row = {
        "arm": arm,
        "block": block,
        "cell": cell,
        "group": group,
        "position": 0,
        "replicate": rep,
        "run_id": run_id,
    }
    if mark is not None:
        row["mark"] = mark
    return row


def base_orders(entries):
    """Return {(block, cell): arm order of replicate 1} from the draw entries."""
    base = {}
    for entry in entries:
        if entry["kind"] != "draw":
            continue
        for row in entry["rows"]:
            if row["replicate"] == 1 and row["block"] != "F":
                base.setdefault((row["block"], row["cell"]), []).append(row["arm"])
    return base


def build_draw(round_label, block, seed, date):
    """Return a draw entry for `block`, from `random.Random(seed)`."""
    if block not in DRAWABLE:
        raise BadInput(
            f"block {block} has no run order in S06; F1 is drawn with N1 in block C"
        )
    rng = random.Random(seed)
    rows = []
    if block == "G":
        base = rng.sample(ARMS, len(ARMS))
        for k in range(1, G_ROUNDS + 1):
            for arm in rotate(base, k - 1):
                rows.append(make_row(round_label, "G", None, k, arm, f"G-r{k}"))
        return {"kind": "draw", "block": "G", "cells": [], "date": date, "seed": seed, "rows": rows}
    cells = rng.sample(BLOCK_CELLS[block], len(BLOCK_CELLS[block]))
    for cell in cells:
        base = rng.sample(ARMS, len(ARMS))
        for rep in range(1, max_rep(block) + 1):
            for arm in rotate(base, rep - 1):
                rows.append(make_row(round_label, block, cell, rep, arm, f"{cell}-r{rep}"))
                if cell == "N1":
                    rows.append(make_row(round_label, "F", "F1", rep, arm, f"N1-r{rep}"))
    return {"kind": "draw", "block": block, "cells": cells, "date": date, "seed": seed, "rows": rows}


def build_extra(round_label, entries, fired, seed, date):
    """Return an extra entry for `fired`, {cell: set of arms} from the triggers.

    Rubric A17, per arm. For N1, an arm that fired in N1 gets counted N1 runs,
    and its F1 runs are counted when F1 fired for it and apart when not. An arm
    that fired only in F1 gets N1 carriers, and its F1 runs are counted.
    """
    base = base_orders(entries)
    plan = {}
    n1 = fired.get("N1", set())
    f1 = fired.get("F1", set())
    if n1 or f1:
        plan["N1"] = {
            arm: ("counted" if arm in n1 else "carrier", "counted" if arm in f1 else "apart")
            for arm in sorted(n1 | f1)
        }
    for cell, arms in fired.items():
        if cell in ("N1", "F1") or not arms:
            continue
        plan[cell] = {arm: ("counted", None) for arm in sorted(arms)}
    for cell in plan:
        if (CELL_BLOCK[cell], cell) not in base:
            raise BadInput(f"cell {cell} has no draw in {round_label}")
    ordered = [cell for cell in TRIGGER_CELLS if cell in plan]
    groups = [(cell, rep) for cell in ordered for rep in EXTRA_REPS]
    random.Random(seed).shuffle(groups)
    rows = []
    for cell, rep in groups:
        block = CELL_BLOCK[cell]
        for arm in rotate(base[(block, cell)], rep - 1):
            if arm not in plan[cell]:
                continue
            mark, f1_mark = plan[cell][arm]
            rows.append(make_row(round_label, block, cell, rep, arm, f"{cell}-r{rep}", mark))
            if cell == "N1":
                rows.append(make_row(round_label, "F", "F1", rep, arm, f"N1-r{rep}", f1_mark))
    return {
        "kind": "extra",
        "date": date,
        "seed": seed,
        "fired": {cell: sorted(arms) for cell, arms in sorted(fired.items())},
        "rows": rows,
    }


def build_third(round_label, entries, task, split, seed, date):
    """Return a third entry: replicate 3 of `task` for the arms of `split`."""
    base = base_orders(entries)
    if ("J", task) not in base:
        raise BadInput(f"task {task} has no block J draw in {round_label}")
    arms = [arm for arm in rotate(base[("J", task)], 2) if arm in split]
    rows = [make_row(round_label, "J", task, 3, arm, f"{task}-r3") for arm in arms]
    return {
        "kind": "third",
        "task": task,
        "split": sorted(split),
        "date": date,
        "seed": seed,
        "rows": rows,
    }


def _groups(entry):
    """Return {(block, cell, replicate): rows} in file order. Block F is left out."""
    out = {}
    for row in entry["rows"]:
        if row["block"] == "F":
            continue
        out.setdefault((row["block"], row["cell"], row["replicate"]), []).append(row)
    return out


def rule_o1(entries):
    """O1: each run key (block, cell, arm, replicate) occurs once in the file."""
    seen = set()
    dupes = 0
    for entry in entries:
        for row in entry["rows"]:
            key = (row["block"], row["cell"], row["arm"], row["replicate"])
            if key in seen:
                dupes += 1
            seen.add(key)
    return result("O1", "each run key once", dupes == 0, dupes, 0, f"{len(seen)} keys")


def rule_o2(entries):
    """O2: each group of a draw holds each of the five arms once."""
    bad = 0
    for entry in entries:
        if entry["kind"] != "draw":
            continue
        for rows in _groups(entry).values():
            if sorted(row["arm"] for row in rows) != sorted(ARMS):
                bad += 1
    return result("O2", "each drawn group holds each arm once", bad == 0, bad, 0)


def rule_o3(entries):
    """O3: each group's arm order is the cell's replicate-1 order rotated by replicate minus 1."""
    base = base_orders(entries)
    bad = 0
    for entry in entries:
        for (block, cell, rep), rows in _groups(entry).items():
            key = (block, cell)
            if key not in base:
                bad += 1
                continue
            seen = [row["arm"] for row in rows]
            want = [arm for arm in rotate(base[key], rep - 1) if arm in seen]
            if seen != want:
                bad += 1
    return result("O3", "arm order rotates one place per replicate", bad == 0, bad, 0)


def rule_o4(entries):
    """O4: each F1 run directly follows the N1 run of the same arm and replicate."""
    bad = 0
    total = 0
    for entry in entries:
        rows = entry["rows"]
        for i, row in enumerate(rows):
            if row["block"] != "F":
                continue
            total += 1
            prev = rows[i - 1] if i > 0 else None
            if not (
                prev is not None
                and prev["block"] == "C"
                and prev["cell"] == "N1"
                and prev["arm"] == row["arm"]
                and prev["replicate"] == row["replicate"]
            ):
                bad += 1
    return result("O4", "each F1 run follows its N1 run", bad == 0, bad, 0, f"{total} F1 runs")


def rule_o5(entries):
    """O5: marks. Draw rows carry none. Extra rows carry one, on replicates 4 to 6, never on block J.

    A carrier N1 run is followed by a counted F1 run. An apart F1 run follows a counted N1 run.
    """
    bad = 0
    for entry in entries:
        rows = entry["rows"]
        for i, row in enumerate(rows):
            mark = row.get("mark")
            if entry["kind"] == "extra":
                ok = (
                    mark in MARKS
                    and row["replicate"] in EXTRA_REPS
                    and row["block"] != "J"
                    and (mark != "carrier" or (row["block"] == "C" and row["cell"] == "N1"))
                    and (mark != "apart" or row["block"] == "F")
                )
                if ok and mark == "carrier":
                    nxt = rows[i + 1] if i + 1 < len(rows) else None
                    ok = (
                        nxt is not None
                        and nxt["block"] == "F"
                        and nxt["arm"] == row["arm"]
                        and nxt["replicate"] == row["replicate"]
                        and nxt.get("mark") == "counted"
                    )
                if ok and mark == "apart":
                    prev = rows[i - 1] if i > 0 else None
                    ok = (
                        prev is not None
                        and prev["block"] == "C"
                        and prev["cell"] == "N1"
                        and prev["arm"] == row["arm"]
                        and prev["replicate"] == row["replicate"]
                        and prev.get("mark") == "counted"
                    )
            elif entry["kind"] == "third":
                ok = mark is None and row["replicate"] == 3
            else:
                ok = mark is None and row["replicate"] <= max_rep(row["block"])
            if not ok:
                bad += 1
    return result("O5", "marks follow rubric A17 and the replicate rules", bad == 0, bad, 0)


def rule_o6(entries):
    """O6: a third entry holds replicate 3 of its task, for exactly the arms of its split."""
    bad = 0
    for entry in entries:
        if entry["kind"] != "third":
            continue
        arms = [row["arm"] for row in entry["rows"]]
        ok = (
            sorted(arms) == sorted(entry["split"])
            and len(set(arms)) == len(arms)
            and set(entry["split"]) <= set(ARMS)
            and all(
                row["block"] == "J" and row["cell"] == entry["task"] and row["replicate"] == 3
                for row in entry["rows"]
            )
        )
        if not ok:
            bad += 1
    return result("O6", "third runs are replicate 3 of the split arms only", bad == 0, bad, 0)


def rule_results(entries):
    """Return the six rule results of the order file."""
    return [rule(entries) for rule in (rule_o1, rule_o2, rule_o3, rule_o4, rule_o5, rule_o6)]


def renumber(entries):
    """Set the global position of every row, counted from 1 in file order."""
    n = 0
    for entry in entries:
        for row in entry["rows"]:
            n += 1
            row["position"] = n


def order_path(round_label):
    """Return the path of the order file of `round_label`."""
    return benchlib.BENCH / "order" / f"{round_label}.json"


def check_round(round_label):
    """Refuse a round label that is not R followed by digits."""
    if not ROUND_RE.match(round_label):
        raise BadInput(f"round label {round_label!r} must be R followed by digits, such as R1")


def load_round(round_label, must_exist):
    """Return the order file as a dict. A missing file is an error when `must_exist`."""
    path = order_path(round_label)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if must_exist:
        raise BadInput(f"no order file for {round_label}; run `order.py draw` first")
    return {"round": round_label, "entries": []}


def save_round(round_label, data):
    """Check the six rules, then write the file atomically. A failed rule is an internal error."""
    renumber(data["entries"])
    failed = [r for r in rule_results(data["entries"]) if not r["pass"]]
    if failed:
        raise RuntimeError("order rules failed: " + "; ".join(r["detail"] for r in failed))
    path = order_path(round_label)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    benchlib.supersede(path)
    os.replace(tmp, path)


def read_triggers(path):
    """Return {cell: set of arms} from a triggers file. Refuses a pair that A30 does not name."""
    items = load_json(path)
    if not isinstance(items, list):
        raise BadInput(f"{path}: triggers must be a JSON list")
    fired = {}
    for item in items:
        if not isinstance(item, dict) or set(item) != {"cell", "pair"}:
            raise BadInput(f"{path}: each trigger has exactly the keys cell and pair")
        cell, pair = item["cell"], item["pair"]
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(a, str) for a in pair)):
            raise BadInput(f"{path}: pair must be a list of two arm names")
        if len(set(pair)) != 2 or frozenset(pair) not in allowed_pairs(cell):
            raise BadInput(f"{path}: pair {pair} is not a pair of rubric A30 for cell {cell}")
        fired.setdefault(cell, set()).update(pair)
    return fired


def read_split(path, task):
    """Return the set of arms that split for `task`. Refuses a task or arm name that is unknown."""
    obj = load_json(path)
    if not isinstance(obj, dict) or task not in obj:
        raise BadInput(f"{path}: no entry for task {task}")
    arms = obj[task]
    if not (isinstance(arms, list) and all(isinstance(a, str) for a in arms)):
        raise BadInput(f"{path}: the arms of {task} must be a list of names")
    if len(set(arms)) != len(arms) or not set(arms) <= set(ARMS):
        raise BadInput(f"{path}: the arms of {task} must be distinct names of the five arms")
    return set(arms)


def load_json(path):
    """Return the parsed JSON file at `path`. A missing or unreadable file is bad input."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BadInput(f"cannot read {path}: {exc}") from exc


def cmd_draw(round_label, block):
    """Draw the order of one block and append it to the round's file."""
    check_round(round_label)
    block = block.upper()
    data = load_round(round_label, must_exist=False)
    if any(e["kind"] == "draw" and e["block"] == block for e in data["entries"]):
        raise BadInput(f"block {block} is already drawn in {round_label}")
    entry = build_draw(round_label, block, new_seed(), now())
    data["entries"].append(entry)
    save_round(round_label, data)
    return f"draw {block} in {round_label}: {len(entry['rows'])} rows, seed {entry['seed']}"


def cmd_extra(round_label, triggers_path):
    """Append the extra runs of rubric A30 for the pairs in the triggers file."""
    check_round(round_label)
    data = load_round(round_label, must_exist=True)
    if any(e["kind"] == "extra" for e in data["entries"]):
        raise BadInput(f"extra runs are already drawn in {round_label}")
    fired = read_triggers(triggers_path)
    entry = build_extra(round_label, data["entries"], fired, new_seed(), now())
    data["entries"].append(entry)
    save_round(round_label, data)
    return f"extra in {round_label}: {len(entry['rows'])} rows, seed {entry['seed']}"


def cmd_third(round_label, task, split_path):
    """Append replicate 3 of block J `task` for the arms that split."""
    check_round(round_label)
    if task not in BLOCK_CELLS["J"]:
        raise BadInput(f"task {task} is not a block J task")
    data = load_round(round_label, must_exist=True)
    if any(e["kind"] == "third" and e["task"] == task for e in data["entries"]):
        raise BadInput(f"the third run of {task} is already drawn in {round_label}")
    split = read_split(split_path, task)
    entry = build_third(round_label, data["entries"], task, split, new_seed(), now())
    data["entries"].append(entry)
    save_round(round_label, data)
    return f"third {task} in {round_label}: {len(entry['rows'])} rows, seed {entry['seed']}"


def build_parser():
    """Return the argument parser."""
    parser = argparse.ArgumentParser(prog="order.py", description="Draw the run order of a round (S06).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_draw = sub.add_parser("draw", help="draw the order of one block")
    p_draw.add_argument("round")
    p_draw.add_argument("block")
    p_extra = sub.add_parser("extra", help="append the extra runs of rubric A30")
    p_extra.add_argument("round")
    p_extra.add_argument("--triggers", required=True, help="JSON list of fired pairs")
    p_third = sub.add_parser("third", help="append replicate 3 of a block J task (A32)")
    p_third.add_argument("round")
    p_third.add_argument("task")
    p_third.add_argument("--split", required=True, help="JSON object of split arms per task")
    return parser


def main(argv=None):
    """Run the command line. Returns the exit code."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--self-test" in argv:
        return self_test()
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "draw":
            message = cmd_draw(args.round, args.block)
        elif args.cmd == "extra":
            message = cmd_extra(args.round, args.triggers)
        else:
            message = cmd_third(args.round, args.task, args.split)
    except BadInput as exc:
        print(f"order.py: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # internal error: report and exit 3
        print(f"order.py: internal error: {exc!r}", file=sys.stderr)
        return 3
    print(message, file=sys.stderr)
    return 0


# ---------------------------------------------------------------- self-test

def quiet(argv):
    """Run main with progress lines held back, so the self-test prints one line per check."""
    with contextlib.redirect_stderr(io.StringIO()):
        return main(argv)


TESTDATA = Path(__file__).resolve().parent / "testdata" / "S06"
DATE = "2026-01-01T00:00:00+00:00"


def good_entries():
    """Return a file in memory with every kind of entry, all valid."""
    entries = [
        build_draw("R1", "A", 11, DATE),
        build_draw("R1", "C", 12, DATE),
        build_draw("R1", "J", 13, DATE),
        build_draw("R1", "G", 14, DATE),
    ]
    fired = {"A": {"movas", "remotion"}, "N1": {"movas", "remotion"}, "F1": {"fframes"}}
    entries.append(build_extra("R1", entries, fired, 15, DATE))
    entries.append(build_third("R1", entries, "J1", {"movas", "fframes"}, 16, DATE))
    return entries


def first_index(rows, **want):
    """Return the index of the first row whose fields match `want`."""
    for i, row in enumerate(rows):
        if all(row.get(k) == v for k, v in want.items()):
            return i
    raise KeyError(want)


def self_test():
    """Check each rule with a passing and a failing case, and the command line with real files."""
    import tempfile

    failures = 0
    real_bench = benchlib.BENCH

    def line(name, good_ok, bad_caught, detail=""):
        nonlocal failures
        ok = good_ok and bad_caught
        failures += 0 if ok else 1
        state = "ok" if ok else "FAIL"
        print(
            f"{state}  {name}: good case {'passes' if good_ok else 'fails'}, "
            f"bad case {'caught' if bad_caught else 'missed'}{detail}"
        )

    def rule_pair(name, rule_fn, bad_entries):
        good = rule_fn(good_entries())
        bad = rule_fn(bad_entries)
        line(name, good["pass"], not bad["pass"], f" ({bad['measured']} bad)")

    with tempfile.TemporaryDirectory() as tmp:
        benchlib.BENCH = Path(tmp)
        try:
            # O1: duplicate run key
            bad = good_entries()
            bad[0]["rows"].append(copy.deepcopy(bad[0]["rows"][0]))
            rule_pair("O1 run keys unique", rule_o1, bad)

            # O2: an arm twice in one draw group
            bad = good_entries()
            bad[0]["rows"][1]["arm"] = bad[0]["rows"][0]["arm"]
            rule_pair("O2 draw groups hold five arms", rule_o2, bad)

            # O3: two arms of a replicate-2 group swapped in the C draw (N2 has no F1 rows)
            bad = good_entries()
            idx = [i for i, r in enumerate(bad[1]["rows"]) if r["cell"] == "N2" and r["replicate"] == 2]
            a, b = idx[0], idx[1]
            bad[1]["rows"][a]["arm"], bad[1]["rows"][b]["arm"] = bad[1]["rows"][b]["arm"], bad[1]["rows"][a]["arm"]
            rule_pair("O3 arm order rotates per replicate", rule_o3, bad)

            # O4: an F1 run moved before its N1 run
            bad = good_entries()
            i = first_index(bad[1]["rows"], block="F")
            bad[1]["rows"][i - 1], bad[1]["rows"][i] = bad[1]["rows"][i], bad[1]["rows"][i - 1]
            rule_pair("O4 F1 follows its N1 run", rule_o4, bad)

            # O5: a counted N1 extra run marked apart
            bad = good_entries()
            ext = bad[4]["rows"]
            i = first_index(ext, block="C", mark="counted")
            ext[i]["mark"] = "apart"
            rule_pair("O5 marks follow rubric A17", rule_o5, bad)

            # O6: a third run on an arm that did not split
            bad = good_entries()
            bad[5]["rows"][0]["arm"] = "hyperframes"
            rule_pair("O6 third runs on split arms only", rule_o6, bad)

            # A30 table: which pairs each cell can fire
            good_ok = allowed_pairs("N5") == {frozenset({"movas", "fframes"})} and not allowed_pairs("J1")
            bad_caught = frozenset({"movas", "remotion"}) not in allowed_pairs("N5")
            line("A30 pairs per cell", good_ok, bad_caught)

            # CLI: draw once per block, refusals
            good_rc = quiet(["draw", "R1", "C"]) == 0
            bad_rc = quiet(["draw", "R1", "C"]) == 2
            line("draw C once", good_rc, bad_rc)

            good_rc = quiet(["draw", "R1", "D"]) == 0
            bad_rc = quiet(["draw", "R1", "F"]) == 2
            line("draw refuses F", good_rc, bad_rc)

            # CLI: A and J drawn, then extra with the fixture triggers
            rc_a = quiet(["draw", "R1", "A"]) == 0 and quiet(["draw", "R1", "J"]) == 0
            good_rc = rc_a and quiet(["extra", "R1", "--triggers", str(TESTDATA / "triggers_ok.json")]) == 0
            bad_rc = quiet(["extra", "R1", "--triggers", str(TESTDATA / "triggers_bad_block_j.json")]) == 2
            line("extra refuses a pair not in A30", good_rc, bad_rc)

            data = json.loads(order_path("R1").read_text(encoding="utf-8"))
            ext_rows = [r for e in data["entries"] if e["kind"] == "extra" for r in e["rows"]]
            carriers = [r for r in ext_rows if r.get("mark") == "carrier"]
            ok_carry = len(carriers) == 3 and all(r["arm"] == "fframes" for r in carriers)
            line("extra makes N1 carriers for an F1-only arm", ok_carry, quiet(["extra", "R1", "--triggers", str(TESTDATA / "triggers_ok.json")]) == 2)

            # CLI: third with the fixture split, and a bad arm name
            good_rc = quiet(["third", "R1", "J1", "--split", str(TESTDATA / "split_ok.json")]) == 0
            bad_rc = quiet(["third", "R1", "J2", "--split", str(TESTDATA / "split_bad_arm.json")]) == 2
            data = json.loads(order_path("R1").read_text(encoding="utf-8"))
            third = [e for e in data["entries"] if e["kind"] == "third"]
            ok_rows = len(third) == 1 and [r["arm"] for r in third[0]["rows"]] == [
                a for a in rotate(base_orders(data["entries"])[("J", "J1")], 2) if a in {"movas", "fframes"}
            ]
            line("third runs follow the split file", good_rc and ok_rows, bad_rc)

            # CLI: block G gives five rounds of five arms
            good_rc = quiet(["draw", "R1", "G"]) == 0
            data = json.loads(order_path("R1").read_text(encoding="utf-8"))
            g_rows = [r for e in data["entries"] if e["kind"] == "draw" and e["block"] == "G" for r in e["rows"]]
            ok_g = len(g_rows) == 25 and all(
                sorted(r["arm"] for r in g_rows if r["replicate"] == k) == sorted(ARMS) for k in range(1, 6)
            )
            line("draw G gives five rounds of five arms", good_rc and ok_g, quiet(["draw", "R1", "G"]) == 2)

            # Output: sorted keys, seed recorded as an int
            text = order_path("R1").read_text(encoding="utf-8")
            ok_format = text == json.dumps(json.loads(text), sort_keys=True, indent=2) + "\n"
            seeds = all(isinstance(e["seed"], int) for e in data["entries"])
            reversed_top = dict(reversed(list(json.loads(text).items())))
            loose = json.dumps(reversed_top, indent=2) + "\n" != text
            line("order file is sorted JSON with seeds", ok_format and seeds, loose)

            # a second save keeps the first file as a superseded record
            round_dir = order_path("R1").parent
            before = sorted(p.name for p in round_dir.glob("R1*.superseded"))
            save_round("R1", json.loads(text))
            after = sorted(p.name for p in round_dir.glob("R1*.superseded"))
            new_aside = [n for n in after if n not in before]
            kept = len(new_aside) == 1 and (round_dir / new_aside[0]).read_text(encoding="utf-8") == text
            line("a saved round moves the old file aside", kept, benchlib.supersede(round_dir / "none.json") is None)
        finally:
            benchlib.BENCH = real_bench

    print(f"{'PASS' if failures == 0 else 'FAIL'}: {failures} failing checks")
    return 0 if failures == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
