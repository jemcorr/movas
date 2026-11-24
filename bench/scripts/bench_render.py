"""S15 bench_render.py: block G, render speed (harness 7 S15; rubric 2.4 with A13, A14, A25, A28, A33).

  bench_render.py round <cell> <n>        render every arm once for round n of one cell
  bench_render.py g0 <arm> --project DIR  G0: the first build and the first master render of a
                                          new install (rubric 2.4), on an APFS clone of DIR
  bench_render.py table                   write render/G/table.json from the rounds on disk
  bench_render.py --self-test             run the self-test

Exit codes: 0 ran, 2 bad input (the disk gate included), 3 internal error (a failed self-test too).

Paths under $BENCH (the spec leaves them open):
  render/G/<arm>/<cell>-r<n>[-<source>]-a<attempt>/   one render: work/out/master.mp4, row.json,
      render.stdout.log and render.stderr.log (apart), render.time.txt (/usr/bin/time -l),
      render.machine-start.json (the gate's state with its samples), render.machine-end.json,
      probe.json (ffprobe of the output), artifacts.json (the output, kind render-output)
  render/G/<arm>/G0-a<attempt>/                       the G0 render, same files, plus build.* files
  render/G/rounds/<cell>-r<n>-a<attempt>.json         one round: mode, valid, failures, rows
  render/G/table.json                                 the table

A row holds wall, exit code, CPU time (user, sys), peak RSS, the load trace every 5 s, output
bytes and SHA-256 besides the fields of 2.4. The sandbox share per arm is read from the newest
row of log/gate-gpu.json by `time` (row format: docs/bench/integration-notes-B.md).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shlex
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import benchlib
from benchlib import lock, machine, media, ocr, record, sandbox, spec, vis

CAP_SECONDS = 30 * 60
WATCH_SECONDS = 2  # rubric A37: foreign CPU every 2 s during a render
CELLS = ("G1", "G1d", "G2", "G3", "G4", "G5")
A13_CELLS = ("G3", "G4", "G5")
PATCH_FOR = {"G3": "N1", "G4": "N3"}
KIN = "kinetograph"
KIN_CELLS = ("G1", "G2", "G5")
KIN_SOURCES = ("remotion", "hyperframes")
REMOTION = "remotion"
SSIM_MEDIAN_MIN = 0.95
SSIM_MIN_MIN = 0.85
SANDBOX_NOTE_POINTS = 10
STORED_MODE = {"sandbox": "srt", "account": "account", "open": "open"}
PREPARE_OVERRIDE = None
SELF_DIR = Path(__file__).resolve().parent / "testdata" / "S15"


class BadInput(Exception):
    """Exit 2."""


class Internal(Exception):
    """Exit 3."""


def bench() -> Path:
    return Path(benchlib.BENCH)


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def now_iso() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BadInput(f"cannot read JSON {path}: {exc}") from exc


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def rule(name, passed, measured, expected, detail):
    """A rule result, as harness 7.0 gives it."""
    return {"rule": name, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


# ---------------------------------------------------------------- pure rules

def share_pct(part, whole):
    """Whole percentage of part over whole, rounded half up. None when a value is missing or whole is 0."""
    if part is None or not whole:
        return None
    return int(Decimal(str(100 * part / whole)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def whole(value):
    """A percentage from the gate, as a whole number. None stays None."""
    if value is None:
        return None
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def is_whole_percent(value) -> bool:
    """A share is a whole percentage: an int from 0 up, or None when missing."""
    return value is None or (type(value) is int and value >= 0)


def counts_a13(cell, k4, det_class):
    """Return (counted, detail) for one G3, G4 or G5 time (rubric A13).

    G3 counts when S18 reports k4.pass_n1 and G4 when it reports k4.pass_n3. G5 counts when
    the determinism class of its output against ref-render/master.mp4 is identical or noise.
    """
    if cell in ("G1", "G1d", "G2"):
        return True, "no A13 condition on this cell"
    if cell in ("G3", "G4"):
        key = "pass_n1" if cell == "G3" else "pass_n3"
        if k4 is None:
            return False, "no K4 report from S18"
        return k4.get(key) is True, f"k4.{key} is {k4.get(key)!r}"
    if det_class is None:
        return False, "no determinism class for the G5 output"
    return det_class in ("identical", "noise"), f"determinism class {det_class}"


def encoder_for(arm, cell) -> str:
    """The encoder of a row (A28): the arm's default hardware encoder on G1d, x264 otherwise."""
    hardware = str((arm.get("render") or {}).get("hardware_default") or "").strip()
    if cell == "G1d" and hardware:
        return hardware
    return "x264"


def stored_mode(run_mode: str) -> str:
    """The mode a row stores: srt in the sandbox mode, account in the account mode (A33)."""
    if run_mode not in STORED_MODE:
        raise BadInput(f"run mode {run_mode!r} is not sandbox, account or open")
    return STORED_MODE[run_mode]


def round_valid(failures) -> bool:
    """A round is invalid when the gate failed during any of its renders."""
    return not failures


def outside_busy(own, found) -> list:
    """The busy process names that have a pid outside `own`. `found` maps each name to its pids."""
    return [name for name in machine.BUSY_PROCESSES
            if any(pid not in own for pid in found.get(name, []))]


def redraw_count(text: str, regex: str):
    """The redraw count, read with the arm's regex: its first group as an integer. None when unavailable."""
    if not regex:
        return None
    match = re.search(regex, text, re.MULTILINE)
    if match is None or not match.groups() or match.group(1) is None:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def redraw_s4_fields(cell: str, text: str, render: dict) -> dict:
    """Row fields for the S4 redraw count (claim 7). Only a G3 row gets them.

    `redraw_frames_s4` is written only when the arm's `redraw_count_s4_regex` matches the log, so a
    reader never sees a None where it expects a number. Otherwise `redraw_frames_s4_unread` says why.
    """
    if cell != "G3":
        return {}
    regex = str(render.get("redraw_count_s4_regex") or "")
    if not regex:
        return {"redraw_frames_s4_unread": "the arm JSON has no redraw_count_s4_regex"}
    count = redraw_count(text, regex)
    if count is None:
        return {"redraw_frames_s4_unread": "redraw_count_s4_regex did not match the render log"}
    return {"redraw_frames_s4": count}


def parity_result(ssims, pins_read, pins_total) -> dict:
    """Kinetograph parity (2.4): median SSIM 0.95 or more, minimum 0.85 or more, every pinned string read."""
    if not ssims:
        return {"pass": False, "ssim_median": None, "ssim_min": None,
                "pins_read": pins_read, "pins_total": pins_total}
    median = statistics.median(ssims)
    minimum = min(ssims)
    ok = (median >= SSIM_MEDIAN_MIN and minimum >= SSIM_MIN_MIN
          and pins_total > 0 and pins_read == pins_total)
    return {"pass": ok, "ssim_median": round(median, 4), "ssim_min": round(minimum, 4),
            "pins_read": pins_read, "pins_total": pins_total}


def tokens(value, what) -> list:
    """A command as argv tokens, from a list or a shell-style string."""
    if isinstance(value, list) and value and all(isinstance(t, str) for t in value):
        return list(value)
    if isinstance(value, str) and value.strip():
        return shlex.split(value)
    raise BadInput(f"{what} is empty or not a command")


def g1d_differs(arm) -> bool:
    render = arm.get("render") or {}
    default = str(render.get("master_default") or "").strip()
    matched = str(render.get("master_matched") or "").strip()
    return bool(default) and default != matched


def jobs(arm_name, arm, cell):
    """The renders of one arm in one cell. A list of sources (None for the arm's own tree)."""
    if arm_name == KIN:
        return list(KIN_SOURCES) if cell in KIN_CELLS else []
    if cell == "G1d" and not g1d_differs(arm):
        return []
    return [None]


def cell_argv(arm, cell) -> list:
    """The command of a cell, without the sandbox prefix.

    G1, G1d and G2 add the arm's no-cache flag. An incremental arm with no flag is refused,
    because its cache could not be cleared. G3, G4 and G5 run the matched command unchanged.
    """
    render = arm.get("render") or {}
    key = {"G1d": "master_default", "G2": "preview"}.get(cell, "master_matched")
    argv = tokens(render.get(key), f"render.{key}")
    if cell in ("G1", "G1d", "G2"):
        flag = str(render.get("nocache_flag") or "").strip()
        if flag:
            argv += shlex.split(flag)
        elif render.get("incremental") is True:
            raise BadInput(f"render.nocache_flag is empty for an incremental arm, so {cell} cannot clear the cache")
    return argv


def thread_fields(arm, arm_name):
    """The threads per encoder process and the encoder process count, which every row states (A14)."""
    render = arm.get("render") or {}
    for key in ("threads_per_encoder", "encoder_processes"):
        if render.get(key) is None:
            raise BadInput(f"arm {arm_name} does not state render.{key} (rubric A14)")
    return render["threads_per_encoder"], render["encoder_processes"]


def order_arms(entry: dict, n: int) -> list:
    """The arms of round n in the order file's rotation: the rows of that replicate, by position."""
    rows = [r for r in entry["rows"] if r.get("replicate") == n]
    if not rows:
        raise BadInput(f"no block G row for round {n} in the order file")
    rows.sort(key=lambda r: r.get("position", 0))
    arms = [r["arm"] for r in rows]
    if len(set(arms)) != len(arms):
        raise BadInput(f"round {n} lists an arm twice")
    return arms


def validate_cell(cell: str) -> None:
    if cell == "G0":
        raise BadInput("G0 is not a round cell: run `bench_render.py g0 <arm> --project DIR` during setup")
    if cell not in CELLS:
        raise BadInput(f"cell {cell!r} is not one of {', '.join(CELLS)}")


def block_g_entry(paths):
    """Return (round label, draw entry) for the one order file that holds the block G draw."""
    hits = []
    for path in paths:
        for entry in read_json(path).get("entries", []):
            if entry.get("kind") == "draw" and entry.get("block") == "G":
                hits.append((path.stem, entry))
    if len(hits) != 1:
        raise BadInput(f"expected one block G draw in order/, found {len(hits)}")
    return hits[0]


# ---------------------------------------------------------------- machine and processes

def ac_power() -> bool:
    """True when pmset reports AC power."""
    out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, check=False).stdout
    return "AC Power" in out


def pids_by_name() -> dict:
    """The pids of each busy process name (machine.BUSY_PROCESSES), from pgrep."""
    found = {}
    for name in machine.BUSY_PROCESSES:
        out = subprocess.run(["pgrep", "-x", name], capture_output=True, text=True, check=False).stdout
        found[name] = [int(p) for p in out.split() if p.isdigit()]
    return found


def own_pids(render_pid: int) -> set:
    """The driver's ancestors and the render's descendants. Their processes are not competing load."""
    out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, check=False).stdout
    children, parents = {}, {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            pid, ppid = int(parts[0]), int(parts[1])
            children.setdefault(ppid, []).append(pid)
            parents[pid] = ppid
    seen = set()
    pid = os.getpid()
    while pid and pid not in seen:
        seen.add(pid)
        pid = parents.get(pid, 0)
    tree, todo = set(), [render_pid]
    while todo:
        current = todo.pop()
        if current not in tree:
            tree.add(current)
            todo.extend(children.get(current, []))
    return seen | tree


class Watch:
    """Checks AC power and competing busy processes while one render runs, and records the
    load and the foreign CPU (rubric A37).

    Each check appends `[seconds since start, load1, foreign cores]` to `trace`. At `stop()`,
    a mean foreign CPU above `machine.FOREIGN_LIMIT_CORES` adds a failure, so the round is
    void and redone whole. `foreign_mean` keeps that mean.
    """

    def __init__(self, pid: int, period: float):
        self.pid = pid
        self.period = period
        self.failures: list = []
        self.trace: list = []
        self.meter = machine.ForeignCPU(roots=(pid,))
        self.foreign_mean = None
        self._t0 = time.monotonic()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join()
        self.meter.sample()
        mean = self.meter.mean()
        self.foreign_mean = None if mean is None else round(mean, 3)
        if machine.foreign_over(self.meter):
            self.failures.append(f"{now_iso()}: foreign CPU {mean:.2f} cores over the render, "
                                 f"above {machine.FOREIGN_LIMIT_CORES} (rubric A37)")

    def _loop(self) -> None:
        while True:
            self.check()
            if self._stop.wait(self.period):
                return

    def check(self) -> None:
        cores = self.meter.sample()
        self.trace.append([round(time.monotonic() - self._t0, 1), round(os.getloadavg()[0], 3),
                           None if cores is None else round(cores, 3)])
        reasons = []
        if not ac_power():
            reasons.append("not on AC power")
        busy = outside_busy(own_pids(self.pid), pids_by_name())
        if busy:
            reasons.append("busy outside the render: " + ", ".join(busy))
        if reasons:
            self.failures.append(f"{now_iso()}: " + "; ".join(reasons))


def timed_run(argv, cwd: Path, env: dict, folder: Path, cap: float, period: float,
              name: str = "render", start_state=None) -> dict:
    """Run argv from process start to exit on a monotonic clock, under the cap. Return the facts.

    Writes `<name>.stdout.log` and `<name>.stderr.log` apart, `<name>.time.txt` from
    `/usr/bin/time -l` (CPU time and peak RSS of the tree it waits for), and the machine
    state before (`start_state`, the gate's) and after. No file is overwritten.
    """
    folder = Path(folder)
    files = {k: folder / f"{name}.{suffix}" for k, suffix in (
        ("stdout", "stdout.log"), ("stderr", "stderr.log"), ("time", "time.txt"),
        ("machine_start", "machine-start.json"), ("machine_end", "machine-end.json"))}
    for path in files.values():
        if path.exists():
            raise Internal(f"{path} exists; a render record is never overwritten")
    write_json(files["machine_start"], start_state if start_state is not None else machine.state())
    started = now_iso()
    t0 = time.monotonic()
    full = ["/usr/bin/time", "-l", "-o", str(files["time"]), *[str(a) for a in argv]]
    with files["stdout"].open("wb") as out, files["stderr"].open("wb") as err:
        proc = subprocess.Popen(full, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=err, start_new_session=True)
        watch = Watch(proc.pid, period)
        watch.start()
        capped = False
        try:
            code = proc.wait(timeout=cap)
        except subprocess.TimeoutExpired:
            capped = True
            os.killpg(proc.pid, signal.SIGKILL)
            code = proc.wait()
        wall = time.monotonic() - t0
        watch.stop()
    write_json(files["machine_end"], machine.state())
    cpu = machine.parse_time_l(files["time"].read_text(encoding="utf-8", errors="replace")
                               if files["time"].is_file() else "")
    return {"exit_code": code, "wall_s": round(wall, 3), "capped": capped,
            "start": started, "end": now_iso(), "gate_failures": watch.failures,
            "foreign_mean_cores": watch.foreign_mean,
            "user_s": cpu["user_s"], "sys_s": cpu["sys_s"], "max_rss_bytes": cpu["max_rss_bytes"],
            "time_scope": "/usr/bin/time -l: the render process and the descendants it waited for",
            "trace": watch.trace, **{f"{k}_file": p.name for k, p in files.items()}}


def probe_json(path: Path):
    """ffprobe format and streams of an output, parsed. None when ffprobe fails."""
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                          capture_output=True, text=True, check=False)
    try:
        return json.loads(proc.stdout) if proc.returncode == 0 else None
    except ValueError:
        return None


def gate_now(dest_dir: Path) -> dict:
    """The machine gate before a render. The disk gate's stop is bad input (exit 2)."""
    try:
        return machine.gate()
    except machine.DiskLow as exc:
        raise BadInput(f"disk gate: {exc}") from exc


def output_record(folder: Path, output: Path) -> dict:
    """Output bytes, SHA-256 and ffprobe data of a render; the output goes into artifacts.json."""
    if not output.is_file():
        return {"output": None, "output_sha256": None, "output_bytes": None}
    probe = probe_json(output)
    write_json(folder / "probe.json", probe)
    record.add_artifacts(folder, [(output, "render-output")], "S15")
    return {"output": str(output), "output_sha256": record.sha256(output), "output_bytes": output.stat().st_size}


def make_folder(tree: Path, arm_name: str, folder: Path) -> None:
    """Make the render folder with `prepare.py render-folder` (harness 3.9)."""
    script = PREPARE_OVERRIDE or bench() / "scripts" / "prepare.py"
    proc = subprocess.run([sys.executable, str(script), "render-folder", str(tree),
                           "--arm", arm_name, "--out", str(folder)],
                          capture_output=True, text=True, check=False)
    if proc.returncode == 2:
        raise BadInput(f"render-folder refused: {proc.stderr.strip()}")
    if proc.returncode != 0:
        raise Internal(f"render-folder exited {proc.returncode}: {proc.stderr.strip()}")


def apply_patch(work: Path, arm_name: str, arm: dict, cell: str) -> None:
    """Apply the fixed patch of G3 (N1) or G4 (N3) to the render's tree, before the timer starts."""
    key = PATCH_FOR[cell]
    rel = (arm.get("patches") or {}).get(key)
    if not rel:
        raise BadInput(f"arm {arm_name} has no patch {key} for {cell}")
    patch = bench() / "arms" / arm_name / rel
    if not patch.is_file():
        raise BadInput(f"patch file missing: {patch}")
    proc = subprocess.run(["patch", "-p1", "--batch", "--no-backup-if-mismatch",
                           "-d", str(work), "-i", str(patch)],
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise BadInput(f"patch {key} did not apply to {arm_name}: {proc.stdout}{proc.stderr}".strip())


# ---------------------------------------------------------------- round

def load_arm(name: str) -> dict:
    path = bench() / "arms" / f"{name}.json"
    if not path.is_file():
        raise BadInput(f"no arm JSON {path}")
    arm = read_json(path)
    if arm.get("arm") != name:
        raise BadInput(f"{path} names arm {arm.get('arm')!r}")
    return arm


def next_attempt(rounds_dir: Path, cell: str, n: int) -> int:
    return len(list(rounds_dir.glob(f"{cell}-r{n}-a*.json"))) + 1


def render_one(ctx: dict, arm_name: str, cell: str, n: int, source, attempt: int) -> Path:
    """Render one arm once (or one source of Kinetograph). Return the path of its row.json."""
    arm = load_arm(arm_name)
    argv = cell_argv(arm, cell)
    threads, processes = thread_fields(arm, arm_name)
    tag = f"{cell}-r{n}" + (f"-{source}" if source else "") + f"-a{attempt}"
    folder = bench() / "render" / "G" / arm_name / tag
    tree = bench() / "templates" / (source or arm_name) / "ref"
    if not tree.is_dir():
        raise BadInput(f"no reference template {tree}")
    make_folder(tree, arm_name, folder)
    work = folder / "work"
    if not work.is_dir():
        raise Internal(f"render-folder made no work/ in {folder}")
    if cell in PATCH_FOR:
        apply_patch(work, arm_name, arm, cell)
    env = sandbox.env(arm, folder)
    fails = sandbox.env_check(env, arm, folder)
    if fails:
        raise BadInput("launch environment check failed: " + "; ".join(fails))
    wrapped = sandbox.wrap(argv, folder, arm, run_mode=ctx["run_mode"])
    with lock.held(bench() / "log" / "busy.lock"):
        gate_state = gate_now(folder)
        log(f"rendering {arm_name} {tag}")
        facts = timed_run(wrapped, work, env, folder, CAP_SECONDS, WATCH_SECONDS, "render", gate_state)
    text = "\n".join((folder / f).read_text(encoding="utf-8", errors="replace")
                     for f in ("render.stdout.log", "render.stderr.log"))
    output = work / "out" / "master.mp4"
    out_rec = output_record(folder, output)
    render = arm.get("render") or {}
    row = {
        "arm": arm_name,
        "block": "G",
        "cell": cell,
        "n": n,
        "round": ctx["label"],
        "attempt": attempt,
        "source": source,
        "mode": ctx["stored"],
        "srt": wrapped != argv,
        "command": shlex.join(argv),
        "wall_s": facts["wall_s"],
        "exit_code": facts["exit_code"],
        "capped": facts["capped"],
        "start": facts["start"],
        "end": facts["end"],
        "load_1min_before": round(gate_state["loadavg"][0], 2),
        "gate_failures": facts["gate_failures"],
        **out_rec,
        "log": str(folder / "render.stdout.log"),
        "stderr_log": str(folder / "render.stderr.log"),
        "user_s": facts["user_s"],
        "sys_s": facts["sys_s"],
        "max_rss_bytes": facts["max_rss_bytes"],
        "time_scope": facts["time_scope"],
        "trace": facts["trace"],
        "machine_start": facts["machine_start_file"],
        "machine_end": facts["machine_end_file"],
        "redraw_frames": redraw_count(text, str(render.get("redraw_count_regex") or "")),
        **redraw_s4_fields(cell, text, render),
        "encoder": encoder_for(arm, cell),
        "threads_per_encoder": threads,
        "encoder_processes": processes,
        "hardware_default": str(render.get("hardware_default") or ""),
    }
    row_path = folder / "row.json"
    write_json(row_path, row)
    return row_path


def cmd_round(cell: str, n: int) -> int:
    validate_cell(cell)
    if n < 1:
        raise BadInput("the round number starts at 1")
    try:
        run_mode = sandbox.mode()
    except (OSError, ValueError, KeyError) as exc:
        raise BadInput(f"log/run-mode.json is missing or unreadable: {exc}") from exc
    label, entry = block_g_entry(sorted((bench() / "order").glob("*.json")))
    arm_names = order_arms(entry, n)
    machine.ensure_env_log(label)
    rounds_dir = bench() / "render" / "G" / "rounds"
    attempt = next_attempt(rounds_dir, cell, n)
    ctx = {"label": label, "run_mode": run_mode, "stored": stored_mode(run_mode)}
    rows, failures = [], []
    for name in arm_names:
        for source in jobs(name, load_arm(name), cell):
            row_path = render_one(ctx, name, cell, n, source, attempt)
            row = read_json(row_path)
            rows.append(str(row_path))
            for reason in row["gate_failures"]:
                failures.append(f"{name}{'/' + source if source else ''}: {reason}")
    doc = {
        "attempt": attempt,
        "block": "G",
        "cell": cell,
        "n": n,
        "round": label,
        "mode": ctx["stored"],
        "date": now_iso(),
        "arms": arm_names,
        "valid": round_valid(failures),
        "failures": failures,
        "rows": rows,
    }
    write_json(rounds_dir / f"{cell}-r{n}-a{attempt}.json", doc)
    verdict = "valid" if doc["valid"] else "INVALID: the gate failed during it, so redo the round whole"
    log(f"round {cell} n={n} attempt={attempt}: {verdict}")
    return 0


# ---------------------------------------------------------------- table

def k4_report(arm: str):
    """The k4 object of S18 for one arm, or None when S18 has not reported it."""
    path = bench() / "render" / "K" / arm / "determinism.json"
    if not path.is_file():
        return None
    return read_json(path).get("k4")


def det_class(output, reference):
    """The class of one pair of files from `determinism.py compare` (harness S18)."""
    if output is None or not Path(reference).is_file():
        return None
    script = bench() / "scripts" / "determinism.py"
    film = bench() / "frozen" / "film.md"
    keep = Path(output).parent.parent.parent / "compare-ref.json"
    argv = [sys.executable, str(script), "compare", str(output), str(reference), "--keep", str(keep)]
    if film.is_file():
        argv += ["--film-md", str(film)]
    proc = subprocess.run(argv, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise Internal(f"determinism.py compare exited {proc.returncode}: {proc.stderr.strip()}")
    try:
        return json.loads(proc.stdout)["class"]
    except (ValueError, KeyError) as exc:
        raise Internal(f"determinism.py compare printed no class: {exc}") from exc


def kinetograph_parity(output, source_output):
    """SSIM of the output against the source tool's render, and the pinned strings OCR reads in it (2.4)."""
    if output is None or source_output is None:
        return None
    frames = min(media.probe(output)["frames"], media.probe(source_output)["frames"])
    ssims = vis.ssim_frames(output, source_output, 0, frames - 1)
    pins = spec.pins(bench() / "frozen" / "film.md")
    read = 0
    for pin in pins:
        if all(ocr.contains(next(media.frames(output, f, f)), pin["text"]) for f in pin["frames"]):
            read += 1
    return parity_result(ssims, read, len(pins))


def load_rounds():
    docs = []
    for path in sorted((bench() / "render" / "G" / "rounds").glob("*.json")):
        docs.append(read_json(path))
    return docs


def chosen_rounds(docs):
    """Pick per (cell, n) the valid round with the highest attempt. Return (chosen, lost)."""
    chosen, lost = {}, []
    for doc in docs:
        if not doc["valid"]:
            lost.append({"cell": doc["cell"], "n": doc["n"], "attempt": doc["attempt"],
                         "failures": doc["failures"]})
            continue
        key = (doc["cell"], doc["n"])
        if key not in chosen or doc["attempt"] > chosen[key]["attempt"]:
            chosen[key] = doc
    return chosen, lost


def enrich(rows: list) -> None:
    """Add the results that the rules read: k4, the G5 class and the Kinetograph parity."""
    index = {(r["arm"], r["cell"], r["n"], r.get("source")): r for r in rows}
    for r in rows:
        r["ref"] = str(bench() / "templates" / (r.get("source") or r["arm"]) / "ref-render" / "master.mp4")
        r["k4"] = k4_report(r["arm"]) if r["cell"] in ("G3", "G4") else None
        r["det_class"] = det_class(r["output"], r["ref"]) if r["cell"] == "G5" else None
        r["parity"] = None
        if r["arm"] == KIN and r["cell"] in KIN_CELLS:
            src = index.get((r["source"], r["cell"], r["n"], None))
            r["parity"] = kinetograph_parity(r["output"], src["output"] if src else None)


def count_row(r: dict):
    """Return (counted, detail) for one row, under the cap, A13 and the Kinetograph parity."""
    if r["capped"]:
        return False, "capped at 30 minutes"
    counted, detail = counts_a13(r["cell"], r.get("k4"), r.get("det_class"))
    if r["arm"] == KIN:
        if r.get("parity") is None:
            return False, "no parity report against the source render"
        if not r["parity"]["pass"]:
            return False, "parity fails (2.4)"
    return counted, detail


def cell_key(r: dict) -> str:
    """Kinetograph's times are kept apart by source; other arms have one time per cell."""
    return f"{r['cell']}/{r['source']}" if r["arm"] == KIN else r["cell"]


def build_table(rows: list, arms_meta: dict, gate: dict, run_mode: str, lost: list) -> dict:
    """Assemble the table from enriched rows. Pure: the I/O happened in enrich."""
    share_key = "srt" if run_mode == "sandbox" else None
    rules = []
    for r in rows:
        r["counted"], r["count_detail"] = count_row(r)
        if r["cell"] in A13_CELLS and r["arm"] != KIN:
            rules.append(rule(f"A13 {r['cell']}", r["counted"], r["count_detail"], "counted",
                              f"{r['arm']} n={r['n']}"))
        if r["arm"] == KIN and r["parity"] is not None:
            rules.append(rule("2.4 Kinetograph parity", r["parity"]["pass"], r["parity"],
                              "median SSIM 0.95 or more, minimum 0.85 or more, every pinned string read",
                              f"{r['cell']} n={r['n']} source={r['source']}"))

    arms = sorted({r["arm"] for r in rows})
    out_arms = {}
    medians = {}
    for arm in arms:
        arm_rows = [r for r in rows if r["arm"] == arm]
        hardware = str((arms_meta.get(arm, {}).get("render") or {}).get("hardware_default") or "")
        shares = gate.get(arm) or {}
        out_arms[arm] = {
            "cells": {},
            "encoder_default": hardware,
            "threads_per_encoder": arm_rows[0]["threads_per_encoder"],
            "encoder_processes": arm_rows[0]["encoder_processes"],
            "sandbox_share_pct": whole(shares.get(share_key)) if (share_key and arm != KIN) else None,
            "sandbox_note": ("not measured" if arm == KIN else
                             f"{run_mode} mode" if run_mode in sandbox.UNSANDBOXED else None),
        }
        for key in sorted({cell_key(r) for r in arm_rows}):
            krows = [r for r in arm_rows if cell_key(r) == key]
            counted = [r for r in krows if r["counted"]]
            times = [r["wall_s"] for r in counted]
            median = round(statistics.median(times), 3) if times else None
            medians[(arm, key)] = median
            out_arms[arm]["cells"][key] = {
                "rows": len(krows),
                "counted": len(counted),
                "excluded": [r["count_detail"] for r in krows if not r["counted"]],
                "median_s": median,
                "min_s": round(min(times), 3) if times else None,
                "max_s": round(max(times), 3) if times else None,
                "round_wins": 0,
            }

    for arm in arms:
        for key, entry in out_arms[arm]["cells"].items():
            cell = key.split("/")[0]
            remotion = medians.get((REMOTION, cell))
            entry["share_of_remotion_pct"] = share_pct(medians[(arm, key)], remotion)
            if arm == KIN:
                entry["source"] = key.split("/")[1]
            if out_arms[arm]["encoder_default"] and cell in ("G1", "G3", "G4", "G5"):
                entry["note"] = "x264, not this arm's default encoder"
            if arm != REMOTION and arm != KIN:
                a_share = out_arms[arm]["sandbox_share_pct"]
                r_share = out_arms[REMOTION]["sandbox_share_pct"] if REMOTION in out_arms else None
                if (a_share is not None and r_share is not None
                        and abs(a_share - r_share) > SANDBOX_NOTE_POINTS):
                    entry["sandbox_note"] = (f"sandbox-sensitive: {a_share}% for {arm}, "
                                             f"{r_share}% for {REMOTION}")
        g1 = medians.get((arm, "G1"))
        g1d = medians.get((arm, "G1d"))
        out_arms[arm]["g1d_share_of_g1_pct"] = share_pct(g1d, g1)

    winners = {}
    for cell in sorted({r["cell"] for r in rows if r["arm"] != KIN}):
        per_n = {}
        for r in rows:
            if r["arm"] != KIN and r["cell"] == cell and r["counted"]:
                per_n.setdefault(r["n"], []).append(r)
        for n in sorted(per_n):
            best = min(per_n[n], key=lambda r: (r["wall_s"], r["arm"]))
            winners.setdefault(cell, {})[str(n)] = best["arm"]
            out_arms[best["arm"]]["cells"][cell]["round_wins"] += 1

    for entry in out_arms.values():
        for cell_entry in entry["cells"].values():
            if cell_entry["share_of_remotion_pct"] is not None and not is_whole_percent(cell_entry["share_of_remotion_pct"]):
                raise Internal("a share is not a whole percentage")
    return {"run_mode": run_mode, "arms": out_arms, "round_winners": winners,
            "lost_rounds": lost, "rules": rules}


def newest_shares(rows) -> dict:
    """{arm: shares} of each arm's newest gate row, by `time` (the gate-row format of S23)."""
    rows = rows["rows"] if isinstance(rows, dict) else rows
    newest = {}
    for g in rows:
        arm = g.get("arm")
        if arm and (arm not in newest or str(g.get("time", "")) > str(newest[arm].get("time", ""))):
            newest[arm] = g
    return {arm: g.get("shares") for arm, g in newest.items()}


def cmd_g0(arm_name: str, project: str) -> int:
    """G0 (rubric 2.4): the first build and the first master render of a new install, n=1, reported apart.

    The project folder is the untouched project right after the install, before any build
    (made by setup). It is cloned with `prepare.py render-folder` into render/G/<arm>/G0-a<n>/,
    so the setup's own folder is not changed. The arm's `render.build` runs first when the
    arm states one (empty: no separate build step, and the row says so), then
    `master_matched` with no cache flag (nothing is cached in a new install). Both are timed.
    """
    src = Path(project)
    if not src.is_dir():
        raise BadInput(f"no project folder {src}")
    try:
        run_mode = sandbox.mode()
    except (OSError, ValueError, KeyError) as exc:
        raise BadInput(f"log/run-mode.json is missing or unreadable: {exc}") from exc
    arm = load_arm(arm_name)
    render = arm.get("render") or {}
    argv = tokens(render.get("master_matched"), "render.master_matched")
    build = tokens(render["build"], "render.build") if render.get("build") else None
    threads, processes = thread_fields(arm, arm_name)
    base = bench() / "render" / "G" / arm_name
    attempt = len(list(base.glob("G0-a*"))) + 1 if base.is_dir() else 1
    folder = base / f"G0-a{attempt}"
    make_folder(src, arm_name, folder)
    work = folder / "work"
    env = sandbox.env(arm, folder)
    fails = sandbox.env_check(env, arm, folder)
    if fails:
        raise BadInput("launch environment check failed: " + "; ".join(fails))
    row = {"arm": arm_name, "block": "G", "cell": "G0", "n": 1, "attempt": attempt, "source": None,
           "mode": stored_mode(run_mode), "project": str(src.resolve()),
           "threads_per_encoder": threads, "encoder_processes": processes,
           "note": "n=1, reported apart, never in a share (rubric 2.4)"}
    with lock.held(bench() / "log" / "busy.lock"):
        state = gate_now(folder)
        if build:
            wrapped_b = sandbox.wrap(build, folder, arm, run_mode=run_mode)
            b = timed_run(wrapped_b, work, env, folder, CAP_SECONDS, WATCH_SECONDS, "build", state)
            row["build"] = {"command": shlex.join(build), **{k: b[k] for k in (
                "exit_code", "wall_s", "capped", "start", "end", "user_s", "sys_s", "max_rss_bytes", "trace",
                "gate_failures")}}
            state = machine.state()
        else:
            row["build"] = None
            row["build_note"] = "the arm states no render.build: the first render includes any build"
        wrapped = sandbox.wrap(argv, folder, arm, run_mode=run_mode)
        r = timed_run(wrapped, work, env, folder, CAP_SECONDS, WATCH_SECONDS, "render", state)
    row.update({"command": shlex.join(argv), "srt": wrapped != argv,
                **{k: r[k] for k in ("exit_code", "wall_s", "capped", "start", "end", "user_s", "sys_s",
                                     "max_rss_bytes", "time_scope", "trace", "gate_failures")},
                **output_record(folder, work / "out" / "master.mp4")})
    row["total_wall_s"] = round(r["wall_s"] + (row["build"]["wall_s"] if row["build"] else 0.0), 3)
    write_json(folder / "row.json", row)
    log(f"G0 {arm_name}: build {row['build'] and row['build']['wall_s']} s, render {r['wall_s']} s")
    return 0


def cmd_table() -> int:
    try:
        run_mode = sandbox.mode()
    except (OSError, ValueError, KeyError) as exc:
        raise BadInput(f"log/run-mode.json is missing or unreadable: {exc}") from exc
    chosen, lost = chosen_rounds(load_rounds())
    rows = []
    for doc in chosen.values():
        rows.extend(read_json(Path(rel)) for rel in doc["rows"])
    enrich(rows)
    arms_meta = {name: load_arm(name) for name in sorted({r["arm"] for r in rows})}
    gate_path = bench() / "log" / "gate-gpu.json"
    gate = newest_shares(read_json(gate_path) if gate_path.is_file() else [])
    table = build_table(rows, arms_meta, gate, run_mode, lost)
    out = bench() / "render" / "G" / "table.json"
    write_json(out, table)
    log(f"wrote {out}")
    return 0


# ---------------------------------------------------------------- self-test

CHECKS = []


def rm_tree(root: Path) -> None:
    """Remove a self-test folder that the self-test made under testdata/S15."""
    for path in sorted(root.rglob("*"), reverse=True):
        if path.is_dir() and not path.is_symlink():
            path.rmdir()
        else:
            path.unlink()
    root.rmdir()


def check(name):
    def wrap(fn):
        CHECKS.append((name, fn))
        return fn
    return wrap


def _arm_json(name, **render_extra):
    python = sys.executable
    render = {
        "master_matched": [python, str(SELF_DIR / "fake_render.py"), "--encode"],
        "master_default": "",
        "preview": [python, str(SELF_DIR / "fake_render.py"), "--preview"],
        "nocache_flag": "--nocache",
        "incremental": True,
        "redraw_count_regex": r"redrawn (\d+) frames",
        "threads_per_encoder": 3,
        "encoder_processes": 6,
        "hardware_default": "",
    }
    render.update(render_extra)
    return {"arm": name, "env": {"FAKE_SLEEP": "0", "FAKE_REDRAW": "42"}, "required_env": {},
            "forbidden_env": [], "loopback_switch": "", "render": render,
            "patches": {"N1": "patches/N1.patch", "N3": "patches/N3.patch"}}


def _row(arm, cell, n, wall, source=None, capped=False, **extra):
    row = {"arm": arm, "cell": cell, "n": n, "source": source, "wall_s": wall, "capped": capped,
           "output": None, "k4": None, "det_class": None, "parity": None, "ref": "",
           "threads_per_encoder": 3, "encoder_processes": 6}
    row.update(extra)
    return row


def _make_bench(root: Path, mode: str = "sandbox") -> None:
    """Build a throwaway $BENCH: arms, templates, a block G order file, bench-path and run mode."""
    (root / "arms" / "movas" / "patches").mkdir(parents=True)
    (root / "arms" / "remotion" / "patches").mkdir(parents=True)
    for arm in ("movas", "remotion"):
        write_json(root / "arms" / f"{arm}.json", _arm_json(arm))
        (root / "templates" / arm / "ref").mkdir(parents=True)
        (root / "templates" / arm / "ref" / "a.txt").write_text("one\n", encoding="utf-8")
    (root / "arms" / "movas" / "patches" / "N1.patch").write_text(
        "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-one\n+two\n", encoding="utf-8")
    rows = []
    for n, order in ((1, ["movas", "remotion"]), (2, ["remotion", "movas"])):
        for pos, arm in enumerate(order):
            rows.append({"arm": arm, "block": "G", "cell": None, "group": f"G-r{n}",
                         "position": n * 10 + pos, "replicate": n, "run_id": None})
    write_json(root / "order" / "R1.json", {"entries": [{"kind": "draw", "block": "G", "rows": rows}]})
    write_json(root / "log" / "run-mode.json", {"mode": mode})
    write_json(root / "bench-path.json", {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
                                          "srt": [sys.executable, str(SELF_DIR / "fake_srt.py"),
                                                  "--settings", "{SETTINGS}", "--"]})


class _Patched:
    """Replace module globals for one block of the self-test, and restore them after."""

    def __init__(self, **values):
        self.values = values
        self.saved = {}

    def __enter__(self):
        mod = sys.modules[__name__]
        for key, value in self.values.items():
            self.saved[key] = getattr(mod, key)
            setattr(mod, key, value)
        return self

    def __exit__(self, *exc):
        mod = sys.modules[__name__]
        for key, value in self.saved.items():
            setattr(mod, key, value)
        return False


@check("G0 is not a round cell (harness S15, 2.4)")
def _t_cells():
    validate_cell("G1")
    try:
        validate_cell("G0")
    except BadInput:
        pass
    else:
        raise AssertionError("G0 was accepted")
    try:
        validate_cell("G9")
    except BadInput:
        return "G1 accepted, G0 and G9 refused"
    raise AssertionError("G9 was accepted")


@check("order rotation and one block G draw (section 6)")
def _t_order():
    rows = [{"arm": a, "replicate": 2, "position": p} for p, a in enumerate(["remotion", "movas"])]
    rows += [{"arm": "movas", "replicate": 1, "position": 9}]
    assert order_arms({"rows": rows}, 2) == ["remotion", "movas"], "rotation of round 2"
    try:
        order_arms({"rows": rows}, 3)
    except BadInput:
        pass
    else:
        raise AssertionError("a round with no rows was accepted")
    one = {"entries": [{"kind": "draw", "block": "G", "rows": []}]}
    two = {"entries": one["entries"] * 2}
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        (root / "R1.json").write_text(json.dumps(one), encoding="utf-8")
        (root / "R2.json").write_text(json.dumps(two), encoding="utf-8")
        assert block_g_entry([root / "R1.json"])[0] == "R1"
        try:
            block_g_entry([root / "R1.json", root / "R2.json"])
        except BadInput:
            return "round 2 rotation; one block G draw accepted, a second draw refused"
        raise AssertionError("a second block G draw was accepted")
    finally:
        rm_tree(root)


@check("G1d only where master_default differs from master_matched (rubric 2.4)")
def _t_g1d():
    arm = _arm_json("x", master_default="encode --default")
    assert g1d_differs(arm) is True and jobs("x", arm, "G1d") == [None], "differs"
    same = _arm_json("x")
    same["render"]["master_default"] = same["render"]["master_matched"]
    assert g1d_differs(same) is False and jobs("x", same, "G1d") == [], "same string"
    return "differing default runs; identical default is skipped"


@check("G1 and G2 clear the cache with the nocache flag (2.4)")
def _t_nocache():
    arm = _arm_json("x")
    assert cell_argv(arm, "G1")[-1] == "--nocache", "flag appended on G1"
    assert cell_argv(arm, "G3")[-1] != "--nocache", "no flag on G3"
    arm["render"]["nocache_flag"] = ""
    try:
        cell_argv(arm, "G1")
    except BadInput:
        return "flag on G1, none on G3, refused without a flag on an incremental arm"
    raise AssertionError("an incremental arm without a flag was accepted")


@check("G3 and G4 apply the fixed patch before the timer (2.4)")
def _t_patch():
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        bench_root = root / "b"
        _make_bench(bench_root)
        with _Patched():
            benchlib.BENCH = str(bench_root)
            work = root / "work"
            work.mkdir()
            (work / "a.txt").write_text("one\n", encoding="utf-8")
            apply_patch(work, "movas", load_arm("movas"), "G3")
            assert (work / "a.txt").read_text(encoding="utf-8") == "two\n", "patch applied"
            (work / "a.txt").write_text("other\n", encoding="utf-8")
            try:
                apply_patch(work, "movas", load_arm("movas"), "G3")
            except BadInput:
                return "N1 applied; a tree the patch does not match is refused"
            raise AssertionError("a mismatched patch was applied")
    finally:
        rm_tree(root)


@check("the Seatbelt profile wraps the command in sandbox mode, none in account mode (3.9, A33, A38)")
def _t_wrap():
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        bench_root = root / "b"
        _make_bench(bench_root)
        folder = root / "f"
        folder.mkdir()
        (folder / "seatbelt.sb").write_text("(version 1)\n(allow default)\n", encoding="utf-8")
        argv = ["echo", "hi"]
        with _Patched():
            benchlib.BENCH = str(bench_root)
            arm = _arm_json("movas")
            wrapped = sandbox.wrap(argv, folder, arm, run_mode="sandbox")
            assert wrapped[:2] == ["sandbox-exec", "-f"] and wrapped[-2:] == argv, "sandbox mode adds sandbox-exec"
            assert sandbox.wrap(argv, folder, arm, run_mode="account") == argv, "account mode is unchanged"
        return "sandbox-exec prefix in sandbox mode, argv unchanged in account mode"
    finally:
        rm_tree(root)


@check("stored mode per row: srt or account (A25, A33)")
def _t_stored():
    assert stored_mode("sandbox") == "srt" and stored_mode("account") == "account", "mapping"
    try:
        stored_mode("srt")
    except BadInput:
        return "sandbox to srt, account to account, other values refused"
    raise AssertionError("an unknown mode was stored")


@check("30-minute cap, wall time from process start (2.4)")
def _t_cap():
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "FAKE_SLEEP": "0", "FAKE_REDRAW": "0"}
        argv = [sys.executable, str(SELF_DIR / "fake_render.py")]
        ok = timed_run(argv, root, env, root, cap=10, period=60, name="ok", start_state={})
        assert ok["capped"] is False and ok["exit_code"] == 0 and ok["wall_s"] > 0, "under the cap"
        assert ok["user_s"] is not None and ok["max_rss_bytes"] and ok["trace"], "CPU, RSS and trace kept"
        assert (root / "ok.stdout.log").is_file() and (root / "ok.stderr.log").is_file(), "streams apart"
        try:
            timed_run(argv, root, env, root, cap=10, period=60, name="ok", start_state={})
            raise AssertionError("a render record was overwritten")
        except Internal:
            pass
        env_slow = dict(env, FAKE_SLEEP="5")
        slow = timed_run(argv, root, env_slow, root, cap=0.5, period=60, name="slow", start_state={})
        assert slow["capped"] is True and slow["wall_s"] < 5, "over the cap is killed early"
        return f"ok run not capped ({ok['wall_s']} s); slow run capped at {slow['wall_s']} s"
    finally:
        rm_tree(root)


@check("a gate failure during a render marks the round invalid (2.4)")
def _t_gate_round():
    assert round_valid([]) is True, "no failure is valid"
    assert round_valid(["x: not on AC power"]) is False, "a failure is invalid"
    assert outside_busy({10}, {"ffmpeg": [10, 11]}) == ["ffmpeg"], "pid 11 is outside the render"
    assert outside_busy({10, 11}, {"ffmpeg": [10, 11]}) == [], "our own processes are not busy"
    with _Patched(ac_power=lambda: True, pids_by_name=lambda: {}):
        good = Watch(os.getpid(), 60)
        good.check()
    with _Patched(ac_power=lambda: False, pids_by_name=lambda: {}):
        bad = Watch(os.getpid(), 60)
        bad.check()
    assert good.failures == [] and bad.failures, "watch passes on AC and fails on battery"
    return "valid round with no failure; invalid with one; watch fails on battery"


@check("redraw count from the arm's regex (2.4, S15)")
def _t_redraw():
    assert redraw_count("redrawn 42 frames", r"redrawn (\d+) frames") == 42, "matched count"
    assert redraw_count("nothing printed", r"redrawn (\d+) frames") is None, "no match gives None"
    return "42 read from the log; no match gives None"


@check("thread count and encoder process count are stated (A14)")
def _t_threads():
    assert thread_fields(_arm_json("x"), "x") == (3, 6), "stated values"
    bare = _arm_json("x")
    del bare["render"]["encoder_processes"]
    try:
        thread_fields(bare, "x")
    except BadInput:
        return "3 threads and 6 processes read; a missing count is refused"
    raise AssertionError("a row without an encoder process count was accepted")


@check("encoder name on G1d for a hardware default (A28)")
def _t_encoder():
    give = _arm_json("givemotion", hardware_default="VideoToolbox")
    assert encoder_for(give, "G1d") == "VideoToolbox", "G1d names the hardware encoder"
    assert encoder_for(give, "G1") == "x264", "G1 is x264"
    return "G1d reads VideoToolbox; G1 reads x264"


@check("G3 rows carry redraw_frames_s4 from the S4 regex (claim 7)")
def _t_s4():
    rx = {"redraw_count_s4_regex": r"S4 redrawn (\d+) frames"}
    got = redraw_s4_fields("G3", "S4 redrawn 7 frames\nredrawn 42 frames", rx)
    assert got == {"redraw_frames_s4": 7}, f"count read: {got}"
    assert "redraw_frames_s4" not in redraw_s4_fields("G3", "redrawn 42 frames", rx), "no match, no number"
    assert "redraw_frames_s4" not in redraw_s4_fields("G3", "S4 redrawn 7 frames", {}), "no regex, no number"
    assert redraw_s4_fields("G1", "S4 redrawn 7 frames", rx) == {}, "only G3"
    return "7 read on G3; no match, no regex and other cells give no field"


@check("G3 counts on K4 pass_n1 (A13)")
def _t_g3():
    assert counts_a13("G3", {"pass_n1": True, "pass_n3": False}, None)[0] is True, "pass"
    assert counts_a13("G3", {"pass_n1": False, "pass_n3": True}, None)[0] is False, "fail"
    return "pass_n1 true counts; pass_n3 alone does not"


@check("G4 counts on K4 pass_n3 (A13)")
def _t_g4():
    assert counts_a13("G4", {"pass_n1": False, "pass_n3": True}, None)[0] is True, "pass"
    assert counts_a13("G4", {"pass_n1": True, "pass_n3": False}, None)[0] is False, "fail"
    return "pass_n3 true counts; pass_n1 alone does not"


@check("G5 counts on identical or noise against ref-render (A13)")
def _t_g5():
    assert counts_a13("G5", None, "noise")[0] is True, "noise counts"
    assert counts_a13("G5", None, "differs")[0] is False, "differs does not count"
    return "noise counts; differs does not"


@check("shares are whole percentages (block G)")
def _t_share():
    assert share_pct(90, 100) == 90 and type(share_pct(1, 3)) is int and share_pct(1, 3) == 33, "int shares"
    assert is_whole_percent(33) is True, "int passes"
    assert is_whole_percent(33.3) is False, "float fails"
    return "90 and 33 as whole numbers; 33.3 refused"


@check("G1d share of the G1 median (2.4, 1.6)")
def _t_g1d_share():
    rows = [_row("movas", "G1", 1, 10.0), _row("movas", "G1d", 1, 12.0)]
    table = build_table(rows, {}, {}, "sandbox", [])
    assert table["arms"]["movas"]["g1d_share_of_g1_pct"] == 120, "12 over 10"
    alone = build_table([_row("movas", "G1", 1, 10.0)], {}, {}, "sandbox", [])
    assert alone["arms"]["movas"]["g1d_share_of_g1_pct"] is None, "no G1d row gives None"
    return "12 s over 10 s reads 120; no G1d row reads None"


@check("Kinetograph parity: median SSIM 0.95, minimum 0.85, every pin read (2.4)")
def _t_parity():
    assert parity_result([0.97] * 5 + [0.9], 4, 4)["pass"] is True, "pass"
    assert parity_result([0.97] * 5 + [0.8], 4, 4)["pass"] is False, "minimum 0.8 fails"
    assert parity_result([0.97] * 5, 3, 4)["pass"] is False, "one pin unread fails"
    return "passing set; minimum 0.8 and an unread pin both fail"


@check("Kinetograph runs G1, G2 and G5 on both sources (2.4)")
def _t_kin_jobs():
    arm = _arm_json(KIN)
    assert jobs(KIN, arm, "G1") == list(KIN_SOURCES), "both sources"
    assert jobs(KIN, arm, "G3") == [], "no G3"
    return "G1 runs on remotion and hyperframes; G3 does not run"


@check("SSIM per frame from ffmpeg (2.4)")
def _t_ssim():
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        same = root / "same.mp4"
        other = root / "other.mp4"
        base = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", "2", "-r", "10"]
        for target, src in ((same, "testsrc=size=64x64:rate=10"), (other, "color=c=gray:size=64x64:rate=10")):
            subprocess.run(base + ["-i", src, "-pix_fmt", "yuv420p", str(target)], check=True)
        copy = root / "copy.mp4"
        subprocess.run(base + ["-i", "testsrc=size=64x64:rate=10", "-pix_fmt", "yuv420p", str(copy)], check=True)
        frames = min(media.probe(same)["frames"], media.probe(copy)["frames"])
        high = statistics.median(vis.ssim_frames(same, copy, 0, frames - 1))
        low = statistics.median(vis.ssim_frames(same, other, 0, frames - 1))
        assert high >= SSIM_MEDIAN_MIN, f"identical clips gave {high}"
        assert low < SSIM_MEDIAN_MIN, f"different clips gave {low}"
        return f"identical clips median {round(high, 3)}; different clips median {round(low, 3)}"
    finally:
        rm_tree(root)


@check("table: capped rows and invalid rounds are left out (2.4)")
def _t_table_exclusions():
    rows = [_row("movas", "G1", 1, 10.0), _row("movas", "G1", 2, 99.0, capped=True),
            _row("remotion", "G1", 1, 12.0), _row("remotion", "G1", 2, 11.0)]
    table = build_table(rows, {}, {}, "sandbox", [])
    assert table["arms"]["movas"]["cells"]["G1"]["counted"] == 1, "capped row is not counted"
    assert table["arms"]["movas"]["cells"]["G1"]["median_s"] == 10.0, "median of counted rows"
    docs = [{"cell": "G1", "n": 1, "attempt": 1, "valid": False, "failures": ["x: busy"], "rows": []},
            {"cell": "G1", "n": 1, "attempt": 2, "valid": True, "failures": [], "rows": []}]
    chosen, lost = chosen_rounds(docs)
    assert chosen[("G1", 1)]["attempt"] == 2 and len(lost) == 1, "redo kept, invalid listed"
    return "capped row excluded; the valid redo is chosen, the invalid one listed as lost"


@check("table: round winners are the fastest counted arm (2.4)")
def _t_winners():
    rows = [_row("movas", "G1", 1, 10.0), _row("remotion", "G1", 1, 12.0),
            _row("hyperframes", "G1", 1, 5.0, capped=True)]
    table = build_table(rows, {}, {}, "sandbox", [])
    assert table["round_winners"]["G1"]["1"] == "movas", "movas is faster among counted rows"
    assert table["arms"]["movas"]["cells"]["G1"]["round_wins"] == 1, "one win counted"
    return "movas wins round 1; the capped hyperframes time cannot win"


@check("table: sandbox-sensitive note when shares differ by more than 10 points (A25)")
def _t_note():
    rows = [_row("movas", "G1", 1, 10.0), _row("remotion", "G1", 1, 10.0)]
    near = build_table(rows, {}, {"movas": {"srt": 105}, "remotion": {"srt": 100}}, "sandbox", [])
    far = build_table(rows, {}, {"movas": {"srt": 125}, "remotion": {"srt": 100}}, "sandbox", [])
    assert "sandbox_note" not in near["arms"]["movas"]["cells"]["G1"], "5 points is not noted"
    assert far["arms"]["movas"]["cells"]["G1"]["sandbox_note"].startswith("sandbox-sensitive"), "25 points noted"
    return "5 points carries no note; 25 points carries the note"


@check("gate shares come from each arm's newest row by time (S23 row format)")
def _t_newest_shares():
    rows = [{"arm": "movas", "time": "2026-11-23T10:00:00Z", "shares": {"srt": 104}},
            {"arm": "movas", "time": "2026-11-23T09:00:00Z", "shares": {"srt": 130}},
            {"arm": "remotion", "time": "2026-11-23T09:30:00Z", "shares": {"srt": 101}}]
    got = newest_shares(rows)
    assert got == {"movas": {"srt": 104}, "remotion": {"srt": 101}}, got
    assert newest_shares(list(reversed(rows)))["movas"] == {"srt": 104}, "order in the file does not matter"
    return "newest by time wins whatever the file order"


@check("G0: first build and first render of a new install, one row, never a round (2.4)")
def _t_g0():
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        bench_root = root / "bench"
        _make_bench(bench_root, mode="account")
        project = root / "fresh"
        project.mkdir()
        (project / "a.txt").write_text("one\n", encoding="utf-8")
        arm = _arm_json("movas", build=[sys.executable, "-c", "print('built')"])
        write_json(bench_root / "arms" / "movas.json", arm)
        original_gate = machine.gate
        machine.gate = lambda: {"loadavg": [0.5, 0.4, 0.3]}
        try:
            with _Patched(PREPARE_OVERRIDE=SELF_DIR / "fake_prepare.py", ac_power=lambda: True,
                          pids_by_name=lambda: {}):
                benchlib.BENCH = str(bench_root)
                assert cmd_g0("movas", str(project)) == 0
                row = read_json(bench_root / "render" / "G" / "movas" / "G0-a1" / "row.json")
                assert row["cell"] == "G0" and row["build"]["exit_code"] == 0 and row["exit_code"] == 0
                assert row["total_wall_s"] >= row["wall_s"] and row["output_bytes"], row
                assert (project / "a.txt").read_text() == "one\n" and not (project / "out").exists(), "source kept"
                try:
                    cmd_g0("movas", str(root / "missing"))
                    raise AssertionError("a missing project was accepted")
                except BadInput:
                    pass

                def full():
                    raise machine.DiskLow("1 GB free")
                machine.gate = full
                try:
                    cmd_g0("movas", str(project))
                    raise AssertionError("the disk gate did not stop G0")
                except BadInput:
                    pass
        finally:
            machine.gate = original_gate
        return "G0 row with build and render times; missing project and disk gate refused"
    finally:
        rm_tree(root)


@check("end to end: a sandboxed round and the table, then a gate failure (2.4, 3.9)")
def _t_end_to_end():
    root = Path(tempfile.mkdtemp(dir=SELF_DIR))
    try:
        bench_root = root / "bench"
        _make_bench(bench_root)
        prep = SELF_DIR / "fake_prepare.py"
        original_gate = machine.gate
        machine.gate = lambda: {"loadavg": [0.5, 0.4, 0.3]}
        try:
            with _Patched(PREPARE_OVERRIDE=prep, ac_power=lambda: True, pids_by_name=lambda: {}):
                benchlib.BENCH = str(bench_root)
                assert cmd_round("G1", 1) == 0, "round runs"
                rounds = load_rounds()
                assert len(rounds) == 1 and rounds[0]["valid"] is True, "round one is valid"
                row = read_json(Path(rounds[0]["rows"][0]))
                assert row["mode"] == "srt" and row["srt"] is True, "sandbox mode goes through srt"
                assert row["redraw_frames"] == 42 and row["capped"] is False, "redraw read, not capped"
                assert row["output"] and Path(row["output"]).is_file(), "output kept"
                assert row["user_s"] is not None and row["output_bytes"] and row["trace"], "CPU, bytes, trace"
                folder = Path(rounds[0]["rows"][0]).parent
                arts = read_json(folder / "artifacts.json")["files"]
                assert arts[0]["kind"] == "render-output" and (folder / "render.machine-start.json").is_file()
                assert cmd_table() == 0, "table runs"
                table = read_json(bench_root / "render" / "G" / "table.json")
                assert table["arms"]["movas"]["cells"]["G1"]["counted"] == 1, "table counts the row"
            with _Patched(PREPARE_OVERRIDE=prep, ac_power=lambda: False, pids_by_name=lambda: {}):
                benchlib.BENCH = str(bench_root)
                assert cmd_round("G1", 2) == 0, "second round runs"
                docs = sorted(load_rounds(), key=lambda d: d["n"])
                assert docs[1]["valid"] is False and docs[1]["failures"], "battery marks round two invalid"
        finally:
            machine.gate = original_gate
        return "round one valid and counted; round two invalid on battery and listed"
    finally:
        rm_tree(root)


def self_test() -> int:
    failures = 0
    saved = benchlib.BENCH
    try:
        for name, fn in CHECKS:
            try:
                detail = fn()
                print(f"PASS {name}: {detail}")
            except Exception as exc:  # the self-test reports every failure
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    finally:
        benchlib.BENCH = saved
    print(f"{len(CHECKS) - failures} of {len(CHECKS)} checks passed")
    return 0 if failures == 0 else 3


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="bench_render.py", description="S15: block G render speed.")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    p_round = sub.add_parser("round", help="render every arm once for round n of a cell")
    p_round.add_argument("cell")
    p_round.add_argument("n", type=int)
    sub.add_parser("table", help="write render/G/table.json")
    p_g0 = sub.add_parser("g0", help="time the first build and master render of a new install (G0)")
    p_g0.add_argument("arm")
    p_g0.add_argument("--project", required=True, help="the untouched project right after the install")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.command == "round":
            return cmd_round(args.cell, args.n)
        if args.command == "table":
            return cmd_table()
        if args.command == "g0":
            return cmd_g0(args.arm, args.project)
        parser.error("a command is needed: round, table or --self-test")
    except BadInput as exc:
        log(f"bad input: {exc}")
        return 2
    except Internal as exc:
        log(f"internal error: {exc}")
        return 3
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
