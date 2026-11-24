"""Machine gate, machine state and timed renders (harness section 4, step 5; 7.1, 7.2).

Owner ruling 1 of the integration pass (2026-11-23): `claude` is not a busy
process. The other busy processes still gate, and the driver's own ancestors
stay excluded.

Rubric A37 (2026-11-23): foreign CPU replaces the load limit. Foreign CPU is
the sum of the CPU-time deltas of every process (`ps -A`), minus the driver's
ancestors and its descendants, in cores. The gate waits until its mean over the
last 30 s is at or under 4 cores; a timed render samples it every 2 s and is
void when its mean exceeds 4 cores. The 1-minute load is still recorded.
A process that starts and exits between two samples is not counted, and work a
system daemon does for the benchmark (for example a first-launch code check)
counts as foreign.
"""
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import benchlib

FOREIGN_LIMIT_CORES = 4.0
FOREIGN_WINDOW_SECONDS = 30
SAMPLE_SECONDS = 2
DISK_FREE_MIN_GB = 30
TRACE_SECONDS = 2
VOID_REDO_MAX = 5
JUDGE_MIN_SECONDS = 1.0  # under this span, ps's 0.01 s CPU-time steps swamp the mean
BUSY_PROCESSES = ("ffmpeg", "chrome-headless-shell", "Chromium", "deno", "cargo", "rustc")
SYSCTL_HARDWARE = ("hw.model", "hw.ncpu", "hw.memsize", "machdep.cpu.brand_string")
SYSCTL_SLEEP = ("kern.sleeptime", "kern.waketime")
VERSION_COMMANDS = {
    "node": ["node", "--version"],
    "deno": ["deno", "--version"],
    "rustc": ["rustc", "--version"],
    "ffmpeg": ["ffmpeg", "-version"],
}


def _text(cmd):
    """Return the stdout of a command, or an empty string when it fails."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=False,
                              stdin=subprocess.DEVNULL).stdout
    except OSError:
        return ""


def _on_ac():
    """True when `pmset -g batt` reports AC power."""
    return "AC Power" in _text(["pmset", "-g", "batt"])


def _ancestors():
    """Return this process's pid and the pids of every process above it.

    A driver started from a Claude Code session has that session's `claude`
    process above it. That process is the operator, not a competing load.
    """
    pids = set()
    pid = os.getpid()
    while pid > 1 and pid not in pids:
        pids.add(pid)
        out = _text(["ps", "-o", "ppid=", "-p", str(pid)]).strip()
        pid = int(out) if out.isdigit() else 1
    return pids


def _busy_outside():
    """Return the busy process names that run outside this process, as a list."""
    own = _ancestors()
    busy = []
    for name in BUSY_PROCESSES:
        pids = [int(p) for p in _text(["pgrep", "-x", name]).split() if p.isdigit()]
        if any(pid not in own for pid in pids):
            busy.append(name)
    return busy


def _version(name):
    """Return the first line of a tool's version output, or None when it is missing."""
    if shutil.which(VERSION_COMMANDS[name][0]) is None:
        return None
    lines = _text(VERSION_COMMANDS[name]).strip().splitlines()
    return lines[0] if lines else None


def _cpu_seconds(text):
    """Parse a `ps` time field ("M:SS.ss", "H:MM:SS", "D-HH:MM:SS") into seconds; None when it does not parse."""
    days, _, clock = text.strip().rpartition("-")
    try:
        total = 0.0
        for part in clock.split(":"):
            total = total * 60 + float(part)
        return total + (int(days) * 86400 if days else 0)
    except ValueError:
        return None


def cpu_snapshot():
    """Return {pid: (ppid, cumulative CPU seconds)} of every process, from `ps -A`."""
    snap = {}
    for line in _text(["ps", "-A", "-o", "pid=,ppid=,time="]).splitlines():
        parts = line.split()
        if len(parts) != 3 or not parts[0].isdigit() or not parts[1].isdigit():
            continue
        cpu = _cpu_seconds(parts[2])
        if cpu is not None:
            snap[int(parts[0])] = (int(parts[1]), cpu)
    return snap


def own_tree(snap, roots):
    """The benchmark's pids in `snap`: this process and its ancestors (the operator, ruling 1),
    and the descendants of this process and of each pid in `roots`."""
    own = set()
    pid = os.getpid()
    while pid > 1 and pid not in own:
        own.add(pid)
        pid = snap.get(pid, (1, 0))[0]
    children = {}
    for child, (ppid, _cpu) in snap.items():
        children.setdefault(ppid, []).append(child)
    seen = set()
    todo = [os.getpid(), *roots]
    while todo:
        pid = todo.pop()
        if pid in seen:
            continue
        seen.add(pid)
        own.add(pid)
        todo.extend(children.get(pid, []))
    return own


class ForeignCPU:
    """Samples foreign CPU (rubric A37): CPU-time deltas of processes outside the benchmark, in cores.

    `sample()` takes a snapshot and returns the foreign cores over the interval since the
    previous one (None on the first call). `samples` keeps `(monotonic time, interval
    seconds, foreign CPU seconds)`. `mean(window)` is the foreign cores over the last
    `window` seconds of samples (all of them when None), and `covered(window)` is how many
    seconds of samples that mean rests on.
    """

    def __init__(self, roots=()):
        self.roots = set(roots)
        self.prev = None
        self.prev_t = None
        self.samples = []

    def sample(self):
        snap = cpu_snapshot()
        now = time.monotonic()
        own = own_tree(snap, self.roots)
        cores = None
        if self.prev is not None:
            used = 0.0
            for pid, (_ppid, cpu) in snap.items():
                if pid in own:
                    continue
                before = self.prev.get(pid)
                base = before[1] if before is not None and before[1] <= cpu else 0.0
                used += cpu - base
            dt = now - self.prev_t
            if dt > 0:
                self.samples.append((now, dt, used))
                cores = used / dt
        self.prev, self.prev_t = snap, now
        return cores

    def _window(self, window):
        if window is None or not self.samples:
            return self.samples
        end = self.samples[-1][0]
        return [s for s in self.samples if s[0] >= end - window]

    def covered(self, window=None):
        return sum(s[1] for s in self._window(window))

    def mean(self, window=None):
        rows = self._window(window)
        span = sum(s[1] for s in rows)
        return sum(s[2] for s in rows) / span if span > 0 else None

    def reset(self):
        self.samples = []


class DiskLow(Exception):
    """The bench volume has less free space than `DISK_FREE_MIN_GB`."""


def now_iso():
    """Return the current UTC time as ISO 8601 with seconds and a trailing Z."""
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sysctl(names):
    """Return {name: value text} for each sysctl name, None when it is missing."""
    out = {}
    for name in names:
        value = _text(["sysctl", "-n", name]).strip()
        out[name] = value or None
    return out


def _free_gb(path=None):
    """Return the free space of the volume of `path` (default: the bench root) in GB (10^9 bytes)."""
    target = Path(path or benchlib.BENCH)
    while not target.exists() and target != target.parent:
        target = target.parent
    return shutil.disk_usage(target).free / 1e9


def state():
    """Return the machine state of section 4 step 5, as a dict.

    Keys: `time` (UTC), `loadavg` (the three load averages), `pmset_batt`,
    `pmset_therm`, `df_kb` (df -k of the bench root), `free_gb`,
    `disk_gate_gb`, `vm_stat`, `busy` (the busy process names running outside
    this one), `sw_vers`, `hardware` (model, core count, memory, CPU name),
    `sleep` (the kernel's last sleep and wake times, to show a sleep during a
    run), and `versions` (Node, Deno, rustc and ffmpeg, each None when the tool
    is missing).
    """
    return {
        "time": now_iso(),
        "loadavg": list(os.getloadavg()),
        "pmset_batt": _text(["pmset", "-g", "batt"]),
        "pmset_therm": _text(["pmset", "-g", "therm"]),
        "df_kb": _text(["df", "-k", str(benchlib.BENCH)]),
        "free_gb": round(_free_gb(), 3),
        "disk_gate_gb": DISK_FREE_MIN_GB,
        "vm_stat": _text(["vm_stat"]),
        "busy": _busy_outside(),
        "sw_vers": _text(["sw_vers"]),
        "hardware": _sysctl(SYSCTL_HARDWARE),
        "sleep": _sysctl(SYSCTL_SLEEP),
        "versions": {name: _version(name) for name in VERSION_COMMANDS},
    }


def disk_check(min_gb=None):
    """Raise `DiskLow` when the bench volume has less than `min_gb` (default 30) GB free."""
    limit = DISK_FREE_MIN_GB if min_gb is None else min_gb
    free = _free_gb()
    if free < limit:
        raise DiskLow(f"{free:.1f} GB free on the bench volume, the disk gate needs {limit} GB "
                      "(move closed blocks' render/ folders to an external disk, then verify-artifacts)")
    return free


def gate():
    """Wait until the machine is quiet, then return `state()` with `gate_samples`.

    First the disk gate: under `DISK_FREE_MIN_GB` free, it raises `DiskLow`
    at once (space does not come back by waiting). Quiet means (rubric A37):
    foreign CPU averaged over the last 30 s (sampled every 2 s) is at or under
    4 cores, the power source is AC, and no busy process runs outside this one.
    A sample that fails AC or the busy check starts the 30 s over. The wait has
    no timeout. Progress goes to stderr. Every sample is returned in
    `gate_samples` as `{t, foreign_cores, foreign_mean_30s, load1, ac, busy, ok}`.
    """
    disk_check()
    meter = ForeignCPU()
    meter.sample()
    samples = []
    last_note = None
    while True:
        time.sleep(SAMPLE_SECONDS)
        cores = meter.sample()
        busy = _busy_outside()
        ac = _on_ac()
        if busy or not ac:
            meter.reset()
        mean = meter.mean(FOREIGN_WINDOW_SECONDS)
        full = meter.covered(FOREIGN_WINDOW_SECONDS) >= FOREIGN_WINDOW_SECONDS - SAMPLE_SECONDS / 2
        ok = ac and not busy and full and mean is not None and mean <= FOREIGN_LIMIT_CORES
        samples.append({"t": now_iso(), "foreign_cores": None if cores is None else round(cores, 3),
                        "foreign_mean_30s": None if mean is None else round(mean, 3),
                        "load1": round(os.getloadavg()[0], 3), "ac": ac, "busy": busy, "ok": ok})
        if ok:
            out = state()
            out["gate_samples"] = samples
            out["foreign_mean_30s"] = round(mean, 3)
            return out
        if full or busy or not ac:
            reason = []
            if mean is not None and mean > FOREIGN_LIMIT_CORES:
                reason.append(f"foreign CPU {mean:.2f} cores over 30 s")
            if not ac:
                reason.append("not on AC power")
            if busy:
                reason.append("busy: " + ", ".join(busy))
            note = "; ".join(reason)
            if note and note != last_note:
                print("machine gate waits: " + note, file=sys.stderr)
            last_note = note


# ---------------------------------------------------------------- timed renders

_TIME_FIELDS = {
    "real": re.compile(r"([\d.]+)\s+real"),
    "user": re.compile(r"([\d.]+)\s+user"),
    "sys": re.compile(r"([\d.]+)\s+sys"),
    "rss": re.compile(r"(\d+)\s+maximum resident set size"),
}


def parse_time_l(text):
    """Parse the output of macOS `/usr/bin/time -l`. Returns user_s, sys_s, max_rss_bytes (None when absent)."""
    def grab(key, cast):
        m = _TIME_FIELDS[key].search(text or "")
        return cast(m.group(1)) if m else None
    return {"time_real_s": grab("real", float), "user_s": grab("user", float),
            "sys_s": grab("sys", float), "max_rss_bytes": grab("rss", int)}


def _write_json(path, obj):
    Path(path).write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def timed_run(argv, cwd, env, out_dir, name="render", start_state=None, timeout=None):
    """Run `argv` once, timed, with its records kept in `out_dir`. Returns the render record.

    Writes `<name>.stdout.log` and `<name>.stderr.log` (kept apart),
    `<name>.time.txt` (`/usr/bin/time -l` of the process tree it waits for),
    `<name>.machine-start.json` (`start_state`, normally the gate's return,
    else a fresh `state()`) and `<name>.machine-end.json`. While it runs, a
    thread samples the 1-minute load and the foreign CPU (rubric A37) every
    `TRACE_SECONDS`. A file that already exists is never overwritten: the call
    raises `FileExistsError`.

    The record: argv, start, end, wall_s, exit_code, user_s, sys_s,
    max_rss_bytes, time_scope, trace ([[s since start, load1, foreign cores],
    ...]), foreign_mean_cores, foreign_over (mean above `FOREIGN_LIMIT_CORES`:
    the render is void), and the names of the five files.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {key: out / f"{name}.{suffix}" for key, suffix in (
        ("stdout", "stdout.log"), ("stderr", "stderr.log"), ("time", "time.txt"),
        ("machine_start", "machine-start.json"), ("machine_end", "machine-end.json"))}
    for path in files.values():
        if path.exists():
            raise FileExistsError(f"{path} exists; a render record is never overwritten")
    _write_json(files["machine_start"], start_state if start_state is not None else state())
    trace, stop = [], threading.Event()
    meter = ForeignCPU()
    t0 = time.monotonic()

    def sample():
        while True:
            cores = meter.sample()
            trace.append([round(time.monotonic() - t0, 1), round(os.getloadavg()[0], 3),
                          None if cores is None else round(cores, 3)])
            if stop.wait(TRACE_SECONDS):
                return

    sampler = threading.Thread(target=sample, daemon=True)
    start = now_iso()
    full = ["/usr/bin/time", "-l", "-o", str(files["time"]), *[str(a) for a in argv]]
    sampler.start()
    try:
        with files["stdout"].open("wb") as so, files["stderr"].open("wb") as se:
            try:
                rc = subprocess.run(full, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                                    stdout=so, stderr=se, check=False, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                rc = None
            except OSError as exc:
                se.write(f"could not start: {exc}\n".encode())
                rc = 127
    finally:
        stop.set()
        sampler.join()
    meter.sample()
    wall = round(time.monotonic() - t0, 3)
    mean = meter.mean()
    end = now_iso()
    _write_json(files["machine_end"], state())
    parsed = parse_time_l(files["time"].read_text(encoding="utf-8", errors="replace")
                          if files["time"].is_file() else "")
    return {"argv": [str(a) for a in argv], "start": start, "end": end, "wall_s": wall,
            "exit_code": rc, "timed_out": rc is None, **parsed,
            "time_scope": "/usr/bin/time -l: the process and the descendants it waited for",
            "trace": trace, "foreign_mean_cores": None if mean is None else round(mean, 3),
            "foreign_over": foreign_over(meter),
            **{key: path.name for key, path in files.items()}}


def foreign_over(meter):
    """True when a render's mean foreign CPU is above the limit (rubric A37). A render shorter
    than `JUDGE_MIN_SECONDS` is not judged: `ps` counts CPU time in 0.01 s steps, so over a few
    tenths of a second that rounding alone can read as several cores."""
    mean = meter.mean()
    return mean is not None and meter.covered() >= JUDGE_MIN_SECONDS and mean > FOREIGN_LIMIT_CORES


def void_record(out_dir, name, rec):
    """Keep a void render (rubric A37) beside the redo: rename its five files to
    `<name>.void-<k>.*` and write `<name>.void-<k>.json`. Returns the new name."""
    out = Path(out_dir)
    k = 1
    while (out / f"{name}.void-{k}.json").exists():
        k += 1
    void = f"{name}.void-{k}"
    for key in ("stdout", "stderr", "time", "machine_start", "machine_end"):
        old = out / rec[key]
        if old.exists():
            old.rename(out / old.name.replace(name, void, 1))
    _write_json(out / f"{void}.json", {**rec, "void": "foreign CPU over the limit (rubric A37)"})
    return void


def gated_run(argv, cwd, env, out_dir, name="render", gate_fn=None, timeout=None):
    """The machine gate, then `timed_run`; a void render (rubric A37) is kept by `void_record`
    and redone, up to `VOID_REDO_MAX` renders. Returns the valid record with `voids`, the
    names of the void ones. Raises RuntimeError when every try was void."""
    voids = []
    for _ in range(VOID_REDO_MAX):
        start = (gate_fn or gate)()
        rec = timed_run(argv, cwd, env, out_dir, name=name, start_state=start, timeout=timeout)
        if not rec.get("foreign_over"):
            return {**rec, "voids": voids}
        voids.append(void_record(out_dir, name, rec))
        print(f"render void, foreign CPU {rec.get('foreign_mean_cores')} cores: redo", file=sys.stderr)
    raise RuntimeError(f"{VOID_REDO_MAX} renders in a row were void for foreign CPU: {voids}")


# ---------------------------------------------------------------- environment record (7.2)

def _sha_file(path):
    p = Path(path)
    if not p.is_file():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _sha_tree(folder):
    root = Path(folder)
    if not root.is_dir():
        return None
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def env_record():
    """Return the scorer and encoder environment of rubric 7.2, as a dict.

    ffmpeg build configuration, the libx264 encoder line, the libvmaf filter
    line, the Tesseract version, the tessdata tree hash, the hashes of the
    scripts' `uv.lock` and `pyproject.toml`, the Python version, numpy's
    version, and the hardware of `state()`.
    """
    scripts = Path(benchlib.BENCH) / "scripts"
    tessdata = os.environ.get("TESSDATA_PREFIX")
    try:
        import numpy  # noqa: PLC0415
        numpy_version = numpy.__version__
    except ImportError:
        numpy_version = None
    first = lambda text: (text.strip().splitlines() or [None])[0]  # noqa: E731
    return {
        "time": now_iso(),
        "hardware": _sysctl(SYSCTL_HARDWARE),
        "sw_vers": _text(["sw_vers"]),
        "ffmpeg_version": first(_text(["ffmpeg", "-hide_banner", "-version"])),
        "ffmpeg_buildconf": _text(["ffmpeg", "-hide_banner", "-buildconf"]),
        "libx264": first(_text(["ffmpeg", "-hide_banner", "-h", "encoder=libx264"])),
        "libvmaf": first(_text(["ffmpeg", "-hide_banner", "-h", "filter=libvmaf"])),
        "tesseract": _text(["tesseract", "--version"]) or None,
        "tessdata_prefix": tessdata,
        "tessdata_sha256": _sha_tree(tessdata) if tessdata else None,
        "uv_lock_sha256": _sha_file(scripts / "uv.lock"),
        "pyproject_sha256": _sha_file(scripts / "pyproject.toml"),
        "python": sys.version,
        "numpy": numpy_version,
    }


def ensure_env_log(round_label):
    """Write `log/env-<round>.json` once per round. Returns its path; an existing file is kept."""
    path = Path(benchlib.BENCH) / "log" / f"env-{round_label}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, env_record())
    return path


# ---------------------------------------------------------------- self-test of this module

def _self_test():
    """Pass and fail cases of the parts added in the integration pass. Returns the exit code."""
    import tempfile  # noqa: PLC0415
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print(f"{'ok  ' if ok else 'FAIL'} {name}")

    case("ruling 1: claude is not a busy process", "claude" not in BUSY_PROCESSES)
    case("ruling 1: ffmpeg still is", "ffmpeg" in BUSY_PROCESSES)
    sample = ("        2.50 real         1.20 user         0.30 sys\n"
              "            123456789  maximum resident set size\n")
    got = parse_time_l(sample)
    case("time -l parse pass", got["user_s"] == 1.2 and got["sys_s"] == 0.3 and got["max_rss_bytes"] == 123456789)
    case("time -l parse fail on empty text", parse_time_l("")["user_s"] is None)
    saved = DISK_FREE_MIN_GB
    try:
        globals()["DISK_FREE_MIN_GB"] = 0
        case("disk gate passes at 0 GB", disk_check() >= 0)
        globals()["DISK_FREE_MIN_GB"] = 10 ** 9
        try:
            disk_check()
            case("disk gate stops above the free space", False)
        except DiskLow:
            case("disk gate stops above the free space", True)
    finally:
        globals()["DISK_FREE_MIN_GB"] = saved
    st = state()
    case("state has hardware, sleep, free_gb, time",
         {"hardware", "sleep", "free_gb", "time"} <= set(st) and st["hardware"]["hw.ncpu"])
    with tempfile.TemporaryDirectory() as tmp:
        rec = timed_run([sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr)"],
                        tmp, None, tmp, name="t", start_state={"x": 1})
        case("timed_run pass: rc 0, CPU time, RSS, streams apart",
             rec["exit_code"] == 0 and rec["user_s"] is not None and rec["max_rss_bytes"]
             and (Path(tmp) / "t.stdout.log").read_text().strip() == "out"
             and (Path(tmp) / "t.stderr.log").read_text().strip() == "err" and rec["trace"])
        try:
            timed_run(["true"], tmp, None, tmp, name="t", start_state={})
            case("timed_run refuses to overwrite a record", False)
        except FileExistsError:
            case("timed_run refuses to overwrite a record", True)
        bad = timed_run([sys.executable, "-c", "raise SystemExit(3)"], tmp, None, tmp, name="u", start_state={})
        case("timed_run fail case keeps the exit code", bad["exit_code"] == 3)
    env = env_record()
    case("env record names ffmpeg build and uv.lock", "ffmpeg_buildconf" in env and "uv_lock_sha256" in env)
    print(f"machine self-test: {sum(results)} of {len(results)} ok")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(_self_test())
