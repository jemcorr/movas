#!/usr/bin/env python3
"""S08 score_render: the scorer's no-cache master render of one run (harness 7 S08, rubric 3.1 steps 1 and 2).

Usage:
    uv run scripts/score_render.py <run id>
    uv run scripts/score_render.py --self-test

`prepare.py render-folder` unpacks the run's tree into `runs/<run id>/score/render/`.
The arm's `render.master_matched` command runs with `render.nocache_flag` through
`sandbox.wrap`, under the lock and the machine gate. The master goes to `score/master.mp4`,
the log to `score/render.log`, and the master's path, size and SHA-256 into `artifacts.json` (rubric A21).

Exit 0: the script ran. A block A or J run renders nothing and still exits 0.
Exit 2: bad input. Exit 3: internal error, or the render failed.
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
F1_TREE = "tree-after-f1.tar"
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


def add_artifact(run_dir, master):
    """Add or replace the master's path, size and SHA-256 in `artifacts.json` (rubric A21)."""
    target = run_dir / "artifacts.json"
    data = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}
    entries = [e for e in data.get("artifacts", []) if e.get("path") != str(master)]
    entries.append({"path": str(master), "size": master.stat().st_size, "sha256": record.sha256(master)})
    data["artifacts"] = entries
    target.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def score(run_id):
    """Render the no-cache master of run `run_id` and return a dict of what was done.

    Blocks A and J render nothing. A run whose `session-after-f1.jsonl` exists is an F1 run
    and renders `tree-after-f1.tar`. Every other run renders `tree.tar`.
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

    tree = run_dir / (F1_TREE if (run_dir / F1_MARK).is_file() else "tree.tar")
    if not tree.is_file():
        raise BadInput(f"tree archive {tree} is missing")
    score_dir = run_dir / "score"
    render_dir = score_dir / "render"
    if render_dir.exists():
        raise BadInput(f"{render_dir} already exists; a scored render is not overwritten")

    env = sandbox.env(arm, render_dir)
    fails = sandbox.env_check(env, arm, render_dir)
    if fails:
        raise BadInput("env check failed: " + "; ".join(fails))

    with lock.held(Path(benchlib.BENCH) / "log" / "busy.lock"):
        machine.gate()
        score_dir.mkdir(exist_ok=True)
        render_folder(tree, arm_name, render_dir)
        cmd = sandbox.wrap(argv, render_dir, arm, run_mode=run_mode)
        log(f"rendering {run_id} in {render_dir / 'work'}")
        proc = subprocess.run(cmd, cwd=render_dir / "work", env=env, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, check=False)
        (score_dir / "render.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
        if proc.returncode != 0:
            raise Internal(f"render exited {proc.returncode}; see {score_dir / 'render.log'}")
        produced = render_dir / "work" / "out" / "master.mp4"
        if not produced.is_file():
            raise Internal(f"render wrote no out/master.mp4; see {score_dir / 'render.log'}")
        master = score_dir / "master.mp4"
        shutil.copyfile(produced, master)
        add_artifact(run_dir, master.resolve())
    log(f"stored {master}")
    return {"rendered": True, "block": block, "tree": tree.name, "master": str(master), "argv": cmd}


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
        names = ["tree.tar", "tree-after-f1.tar"] if f1 else ["tree.tar"]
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
    """Return an action that scores the test run and reports the tree it used."""
    def action(bench):
        result = score(RUN_ID)
        return ("tree_ok" if result["tree"] == expected else "tree_wrong"), result["tree"]
    return action


def _no_cache(bench):
    """Score the test run and check the logged command has the no-cache flag and no thread flag."""
    score(RUN_ID)
    log_text = (bench.root / "runs" / RUN_ID / "score" / "render.log").read_text(encoding="utf-8")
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
    entry = data["artifacts"][0]
    master = Path(result["master"])
    good = entry["sha256"] == record.sha256(master) and entry["size"] == master.stat().st_size
    return ("artifact_ok" if good else "artifact_bad"), entry["path"]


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
        ("f1-tree",
         (lambda b: b.add_run(RUN_ID, f1=True), _tree_used("tree-after-f1.tar")),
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
    parser.add_argument("--self-test", action="store_true", help="run every check")
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    if not args.run_id:
        parser.print_usage(sys.stderr)
        return EXIT_BAD
    try:
        score(args.run_id)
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
