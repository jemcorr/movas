"""Machine gate and machine state (harness section 4, step 5)."""
import os
import shutil
import subprocess
import sys
import time

import benchlib

LOAD_LIMIT = 2.0
QUIET_SECONDS = 60
SAMPLE_SECONDS = 5
BUSY_PROCESSES = ("claude", "ffmpeg", "chrome-headless-shell", "Chromium", "deno", "cargo", "rustc")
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


def state():
    """Return the machine state of section 4 step 5, as a dict.

    Keys: `loadavg` (the three load averages), `pmset_batt`, `pmset_therm`,
    `df_kb` (df -k of the bench root), `vm_stat`, `busy` (the busy process
    names running outside this one), `sw_vers`, and `versions` (Node, Deno,
    rustc and ffmpeg, each None when the tool is missing).
    """
    return {
        "loadavg": list(os.getloadavg()),
        "pmset_batt": _text(["pmset", "-g", "batt"]),
        "pmset_therm": _text(["pmset", "-g", "therm"]),
        "df_kb": _text(["df", "-k", str(benchlib.BENCH)]),
        "vm_stat": _text(["vm_stat"]),
        "busy": _busy_outside(),
        "sw_vers": _text(["sw_vers"]),
        "versions": {name: _version(name) for name in VERSION_COMMANDS},
    }


def gate():
    """Wait until the machine is quiet, then return `state()`.

    Quiet means: the 1-minute load average stayed under 2.0 for 60 s (sampled
    every 5 s), the power source is AC, and no busy process runs outside this
    one. The wait has no timeout. Progress goes to stderr.
    """
    quiet_since = None
    while True:
        load = os.getloadavg()[0]
        busy = _busy_outside()
        ok = load < LOAD_LIMIT and _on_ac() and not busy
        now = time.monotonic()
        if ok:
            if quiet_since is None:
                quiet_since = now
            if now - quiet_since >= QUIET_SECONDS:
                return state()
        else:
            quiet_since = None
            reason = []
            if load >= LOAD_LIMIT:
                reason.append(f"load {load:.2f}")
            if not _on_ac():
                reason.append("not on AC power")
            if busy:
                reason.append("busy: " + ", ".join(busy))
            print("machine gate waits: " + "; ".join(reason), file=sys.stderr)
        time.sleep(SAMPLE_SECONDS)
