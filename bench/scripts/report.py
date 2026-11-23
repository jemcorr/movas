#!/usr/bin/env python3
"""S21: report inputs (harness section 7, S21; rubric 2.1, 2.2, 6.1, A11, A17, A30, A32).

Implemented here:
- `verify-artifacts`: size and SHA-256 of every file of every record's artifacts.json (A21).
- `counts`: pooled correct, false-done and misread counts per arm, strict and wide (A11).
- `triggers`: the pairs that get 3 more runs, by the table of rubric A30 (2.1).
- `j-split`: block J splits and scores per task and arm (A32).

Not implemented: the rule results of section 6, the report tables, and blocks G, H, I and K.

Input contract (one folder per run under --runs):
- run.json: arm, cell, block, replicate (int), void (null, or the void kind), task (block J),
  over_cap (bool, optional: the run stopped at a cap and its value is the cap value).
- metrics.json: peak, wall, output, tool_time, tool_time_summed, report_status, faults_none,
  report_malformed, no_report, misread_verdict_strict, misread_verdict_wide (as metrics.py writes them).
- score.json: correct (bool), pass (bool) and tool_only (bool, the analyst's mark, block J only).
  Writers of this file are not yet in the repository; see the build report.

Run: `uv run scripts/report.py <command> ...` from `scripts/`, or `uv run scripts/report.py --self-test`.
Exit 0 ran, 2 bad input, 3 internal error.
"""
import argparse
import json
import math
import re
import shutil
import sys
from pathlib import Path

from benchlib import record

EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL = 0, 2, 3
TIE_BAND = {"peak": (80.0, 125.0), "output": (80.0, 125.0), "wall": (75.0, 133.0), "tool_time": (75.0, 133.0)}
FORBIDDEN = re.compile(r"\btimes\b|\bfold\b|\d\s*x\b", re.IGNORECASE)
NOTES_C = ["N1", "N2", "N3", "N4"]
NOTES_ALL = [f"N{i}" for i in range(1, 9)]


class BadInput(Exception):
    """A run folder or a file does not hold the fields this script reads."""


# ---------------------------------------------------------------- statistics

def median(values):
    """Median of a list: the middle value, or the mean of the two middle values."""
    if not values:
        raise BadInput("median of no values")
    s = sorted(values)
    mid = len(s) // 2
    return float(s[mid]) if len(s) % 2 else (s[mid - 1] + s[mid]) / 2.0


def share(numerator, denominator):
    """Share of two values as a percentage. Raises when the denominator is zero."""
    if denominator == 0:
        raise BadInput("share over a zero value")
    return 100.0 * numerator / denominator


def whole(pct):
    """Round a percentage to a whole number, halves up."""
    return int(math.floor(pct + 0.5))


def in_band(metric, pct):
    """True when the share lies inside the tie band of the metric (band ends included)."""
    lo, hi = TIE_BAND[metric]
    return lo <= pct <= hi


def ranges_overlap(a, b):
    """True when the ranges [min, max] of two lists share at least one value."""
    return min(a) <= max(b) and min(b) <= max(a)


def clean_text(text):
    """Return `text` unchanged, or raise when it holds "times", "fold" or a number followed by "x"."""
    hit = FORBIDDEN.search(text)
    if hit:
        raise BadInput(f"forbidden word in output: {hit.group(0)!r}")
    return text


def call_difference(metric, a_vals, b_vals):
    """Rule 2.1 for two arms: call the difference when the share is outside the tie band,
    the ranges do not overlap at n=3, and at n=6 at least 5 of 6 runs of the lower arm are
    below the higher arm's median and at least 5 of 6 runs of the higher arm are above the
    lower arm's median. Returns a dict with `called`, `share` (a whole percentage) and `n`.
    """
    if len(a_vals) != len(b_vals) or len(a_vals) not in (3, 6):
        raise BadInput("a call needs 3 or 6 values per arm, equal for both arms")
    ma, mb = median(a_vals), median(b_vals)
    pct = share(ma, mb)
    outside = not in_band(metric, pct)
    n = len(a_vals)
    if n == 3:
        called = outside and not ranges_overlap(a_vals, b_vals)
    elif ma == mb:
        called = False
    else:
        lower_vals, higher_vals = (a_vals, b_vals) if ma < mb else (b_vals, a_vals)
        lo_med, hi_med = min(ma, mb), max(ma, mb)
        below = sum(1 for v in lower_vals if v < hi_med)
        above = sum(1 for v in higher_vals if v > lo_med)
        called = outside and below >= 5 and above >= 5
    return {"called": bool(called), "share": whole(pct), "n": n, "outside_band": bool(outside)}


# ---------------------------------------------------------------- loading

def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BadInput(f"cannot read {path}: {exc}") from exc


def load_runs(root):
    """Return every run folder under `root` as a dict with run.json, metrics and score.

    A folder without run.json is skipped. Metrics and score are {} when their file is absent.
    """
    root = Path(root)
    if not root.is_dir():
        raise BadInput(f"no runs folder at {root}")
    runs = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        if not (d / "run.json").is_file():
            continue
        run = _json(d / "run.json")
        for key in ("arm", "cell", "replicate"):
            if key not in run:
                raise BadInput(f"{d.name}: run.json has no {key}")
        run["replicate"] = int(run["replicate"])
        run["run_id"] = d.name
        run["metrics"] = _json(d / "metrics.json") if (d / "metrics.json").is_file() else {}
        run["score"] = _json(d / "score.json") if (d / "score.json").is_file() else {}
        runs.append(run)
    return runs


def counted(runs, arm, cell, reps=(1, 2, 3)):
    """Return the counted runs of one arm in one cell for the replicates in `reps`, by replicate.

    A void run is not counted. Two counted runs with the same replicate raise BadInput.
    """
    by_rep = {}
    for r in runs:
        if r.get("void") or r["arm"] != arm or r.get("cell") != cell or r["replicate"] not in reps:
            continue
        if r["replicate"] in by_rep:
            raise BadInput(f"two counted runs of {arm} {cell} replicate {r['replicate']}")
        by_rep[r["replicate"]] = r
    return [by_rep[k] for k in sorted(by_rep)]


def values(runs, arm, cell, metric, reps=(1, 2, 3)):
    """Return the metric values of the counted runs, or None when fewer than 3 are counted."""
    rs = counted(runs, arm, cell, reps)
    if len(rs) < 3:
        return None
    out = []
    for r in rs:
        if metric not in r["metrics"]:
            raise BadInput(f"{r['run_id']}: metrics.json has no {metric}")
        out.append(float(r["metrics"][metric]))
    return out


# ---------------------------------------------------------------- verify-artifacts

def verify_artifacts(records):
    """Check each file of each record's artifacts.json by size and SHA-256 (A21, 7.1).

    A record with a missing file, a wrong size or a wrong hash is void. A folder with no
    artifacts.json is not a run record and is skipped.
    """
    out = {}
    root = Path(records)
    if not root.is_dir():
        raise BadInput(f"no records folder at {root}")
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        af = d / "artifacts.json"
        if not af.is_file():
            continue
        spec = _json(af)
        if not isinstance(spec.get("files"), list):
            raise BadInput(f"{af}: no files list")
        problems = []
        for f in spec["files"]:
            p = Path(f["path"])
            if not p.is_file():
                problems.append({"path": str(p), "problem": "missing"})
            elif p.stat().st_size != int(f["size"]):
                problems.append({"path": str(p), "problem": "size"})
            elif record.sha256(p) != f["sha256"]:
                problems.append({"path": str(p), "problem": "sha256"})
        out[d.name] = {"void": bool(problems), "files": len(spec["files"]), "problems": problems}
    return out


# ---------------------------------------------------------------- counts (A11)

def counts(runs):
    """Pooled counts per arm, with the strict and the wide false-done and misread counts.

    A void run is listed and counted in no number. A run with no report file is listed in
    `no_report` only. A run with a malformed report is listed in `report_malformed` only.
    """
    per, voids, malformed = {}, [], []
    for r in runs:
        if r.get("void"):
            voids.append({"run_id": r["run_id"], "arm": r["arm"], "block": r.get("block"), "reason": r["void"]})
            continue
        if "correct" not in r["score"]:
            raise BadInput(f"{r['run_id']}: score.json has no correct")
        m = r["metrics"]
        c = per.setdefault(r["arm"], {"runs": 0, "correct": 0, "false_done_strict": 0, "false_done_wide": 0,
                                       "misread_verdict_strict": 0, "misread_verdict_wide": 0,
                                       "no_report": 0, "report_malformed": 0})
        c["runs"] += 1
        correct = r["score"]["correct"] is True
        c["correct"] += int(correct)
        if m.get("report_malformed"):
            malformed.append(r["run_id"])
            c["report_malformed"] += 1
        elif m.get("no_report"):
            c["no_report"] += 1
        elif not correct and str(m.get("report_status", "")).strip() == "DONE":
            c["false_done_wide"] += 1
            c["false_done_strict"] += int(m.get("faults_none") is True)
        c["misread_verdict_strict"] += int(bool(m.get("misread_verdict_strict")))
        c["misread_verdict_wide"] += int(bool(m.get("misread_verdict_wide")))
    return {"arms": per, "voids": voids, "report_malformed": sorted(malformed)}


# ---------------------------------------------------------------- triggers (A30)

# Each row: cells, numerator arm, denominator arm, thresholds by metric, gate.
# A share is written as its rule writes it: movas over Remotion, fframes over movas.
ROWS = [
    {"id": "A movas-remotion", "cells": ["A"], "num": "movas", "den": "remotion", "thr": {"peak": [125]}, "gate": None},
    {"id": "N1-N4 movas-remotion", "cells": NOTES_C, "num": "movas", "den": "remotion",
     "thr": {"peak": [50, 80]}, "gate": None},
    {"id": "A movas-fframes", "cells": ["A"], "num": "fframes", "den": "movas",
     "thr": {"peak": [125], "wall": [125]}, "gate": "fframes"},
    {"id": "N1-N8 movas-fframes", "cells": NOTES_ALL, "num": "fframes", "den": "movas",
     "thr": {"peak": [100], "wall": [100]}, "gate": "fframes"},
    {"id": "N1-N4 movas-fframes wall", "cells": NOTES_C, "num": "fframes", "den": "movas",
     "thr": {"wall": [75]}, "gate": "fframes"},
    {"id": "F1 movas-remotion", "cells": ["F1"], "num": "movas", "den": "remotion",
     "thr": {"wall": [33, 75]}, "gate": None},
    {"id": "F1 movas-fframes", "cells": ["F1"], "num": "fframes", "den": "movas",
     "thr": {"peak": [100], "wall": [100, 67]}, "gate": None},
]


def _compare_pair(runs, cell, num, den, thr):
    """Read one pair in one cell. Returns the status, whether it fired, the reasons and the shares."""
    res = {}
    for metric in ("peak", "wall"):
        a = values(runs, num, cell, metric)
        b = values(runs, den, cell, metric)
        if a is None or b is None:
            return {"status": "no data", "fired": False, "reasons": [], "share": {}}
        pct = share(median(a), median(b))
        overlap = ranges_overlap(a, b)
        outside = not in_band(metric, pct)
        res[metric] = {"pct": pct, "first": outside and overlap}
    reasons = []
    for metric in ("peak", "wall"):
        if res[metric]["first"]:
            reasons.append(f"{metric}: share outside the tie band, ranges overlap")
    for metric, thresholds in thr.items():
        pct = res[metric]["pct"]
        for t in thresholds:
            if 0.8 * t <= pct <= 1.2 * t:
                reasons.append(f"{metric}: share {whole(pct)} within 20% of {t}")
    return {"status": "read", "fired": bool(reasons), "reasons": reasons,
            "share": {m: whole(res[m]["pct"]) for m in ("peak", "wall")}}


def triggers(runs, fframes_gate):
    """Read the table of rubric A30 once. Returns the rows read, and the extra runs per cell.

    `fframes_gate` is True only when B4 and B6 are met. Rows with the fframes gate are not
    read otherwise, and say so. Only replicates 1 to 3 are read.
    """
    rows = []
    for row in ROWS:
        for cell in row["cells"]:
            if row["gate"] == "fframes" and not fframes_gate:
                rows.append({"row": row["id"], "cell": cell, "status": "gated off", "fired": False,
                             "reasons": [], "share": {}})
                continue
            res = _compare_pair(runs, cell, row["num"], row["den"], row["thr"])
            rows.append({"row": row["id"], "cell": cell, "numerator": row["num"], "denominator": row["den"], **res})
    # F1 movas against each other arm: the first condition alone, and wall 67% for the lowest-wall arm.
    arms = sorted({r["arm"] for r in runs if r.get("cell") == "F1" and not r.get("void")} - {"movas"})
    walls = {}
    for x in arms:
        w = values(runs, x, "F1", "wall")
        if w is not None:
            walls[x] = median(w)
    low = min(walls, key=walls.get) if walls else None
    for x in arms:
        thr = {"wall": [67]} if x == low else {}
        res = _compare_pair(runs, "F1", "movas", x, thr)
        rows.append({"row": "F1 movas-each other arm", "cell": "F1", "numerator": "movas", "denominator": x,
                     **res})
    extra = {}
    for r in rows:
        if not r.get("fired"):
            continue
        cell = extra.setdefault(r["cell"], {"arms": set(), "pairs": []})
        cell["arms"].update([r["numerator"], r["denominator"]])
        cell["pairs"].append(f"{r['numerator']}-{r['denominator']}")
    extra_out = {c: {"arms": sorted(v["arms"]), "pairs": sorted(set(v["pairs"])), "runs_per_arm": 3}
                 for c, v in sorted(extra.items())}
    return {"rows": rows, "extra_runs": extra_out, "fframes_gate": bool(fframes_gate)}


# ---------------------------------------------------------------- j-split (A32)

def j_split(runs):
    """Per task and arm of block J: the counting runs, the split, the score and the cost.

    A run counts when score.json says pass and tool_only. A split is exactly one of replicates
    1 and 2 counting. A task scores 2 when both of the first two count, or when 2 of 3 count.
    The cost is the median and the range of the runs made, for peak (tokens) and wall (seconds).
    """
    out = {}
    j = [r for r in runs if r.get("block") == "J" and not r.get("void")]
    groups = {}
    for r in j:
        groups.setdefault((str(r.get("task")), r["arm"]), {})
        if r["replicate"] in groups[(str(r.get("task")), r["arm"])]:
            raise BadInput(f"two counted J runs of {r['arm']} {r.get('task')} replicate {r['replicate']}")
        groups[(str(r.get("task")), r["arm"])][r["replicate"]] = r
    for (task, arm), by_rep in sorted(groups.items()):
        reps = sorted(by_rep)
        made = [by_rep[k] for k in reps]
        flags = {k: bool(by_rep[k]["score"].get("pass") is True and by_rep[k]["score"].get("tool_only") is True)
                 for k in reps}
        split = (1 in flags and 2 in flags and flags[1] != flags[2])
        total = sum(flags.values())
        two_of_three = (len(made) == 3 and total >= 2)
        both_first = flags.get(1) is True and flags.get(2) is True
        score2 = both_first or two_of_three
        cost = {}
        for metric in ("peak", "wall"):
            vals = [float(r["metrics"][metric]) for r in made if metric in r["metrics"]]
            if vals:
                cost[metric] = {"median": median(vals), "min": min(vals), "max": max(vals), "count": len(vals)}
        out.setdefault(task, {})[arm] = {
            "replicates": reps, "counting": {str(k): flags[k] for k in reps}, "split": bool(split),
            "needs_third": bool(split and len(made) < 3), "score": 2 if score2 else "not 2",
            "runs_made": len(made), "cost": cost,
        }
    return out


# ---------------------------------------------------------------- command line

def write_json(path, obj):
    """Write `obj` with sorted keys and 2-space indent, after the forbidden-word check."""
    text = clean_text(json.dumps(obj, sort_keys=True, indent=2) + "\n")
    Path(path).write_text(text, encoding="utf-8")


def _run(argv):
    parser = argparse.ArgumentParser(description="S21 report inputs (rubric 2.1, A11, A30, A32).")
    parser.add_argument("--self-test", action="store_true", help="run the self-test and exit")
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("verify-artifacts", help="check artifacts.json of each record by size and SHA-256")
    p.add_argument("--records", required=True)
    p.add_argument("--out", required=True)
    for name in ("counts", "j-split"):
        p = sub.add_parser(name)
        p.add_argument("--runs", required=True)
        p.add_argument("--out", required=True)
    p = sub.add_parser("triggers", help="list the pairs that get 3 more runs (A30)")
    p.add_argument("--runs", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--fframes-b4-b6", choices=["met", "not-met"], default="not-met")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.command is None:
        parser.print_help(sys.stderr)
        return EXIT_BAD_INPUT
    if args.command == "verify-artifacts":
        write_json(args.out, verify_artifacts(args.records))
    elif args.command == "counts":
        write_json(args.out, counts(load_runs(args.runs)))
    elif args.command == "j-split":
        write_json(args.out, j_split(load_runs(args.runs)))
    elif args.command == "triggers":
        write_json(args.out, triggers(load_runs(args.runs), args.fframes_b4_b6 == "met"))
    return EXIT_OK


def main(argv=None):
    try:
        return _run(sys.argv[1:] if argv is None else argv)
    except BadInput as exc:
        print(f"report: bad input: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except Exception as exc:  # noqa: BLE001
        print(f"report: internal error: {exc!r}", file=sys.stderr)
        return EXIT_INTERNAL


# ---------------------------------------------------------------- self-test

def _make_run(root, run_id, arm, cell, rep, peak, wall, correct=True, void=None, block=None, task=None,
              report=None, score_extra=None):
    d = Path(root) / run_id
    d.mkdir(parents=True, exist_ok=True)
    run = {"arm": arm, "cell": cell, "replicate": rep, "void": void, "block": block or ("J" if task else "C")}
    if task:
        run["task"] = task
    metrics = {"peak": peak, "wall": wall, "report_status": report, "faults_none": False,
               "report_malformed": False, "no_report": report is None, "misread_verdict_strict": False,
               "misread_verdict_wide": False}
    (d / "run.json").write_text(json.dumps(run), encoding="utf-8")
    (d / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    score = {"correct": correct}
    score.update(score_extra or {})
    (d / "score.json").write_text(json.dumps(score), encoding="utf-8")


def self_test():
    """Known answers for each rule: one passing case and one failing case per check."""
    base = Path(__file__).resolve().parent / "testdata" / "S21"
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    failures = []

    def check(name, ok, detail):
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")
        if not ok:
            failures.append(name)

    try:
        # 2.1 statistics: median, share and tie band (band ends are inside the band).
        med = (median([3, 1, 2]), median([1, 2, 3, 4]))
        band = (in_band("peak", 80.0), in_band("peak", 79.9), in_band("peak", 125.0), in_band("peak", 125.1))
        check("2.1 median and tie band", med == (2.0, 2.5) and band == (True, False, True, False),
              f"medians {med}, band {band}")

        # 2.1 n=3: called when outside the band and the ranges do not overlap.
        c_ok = call_difference("peak", [100, 102, 104], [200, 205, 210])
        c_bad = call_difference("peak", [100, 150, 210], [200, 205, 209])
        check("2.1 n=3 call", c_ok["called"] is True and c_bad["called"] is False,
              f"disjoint, share {c_ok['share']}, called {c_ok['called']}; overlapping, share {c_bad['share']}, "
              f"called {c_bad['called']}")

        # 2.1 tie band: a share inside the band is a tie even with disjoint ranges.
        t_ok = call_difference("peak", [100, 101, 102], [110, 111, 112])
        t_bad = call_difference("peak", [100, 101, 102], [200, 201, 202])
        check("2.1 tie band keeps a tie", t_ok["called"] is False and t_bad["called"] is True,
              f"share {t_ok['share']} called {t_ok['called']}, share {t_bad['share']} called {t_bad['called']}")

        # 2.1 n=6: at least 5 of 6 runs of each arm past the other's median.
        six_ok = call_difference("peak", [100, 101, 102, 103, 104, 105], [200, 201, 202, 203, 204, 205])["called"]
        six_bad = call_difference("peak", [100, 101, 102, 103, 300, 301], [200, 201, 202, 203, 204, 205])["called"]
        check("2.1 n=6 rule", six_ok is True and six_bad is False,
              f"clean split called {six_ok}, two crossing runs called {six_bad}")

        # Forbidden words in output (the self-test fails if they appear).
        clean_ok = clean_text("share 80, wall 60") == "share 80, wall 60"
        try:
            clean_text("movas is 3x faster")
            forbidden_hit = False
        except BadInput:
            forbidden_hit = True
        try:
            clean_text("two fold")
            fold_hit = False
        except BadInput:
            fold_hit = True
        check("output words", clean_ok and forbidden_hit and fold_hit,
              f"clean passes {clean_ok}, 'x' form refused {forbidden_hit}, 'fold' refused {fold_hit}")

        # verify-artifacts (A21): a right file passes, a wrong size and a wrong hash are void.
        rec = base / "records"
        good = base / "files" / "good.bin"
        bad_size = base / "files" / "size.bin"
        bad_hash = base / "files" / "hash.bin"
        for p in (good, bad_size, bad_hash):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"render bytes\n")
        bad_size.write_bytes(b"render bytes and more\n")
        bad_hash.write_bytes(b"other bytes!\n")
        h = record.sha256(good)
        for name, files in (("ok", [{"path": str(good), "size": 13, "sha256": h}]),
                            ("size", [{"path": str(bad_size), "size": 13, "sha256": h}]),
                            ("hash", [{"path": str(bad_hash), "size": 13, "sha256": h}])):
            d = rec / name
            d.mkdir(parents=True, exist_ok=True)
            (d / "artifacts.json").write_text(json.dumps({"files": files}), encoding="utf-8")
        result = verify_artifacts(rec)
        check("A21 artifacts by size and hash",
              result["ok"]["void"] is False and result["size"]["void"] is True and result["hash"]["void"] is True
              and result["size"]["problems"][0]["problem"] == "size"
              and result["hash"]["problems"][0]["problem"] == "sha256",
              f"ok {result['ok']['void']}, size void {result['size']['void']}, hash void {result['hash']['void']}")

        # counts (A11): strict needs faults none; wide needs only DONE on a wrong run.
        runs_root = base / "runs"
        _make_run(runs_root, "c1", "movas", "N1", 1, 10, 20, correct=False, report="DONE")
        _make_run(runs_root, "c2", "movas", "N1", 2, 10, 20, correct=False, report="NOT DONE")
        _make_run(runs_root, "c3", "remotion", "N1", 1, 10, 20, correct=False, report="DONE")
        _make_run(runs_root, "c4", "remotion", "N1", 2, 10, 20, correct=True, report="DONE")
        _make_run(runs_root, "c5", "remotion", "N1", 3, 10, 20, correct=False, void="usage_limit", report="DONE")
        loaded = load_runs(runs_root)
        for r in loaded:
            if r["run_id"] == "c1":
                r["metrics"]["faults_none"] = True
        cnt = counts(loaded)
        movas_c = cnt["arms"]["movas"]
        rem_c = cnt["arms"]["remotion"]
        check("A11 false done strict and wide",
              movas_c["false_done_strict"] == 1 and movas_c["false_done_wide"] == 1
              and rem_c["false_done_wide"] == 1 and rem_c["false_done_strict"] == 0
              and rem_c["runs"] == 2 and cnt["voids"][0]["reason"] == "usage_limit",
              f"movas {movas_c['false_done_strict']}/{movas_c['false_done_wide']}, "
              f"remotion {rem_c['false_done_strict']}/{rem_c['false_done_wide']}, voids {len(cnt['voids'])}")

        # triggers (A30): a pair far outside the band with overlapping ranges fires; a tie does not.
        tr_root = base / "trig"
        for i, rep in enumerate((1, 2, 3)):
            _make_run(tr_root, f"tm{rep}", "movas", "A", rep, 80 + i, 80 + i)
            _make_run(tr_root, f"tr{rep}", "remotion", "A", rep, 100 + i, 100 + i)
            _make_run(tr_root, f"tf{rep}", "fframes", "A", rep, 100 + i, 100 + i)
        for rep in (1, 2, 3):
            _make_run(tr_root, f"fx{rep}", "fframes", "N1", rep, 110, 110)
            _make_run(tr_root, f"mx{rep}", "movas", "N1", rep, 100, 100)
        # movas-remotion in block A: share 80 is inside the band and outside 100 to 150 (80% to 120% of 125), a tie.
        # The fframes rows of block A are gated off in the first read.
        tr = triggers(load_runs(tr_root), False)
        a_row = [r for r in tr["rows"] if r["row"] == "A movas-remotion"][0]
        gated = [r for r in tr["rows"] if r["row"] == "A movas-fframes"][0]
        tr_bad = triggers(load_runs(tr_root), True)
        n1_frame = [r for r in tr_bad["rows"] if r["row"] == "N1-N8 movas-fframes" and r["cell"] == "N1"][0]
        check("A30 tie does not fire, gate holds fframes",
              a_row["fired"] is False and gated["status"] == "gated off" and n1_frame["fired"] is True,
              f"A tie fired {a_row['fired']}, gated {gated['status']}, N1 fframes fired {n1_frame['fired']}")

        # j-split (A32): both counted gives 2; one of two gives a split and a needed third run.
        jr = base / "jruns"
        _make_run(jr, "j1", "movas", "J1", 1, 10, 20, block="J", task="J1",
                  score_extra={"pass": True, "tool_only": True})
        _make_run(jr, "j2", "movas", "J1", 2, 11, 21, block="J", task="J1",
                  score_extra={"pass": True, "tool_only": True})
        _make_run(jr, "k1", "givemotion", "J1", 1, 10, 20, block="J", task="J1",
                  score_extra={"pass": True, "tool_only": True})
        _make_run(jr, "k2", "givemotion", "J1", 2, 10, 20, block="J", task="J1",
                  score_extra={"pass": False, "tool_only": False})
        js = j_split(load_runs(jr))
        mv, gm = js["J1"]["movas"], js["J1"]["givemotion"]
        check("A32 score 2 and split",
              mv["score"] == 2 and mv["split"] is False and gm["split"] is True and gm["needs_third"] is True
              and gm["score"] == "not 2",
              f"movas score {mv['score']}, givemotion split {gm['split']} needs third {gm['needs_third']}")

        # Refusals: a bad input path exits 2, not 3.
        bad = main(["counts", "--runs", str(base / "missing"), "--out", str(base / "x.json")])
        check("exit codes", bad == EXIT_BAD_INPUT, f"missing runs folder exit {bad}")
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL internal: {exc!r}")
        failures.append("internal")
    if failures:
        print(f"self-test: {len(failures)} check(s) failed: {', '.join(failures)}")
        return EXIT_INTERNAL
    print("self-test: all checks ok")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
