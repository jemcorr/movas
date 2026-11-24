#!/usr/bin/env python3
"""S24 schedule.py: launches the runs of one round and block, with usage windows (harness 3.7).

Rubric A17, A23, A30, A32 and A33.

  uv run scripts/schedule.py run <round> <block>    launch the rows of the block
  uv run scripts/schedule.py plan <round> <block>   print groups, weights and windows as JSON; launch nothing
  uv run scripts/schedule.py --self-test

Exit codes: 0 ran to the end, 4 stopped with the reason on stderr, 2 bad input, 3 internal error.
Progress goes to stderr. The plan prints JSON to stdout. The script takes no lock itself: run_agent.py
holds `log/busy.lock` for each launch (S05), and it runs the machine gate. Before each group and each
rerun, the disk gate (`benchlib.machine.disk_check`, 30 GB free) runs here; a low disk stops the round
with exit 4. A usage limit in a window where no unit finished sets the capacity to the weight of one
launch of the block (80% of zero would stop every later window from growing).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import benchlib  # noqa: E402
from benchlib import machine, record, sandbox, stream  # noqa: E402

EXIT_STOP = 4
EXIT_BAD_INPUT = 2
EXIT_INTERNAL = 3
CAPACITY_START = 40.0
CAPACITY_RAISE = 1.25
CLEAN_WINDOWS = 2
LIMIT_SHARE = 0.8
IDLE = timedelta(hours=5)
AFTER_RESET = timedelta(minutes=5)
WEIGHT = {"A": 40, "B": 40, "C": 1, "D": 1, "E": 3, "J": 4}
OUTCOME = {0: "ok", 10: "void_usage_limit", 11: "void_api_retry", 12: "void_auth", 13: "void_other"}
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
USAGE_HEADER = ["time", "kind", "run_id", "weight", "model", "start", "end", "window"] + list(USAGE_KEYS) + [
    "api_retry_ms", "utilization", "outcome", "capacity", "note"]
ROUND_RE = re.compile(r"R[0-9]+")
RERUN_RE = re.compile(r"(.+?)(?:\.(\d))?")


class Stop(Exception):
    """A stop with its exit code. The message goes to stderr."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class BadInput(Exception):
    """A refusal of the input. The script exits 2."""


class RealClock:
    def now(self):
        return datetime.now(timezone.utc)

    def sleep(self, seconds):
        time.sleep(max(0.0, seconds))


def say(text):
    print(text, file=sys.stderr, flush=True)


def require_mode(bench):
    """Return the run mode from `log/run-mode.json`. Refuses (BadInput) when the file is missing."""
    path = Path(bench) / "log" / "run-mode.json"
    if not path.is_file():
        raise BadInput(f"{path} is missing; S24 refuses to work without the run mode (harness 3.10)")
    mode = json.loads(path.read_text(encoding="utf-8")).get("mode")
    if mode not in ("sandbox", "account", "open"):
        raise BadInput(f"run mode {mode!r} is not sandbox, account or open")
    return mode


def build_groups(order, block):
    """Return the replicate groups of `block`, in file order.

    A group is the run of rows that share an entry and a `group` name. Block F rows are not launches:
    run_agent.py runs each N1 run's F1 inside the same launch, so they ride with their N1 row.
    """
    raw = []
    for index, entry in enumerate(order["entries"]):
        current = None
        for row in entry["rows"]:
            key = (index, row.get("group"))
            if current is None or current["key"] != key:
                current = {"key": key, "name": row.get("group"), "rows": []}
                raw.append(current)
            current["rows"].append(row)
    groups = []
    for group in raw:
        launches = [r for r in group["rows"] if r["block"] != "F"]
        if not launches:
            continue
        if any(r["block"] != block for r in launches):
            continue
        for r in launches:
            if not r.get("run_id"):
                raise BadInput(f"row {r.get('arm')} {r.get('cell')} has no run id")
        groups.append({"key": group["key"], "name": group["name"], "rows": launches})
    return groups


def load_groups(bench, round_label, block):
    """Return the groups of `block` in `order/<round>.json`. Refuses an unknown block or round."""
    if not ROUND_RE.fullmatch(round_label):
        raise BadInput(f"round label {round_label!r} must be R followed by digits")
    if block not in WEIGHT:
        raise BadInput(f"block {block} has no S24 launches: G rows are renders, F rides with N1 in block C")
    path = Path(bench) / "order" / f"{round_label}.json"
    if not path.is_file():
        raise BadInput(f"{path} is missing; draw the order with order.py first")
    order = json.loads(path.read_text(encoding="utf-8"))
    return build_groups(order, block)


def next_rerun_id(run_id):
    """Return the rerun id of a void run: `.2` after the base id, `.3` after `.2`. Stops after `.3`."""
    m = RERUN_RE.fullmatch(run_id)
    base, suffix = m.group(1), int(m.group(2) or 1)
    if suffix >= 3:
        raise Stop(EXIT_STOP, f"{run_id} is void on its second rerun; the analyst decides (rubric 7.3)")
    return f"{base}.{suffix + 1}"


def find_all(node, key):
    """Return every value stored under `key` anywhere inside a parsed JSON value."""
    out = []
    if isinstance(node, dict):
        for k, value in node.items():
            if k == key:
                out.append(value)
            out.extend(find_all(value, key))
    elif isinstance(node, list):
        for value in node:
            out.extend(find_all(value, key))
    return out


def parse_reset(value, now):
    """Return the reset as an aware datetime, or None for an unknown reset.

    Accepts an epoch number (seconds, or milliseconds above 1e12), an ISO 8601 text (naive is UTC),
    or a clock text such as `3:45pm` read in local time as the next time that clock reads.
    """
    if value is None:
        return None
    text = str(value).strip()
    if text == "" or text.lower() == "unknown":
        return None
    if re.fullmatch(r"\d+(\.\d+)?", text):
        number = float(text)
        if number > 1e12:
            number /= 1000
        return datetime.fromtimestamp(number, timezone.utc)
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s*([ap])m\b", text, re.I)
    if m:
        hour = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "p" else 0)
        local = now.astimezone()
        target = local.replace(hour=hour, minute=int(m.group(2) or 0), second=0, microsecond=0)
        if target <= local:
            target += timedelta(days=1)
        return target
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def summarize(run_dir):
    """Read a finished launch's folder: tokens, retry wait, utilization, limit, warning and overage.

    Thinking blocks are dropped by benchlib.stream before anything else. Tokens are summed per message
    id, and the last usage entry of an id counts (rubric A9).
    """
    out = {"tokens": dict.fromkeys(USAGE_KEYS, 0), "api_retry_ms": 0, "utilization": [],
           "warning": False, "overage": False, "reset": None, "kind": None}
    run_dir = Path(run_dir)
    path = run_dir / "stream.jsonl"
    if not path.is_file():
        return out
    last = {}
    for obj in stream.events(path):
        if not isinstance(obj, dict):
            continue
        if obj.get("type") == "assistant":
            msg = obj.get("message") or {}
            if isinstance(msg.get("usage"), dict):
                last[msg.get("id")] = msg["usage"]
        if obj.get("type") == "rate_limit_event":
            info = obj.get("rate_limit_info") or {}
            out["utilization"].extend(find_all(obj, "utilization"))
            if info.get("status") == "allowed_warning":
                out["warning"] = True
            if any(v is True for v in find_all(obj, "overageEnabled")):
                out["overage"] = True
            if info.get("resetsAt") is not None:
                out["reset"] = info["resetsAt"]
        kind = stream.limit_sign(obj)
        if kind and kind != "rejected" and out["kind"] is None:
            out["kind"] = kind
    for usage in last.values():
        for key in USAGE_KEYS:
            out["tokens"][key] += int(usage.get(key) or 0)
    out["api_retry_ms"] = stream.retry_ms(path)
    stderr = run_dir / "stderr.log"
    if out["kind"] is None and stderr.is_file():
        out["kind"] = stream.limit_sign(stderr.read_text(encoding="utf-8", errors="replace"))
        if out["kind"] == "rejected":
            out["kind"] = None
    return out


def model_of(run_dir):
    run_json = Path(run_dir) / "run.json"
    if run_json.is_file():
        return record.load(run_dir).get("model", "")
    return ""


def read_ledger(bench):
    """Return the capacity in force and the last window number, from `log/usage.csv`."""
    path = Path(bench) / "log" / "usage.csv"
    capacity, window = CAPACITY_START, 0
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row.get("kind") == "capacity":
                    capacity = float(row["capacity"])
                if row.get("window"):
                    window = max(window, int(row["window"]))
    return capacity, window


def append_usage(bench, fields):
    """Append one row to `log/usage.csv`, with the header when the file is new."""
    path = Path(bench) / "log" / "usage.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=USAGE_HEADER, extrasaction="ignore")
        if new:
            writer.writeheader()
        writer.writerow({k: fields.get(k, "") for k in USAGE_HEADER})


def disk_reruns(bench, groups):
    """Return (rerun id, row) for each void run on disk whose rerun has not run yet, in file order."""
    runs = Path(bench) / "runs"
    out = []
    for group in groups:
        for row in group["rows"]:
            base = row["run_id"]
            latest = None
            for rid in (base, f"{base}.2", f"{base}.3"):
                if (runs / rid / "run.json").is_file():
                    latest = rid
            if latest is not None and "void" in record.load(runs / latest):
                out.append((next_rerun_id(latest), row))
    return out


class Scheduler:
    """Walks the groups of one block and launches each row through `launch`.

    `launch(run_id, row)` returns `(exit code, stdout text)`. `gate_ok(arm)` and `auth_ok(arm)` return
    `(ok, reason)`. The clock has `now()` and `sleep(seconds)`.
    """

    def __init__(self, bench, groups, clock, launch, gate_ok, auth_ok, reruns=(), disk_ok=None):
        self.bench = Path(bench)
        self.groups = groups
        self.clock = clock
        self.launch_fn = launch
        self.gate_ok = gate_ok
        self.auth_ok = auth_ok
        self.capacity, self.window_no = read_ledger(self.bench)
        self.window = None
        self.clean = 0
        self.reruns = deque(reruns)
        self.disk_ok = disk_ok or machine.disk_check

    def stamp(self):
        return self.clock.now().isoformat(timespec="seconds")

    def open_window(self):
        self.window_no += 1
        self.window = {"id": self.window_no, "reset": None, "used": 0.0, "finished": 0.0,
                       "limit": False, "warned": False, "last_end": None}
        say(f"window {self.window_no} opens at {self.stamp()}, capacity {self.capacity:g}")

    def roll_time(self):
        w = self.window
        if w["reset"] is not None:
            return w["reset"]
        if w["last_end"] is not None:
            return w["last_end"] + IDLE
        return None

    def close_window(self):
        w = self.window
        clean = not w["limit"] and not w["warned"]
        self.clean = self.clean + 1 if clean else 0
        if self.clean >= CLEAN_WINDOWS:
            self.capacity *= CAPACITY_RAISE
            self.clean = 0
            say(f"capacity rises to {self.capacity:g} after {CLEAN_WINDOWS} clean windows")
            append_usage(self.bench, {"kind": "capacity", "time": self.stamp(), "window": w["id"],
                                      "capacity": f"{self.capacity:g}", "note": "two clean windows"})
        self.window = None

    def ensure_window(self):
        if self.window is None:
            self.open_window()
            return
        t = self.roll_time()
        if t is not None and self.clock.now() >= t:
            self.close_window()
            self.open_window()

    def wait_until(self, target):
        delta = (target - self.clock.now()).total_seconds()
        if delta > 0:
            say(f"waiting until {target.isoformat(timespec='seconds')}")
            self.clock.sleep(delta)

    def roll(self):
        """Wait for the current window's roll time, then open the next window."""
        t = self.roll_time()
        if t is not None:
            self.wait_until(t)
        self.close_window()
        self.open_window()

    def fits(self, weight):
        w = self.window
        return w["used"] == 0 or w["used"] + weight <= self.capacity

    def check_auth(self, arm):
        ok, why = self.auth_ok(arm)
        if not ok:
            raise Stop(EXIT_STOP, f"login check failed: {why}")

    def check_group(self, arms):
        try:
            self.disk_ok()
        except machine.DiskLow as exc:
            raise Stop(EXIT_STOP, f"disk gate: {exc}") from exc
        for arm in arms:
            ok, why = self.gate_ok(arm)
            if not ok:
                raise Stop(EXIT_STOP, f"GPU gate not passed for {arm}: {why}")
        self.check_auth(arms[0])

    def pause_until(self, reset, arm):
        self.wait_until(reset + AFTER_RESET)
        self.check_auth(arm)
        self.close_window()
        self.open_window()

    def queue_rerun(self, row, run_id):
        rid = next_rerun_id(run_id)
        self.reruns.appendleft((rid, row))
        say(f"rerun {rid} goes first")

    def drain(self):
        while self.reruns:
            rid, row = self.reruns.popleft()
            self.check_group([row["arm"]])
            self.launch(row, rid)

    def launch(self, row, run_id):
        arm = row["arm"]
        weight = WEIGHT[row["block"]]
        self.ensure_window()
        if not self.fits(weight):
            self.roll()
        start = self.clock.now()
        code, text = self.launch_fn(run_id, row)
        end = self.clock.now()
        run_dir = self.bench / "runs" / run_id
        s = summarize(run_dir)
        w = self.window
        w["used"] += weight
        w["last_end"] = end
        raw_reset = text if (code == 10 and text and text != "unknown") else s["reset"]
        reset = parse_reset(raw_reset, end)
        if reset is not None:
            w["reset"] = reset
        if s["warning"]:
            w["warned"] = True
        tokens = s["tokens"]
        append_usage(self.bench, {
            "kind": "launch", "time": end.isoformat(timespec="seconds"), "run_id": run_id, "weight": weight,
            "model": model_of(run_dir), "start": start.isoformat(timespec="seconds"),
            "end": end.isoformat(timespec="seconds"), "window": w["id"], **tokens,
            "api_retry_ms": s["api_retry_ms"], "utilization": ";".join(str(v) for v in s["utilization"]),
            "outcome": OUTCOME.get(code, f"exit_{code}")})
        if s["overage"]:
            raise Stop(EXIT_STOP, f"overageEnabled is true after {run_id}; usage credits must stay off")
        if code == 0:
            w["finished"] += weight
        elif code == 10:
            w["limit"] = True
            if s["kind"] == "weekly":
                raise Stop(EXIT_STOP, f"weekly limit after {run_id}; resets {raw_reset}. Start again after the reset.")
            if reset is None:
                raise Stop(EXIT_STOP, f"usage limit after {run_id} with no reset time")
            if w["finished"] > 0:
                self.capacity, note = LIMIT_SHARE * w["finished"], "usage limit"
            else:
                self.capacity, note = float(weight), "usage limit with no finished unit: one launch"
            append_usage(self.bench, {"kind": "capacity", "time": self.stamp(), "window": w["id"],
                                      "capacity": f"{self.capacity:g}", "note": note})
            self.queue_rerun(row, run_id)
            self.pause_until(reset, arm)
            return
        elif code in (11, 13):
            self.queue_rerun(row, run_id)
        elif code == 12:
            raise Stop(EXIT_STOP, f"auth void after {run_id}: the login is not the subscription. "
                                  "Fix it, then start again.")
        else:
            raise Stop(EXIT_INTERNAL, f"run_agent.py exit {code} on {run_id}")
        if w["warned"]:
            if reset is None:
                raise Stop(EXIT_STOP, f"usage warning after {run_id} with no reset time")
            self.pause_until(reset, arm)

    def run(self):
        for rid, row in disk_reruns(self.bench, self.groups):
            self.reruns.append((rid, row))
        for group in self.groups:
            rows = group["rows"]
            self.drain()
            self.check_group(sorted({r["arm"] for r in rows}))
            self.ensure_window()
            gw = sum(WEIGHT[r["block"]] for r in rows)
            if gw <= self.capacity and not self.fits(gw):
                self.roll()
            for row in rows:
                self.drain()
                self.launch(row, row["run_id"])
        self.drain()


def simulate(groups, capacity):
    """Return the plan: each group with its weight and the windows it takes at `capacity`. Launches nothing."""
    state = {"idx": 1, "used": 0.0}

    def take(weight, spans):
        if state["used"] > 0 and state["used"] + weight > capacity:
            state["idx"] += 1
            state["used"] = 0.0
        state["used"] += weight
        if state["idx"] not in spans:
            spans.append(state["idx"])

    out = []
    for group in groups:
        rows = group["rows"]
        gw = sum(WEIGHT[r["block"]] for r in rows)
        if gw <= capacity and state["used"] > 0 and state["used"] + gw > capacity:
            state["idx"] += 1
            state["used"] = 0.0
        spans = []
        for r in rows:
            take(WEIGHT[r["block"]], spans)
        out.append({"group": group["name"], "entry": group["key"][0], "rows": len(rows),
                    "arms": sorted({r["arm"] for r in rows}), "weight": gw, "windows": spans})
    return out


def make_launch(bench, round_label):
    order_path = Path(bench) / "order" / f"{round_label}.json"

    def launch(run_id, row):
        arm_json = Path(bench) / "arms" / f"{row['arm']}.json"
        if not arm_json.is_file():
            raise Stop(EXIT_INTERNAL, f"{arm_json} is missing")
        argv = [sys.executable, str(SCRIPTS / "run_agent.py"), run_id, "--order", str(order_path),
                "--arm-json", str(arm_json)]
        say(f"launch {run_id}")
        done = subprocess.run(argv, cwd=bench, stdout=subprocess.PIPE, text=True, check=False)
        return done.returncode, done.stdout.strip()

    return launch


def make_gate(bench):
    def gate_ok(arm):
        done = subprocess.run([sys.executable, str(SCRIPTS / "gate_gpu.py"), "status", arm], cwd=bench,
                              capture_output=True, text=True, check=False)
        return done.returncode == 0, (done.stderr or done.stdout).strip()[-300:]

    return gate_ok


def make_auth(bench):
    """Check the login with `claude auth status --json` (harness 3.6). Prints only key names, never values.

    The environment comes from sandbox.env and CLAUDE_CONFIG_DIR as run_agent.py sets it. The command is
    not wrapped, because no run folder exists before a group starts.
    """
    def auth_ok(arm):
        folder = Path(bench) / "log" / "auth-check"
        for sub in ("home", "tmp"):
            (folder / sub).mkdir(parents=True, exist_ok=True)
        env = {**sandbox.env(Path(bench) / "arms" / f"{arm}.json", folder),
               "CLAUDE_CONFIG_DIR": str(Path(bench) / "claude-home")}
        try:
            done = subprocess.run(["claude", "auth", "status", "--json"], env=env, cwd=folder,
                                  capture_output=True, text=True, timeout=120, check=False)
            data = json.loads(done.stdout)
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
            return False, f"no usable auth status ({type(exc).__name__})"
        if not isinstance(data, dict):
            return False, "auth status is not a JSON object"
        subscription = data.get("loggedIn") is True and re.search(r"subscription|claude\.ai",
                                                                   json.dumps(data), re.I)
        return bool(subscription), "" if subscription else f"fields {sorted(data)} show no subscription login"

    return auth_ok


def cmd_run(args, bench):
    require_mode(bench)
    groups = load_groups(bench, args.round, args.block)
    sched = Scheduler(bench, groups, RealClock(), make_launch(bench, args.round), make_gate(bench),
                      make_auth(bench))
    sched.run()
    say("schedule: all groups ran")
    return 0


def cmd_plan(args, bench):
    require_mode(bench)
    groups = load_groups(bench, args.round, args.block)
    capacity, _ = read_ledger(bench)
    result = {"round": args.round, "block": args.block, "capacity": capacity,
              "windows": 0, "groups": simulate(groups, capacity)}
    result["windows"] = max((max(g["windows"]) for g in result["groups"]), default=0)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


# ---------------------------------------------------------------- self-test

FIXTURES = benchlib.BENCH / "scripts" / "testdata" / "S24"
T0 = datetime(2026, 11, 23, 12, 0, 0, tzinfo=timezone.utc)
CHECKS = []


def rule(name, passing, failing):
    CHECKS.append((name, passing, failing))


class FakeClock:
    def __init__(self, start):
        self.t = start

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.t += timedelta(seconds=seconds)


def write_fixtures():
    """Write the recorded stream lines of the self-test into scripts/testdata/S24/."""
    FIXTURES.mkdir(parents=True, exist_ok=True)
    lines = {
        "usage.jsonl": [
            {"type": "assistant", "message": {"id": "m1", "content": [
                {"type": "thinking", "thinking": "not kept"}, {"type": "text", "text": "hi"}],
                "usage": {"input_tokens": 5, "cache_creation_input_tokens": 0,
                          "cache_read_input_tokens": 100, "output_tokens": 10}}},
            {"type": "assistant", "message": {"id": "m1", "content": [{"type": "text", "text": "hi"}],
                "usage": {"input_tokens": 5, "cache_creation_input_tokens": 0,
                          "cache_read_input_tokens": 100, "output_tokens": 30}}},
            {"type": "assistant", "message": {"id": "m2", "content": [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": 2, "cache_creation_input_tokens": 3,
                          "cache_read_input_tokens": 4, "output_tokens": 6}}},
            {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "utilization": 0.42,
                                                              "overageEnabled": False}},
        ],
        "warn.jsonl": [{"type": "rate_limit_event", "rate_limit_info": {
            "status": "allowed_warning", "resetsAt": "2026-11-23T15:00:00Z", "utilization": 0.9}}],
        "overage.jsonl": [{"type": "rate_limit_event", "rate_limit_info": {
            "status": "allowed", "overageEnabled": True}}],
        "limit.jsonl": [{"type": "result", "is_error": True,
                         "result": "You've hit your session limit · resets 3:45pm"}],
        "weekly.jsonl": [{"type": "result", "is_error": True,
                          "result": "You've hit your weekly limit · resets Nov 30"}],
        "plain.jsonl": [{"type": "assistant", "message": {"id": "m9", "content": [
            {"type": "text", "text": "done"}]}}],
    }
    for name, rows in lines.items():
        (FIXTURES / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def fake_bench(tag):
    import tempfile
    bench = Path(tempfile.mkdtemp(prefix=f"s24-{tag}-"))
    for sub in ("log", "runs", "arms", "order"):
        (bench / sub).mkdir(parents=True, exist_ok=True)
    return bench


def row(run_id, arm, block, cell, rep, group, mark=None):
    out = {"arm": arm, "block": block, "cell": cell, "group": group, "position": 0,
           "replicate": rep, "run_id": run_id}
    if mark:
        out["mark"] = mark
    return out


def order_of(entries):
    return {"round": "R1", "entries": entries}


def draw_j(rounds=("J1",)):
    """Block J groups: `rounds` tasks, each with replicate 1 over five arms."""
    arms = ["remotion", "movas", "hyperframes", "givemotion", "fframes"]
    rows = []
    for task in rounds:
        for arm in arms:
            rows.append(row(f"R1-J-{task}-{arm}-r1", arm, "J", task, 1, f"{task}-r1"))
    return order_of([{"kind": "draw", "block": "J", "rows": rows}])


class FakeLaunch:
    """Stands in for run_agent.py: returns scripted exit codes and writes a run folder."""

    def __init__(self, bench, clock, script):
        self.bench = bench
        self.clock = clock
        self.script = {k: list(v) for k, v in script.items()}
        self.calls = []

    def __call__(self, run_id, row_):
        self.calls.append((run_id, self.clock.now()))
        code, text, fixture = (self.script.get(run_id) or [(0, "", "plain.jsonl")]).pop(0)
        folder = self.bench / "runs" / run_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "run.json").write_text(json.dumps({"model": "claude-haiku-5-5"}), encoding="utf-8")
        if fixture:
            (folder / "stream.jsonl").write_text((FIXTURES / fixture).read_text(encoding="utf-8"),
                                                 encoding="utf-8")
        return code, text


def ok_gate(arm):
    return True, ""


def ok_auth(arm):
    return True, ""


def ok_disk():
    return 100.0


def run_sched(bench, groups, script, start=T0, gate=ok_gate, auth=ok_auth, disk=ok_disk):
    clock = FakeClock(start)
    launch = FakeLaunch(bench, clock, script)
    sched = Scheduler(bench, groups, clock, launch, gate, auth, disk_ok=disk)
    sched.clock = clock
    return sched, launch, clock


def expect_stop(fn, code):
    try:
        fn()
    except Stop as exc:
        return exc.code == code
    return False


def mode_file(bench, mode):
    (bench / "log" / "run-mode.json").write_text(json.dumps({"mode": mode}), encoding="utf-8")


def ledger_launch_windows(bench):
    lines = (bench / "log" / "usage.csv").read_text(encoding="utf-8").splitlines()
    return [int(ln.split(",")[7]) for ln in lines if ",launch," in ln]


def ledger_launch_outcomes(bench):
    rows = (bench / "log" / "usage.csv").read_text(encoding="utf-8").splitlines()
    return [ln.split(",")[14] for ln in rows if ",launch," in ln]


def j_groups(tasks=("J1",)):
    return build_groups(draw_j(tasks), "J")


def a_groups():
    rows = [row(f"R1-A-A-{arm}-r1", arm, "A", "A", 1, "A-r1") for arm in
            ("remotion", "movas", "hyperframes", "givemotion", "fframes")]
    return build_groups(order_of([{"kind": "draw", "block": "A", "rows": rows}]), "A")


def check_run_mode_pass():
    bench = fake_bench("mode-ok")
    mode_file(bench, "sandbox")
    return require_mode(bench) == "sandbox"


def check_run_mode_fail():
    try:
        require_mode(fake_bench("mode-missing"))
    except BadInput:
        return True
    return False


def check_groups_pass():
    order = order_of([{"kind": "draw", "block": "C", "rows": [
        row("R1-C-N1-movas-r1", "movas", "C", "N1", 1, "N1-r1"),
        row("R1-C-N1-remotion-r1", "remotion", "C", "N1", 1, "N1-r1"),
        {"arm": "movas", "block": "F", "cell": "F1", "group": "N1-r1", "position": 0,
         "replicate": 1, "run_id": "R1-F-F1-movas-r1"},
        {"arm": "remotion", "block": "F", "cell": "F1", "group": "N1-r1", "position": 0,
         "replicate": 1, "run_id": "R1-F-F1-remotion-r1"}]}])
    groups = build_groups(order, "C")
    return len(groups) == 1 and [r["arm"] for r in groups[0]["rows"]] == ["movas", "remotion"]


def check_groups_fail():
    try:
        load_groups(fake_bench("g"), "R1", "G")
    except BadInput:
        return True
    return False


def check_gate_pass():
    bench = fake_bench("gate-ok")
    sched, launch, _ = run_sched(bench, j_groups(), {})
    sched.run()
    return len(launch.calls) == 5


def check_gate_fail():
    bench = fake_bench("gate-bad")
    sched, launch, _ = run_sched(bench, j_groups(), {}, gate=lambda arm: (False, "closed"))
    return expect_stop(sched.run, EXIT_STOP) and launch.calls == []


def check_auth_pass():
    bench = fake_bench("auth-ok")
    sched, launch, _ = run_sched(bench, j_groups(), {})
    sched.run()
    return len(launch.calls) == 5


def check_auth_fail():
    bench = fake_bench("auth-bad")
    sched, launch, _ = run_sched(bench, j_groups(), {}, auth=lambda arm: (False, "no subscription"))
    return expect_stop(sched.run, EXIT_STOP) and launch.calls == []


def check_packing_pass():
    """Two J groups fill window 1 (40 units of weight 4 over 10 rows); the third group opens window 2."""
    bench = fake_bench("pack")
    sched, launch, clock = run_sched(bench, j_groups(("J1", "J2", "J3")), {})
    sched.run()
    windows = ledger_launch_windows(bench)
    idle_wait = launch.calls[10][1] - launch.calls[9][1] >= IDLE
    return windows == [1] * 10 + [2] * 5 and len(launch.calls) == 15 and idle_wait


def check_packing_fail():
    """With capacity 1000 nothing may roll: a fill beyond capacity 40 is the wrong result, and it is absent."""
    bench = fake_bench("pack-big")
    sched, launch, _ = run_sched(bench, j_groups(("J1", "J2", "J3")), {})
    sched.capacity = 1000.0
    sched.run()
    return set(ledger_launch_windows(bench)) == {1}


def check_oversize_pass():
    bench = fake_bench("oversize")
    sched, launch, _ = run_sched(bench, a_groups(), {})
    sched.run()
    return ledger_launch_windows(bench) == [1, 2, 3, 4, 5]


def check_oversize_fail():
    bench = fake_bench("oversize-big")
    sched, _, _ = run_sched(bench, a_groups(), {})
    sched.capacity = 500.0
    sched.run()
    return ledger_launch_windows(bench) != [1, 2, 3, 4, 5]


def check_limit_pass():
    groups = j_groups()
    bench = fake_bench("limit")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(10, "2026-11-23T14:00:00Z", "limit.jsonl")]})
    sched.run()
    reset_t = datetime(2026, 11, 23, 14, 5, 0, tzinfo=timezone.utc)
    return launch.calls[1] == (first + ".2", reset_t)


def check_limit_fail():
    groups = j_groups()
    bench = fake_bench("weekly")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(10, "resets Nov 30", "weekly.jsonl")]})
    return expect_stop(sched.run, EXIT_STOP) and len(launch.calls) == 1


def check_retry_pass():
    groups = j_groups()
    bench = fake_bench("retry")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(11, "", None)]})
    sched.run()
    return launch.calls[1] == (first + ".2", T0)


def check_auth_void_fail():
    groups = j_groups()
    bench = fake_bench("auth-void")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(12, "", None)]})
    return expect_stop(sched.run, EXIT_STOP) and len(launch.calls) == 1


def check_warning_pass():
    groups = j_groups()
    bench = fake_bench("warn")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(0, "", "warn.jsonl")]})
    sched.run()
    return launch.calls[1][1] == datetime(2026, 11, 23, 15, 5, 0, tzinfo=timezone.utc)


def check_warning_fail():
    groups = j_groups()
    bench = fake_bench("nowarn")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(0, "", "plain.jsonl")]})
    sched.run()
    return launch.calls[1][1] == T0


def check_overage_pass():
    groups = j_groups()
    bench = fake_bench("overage")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(0, "", "overage.jsonl")]})
    return expect_stop(sched.run, EXIT_STOP) and len(launch.calls) == 1


def check_overage_fail():
    groups = j_groups()
    bench = fake_bench("no-overage")
    first = groups[0]["rows"][0]["run_id"]
    sched, launch, _ = run_sched(bench, groups, {first: [(0, "", "usage.jsonl")]})
    sched.run()
    return len(launch.calls) == 5


def check_capacity_pass():
    bench = fake_bench("cap")
    sched, _, _ = run_sched(bench, [], {})
    for _ in range(2):
        sched.ensure_window()
        sched.window["used"] = 0.0
        sched.close_window()
    return abs(sched.capacity - 50.0) < 1e-9


def check_capacity_fail():
    bench = fake_bench("cap-one")
    sched, _, _ = run_sched(bench, [], {})
    sched.ensure_window()
    sched.close_window()
    return abs(sched.capacity - 40.0) < 1e-9


def check_limit_cut_pass():
    groups = j_groups()
    bench = fake_bench("limitcap")
    first = groups[0]["rows"][0]["run_id"]
    sched, _, _ = run_sched(bench, groups, {first: [(10, "2026-11-23T14:00:00Z", "limit.jsonl")]})
    sched.ensure_window()
    sched.window["finished"] = 30.0
    sched.launch(groups[0]["rows"][0], first)
    return abs(sched.capacity - 24.0) < 1e-9


def check_limit_cut_fail():
    groups = j_groups()
    bench = fake_bench("limitcap-noreset")
    first = groups[0]["rows"][0]["run_id"]
    sched, _, _ = run_sched(bench, groups, {first: [(10, "unknown", "limit.jsonl")]})
    sched.ensure_window()
    sched.window["finished"] = 30.0
    return expect_stop(lambda: sched.launch(groups[0]["rows"][0], first), EXIT_STOP)


def check_reset_pass():
    now = datetime(2026, 11, 23, 12, 0, 0, tzinfo=timezone.utc)
    epoch = parse_reset(1800000000, now) == datetime.fromtimestamp(1800000000, timezone.utc)
    iso = parse_reset("2026-11-23T14:00:00Z", now) == datetime(2026, 11, 23, 14, 0, tzinfo=timezone.utc)
    clock_text = parse_reset("3:45pm", now).astimezone()
    return epoch and iso and clock_text.hour == 15 and clock_text.minute == 45


def check_reset_fail():
    now = datetime(2026, 11, 23, 12, 0, 0, tzinfo=timezone.utc)
    return parse_reset("unknown", now) is None and parse_reset("", now) is None


def check_tokens_pass():
    bench = fake_bench("tokens")
    folder = bench / "runs" / "x"
    folder.mkdir(parents=True)
    (folder / "stream.jsonl").write_text((FIXTURES / "usage.jsonl").read_text(encoding="utf-8"),
                                         encoding="utf-8")
    s = summarize(folder)
    want = {"input_tokens": 7, "cache_creation_input_tokens": 3, "cache_read_input_tokens": 104,
            "output_tokens": 36}
    return s["tokens"] == want and s["utilization"] == [0.42] and s["api_retry_ms"] == 0


def check_tokens_fail():
    s = summarize(fake_bench("tokens-absent") / "runs" / "absent")
    return sum(s["tokens"].values()) == 0 and s["utilization"] == []


def check_plan_pass():
    groups = j_groups(("J1", "J2", "J3"))
    plan = simulate(groups, 40.0)
    bench = fake_bench("plan")
    launch = FakeLaunch(bench, FakeClock(T0), {})
    return max(max(g["windows"]) for g in plan) == 2 and launch.calls == []


def check_plan_fail():
    plan = simulate(j_groups(("J1", "J2", "J3")), 1000.0)
    return max(max(g["windows"]) for g in plan) != 2


def check_disk_pass():
    groups = j_groups()
    bench = fake_bench("disk")
    base = groups[0]["rows"][0]["run_id"]
    (bench / "runs" / base).mkdir(parents=True)
    (bench / "runs" / base / "run.json").write_text(json.dumps({"void": "other"}), encoding="utf-8")
    return [rid for rid, _ in disk_reruns(bench, groups)] == [base + ".2"]


def check_disk_fail():
    groups = j_groups()
    bench = fake_bench("disk-done")
    base = groups[0]["rows"][0]["run_id"]
    for rid, body in ((base, {"void": "other"}), (base + ".2", {})):
        (bench / "runs" / rid).mkdir(parents=True)
        (bench / "runs" / rid / "run.json").write_text(json.dumps(body), encoding="utf-8")
    return disk_reruns(bench, groups) == []


def check_zero_finished_pass():
    """A limit with no finished unit in the window sets the capacity to one launch, not 0."""
    groups = j_groups()
    bench = fake_bench("limit-zero")
    first = groups[0]["rows"][0]["run_id"]
    sched, _, _ = run_sched(bench, groups, {first: [(10, "2026-11-23T14:00:00Z", "limit.jsonl")]})
    sched.ensure_window()
    sched.launch(groups[0]["rows"][0], first)
    return abs(sched.capacity - WEIGHT["J"]) < 1e-9 and sched.capacity > 0


def check_zero_finished_fail():
    """The old rule's result, 80% of zero, is absent after the same limit."""
    groups = j_groups()
    bench = fake_bench("limit-zero-b")
    first = groups[0]["rows"][0]["run_id"]
    sched, _, _ = run_sched(bench, groups, {first: [(10, "2026-11-23T14:00:00Z", "limit.jsonl")]})
    sched.ensure_window()
    sched.launch(groups[0]["rows"][0], first)
    cap, _ = read_ledger(bench)
    return cap != 0.0


def check_disk_gate_pass():
    bench = fake_bench("diskgate-ok")
    sched, launch, _ = run_sched(bench, j_groups(), {})
    sched.run()
    return len(launch.calls) == 5


def check_disk_gate_fail():
    def low():
        raise machine.DiskLow("12.0 GB free")
    bench = fake_bench("diskgate-low")
    sched, launch, _ = run_sched(bench, j_groups(), {}, disk=low)
    return expect_stop(sched.run, EXIT_STOP) and launch.calls == []


def check_rerun_pass():
    return next_rerun_id("R1-C-N1-movas-r2") == "R1-C-N1-movas-r2.2" and \
        next_rerun_id("R1-C-N1-movas-r2.2") == "R1-C-N1-movas-r2.3"


def check_rerun_fail():
    return expect_stop(lambda: next_rerun_id("R1-C-N1-movas-r2.3"), EXIT_STOP)


def register():
    pairs = [
        ("S24-R1 run mode", check_run_mode_pass, check_run_mode_fail),
        ("S24-R2 groups and blocks", check_groups_pass, check_groups_fail),
        ("S24-R3 GPU gate", check_gate_pass, check_gate_fail),
        ("S24-R4 login", check_auth_pass, check_auth_fail),
        ("S24-R5 window packing", check_packing_pass, check_packing_fail),
        ("S24-R6 oversize group", check_oversize_pass, check_oversize_fail),
        ("S24-R7 usage limit", check_limit_pass, check_limit_fail),
        ("S24-R8 API retry void", check_retry_pass, check_auth_void_fail),
        ("S24-R9 warning", check_warning_pass, check_warning_fail),
        ("S24-R10 overage", check_overage_pass, check_overage_fail),
        ("S24-R11 capacity rise", check_capacity_pass, check_capacity_fail),
        ("S24-R12 limit cut", check_limit_cut_pass, check_limit_cut_fail),
        ("S24-R13 reset parsing", check_reset_pass, check_reset_fail),
        ("S24-R14 token ledger", check_tokens_pass, check_tokens_fail),
        ("S24-R15 plan launches nothing", check_plan_pass, check_plan_fail),
        ("S24-R16 pending reruns on disk", check_disk_pass, check_disk_fail),
        ("S24-R17 rerun ids", check_rerun_pass, check_rerun_fail),
        ("S24-R18 limit with no finished unit", check_zero_finished_pass, check_zero_finished_fail),
        ("S24-R19 disk gate", check_disk_gate_pass, check_disk_gate_fail),
    ]
    for name, passing, failing in pairs:
        rule(name, passing, failing)


def run_self_test():
    write_fixtures()
    register()
    failures = 0
    for name, passing, failing in CHECKS:
        results = []
        for label, fn in (("pass case", passing), ("fail case", failing)):
            try:
                ok = bool(fn())
            except Exception as exc:  # a crash is a failed case, and it is printed
                ok = False
                say(f"    {name} {label}: {type(exc).__name__}: {str(exc)[:160]}")
            results.append(ok)
        status = "PASS" if all(results) else "FAIL"
        failures += 0 if all(results) else 1
        print(f"{status} {name}: pass case {'ok' if results[0] else 'FAILED'}, "
              f"fail case {'ok' if results[1] else 'FAILED'}", flush=True)
    total = len(CHECKS)
    print(f"selftest: {total - failures} of {total} checks passed", flush=True)
    return 0 if failures == 0 else 1


def main(argv):
    if "--self-test" in argv:
        return run_self_test()
    parser = argparse.ArgumentParser(description="S24 schedule: launch the runs of one round and block")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("run", "plan"):
        p = sub.add_parser(name)
        p.add_argument("round")
        p.add_argument("block")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return EXIT_BAD_INPUT
    bench = benchlib.BENCH
    try:
        if args.cmd == "run":
            return cmd_run(args, bench)
        return cmd_plan(args, bench)
    except BadInput as exc:
        say(f"schedule.py: {exc}")
        return EXIT_BAD_INPUT
    except Stop as exc:
        say(f"schedule.py stopped: {exc}")
        return exc.code
    except Exception as exc:  # internal error: report and exit 3
        say(f"schedule.py: internal error: {exc!r}")
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
