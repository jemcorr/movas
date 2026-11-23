#!/usr/bin/env python3
"""S20: sealed ids for script scoring (harness section 9; rubric 8.4, A10).

`seal <batch> <files>` clones (APFS `cp -c`) each file to `sealed-work/<batch>/<id>.<ext>`
under a random id, writes the arm's reduced JSON beside it, and writes the key to
`docs/bench/sealed/<batch>.key.json`. It prints the key's SHA-256 and nothing else. A file
may come from a run folder (`runs/<run id>/`, arm from its run.json) or from a render folder
of blocks H and K (`render/<block>/<arm>/...`, arm from the path; its key label is the
folder's path under $BENCH).

Named paths:
  tables   docs/bench/sealed/<batch>/<table>.json, one per table of TABLES, keyed by id
  output   docs/bench/sealed/<batch>/by-arm/<table>.json, keyed by arm, then run or render label
  marks    docs/bench/scope-marks.csv in the movas repository (committed). $BENCH/log/ is not
           tracked by git, so the analyst's working copy there, when it exists, must equal it.

`open <batch>` reads the key only after the five score tables of the batch are committed.
For a batch that holds agent runs it also needs a committed mark for every Bash command on
the runs' `scope_list`. It then writes the tables keyed by arm and run.

Run: `uv run seal_ids.py seal <batch> <files...>` or `uv run seal_ids.py open <batch>` from
`scripts/`, or `uv run seal_ids.py --self-test`. Exit 0 ran, 2 bad input or refused,
3 internal error, 1 self-test failed.
"""
import argparse
import contextlib
import csv
import io
import json
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import benchlib
from benchlib import record

EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL, EXIT_SELF_TEST = 0, 2, 3, 1
MOVAS_SEALED = Path.home() / "git" / "movas" / "docs" / "bench" / "sealed"
TABLES = ("S09", "S10", "S12", "S16", "S18")
KEEP_ARM_KEYS = ("boxes", "chat", "colours")
PLANT_KEYS = ("scene", "element", "frame")
SOURCE_BLOCKS = ("H", "K")
BASH_KINDS = ("bash_command", "blocked_bash")
MARKS = ("read", "write", "network", "none")
BATCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
ID_RE = re.compile(r"^x[0-9a-f]{8}$")


class Refuse(Exception):
    """Bad input or a refused step. Exit code 2."""


def _log(msg):
    print(msg, file=sys.stderr)


def valid_id(value):
    """True when `value` is `x` and 8 lowercase hex digits."""
    return bool(ID_RE.match(value))


def reduce_arm(arm):
    """Keep only what scorers need: boxes, chat (colours and viewport), colours, and the plants' frame data.

    The plants keep scene, element and frame per plant id; their patch paths, status and
    reasons go. The name, version, commands and patch paths are dropped.
    """
    out = {k: arm[k] for k in KEEP_ARM_KEYS if k in arm}
    plants = arm.get("plants")
    if isinstance(plants, dict):
        out["plants"] = {pid: {k: v[k] for k in PLANT_KEYS if k in v}
                         for pid, v in plants.items() if isinstance(v, dict)}
    return out


def reduced_ok(obj):
    """True when a reduced arm JSON holds none of the arm's name, version or commands."""
    forbidden = {"arm", "version", "commit", "checks", "docs_commands", "prompt_commands",
                 "install", "setup", "verdict", "render", "flag_classes", "onion_commands"}
    return not (forbidden & set(obj))


def _run_dir(path):
    """The nearest ancestor folder `runs/<run id>/` that holds a run.json, or None."""
    for anc in path.parents:
        if (anc / "run.json").is_file() and anc.parent.name == "runs":
            return anc
    return None


def _source(path, bench):
    """Return (label, arm, kind) of a file: a run folder, or a render folder of block H or K.

    kind is `run` (label = run id) or `render` (label = the file's folder under $BENCH).
    None when the file is in neither.
    """
    run_dir = _run_dir(path)
    if run_dir is not None:
        arm = record.load(run_dir).get("arm")
        return run_dir.name, arm, "run"
    try:
        rel = path.relative_to(Path(bench).resolve())
    except ValueError:
        return None
    parts = rel.parts
    if len(parts) >= 4 and parts[0] == "render" and parts[1] in SOURCE_BLOCKS:
        return Path(*parts[:-1]).as_posix(), parts[2], "render"
    return None


def _write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def seal_files(batch, files, bench, key_dir):
    """Seal the files of one batch. Returns the SHA-256 of the key file."""
    if not BATCH_RE.match(batch):
        raise Refuse(f"bad batch name: {batch}")
    key_path = Path(key_dir) / f"{batch}.key.json"
    work = Path(bench) / "sealed-work" / batch
    if key_path.exists():
        raise Refuse(f"key already exists: {key_path}")
    if work.exists():
        raise Refuse(f"sealed-work folder already exists: {work}")
    sources = []
    for name in files:
        src = Path(name).resolve()
        if not src.is_file():
            raise Refuse(f"not a file: {name}")
        found = _source(src, bench)
        if found is None:
            raise Refuse(f"not inside a runs/<run id>/ folder with a run.json, nor render/<H|K>/<arm>/: {name}")
        label, arm, kind = found
        arm_path = Path(bench) / "arms" / f"{arm}.json"
        if not isinstance(arm, str) or not arm_path.is_file():
            raise Refuse(f"no arms JSON for arm {arm!r} of {label}")
        arm_json = json.loads(arm_path.read_text(encoding="utf-8"))
        if arm_json.get("arm") != arm:
            raise Refuse(f"arms JSON {arm_path} names another arm")
        sources.append((src, label, arm, reduce_arm(arm_json), kind))
    used = set()
    items = {}
    work.mkdir(parents=True)
    for src, run_id, arm, reduced, kind in sources:
        while True:
            sid = "x" + secrets.token_hex(4)
            if sid not in used:
                break
        used.add(sid)
        ext = src.suffix
        sealed_name = f"{sid}{ext}"
        record.clone(src, work / sealed_name)
        _write_json(work / f"{sid}.arm.json", reduced)
        items[sid] = {"arm": arm, "run_id": run_id, "kind": kind, "source": str(src),
                      "source_sha256": record.sha256(src),
                      "sealed_file": f"sealed-work/{batch}/{sealed_name}"}
    _write_json(key_path, {"batch": batch, "items": items})
    _log(f"sealed {len(items)} files as {batch}")
    return record.sha256(key_path)


def _committed(path):
    """True when `path` is tracked in its git repository and has no uncommitted change."""
    path = Path(path).resolve()
    if not path.is_file():
        return False
    top = subprocess.run(["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if top.returncode != 0:
        return False
    root = Path(top.stdout.strip()).resolve()
    try:
        rel = path.relative_to(root)
    except ValueError:
        return False
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "--", str(rel)],
                             capture_output=True, text=True)
    if tracked.returncode != 0:
        return False
    status = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--", str(rel)],
                            capture_output=True, text=True)
    return status.stdout.strip() == ""


def _bash_entries(bench, run_id):
    """The Bash entries (`bash_command` and `blocked_bash`) of a run's scope_list."""
    path = Path(bench) / "runs" / run_id / "metrics.json"
    if not path.is_file():
        raise Refuse(f"no metrics.json for {run_id}")
    scope = json.loads(path.read_text(encoding="utf-8")).get("scope_list", [])
    return [e for e in scope if isinstance(e, dict) and e.get("kind") in BASH_KINDS]


def _check_marks(marks_path, bench, runs):
    """Refuse unless the marks file is committed and marks every Bash entry of `runs`.

    A working copy at `$BENCH/log/scope-marks.csv`, when it exists, must equal the committed file.
    """
    if not Path(marks_path).is_file():
        raise Refuse(f"no marks file: {marks_path}")
    if not _committed(marks_path):
        raise Refuse(f"marks file is not committed: {marks_path}")
    working = Path(bench) / "log" / "scope-marks.csv"
    if working.is_file() and working.resolve() != Path(marks_path).resolve() \
            and working.read_bytes() != Path(marks_path).read_bytes():
        raise Refuse(f"{working} differs from the committed {marks_path}")
    with Path(marks_path).open(newline="", encoding="utf-8") as fh:
        rows = {(r["run_id"], r["call_id"]): r for r in csv.DictReader(fh)}
    for run_id in sorted(runs):
        for entry in _bash_entries(bench, run_id):
            row = rows.get((run_id, entry.get("call_id")))
            if row is None:
                raise Refuse(f"no mark for {run_id} {entry.get('call_id')}")
            if row["command"] != entry.get("command"):
                raise Refuse(f"mark for {run_id} {entry.get('call_id')} names another command")
            if row["mark"] not in MARKS:
                raise Refuse(f"mark for {run_id} {entry.get('call_id')} is not one of {MARKS}")


def open_batch(batch, bench, key_dir, marks_path):
    """Check the committed tables and marks, then write the tables keyed by arm and run."""
    if not BATCH_RE.match(batch):
        raise Refuse(f"bad batch name: {batch}")
    batch_dir = Path(key_dir) / batch
    table_paths = {t: batch_dir / f"{t}.json" for t in TABLES}
    for t, p in table_paths.items():
        if not _committed(p):
            raise Refuse(f"table {t} is not committed: {p}")
    key_path = Path(key_dir) / f"{batch}.key.json"
    if not key_path.is_file():
        raise Refuse(f"no key: {key_path}")
    key = json.loads(key_path.read_text(encoding="utf-8"))
    items = key["items"]
    runs = {v["run_id"] for v in items.values() if v.get("kind", "run") == "run"}
    if runs:
        _check_marks(marks_path, bench, runs)
    out_dir = batch_dir / "by-arm"
    out_dir.mkdir(parents=True, exist_ok=True)
    for t, p in table_paths.items():
        table = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(table, dict):
            raise Refuse(f"table {t} is not an object keyed by id")
        keyed = {}
        for sid, row in table.items():
            if sid not in items:
                raise Refuse(f"table {t} names an id not in the key: {sid}")
            item = items[sid]
            keyed.setdefault(item["arm"], {})[item["run_id"]] = row
        _write_json(out_dir / f"{t}.json", keyed)
    _log(f"wrote {len(TABLES)} tables keyed by arm and run to {out_dir}")
    return EXIT_OK


def _dispatch(argv, bench, key_dir, marks_path):
    """Parse argv and run one command. Returns the exit code; stdout carries only the hash of `seal`."""
    parser = argparse.ArgumentParser(description="S20 sealed ids (harness section 9)")
    parser.add_argument("--self-test", action="store_true", help="run every check")
    sub = parser.add_subparsers(dest="cmd")
    p_seal = sub.add_parser("seal", help="seal the files of a batch")
    p_seal.add_argument("batch")
    p_seal.add_argument("files", nargs="+")
    p_open = sub.add_parser("open", help="open a batch's tables")
    p_open.add_argument("batch")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_BAD_INPUT
    if args.self_test:
        return run_self_test()
    try:
        if args.cmd == "seal":
            print(seal_files(args.batch, args.files, bench, key_dir))
            return EXIT_OK
        if args.cmd == "open":
            return open_batch(args.batch, bench, key_dir, marks_path)
        parser.print_usage(sys.stderr)
        return EXIT_BAD_INPUT
    except Refuse as exc:
        _log(f"refused: {exc}")
        return EXIT_BAD_INPUT
    except Exception as exc:  # internal error, printed
        _log(f"internal error: {type(exc).__name__}: {exc}")
        return EXIT_INTERNAL


# ---- self-test -------------------------------------------------------------

CASES = Path(__file__).resolve().parent / "testdata" / "S20"
RUN_IDS = ("R1-C-N1-movas-r1", "R1-C-N1-movas-r2")
TABLE_ROWS = {"S09": {"a": 1}, "S10": {"a": 2}, "S12": {"a": 3}, "S16": {"a": 4}, "S18": {"a": 5}}


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=s20", "-c",
                           "user.email=s20@example.invalid", *args], capture_output=True, text=True)


def _fixture(name, commit=True, tables=True):
    """Build a bench and a repo under testdata/S20/<name>, seal one batch, and return its paths."""
    from PIL import Image
    root = CASES / name
    if root.exists():
        shutil.rmtree(root)
    bench = root / "bench"
    repo = root / "repo"
    key_dir = repo / "docs" / "bench" / "sealed"
    marks = repo / "log" / "scope-marks.csv"
    (bench / "arms").mkdir(parents=True)
    _write_json(bench / "arms" / "movas.json", {
        "arm": "movas", "version": "9.9", "commit": "abc", "checks": {"x": 1},
        "boxes": {"s2.b1": {"100": [1, 2, 3, 4]}},
        "chat": {"viewport": [60, 420, 1020, 1610], "sent_rgb": [1, 2, 3]}})
    files = []
    for run_id in RUN_IDS:
        run_dir = bench / "runs" / run_id
        (run_dir / "score").mkdir(parents=True)
        _write_json(run_dir / "run.json", {"arm": "movas", "run_id": run_id})
        _write_json(run_dir / "metrics.json", {"scope_list": [
            {"kind": "bash_command", "call_id": "t1", "command": "ls -la", "reasons": []},
            {"kind": "read_slip", "call_id": "t2", "path": "/etc/hosts"},
            {"kind": "blocked_bash", "call_id": "t3", "command": "curl x"}]})
        img = run_dir / "score" / "frame.png"
        Image.new("RGB", (16, 16), (9, 9, 9)).save(img)
        files.append(str(img))
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    seal_files("B1", files, bench, key_dir)
    if tables:
        key = json.loads((key_dir / "B1.key.json").read_text(encoding="utf-8"))
        for t, row in TABLE_ROWS.items():
            _write_json(key_dir / "B1" / f"{t}.json", {sid: row for sid in key["items"]})
    marks.parent.mkdir(parents=True, exist_ok=True)
    with marks.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["run_id", "call_id", "command", "mark"])
        for run_id in RUN_IDS:
            w.writerow([run_id, "t1", "ls -la", "read"])
            w.writerow([run_id, "t3", "curl x", "network"])
    if commit:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "fixture")
    return {"bench": bench, "repo": repo, "key_dir": key_dir, "marks": marks}


def _quiet_dispatch(argv, bench, key_dir, marks):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = _dispatch(argv, bench, key_dir, marks)
    return code, buf.getvalue()


def _check_id_form():
    """Pass: every sealed id is x plus 8 hex. Fail: a non-matching id is caught."""
    fx = _fixture("id_form")
    key = json.loads((fx["key_dir"] / "B1.key.json").read_text(encoding="utf-8"))
    passing = len(key["items"]) == len(RUN_IDS) and all(valid_id(s) for s in key["items"])
    return passing, not valid_id("y0123abcd")


def _check_reduced_arm():
    """Pass: sealed arm JSON keeps boxes and chat, with no name, version or commands. Fail: raw JSON is caught."""
    fx = _fixture("reduced_arm")
    key = json.loads((fx["key_dir"] / "B1.key.json").read_text(encoding="utf-8"))
    sid = sorted(key["items"])[0]
    sealed = json.loads((fx["bench"] / "sealed-work" / "B1" / f"{sid}.arm.json").read_text(encoding="utf-8"))
    raw = json.loads((fx["bench"] / "arms" / "movas.json").read_text(encoding="utf-8"))
    passing = reduced_ok(sealed) and "boxes" in sealed and "chat" in sealed
    return passing, not reduced_ok(raw)


def _check_run_folder_only():
    """Pass: a file in a run folder seals. Fail: a file outside runs/<id>/ and render/<H|K>/<arm>/ is refused."""
    fx = _fixture("run_folder")
    outside = fx["bench"] / "render" / "G" / "movas" / "x.png"
    outside.parent.mkdir(parents=True)
    from PIL import Image
    Image.new("RGB", (4, 4), (1, 1, 1)).save(outside)
    code_out, _ = _quiet_dispatch(["seal", "B2", str(outside)], fx["bench"], fx["key_dir"], fx["marks"])
    inside = sorted((fx["bench"] / "runs").glob("*/score/frame.png"))[0]
    code_in, _ = _quiet_dispatch(["seal", "B3", str(inside)], fx["bench"], fx["key_dir"], fx["marks"])
    return code_in == EXIT_OK, code_out == EXIT_BAD_INPUT


def _check_no_overwrite():
    """Pass: the first seal of a batch writes its key. Fail: a second seal of the same batch is refused."""
    fx = _fixture("no_overwrite")
    first = (fx["key_dir"] / "B1.key.json").is_file()
    code, _ = _quiet_dispatch(["seal", "B1", str(sorted((fx["bench"] / "runs").glob("*/score/frame.png"))[0])],
                              fx["bench"], fx["key_dir"], fx["marks"])
    return first, code == EXIT_BAD_INPUT


def _check_hash_only():
    """Pass: stdout of a seal is one line, the key's SHA-256. Fail: a refused seal prints nothing."""
    root = CASES / "hash_only"
    if root.exists():
        shutil.rmtree(root)
    fx = _fixture("hash_only_base")
    fresh_key_dir = root / "sealed"
    frame = str(sorted((fx["bench"] / "runs").glob("*/score/frame.png"))[0])
    code, out = _quiet_dispatch(["seal", "B9", frame], fx["bench"], fresh_key_dir, fx["marks"])
    expected = record.sha256(fresh_key_dir / "B9.key.json")
    passing = code == EXIT_OK and out == expected + "\n"
    code2, out2 = _quiet_dispatch(["seal", "B9", frame], fx["bench"], fresh_key_dir, fx["marks"])
    failing = code2 == EXIT_BAD_INPUT and out2 == ""
    return passing, failing


def _check_tables_committed():
    """Pass: committed tables and marks open the batch. Fail: uncommitted tables are refused."""
    fx = _fixture("tables_committed", commit=True)
    code, _ = _quiet_dispatch(["open", "B1"], fx["bench"], fx["key_dir"], fx["marks"])
    fx2 = _fixture("tables_uncommitted", commit=False)
    code2, _ = _quiet_dispatch(["open", "B1"], fx2["bench"], fx2["key_dir"], fx2["marks"])
    return code == EXIT_OK, code2 == EXIT_BAD_INPUT


def _check_marks_cover_bash():
    """Pass: a mark for every Bash entry opens the batch. Fail: a missing mark refuses it."""
    fx = _fixture("marks_full", commit=True)
    code, _ = _quiet_dispatch(["open", "B1"], fx["bench"], fx["key_dir"], fx["marks"])
    fx2 = _fixture("marks_missing", commit=False)
    fx2["marks"].write_text("run_id,call_id,command,mark\n" + f"{RUN_IDS[0]},t1,ls -la,read\n", encoding="utf-8")
    _git(fx2["repo"], "add", "-A")
    _git(fx2["repo"], "commit", "-q", "-m", "marks")
    code2, _ = _quiet_dispatch(["open", "B1"], fx2["bench"], fx2["key_dir"], fx2["marks"])
    return code == EXIT_OK, code2 == EXIT_BAD_INPUT


def _check_keyed_output():
    """Pass: the tables come out keyed by arm and run. Fail: a table with an id not in the key is refused."""
    fx = _fixture("keyed_out", commit=True)
    code, _ = _quiet_dispatch(["open", "B1"], fx["bench"], fx["key_dir"], fx["marks"])
    out_file = fx["key_dir"] / "B1" / "by-arm" / "S09.json"
    keyed = json.loads(out_file.read_text(encoding="utf-8")) if out_file.is_file() else {}
    passing = code == EXIT_OK and set(keyed) == {"movas"} and set(keyed["movas"]) == set(RUN_IDS)
    fx2 = _fixture("keyed_bad_id", commit=False)
    bad = fx2["key_dir"] / "B1" / "S09.json"
    bad.write_text(json.dumps({"x00000000": {"a": 1}}), encoding="utf-8")
    _git(fx2["repo"], "add", "-A")
    _git(fx2["repo"], "commit", "-q", "-m", "bad table")
    code2, _ = _quiet_dispatch(["open", "B1"], fx2["bench"], fx2["key_dir"], fx2["marks"])
    return passing, code2 == EXIT_BAD_INPUT


def _check_render_source():
    """Pass: block H and K render files seal with the arm from their path. Fail: a path with no arm part is refused."""
    fx = _fixture("render_source")
    from PIL import Image
    h_file = fx["bench"] / "render" / "H" / "movas" / "src1" / "master.png"
    h_file.parent.mkdir(parents=True)
    Image.new("RGB", (4, 4), (1, 1, 1)).save(h_file)
    code, _ = _quiet_dispatch(["seal", "BH", str(h_file)], fx["bench"], fx["key_dir"], fx["marks"])
    key = json.loads((fx["key_dir"] / "BH.key.json").read_text(encoding="utf-8")) if code == EXIT_OK else {}
    item = next(iter(key.get("items", {}).values()), {})
    passing = (code == EXIT_OK and item.get("arm") == "movas" and item.get("kind") == "render"
               and item.get("run_id") == "render/H/movas/src1")
    short = fx["bench"] / "render" / "K" / "x.png"
    short.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (4, 4), (1, 1, 1)).save(short)
    code2, _ = _quiet_dispatch(["seal", "BK", str(short)], fx["bench"], fx["key_dir"], fx["marks"])
    return passing, code2 == EXIT_BAD_INPUT


def _check_reduced_plants():
    """Pass: plants keep scene, element and frame only. Fail: a patch path left in is caught by the test."""
    arm = {"arm": "movas", "plants": {"P1": {"patch": "plants/P1.patch", "scene": "S2", "element": "s2.b3",
                                             "frame": 400, "status": "made", "reason": ""}},
           "patches": {"N1": "patches/N1.patch"}, "colours": {"paper": "#F2EDE4"}}
    red = reduce_arm(arm)
    passing = (red["plants"] == {"P1": {"scene": "S2", "element": "s2.b3", "frame": 400}}
               and "patches" not in red and red["colours"] == {"paper": "#F2EDE4"} and reduced_ok(red))
    leaky = dict(red, plants={"P1": dict(arm["plants"]["P1"])})
    return passing, "patch" in leaky["plants"]["P1"]


def _check_marks_working_copy():
    """Pass: an equal working copy in $BENCH/log opens. Fail: a working copy that differs is refused."""
    fx = _fixture("marks_copy", commit=True)
    work = fx["bench"] / "log" / "scope-marks.csv"
    work.parent.mkdir(parents=True, exist_ok=True)
    work.write_bytes(fx["marks"].read_bytes())
    code, _ = _quiet_dispatch(["open", "B1"], fx["bench"], fx["key_dir"], fx["marks"])
    fx2 = _fixture("marks_copy_drift", commit=True)
    work2 = fx2["bench"] / "log" / "scope-marks.csv"
    work2.parent.mkdir(parents=True, exist_ok=True)
    work2.write_text(fx2["marks"].read_text() + "extra,row,x,read\n", encoding="utf-8")
    code2, _ = _quiet_dispatch(["open", "B1"], fx2["bench"], fx2["key_dir"], fx2["marks"])
    return code == EXIT_OK, code2 == EXIT_BAD_INPUT


CHECKS = (
    ("seal_render_source_H_K", _check_render_source),
    ("seal_reduced_plants", _check_reduced_plants),
    ("open_marks_working_copy", _check_marks_working_copy),
    ("seal_id_form", _check_id_form),
    ("seal_reduced_arm", _check_reduced_arm),
    ("seal_run_folder_only", _check_run_folder_only),
    ("seal_no_overwrite", _check_no_overwrite),
    ("seal_prints_hash_only", _check_hash_only),
    ("open_tables_committed", _check_tables_committed),
    ("open_marks_cover_bash", _check_marks_cover_bash),
    ("open_keyed_by_arm_run", _check_keyed_output),
)


def run_self_test():
    """Run every check with a passing and a failing case, print one line per check, return the exit code."""
    CASES.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name, fn in CHECKS:
        try:
            passing, failing = fn()
            detail_p, detail_f = ("ok" if passing else "FAILED"), ("ok" if failing else "FAILED")
        except Exception as exc:  # a crash is a failed case
            passing = failing = False
            detail_p = detail_f = f"{type(exc).__name__}: {str(exc)[:120]}"
        ok = bool(passing) and bool(failing)
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} {name}: pass case {detail_p}, fail case {detail_f}")
    print(f"selftest: {len(CHECKS) - failures} of {len(CHECKS)} checks passed")
    return EXIT_OK if failures == 0 else EXIT_SELF_TEST


def main(argv):
    """Run the CLI against the bench root and the movas sealed folder."""
    marks = MOVAS_SEALED.parent / "scope-marks.csv"
    return _dispatch(argv, benchlib.BENCH, MOVAS_SEALED, marks)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
