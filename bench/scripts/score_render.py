#!/usr/bin/env python3
"""S08 score_render: the scorer's no-cache master render of one run (harness 7 S08, rubric 3.1 steps 1 and 2).

Usage:
    uv run scripts/score_render.py <run id> [--part main|f1|all]
    uv run scripts/score_render.py --self-test

A run has up to two parts. `main` renders `tree.tar` into `score/`. `f1` renders
`tree-f1.tar` (the tree S05 saves after the F1 of an N1 run) into `score/f1/`. So an
N1 run gets both its N1 master and its F1 master. `all` (the default) renders every
part whose tree exists and whose master does not.

Per part: `prepare.py render-folder` unpacks the tree into `<part dir>/render/`. The
arm's `render.master_matched` command runs with `render.nocache_flag` through
`sandbox.wrap`, under the lock and the machine gate (the disk gate included), timed by
`benchlib.machine.timed_run`. The part dir gets `master.mp4` (an APFS clone of the
render's `out/master.mp4`), `render.stdout.log` and `render.stderr.log` (apart),
`render.time.txt`, `render.machine-start.json` (the gate's state and samples),
`render.machine-end.json`, `probe.json` (ffprobe format and streams) and `row.json`
(wall, exit code, CPU time, peak RSS, load trace, output bytes and SHA-256). The
master goes into `artifacts.json` with kind `scorer-master` (rubric A21). A part whose
render failed is moved aside to `<part dir>.failed-<n>` before a new attempt; nothing
is deleted or overwritten.

Exit 0: the script ran. A block A or J run renders nothing and still exits 0.
Exit 2: bad input (the disk gate included). Exit 3: internal error, or the render failed.
"""
import argparse
import json
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import benchlib
from benchlib import lock, machine, record, sandbox

EXIT_OK, EXIT_BAD, EXIT_INTERNAL, EXIT_SELFTEST = 0, 2, 3, 1
SKIP_BLOCKS = ("A", "J")
F1_MARK = "session-after-f1.jsonl"
F1_TREE = "tree-f1.tar"
PARTS = {"main": ("tree.tar", ()), "f1": (F1_TREE, ("f1",))}
PREPARE = Path(__file__).resolve().with_name("prepare.py")
TESTDATA = Path(__file__).resolve().parent / "testdata" / "S08"


class BadInput(Exception):
    """The run, its files or its arm cannot be rendered. Exit 2."""


class Internal(Exception):
    """A helper or the render failed after the input was accepted. Exit 3."""


def log(message):
    """Write a progress line to stderr."""
    print(message, file=sys.stderr)


def _tokens(value, what):
    """Return a command as a list of tokens, from a list or a shell-style string."""
    if isinstance(value, list) and value and all(isinstance(t, str) for t in value):
        return list(value)
    if isinstance(value, str) and value.strip():
        return shlex.split(value)
    raise BadInput(f"{what} is not a command")


def render_argv(arm):
    """Return the no-cache master command: `master_matched` plus `nocache_flag`. No thread flag is added."""
    render = arm.get("render", {})
    argv = _tokens(render.get("master_matched"), "render.master_matched")
    flag = render.get("nocache_flag")
    if not isinstance(flag, str) or not flag.strip():
        raise BadInput("render.nocache_flag is empty, so no no-cache render can be built")
    return argv + shlex.split(flag)


def load_run(run_id):
    """Return (run folder, run.json as a dict) for `run_id` under the bench root."""
    run_dir = Path(benchlib.BENCH) / "runs" / run_id
    if not (run_dir / "run.json").is_file():
        raise BadInput(f"no run.json for run {run_id!r} in {run_dir}")
    try:
        return run_dir, record.load(run_dir)
    except json.JSONDecodeError as exc:
        raise BadInput(f"run.json of {run_id!r} is not JSON: {exc}") from exc


def load_arm(arm_name):
    """Return the arm's JSON from `arms/<arm>.json`. The file must name the same arm."""
    path = Path(benchlib.BENCH) / "arms" / f"{arm_name}.json"
    if not path.is_file():
        raise BadInput(f"no arm JSON at {path}")
    arm = json.loads(path.read_text(encoding="utf-8"))
    if arm.get("arm") != arm_name:
        raise BadInput(f"arm JSON {path} names {arm.get('arm')!r}, but the run is {arm_name!r}")
    return arm


def render_folder(tree, arm_name, out):
    """Run `prepare.py render-folder`, which makes the render folder and unpacks the tree into it."""
    if not PREPARE.is_file():
        raise Internal(f"prepare.py is missing at {PREPARE}")
    cmd = [sys.executable, str(PREPARE), "render-folder", str(tree), "--arm", arm_name, "--out", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    if proc.returncode == 2:
        raise BadInput(f"prepare.py render-folder refused: {proc.stderr.strip()[-500:]}")
    if proc.returncode != 0:
        raise Internal(f"prepare.py render-folder exited {proc.returncode}: {proc.stderr.strip()[-500:]}")


def _probe(path):
    """ffprobe format and streams of a file, as parsed JSON (None when ffprobe fails)."""
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    try:
        return json.loads(proc.stdout) if proc.returncode == 0 else None
    except json.JSONDecodeError:
        return None


def _executable(argv0, env, work):
    """True when the command's first token resolves: on the render PATH, or as a file in `work`."""
    if shutil.which(argv0, path=env.get("PATH")):
        return True
    candidate = Path(argv0) if Path(argv0).is_absolute() else Path(work) / argv0
    return candidate.is_file()


def part_dir(run_dir, part):
    """`score/` for the main part, `score/f1/` for the F1 part."""
    return run_dir.joinpath("score", *PARTS[part][1])


def render_part(run_id, run_dir, arm, argv, run_mode, part):
    """Render one part. Returns a result dict. Raises BadInput or Internal."""
    arm_name = arm["arm"]
    tree = run_dir / PARTS[part][0]
    if not tree.is_file():
        raise BadInput(f"tree archive {tree} is missing")
    pdir = part_dir(run_dir, part)
    render_dir = pdir / "render"
    if (pdir / "master.mp4").is_file():
        log(f"{run_id} {part}: {pdir / 'master.mp4'} exists; it is not rendered again")
        return {"part": part, "rendered": False, "master": str(pdir / "master.mp4"), "tree": tree.name}
    if render_dir.exists():
        moved = record.keep_aside(pdir if part == "f1" else render_dir, "failed")
        log(f"{run_id} {part}: an earlier failed attempt moved aside to {moved}")
    env = sandbox.env(arm, render_dir)
    fails = sandbox.env_check(env, arm, render_dir)
    if fails:
        raise BadInput("env check failed: " + "; ".join(fails))
    with lock.held(Path(benchlib.BENCH) / "log" / "busy.lock"):
        try:
            state = machine.gate()
        except machine.DiskLow as exc:
            raise BadInput(f"disk gate: {exc}") from exc
        pdir.mkdir(parents=True, exist_ok=True)
        for name in ("row.json", "probe.json", "render.stdout.log", "render.stderr.log", "render.time.txt",
                     "render.machine-start.json", "render.machine-end.json"):
            if (pdir / name).exists():
                record.keep_aside(pdir / name, "failed")
        render_folder(tree, arm_name, render_dir)
        if not _executable(argv[0], env, render_dir / "work"):
            raise BadInput(f"render.master_matched does not start with an executable: {argv[0]!r} "
                           "(the arm JSON must hold the command, not a description)")
        cmd = sandbox.wrap(argv, render_dir, arm, run_mode=run_mode)
        log(f"rendering {run_id} {part} in {render_dir / 'work'}")
        rec = machine.timed_run(cmd, render_dir / "work", env, pdir, name="render", start_state=state)
        produced = render_dir / "work" / "out" / "master.mp4"
        row = {"run_id": run_id, "part": part, "arm": arm_name, "tree": tree.name,
               "tree_sha256": record.sha256(tree), "run_mode": run_mode, **rec,
               "output": str(produced) if produced.is_file() else None}
        if rec["exit_code"] != 0 or not produced.is_file():
            (pdir / "row.json").write_text(json.dumps(row, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            why = f"render exited {rec['exit_code']}" if rec["exit_code"] != 0 else "render wrote no out/master.mp4"
            raise Internal(f"{why}; see {pdir / 'render.stderr.log'}")
        master = pdir / "master.mp4"
        record.clone(produced, master)
        probe = _probe(master)
        (pdir / "probe.json").write_text(json.dumps(probe, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        row.update({"master": str(master.resolve()), "output_bytes": master.stat().st_size,
                    "output_sha256": record.sha256(master)})
        (pdir / "row.json").write_text(json.dumps(row, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        record.add_artifacts(run_dir, [(master, "scorer-master")], "S08")
    log(f"stored {master}")
    return {"part": part, "rendered": True, "tree": tree.name, "master": str(master), "argv": cmd,
            "wall_s": rec["wall_s"]}


def score(run_id, part="all"):
    """Render the no-cache masters of run `run_id` and return a dict of what was done.

    Blocks A and J render nothing. `part` is `main`, `f1` or `all` (every part whose
    tree exists). The result's `master` and `tree` are the main part's when it was asked.
    """
    run_dir, run = load_run(run_id)
    block = run.get("block")
    if block in SKIP_BLOCKS:
        log(f"block {block}: the agent's own files are scored, nothing is rendered")
        return {"rendered": False, "block": block}
    if not isinstance(block, str) or not block:
        raise BadInput(f"run {run_id!r} has no block")
    arm_name = run.get("arm")
    if not isinstance(arm_name, str) or not arm_name:
        raise BadInput(f"run {run_id!r} has no arm")
    arm = load_arm(arm_name)
    argv = render_argv(arm)
    try:
        run_mode = sandbox.mode()
    except (OSError, KeyError, ValueError) as exc:
        raise BadInput(f"log/run-mode.json is missing or invalid: {exc}") from exc
    if part == "all":
        parts = ["main"] + (["f1"] if (run_dir / F1_TREE).is_file() or (run_dir / F1_MARK).is_file() else [])
    elif part in PARTS:
        parts = [part]
    else:
        raise BadInput(f"part {part!r} is not main, f1 or all")
    results = [render_part(run_id, run_dir, arm, argv, run_mode, p) for p in parts]
    first = results[0]
    return {"rendered": any(r["rendered"] for r in results), "block": block, "tree": first["tree"],
            "master": first["master"], "argv": first.get("argv"), "parts": results}


# ---------------------------------------------------------------- self-test
# The arm's render is a stand-in (testdata/S08/fake_render.py), the srt wrapper is a stand-in
# (fake_srt.py) and prepare.py is a stand-in (fake_prepare.py). No video tool under test runs.

RUN_ID = "R1-C-N1-fake-r1"


def _ensure_master():
    """Make the master fixture with ffmpeg lavfi when it is missing."""
    path = TESTDATA / "master.mp4"
    if not path.is_file():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "color=c=black:s=64x64:d=0.2", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def _base_arm(**render_changes):
    """Return a test arm whose render is the fake render."""
    render = {
        "master_matched": [sys.executable, str(TESTDATA / "fake_render.py"), "--encode"],
        "nocache_flag": "--nocache",
    }
    render.update(render_changes)
    return {
        "arm": "fake",
        "env": {"FAKE_MODE": "ok"},
        "required_env": {"DO_NOT_TRACK": "1"},
        "forbidden_env": ["ANTHROPIC_API_KEY"],
        "loopback_switch": "",
        "always_sandboxed": False,
        "render": render,
    }


class Bench:
    """A temporary bench root with the fixtures written into it. benchlib.BENCH points here."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._saved = benchlib.BENCH
        benchlib.BENCH = self.root
        self.write_json(self.root / "log" / "run-mode.json", {"mode": "sandbox"})
        self.write_json(self.root / "bench-path.json", {
            "PATH": "/usr/bin:/bin",
            "srt": [sys.executable, str(TESTDATA / "fake_srt.py"), "--settings", "{SETTINGS}", "--"],
        })
        self.write_arm(_base_arm())
        self.add_run(RUN_ID)

    def close(self):
        benchlib.BENCH = self._saved
        self._tmp.cleanup()

    @staticmethod
    def write_json(path, obj):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    def write_arm(self, arm):
        self.write_json(self.root / "arms" / "fake.json", arm)

    def add_run(self, run_id, block="C", f1=False):
        """Make a run folder with tree.tar, and tree-after-f1.tar and the F1 session when `f1`."""
        run_dir = self.root / "runs" / run_id
        self.write_json(run_dir / "run.json", {"arm": "fake", "block": block, "cell": "N1", "replicate": 1})
        names = ["tree.tar", F1_TREE] if f1 else ["tree.tar"]
        src = run_dir / "src.txt"
        src.parent.mkdir(parents=True, exist_ok=True)
        for name in names:
            src.write_text(name, encoding="utf-8")
            with tarfile.open(run_dir / name, "w") as archive:
                archive.add(src, arcname="hello.txt")
        if f1:
            (run_dir / F1_MARK).write_text("{}\n", encoding="utf-8")
        return run_dir


def _case(setup, action):
    """Run `setup(bench)` then `action(bench)` in a fresh bench. Return (outcome, detail)."""
    global PREPARE
    saved_prepare, saved_gate = PREPARE, machine.gate
    PREPARE = TESTDATA / "fake_prepare.py"
    machine.gate = lambda: {}
    bench = Bench()
    try:
        setup(bench)
        return action(bench)
    except BadInput as exc:
        return "bad_input", str(exc)
    except Internal as exc:
        return "internal", str(exc)
    except RuntimeError as exc:
        return "runtime", str(exc)
    finally:
        PREPARE = saved_prepare
        machine.gate = saved_gate
        bench.close()


def _nothing(_bench):
    """A setup that changes nothing."""


def _render(bench):
    """Score the test run; return ("rendered" or "skipped", result)."""
    result = score(RUN_ID)
    return ("rendered" if result["rendered"] else "skipped"), result["master"] if result["rendered"] else result["block"]


def _block_run(bench, block):
    """Score a run of block `block`. Return ("skipped" when nothing was made, else "rendered"; detail)."""
    bench.add_run("R1-X-N1-fake-r1", block=block)
    result = score("R1-X-N1-fake-r1")
    made = (bench.root / "runs" / "R1-X-N1-fake-r1" / "score").exists()
    if not result["rendered"] and not made:
        return "skipped", "no score folder"
    return "rendered", "score folder made"


def _tree_used(expected):
    """Return an action that scores the test run and reports the trees it used, main part first."""
    def action(bench):
        result = score(RUN_ID)
        trees = [r["tree"] for r in result["parts"]]
        run_dir = bench.root / "runs" / RUN_ID
        both = (run_dir / "score" / "master.mp4").is_file() and (run_dir / "score" / "f1" / "master.mp4").is_file()
        return ("tree_ok" if trees == expected and both else "tree_wrong"), trees
    return action


def _no_cache(bench):
    """Score the test run and check the logged command has the no-cache flag and no thread flag."""
    score(RUN_ID)
    log_text = (bench.root / "runs" / RUN_ID / "score" / "render.stdout.log").read_text(encoding="utf-8")
    good = "--nocache" in log_text and "--encode" in log_text and "thread" not in log_text.lower()
    return ("no_cache_ok" if good else "no_cache_bad"), log_text.strip()


def _srt(bench):
    """Score the test run and check that the srt wrapper ran."""
    score(RUN_ID)
    marker = bench.root / "runs" / RUN_ID / "score" / "render" / "srt-called.txt"
    return ("srt_ok" if marker.is_file() else "srt_bad"), str(marker.is_file())


def _artifact(bench):
    """Score the test run and check artifacts.json holds the master's size and SHA-256."""
    result = score(RUN_ID)
    data = json.loads((bench.root / "runs" / RUN_ID / "artifacts.json").read_text(encoding="utf-8"))
    entry = data["files"][0]
    master = Path(result["master"])
    row = json.loads((master.parent / "row.json").read_text(encoding="utf-8"))
    good = (data["schema"] == 1 and entry["kind"] == "scorer-master" and entry["writer"] == "S08"
            and entry["sha256"] == record.sha256(master) and entry["size"] == master.stat().st_size
            and row["output_sha256"] == entry["sha256"] and row["user_s"] is not None and row["max_rss_bytes"]
            and (master.parent / "probe.json").is_file() and (master.parent / "render.machine-start.json").is_file())
    return ("artifact_ok" if good else "artifact_bad"), entry["path"]


def _rerun_kept(bench):
    """A failed render, then a good one: the failed attempt is kept aside and the second renders."""
    bench.write_arm(dict(_base_arm(), env={"FAKE_MODE": "fail"}))
    try:
        score(RUN_ID)
    except Internal:
        pass
    bench.write_arm(_base_arm())
    result = score(RUN_ID)
    run_dir = bench.root / "runs" / RUN_ID
    kept = (run_dir / "score" / "render.failed-1").is_dir() and (run_dir / "score" / "row.json.failed-1").is_file()
    again = score(RUN_ID)
    return ("kept" if kept and result["rendered"] and not again["rendered"] else "lost"), str(kept)


def _prose(bench):
    """An arm whose master_matched is prose, not a command."""
    bench.write_arm(dict(_base_arm(), render=dict(_base_arm()["render"],
                                                  master_matched="x264 medium, crf 16, yuv420p")))
    return _render(bench)


def _disk(bench):
    """The disk gate trips before the render."""
    def full():
        raise machine.DiskLow("1 GB free")
    machine.gate = full
    return _render(bench)


def _gate_pass(bench):
    """Let the gate return and check that the render ran after it."""
    bench.add_run(RUN_ID)
    result = score(RUN_ID)
    return ("gate_passed_rendered" if result["rendered"] else "gate_passed_not_rendered"), result["master"]


def _gate_fail(bench):
    """Make the gate raise, and check that no render folder was made."""
    bench.add_run(RUN_ID)

    def broken_gate():
        raise RuntimeError("gate failed")
    machine.gate = broken_gate
    try:
        score(RUN_ID)
    except RuntimeError:
        pass
    made = (bench.root / "runs" / RUN_ID / "score" / "render").exists()
    return ("gate_blocked" if not made else "rendered_before_gate"), str(made)


def run_self_test():
    """Run every check, print one line each, and return 0 when all pass, 1 otherwise."""
    _ensure_master()
    checks = [
        # name, pass (setup, action), fail (setup, action), expected outcome of each
        ("block-skip",
         (_nothing, lambda b: _block_run(b, "A")),
         (_nothing, lambda b: _block_run(b, "")),
         "skipped", "bad_input"),
        ("f1-and-n1-masters",
         (lambda b: b.add_run(RUN_ID, f1=True), _tree_used(["tree.tar", F1_TREE])),
         (lambda b: (b.add_run(RUN_ID, f1=True), (b.root / "runs" / RUN_ID / F1_TREE).unlink()), _render),
         "tree_ok", "bad_input"),
        ("arm-match",
         (_nothing, _render),
         (lambda b: b.write_json(b.root / "arms" / "fake.json", dict(_base_arm(), arm="other")), _render),
         "rendered", "bad_input"),
        ("no-cache-flag",
         (_nothing, _no_cache),
         (lambda b: b.write_arm(dict(_base_arm(), render=dict(_base_arm()["render"], nocache_flag=""))), _render),
         "no_cache_ok", "bad_input"),
        ("srt-wrap",
         (_nothing, _srt),
         (lambda b: (b.root / "log" / "run-mode.json").unlink(), _render),
         "srt_ok", "bad_input"),
        ("env-check",
         (_nothing, _render),
         (lambda b: b.write_arm(dict(_base_arm(), required_env={"DO_NOT_TRACK": "0"})), _render),
         "rendered", "bad_input"),
        ("artifacts",
         (_nothing, _artifact),
         (lambda b: b.write_arm(dict(_base_arm(), env={"FAKE_MODE": "none"})), _render),
         "artifact_ok", "internal"),
        ("gate-first",
         (_nothing, _gate_pass),
         (_nothing, _gate_fail),
         "gate_passed_rendered", "gate_blocked"),
        ("failed-attempt-kept",
         (_nothing, _rerun_kept),
         (_nothing, _disk),
         "kept", "bad_input"),
        ("command-not-prose",
         (_nothing, _render),
         (_nothing, _prose),
         "rendered", "bad_input"),
    ]
    all_ok = True
    for name, (p_setup, p_action), (f_setup, f_action), p_expect, f_expect in checks:
        p_outcome, p_detail = _case(p_setup, p_action)
        f_outcome, f_detail = _case(f_setup, f_action)
        ok = p_outcome == p_expect and f_outcome == f_expect
        all_ok = all_ok and ok
        print(f"{'PASS' if ok else 'FAIL'} {name}: pass case {p_outcome} ({p_detail}); "
              f"fail case {f_outcome} ({f_detail})")
    return EXIT_OK if all_ok else EXIT_SELFTEST


def main(argv):
    """Parse the command line, score one run, and return the exit code."""
    parser = argparse.ArgumentParser(description="S08 score_render: no-cache master render of one run")
    parser.add_argument("run_id", nargs="?", help="run id, for example R1-C-N1-movas-r2")
    parser.add_argument("--part", default="all", choices=["main", "f1", "all"],
                        help="main renders tree.tar, f1 renders tree-f1.tar, all both where present")
    parser.add_argument("--self-test", action="store_true", help="run every check")
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    if not args.run_id:
        parser.print_usage(sys.stderr)
        return EXIT_BAD
    try:
        score(args.run_id, args.part)
    except BadInput as exc:
        log(f"bad input: {exc}")
        return EXIT_BAD
    except Internal as exc:
        log(f"internal error: {exc}")
        return EXIT_INTERNAL
    except Exception as exc:  # noqa: BLE001 - any other failure is internal (exit 3)
        log(f"internal error: {type(exc).__name__}: {exc}")
        return EXIT_INTERNAL
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
