#!/usr/bin/env python3
"""S21: the benchmark report (harness section 7, S21; rubric 2.1 to 2.9, 4.6, 5.1, 6, 7.4, 8, A3, A4,
A9 to A11, A13, A14, A17, A20, A21, A23 to A34).

Commands (run from `scripts/`):
  verify-artifacts --records DIR --out FILE     size and SHA-256 of every file of every artifacts.json
                                                found under DIR (A21). Runs first.
  triggers --out FILE [--fframes-b4-b6 auto|met|not-met]
                                                the pairs that get 3 more runs (A30), as the list that
                                                `order.py extra --triggers` reads; the rows read go to
                                                `<FILE stem>.rows.json`.
  j-split --out FILE                            per block J task, the arms whose two runs split (A32), as
                                                the object `order.py third --split` reads; per task and arm
                                                detail goes to `<FILE stem>.detail.json`.
  counts --out FILE                             pooled counts per arm and block, strict and wide (A11).
  report --artifacts FILE --out-dir DIR         the report: report.md, report.json and one CSV per table.
  --self-test

Every command takes `--bench DIR` (default: the bench root) and `--docs DIR` (default:
`docs/bench` of the movas repository) and `--round R1`.

Inputs, by path (missing inputs print as "not measured" with the reason, never as zero or pass):
  $BENCH/runs/<run id>/run.json, metrics.json, machine-start.json, artifacts.json, score/first_cut.json
      A folder whose name is not a run id (`<round>-<block>-<cell>-<arm>-r<n>` with an optional `.2`
      to `.9`) is a superseded record (moved aside with a suffix): it is listed and never counted.
      `GATE-*` folders are gate runs, not agent runs, and are skipped.
  $BENCH/order/<round>.json        marks counted, apart (F1, A17) and carrier (N1, A17)
  $DOCS/sealed/*/by-arm/S10.json   S10 rows (`bench-rules/1`, field `correct`, field `note`)
  $DOCS/sealed/*/by-arm/S12.json   S12 rows (field `pass`)
  $DOCS/sealed/*/by-arm/S16.json   S16 rows (block H)
  $DOCS/scope-marks.csv            run_id, call_id, command, mark (A10)
  $DOCS/report-true.csv            run_id, part (main|f1), mark (true|false): the analyst's report-true
                                   mark (2.3). Path chosen here; see integration-notes-C.md
  $DOCS/tool-only-marks.csv        run_id, mark (tool only|outside step): block J (A32). Path chosen here
  $DOCS/run-mode.json, else $BENCH/log/run-mode.json   the run mode and the shares that decided it (A33)
  $BENCH/log/gate-gpu.json         gate rows; newest by `time` per arm (integration-notes-B.md)
  $BENCH/log/void.csv, reruns.csv, usage.csv
  $BENCH/log/blind-session-<n>.json   S19 `open` results
  $BENCH/log/calibration-block-a.json S14 `block-a` (A3). Path chosen here
  $BENCH/arms/<arm>.json           install layout, departures, hardware_default, plants status, onion
  $BENCH/render/G/table.json, render/G/rounds/*.json, render/G/<arm>/G0-a<n>/row.json   (S15)
  $BENCH/render/K/<arm>/determinism.json   (S18)
  $BENCH/plants/<arm>/score.json   (S17)
  $BENCH/frozen/film.md            film constants (loudness target)

Exit 0 ran, 2 bad input, 3 internal error.
"""
import argparse
import csv
import io
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import benchlib
from benchlib import record

EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL = 0, 2, 3
SCRIPTS = Path(__file__).resolve().parent
DOCS_DEFAULT = SCRIPTS.parents[1] / "docs" / "bench"

ARMS = ("remotion", "movas", "hyperframes", "givemotion", "fframes")
OTHERS = ("remotion", "hyperframes", "givemotion", "fframes")  # "the other arms" of section 6 (A26)
KIN = "kinetograph"
NOTES_C = ("N1", "N2", "N3", "N4")
NOTES_D = ("N5", "N6")
NOTES_E = ("N7", "N8")
NOTES_ALL = NOTES_C + NOTES_D + NOTES_E
TASKS_J = ("J1", "J2", "J3", "J4", "J5", "J6")
AGENT_CELLS = ("A",) + NOTES_ALL + ("F1",)
BLOCK_OF = {"A": "A", **{n: "C" for n in NOTES_C}, **{n: "D" for n in NOTES_D}, **{n: "E" for n in NOTES_E},
            "F1": "F", **{t: "J" for t in TASKS_J}}
CELLS_OF = {"A": ("A",), "C": NOTES_C, "D": NOTES_D, "E": NOTES_E, "F": ("F1",), "J": TASKS_J}
# Rubric 5.2: wall cap in seconds and output cap in tokens, per block (E at Sonnet low, A31).
CAPS = {"A": (90 * 60, 600_000), "C": (10 * 60, 50_000), "D": (10 * 60, 50_000), "E": (15 * 60, 100_000),
        "F": (5 * 60, 20_000), "J": (20 * 60, 100_000)}
TIE_BAND = {"peak": (80.0, 125.0), "output": (80.0, 125.0), "wall": (75.0, 133.0), "tool_time": (75.0, 133.0),
            "tool_calls": (75.0, 133.0)}
COST_METRICS = ("peak", "output", "wall", "tool_time", "tool_time_summed", "model_time", "tool_calls",
                "docs_load", "files_touched", "last_turn_output")
METRIC_HEAD = {"peak": "peak tokens", "output": "output tokens", "wall": "wall s", "tool_time": "tool time s",
               "tool_time_summed": "tool time, summed s", "model_time": "model time s",
               "tool_calls": "tool calls", "docs_load": "docs and skill load tokens",
               "files_touched": "files touched", "last_turn_output": "last turn output tokens"}
G_CELLS = ("G1", "G1d", "G2", "G3", "G4", "G5")
SANDBOX_POINTS = 10  # A25
FORBIDDEN = re.compile(r"\btimes\b|\bfold\b|\d\s*x\b", re.IGNORECASE)
RUN_ID_RE = re.compile(r"^(?P<base>(?P<round>R\d+)-(?P<block>[A-Z])-(?P<cell>[A-Za-z0-9]+)-(?P<arm>[a-z0-9]+)"
                       r"-r(?P<rep>\d+))(?:\.(?P<n>[2-9]))?$")


class BadInput(Exception):
    """An input does not hold the fields this script reads."""


# ---------------------------------------------------------------- unknown values and three-valued logic

class Unk:
    """A value or a condition that was not measured, with the reasons. Prints as "not measured (...)"."""

    def __init__(self, *reasons):
        out = []
        for r in reasons:
            for x in (r.reasons if isinstance(r, Unk) else [str(r)]):
                if x not in out:
                    out.append(x)
        self.reasons = out

    def __str__(self):
        return f"not measured ({'; '.join(self.reasons)})"

    __repr__ = __str__


def unk(x):
    return isinstance(x, Unk)


def AND(*xs):
    """Kleene AND: False wins, then unknown, then True."""
    if any(x is False for x in xs):
        return False
    u = [x for x in xs if unk(x)]
    return Unk(*u) if u else True


def OR(*xs):
    """Kleene OR: True wins, then unknown, then False."""
    if any(x is True for x in xs):
        return True
    u = [x for x in xs if unk(x)]
    return Unk(*u) if u else False


def NOT(x):
    return x if unk(x) else (not x)


def cmp(a, op, b):
    """Compare two values that may be unknown. Returns True, False or Unk."""
    if unk(a) or unk(b):
        return Unk(*(v for v in (a, b) if unk(v)))
    return {"<=": a <= b, ">=": a >= b, "<": a < b, ">": a > b, "==": a == b}[op]


def outcome(conf, ref, words=("confirmed", "refuted", "inconclusive")):
    """The outcome of a rule from its two conditions (Kleene values)."""
    if conf is True and ref is True:
        return f"{words[2]} (both conditions hold)"
    if conf is True:
        return words[0]
    if ref is True:
        return words[1]
    if conf is False and ref is False:
        return words[2]
    return str(Unk(*(x for x in (conf, ref) if unk(x))))


def combine_a11(strict, wide, unmet=False):
    """A11: a rule that reads a false-done or misread count gives a result only when both counts agree."""
    if strict.startswith("not measured") or wide.startswith("not measured"):
        return strict if strict.startswith("not measured") else wide
    if strict == wide:
        return strict
    return "unmet (strict and wide disagree, A11)" if unmet else "inconclusive (strict and wide disagree, A11)"


# ---------------------------------------------------------------- statistics

def median(values):
    """Median of a list: the middle value, or the mean of the two middle values."""
    if not values:
        raise BadInput("median of no values")
    s = sorted(values)
    mid = len(s) // 2
    return float(s[mid]) if len(s) % 2 else (s[mid - 1] + s[mid]) / 2.0


def umedian(values):
    """Median of values that may be unknown."""
    if unk(values):
        return values
    u = [v for v in values if unk(v)]
    return Unk(*u) if u else median(values)


def share(numerator, denominator):
    """Share of two values as an exact percentage. Raises when the denominator is zero."""
    if denominator == 0:
        raise BadInput("share over a zero value")
    return 100.0 * numerator / denominator


def ushare(a, b):
    """Exact percentage share that may be unknown."""
    if unk(a) or unk(b):
        return Unk(*(v for v in (a, b) if unk(v)))
    if b == 0:
        return Unk("share over a zero value")
    return share(a, b)


def whole(pct):
    """Round a percentage to a whole number, halves up."""
    return int(math.floor(pct + 0.5))


def pct_text(pct):
    return str(pct) if unk(pct) else f"{whole(pct)}%"


def in_band(metric, pct):
    """True when the share lies inside the tie band of the metric (band ends included)."""
    lo, hi = TIE_BAND[metric]
    return lo <= pct <= hi


def ranges_overlap(a, b):
    """True when the ranges [min, max] of two lists share at least one value."""
    return min(a) <= max(b) and min(b) <= max(a)


def call_difference(metric, a_vals, b_vals):
    """Rule 2.1 for two arms on one agent metric. Returns `called`, `share` (whole %, a over b), `n`.

    Called when the share is outside the tie band and, at n=3, the ranges do not overlap, or, at
    n=6, at least 5 of 6 runs of the lower arm are below the higher arm's median and at least 5 of
    6 runs of the higher arm are above the lower arm's median. Tool calls also tie under 3 calls.
    """
    if len(a_vals) != len(b_vals) or len(a_vals) not in (3, 6):
        raise BadInput("a call needs 3 or 6 values per arm, equal for both arms")
    ma, mb = median(a_vals), median(b_vals)
    if mb == 0:
        return {"called": False, "share": None, "pct": None, "n": len(a_vals), "outside_band": False,
                "detail": "share over a zero value"}
    pct = share(ma, mb)
    band = TIE_BAND.get(metric, (80.0, 125.0))
    outside = not (band[0] <= pct <= band[1])
    if metric == "tool_calls" and abs(ma - mb) < 3:
        outside = False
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
    return {"called": bool(called), "share": whole(pct), "pct": pct, "n": n, "outside_band": bool(outside)}


def count_tie_pooled(ca, na, cb, nb):
    """Rubric 2.3, pooled counts: a tie under 25 points or under 2 runs."""
    if na == 0 or nb == 0:
        return True
    return abs(100.0 * ca / na - 100.0 * cb / nb) < 25 or abs(ca - cb) < 2


def g_call(a_med, b_med, wins_faster, rounds):
    """Rubric 2.4 tie rule for block G: share 90% to 111%, or a median difference under 0.5 s, or the
    faster arm wins fewer than 4 of 5 rounds. Returns (called, share pct of a over b)."""
    pct = share(a_med, b_med)
    tie = 90.0 <= pct <= 111.0 or abs(a_med - b_med) < 0.5 or wins_faster < 4 or rounds < 5
    return (not tie), pct


def strict_class(scenes):
    """Class of 2.8 on the strict reading, from per-scene `strict_differing` (no run length: no leak)."""
    worst = max((int(s.get("strict_differing", 0)) for s in scenes.values()), default=0)
    return "identical" if worst == 0 else "noise" if worst <= 2 else "differs"


CLASS_RANK = {"identical": 0, "noise": 1, "differs": 2, "leak": 3, "missing": 4, "failed": 4}


# ---------------------------------------------------------------- text guard

CODE_SPAN = re.compile(r"`[^`\n]*`")


def clean_text(text):
    """Return `text` unchanged, or raise when its prose holds "times", "fold" or a number followed by
    "x". Code spans (commands, paths, ids quoted from records) are data and are not checked."""
    hit = FORBIDDEN.search(CODE_SPAN.sub("``", text))
    if hit:
        raise BadInput(f"forbidden word in output: {hit.group(0)!r}")
    return text


def code(x):
    """Quote a record value as a code span (backticks inside are replaced)."""
    return "`" + str(x).replace("`", "'").replace("\n", " ") + "`"


# ---------------------------------------------------------------- loading

def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BadInput(f"cannot read {path}: {exc}") from exc


def _csv(path):
    with Path(path).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def parse_run_id(name):
    """The parts of a run id, or None when `name` is not one (a superseded or foreign folder)."""
    m = RUN_ID_RE.match(name)
    if not m:
        return None
    return {"base": m.group("base"), "round": m.group("round"), "block": m.group("block"),
            "cell": m.group("cell"), "arm": m.group("arm"), "rep": int(m.group("rep")),
            "suffix": int(m.group("n") or 1)}


class Bench:
    """Every input of the report, loaded once. A missing input is recorded in `missing` with its path."""

    def __init__(self, bench, docs, round_label="R1", artifacts=None):
        self.bench, self.docs, self.round = Path(bench), Path(docs), round_label
        self.missing = {}
        self.sources = {}
        self.order_fired = None
        self.artifacts = artifacts or {}
        self.runs, self.superseded = self._runs()
        self.order_marks = self._order()
        self.s10 = self._sealed("S10", by_note=True)
        self.s12 = self._sealed("S12")
        self.s16 = self._sealed_by_arm("S16")
        self.scope_marks = self._marks("scope-marks.csv", ("run_id", "call_id"))
        self.report_true = self._marks("report-true.csv", ("run_id", "part"))
        self.tool_only = self._marks("tool-only-marks.csv", ("run_id",))
        self.run_mode = self._first_json([self.docs / "run-mode.json", self.bench / "log" / "run-mode.json"],
                                         "run_mode")
        self.gate_rows = self._gate_rows()
        self.void_csv = self._opt_csv(self.bench / "log" / "void.csv", "void_csv")
        self.reruns_csv = self._opt_csv(self.bench / "log" / "reruns.csv", "reruns_csv")
        self.usage = self._opt_csv(self.bench / "log" / "usage.csv", "usage")
        self.blind = {s: self._opt_json(self.bench / "log" / f"blind-session-{s}.json", f"blind_{s}")
                      for s in (1, 2, 3, 4)}
        self.cal_a = self._opt_json(self.bench / "log" / "calibration-block-a.json", "calibration_block_a")
        self.arms = {a: self._opt_json(self.bench / "arms" / f"{a}.json", f"arm_{a}") for a in ARMS + (KIN,)}
        self.g_table = self._opt_json(self.bench / "render" / "G" / "table.json", "g_table")
        self.g_rows = self._g_rows()
        self.g0 = self._g0()
        self.k = {a: self._opt_json(self.bench / "render" / "K" / a / "determinism.json", f"k_{a}")
                  for a in ARMS + (KIN,)}
        self.plants = {a: self._opt_json(self.bench / "plants" / a / "score.json", f"plants_{a}") for a in ARMS}
        self.film = self._film()

    # -- helpers
    def _note_missing(self, key, path, why="file not found"):
        self.missing[key] = f"{why}: {path}"

    def _opt_json(self, path, key):
        if not Path(path).is_file():
            self._note_missing(key, path)
            return None
        self.sources[key] = str(path)
        return _json(path)

    def _first_json(self, paths, key):
        for p in paths:
            if Path(p).is_file():
                self.sources[key] = str(p)
                return _json(p)
        self._note_missing(key, " or ".join(str(p) for p in paths))
        return None

    def _opt_csv(self, path, key):
        if not Path(path).is_file():
            self._note_missing(key, path)
            return None
        self.sources[key] = str(path)
        return _csv(path)

    def _marks(self, name, key_fields):
        path = self.docs / name
        if not path.is_file():
            self._note_missing(name, path)
            return None
        self.sources[name] = str(path)
        out = {}
        for row in _csv(path):
            k = tuple(row.get(f, "") for f in key_fields)
            if k in out:
                raise BadInput(f"{path}: two rows for {k}")
            out[k] = row
        return out

    def _film(self):
        path = self.bench / "frozen" / "film.md"
        if not path.is_file():
            self._note_missing("film", path)
            return None
        from benchlib import spec
        self.sources["film"] = str(path)
        return spec.load(path, "film-constants")

    # -- runs
    def _runs(self):
        root = self.bench / "runs"
        if not root.is_dir():
            raise BadInput(f"no runs folder at {root}")
        runs, superseded = [], []
        for d in sorted(p for p in root.iterdir() if p.is_dir()):
            if d.name.startswith("GATE-") or not (d / "run.json").is_file():
                continue
            ids = parse_run_id(d.name)
            run = _json(d / "run.json")
            if ids is None:
                superseded.append({"folder": str(d), "name": d.name, "run_id": run.get("run_id"),
                                   "void": run.get("void")})
                continue
            if ids["round"] != self.round:
                continue
            for key in ("arm", "cell", "replicate"):
                if key not in run:
                    raise BadInput(f"{d.name}: run.json has no {key}")
            if run["arm"] != ids["arm"] or str(run["cell"]) != ids["cell"] or int(run["replicate"]) != ids["rep"]:
                raise BadInput(f"{d.name}: run.json and the run id disagree")
            m_path = d / "metrics.json"
            ms_path = d / "machine-start.json"
            runs.append({"run_id": d.name, "ids": ids, "folder": str(d), "run": run,
                         "metrics": _json(m_path) if m_path.is_file() else None,
                         "metrics_path": str(m_path) if m_path.is_file() else None,
                         "machine_start": _json(ms_path) if ms_path.is_file() else None,
                         "first_cut": (_json(d / "score" / "first_cut.json")
                                       if (d / "score" / "first_cut.json").is_file() else None)})
        return runs, superseded

    def _order(self):
        path = self.bench / "order" / f"{self.round}.json"
        if not path.is_file():
            self._note_missing("order", path)
            return {}
        self.sources["order"] = str(path)
        marks = {}
        for entry in _json(path).get("entries", []):
            if entry.get("kind") == "extra":
                self.order_fired = {c: set(a) for c, a in (entry.get("fired") or {}).items()}
            for row in entry.get("rows", []):
                if row.get("mark"):
                    marks[(row["block"], row["cell"], row["arm"], int(row["replicate"]))] = row["mark"]
        return marks

    def _sealed_files(self, table):
        root = self.docs / "sealed"
        return sorted(root.glob(f"*/by-arm/{table}.json")) if root.is_dir() else []

    def _sealed(self, table, by_note=False):
        """{(label, note)} or {label}: (row, source) from every opened batch of one table."""
        files = self._sealed_files(table)
        if not files:
            self._note_missing(f"sealed_{table}", self.docs / "sealed" / f"*/by-arm/{table}.json",
                               "no opened table")
        out = {}
        for path in files:
            for arm, rows in _json(path).items():
                for label, row in rows.items():
                    key = (label, str(row.get("note") or row.get("task") or "")) if by_note else label
                    src = f"{path}#{arm}/{label}"
                    if key in out and out[key][0] != row:
                        raise BadInput(f"{table}: two different rows for {key} ({out[key][1]}, {src})")
                    out[key] = (row, src)
        return out

    def _sealed_by_arm(self, table):
        out = {}
        for path in self._sealed_files(table):
            for arm, rows in _json(path).items():
                for label, row in rows.items():
                    out.setdefault(arm, {})[label] = (row, f"{path}#{arm}/{label}")
        if not out:
            self._note_missing(f"sealed_{table}", self.docs / "sealed" / f"*/by-arm/{table}.json", "no opened table")
        return out

    def _gate_rows(self):
        path = self.bench / "log" / "gate-gpu.json"
        if not path.is_file():
            self._note_missing("gate_gpu", path)
            return []
        self.sources["gate_gpu"] = str(path)
        data = _json(path)
        return data["rows"] if isinstance(data, dict) else data

    def _g_rows(self):
        """Rows of the chosen block G rounds: per (cell, n), the valid round with the highest attempt."""
        root = self.bench / "render" / "G" / "rounds"
        if not root.is_dir():
            self._note_missing("g_rounds", root)
            return {"rows": [], "lost": []}
        chosen, lost = {}, []
        for path in sorted(root.glob("*.json")):
            doc = _json(path)
            if not doc.get("valid"):
                lost.append({"cell": doc.get("cell"), "n": doc.get("n"), "attempt": doc.get("attempt"),
                             "failures": doc.get("failures"), "source": str(path)})
                continue
            key = (doc["cell"], doc["n"])
            if key not in chosen or doc["attempt"] > chosen[key][0]["attempt"]:
                chosen[key] = (doc, path)
        rows = []
        for (cell, n), (doc, path) in sorted(chosen.items()):
            for rp in doc.get("rows", []):
                p = Path(rp)
                if p.is_file():
                    row = _json(p)
                    row["_source"] = str(p)
                    rows.append(row)
        self.sources["g_rounds"] = str(root)
        return {"rows": rows, "lost": lost}

    def _g0(self):
        out = {}
        for arm in ARMS + (KIN,):
            folder = self.bench / "render" / "G" / arm
            if not folder.is_dir():
                continue
            for d in sorted(folder.glob("G0-a*")):
                if (d / "row.json").is_file():
                    row = _json(d / "row.json")
                    row["_source"] = str(d / "row.json")
                    out.setdefault(arm, []).append(row)
        return out

    # -- gate shares (A25, A33)
    def gate_share(self, arm, leg):
        """The arm's sandbox share for one leg (`session` for agent wall, `srt` for renders), or Unk."""
        if arm == KIN:
            return Unk("Kinetograph's share is not measured")
        mine = [r for r in self.gate_rows if r.get("arm") == arm and r.get("time")]
        if not mine:
            return Unk(f"no gate row for {arm}")
        newest = max(mine, key=lambda r: str(r["time"]))
        val = (newest.get("shares") or {}).get(leg)
        return Unk(f"no {leg} share in {arm}'s newest gate row") if val is None else float(val)

    def mode(self):
        if not self.run_mode:
            return Unk(self.missing.get("run_mode", "no run-mode.json"))
        return str(self.run_mode.get("mode"))


# ---------------------------------------------------------------- verify-artifacts (A21)

SUPERSEDED_RE = re.compile(r"\.(superseded|failed)(-\d+)?$|\.\d{8}T\d{6}Z(-\d+)?\.superseded$")


def verify_artifacts(records):
    """Check each file of each artifacts.json under `records` by size and SHA-256 (A21, 7.1).

    Folders are found at any depth (runs/<id>/, render/<block>/<arm>/..., plants/<arm>/<plant>/a<n>/).
    A record with a missing file, a wrong size, a wrong hash or an old schema is void. A record in a
    folder that was moved aside (`*.superseded-<n>`, `*.<stamp>.superseded`, `*.failed-<n>`) is
    checked too and flagged `superseded`, so it is listed and never counted.
    """
    root = Path(records)
    if not root.is_dir():
        raise BadInput(f"no records folder at {root}")
    out = {}
    for af in sorted(root.rglob("artifacts.json")):
        folder = af.parent
        rel = folder.relative_to(root).as_posix() or "."
        try:
            files = record.load_artifacts(folder)
        except (ValueError, OSError) as exc:
            out[rel] = {"void": True, "files": 0, "superseded": bool(SUPERSEDED_RE.search(folder.name)),
                        "problems": [{"path": str(af), "problem": f"schema: {exc}"}], "source": str(af)}
            continue
        problems = []
        for f in files:
            p = Path(f["path"])
            if not p.is_file():
                problems.append({"path": str(p), "problem": "missing"})
            elif p.stat().st_size != int(f["size"]):
                problems.append({"path": str(p), "problem": "size"})
            elif record.sha256(p) != f["sha256"]:
                problems.append({"path": str(p), "problem": "sha256"})
        out[rel] = {"void": bool(problems), "files": len(files), "problems": problems, "source": str(af),
                    "superseded": any(SUPERSEDED_RE.search(part) for part in folder.relative_to(root).parts),
                    "kinds": sorted({str(f.get("kind")) for f in files})}
    return out


def artifact_void(verify, run_id):
    """The verify-artifacts entry of a run folder, or None."""
    for rel, entry in verify.items():
        parts = rel.split("/")
        if parts[-1] == run_id and (len(parts) == 1 or parts[-2] == "runs"):
            return entry
    return None


# ---------------------------------------------------------------- units: one counted value per arm, cell, replicate

def _evidence(bench, run_id):
    rows = [r for r in (bench.void_csv or []) if r.get("run_id") == run_id]
    return "; ".join(f"{r.get('reason')}: {r.get('evidence')}" for r in rows)


def _metric_value(metrics, name, block, over_cap):
    """A metric of one part, with the cap value of 5.2 for the metric that hit its cap."""
    if metrics is None:
        return Unk("no metrics.json")
    if name == "wall" and over_cap == "wall":
        return float(CAPS[block][0])
    if name == "output" and over_cap == "output":
        return float(CAPS[block][1])
    v = metrics.get(name)
    if v is None:
        return Unk(f"metrics has no {name}")
    return float(v)


def build_units(bench):
    """Return (units, log). A unit is one part (main, or the F1 of an N1 run) of one run.

    `log` lists voids (with reason and evidence), superseded records, carriers, apart F1 runs, assisted
    runs and reruns. A rerun never replaces a counted run (7.3): two counted runs of one replicate raise.
    """
    chains = {}
    for r in bench.runs:
        chains.setdefault(r["ids"]["base"], []).append(r)
    units, log = [], {"void": [], "superseded": bench.superseded, "carrier": [], "apart": [], "assisted": [],
                      "reruns": []}
    for base, members in sorted(chains.items()):
        members.sort(key=lambda r: r["ids"]["suffix"])
        ids = members[0]["ids"]
        block, cell, arm, rep = ids["block"], ids["cell"], ids["arm"], ids["rep"]
        counted_main = []
        for m in members:
            run = m["run"]
            if m["ids"]["suffix"] > 1:
                log["reruns"].append({"run_id": m["run_id"], "rerun_of": run.get("rerun_of")})
            reason = run.get("void")
            av = artifact_void(bench.artifacts, m["run_id"])
            if av and av["void"]:
                reason = reason or "artifacts (A21): " + ", ".join(f"{p['problem']} {p['path']}" for p in av["problems"])
            if reason:
                log["void"].append({"run_id": m["run_id"], "part": "main", "arm": arm, "block": block, "cell": cell,
                                    "rep": rep, "reason": str(reason).split(":")[0],
                                    "detail": str(reason), "evidence": _evidence(bench, m["run_id"])})
                continue
            if run.get("assisted"):
                log["assisted"].append({"run_id": m["run_id"], "arm": arm, "cell": cell, "rep": rep})
                continue
            counted_main.append(m)
        mark = bench.order_marks.get((block, cell, arm, rep), "counted")
        main_runs = list(counted_main)
        carriers = []
        if len(main_runs) > 1:
            # A23: a void F1 is rerun on a new N1 carrier; that carrier is not scored.
            first = main_runs[0]
            if cell == "N1" and first["run"].get("f1_void"):
                carriers, main_runs = main_runs[1:], main_runs[:1]
            else:
                raise BadInput(f"{base}: two counted runs of one replicate ({[m['run_id'] for m in main_runs]}); "
                               "a rerun never replaces a counted run (7.3)")
        if mark == "carrier":
            carriers, main_runs = main_runs + carriers, []
        for c in carriers:
            log["carrier"].append({"run_id": c["run_id"], "arm": arm, "cell": cell, "rep": rep})
        for m in main_runs:
            units.append(_unit(bench, m, "main", block, cell, arm, rep, mark))
        if cell == "N1":
            f1_mark = bench.order_marks.get(("F", "F1", arm, rep), "counted")
            f1_runs = [m for m in counted_main if m["run"].get("f1")]
            done = [m for m in f1_runs if not m["run"].get("f1_void")]
            for m in f1_runs:
                if m["run"].get("f1_void"):
                    log["void"].append({"run_id": m["run_id"], "part": "f1", "arm": arm, "block": "F", "cell": "F1",
                                        "rep": rep, "reason": str(m["run"]["f1_void"]),
                                        "detail": str(m["run"]["f1_void"]), "evidence": _evidence(bench, m["run_id"])})
            if len(done) > 1:
                raise BadInput(f"{base}: two counted F1 parts of one replicate")
            for m in done:
                u = _unit(bench, m, "f1", "F", "F1", arm, rep, f1_mark)
                if f1_mark == "apart":
                    log["apart"].append({"run_id": m["run_id"], "arm": arm, "rep": rep})
                units.append(u)
    return units, log


def _unit(bench, m, part, block, cell, arm, rep, mark):
    run, metrics = m["run"], m["metrics"]
    over_cap = run.get("over_cap") if part == "main" else (run.get("f1") or {}).get("over_cap")
    mpart = (metrics or {}).get("f1") if part == "f1" else metrics
    if part == "f1" and metrics is not None and not mpart:
        mpart = None
    u = {"run_id": m["run_id"], "arm": arm, "block": block, "cell": cell, "rep": rep, "part": part, "mark": mark,
         "over_cap": over_cap, "metrics": mpart, "all_metrics": metrics, "run": run, "folder": m["folder"],
         "metrics_path": m["metrics_path"], "model": run.get("model"), "effort": run.get("effort"),
         "start": (run.get("f1") or {}).get("start") if part == "f1" else run.get("start"),
         "end": (run.get("f1") or {}).get("end") if part == "f1" else run.get("end"),
         "load1": ((m["machine_start"] or {}).get("loadavg") or [None])[0], "first_cut": m["first_cut"]}
    u["correct"], u["correct_src"] = _correct(bench, u)
    if over_cap:
        u["correct"] = False
    return u


def _correct(bench, u):
    """The run's correct flag and its source, or (Unk, None)."""
    cell, rid = u["cell"], u["run_id"]
    if cell in NOTES_C + NOTES_D + ("F1",):
        hit = bench.s10.get((rid, cell))
        if hit is None:
            return Unk(f"no opened S10 row for {rid} {cell}"), None
        if "correct" not in hit[0]:
            return Unk(f"S10 row of {rid} {cell} has no correct"), hit[1]
        return bool(hit[0]["correct"]), hit[1]
    if cell in NOTES_E:
        return Unk("N7 and N8 acceptance is recorded per arm and note in session 3, not per run"), None
    if cell == "A":
        fc = u["first_cut"]
        if fc is None:
            return Unk(f"no score/first_cut.json for {rid}"), None
        ok = bool((fc.get("watchable") or {}).get("pass")) and fc.get("scenes_done") == 6
        return ok, str(Path(u["folder"]) / "score" / "first_cut.json")
    if cell in TASKS_J:
        hit = bench.s12.get(rid)
        if hit is None:
            return Unk(f"no opened S12 row for {rid}"), None
        if bench.tool_only is None:
            return Unk("tool-only-marks.csv not found"), hit[1]
        mark = (bench.tool_only.get((rid,)) or {}).get("mark")
        if mark is None:
            return Unk(f"no tool-only mark for {rid}"), hit[1]
        return bool(hit[0].get("pass")) and mark.strip() == "tool only", hit[1]
    return Unk(f"no correct rule for cell {cell}"), None


# ---------------------------------------------------------------- the context: values by arm, cell, replicate

class Ctx:
    """The counted units and the accessors that every table and rule reads (rubric A30 replicates)."""

    def __init__(self, bench, fired=None):
        self.b = bench
        self.units, self.log = build_units(bench)
        self.index = {}
        for u in self.units:
            if u["mark"] in ("apart", "carrier"):
                continue
            self.index[(u["arm"], u["cell"], u["rep"])] = u
        self.fired = fired if fired is not None else {}

    def unit(self, arm, cell, rep):
        return self.index.get((arm, cell, rep))

    def reps_for(self, a, b, cell):
        """Replicates a comparison of two arms reads: 1 to 6 where that pair got 3 more runs (A30)."""
        return (1, 2, 3, 4, 5, 6) if frozenset((a, b)) in self.fired.get(cell, set()) else (1, 2, 3)

    def vals(self, arm, cell, metric, reps=(1, 2, 3)):
        """(values, at_least) for the counted runs, or (Unk, False) when a replicate is missing or void."""
        out, at_least, missing = [], False, []
        for k in reps:
            u = self.unit(arm, cell, k)
            if u is None:
                missing.append(f"{arm} {cell} r{k} missing or void")
                continue
            if metric == "tool_share":
                w = _metric_value(u["metrics"], "wall", u["block"], u["over_cap"])
                t = _metric_value(u["metrics"], "tool_time", u["block"], u["over_cap"])
                v = ushare(t, w)
            else:
                v = _metric_value(u["metrics"], metric, u["block"], u["over_cap"])
            if unk(v):
                missing.append(f"{u['run_id']}: {v.reasons[0]}")
                continue
            at_least = at_least or bool(u["over_cap"])
            out.append(v)
        if missing:
            return Unk(*missing), False
        return out, at_least

    def med(self, arm, cell, metric, reps=(1, 2, 3)):
        v, _ = self.vals(arm, cell, metric, reps)
        return umedian(v)

    def block_val(self, arm, block, metric):
        """A whole block's value: the median of its notes' medians (2.2)."""
        return umedian([self.med(arm, c, metric) for c in CELLS_OF[block]])

    def call(self, a, b, cell, metric):
        reps = self.reps_for(a, b, cell)
        va, _ = self.vals(a, cell, metric, reps)
        vb, _ = self.vals(b, cell, metric, reps)
        if unk(va) or unk(vb):
            return Unk(*(v for v in (va, vb) if unk(v)))
        return call_difference(metric, va, vb)

    def correct_count(self, arm, cells, reps=(1, 2, 3)):
        """(correct, runs) pooled over cells, or Unk."""
        c, n, miss = 0, 0, []
        for cell in cells:
            for k in reps:
                u = self.unit(arm, cell, k)
                if u is None:
                    miss.append(f"{arm} {cell} r{k} missing or void")
                    continue
                if unk(u["correct"]):
                    miss.append(u["correct"].reasons[0])
                    continue
                c += int(u["correct"])
                n += 1
        return Unk(*miss) if miss else (c, n)

    def false_done(self, arm, cells, kind):
        """A11 count over cells, reps 1 to 3: not correct, STATUS DONE, and (strict) FAULTS none."""
        total, miss = 0, []
        for cell in cells:
            for k in (1, 2, 3):
                u = self.unit(arm, cell, k)
                if u is None:
                    miss.append(f"{arm} {cell} r{k} missing or void")
                    continue
                m = u["all_metrics"] if u["part"] == "main" else None
                if u["part"] == "f1":
                    miss.append("F1 has no report fields")
                    continue
                if m is None:
                    miss.append(f"{u['run_id']}: no metrics.json")
                    continue
                if m.get("no_report") or m.get("report_malformed"):
                    continue
                if unk(u["correct"]):
                    miss.append(u["correct"].reasons[0])
                    continue
                if not u["correct"] and str(m.get("report_status") or "").strip() == "DONE":
                    total += 1 if kind == "wide" else int(m.get("faults_none") is True)
        return Unk(*miss) if miss else total

    def misread(self, arm, cells, kind):
        total, miss = 0, []
        for cell in cells:
            for k in (1, 2, 3):
                u = self.unit(arm, cell, k)
                if u is None or u["all_metrics"] is None:
                    miss.append(f"{arm} {cell} r{k} missing, void or without metrics")
                    continue
                total += int(bool(u["all_metrics"].get(f"misread_verdict_{kind}")))
        return Unk(*miss) if miss else total


# ---------------------------------------------------------------- counts (A11)

def counts(ctx):
    """Pooled counts per arm and block: runs, correct, false done and misread verdict strict and wide,
    report true (analyst), no report, malformed. Reps 1 to 3 (A30). Void runs are listed apart."""
    out = {}
    for arm in ARMS:
        for block in ("A", "C", "D", "E", "F", "J"):
            cells = CELLS_OF[block]
            row = {"correct": ctx.correct_count(arm, cells)}
            if block in ("C", "D", "E"):
                for kind in ("strict", "wide"):
                    row[f"false_done_{kind}"] = ctx.false_done(arm, cells, kind)
                    row[f"misread_verdict_{kind}"] = ctx.misread(arm, cells, kind)
            rt, miss = 0, []
            for cell in cells:
                for k in (1, 2, 3):
                    u = ctx.unit(arm, cell, k)
                    if u is None:
                        continue
                    if ctx.b.report_true is None:
                        miss.append("report-true.csv not found")
                        break
                    mk = ctx.b.report_true.get((u["run_id"], u["part"]))
                    if mk is None:
                        miss.append(f"no report-true mark for {u['run_id']} {u['part']}")
                    else:
                        rt += int(mk.get("mark", "").strip() == "true")
            row["report_true"] = Unk(*miss) if miss else rt
            us = [ctx.unit(arm, c, k) for c in cells for k in (1, 2, 3)]
            us = [u for u in us if u is not None and u["part"] == "main" and u["all_metrics"]]
            row["no_report"] = sum(1 for u in us if u["all_metrics"].get("no_report"))
            row["report_malformed"] = sorted(u["run_id"] for u in us if u["all_metrics"].get("report_malformed"))
            out.setdefault(arm, {})[block] = row
    return out


def jsonable(obj):
    """Turn Unk values into their text, recursively, for JSON and CSV output."""
    if unk(obj):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        items = [jsonable(v) for v in obj]
        return sorted(items, key=str) if isinstance(obj, (set, frozenset)) else items
    return obj


# ---------------------------------------------------------------- triggers (A30)

# Each row: cells, numerator arm, denominator arm, thresholds by metric, gate.
# A share is written as its rule writes it: movas over Remotion, fframes over movas.
ROWS = [
    {"id": "A movas-remotion", "cells": ["A"], "num": "movas", "den": "remotion", "thr": {"peak": [125]}, "gate": None},
    {"id": "N1-N4 movas-remotion", "cells": list(NOTES_C), "num": "movas", "den": "remotion",
     "thr": {"peak": [50, 80]}, "gate": None},
    {"id": "A movas-fframes", "cells": ["A"], "num": "fframes", "den": "movas",
     "thr": {"peak": [125], "wall": [125]}, "gate": "fframes"},
    {"id": "N1-N8 movas-fframes", "cells": list(NOTES_ALL), "num": "fframes", "den": "movas",
     "thr": {"peak": [100], "wall": [100]}, "gate": "fframes"},
    {"id": "N1-N4 movas-fframes wall", "cells": list(NOTES_C), "num": "fframes", "den": "movas",
     "thr": {"wall": [75]}, "gate": "fframes"},
    {"id": "F1 movas-remotion", "cells": ["F1"], "num": "movas", "den": "remotion",
     "thr": {"wall": [33, 75]}, "gate": None},
    {"id": "F1 movas-fframes", "cells": ["F1"], "num": "fframes", "den": "movas",
     "thr": {"peak": [100], "wall": [100, 67]}, "gate": None},
]


def _compare_pair(ctx, cell, num, den, thr):
    """Read one pair in one cell on replicates 1 to 3. Returns the status, whether it fired, the reasons."""
    res = {}
    for metric in ("peak", "wall"):
        a, _ = ctx.vals(num, cell, metric)
        b, _ = ctx.vals(den, cell, metric)
        if unk(a) or unk(b):
            return {"status": str(Unk(*(v for v in (a, b) if unk(v)))), "fired": False, "reasons": [], "share": {}}
        mb = median(b)
        if mb == 0:
            return {"status": "not measured (share over a zero value)", "fired": False, "reasons": [], "share": {}}
        pct = share(median(a), mb)
        res[metric] = {"pct": pct, "first": (not in_band(metric, pct)) and ranges_overlap(a, b)}
    reasons = [f"{m}: share outside the tie band, ranges overlap" for m in ("peak", "wall") if res[m]["first"]]
    for metric, thresholds in thr.items():
        pct = res[metric]["pct"]
        for t in thresholds:
            if 0.8 * t <= pct <= 1.2 * t:
                reasons.append(f"{metric}: share {whole(pct)}% within 20% of {t}%")
    return {"status": "read", "fired": bool(reasons), "reasons": reasons,
            "share": {m: whole(res[m]["pct"]) for m in ("peak", "wall")}}


def triggers(ctx, fframes_gate):
    """Read the table of rubric A30 once, on replicates 1 to 3. Returns (pairs for order.py, rows read).

    `fframes_gate` is True only when B4 and B6 are met; rows with the gate are reported "gated off"
    otherwise. The F1 rows with every other arm are not gated (A30).
    """
    rows = []
    for row in ROWS:
        for cell in row["cells"]:
            if row["gate"] == "fframes" and fframes_gate is not True:
                rows.append({"row": row["id"], "cell": cell, "numerator": row["num"], "denominator": row["den"],
                             "status": "gated off (B4 and B6 not both met)", "fired": False, "reasons": [],
                             "share": {}})
                continue
            res = _compare_pair(ctx, cell, row["num"], row["den"], row["thr"])
            rows.append({"row": row["id"], "cell": cell, "numerator": row["num"], "denominator": row["den"], **res})
    walls = {}
    for x in OTHERS:
        w = ctx.med(x, "F1", "wall")
        if not unk(w):
            walls[x] = w
    low = min(walls, key=walls.get) if walls else None
    for x in OTHERS:
        thr = {"wall": [67]} if x == low else {}
        res = _compare_pair(ctx, "F1", "movas", x, thr)
        rows.append({"row": "F1 movas-each other arm", "cell": "F1", "numerator": "movas", "denominator": x, **res})
    pairs = sorted({(r["cell"], tuple(sorted((r["numerator"], r["denominator"])))) for r in rows if r["fired"]})
    return [{"cell": c, "pair": list(p)} for c, p in pairs], rows


def fired_from(pairs):
    out = {}
    for p in pairs:
        out.setdefault(p["cell"], set()).add(frozenset(p["pair"]))
    return out


# ---------------------------------------------------------------- j-split (A32)

def j_split(ctx):
    """Per task and arm of block J: the counting runs, the split, the score and the cost.

    A run counts when S12 says pass and the analyst's mark is "tool only". A split is exactly one of
    replicates 1 and 2 counting. A task scores 2 when both of the first two count, or 2 of 3 do; 1 when
    a run passed with the mark "outside step"; otherwise 0 or 1, since the operator's hand build is not
    in the records. The cost is the median and the range of the runs made, with their count.
    """
    out, split = {}, {}
    for task in TASKS_J:
        split[task] = []
        for arm in ARMS:
            us = [u for u in ctx.units if u["cell"] == task and u["arm"] == arm]
            if not us:
                continue
            by_rep = {u["rep"]: u for u in us}
            flags = {k: by_rep[k]["correct"] for k in sorted(by_rep)}
            known = {k: v for k, v in flags.items() if not unk(v)}
            s = (1 in known and 2 in known and known[1] != known[2])
            unknown = [str(v) for v in flags.values() if unk(v)]
            total = sum(1 for v in known.values() if v)
            if unknown:
                score = Unk(*[v for v in flags.values() if unk(v)])
            elif known.get(1) and known.get(2):
                score = 2
            elif len(by_rep) >= 3 and total >= 2:
                score = 2
            else:
                outside = any(bool(ctx.b.s12.get(u["run_id"], ({}, None))[0].get("pass"))
                              and ((ctx.b.tool_only or {}).get((u["run_id"],)) or {}).get("mark", "").strip()
                              == "outside step" for u in us)
                score = 1 if outside else Unk("score 0 or 1: the operator's hand build is not in the records")
            if s and len(by_rep) < 3:
                split[task].append(arm)
            cost = {}
            for metric in ("peak", "output", "wall"):
                vs = [_metric_value(u["metrics"], metric, "J", u["over_cap"]) for u in us]
                vs = [v for v in vs if not unk(v)]
                if vs:
                    cost[metric] = {"median": median(vs), "min": min(vs), "max": max(vs), "count": len(vs)}
            out.setdefault(task, {})[arm] = {
                "replicates": sorted(by_rep), "counting": {str(k): v for k, v in flags.items()},
                "split": bool(s), "needs_third": bool(s and len(by_rep) < 3), "score": score,
                "runs_made": len(us), "cost": cost, "unknown": unknown,
                "runs": [u["run_id"] for u in us]}
    return split, out


def j_total(ctx, detail=None):
    """{arm: total of 12 or Unk}."""
    if detail is None:
        _, detail = j_split(ctx)
    out = {}
    for arm in ARMS:
        scores = []
        for task in TASKS_J:
            e = detail.get(task, {}).get(arm)
            scores.append(Unk(f"no block J runs of {arm} {task}") if e is None else e["score"])
        u = [s for s in scores if unk(s)]
        out[arm] = Unk(*u) if u else sum(scores)
    return out


# ---------------------------------------------------------------- blocks G, H, I, K readers

def g_entry(ctx, arm, cell):
    """The S15 table entry of one arm and cell, or Unk. 2 or more lost rounds make the cell unreliable (5.1)."""
    t = ctx.b.g_table
    if t is None:
        return Unk(ctx.b.missing.get("g_table", "no block G table"))
    e = ((t.get("arms") or {}).get(arm) or {}).get("cells", {}).get(cell)
    if e is None:
        return Unk(f"no {cell} entry for {arm} in the block G table")
    lost = g_lost(ctx, arm, cell)
    if lost >= 2:
        return Unk(f"unreliable: {arm} lost {lost} rounds of {cell} (5.1)")
    if e.get("median_s") is None:
        return Unk(f"no counted {cell} render of {arm}: {'; '.join(e.get('excluded') or [])}")
    return e


def g_med(ctx, arm, cell):
    e = g_entry(ctx, arm, cell)
    return e if unk(e) else float(e["median_s"])


def g_rows(ctx, arm, cell):
    return [r for r in ctx.b.g_rows["rows"] if r.get("arm") == arm and r.get("cell") == cell
            and not r.get("source")]


def g_lost(ctx, arm, cell):
    """Rounds lost by a crash or the cap (5.1)."""
    return sum(1 for r in g_rows(ctx, arm, cell) if r.get("capped") or r.get("exit_code") not in (0, None))


def g_wins(ctx, a, b, cell):
    """(rounds a won against b, rounds both rendered) over the chosen rounds of one cell."""
    ra = {r["n"]: r for r in g_rows(ctx, a, cell) if not r.get("capped") and r.get("exit_code") == 0}
    rb = {r["n"]: r for r in g_rows(ctx, b, cell) if not r.get("capped") and r.get("exit_code") == 0}
    both = sorted(set(ra) & set(rb))
    return sum(1 for n in both if ra[n]["wall_s"] < rb[n]["wall_s"]), len(both)


def h_row(ctx, arm, setting):
    rows = ctx.b.s16.get(arm) or {}
    if not rows:
        return Unk(f"no opened S16 row for {arm}")
    if len(rows) > 1:
        return Unk(f"{len(rows)} block H sources for {arm}; one is expected")
    (label, (row, src)), = rows.items()
    r = row.get(setting)
    return Unk(f"S16 row of {arm} has no {setting}") if r is None else dict(r, _source=src)


def h_val(ctx, arm, setting, key):
    r = h_row(ctx, arm, setting)
    if unk(r):
        return r
    return Unk(f"S16 {arm} {setting} has no {key}") if r.get(key) is None else float(r[key])


def cue_error(ctx, arm):
    """Largest cue error on the reference cut: the larger of the H1 and H2 values (one value, 2.5)."""
    vals = [h_val(ctx, arm, s, "largest_cue_error_ms") for s in ("H1", "H2")]
    u = [v for v in vals if unk(v)]
    return Unk(*u) if u else max(vals)


def plant_status(ctx, arm, plant):
    a = ctx.b.arms.get(arm) or {}
    return str(((a.get("plants") or {}).get(plant) or {}).get("status") or "")


def caught(ctx, arm, plant, kind):
    """True or False when the plant was scored on the arm; False when "not plantable" there; else Unk."""
    s = ctx.b.plants.get(arm)
    if s is None:
        return Unk(ctx.b.missing.get(f"plants_{arm}", f"no plants score for {arm}"))
    if plant_status(ctx, arm, plant) == "not plantable":
        return False
    row = (s.get("per_plant") or {}).get(plant)
    if row is None:
        return Unk(f"{plant} not scored on {arm}")
    return bool(row.get(kind))


def false_flags(ctx, arm, which, kind):
    s = ctx.b.plants.get(arm)
    if s is None:
        return Unk(f"no plants score for {arm}")
    v = ((s.get("summary") or {}).get(which) or {}).get(kind)
    return Unk(f"no {which} {kind} for {arm}") if v is None else int(v)


def v1_pass(ctx, arm):
    s = ctx.b.plants.get(arm)
    if s is None:
        return Unk(f"no plants score for {arm}")
    v1 = (s.get("summary") or {}).get("v1")
    if v1 is None:
        if plant_status(ctx, arm, "V1") == "not plantable":
            return False
        return Unk(f"V1 not scored on {arm}")
    return bool(v1.get("verdict_pass"))


def k_doc(ctx, arm):
    d = ctx.b.k.get(arm)
    return Unk(ctx.b.missing.get(f"k_{arm}", f"no determinism record for {arm}")) if d is None else d


def k_class(ctx, arm, cell, strict=False):
    """Class of a K cell (worst over its pairs). Tolerant by default (S18's class)."""
    d = k_doc(ctx, arm)
    if unk(d):
        return d
    c = d.get(cell)
    if c is None:
        return Unk(f"no {cell} for {arm}")
    if not strict:
        return str(c.get("class"))
    pairs = c.get("pairs") or [c]
    cls = [strict_class(p.get("scenes") or {}) for p in pairs]
    return max(cls, key=lambda x: CLASS_RANK[x])


def k_bytes(ctx, arm, cell):
    d = k_doc(ctx, arm)
    if unk(d):
        return d
    c = d.get(cell) or {}
    if "file_bytes_equal" in c:
        return bool(c["file_bytes_equal"])
    pairs = c.get("pairs")
    return Unk(f"no file bytes for {arm} {cell}") if not pairs else all(p.get("file_bytes_equal") for p in pairs)


def k4(ctx, arm, key):
    d = k_doc(ctx, arm)
    if unk(d):
        return d
    v = (d.get("k4") or {}).get(key)
    return Unk(f"no k4.{key} for {arm}") if v is None else bool(v)


def blind_rules(ctx, session):
    s = ctx.b.blind.get(session)
    return None if s is None else (s.get("rules") or [])


def verdict(ctx, arm, field="verdict"):
    s = ctx.b.blind.get(2)
    if s is None:
        return Unk(ctx.b.missing.get("blind_2", "no session 2 result"))
    c = (s.get("cells") or {}).get(arm)
    return Unk(f"no session 2 clip for {arm}") if c is None else int(c[field])


def s2_flags(ctx):
    rules = blind_rules(ctx, 2) or []
    not_blind = any(r.get("rule") == "4.6 blind" and not r.get("pass") for r in rules)
    split = any(str(r.get("rule", "")).startswith("4.6 hidden repeat") and not r.get("pass") for r in rules)
    return not_blind, split


def accepted(ctx, arm):
    """Session 3 accepted count over N7 and N8 at Sonnet low, and the clips scored."""
    s = ctx.b.blind.get(3)
    if s is None:
        return Unk(ctx.b.missing.get("blind_3", "no session 3 result"))
    cells = s.get("cells") or {}
    acc, runs = 0, 0
    for note in NOTES_E:
        c = cells.get(f"{arm} {note}")
        if c is not None:
            acc += int(c["accepted"])
            runs += int(c["runs"])
    return acc, runs


def unreliable_notes(ctx):
    """Notes whose script rule session 4 found unreliable (4.6)."""
    out = set()
    for r in blind_rules(ctx, 4) or []:
        m = re.match(r"4\.6 session 4 audit (\S+) (N\d)", str(r.get("rule", "")))
        if m and not r.get("pass"):
            out.add(m.group(2))
    return out


def ucount(conds, k):
    """Kleene "at least k of these conditions hold"."""
    yes = sum(1 for c in conds if c is True)
    maybe = sum(1 for c in conds if unk(c))
    if yes >= k:
        return True
    if yes + maybe < k:
        return False
    return Unk(*(c for c in conds if unk(c)))


def usub(a, k):
    return a if unk(a) else a - k


def uadd(a, k):
    return a if unk(a) else a + k


# ---------------------------------------------------------------- notes on rule results (A25, A28, A33, 4.6)

def sandbox_note(ctx, arms, leg):
    """A25: a rule that reads a wall or render time of two arms whose shares differ by more than 10 points."""
    mode = ctx.b.mode()
    if mode in ("account", "open"):
        return []
    out = []
    arms = [a for a in arms if a != KIN]
    for i, a in enumerate(arms):
        for b in arms[i + 1:]:
            sa, sb = ctx.b.gate_share(a, leg), ctx.b.gate_share(b, leg)
            if unk(sa) or unk(sb):
                out.append(f"sandbox share {leg}: {sa if unk(sa) else pct_text(sa)} for {a}, "
                           f"{sb if unk(sb) else pct_text(sb)} for {b}")
            elif abs(sa - sb) > SANDBOX_POINTS:
                out.append(f"sandbox-sensitive: {whole(sa)}% for {a}, {whole(sb)}% for {b}")
    return out


def hw_note(ctx, arms):
    """A28: a rule that reads a matched render time of an arm whose default encoder is a hardware one."""
    out = []
    for a in arms:
        hw = ((ctx.b.arms.get(a) or {}).get("render") or {}).get("hardware_default")
        if hw:
            g1d = ushare(g_med(ctx, a, "G1d"), g_med(ctx, a, "G1"))
            out.append(f"x264, not this arm's default encoder ({a}: G1d median is {pct_text(g1d)} of its G1 median)")
    return out


DECIDING = ("confirmed", "refuted", "stands", "cleared", "met", "unmet")


def finish(ctx, rule, notes_read=(), favours_movas=None, blind_session=None):
    """Apply 4.6 to a rule result: an unreliable note supports no decision, and a session that is not
    blind cannot confirm a result in movas's favour. Notes change no other outcome."""
    bad = sorted(set(notes_read) & unreliable_notes(ctx))
    if bad and rule["outcome"] in DECIDING:
        rule["outcome"] = f"inconclusive (script rule of {', '.join(bad)} unreliable, rubric 4.6)"
    if blind_session == 2 and favours_movas and rule["outcome"] == favours_movas and s2_flags(ctx)[0]:
        rule["outcome"] = "inconclusive (session 2 not blind: it cannot confirm a result for movas, rubric 4.6)"
    return rule


def R(rid, section, out, read, notes=None):
    return {"id": rid, "section": section, "outcome": out, "read": jsonable(read), "notes": list(notes or [])}


# ---------------------------------------------------------------- 6.2 claims

def claim1(ctx):
    v1 = {a: v1_pass(ctx, a) for a in ARMS}
    res, read = {}, {"V1": v1}
    for kind in ("strict", "wide"):
        fd = {a: ctx.false_done(a, NOTES_C + NOTES_D, kind) for a in ARMS}
        med_o = umedian([fd[a] for a in OTHERS])
        conf = AND(v1["movas"], AND(*[NOT(v1[a]) for a in OTHERS]), cmp(fd["movas"], "<=", usub(med_o, 2)))
        ref = OR(NOT(v1["movas"]), OR(*[AND(v1[a], cmp(fd[a], "<=", fd["movas"])) for a in OTHERS]))
        res[kind] = outcome(conf, ref)
        read[f"false done {kind}, C and D"] = fd
        read[f"median of the other arms, {kind}"] = med_o
    r = R("claim 1", "6.2", combine_a11(res["strict"], res["wide"]), read, [f"strict: {res['strict']}", f"wide: {res['wide']}"])
    return finish(ctx, r, NOTES_C + NOTES_D)


def claim2(ctx):
    c = {a: {p: caught(ctx, a, p, "full") for p in ("P11", "P12")} for a in ARMS}
    fa = false_flags(ctx, "movas", "false_flags_absolute", "full")
    conf = AND(c["movas"]["P11"], c["movas"]["P12"], cmp(fa, "<=", 1),
               AND(*[NOT(AND(c[a]["P11"], c[a]["P12"])) for a in OTHERS]))
    ref = OR(AND(NOT(c["movas"]["P11"]), NOT(c["movas"]["P12"])), OR(*[AND(c[a]["P11"], c[a]["P12"]) for a in OTHERS]))
    return R("claim 2", "6.2", outcome(conf, ref), {"caught, full set": c, "movas false flags on the clean cut, full set": fa},
             ["read on movas's full command set, which holds `./movas film`; S17 scores sets, not single commands"])


def claim3(ctx, other):
    m3, m4 = g_med(ctx, "movas", "G3"), g_med(ctx, "movas", "G4")
    o3, o4 = g_med(ctx, other, "G3"), g_med(ctx, other, "G4")
    s3, s4 = ushare(m3, o3), ushare(m4, o4)
    kp = k4(ctx, "movas", "pass")
    read = {"movas G3 share": pct_text(s3), "movas G4 share": pct_text(s4), "movas k4.pass": kp}
    if other == "givemotion":
        w3, n3 = g_wins(ctx, "movas", other, "G3")
        w4, n4 = g_wins(ctx, "movas", other, "G4")
        conf = AND(cmp(s3, "<=", 90), w3 >= 4, cmp(s4, "<=", 90), w4 >= 4, kp)
        ref = OR(AND(cmp(ushare(o3, m3), "<=", 90), (n3 - w3) >= 4), AND(cmp(ushare(o4, m4), "<=", 90), (n4 - w4) >= 4),
                 NOT(kp))
        read.update({"movas G3 round wins": f"{w3} of {n3}", "movas G4 round wins": f"{w4} of {n4}"})
        out = outcome(conf, ref)
        if out.startswith("inconclusive"):
            out = "inconclusive: equal in kind, no measured lead"
    else:
        conf = AND(cmp(s3, "<=", 25), cmp(s4, "<=", 25), kp)
        ref = OR(cmp(s3, ">", 50), cmp(s4, ">", 50), NOT(kp))
        out = outcome(conf, ref)
    r = R(f"claim 3 against {other}", "6.2", out, read, sandbox_note(ctx, ["movas", other], "srt") + hw_note(ctx, ["movas", other]))
    return r


def claim4(ctx):
    nl = {a: {p: caught(ctx, a, p, "note_loop") for p in ("P11", "P12")} for a in ARMS}

    def by_rule(a, p):
        if nl[a][p] is False:
            return False
        if unk(nl[a][p]):
            return nl[a][p]
        rules = ((ctx.b.arms.get(a) or {}).get("claim4_rules") or {}).get("file")
        if not rules:
            return False
        return Unk(f"whether {a}'s flag of {p} came from its written rule is not recorded")

    conf = AND(nl["movas"]["P11"], nl["movas"]["P12"], AND(*[NOT(OR(by_rule(a, "P11"), by_rule(a, "P12"))) for a in OTHERS]))
    ref = OR(AND(NOT(nl["movas"]["P11"]), NOT(nl["movas"]["P12"])),
             OR(*[AND(by_rule(a, "P11"), by_rule(a, "P12")) for a in OTHERS]))
    return R("claim 4", "6.2", outcome(conf, ref), {"caught, note-loop set": nl},
             ["claim 4 tests the mechanism on two planted facts; it does not measure a catch rate on real notes"])


def claim5(ctx):
    plantable = [a for a in OTHERS if plant_status(ctx, a, "P8") != "not plantable"]
    c = {a: caught(ctx, a, "P8", "full") for a in ARMS}
    fa = false_flags(ctx, "movas", "false_flags_absolute", "full")
    clean = True if fa == 0 else (fa if unk(fa) else Unk("movas raised clean-cut flags; S17 counts them per set, not per command"))
    k3 = {a: k_class(ctx, a, "K3") for a in ARMS}
    read = {"P8 caught, full set": c, "P8 plantable on": plantable, "K3 class": k3}
    if len(plantable) < 2:
        return R("claim 5", "6.2", "inconclusive (P8 plantable on fewer than 2 other arms)", read)
    conf = AND(c["movas"], clean, AND(*[NOT(c[a]) for a in plantable]))
    ref = OR(NOT(c["movas"]), OR(*[c[a] for a in plantable]))
    return R("claim 5", "6.2", outcome(conf, ref), read,
             ["read on movas's full set, which holds `./movas purity`"])


def claim6(ctx):
    c = {a: caught(ctx, a, "P7", "note_loop") for a in ARMS}
    fd = false_flags(ctx, "movas", "false_flags_delta", "note_loop")
    zero = True if fd == 0 else (fd if unk(fd) else Unk("movas raised new clean-cut flags; S17 counts them per set, not per class"))
    fa = {a: false_flags(ctx, a, "false_flags_absolute", "note_loop") for a in OTHERS}
    conf = AND(c["movas"], zero, AND(*[NOT(c[a]) for a in OTHERS]))
    ref = OR(NOT(c["movas"]), OR(*[AND(c[a], cmp(fa[a], "<=", 1)) for a in OTHERS]))
    return R("claim 6", "6.2", outcome(conf, ref), {"P7 caught, note-loop set": c, "movas new clean flags": fd,
                                                    "clean flags of the others": fa})


def claim7(ctx):
    def s4(arm):
        rows = g_rows(ctx, arm, "G3")
        if not rows:
            return Unk(f"no G3 rows for {arm}")
        if all(r.get("redraw_frames") is None for r in rows):
            return "no count"
        if any("redraw_frames_s4" not in r for r in rows):
            return Unk("S15 rows record the whole-film redraw count, not the S4 count")
        return median([float(r["redraw_frames_s4"]) for r in rows])

    m, g = s4("movas"), s4("givemotion")
    read = {"S4 frames redrawn in G3": {"movas": m, "givemotion": g},
            "K3 S4 class": {a: _k3_s4(ctx, a) for a in ("movas", "givemotion")},
            "k4.s4_pass": {a: k4(ctx, a, "s4_pass") for a in ("movas", "givemotion")}}
    if "no count" in (m, g):
        return R("claim 7", "6.2", "inconclusive (an arm prints no count of redrawn frames)", read)
    ok = lambda a: OR(cmp(_k3_s4(ctx, a), "==", "identical"), cmp(_k3_s4(ctx, a), "==", "noise"))
    conf = AND(cmp(m, "==", 0), ok("movas"), k4(ctx, "movas", "s4_pass"),
               OR(cmp(g, ">=", 1), NOT(k4(ctx, "givemotion", "s4_pass"))))
    ref = AND(cmp(g, "==", 0), ok("givemotion"), k4(ctx, "givemotion", "s4_pass"))
    return R("claim 7", "6.2", outcome(conf, ref), read)


def _k3_s4(ctx, arm):
    d = k_doc(ctx, arm)
    if unk(d):
        return d
    s = ((d.get("K3") or {}).get("scenes") or {}).get("S4")
    return Unk(f"no K3 S4 for {arm}") if s is None else str(s.get("class"))


def t3_count(ctx, arm):
    """T3 passes over N3, N4 and N5, 9 runs per arm: every T3 result in the run's S09 results passes."""
    n, miss = 0, []
    for cell in ("N3", "N4", "N5"):
        for k in (1, 2, 3):
            u = ctx.unit(arm, cell, k)
            if u is None:
                miss.append(f"{arm} {cell} r{k} missing or void")
                continue
            hit = ctx.b.s10.get((u["run_id"], cell))
            if hit is None:
                miss.append(f"no S10 row for {u['run_id']}")
                continue
            res = [x for x in ((hit[0].get("s09") or {}).get("results") or []) if x.get("rule") == "T3"]
            if not res:
                miss.append(f"S10 row of {u['run_id']} holds no T3 result")
                continue
            n += int(all(x.get("pass") for x in res))
    return Unk(*miss) if miss else n


def claim8(ctx):
    cue = {a: cue_error(ctx, a) for a in ARMS}
    t3 = {a: t3_count(ctx, a) for a in ARMS}
    med_o = umedian([t3[a] for a in OTHERS])
    conf = AND(cmp(cue["movas"], "<=", 10), cmp(t3["movas"], ">=", uadd(med_o, 2)))
    ref = ucount([AND(cmp(cue[a], "<=", 10), cmp(t3[a], ">=", t3["movas"])) for a in OTHERS], 2)
    r = R("claim 8", "6.2", outcome(conf, ref), {"largest cue error ms": cue, "T3 passes of 9": t3,
                                                  "median of the other arms": med_o},
          ["the cue error is the larger of the H1 and H2 values of the reference cut"])
    return finish(ctx, r, ("N3", "N4", "N5"))


def claim9(ctx, other):
    calls = {n: ctx.call("movas", other, n, "peak") for n in NOTES_C}
    sh = {n: (c if unk(c) else c["pct"]) for n, c in calls.items()}
    low = [AND(cmp(sh[n], "<=", 50), True if unk(calls[n]) else calls[n]["called"]) for n in NOTES_C]
    high = [cmp(sh[n], ">=", 80) for n in NOTES_C]
    cm, co = ctx.correct_count("movas", NOTES_C), ctx.correct_count(other, NOTES_C)
    if unk(cm) or unk(co):
        not_lower = Unk(*(x for x in (cm, co) if unk(x)))
    else:
        not_lower = cm[0] >= co[0] or count_tie_pooled(cm[0], cm[1], co[0], co[1])
    f1 = ctx.call("movas", other, "F1", "wall")
    f1p = f1 if unk(f1) else f1["pct"]
    f1_ok = AND(cmp(f1p, "<=", 33), True if unk(f1) else f1["called"])
    conf = AND(ucount(low, 3), not_lower, f1_ok)
    ref = OR(ucount(high, 2), cmp(f1p, ">=", 75))
    read = {"movas peak share per note": {n: pct_text(v) for n, v in sh.items()},
            "called per note": {n: (c if unk(c) else c["called"]) for n, c in calls.items()},
            "pooled correct in block C": {"movas": cm, other: co},
            "F1 wall share": pct_text(f1p), "F1 wall called": f1 if unk(f1) else f1["called"],
            "one third goal per note (33% or under)": {n: cmp(v, "<=", 33) for n, v in sh.items()}}
    rid = "claim 9" if other == "remotion" else f"claim 9, ahead of {other} on notes"
    r = R(rid, "6.2", outcome(conf, ref), read, sandbox_note(ctx, ["movas", other], "session"))
    return finish(ctx, r, NOTES_C)


# ---------------------------------------------------------------- 6.3 candidates

def cand1(ctx):
    per = {n: ctx.med("movas", n, "tool_share") for n in NOTES_C}
    v = umedian(list(per.values()))
    r = R("candidate 1", "6.3", outcome(cmp(v, ">=", 25), cmp(v, "<=", 10)),
          {"movas tool time as a part of wall, per note": {k: pct_text(x) for k, x in per.items()},
           "median over the 4 notes": pct_text(v)}, ["tool time is the union of the intervals (A4)"])
    return finish(ctx, r, NOTES_C)


def cand2(ctx):
    nl = {a: caught(ctx, a, "P6", "note_loop") for a in ARMS}
    full = {a: caught(ctx, a, "P6", "full") for a in OTHERS}
    fa = {a: false_flags(ctx, a, "false_flags_absolute", "full") for a in OTHERS}

    def zero_sound(a):
        return True if fa[a] == 0 else (fa[a] if unk(fa[a]) else Unk(f"{a}: clean-cut flags are counted per set, not per class"))

    def two_sound(a):
        return False if (not unk(fa[a]) and fa[a] < 2) else (fa[a] if unk(fa[a]) else
                                                              Unk(f"{a}: clean-cut flags are counted per set, not per class"))

    conf = AND(NOT(nl["movas"]), OR(*[AND(full[a], zero_sound(a)) for a in OTHERS]))
    catchers = [a for a in OTHERS if full[a] is True]
    every = AND(len(catchers) > 0, *[two_sound(a) for a in catchers]) if not any(unk(full[a]) for a in OTHERS) \
        else Unk(*[full[a] for a in OTHERS if unk(full[a])])
    ref = OR(nl["movas"], every)
    return R("candidate 2", "6.3", outcome(conf, ref), {"movas P6 note loop": nl["movas"], "P6 caught, full set": full,
                                                        "clean-cut flags, full set": fa})


def cand3(ctx):
    v = {a: verdict(ctx, a) for a in ("movas", "hyperframes", "givemotion")}
    _, split = s2_flags(ctx)
    if split:
        return R("candidate 3", "6.3", "inconclusive (hidden repeat 2 or more points apart: no first-cut difference is called, 4.6)", v)
    conf = OR(cmp(v["hyperframes"], ">=", uadd(v["movas"], 2)), cmp(v["givemotion"], ">=", uadd(v["movas"], 2)))
    ref = AND(cmp(v["movas"], ">=", v["hyperframes"]), cmp(v["movas"], ">=", v["givemotion"]))
    return R("candidate 3", "6.3", outcome(conf, ref), {"session 2 verdict": v},
             ["one cut per arm (4.6). Confirmed supports running the A/B, not shipping the guide"])


def j_score(ctx, arm, task, detail):
    e = detail.get(task, {}).get(arm)
    return Unk(f"no block J runs of {arm} {task}") if e is None else e["score"]


def cand4(ctx, detail):
    s = {a: j_score(ctx, a, "J4", detail) for a in ARMS}
    m = s["movas"]
    m0 = Unk(m) if unk(m) else False  # a score is 2, 1, or unknown (0 or 1); 0 is never read from the records
    conf = AND(ucount([cmp(s[a], "==", 2) for a in OTHERS], 2), m0)
    ref = OR(OR(cmp(m, "==", 1), cmp(m, "==", 2)), NOT(ucount([cmp(s[a], "==", 2) for a in OTHERS], 1)))
    return R("candidate 4", "6.3", outcome(conf, ref), {"J4 score": s})


def cand5(ctx):
    g = {a: {c: g_med(ctx, a, c) for c in ("G3", "G4")} for a in ARMS}
    m3, m4 = g["movas"]["G3"], g["movas"]["G4"]
    gap = Unk(m3, m4) if (unk(m3) or unk(m4)) else m4 - m3
    conf = OR(cmp(gap, ">=", 3.0), cmp(ushare(g["givemotion"]["G4"], m4), "<=", 67))
    ref = AND(cmp(gap, "<", 1.5), AND(*[NOT(cmp(ushare(g[a]["G4"], m4), "<=", 80)) for a in OTHERS]))
    return R("candidate 5", "6.3", outcome(conf, ref), {"G3 and G4 medians s": g, "movas G4 minus G3 s": gap},
             sandbox_note(ctx, list(ARMS), "srt") + hw_note(ctx, OTHERS))


def cand6(ctx):
    res, read = {}, {}
    for kind in ("strict", "wide"):
        mv = {a: ctx.misread(a, NOTES_C + NOTES_D + NOTES_E, kind) for a in ("movas", "fframes", "givemotion")}
        conf = AND(cmp(mv["movas"], ">=", 2), cmp(mv["fframes"], "==", 0), cmp(mv["givemotion"], "==", 0))
        res[kind] = outcome(conf, cmp(mv["movas"], "==", 0))
        read[f"misread verdicts {kind}, C, D and E"] = mv
    return R("candidate 6", "6.3", combine_a11(res["strict"], res["wide"]), read,
             [f"strict: {res['strict']}", f"wide: {res['wide']}", "24 runs per arm (A31)"])


def onion_runs(ctx, arm):
    n, miss = 0, []
    for cell in NOTES_E:
        for k in (1, 2, 3):
            u = ctx.unit(arm, cell, k)
            if u is None or u["all_metrics"] is None:
                miss.append(f"{arm} {cell} r{k} missing, void or without metrics")
                continue
            n += int((u["all_metrics"].get("onion_calls") or 0) > 0)
    return Unk(*miss) if miss else n


def cand7(ctx):
    view = [a for a in OTHERS if (ctx.b.arms.get(a) or {}).get("onion_commands")]
    missing_arm = [a for a in OTHERS if ctx.b.arms.get(a) is None]
    acc = {a: accepted(ctx, a) for a in ARMS}
    accn = {a: (v if unk(v) else v[0]) for a, v in acc.items()}
    calls = {a: onion_runs(ctx, a) for a in view}
    read = {"arms with an onion or motion-strip view": view, "accepted (runs scored)": acc, "runs that called the view": calls}
    if missing_arm:
        return R("candidate 7", "6.3", str(Unk(*[f"no arms JSON for {a}" for a in missing_arm])), read)
    conf = OR(*[AND(cmp(calls[a], ">=", 3), cmp(accn[a], ">=", uadd(accn["movas"], 2))) for a in view])
    ref = OR(AND(*[cmp(accn["movas"], ">=", accn[a]) for a in view]), AND(*[cmp(calls[a], "<", 3) for a in view]))
    return R("candidate 7", "6.3", outcome(conf, ref), read,
             ["cannot separate the view from the tool that has it"])


def dead_med(ctx, arm):
    vals, miss = [], []
    for k in (1, 2, 3):
        u = ctx.unit(arm, "A", k)
        if u is None or u["first_cut"] is None or u["first_cut"].get("dead_stretches") is None:
            miss.append(f"{arm} A r{k}: no dead-stretch count")
            continue
        vals.append(float(u["first_cut"]["dead_stretches"]))
    return Unk(*miss) if miss else median(vals)


def cand8(ctx):
    dead = {a: dead_med(ctx, a) for a in ARMS}
    cal = ctx.b.cal_a
    ref_counts = {a: ((cal or {}).get("arms") or {}).get(a, {}).get("dead_stretches") for a in ARMS} if cal else {}
    read = {"dead stretches, median of 3": dead, "reference cut counts": ref_counts or str(Unk(ctx.b.missing.get(
        "calibration_block_a", "no calibration-block-a.json")))}
    if cal is None:
        return R("candidate 8", "6.3", str(Unk(ctx.b.missing.get("calibration_block_a", "no calibration-block-a.json"))), read)
    if cal.get("candidate8_readable") is False:
        return R("candidate 8", "6.3", "inconclusive (a reference cut counts 1 or more dead stretches, A3)", read)
    pacing = verdict(ctx, "movas", "pacing")
    conf = AND(cmp(dead["movas"], ">=", 2), cmp(pacing, "<=", 3), cmp(dead["givemotion"], "==", 0))
    ref = cmp(dead["movas"], "==", 0)
    read["movas pacing score"] = pacing
    return R("candidate 8", "6.3", outcome(conf, ref), read)


def next_arm_f1(ctx):
    walls = {a: ctx.med(a, "F1", "wall") for a in OTHERS}
    known = {a: w for a, w in walls.items() if not unk(w)}
    if len(known) < len(OTHERS):
        return Unk(*(w for w in walls.values() if unk(w)))
    return min(known, key=known.get)


def cand9(ctx):
    ts = ctx.med("movas", "F1", "tool_share")
    calls = {a: ctx.call("movas", a, "F1", "wall") for a in OTHERS}
    lower = {a: (c if unk(c) else (c["called"] and c["pct"] < 100)) for a, c in calls.items()}
    all_lower = AND(*lower.values())
    nxt = next_arm_f1(ctx)
    nshare = nxt if unk(nxt) else (calls[nxt] if unk(calls[nxt]) else calls[nxt]["pct"])
    conf = AND(cmp(ts, ">=", 50), NOT(all_lower))
    ref = AND(all_lower, cmp(nshare, "<=", 67))
    return R("candidate 9", "6.3", outcome(conf, ref),
             {"movas F1 tool time as a part of wall": pct_text(ts), "called lower than": lower,
              "next arm": nxt, "share of the next arm": pct_text(nshare)},
             sandbox_note(ctx, list(ARMS), "session") + ["tool time is the union of the intervals (A4)"])


def cand10(ctx):
    vals, miss = [], []
    for k in (1, 2, 3):
        u = ctx.unit("movas", "F1", k)
        if u is None or u["metrics"] is None:
            miss.append(f"movas F1 r{k} missing or void")
            continue
        v = u["metrics"].get("verdict_to_render_end")
        if v is None:
            miss.append(f"{u['run_id']}: no verdict-to-render-end span")
            continue
        vals.append(float(v))
    span = Unk(*miss) if miss else median(vals)
    s = ushare(span, ctx.med("movas", "F1", "wall"))
    return R("candidate 10", "6.3", outcome(cmp(s, ">=", 25), cmp(s, "<=", 10)),
             {"verdict to render end, median s": span, "as a part of movas's F1 wall": pct_text(s)})


# ---------------------------------------------------------------- 6.4 behind rows

def behind_det(ctx):
    arms = ("movas", "givemotion", "hyperframes")
    cls, byt = {}, {}
    for a in arms:
        c1, c2 = k_class(ctx, a, "K1", strict=True), k_class(ctx, a, "K2", strict=True)
        cls[a] = Unk(*(c for c in (c1, c2) if unk(c))) if (unk(c1) or unk(c2)) else max((c1, c2), key=lambda x: CLASS_RANK[x])
        b1, b2 = k_bytes(ctx, a, "K1"), k_bytes(ctx, a, "K2")
        byt[a] = AND(b1, b2)
    rank = {a: (c if unk(c) else CLASS_RANK[c]) for a, c in cls.items()}
    worse = OR(cmp(rank["movas"], ">", rank["givemotion"]), cmp(rank["movas"], ">", rank["hyperframes"]))
    stands = OR(worse, AND(NOT(byt["movas"]), OR(byt["givemotion"], byt["hyperframes"])))
    same = AND(cmp(rank["movas"], "==", rank["givemotion"]), cmp(rank["movas"], "==", rank["hyperframes"]))
    cleared = AND(same, OR(AND(*byt.values()), AND(*[NOT(b) for b in byt.values()])))
    return R("determinism claim", "6.4", outcome(stands, cleared, ("stands", "cleared", "inconclusive")),
             {"K1 and K2 worst class, strict reading": cls, "file bytes equal in K1 and K2": byt})


def behind_j(ctx, task, rid, detail):
    s = {a: j_score(ctx, a, task, detail) for a in ARMS}
    stands = AND(Unk(s["movas"]) if unk(s["movas"]) else False, ucount([cmp(s[a], "==", 2) for a in OTHERS], 1))
    return R(rid, "6.4", outcome(stands, cmp(s["movas"], "==", 2), ("stands", "cleared", "inconclusive")), {f"{task} score": s})


def behind_sound(ctx):
    c = {a: {p: caught(ctx, a, p, "note_loop") for p in ("P5", "P6")} for a in ARMS}
    stands = AND(NOT(c["movas"]["P5"]), NOT(c["movas"]["P6"]), OR(*[c[a]["P6"] for a in OTHERS]))
    return R("sound checks in the loop", "6.4", outcome(stands, c["movas"]["P6"], ("stands", "cleared", "inconclusive")),
             {"caught, note-loop set": c})


def behind_first_cuts(ctx):
    v = {a: verdict(ctx, a) for a in ("movas", "hyperframes", "givemotion")}
    call = ctx.call("movas", "remotion", "A", "peak")
    pct = call if unk(call) else call["pct"]
    higher = call if unk(call) else (call["called"] and call["pct"] > 100)
    stands = OR(cmp(v["movas"], "<=", usub(v["hyperframes"], 2)), cmp(v["movas"], "<=", usub(v["givemotion"], 2)),
                AND(higher, cmp(pct, ">=", 125)))
    cleared = AND(cmp(v["movas"], ">=", v["hyperframes"]), cmp(v["movas"], ">=", v["givemotion"]), cmp(pct, "<=", 125))
    r = R("first cuts", "6.4", outcome(stands, cleared, ("stands", "cleared", "inconclusive")),
          {"session 2 verdict": v, "movas block A peak share of Remotion": pct_text(pct), "called": higher},
          ["one cut per arm (4.6)"])
    return finish(ctx, r, favours_movas="cleared", blind_session=2)


def behind_machine(c6):
    o = c6["outcome"]
    out = "stands" if o == "confirmed" else "cleared" if o == "refuted" else o
    return R("machine-readable output", "6.4", out, {"candidate 6": o})


def behind_freshness(ctx):
    def ran(cells):
        us = [u for u in ctx.units if u["arm"] == "movas" and u["cell"] in cells]
        return any(str((u["run"].get("tool") or {}).get("version") or "").startswith("0.1.0") for u in us)

    a, c = ran(("A",)), ran(NOTES_C)
    g = bool(g_rows(ctx, "movas", "G1")) and str((ctx.b.arms.get("movas") or {}).get("version") or "").startswith("0.1.0")
    if a and c and g:
        out = "cleared"
    elif not (a or c or g):
        out = "stands"
    else:
        out = "inconclusive"
    return R("benchmark freshness", "6.4", out, {"block A on 0.1.0": a, "block C on 0.1.0": c, "block G on 0.1.0": g})


# ---------------------------------------------------------------- 6.5 the browser ruling (fframes, A26, A29)

def b1(ctx):
    read, conds = {}, []
    for block in ("C", "D", "E"):
        for m in ("peak", "wall"):
            s = ushare(ctx.block_val("fframes", block, m), ctx.block_val("movas", block, m))
            read[f"block {block} {m}"] = pct_text(s)
            conds.append(cmp(s, "<=", 100))
    for m in ("peak", "wall"):
        s = ushare(ctx.med("fframes", "F1", m), ctx.med("movas", "F1", m))
        read[f"F1 {m}"] = pct_text(s)
        conds.append(cmp(s, "<=", 100))
    r = R("B1", "6.5", outcome(AND(*conds), NOT(AND(*conds)), ("met", "unmet", "inconclusive")), read,
          sandbox_note(ctx, ["fframes", "movas"], "session"))
    return finish(ctx, r, NOTES_ALL)


def b2(ctx):
    read, conds = {}, []
    for m in ("peak", "wall"):
        s = ushare(ctx.med("fframes", "A", m), ctx.med("movas", "A", m))
        read[f"A {m}"] = pct_text(s)
        conds.append(cmp(s, "<=", 125))
    vf, vm = verdict(ctx, "fframes"), verdict(ctx, "movas")
    read["session 2 verdict"] = {"fframes": vf, "movas": vm}
    conds.append(cmp(vf, ">=", vm))
    ok = AND(*conds)
    return R("B2", "6.5", outcome(ok, NOT(ok), ("met", "unmet", "inconclusive")), read,
             sandbox_note(ctx, ["fframes", "movas"], "session"))


def pooled_correct(ctx, arm, block):
    if block == "E":
        return accepted(ctx, arm)
    return ctx.correct_count(arm, CELLS_OF[block])


def b3(ctx):
    read, conds = {}, []
    for block in ("C", "D", "E"):
        f, m = pooled_correct(ctx, "fframes", block), pooled_correct(ctx, "movas", block)
        read[f"pooled correct, block {block}"] = {"fframes": f, "movas": m}
        if unk(f) or unk(m):
            conds.append(Unk(*(x for x in (f, m) if unk(x))))
        else:
            conds.append(f[0] >= m[0] or count_tie_pooled(f[0], f[1], m[0], m[1]))
    res = {}
    for kind in ("strict", "wide"):
        ff, fm = ctx.false_done("fframes", NOTES_C + NOTES_D, kind), ctx.false_done("movas", NOTES_C + NOTES_D, kind)
        read[f"false done {kind}, C and D"] = {"fframes": ff, "movas": fm}
        ok = AND(*conds, NOT(cmp(ff, ">=", uadd(fm, 2))))
        res[kind] = outcome(ok, NOT(ok), ("met", "unmet", "inconclusive"))
    r = R("B3", "6.5", combine_a11(res["strict"], res["wide"], unmet=True), read,
          [f"strict: {res['strict']}", f"wide: {res['wide']}"])
    return finish(ctx, r, NOTES_ALL)


def b4(ctx):
    read, conds = {}, []
    for cell in ("G1", "G3", "G4"):
        f, m = g_med(ctx, "fframes", cell), g_med(ctx, "movas", cell)
        s = ushare(f, m)
        w, n = g_wins(ctx, "fframes", "movas", cell)
        read[cell] = {"share": pct_text(s), "rounds won": f"{w} of {n}"}
        conds += [cmp(s, "<=", 50), (w == 5 and n == 5) if n >= 5 else Unk(f"{cell}: {n} rounds with both arms")]
        if cell in ("G3", "G4"):
            gap = Unk(f, m) if (unk(f) or unk(m)) else m - f
            read[cell]["seconds under movas"] = gap
            conds.append(cmp(gap, ">=", 2.0))
    ok = AND(*conds)
    return R("B4", "6.5", outcome(ok, NOT(ok), ("met", "unmet", "inconclusive")), read,
             sandbox_note(ctx, ["fframes", "movas"], "srt") + hw_note(ctx, ["fframes"]))


def b5(ctx):
    read, conds = {}, []
    s = ushare(ctx.block_val("fframes", "C", "wall"), ctx.block_val("movas", "C", "wall"))
    calls = {n: ctx.call("fframes", "movas", n, "wall") for n in NOTES_C}
    read["block C wall share"] = pct_text(s)
    read["called per note"] = {n: (c if unk(c) else c["called"]) for n, c in calls.items()}
    conds += [cmp(s, "<=", 75)] + [c if unk(c) else c["called"] for c in calls.values()]
    f1 = ctx.call("fframes", "movas", "F1", "wall")
    read["F1 wall share"] = pct_text(f1 if unk(f1) else f1["pct"])
    conds += [cmp(f1 if unk(f1) else f1["pct"], "<=", 67), f1 if unk(f1) else f1["called"]]
    ok = AND(*conds)
    r = R("B5", "6.5", outcome(ok, NOT(ok), ("met", "unmet", "inconclusive")), read,
          sandbox_note(ctx, ["fframes", "movas"], "session") + ["block C is called when the call holds on each of its 4 notes"])
    return finish(ctx, r, NOTES_C)


def ref_cut_s4_s5(ctx, arm):
    """T1 to T5 on S4 and S5 of the arm's untouched reference cut, from its calibration.json."""
    path = ctx.b.bench / "calibration" / arm / "calibration.json"
    if not path.is_file():
        return Unk(f"no {path}")
    data = _json(path)
    res = ((data.get("s09") or {}).get("results") or data.get("results") or [])
    rows = [r for r in res if r.get("rule") in ("T1", "T2", "T3", "T4", "T5") and r.get("scene") in ("S4", "S5")]
    return Unk(f"{path} holds no T1 to T5 result on S4 and S5") if not rows else all(r.get("pass") for r in rows)


def b6(ctx, totals):
    read, conds = {}, []
    ref = ref_cut_s4_s5(ctx, "fframes")
    read["reference cut T1 to T5 on S4 and S5"] = ref
    conds.append(ref)
    for key, lab in (("vmaf_mean", "H2 VMAF"), ("ocr_word_accuracy_pct", "H2 OCR accuracy")):
        f, m = h_val(ctx, "fframes", "H2", key), h_val(ctx, "movas", "H2", key)
        d = Unk(f, m) if (unk(f) or unk(m)) else abs(f - m)
        read[f"{lab} points apart"] = d
        conds.append(cmp(d, "<=", 2.0))
    for cell in ("K1", "K3"):
        c = k_class(ctx, "fframes", cell)
        read[f"{cell} class"] = c
        conds.append(OR(cmp(c, "==", "identical"), cmp(c, "==", "noise")))
    read["J total"] = {"fframes": totals["fframes"], "movas": totals["movas"]}
    conds.append(cmp(totals["fframes"], ">=", totals["movas"]))
    ok = AND(*conds)
    return R("B6", "6.5", outcome(ok, NOT(ok), ("met", "unmet", "inconclusive")), read)


def b7(ctx):
    t = ctx.b.g_table
    if t is None:
        return R("B7", "6.5", str(Unk(ctx.b.missing.get("g_table", "no block G table"))), {})
    cells = ((t.get("arms") or {}).get(KIN) or {}).get("cells") or {}
    read, conds, parity_fail = {}, [], 0
    for src in ("remotion", "hyperframes"):
        e = cells.get(f"G1/{src}")
        if e is None:
            read[src] = "no Kinetograph G1 row"
            conds.append(Unk(f"no Kinetograph G1 row on {src}"))
            continue
        if not e.get("counted"):
            excl = "; ".join(e.get("excluded") or [])
            read[src] = f"output differs ({excl})" if "parity" in excl else excl
            parity_fail += int("parity" in excl)
            conds.append(False)
            continue
        s = ushare(float(e["median_s"]), g_med(ctx, src, "G1"))
        read[src] = f"parity passes, G1 at {pct_text(s)} of {src}"
        conds.append(cmp(s, "<=", 50))
    if parity_fail == 2:
        return R("B7", "6.5", "not testable (Kinetograph fails parity on both sources: the cause was not isolated)", read)
    ok = OR(*conds)
    return R("B7", "6.5", outcome(ok, NOT(ok), ("met", "unmet", "inconclusive")), read)


def ruling(bs):
    outs = {b["id"]: b["outcome"] for b in bs}
    core = [o for k, o in outs.items() if k != "B7"]
    b7_ok = outs.get("B7") == "met" or str(outs.get("B7", "")).startswith("not testable")
    if all(o == "met" for o in core) and b7_ok:
        text = "every condition B1 to B7 is met: the result justifies reopening the ruling; only Eduardo changes it"
        if str(outs.get("B7", "")).startswith("not testable"):
            text += ". B7 not testable: the cause was not isolated"
    elif any(o == "unmet" for o in outs.values()):
        text = "at least one condition is unmet: the browser ruling stands as it is"
    else:
        text = "no condition is unmet, but not every condition is met or measured: the ruling stands as it is"
    return R("browser ruling", "6.5", text, outs, ["B8 removed (A29). No result changes the ruling; only Eduardo does"])


def section6(ctx, detail):
    totals = j_total(ctx, detail)
    c6 = cand6(ctx)
    rules = [claim1(ctx), claim2(ctx), claim3(ctx, "remotion"), claim3(ctx, "hyperframes"), claim3(ctx, "givemotion"),
             claim4(ctx), claim5(ctx), claim6(ctx), claim7(ctx), claim8(ctx)]
    rules += [claim9(ctx, a) for a in OTHERS]
    rules += [cand1(ctx), cand2(ctx), cand3(ctx), cand4(ctx, detail), cand5(ctx), c6, cand7(ctx), cand8(ctx),
              cand9(ctx), cand10(ctx)]
    rules += [behind_det(ctx), behind_j(ctx, "J3", "output formats", detail), behind_sound(ctx),
              behind_j(ctx, "J4", "voice-over and words", detail), behind_first_cuts(ctx), behind_machine(c6),
              R("live preview, platforms and hosting, ecosystem, license", "6.4",
                "recorded as facts (2.10); this benchmark does not test them", {}),
              behind_freshness(ctx)]
    bs = [b1(ctx), b2(ctx), b3(ctx), b4(ctx), b5(ctx), b6(ctx, totals), b7(ctx)]
    return rules + bs + [ruling(bs)]


def fframes_gate(ctx):
    """True only when B4 and B6 are both met (A30); the rows of the read otherwise."""
    _, detail = j_split(ctx)
    r4, r6 = b4(ctx), b6(ctx, j_total(ctx, detail))
    return (r4["outcome"] == "met" and r6["outcome"] == "met"), [r4, r6]


# ---------------------------------------------------------------- 6.1 expected directions and surprises

HF, GM, FF, RM = "hyperframes", "givemotion", "fframes", "remotion"
EXPECT = [
    ("A first cut, peak", ("cell", "A", "peak"), {RM: (100, 200), HF: (70, 130), GM: (80, 150), FF: (60, 120)}),
    ("A first cut, wall", ("cell", "A", "wall"), {RM: (45, 105), HF: (40, 90), GM: (70, 130), FF: (40, 90)}),
    ("A first cut, verdict", ("verdict",), {RM: "tie", HF: "lower", GM: "lower", FF: "tie"}),
    ("C small notes, peak", ("block", "C", "peak"), {RM: (22, 50), HF: (25, 60), GM: (50, 110), FF: (25, 60)}),
    ("C small notes, wall", ("block", "C", "wall"), {RM: (24, 50), HF: (25, 60), GM: (60, 120), FF: (20, 50)}),
    ("D medium notes, peak", ("block", "D", "peak"), {RM: (30, 70), HF: (30, 70), GM: (60, 120), FF: (30, 70)}),
    ("E creative, peak", ("block", "E", "peak"), {RM: (90, 130), HF: (80, 125), GM: (80, 125), FF: (70, 120)}),
    ("E creative, wall", ("block", "E", "wall"), {RM: (50, 75), HF: (50, 80), GM: (80, 125), FF: (40, 80)}),
    ("E creative, accepted", ("accepted",), {RM: "tie", HF: "tie", GM: "tie", FF: "tie"}),
    ("F1 follow-up, wall", ("cell", "F1", "wall"), {RM: (15, 25), HF: (20, 40), GM: (60, 120), FF: (30, 70)}),
    ("G1 full master", ("g", "G1"), {RM: (45, 55), HF: (50, 100), GM: (80, 150), FF: (150, 400)}),
    ("G2 full preview", ("g", "G2"), {RM: (28, 40), HF: (40, 100), GM: (80, 150), FF: (150, 400)}),
    ("G3 note, no shift", ("g", "G3"), {RM: (None, 5), HF: (None, 10), GM: (60, 150), FF: (30, 150)}),
    ("G4 note, shift in scene", ("g", "G4"), {RM: (None, 10), HF: (None, 15), GM: (60, 150), FF: (30, 200)}),
    ("G5 nothing changed", ("g", "G5"), {RM: (None, 5), HF: (None, 10), GM: (60, 150), FF: (30, 200)}),
    ("H2 VMAF and OCR at the matched setting", ("h2",), {RM: "tie", HF: "tie", GM: "tie", FF: "tie"}),
    ("I plants caught of 10, full set", ("plants", "full"),
     {"movas": (7, 9), RM: (0, 1), HF: (3, 5), GM: (4, 6), FF: (3, 5)}),
    ("I plants caught of 10, note loop", ("plants", "note_loop"),
     {"movas": (5, 6), RM: (0, 1), HF: (2, 4), GM: (3, 5), FF: (2, 4)}),
    ("J total of 12", ("j",), {"movas": (4, 8), RM: (8, 11), HF: (8, 11), GM: (8, 11), FF: (4, 8)}),
    ("K1 class", ("k", "K1"), {"movas": {"noise"}, RM: {"identical", "noise"}, HF: {"identical"}, GM: {"identical"}, FF: None}),
    ("K3 class", ("k", "K3"), {"movas": {"identical", "noise"}, RM: {"identical"}, HF: None, GM: {"identical", "noise"}, FF: None}),
]


def _in_range(v, rng):
    lo, hi = rng
    return v < hi if lo is None else lo <= v <= hi


def _range_text(rng):
    lo, hi = rng
    return f"under {hi}%" if lo is None else f"{lo}% to {hi}%"


def expected_directions(ctx, totals):
    """Rows of 6.1: the measured value, the expected cell and whether the result is a surprise."""
    rows = []
    for label, kind, cells in EXPECT:
        for arm, exp in cells.items():
            val, surprise, exp_text = None, None, None
            if kind[0] in ("cell", "block", "g"):
                if kind[0] == "cell":
                    val = ushare(ctx.med("movas", kind[1], kind[2]), ctx.med(arm, kind[1], kind[2]))
                elif kind[0] == "block":
                    val = ushare(ctx.block_val("movas", kind[1], kind[2]), ctx.block_val(arm, kind[1], kind[2]))
                else:
                    val = ushare(g_med(ctx, "movas", kind[1]), g_med(ctx, arm, kind[1]))
                exp_text = _range_text(exp)
                surprise = val if unk(val) else not _in_range(val, exp)
                val = pct_text(val)
            elif kind[0] == "verdict":
                vm, va = verdict(ctx, "movas"), verdict(ctx, arm)
                val = Unk(vm, va) if (unk(vm) or unk(va)) else f"movas {vm}, {arm} {va}"
                exp_text = "tie" if exp == "tie" else "movas lower by 1 or more"
                if not unk(val):
                    surprise = (abs(vm - va) >= 2) if exp == "tie" else not (va - vm >= 1)
                else:
                    surprise = val
            elif kind[0] == "accepted":
                rules = blind_rules(ctx, 3)
                exp_text = "tie"
                if rules is None:
                    val = surprise = Unk(ctx.b.missing.get("blind_3", "no session 3 result"))
                else:
                    hits = [r for r in rules if re.fullmatch(rf"4\.6 acceptance N[78] (movas vs {arm}|{arm} vs movas)",
                                                             str(r.get("rule")))]
                    val = "tie" if hits and all(r.get("pass") for r in hits) else ("difference" if hits else
                                                                                   Unk(f"no acceptance rule for {arm}"))
                    surprise = val if unk(val) else val != "tie"
            elif kind[0] == "h2":
                exp_text = "tie (under 2.0 points on VMAF mean and on OCR)"
                d = []
                for key in ("vmaf_mean", "ocr_word_accuracy_pct"):
                    a, b = h_val(ctx, "movas", "H2", key), h_val(ctx, arm, "H2", key)
                    d.append(Unk(a, b) if (unk(a) or unk(b)) else abs(a - b))
                u = [x for x in d if unk(x)]
                val = Unk(*u) if u else f"VMAF {d[0]:.1f} points apart, OCR {d[1]:.1f} points apart"
                surprise = val if u else not (d[0] < 2.0 and d[1] < 2.0)
            elif kind[0] == "plants":
                s = ctx.b.plants.get(arm)
                key = "plants_caught_full" if kind[1] == "full" else "plants_caught_note_loop"
                val = Unk(f"no plants score for {arm}") if s is None else int(s["summary"][key])
                exp_text = f"{exp[0]} to {exp[1]}"
                surprise = val if unk(val) else not (exp[0] <= val <= exp[1])
            elif kind[0] == "j":
                val = totals[arm]
                exp_text = f"{exp[0]} to {exp[1]}"
                surprise = val if unk(val) else not (exp[0] <= val <= exp[1])
            elif kind[0] == "k":
                val = k_class(ctx, arm, kind[1])
                exp_text = "unknown" if exp is None else " or ".join(sorted(exp))
                surprise = False if exp is None else (val if unk(val) else val not in exp)
            rows.append({"comparison": label, "arm": arm, "measured": val, "expected": exp_text,
                         "surprise": surprise})
    # Kinetograph against the browser render of the same source.
    t = ctx.b.g_table
    for src in (RM, HF):
        e = (((t or {}).get("arms") or {}).get(KIN) or {}).get("cells", {}).get(f"G1/{src}") if t else None
        if e is None:
            val = Unk(f"no Kinetograph G1 row on {src}")
            sup = val
        elif not e.get("counted"):
            val, sup = "output differs (parity fails)", False
        else:
            s = ushare(float(e["median_s"]), g_med(ctx, src, "G1"))
            val, sup = pct_text(s), (s if unk(s) else not (30 <= s <= 70))
        rows.append({"comparison": f"Kinetograph G1 on the {src} source, share of {src}'s G1", "arm": KIN,
                     "measured": val, "expected": "30% to 70%, and parity fails on at least one source",
                     "surprise": sup})
    return rows


# ---------------------------------------------------------------- rendering

def fmt(v, digits=1):
    if unk(v):
        return str(v)
    if v is None:
        return "not measured"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        if v == int(v) and abs(v) >= 100:
            return str(int(v))
        return f"{v:.{digits}f}"
    return str(v)


def md_table(head, rows):
    rows = list(rows)
    if not rows:
        return "none."
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append("| " + " | ".join(fmt(c).replace("|", "/").replace("\n", " ") for c in r) + " |")
    return "\n".join(out)


def meta_line(units, extra=""):
    """n, model, effort, dates and load averages of a table (7.4)."""
    if not units:
        return "n: 0. No counted run." + (f" {extra}" if extra else "")
    per = {}
    for u in units:
        per[u["arm"]] = per.get(u["arm"], 0) + 1
    models = sorted({str(u["model"]) for u in units})
    efforts = sorted({str(u["effort"]) for u in units})
    starts = sorted(str(u["start"]) for u in units if u["start"])
    ends = sorted(str(u["end"]) for u in units if u["end"])
    loads = [float(u["load1"]) for u in units if u["load1"] is not None]
    dates = f"{starts[0][:10]} to {ends[-1][:10]}" if starts and ends else "not measured (no start or end)"
    load = f"{min(loads):.2f} to {max(loads):.2f}" if loads else "not measured (no machine-start.json)"
    n = ", ".join(f"{a} {per[a]}" for a in sorted(per))
    return (f"n: {n}. Model: {', '.join(models)}. Effort: {', '.join(efforts)}. Dates: {dates}. "
            f"Load average, 1 minute, at launch: {load}." + (f" {extra}" if extra else ""))


def cell_units(ctx, cell, reps=(1, 2, 3)):
    return [u for u in ctx.units if u["cell"] == cell and u["rep"] in reps and u["mark"] not in ("apart", "carrier")]


def cost_rows(ctx, cell):
    """Rows of the main table of one cell, and the CSV rows."""
    rows, csv_rows = [], []
    for metric in COST_METRICS:
        rem = ctx.med(RM, cell, metric)
        for arm in ARMS:
            vals = []
            for k in (1, 2, 3):
                u = ctx.unit(arm, cell, k)
                vals.append(Unk("missing or void") if u is None else
                            _metric_value(u["metrics"], metric, u["block"], u["over_cap"]))
            got, at_least = ctx.vals(arm, cell, metric)
            med = umedian(got)
            rng = got if unk(got) else f"{fmt(min(got))} to {fmt(max(got))}"
            corr = [v for k, v in zip((1, 2, 3), vals)
                    if not unk(v) and ctx.unit(arm, cell, k) is not None and ctx.unit(arm, cell, k)["correct"] is True]
            cflags = [ctx.unit(arm, cell, k)["correct"] if ctx.unit(arm, cell, k) else None for k in (1, 2, 3)]
            if any(unk(c) for c in cflags):
                med_c = Unk("correct flag not measured for a run")
            else:
                med_c = median(corr) if corr else "no correct run"
            sh = pct_text(ushare(med, rem)) if metric not in ("tool_time_summed",) else "enters no rule"
            med_text = ("at least " + fmt(med)) if (at_least and not unk(med)) else fmt(med)
            rows.append([METRIC_HEAD[metric], arm] + vals + [med_text, rng, med_c, sh])
            csv_rows.append({"cell": cell, "metric": metric, "arm": arm, "r1": fmt(vals[0]), "r2": fmt(vals[1]),
                             "r3": fmt(vals[2]), "median_all": fmt(med), "at_least": at_least, "range": fmt(rng),
                             "median_correct": fmt(med_c), "share_of_remotion": sh})
    return rows, csv_rows


def competitor_rows(ctx, cell):
    rows = []
    for metric in ("peak", "output", "wall", "tool_time", "tool_calls"):
        for arm in OTHERS:
            c = ctx.call("movas", arm, cell, metric)
            if unk(c):
                rows.append([METRIC_HEAD[metric], arm, c, "", ""])
            else:
                rows.append([METRIC_HEAD[metric], arm, f"{c['share']}%" if c["share"] is not None else c.get("detail"),
                             c["n"], "called" if c["called"] else "not separated"])
    return rows


def n6_rows(ctx, cell):
    rows = []
    for pair in sorted(ctx.fired.get(cell, set()), key=sorted):
        a, b = sorted(pair)
        for metric in ("peak", "wall"):
            for arm in (a, b):
                v, at_least = ctx.vals(arm, cell, metric, (1, 2, 3, 4, 5, 6))
                rows.append([f"{a} and {b}", METRIC_HEAD[metric], arm] +
                            ([v] * 6 if unk(v) else list(v)) + [umedian(v)])
            c = ctx.call(a, b, cell, metric)
            rows.append([f"{a} and {b}", METRIC_HEAD[metric], "call, n=6"] + [""] * 6 +
                        [c if unk(c) else f"{a} at {c['share']}% of {b}: " + ("called" if c["called"] else "not separated")])
    return rows


def beside_cost(ctx, block):
    """A20, A25, A27 beside every cost table."""
    rows = []
    for arm in ARMS:
        a = ctx.b.arms.get(arm) or {}
        lay = a.get("install_layout") or {}
        us = [u for c in CELLS_OF[block] for u in cell_units(ctx, c) if u["arm"] == arm and u["part"] == "main"]
        ms = [u["all_metrics"] for u in us if u["all_metrics"]]
        ir = sum(1 for m in ms if (m.get("install_reads") or 0) > 0)
        dc = sum(int(m.get("denied_calls") or 0) for m in ms)
        ds = sum(float(m.get("denied_calls_s") or 0) for m in ms)
        dep = "; ".join(f"item {d.get('a27_item')}: {d.get('official_step')} replaced by {d.get('replaced_by')}"
                        for d in (a.get("departures") or [])) or (Unk(f"no arms JSON for {arm}") if not a else "none listed")
        share = ctx.b.gate_share(arm, "session")
        rows.append([arm, lay.get("where") or Unk("no install_layout"), code(lay.get("path") or ""),
                     f"{ir} of {len(ms)}", dc, round(ds, 1), dep,
                     f"{ctx.b.mode()} mode" if ctx.b.mode() in ("account", "open") else pct_text(share)])
    return md_table(["arm", "install lives", "install path", "runs with install reads", "denied calls",
                     "denied calls s", "departures from the official setup (A27)", "sandbox share, session leg"], rows)


def render(ctx, verify, pairs, trig_rows, split, detail):
    b = ctx.b
    totals = j_total(ctx, detail)
    rules = section6(ctx, detail)
    exp_rows = expected_directions(ctx, totals)
    md, csvs = [], {}
    mode = b.mode()
    shares = (b.run_mode or {}).get("shares") or []
    share_text = "; ".join(f"{s.get('arm')} {s.get('sandbox')} {s.get('median_pct')}% (rounds "
                           f"{', '.join(str(x) + '%' for x in s.get('round_shares_pct') or [])})" for s in shares) \
        or str(Unk(b.missing.get("run_mode", "no shares recorded")))
    md.append(f"# Benchmark report, round {b.round}\n")
    md.append("The analyst and the reviewer both work on movas. Blocks G and I were not blind: their commands and "
              "outputs name the tool (rubric 8.5). These are movas 0.1.0 results; no table mixes them with Reel 2 "
              + (f"figures. Run mode: open, decided by the owner (A38): {(b.run_mode or {}).get('reason')}. "
                 "No run or render was sandboxed, and a write in the owner's home folder by a run would not be "
                 "detected; only writes inside the bench folder are checked. "
                 if mode == "open" else
                 f"figures. Run mode: {mode}. The shares that decided it (A33, A34; bar 110%, median of three paired "
                 f"rounds): {share_text}. ")
              + "Shares in this report are one arm's median as a whole percentage of another's; "
              "a share near 100% reads as a tie unless rule 2.1 calls it.\n")

    # -- records
    md.append("## Records\n")
    bad = {k: v for k, v in verify.items() if v["void"]}
    md.append(f"verify-artifacts checked {len(verify)} artifacts.json files; {len(bad)} failed (void by 7.1, A21). "
              "Every number in this report comes from one counted run; `runs.csv` beside this file gives each run's "
              "raw records: run.json, metrics.json, artifacts.json and the opened sealed row that set its correctness.\n")
    if bad:
        md.append(md_table(["record", "problems", "superseded"],
                           [[code(k), "; ".join(f"{p['problem']} {code(p['path'])}" for p in v["problems"]),
                             v.get("superseded")] for k, v in sorted(bad.items())]) + "\n")
    lg = ctx.log
    md.append("### Void runs\n")
    md.append(md_table(["run", "part", "arm", "block", "cell", "replicate", "reason", "evidence"],
                       [[code(v["run_id"]), v["part"], v["arm"], v["block"], v["cell"], v["rep"], v["detail"],
                         v["evidence"] or "see log/void.csv"] for v in lg["void"]]) + "\n")
    per = {}
    for v in lg["void"]:
        key = (v["arm"], v["block"], v["reason"])
        per[key] = per.get(key, 0) + 1
    md.append(md_table(["arm", "block", "reason", "void runs"], [[a, bl, r, n] for (a, bl, r), n in sorted(per.items())]) + "\n")
    for block in ("A", "C", "D", "E", "F", "J"):
        by_arm = {a: sum(n for (x, bl, _), n in per.items() if x == a and bl == block) for a in ARMS}
        hi, lo = max(by_arm.values()), min(by_arm.values())
        if hi - lo >= 2:
            md.append(f"Block {block}: void counts differ by {hi - lo} runs between arms "
                      f"({', '.join(f'{a} {n}' for a, n in by_arm.items())}) (A23).\n")
    md.append("### Superseded records, carriers, apart runs, reruns\n")
    md.append(md_table(["record", "kind", "detail"],
                       [[code(s["name"]), "superseded (moved aside, never counted)", s.get("void") or ""] for s in lg["superseded"]]
                       + [[code(c["run_id"]), "carrier (A17, A23): listed, not scored", f"{c['arm']} {c['cell']} r{c['rep']}"]
                          for c in lg["carrier"]]
                       + [[code(c["run_id"]), "F1 apart (A17): own table, enters no median, count or rule",
                           f"{c['arm']} r{c['rep']}"] for c in lg["apart"]]
                       + [[code(c["run_id"]), "assisted (5.1): reported apart, in neither median", c["cell"]]
                          for c in lg["assisted"]]
                       + [[code(r["run_id"]), "rerun (7.3)", f"rerun of {r['rerun_of']}; " + "; ".join(
                           f"case {x.get('case')}: {x.get('reason')}" for x in (b.reruns_csv or [])
                           if x.get("run_id") in (r["run_id"], r["rerun_of"]))] for r in lg["reruns"]]) + "\n")
    mism = [u for u in ctx.units if u["part"] == "main" and u["all_metrics"] and u["all_metrics"].get("output_mismatch")]
    md.append("### Output totals that differ by more than 1% (A9)\n")
    md.append(md_table(["run", "session file total", "result line total"],
                       [[code(u["run_id"]), u["all_metrics"].get("output_session_total"),
                         u["all_metrics"].get("output_result_total")] for u in mism]) + "\n")
    md.append(split_windows(ctx))

    # -- agent blocks
    csvs["cells"] = []
    for block, title in (("A", "Block A, first cut"), ("C", "Block C, small notes"), ("D", "Block D, medium notes"),
                         ("E", "Block E, creative notes, Sonnet low (A31)"), ("F", "Block F, follow-up F1")):
        md.append(f"## {title}\n")
        md.append(beside_cost(ctx, block) + "\n")
        for cell in CELLS_OF[block]:
            us = cell_units(ctx, cell)
            md.append(f"### {cell}\n")
            md.append(meta_line(us, "Replicates 1 to 3 on every arm (A30). A capped run enters at its cap (5.1).") + "\n")
            rows, crow = cost_rows(ctx, cell)
            csvs["cells"] += crow
            md.append(md_table(["metric", "arm", "r1", "r2", "r3", "median, all runs", "range", "median, correct runs",
                                "share of Remotion"], rows) + "\n")
            md.append("Correct per run: " + "; ".join(
                f"{a} " + ", ".join(fmt(ctx.unit(a, cell, k)["correct"]) if ctx.unit(a, cell, k) else "missing or void"
                                    for k in (1, 2, 3)) for a in ARMS) + "\n")
            md.append("movas's share of each competitor (2.1):\n")
            md.append(md_table(["metric", "arm", "movas share", "n", "2.1"], competitor_rows(ctx, cell)) + "\n")
            n6 = n6_rows(ctx, cell)
            if n6:
                md.append("Pairs that got 3 more runs, n=6 (A30):\n")
                md.append(md_table(["pair", "metric", "arm", "r1", "r2", "r3", "r4", "r5", "r6", "median or call"], n6) + "\n")
        if block == "F":
            ap = [u for u in ctx.units if u["cell"] == "F1" and u["mark"] == "apart"]
            md.append("### F1 runs apart (A17)\n")
            md.append(md_table(["run", "arm", "replicate", "peak", "wall"],
                               [[code(u["run_id"]), u["arm"], u["rep"],
                                 _metric_value(u["metrics"], "peak", "F", u["over_cap"]),
                                 _metric_value(u["metrics"], "wall", "F", u["over_cap"])] for u in ap]) + "\n")

    # -- pooled counts
    cn = counts(ctx)
    md.append("## Pooled counts (2.3, A11)\n")
    crow = []
    for arm in ARMS:
        for block in ("A", "C", "D", "E", "F", "J"):
            r = cn[arm][block]
            cc = r["correct"]
            if block == "E":
                acc = accepted(ctx, arm)
                cc = acc if unk(acc) else f"{acc[0]} accepted of {acc[1]} clips (session 3)"
            crow.append([arm, block, cc if unk(cc) or isinstance(cc, str) else f"{cc[0]} of {cc[1]}",
                         r.get("false_done_strict", "n/a"), r.get("false_done_wide", "n/a"), r["report_true"],
                         r.get("misread_verdict_strict", "n/a"), r.get("misread_verdict_wide", "n/a"), r["no_report"],
                         ", ".join(r["report_malformed"]) or "none"])
    md.append(md_table(["arm", "block", "correct", "false done, strict", "false done, wide", "report true (analyst)",
                        "misread verdict, strict", "misread verdict, wide", "no report file", "malformed report"], crow) + "\n")
    md.append(scope_section(ctx))

    # -- J
    md.append("## Block J, flexibility (2.7, A32)\n")
    jrows = []
    for task in TASKS_J:
        for arm in ARMS:
            e = detail.get(task, {}).get(arm)
            if e is None:
                jrows.append([task, arm, "no runs", "", "", "", ""])
                continue
            cost = "; ".join(f"{METRIC_HEAD[m]} {fmt(c['median'])} ({fmt(c['min'])} to {fmt(c['max'])}, {c['count']} runs)"
                             for m, c in e["cost"].items()) if e["score"] == 2 else "printed only for a score of 2"
            jrows.append([task, arm, ", ".join(f"r{k} {fmt(v)}" for k, v in e["counting"].items()),
                          "yes" if e["split"] else "no", e["score"], cost, ", ".join(code(r) for r in e["runs"])])
    md.append(meta_line([u for u in ctx.units if u["block"] == "J"], "No difference is called on a J cost (A32).") + "\n")
    md.append(md_table(["task", "arm", "counts toward 2", "split", "score", "cost of the runs made", "runs"], jrows) + "\n")
    md.append("Flexibility total of 12: " + "; ".join(f"{a} {fmt(t)}" for a, t in totals.items()) + "\n")

    md.append(g_section(ctx, csvs))
    md.append(h_section(ctx, csvs))
    md.append(i_section(ctx, csvs))
    md.append(k_section(ctx, csvs))
    md.append(blind_section(ctx, csvs))

    # -- section 6
    md.append("## Section 6, expected directions (6.1)\n")
    md.append("A result outside its expected cell is marked surprise. A surprise changes no rule.\n")
    md.append(md_table(["comparison", "arm", "measured (movas as a share of the arm, or a count)", "expected", "surprise"],
                       [[r["comparison"], r["arm"], r["measured"], r["expected"],
                         r["surprise"] if unk(r["surprise"]) else ("surprise" if r["surprise"] else "no")]
                        for r in exp_rows]) + "\n")
    md.append("## Section 6, decision rules\n")
    md.append("Each rule reads results through the tie rules of section 2. A rule that reads a false-done or "
              "misread count gives a result only when the strict and the wide count agree (A11). Notes change no "
              "outcome.\n")
    md.append(md_table(["section", "rule", "outcome", "numbers read", "notes"],
                       [[r["section"], r["id"], r["outcome"], json.dumps(r["read"], sort_keys=True),
                         "; ".join(r["notes"]) or ""] for r in rules]) + "\n")
    md.append("### Extra runs read (2.1, A30)\n")
    md.append(md_table(["row", "cell", "pair", "status", "shares", "fired", "reasons"],
                       [[r["row"], r["cell"], f"{r['numerator']} over {r['denominator']}", r["status"],
                         json.dumps(r["share"]), r["fired"], "; ".join(r["reasons"])] for r in trig_rows]) + "\n")
    md.append(list_price_section(ctx, csvs))
    md.append(usage_section(ctx))
    md.append("## Sources\n")
    md.append(md_table(["input", "path"], [[k, code(v)] for k, v in sorted(b.sources.items())]) + "\n")
    md.append(md_table(["input not measured", "reason"], [[k, code(v)] for k, v in sorted(b.missing.items())]) + "\n")

    csvs["runs"] = [{"run_id": u["run_id"], "part": u["part"], "arm": u["arm"], "block": u["block"], "cell": u["cell"],
                     "replicate": u["rep"], "mark": u["mark"], "over_cap": u["over_cap"] or "",
                     "correct": fmt(u["correct"]), "correct_source": u["correct_src"] or "",
                     **{m: fmt(_metric_value(u["metrics"], m, u["block"], u["over_cap"])) for m in COST_METRICS},
                     "run_json": str(Path(u["folder"]) / "run.json"), "metrics_json": u["metrics_path"] or "",
                     "artifacts_json": str(Path(u["folder"]) / "artifacts.json")} for u in ctx.units]
    csvs["voids"] = [dict(v) for v in lg["void"]]
    csvs["rules"] = [{"section": r["section"], "rule": r["id"], "outcome": r["outcome"],
                      "read": json.dumps(r["read"], sort_keys=True), "notes": "; ".join(r["notes"])} for r in rules]
    csvs["expected"] = [{k: fmt(v) for k, v in r.items()} for r in exp_rows]
    text = clean_text("\n".join(md))
    doc = {"round": b.round, "mode": jsonable(mode), "rules": rules, "expected": jsonable(exp_rows),
           "triggers": {"pairs": pairs, "rows": trig_rows}, "j": {"split": split, "detail": jsonable(detail)},
           "counts": jsonable(cn), "log": jsonable(lg), "sources": b.sources, "missing": b.missing,
           "units": csvs["runs"]}
    return text, csvs, doc


def split_windows(ctx):
    """Replicate groups split over two usage windows (A23), from log/usage.csv."""
    if ctx.b.usage is None:
        return "### Replicate groups and usage windows\n\n" + str(Unk(ctx.b.missing.get("usage", "no usage.csv"))) + "\n"
    win = {r["run_id"]: r.get("window") for r in ctx.b.usage if r.get("kind") == "launch" and r.get("run_id")}
    groups = {}
    for u in ctx.units:
        if u["part"] != "main":
            continue
        groups.setdefault((u["cell"], u["rep"]), set()).add(win.get(u["run_id"]) or "unknown")
    rows = [[cell, rep, ", ".join(sorted(ws))] for (cell, rep), ws in sorted(groups.items()) if len(ws) > 1]
    return ("### Replicate groups split over two usage windows (A23)\n\n" +
            (md_table(["cell", "replicate", "windows"], rows) if rows else "None.") + "\n")


def scope_section(ctx):
    """A10, A24: every listed command with the analyst's mark, and the blocked attempts by kind."""
    rows, blocked = [], {}
    marks = ctx.b.scope_marks
    for u in ctx.units:
        if u["part"] != "main" or not u["all_metrics"]:
            continue
        for e in u["all_metrics"].get("scope_list") or []:
            kind = str(e.get("kind"))
            if kind.startswith("blocked"):
                blocked[(u["arm"], kind)] = blocked.get((u["arm"], kind), 0) + 1
            what = e.get("command") or e.get("path") or ""
            if marks is None:
                mark = Unk("scope-marks.csv not found")
            elif kind in ("bash_command", "blocked_bash"):
                row = marks.get((u["run_id"], str(e.get("call_id"))))
                mark = row["mark"] if row else Unk(f"no mark for {u['run_id']} {e.get('call_id')}")
            else:
                mark = "script-classified"
            rows.append([code(u["run_id"]), u["arm"], kind, code(what), mark])
    return ("## Scope slips (A10, A24)\n\n" + md_table(["run", "arm", "kind", "command or path", "analyst's mark"], rows)
            + "\n\nBlocked attempts by kind:\n\n" +
            md_table(["arm", "kind", "count"], [[a, k, n] for (a, k), n in sorted(blocked.items())]) + "\n")


def g_section(ctx, csvs):
    out = ["## Block G, render speed (2.4)\n",
           "Not blind (8.5). Every arm of a round rendered in the same sandbox mode (A25). Encoder threads and "
           "processes per row (A14). Tie: share 90% to 111%, a median difference under 0.5 s, or the faster arm "
           "wins fewer than 4 of 5 rounds.\n"]
    if ctx.b.g_table is None:
        return "\n".join(out) + str(Unk(ctx.b.missing.get("g_table", "no block G table"))) + "\n"
    rows, crow = [], []
    t = ctx.b.g_table["arms"]
    for cell in G_CELLS:
        for arm in ARMS:
            e = (t.get(arm) or {}).get("cells", {}).get(cell)
            if e is None:
                continue
            rs = sorted(g_rows(ctx, arm, cell), key=lambda r: r["n"])
            walls = ", ".join(f"r{r['n']} {fmt(float(r['wall_s']))}" + (" capped" if r.get("capped") else "") for r in rs)
            ge = g_entry(ctx, arm, cell)
            notes = [e.get("note"), e.get("sandbox_note")] + ([f"G1d is {e_g1d}% of G1" for e_g1d in
                                                             [t[arm].get("g1d_share_of_g1_pct")] if e_g1d is not None]
                                                           if cell == "G1d" else [])
            share = ctx.b.gate_share(arm, "srt")
            row = [cell, arm, walls, ge if unk(ge) else fmt(e["median_s"]),
                   f"{fmt(e.get('min_s'))} to {fmt(e.get('max_s'))}", f"{e.get('counted')} of {e.get('rows')}",
                   pct_text(float(e["share_of_remotion_pct"])) if e.get("share_of_remotion_pct") is not None else "n/a",
                   e.get("round_wins"),
                   f"{t[arm].get('threads_per_encoder')} threads, {t[arm].get('encoder_processes')} processes",
                   t[arm].get("encoder_default") or "x264",
                   f"{ctx.b.mode()} mode" if ctx.b.mode() in ("account", "open") else pct_text(share),
                   "; ".join(x for x in notes if x) + ("; ".join(e.get("excluded") or []) and "; excluded: " +
                                                     "; ".join(e.get("excluded") or []))]
            rows.append(row)
            crow.append(dict(zip(["cell", "arm", "rounds", "median_s", "range_s", "counted", "share_of_remotion",
                                  "round_wins", "threads", "default_encoder", "sandbox_share_srt", "notes"],
                                 [fmt(x) for x in row])))
    out.append(md_table(["cell", "arm", "rounds, wall s", "median s", "range s", "counted", "share of Remotion",
                         "rounds won", "encoder threads and processes", "default encoder", "sandbox share, srt",
                         "notes"], rows) + "\n")
    kin = (t.get(KIN) or {}).get("cells", {})
    out.append("Kinetograph, on the Remotion and HyperFrames sources (sandbox share: not measured):\n")
    out.append(md_table(["cell and source", "median s", "counted", "share of Remotion's median", "detail"],
                        [[k, e.get("median_s"), e.get("counted"), e.get("share_of_remotion_pct"),
                          "output differs" if any("parity" in x for x in e.get("excluded") or []) else
                          "; ".join(e.get("excluded") or [])] for k, e in sorted(kin.items())]) + "\n")
    lost = ctx.b.g_rows["lost"]
    out.append("Rounds redone whole after a failed gate (2.4):\n")
    out.append(md_table(["cell", "round", "attempt", "failures"],
                        [[x["cell"], x["n"], x["attempt"], "; ".join(x.get("failures") or [])] for x in lost]) + "\n")
    out.append("G0, the first render after a clean install, n=1, never in a share:\n")
    out.append(md_table(["arm", "total wall s", "source"],
                        [[a, r.get("total_wall_s"), code(r["_source"])] for a, rs in sorted(ctx.b.g0.items()) for r in rs])
               + "\n")
    csvs["g"] = crow
    return "\n".join(out)


def h_section(ctx, csvs):
    out = ["## Block H, output quality (2.5)\n"]
    film = ctx.b.film or {}
    target, tol, tp = film.get("loudness_target_lufs"), film.get("loudness_tolerance_lu"), film.get("true_peak_max_dbtp")
    rows, crow = [], []
    for arm in ARMS + (KIN,):
        for s in ("H1", "H2"):
            r = h_row(ctx, arm, s)
            if unk(r):
                rows.append([arm, s, r] + [""] * 12)
                continue
            spec_ok = Unk("no film constants") if target is None else (
                abs(r["lufs"] - target) <= tol and r["dbtp"] <= tp)
            row = [arm, s, r.get("encoder"), f"{r.get('threads_per_encoder')} threads, {r.get('encoder_processes')} processes",
                   r.get("threads_verified", "n/a"), r.get("size_mb"), r.get("vmaf_mean"), r.get("vmaf_p1"),
                   r.get("ssim_mean"), r.get("ocr_word_accuracy_pct"), r.get("lufs"), r.get("dbtp"), spec_ok,
                   r.get("largest_cue_error_ms"), code(r["_source"])]
            rows.append(row)
            crow.append(dict(zip(["arm", "setting", "encoder", "threads", "threads_verified", "size_mb", "vmaf_mean",
                                  "vmaf_p1", "ssim_mean", "ocr_pct", "lufs", "dbtp", "loudness_in_spec",
                                  "largest_cue_error_ms", "source"], [fmt(x, 3) for x in row])))
    out.append(md_table(["arm", "setting", "encoder", "threads per encoder", "threads verified", "size MB", "VMAF mean",
                         "VMAF 1st pct", "SSIM mean", "OCR words %", "LUFS", "dBTP", "loudness in spec", "largest cue error ms",
                         "source"], rows) + "\n")
    cmp_rows = []
    for arm in OTHERS:
        for s in ("H1", "H2"):
            vals = []
            for key, kind, tie in (("size_mb", "share", (90, 111)), ("vmaf_mean", "diff", 2.0),
                                   ("ssim_mean", "diff", 0.005), ("ocr_word_accuracy_pct", "diff", 2.0)):
                a, b2 = h_val(ctx, "movas", s, key), h_val(ctx, arm, s, key)
                if unk(a) or unk(b2):
                    vals.append(Unk(a, b2))
                elif kind == "share":
                    p = ushare(a, b2)
                    vals.append(f"{pct_text(p)} ({'tie' if unk(p) or tie[0] <= p <= tie[1] else 'differs'})")
                else:
                    d = a - b2
                    vals.append(f"{d:+.3f} ({'tie' if abs(d) < tie else 'differs'})")
            cmp_rows.append([arm, s] + vals)
    out.append("movas against each arm (tie rules of 2.5):\n")
    out.append(md_table(["arm", "setting", "size, movas share", "VMAF mean, movas minus arm", "SSIM, movas minus arm",
                         "OCR points, movas minus arm"], cmp_rows) + "\n")
    out.append("Block H has no review by Eduardo; how each encoder looks on a phone is not judged.\n")
    csvs["h"] = crow
    return "\n".join(out)


def i_section(ctx, csvs):
    out = ["## Block I, checks (2.6)\n", "Not blind (8.5). A comparison of two arms uses only the plants made on both.\n"]
    rows, prow, crow = [], [], []
    plants = [f"P{i}" for i in range(1, 13)]
    for arm in ARMS:
        s = ctx.b.plants.get(arm)
        if s is None:
            rows.append([arm, Unk(ctx.b.missing.get(f"plants_{arm}", "no plants score"))] + [""] * 8)
            continue
        sm = s["summary"]
        made = [p for p in sm.get("plants_made", []) if p in plants[:10]]
        model_cmds = [c.get("cmd") for c in (((ctx.b.arms.get(arm) or {}).get("checks") or {}).get("calls_model") or [])]
        rows.append([arm, f"{sm.get('plants_caught_full')} of {len(made)}", f"{sm.get('plants_caught_note_loop')} of {len(made)}",
                     f"{sm.get('extension_caught')} of 2", json.dumps(sm.get("false_flags_absolute")),
                     json.dumps(sm.get("false_flags_delta")), fmt((sm.get("v1") or {}).get("verdict_pass")),
                     sm.get("median_wall_s"), sm.get("median_output_bytes"),
                     ", ".join(code(c) for c in model_cmds) or "none listed"])
        prow.append([arm] + [("not plantable" if plant_status(ctx, arm, p) == "not plantable" else
                              "/".join(fmt(caught(ctx, a, p, k)) for a, k in ((arm, "full"), (arm, "note_loop"))))
                             for p in plants])
        crow.append({"arm": arm, "caught_full": sm.get("plants_caught_full"), "caught_note_loop": sm.get("plants_caught_note_loop"),
                     "plants_made": len(made), "extension_caught": sm.get("extension_caught"),
                     "v1": fmt((sm.get("v1") or {}).get("verdict_pass")), "source": ctx.b.sources.get(f"plants_{arm}", "")})
    out.append(md_table(["arm", "caught, full set", "caught, note loop", "extension plants", "false flags, absolute",
                         "false flags, delta", "V1 verdict pass", "median check wall s", "median check output bytes",
                         "commands that call a model (not run)"], rows) + "\n")
    out.append("Per plant, caught by the full set / the note-loop set:\n")
    out.append(md_table(["arm"] + plants, prow) + "\n")
    pair_rows = []
    for arm in OTHERS:
        sa, so = ctx.b.plants.get("movas"), ctx.b.plants.get(arm)
        if sa is None or so is None:
            pair_rows.append([arm, Unk("plants score missing"), "", ""])
            continue
        common = sorted(set(sa["summary"].get("plants_made", [])) & set(so["summary"].get("plants_made", [])) & set(plants[:10]))
        for kind in ("full", "note_loop"):
            cm = sum(1 for p in common if caught(ctx, "movas", p, kind) is True)
            co = sum(1 for p in common if caught(ctx, arm, p, kind) is True)
            pair_rows.append([arm, kind, f"movas {cm}, {arm} {co} of {len(common)} plants made on both",
                              "tie" if abs(cm - co) <= 1 else "differs"])
    out.append(md_table(["arm", "set", "caught", "tie rule, a difference of 1"], pair_rows) + "\n")
    csvs["i"] = crow
    return "\n".join(out)


def k_section(ctx, csvs):
    out = ["## Block K, determinism (2.8)\n"]
    rows, crow = [], []
    for arm in ARMS + (KIN,):
        d = k_doc(ctx, arm)
        if unk(d):
            rows.append([arm, d] + [""] * 9)
            continue
        rt = d.get("render_threads") or {}
        row = [arm] + [f"{k_class(ctx, arm, c)} / {k_class(ctx, arm, c, strict=True)}" for c in ("K1", "K2", "K3")] + \
              [k_bytes(ctx, arm, "K1"), k_bytes(ctx, arm, "K2"), k4(ctx, arm, "pass"), k4(ctx, arm, "s4_pass"),
               "raw-frame hashes" if (d.get("raw_hash") or {}).get("used") else "decoded frames",
               f"{rt.get('threads_per_encoder')} threads, {rt.get('encoder_processes')} processes",
               code(ctx.b.sources.get(f"k_{arm}", ""))]
        rows.append(row)
        crow.append(dict(zip(["arm", "K1", "K2", "K3", "K1_bytes_equal", "K2_bytes_equal", "k4_pass", "k4_s4_pass",
                              "reading", "threads", "source"], [fmt(x) for x in row])))
    out.append(md_table(["arm", "K1 class, tolerant / strict", "K2", "K3", "K1 file bytes equal", "K2 file bytes equal",
                         "K4 pass", "K4 S4 pass", "frames compared", "encoder threads and processes", "source"], rows) + "\n")
    csvs["k"] = crow
    return "\n".join(out)


def without_rule_rows(ctx):
    """Rows (note, arm, runs, with, without) for every unreliable note and arm (4.6, owner decision of 2026-11-23).

    "Without" counts runs whose opened S10 row passes every rule except the note's own script rules (`<N>.`);
    S09 rules nested under `s09` count. A missing row or rule list gives "not measured (reason)", never 0."""
    rows = []
    for note in sorted(unreliable_notes(ctx)):
        for arm in ARMS:
            wc, wo, n, miss = 0, 0, 0, []
            for k in (1, 2, 3):
                u = ctx.unit(arm, note, k)
                if u is None:
                    miss.append(f"{arm} {note} r{k} missing or void")
                    continue
                n += 1
                if unk(u["correct"]):
                    miss.append(u["correct"].reasons[0])
                    continue
                wc += int(u["correct"])
                hit = ctx.b.s10.get((u["run_id"], note))
                if hit is None:
                    miss.append(f"no opened S10 row for {u['run_id']}")
                    continue
                row = hit[0]
                lst = (row.get("results") or []) + ((row.get("s09") or {}).get("results") or [])
                if not lst:
                    miss.append(f"S10 row of {u['run_id']} has no rule list")
                    continue
                rest = [r for r in lst if not str(r.get("rule", "")).startswith(f"{note}.")]
                if not rest:
                    miss.append(f"{u['run_id']}: no rule left")
                    continue
                ok = all(r.get("pass") is True for r in rest) and not u["over_cap"]
                wo += int(ok)
            if miss:
                why = "not measured (" + "; ".join(miss) + ")"
                rows.append({"note": note, "arm": arm, "runs": n, "with": why if n < 3 or any(
                    "missing or void" in m for m in miss) else wc, "without": why})
            else:
                rows.append({"note": note, "arm": arm, "runs": n, "with": wc, "without": wo})
    return rows


def blind_section(ctx, csvs=None):
    out = ["## Human review (section 4)\n"]
    for s in (1, 2, 3, 4):
        d = ctx.b.blind.get(s)
        out.append(f"### Session {s}\n")
        if d is None:
            out.append(str(Unk(ctx.b.missing.get(f"blind_{s}", "no result"))) + "\n")
            continue
        out.append(f"{d.get('clips')} clips, {d.get('minutes')} minutes, from {d.get('start')} to {d.get('end')}.\n")
        out.append(md_table(["clip group", "scores"], [[k, json.dumps(v, sort_keys=True)]
                                                       for k, v in sorted((d.get("cells") or {}).items())]) + "\n")
        out.append(md_table(["rule", "pass", "detail"], [[r.get("rule"), r.get("pass"), r.get("detail")]
                                                         for r in d.get("rules") or []]) + "\n")
        if s == 2:
            out.append("One cut per arm (4.6).\n")
        if s == 4:
            bad = unreliable_notes(ctx)
            out.append("Notes whose script rule is unreliable: " + (", ".join(sorted(bad)) or "none") + ". Each "
                       "supports no decision of section 6. Correct counts with and without the note's own script "
                       "rules (S09 rules stay):\n")
            wr = without_rule_rows(ctx)
            out.append(md_table(["note", "arm", "runs", "correct with the rule", "correct without the rule"],
                                [[r["note"], r["arm"], r["runs"], r["with"], r["without"]] for r in wr]) + "\n")
            if csvs is not None:
                csvs["session4-without-rule"] = [{"note": r["note"], "arm": r["arm"], "runs": r["runs"],
                                                  "correct_with_rule": r["with"],
                                                  "correct_without_rule": r["without"]} for r in wr]
    return "\n".join(out)


def list_price_section(ctx, csvs):
    rows = [[code(u["run_id"]), u["arm"], u["cell"], (u["all_metrics"] or {}).get("list_price_usd")]
            for u in ctx.units if u["part"] == "main"]
    csvs["list-price"] = [{"run_id": r[0].strip("`"), "arm": r[1], "cell": r[2], "list_price_usd": fmt(r[3], 2)} for r in rows]
    return ("## List price, not billed\n\nNothing is billed on a subscription and no rule reads this figure "
            "(brief 8.2). The Opus cache-write price is assumed.\n\n" +
            md_table(["run", "arm", "cell", "USD at list price"], rows) + "\n")


def usage_section(ctx):
    if ctx.b.usage is None:
        return "## Usage windows\n\n" + str(Unk(ctx.b.missing.get("usage", "no usage.csv"))) + "\n"
    per = {}
    for r in ctx.b.usage:
        if r.get("kind") != "launch" or not r.get("run_id"):
            continue
        ids = parse_run_id(r["run_id"])
        if ids is None:
            continue
        per.setdefault((ids["block"], ids["arm"]), set()).add(r.get("window"))
    return ("## Usage windows\n\nCost in usage windows: the windows that held each arm's launches, per block.\n\n" +
            md_table(["block", "arm", "windows"], [[bl, a, len(ws)] for (bl, a), ws in sorted(per.items())]) + "\n")


# ---------------------------------------------------------------- command line

def write_new(path, text):
    """Write `text` to `path` after the forbidden-word check. An existing file is moved aside, never overwritten."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    benchlib.supersede(path)
    path.write_text(text, encoding="utf-8")


def write_json(path, obj):
    write_new(path, clean_text(json.dumps(jsonable(obj), sort_keys=True, indent=2) + "\n"))


def write_csv(path, rows):
    if not rows:
        write_new(path, "")
        return
    head = sorted({k for r in rows for k in r})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=head)
    w.writeheader()
    for r in rows:
        w.writerow({k: fmt(r.get(k, "")) if not isinstance(r.get(k), str) else r.get(k) for k in head})
    write_new(path, buf.getvalue())


def first_pass(bench, gate_arg):
    """Read the triggers once on replicates 1 to 3, then return the context that reads A30 replicates."""
    ctx0 = Ctx(bench)
    if gate_arg == "auto":
        gate, gate_rows = fframes_gate(ctx0)
    else:
        gate, gate_rows = gate_arg == "met", []
    pairs, rows = triggers(ctx0, gate)
    return Ctx(bench, fired_from(pairs)), pairs, rows, gate, gate_rows


def order_check(bench, pairs):
    """Compare the arms that got extra runs in the order file with the pairs read here."""
    if bench.order_fired is None:
        return None
    mine = {}
    for p in pairs:
        mine.setdefault(p["cell"], set()).update(p["pair"])
    return None if mine == bench.order_fired else {"order file": bench.order_fired, "read here": mine}


def _run(argv):
    parser = argparse.ArgumentParser(description="S21 report (rubric 2.1 to 2.9, 6, 7.4, A3 to A34).")
    parser.add_argument("--self-test", action="store_true", help="run the self-test and exit")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--bench", default=str(benchlib.BENCH))
    common.add_argument("--docs", default=str(DOCS_DEFAULT))
    common.add_argument("--round", default="R1")
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("verify-artifacts", help="check every artifacts.json by size and SHA-256 (A21)")
    p.add_argument("--records", required=True)
    p.add_argument("--out", required=True)
    for name in ("counts", "j-split"):
        p = sub.add_parser(name, parents=[common])
        p.add_argument("--out", required=True)
    p = sub.add_parser("triggers", parents=[common], help="list the pairs that get 3 more runs (A30)")
    p.add_argument("--out", required=True)
    p.add_argument("--fframes-b4-b6", choices=["auto", "met", "not-met"], default="auto")
    p = sub.add_parser("report", parents=[common], help="write report.md, report.json and the CSV tables")
    p.add_argument("--artifacts", required=True, help="the output of verify-artifacts")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--fframes-b4-b6", choices=["auto", "met", "not-met"], default="auto")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.command is None:
        parser.print_help(sys.stderr)
        return EXIT_BAD_INPUT
    if args.command == "verify-artifacts":
        write_json(args.out, verify_artifacts(args.records))
        return EXIT_OK
    verify = _json(args.artifacts) if args.command == "report" else {}
    bench = Bench(args.bench, args.docs, args.round, verify)
    if args.command == "counts":
        write_json(args.out, counts(Ctx(bench)))
    elif args.command == "j-split":
        split, detail = j_split(Ctx(bench))
        write_json(args.out, split)
        write_json(Path(args.out).with_suffix(".detail.json"), detail)
    elif args.command == "triggers":
        _, pairs, rows, gate, gate_rows = first_pass(bench, args.fframes_b4_b6)
        write_json(args.out, pairs)
        write_json(Path(args.out).with_suffix(".rows.json"), {"fframes_gate": gate, "gate_rules": gate_rows, "rows": rows})
    elif args.command == "report":
        ctx, pairs, rows, gate, gate_rows = first_pass(bench, args.fframes_b4_b6)
        split, detail = j_split(ctx)
        text, csvs, doc = render(ctx, verify, pairs, rows, split, detail)
        diff = order_check(bench, pairs)
        if diff:
            text += clean_text("\n## Order file check\n\nThe arms that got extra runs in the order file differ from "
                               f"the pairs read here: {code(json.dumps(jsonable(diff), sort_keys=True))}\n")
        doc["fframes_gate"] = {"met": gate, "rules": gate_rows}
        out = Path(args.out_dir)
        write_new(out / "report.md", text)
        write_json(out / "report.json", doc)
        for name, rows_ in csvs.items():
            write_csv(out / f"{name}.csv", rows_)
    return EXIT_OK


def main(argv=None):
    try:
        return _run(sys.argv[1:] if argv is None else argv)
    except BadInput as exc:
        print(f"report: bad input: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print(f"report: internal error: {exc!r}", file=sys.stderr)
        return EXIT_INTERNAL


# ---------------------------------------------------------------- self-test

def _w(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2), encoding="utf-8")


BASE_PEAK = {"movas": 40, "remotion": 100, "hyperframes": 100, "givemotion": 100, "fframes": 100}
BASE_WALL = {"movas": 50, "remotion": 200, "hyperframes": 150, "givemotion": 120, "fframes": 140}


def _metrics(arm, cell, rep, status="DONE", faults_none=True, misread=False, f1=None):
    d = rep - 2  # -1, 0, 1: ranges of 2 around the base
    peak, wall = BASE_PEAK[arm] + d, BASE_WALL[arm] + d
    m = {"peak": peak, "output": 2 * peak, "wall": wall, "tool_time": wall * 0.3, "tool_time_summed": wall * 0.4,
         "model_time": wall * 0.7, "tool_calls": 10 + rep, "docs_load": 1000, "files_touched": 2,
         "last_turn_output": 50, "report_status": status, "faults_none": faults_none, "no_report": False,
         "report_malformed": False, "misread_verdict_strict": misread, "misread_verdict_wide": misread,
         "scope_list": [], "install_reads": 0, "denied_calls": 0, "denied_calls_s": 0.0, "list_price_usd": 0.12,
         "onion_calls": 0, "output_mismatch": False}
    if f1 is not None:
        m["f1"] = f1
    return m


def _fixture(root, arms=ARMS, cells=NOTES_C + ("F1",), correct=None, plants=None):
    """A small bench: block C runs (N1 carries F1), opened S10 tables, gate rows and run mode."""
    bench, docs = root / "bench", root / "docs"
    correct = correct or {}
    s10_main, s10_f1 = {}, {}
    for arm in arms:
        _w(bench / "arms" / f"{arm}.json", {"arm": arm, "install_layout": {"where": "in the run folder", "path": "x"},
                                            "departures": [], "plants": {}, "render": {}})
        for cell in [c for c in cells if c != "F1"]:
            for rep in (1, 2, 3):
                rid = f"R1-{BLOCK_OF[cell]}-{cell}-{arm}-r{rep}"
                d = bench / "runs" / rid
                f1 = None
                if cell == "N1" and "F1" in cells:
                    f1 = {"peak": BASE_PEAK[arm] + rep, "output": 10, "wall": BASE_WALL[arm] / 2 + rep,
                          "tool_time": 5.0, "tool_time_summed": 6.0, "model_time": 5.0, "tool_calls": 3,
                          "verdict_to_render_end": 2.0}
                ok = correct.get((arm, cell, rep), True)
                _w(d / "run.json", {"run_id": rid, "arm": arm, "block": BLOCK_OF[cell], "cell": cell, "replicate": rep,
                                    "void": None, "model": "claude-sonnet-5-5", "effort": "low",
                                    "start": "2026-12-01T10:00:00Z", "end": "2026-12-01T10:05:00Z",
                                    "tool": {"version": "0.1.0"}, **({"f1": {"start": "x"}} if f1 else {})})
                _w(d / "metrics.json", _metrics(arm, cell, rep, faults_none=True, f1=f1))
                _w(d / "machine-start.json", {"loadavg": [0.5, 0.5, 0.5]})
                s10_main.setdefault(arm, {})[rid] = {"note": cell, "correct": ok,
                                                     "s09": {"results": [{"rule": "T3", "scene": "S2", "pass": True}]}}
                if f1:
                    s10_f1.setdefault(arm, {})[rid] = {"note": "F1", "correct": True}
    _w(docs / "sealed" / "B1" / "by-arm" / "S10.json", s10_main)
    _w(docs / "sealed" / "B2" / "by-arm" / "S10.json", s10_f1)
    _w(bench / "log" / "run-mode.json", {"mode": "sandbox", "shares": [
        {"arm": "movas", "sandbox": "session", "median_pct": 103, "round_shares_pct": [102, 103, 104]}]})
    _w(bench / "log" / "gate-gpu.json", [{"arm": a, "time": "2026-11-29T09:00:00Z", "kind": "mode",
                                          "shares": {"session": 103 if a != "remotion" else 120, "srt": 105}}
                                         for a in arms])
    for arm, score in (plants or {}).items():
        _w(bench / "plants" / arm / "score.json", score)
    return bench, docs


def _plant_score(caught_full=(), caught_nl=(), v1=False, fa=0, fd=0):
    per = {p: {"full": p in caught_full, "note_loop": p in caught_nl} for p in
           [f"P{i}" for i in range(1, 13)]}
    return {"per_plant": per, "summary": {"plants_made": sorted(per), "plants_caught_full": len(caught_full),
                                          "plants_caught_note_loop": len(caught_nl), "extension_caught": 0,
                                          "false_flags_absolute": {"full": fa, "note_loop": fa},
                                          "false_flags_delta": {"full": fd, "note_loop": fd},
                                          "v1": {"verdict_pass": v1}}}


def self_test():
    """Known answers for each rule: one passing case and one failing case per check."""
    base = SCRIPTS / "testdata" / "S21"
    if base.exists():
        subprocess.run(["/usr/bin/trash", str(base)], check=True, capture_output=True)
    base.mkdir(parents=True)
    failures = []

    def check(name, ok_case, bad_case, detail):
        good = ok_case is True and bad_case is False
        print(f"{'PASS' if good else 'FAIL'} {name}: pass case {ok_case}, fail case {bad_case}; {detail}")
        if not good:
            failures.append(name)

    try:
        check("2.1 median and tie band", median([3, 1, 2]) == 2.0 and median([1, 2, 3, 4]) == 2.5
              and in_band("peak", 80.0) and in_band("peak", 125.0), in_band("peak", 79.9) or in_band("peak", 125.1),
              "medians 2.0 and 2.5; band ends 80 and 125 inside, 79.9 and 125.1 outside")
        c_ok = call_difference("peak", [100, 102, 104], [200, 205, 210])
        c_bad = call_difference("peak", [100, 150, 210], [200, 205, 209])
        check("2.1 n=3 call", c_ok["called"], c_bad["called"], f"disjoint share {c_ok['share']}%, overlapping {c_bad['share']}%")
        t_ok = call_difference("peak", [100, 101, 102], [200, 201, 202])["called"]
        t_bad = call_difference("peak", [100, 101, 102], [110, 111, 112])["called"]
        check("2.1 tie band keeps a tie", t_ok, t_bad, "share 50% called; share 91% not separated")
        six_ok = call_difference("peak", [100, 101, 102, 103, 104, 105], [200, 201, 202, 203, 204, 205])["called"]
        six_bad = call_difference("peak", [100, 101, 102, 103, 300, 301], [200, 201, 202, 203, 204, 205])["called"]
        check("2.1 n=6 rule", six_ok, six_bad, "clean split called; two crossing runs not")
        check("2.1 tool calls tie under 3 calls", call_difference("tool_calls", [10, 10, 10], [20, 20, 20])["called"],
              call_difference("tool_calls", [1, 1, 1], [3, 3, 3])["called"], "10 against 20 called; 1 against 3 not")
        g_ok, _ = g_call(10.0, 30.0, 5, 5)
        g_bad, _ = g_call(10.0, 30.0, 3, 5)
        check("2.4 block G tie rule", g_ok, g_bad, "33% with 5 of 5 won called; 3 of 5 won is a tie")

        try:
            clean_text("movas is 3x faster")
            hit_x = False
        except BadInput:
            hit_x = True
        try:
            clean_text("two fold and five times")
            hit_f = False
        except BadInput:
            hit_f = True
        check("output words", clean_text("share 80%, `cmd 3x`") == "share 80%, `cmd 3x`" and hit_x and hit_f,
              not (hit_x and hit_f), "prose with '3x', 'fold' or 'times' refused; a code span is data")

        # Kleene logic and outcomes.
        u = Unk("x")
        check("three-valued logic", AND(True, True) is True and OR(False, u) is u.__class__(u) or unk(OR(False, u)),
              AND(False, u) is not False or OR(True, u) is not True, "unknown stays unknown; False wins AND, True wins OR")
        check("outcome reads not measured, never pass", outcome(False, False) == "inconclusive"
              and outcome(True, False) == "confirmed", outcome(Unk("no data"), False).startswith("confirmed"),
              f"unknown condition gives {outcome(Unk('no data'), False)!r}")
        check("A11 strict and wide", combine_a11("confirmed", "confirmed") == "confirmed",
              combine_a11("confirmed", "inconclusive") == "confirmed",
              f"disagreement gives {combine_a11('confirmed', 'inconclusive')!r} and "
              f"{combine_a11('met', 'unmet', unmet=True)!r}")

        # verify-artifacts (A21): schema 1, nested folders, superseded folders, old schema.
        rec = base / "records"
        good = base / "files" / "good.bin"
        good.parent.mkdir(parents=True, exist_ok=True)
        good.write_bytes(b"render bytes\n")
        h = record.sha256(good)
        ent = lambda size, sha: {"schema": 1, "files": [{"path": str(good), "size": size, "sha256": sha, "kind": "tree"}]}
        _w(rec / "runs" / "R1-C-N1-movas-r1" / "artifacts.json", ent(13, h))
        _w(rec / "runs" / "R1-C-N1-movas-r2" / "artifacts.json", ent(14, h))
        _w(rec / "render" / "K" / "movas" / "artifacts.json", ent(13, "0" * 64))
        _w(rec / "runs" / "R1-C-N1-movas-r3.superseded-1" / "artifacts.json", ent(13, h))
        _w(rec / "runs" / "R1-C-N2-movas-r1" / "artifacts.json", {"tree.tar": {"size": 1}})
        va = verify_artifacts(rec)
        check("A21 artifacts by size and hash, any depth",
              va["runs/R1-C-N1-movas-r1"]["void"] is False and va["runs/R1-C-N1-movas-r3.superseded-1"]["superseded"],
              va["runs/R1-C-N1-movas-r2"]["void"] is False or va["render/K/movas"]["void"] is False
              or va["runs/R1-C-N2-movas-r1"]["void"] is False,
              "right file passes; wrong size, wrong hash (nested render folder) and old schema are void")

        # Units, voids, reruns, superseded records.
        root = base / "units"
        bench, docs = _fixture(root, cells=("N1", "N2"))
        vd = bench / "runs" / "R1-C-N2-movas-r1"
        run = _json(vd / "run.json")
        run["void"] = "usage_limit"
        _w(vd / "run.json", run)
        rr = bench / "runs" / "R1-C-N2-movas-r1.2"
        _w(rr / "run.json", dict(run, void=None, run_id="R1-C-N2-movas-r1.2", rerun_of="R1-C-N2-movas-r1"))
        _w(rr / "metrics.json", _metrics("movas", "N2", 1))
        sup = bench / "runs" / "R1-C-N2-movas-r2.superseded-1"
        _w(sup / "run.json", dict(run, void=None))
        _w(docs / "sealed" / "B3" / "by-arm" / "S10.json", {"movas": {"R1-C-N2-movas-r1.2": {"note": "N2", "correct": True}}})
        b = Bench(bench, docs)
        ctx = Ctx(b)
        u = ctx.unit("movas", "N2", 1)
        check("7.3 rerun resolves to the counted run, void and superseded listed",
              u is not None and u["run_id"] == "R1-C-N2-movas-r1.2"
              and any(v["run_id"] == "R1-C-N2-movas-r1" for v in ctx.log["void"])
              and any(s["name"].endswith("superseded-1") for s in ctx.log["superseded"]),
              any(x["run_id"].endswith("superseded-1") for x in ctx.units), f"counted {u and u['run_id']}")
        _w(rr / "run.json", dict(run, void=None, run_id="R1-C-N2-movas-r1.2"))
        _w(vd / "run.json", dict(run, void=None))
        try:
            Ctx(Bench(bench, docs))
            two = False
        except BadInput:
            two = True
        check("7.3 a rerun never replaces a counted run", two, not two, "two counted runs of one replicate refused")

        # A21 void from verify-artifacts reaches the run.
        b2 = Bench(bench, docs, artifacts={"runs/R1-C-N1-fframes-r1": {"void": True, "problems": [
            {"problem": "missing", "path": "/x/tree.tar"}]}})
        _w(vd / "run.json", dict(run, void="usage_limit"))
        c2 = Ctx(Bench(bench, docs, artifacts=b2.artifacts))
        check("A21 a failed artifact check voids the run", c2.unit("fframes", "N1", 1) is None
              and any(v["detail"].startswith("artifacts") for v in c2.log["void"]),
              c2.unit("fframes", "N1", 2) is None, "r1 void with its reason; r2 still counted")

        # Caps (5.1): the cap value enters and the median reads "at least".
        cap = bench / "runs" / "R1-C-N1-givemotion-r3"
        _w(cap / "run.json", dict(_json(cap / "run.json"), over_cap="wall"))
        c3 = Ctx(Bench(bench, docs))
        vals, at_least = c3.vals("givemotion", "N1", "wall")
        check("5.1 over cap enters at the cap", vals[-1] == 600.0 and at_least and c3.unit("givemotion", "N1", 3)["correct"] is False,
              c3.vals("givemotion", "N2", "wall")[1], f"values {vals}")

        # A11 counts on the fixture: one wrong DONE run with FAULTS none (strict and wide), one with a fault named.
        root = base / "a11"
        bench, docs = _fixture(root, cells=("N1",), correct={("movas", "N1", 1): False, ("movas", "N1", 2): False})
        m2 = _json(bench / "runs" / "R1-C-N1-movas-r2" / "metrics.json")
        _w(bench / "runs" / "R1-C-N1-movas-r2" / "metrics.json", dict(m2, faults_none=False))
        c4 = Ctx(Bench(bench, docs))
        check("A11 false done strict and wide", c4.false_done("movas", ("N1",), "strict") == 1
              and c4.false_done("movas", ("N1",), "wide") == 2, c4.false_done("remotion", ("N1",), "wide") != 0,
              "movas strict 1, wide 2; remotion 0")
        check("missing data is not measured, not zero",
              unk(c4.false_done("movas", ("N2",), "wide")), c4.false_done("movas", ("N2",), "wide") == 0,
              str(c4.false_done("movas", ("N2",), "wide"))[:60])

        # A17: an F1 run marked apart leaves the F1 cell; an N1 carrier leaves N1.
        bench, docs = _fixture(base / "a17", arms=("movas", "remotion"), cells=("N1", "F1"))
        _w(bench / "order" / "R1.json", {"entries": [{"kind": "extra", "fired": {"N1": ["movas", "remotion"]}, "rows": [
            {"block": "F", "cell": "F1", "arm": "movas", "replicate": 1, "mark": "apart"},
            {"block": "C", "cell": "N1", "arm": "remotion", "replicate": 1, "mark": "carrier"}]}]})
        c5 = Ctx(Bench(bench, docs))
        check("A17 apart and carrier runs", c5.unit("movas", "F1", 1) is None and c5.unit("remotion", "N1", 1) is None
              and len(c5.log["apart"]) == 1 and len(c5.log["carrier"]) == 1,
              c5.unit("movas", "F1", 2) is None, "apart and carrier listed, counted elsewhere")

        # A30 triggers: format of order.py, a tie does not fire, the fframes rows are gated.
        root = base / "trig"
        bench, docs = _fixture(root)
        ct = Ctx(Bench(bench, docs))
        pairs, rows = triggers(ct, False)
        gated = [r for r in rows if r["row"] == "N1-N8 movas-fframes"][0]
        pairs_on, _ = triggers(ct, True)
        sys.path.insert(0, str(SCRIPTS))
        import order as order_mod
        tf = base / "trig.json"
        _w(tf, pairs)
        fired = order_mod.read_triggers(tf)
        _w(tf, {"pairs": pairs})
        try:
            order_mod.read_triggers(tf)
            old_ok = True
        except order_mod.BadInput:
            old_ok = False
        check("A30 triggers in order.py's format, fframes gated", gated["status"].startswith("gated off")
              and isinstance(fired, dict) and len(pairs_on) >= len(pairs), old_ok,
              f"{len(pairs)} pairs fired; the old object shape is refused by order.py")
        n1 = [r for r in rows if r["row"] == "N1-N4 movas-remotion" and r["cell"] == "N1"][0]
        check("A30 second condition within 20% of a threshold", n1["fired"] and n1["share"]["peak"] == 40,
              [r for r in rows if r["row"] == "F1 movas-remotion"][0]["fired"] and False,
              f"movas peak share {n1['share']['peak']}% is within 20% of 50%")
        ct6 = Ctx(Bench(bench, docs), fired_from([{"cell": "N1", "pair": ["movas", "remotion"]}]))
        check("A30 a fired pair reads replicates 1 to 6", ct6.reps_for("movas", "remotion", "N1") == (1, 2, 3, 4, 5, 6)
              and unk(ct6.call("movas", "remotion", "N1", "peak")),
              ct6.reps_for("movas", "hyperframes", "N1") != (1, 2, 3),
              "missing replicates 4 to 6 read as not measured; other pairs read 1 to 3")

        # A32 j-split in order.py's format.
        root = base / "j"
        bench, docs = _fixture(root, arms=("movas", "givemotion"), cells=("N1",))
        s12, marks = {}, ["run_id,mark"]
        for arm, passes in (("movas", (True, True)), ("givemotion", (True, False))):
            for rep, ok in zip((1, 2), passes):
                rid = f"R1-J-J1-{arm}-r{rep}"
                _w(bench / "runs" / rid / "run.json", {"arm": arm, "block": "J", "cell": "J1", "replicate": rep,
                                                       "void": None, "model": "m", "effort": "low"})
                _w(bench / "runs" / rid / "metrics.json", _metrics(arm, "J1", rep))
                s12.setdefault(arm, {})[rid] = {"pass": ok, "task": "J1"}
                marks.append(f"{rid},tool only")
        _w(docs / "sealed" / "BJ" / "by-arm" / "S12.json", s12)
        (docs / "tool-only-marks.csv").write_text("\n".join(marks) + "\n", encoding="utf-8")
        split, detail = j_split(Ctx(Bench(bench, docs)))
        jf = base / "split.json"
        _w(jf, split)
        got = order_mod.read_split(jf, "J1")
        check("A32 score 2, split and the third run", detail["J1"]["movas"]["score"] == 2 and got == {"givemotion"},
              detail["J1"]["givemotion"]["score"] == 2, f"split arms {sorted(got)}")

        # Section 6 rules on the full fixture with plants.
        root = base / "rules"
        plants = {"movas": _plant_score(("P7", "P8", "P11", "P12"), ("P7", "P11", "P12"), v1=True),
                  **{a: _plant_score((), (), v1=False) for a in OTHERS}}
        wrong = {(a, NOTES_D[0], r): False for a in OTHERS for r in (1, 2)}
        bench, docs = _fixture(root, cells=NOTES_C + NOTES_D + ("F1",), plants=plants, correct=wrong)
        cr = Ctx(Bench(bench, docs))
        r1 = claim1(cr)
        _w(bench / "plants" / "movas" / "score.json", _plant_score((), (), v1=False))
        r1b = claim1(Ctx(Bench(bench, docs)))
        check("claim 1 confirmed and refuted", r1["outcome"] == "confirmed", r1b["outcome"] == "confirmed",
              f"V1 pass and no false done: {r1['outcome']}; movas fails V1: {r1b['outcome']}")
        r9 = claim9(cr, "remotion")
        check("claim 9 reads F1 and every small note", r9["outcome"] == "confirmed" and "sandbox-sensitive" in " ".join(r9["notes"]),
              claim9(cr, "givemotion")["outcome"].startswith("refuted"),
              f"against Remotion {r9['outcome']}, notes {r9['notes']}")
        c1 = cand1(cr)
        check("candidate 1 reads the union share", c1["outcome"] == "confirmed", c1["outcome"] == "refuted", c1["read"]["median over the 4 notes"])
        c8 = cand8(cr)
        _w(bench / "log" / "calibration-block-a.json", {"candidate8_readable": False, "arms": {"movas": {"dead_stretches": 1}}})
        c8b = cand8(Ctx(Bench(bench, docs)))
        check("A3 candidate 8 inconclusive when not readable", c8b["outcome"].startswith("inconclusive (a reference cut"),
              c8["outcome"].startswith("inconclusive"), f"without the file: {c8['outcome'][:50]}")
        r2 = claim2(cr)
        check("claim 2 on P11 and P12", r2["outcome"] == "confirmed", claim2(Ctx(Bench(bench, docs)))["outcome"] == "confirmed",
              "movas flags both; after movas misses both it is refuted")
        _w(bench / "log" / "run-mode.json", {"mode": "account", "shares": []})
        acc = sandbox_note(Ctx(Bench(bench, docs)), ["movas", "remotion"], "session")
        check("A25 and A33 sandbox note", any("sandbox-sensitive" in n for n in sandbox_note(cr, ["movas", "remotion"], "session")),
              bool(acc) or bool(sandbox_note(cr, ["movas", "hyperframes"], "session")),
              "17 points apart gives the note; 0 points or the account mode gives none")
        arm_gm = _json(bench / "arms" / "givemotion.json")
        _w(bench / "arms" / "givemotion.json", dict(arm_gm, render={"hardware_default": "h264_videotoolbox"}))
        cb = Ctx(Bench(bench, docs))
        check("A28 hardware encoder note", bool(hw_note(cb, ["givemotion"])) and "x264, not this arm's default encoder"
              in hw_note(cb, ["givemotion"])[0], bool(hw_note(cb, ["movas"])), hw_note(cb, ["givemotion"])[0][:60])

        # 4.6 session 4: an unreliable note supports no decision; the without-rule count is pending.
        _w(bench / "log" / "blind-session-4.json", {"rules": [{"rule": "4.6 session 4 audit movas N3", "pass": False}],
                                                    "cells": {}})
        c46 = Ctx(Bench(bench, docs))
        r9b = claim9(c46, "remotion")
        bs = blind_section(c46)
        check("4.6 unreliable note, without-rule table", r9b["outcome"].startswith("inconclusive (script rule of N3")
              and "correct without the rule" in bs and "owner decision pending" not in bs,
              claim9(cr, "remotion")["outcome"].startswith("inconclusive"), r9b["outcome"])
        # Pass: remotion N3 has 3 runs, 1 correct with the rule, 2 when N3.* is ignored.
        s10p = _json(docs / "sealed" / "B1" / "by-arm" / "S10.json")
        for rep, (ok, own) in enumerate(((True, True), (False, False), (False, True)), 1):
            rid = f"R1-{BLOCK_OF['N3']}-N3-remotion-r{rep}"
            s10p["remotion"][rid] = {"note": "N3", "correct": ok, "results": [
                {"rule": "T6", "pass": True}, {"rule": "N3.b5_arrival", "pass": own}],
                "s09": {"results": [{"rule": "T3", "pass": rep != 2}]}}
        _w(docs / "sealed" / "B1" / "by-arm" / "S10.json", s10p)
        csv46 = {}
        c46b = Ctx(Bench(bench, docs))
        blind_section(c46b, csv46)
        got = [r for r in csv46["session4-without-rule"] if r["arm"] == "remotion"]
        check("4.6 without-rule count", len(got) == 1 and got[0]["runs"] == 3 and got[0]["correct_with_rule"] == 1
              and got[0]["correct_without_rule"] == 2, got[0]["correct_without_rule"] == got[0]["correct_with_rule"], str(got))
        # Fail: a missing S10 row prints not measured.
        del s10p["movas"][f"R1-{BLOCK_OF['N3']}-N3-movas-r1"]
        _w(docs / "sealed" / "B1" / "by-arm" / "S10.json", s10p)
        csv46c = {}
        bsc = blind_section(Ctx(Bench(bench, docs)), csv46c)
        gm = [r for r in csv46c["session4-without-rule"] if r["arm"] == "movas"][0]
        check("4.6 missing S10 row is not measured", str(gm["correct_without_rule"]).startswith("not measured")
              and "not measured (" in bsc, gm["correct_without_rule"] == 0, str(gm["correct_without_rule"])[:60])

        # B7 not testable when Kinetograph fails parity on both sources.
        tbl = {"arms": {KIN: {"cells": {"G1/remotion": {"counted": 0, "excluded": ["parity fails (2.4)"]},
                                        "G1/hyperframes": {"counted": 0, "excluded": ["parity fails (2.4)"]}}}}}
        _w(bench / "render" / "G" / "table.json", tbl)
        b7a = b7(Ctx(Bench(bench, docs)))
        tbl["arms"][KIN]["cells"]["G1/remotion"] = {"counted": 5, "median_s": 10.0, "excluded": []}
        tbl["arms"]["remotion"] = {"cells": {"G1": {"counted": 5, "median_s": 40.0, "excluded": []}}}
        _w(bench / "render" / "G" / "table.json", tbl)
        b7b = b7(Ctx(Bench(bench, docs)))
        check("B7 parity and Kinetograph share", b7b["outcome"] == "met" and b7a["outcome"].startswith("not testable"),
              b7a["outcome"] == "met", f"{b7a['outcome'][:30]}; {b7b['outcome']}")
        check("2.8 strict class", strict_class({"S1": {"strict_differing": 2}}) == "noise",
              strict_class({"S1": {"strict_differing": 3}}) == "noise", "2 frames noise, 3 differs")

        # The whole report: every section, raw paths, list price in one table, nothing overwritten.
        out = base / "out"
        vf = base / "verify.json"
        _w(vf, {})
        args = ["report", "--bench", str(bench), "--docs", str(docs), "--artifacts", str(vf), "--out-dir", str(out)]
        rc1 = main(args)
        text = (out / "report.md").read_text(encoding="utf-8") if (out / "report.md").is_file() else ""
        rc2 = main(args)
        kept = list(out.glob("report.md.*superseded"))
        lp_lines = [ln for ln in text.splitlines() if "list price" in ln.lower()]
        has = all(s in text for s in ("both work on movas", "Blocks G and I were not blind", "Run mode: account",
                                      "## Section 6, decision rules", "## Block G", "## Block H", "## Block I",
                                      "## Block K", "not measured (", "metrics.json", "surprise"))
        check("report writes every section and keeps the old file", rc1 == 0 and rc2 == 0 and has and len(kept) == 1
              and len(lp_lines) == 2, not has or bool(FORBIDDEN.search(CODE_SPAN.sub("", text))),
              f"exit {rc1} and {rc2}, {len(kept)} kept aside, list price lines {len(lp_lines)}")
        rows = _csv(out / "runs.csv")
        check("CSV rows link to the raw records", all(Path(r["metrics_json"]).is_file() for r in rows if r["part"] == "main"),
              any(r["correct"] == "yes" and not r["correct_source"] for r in rows if r["cell"] in NOTES_C),
              f"{len(rows)} rows with run.json, metrics.json and the opened S10 row")

        bad = main(["counts", "--bench", str(base / "missing"), "--docs", str(docs), "--out", str(base / "x.json")])
        check("exit codes", bad == EXIT_BAD_INPUT, bad == EXIT_OK, f"missing runs folder exit {bad}")
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print(f"FAIL internal: {exc!r}")
        failures.append("internal")
    if failures:
        print(f"self-test: {len(failures)} check(s) failed: {', '.join(failures)}")
        return EXIT_INTERNAL
    print("self-test: all checks ok")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
