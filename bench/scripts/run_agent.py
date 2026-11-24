"""S05 run_agent.py: one agent run, steps 1 to 12 of harness section 4.

Rubric 1.4, 5.1, 5.2, 7.1, A9, A12, A16, A18, A21 to A23, A33.

Run:       uv run scripts/run_agent.py <run id> --order order/<round>.json --arm-json arms/<arm>.json
Self-test: uv run scripts/run_agent.py --self-test

Exit codes: 0 run finished (an over-cap or retro stop also exits 0), 10 usage-limit void
(reset time on stdout), 11 API-retry void, 12 auth void, 13 other void, 2 bad input
(a failed or stale GPU gate row, or the disk gate), 3 internal error. The script never
retries a run. A rerun has the id of the void run with `.2` (or `.3`) added; it reads the
order row of the base id and records `rerun_of` (harness 6).

Records kept besides harness 4 step 10: the session folder with the full tool results
(`session-files/`, `session-files-after-f1/`), the template diff (`diff.patch`,
`diff-stat.json`), the agent's own output files (arm `output_globs`, cloned to `outputs/`
and `outputs-f1/`), `tree-manifest-after-f1.json`, CPU time and peak RSS of the session
process (`time.txt`, run.json `resources`), the load trace, the gate's samples, and the
small files copied to `docs/bench/runs/<run id>/` (rubric A21).
"""
import argparse
import csv
import datetime as dt
import difflib
import fnmatch
import gzip
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
import uuid
from pathlib import Path

import benchlib
from benchlib import lock, machine, record, sandbox, spec, stream

DOCS = Path.home() / "git" / "movas" / "docs" / "bench"
EXIT_BAD_INPUT = 2
EXIT_INTERNAL = 3
VOID_EXIT = {"usage_limit": 10, "api_retry": 11, "auth_api_key": 12, "other": 13}
MODEL_IDS = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5"}
BLOCK_TYPES = {"A": "a-first-cut", "B": "b-port", "C": "note", "D": "note", "E": "note",
               "F": "f-follow-up", "J": "j-flex"}
TOOLS = ["Bash", "Read", "Edit", "Write", "Glob", "Grep", "Skill"]
DISALLOWED = ["WebSearch", "WebFetch", "Agent"]
CAFFEINATE = ["caffeinate", "-dimsu"]
RETRY_LIMIT_MS = 30_000
RETRO_SECONDS = 180
RETRO_OUTPUT = 5_000
F1_WAIT_S = 60
POLL_S = 5
KILL_WAIT_S = 10
ACCOUNT_LOCKS = ["assets", "scorer-private", "scripts", "skills", "templates", "tools", "arms"]
FROZEN_FILES = ["film.md", "notes.md", "arms.md", "rubric.md", "brief.md"]
RUN_ID = re.compile(r"(?P<round>R\d+)-(?P<block>[A-Z])-(?P<cell>[A-Za-z0-9]+)-(?P<arm>[a-z0-9]+)-r(?P<rep>\d+)"
                    r"(?:\.(?P<rerun>[2-9]))?")
REPO_FILES = ["run.json", "prompt.txt", "machine-start.json", "machine-end.json", "stream.jsonl",
              "session.jsonl", "stderr.log", "REPORT.md", "RETRO.md", "artifacts.json", "time.txt",
              "tree-manifest-before.json", "tree-manifest-after.json", "tree-manifest-after-f1.json",
              "diff-stat.json", "diff.patch", "f1.txt", "f1-reply.txt", "stream-f1.jsonl", "stderr-f1.log",
              "session-after-f1.jsonl", "time-f1.txt", "outside-changes.json"]
REPO_DIRS = ["session-files", "session-files-after-f1"]
DIFF_TEXT_LIMIT = 2 << 20
PLACEHOLDER = re.compile(r"\{\{(TASK|WALL_CAP_MIN|OUTPUT_CAP|RUN_RULE)\}\}")
PROMPT_BEGIN, PROMPT_END = "=====PROMPT BEGIN=====", "=====PROMPT END====="
TOOL_SECTION = re.compile(r"^## Your tool\n.*?(?=^## |\Z)", re.M | re.S)
THINKING = {"thinking", "redacted_thinking"}
VOID_HEADER = ["time", "run_id", "reason", "evidence", "reset", "wall_s", "output_tokens"]
RERUN_HEADER = ["time", "run_id", "case", "reason"]


class Stop(Exception):
    """A stop with its exit code. The message goes to stderr."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def log(message):
    print(message, file=sys.stderr, flush=True)


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def stamp(value=None):
    return (value or now_utc()).isoformat()


def parse_ts(value):
    return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dotted(obj, path):
    node = obj
    for part in str(path).split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node


def parse_run_id(run_id):
    """Return the parts of a run id, with `base` (the id without a rerun suffix) and `rerun_of`."""
    m = RUN_ID.fullmatch(run_id)
    if not m:
        return None
    ids = m.groupdict()
    ids["base"] = run_id.rsplit(".", 1)[0] if ids["rerun"] else run_id
    n = int(ids["rerun"]) if ids["rerun"] else None
    ids["rerun_of"] = None if n is None else (ids["base"] if n == 2 else f"{ids['base']}.{n - 1}")
    return ids


def model_id_of(model):
    if model in MODEL_IDS:
        return MODEL_IDS[model]
    if str(model).startswith("claude-"):
        return model
    raise Stop(EXIT_BAD_INPUT, f"unknown model {model!r} in the card")


def agent_body(text):
    """Return the prompt body between the PROMPT BEGIN and PROMPT END lines."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.strip() == PROMPT_BEGIN]
    ends = [i for i, line in enumerate(lines) if line.strip() == PROMPT_END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] > ends[0]:
        raise ValueError("the prompt markers are missing or repeated")
    return "\n".join(lines[starts[0] + 1:ends[0]])


def wrapper_text(body):
    """Return the agent file's body with the "Your tool" section and the task removed."""
    return TOOL_SECTION.sub("", body).replace("{{TASK}}", "")


def fill(body, card, run_rule):
    """Replace the four placeholders, each in one pass, from the card and the run mode."""
    values = {"TASK": card["wording"], "WALL_CAP_MIN": str(card["caps"][0]),
              "OUTPUT_CAP": str(card["caps"][1]), "RUN_RULE": run_rule}
    return PLACEHOLDER.sub(lambda m: values[m.group(1)], body)


def rubric_ok(frozen):
    """True when rubric.md hashes to its line of rubric.sha256."""
    digest = record.sha256(Path(frozen) / "rubric.md")
    for line in (Path(frozen) / "rubric.sha256").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == "rubric.md":
            return parts[0] == digest
    return False


def pin_ok(version_output, pin):
    """True when the first word of `claude --version` equals the pin."""
    words = str(version_output).split()
    return bool(words) and words[0] == str(pin)


def gate_ok(rows, arm):
    """True when the newest GPU gate row of the arm (by `time`, the row format of S23) is a pass."""
    mine = [r for r in rows if r.get("arm") == arm]
    if not mine:
        return False
    newest = max(mine, key=lambda r: str(r.get("time", "")))
    return newest.get("pass") is True


def gate_current(bench, arm):
    """True when `gate_gpu.py status <arm>` exits 0: newest row passed and its four hashes are current."""
    done = subprocess.run([sys.executable, str(Path(bench) / "scripts" / "gate_gpu.py"), "status", arm],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    return done.returncode == 0, (done.stderr or done.stdout).strip()


def account_exempt(rows, arm):
    """The files that the arm's newest gate row showed its own documented commands write (A33)."""
    mine = [r for r in rows if r.get("arm") == arm]
    if not mine:
        return set()
    return set(max(mine, key=lambda r: str(r.get("time", ""))).get("account_files") or [])


def time_record(path):
    """CPU time and peak RSS of the session process from `/usr/bin/time -l` (benchlib.machine)."""
    text = read_text(path)
    return {**machine.parse_time_l(text), "time_scope": "/usr/bin/time -l of caffeinate, the CLI and the "
            "children it waited for; a process that detached from the tree is not counted"}


def bad_env_names(arm):
    """Names of the arm's env that start with ANTHROPIC_, or with CLAUDE_ other than CLAUDE_CONFIG_DIR."""
    return [n for n in arm.get("env", {})
            if n.startswith("ANTHROPIC_") or (n.startswith("CLAUDE_") and n != "CLAUDE_CONFIG_DIR")]


def ignored(rel, globs):
    """True when a relative path, or one of its parts, matches a tree_ignore glob."""
    parts = rel.split("/")
    return any(fnmatch.fnmatch(rel, g) or any(fnmatch.fnmatch(p, g) for p in parts) for g in globs)


def drop_thinking(obj):
    """Remove thinking content blocks from a parsed line, in place, before anything else."""
    if not isinstance(obj, dict):
        return obj
    for holder in (obj, obj.get("message")):
        if isinstance(holder, dict) and isinstance(holder.get("content"), list):
            holder["content"] = [b for b in holder["content"]
                                 if not (isinstance(b, dict) and b.get("type") in THINKING)]
    return obj


def read_lines(path):
    """Return the parsed complete lines of a JSON-lines file. A partly written last line waits."""
    p = Path(path)
    if not p.exists():
        return []
    parts = p.read_text(encoding="utf-8", errors="replace").split("\n")
    if parts and parts[-1] != "":
        parts = parts[:-1]
    out = []
    for raw in parts:
        if not raw.strip():
            continue
        try:
            out.append(drop_thinking(json.loads(raw)))
        except json.JSONDecodeError:
            continue
    return out


def read_text(path):
    p = Path(path)
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def find_limit(objs, stderr_text):
    """Return the first limit sign of the stream or of stderr, or None (harness 3.7)."""
    for obj in objs:
        if isinstance(obj, dict) and obj.get("type") == "result" and not obj.get("is_error"):
            continue
        kind = stream.limit_sign(obj)
        if kind:
            text = json.dumps(obj, ensure_ascii=False)
            return {"kind": kind, "reset": limit_reset(obj, text), "evidence": text[:300]}
    kind = stream.limit_sign(stderr_text) if stderr_text else None
    if kind:
        return {"kind": kind, "reset": limit_reset(None, stderr_text), "evidence": stderr_text[:300]}
    return None


def limit_reset(obj, text):
    if isinstance(obj, dict) and obj.get("type") == "rate_limit_event":
        return (obj.get("rate_limit_info") or {}).get("resetsAt")
    m = re.search(r'resets ([^"\\\n]+)', text)
    return m.group(1).strip() if m else None


def _blocks(entry):
    msg = entry.get("message") if isinstance(entry, dict) else None
    content = msg.get("content") if isinstance(msg, dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def writes_report(block):
    """True for a tool call that writes REPORT.md. The test is `benchlib.stream`'s, shared with S07."""
    return stream.writes_report(block)


def find_handback(entries):
    """Return the timestamp of the result of the first tool call that writes REPORT.md, or None."""
    writes = set()
    for entry in entries:
        for block in _blocks(entry):
            if block.get("type") == "tool_use" and writes_report(block):
                writes.add(block.get("id"))
    if not writes:
        return None
    for entry in entries:
        for block in _blocks(entry):
            if block.get("type") == "tool_result" and block.get("tool_use_id") in writes and entry.get("timestamp"):
                return parse_ts(entry["timestamp"])
    return None


def usage_by_message(entries):
    """Return {message id: (timestamp, output_tokens, model)}; the last entry of an id counts (A9)."""
    out = {}
    for entry in entries:
        msg = entry.get("message") if isinstance(entry, dict) else None
        if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
            continue
        ts = parse_ts(entry["timestamp"]) if entry.get("timestamp") else None
        out[msg.get("id")] = (ts, int(msg["usage"].get("output_tokens") or 0), msg.get("model"))
    return out


def output_upto(usage, limit=None):
    """Sum output tokens of the calls whose last entry is at or before `limit` (all when None)."""
    total = 0
    for ts, tokens, _model in usage.values():
        if limit is None or (ts is not None and ts <= limit):
            total += tokens
    return total


def wrong_models(usage, model_id):
    return sorted({m for _ts, _tok, m in usage.values() if m != model_id}, key=str)


def retry_total(objs, handback):
    """Sum retry_delay_ms of the api_retry lines, up to the hand-back when it is known."""
    total = 0
    for obj in objs:
        if not isinstance(obj, dict) or obj.get("subtype") != "api_retry":
            continue
        if handback is not None:
            if not obj.get("timestamp") or parse_ts(obj["timestamp"]) > handback:
                continue
        total += int(obj.get("retry_delay_ms") or 0)
    return total


def observe(ctx):
    """Read the run's files and return what the judge needs. `offset` skips entries of an earlier session part."""
    entries = read_lines(ctx["session"])[ctx["offset"]:]
    objs = read_lines(ctx["stream"])
    handback = find_handback(entries) if ctx["handback"] else None
    times = [parse_ts(e["timestamp"]) for e in entries if isinstance(e, dict) and e.get("timestamp")]
    init = next((o for o in objs if isinstance(o, dict) and o.get("type") == "system"
                 and o.get("subtype") == "init"), None)
    results = [o for o in objs if isinstance(o, dict) and o.get("type") == "result"]
    return {
        "init": init,
        "result": results[-1] if results else None,
        "limit": find_limit(objs, read_text(ctx["stderr"])),
        "retry_ms": retry_total(objs, handback),
        "handback": handback,
        "usage": usage_by_message(entries),
        "first": min(times) if times else None,
        "last": max(times) if times else None,
    }


def judge(obs, cfg, now):
    """Return (kind, detail) for the stop that is due now, or None. Pure: no file or process access.

    Order: auth, session model and effort, limit, API retry wait, wall cap, output cap,
    then the retro allowance after the hand-back.
    """
    init = obs.get("init")
    if init is not None:
        if init.get("apiKeySource") != "none":
            return ("auth_api_key", str(init.get("apiKeySource")))
        model = dotted(init, cfg["model_field"])
        effort = dotted(init, cfg["effort_field"])
        if model != cfg["model_id"] or effort != cfg["effort"]:
            return ("other", f"session reports model {model} and effort {effort}; the cell has "
                             f"{cfg['model_id']} and {cfg['effort']}")
    handback = obs["handback"]
    if obs["limit"] is not None:
        return ("usage_limit" if handback is None else "retro_limit", obs["limit"])
    if obs["retry_ms"] > RETRY_LIMIT_MS:
        return ("api_retry", obs["retry_ms"])
    end = handback or now
    if obs["first"] is not None and (end - obs["first"]).total_seconds() > cfg["wall_cap_s"]:
        return ("over_cap", "wall")
    upto = output_upto(obs["usage"], handback)
    if upto > cfg["output_cap"]:
        return ("over_cap", "output")
    if handback is not None:
        after = output_upto(obs["usage"]) - upto
        if (now - handback).total_seconds() > RETRO_SECONDS or after > RETRO_OUTPUT:
            return ("retro", f"{after} output tokens after the hand-back")
    return None


def void_kind(stop, rc, result, bad_models, session_ok):
    """Return the void kind of a finished run, or None. Stops of over cap and retro are not voids."""
    if stop in VOID_EXIT:
        return stop
    if bad_models or not session_ok:
        return "other"
    if stop is None and (rc != 0 or bool((result or {}).get("is_error"))):
        return "other"
    return None


def wall_seconds(obs):
    end = obs["handback"] or obs["last"]
    if obs["first"] is None or end is None:
        return 0
    return round((end - obs["first"]).total_seconds(), 1)


def void_evidence(kind, final, obs, rc, bad_models, session_ok):
    if kind == "usage_limit":
        return final[1]["evidence"]
    if kind in ("auth_api_key", "other") and final is not None:
        return str(final[1])
    if kind == "api_retry":
        return f"{final[1]} ms of API retry wait before the hand-back"
    if bad_models:
        return "assistant model(s) other than the cell's: " + ", ".join(str(m) for m in bad_models)
    if not session_ok:
        return "no session file"
    if (obs.get("result") or {}).get("is_error"):
        return "result is_error: " + json.dumps(obs["result"], ensure_ascii=False)[:300]
    return f"exit code {rc}"


def tree_files(root, globs):
    """Yield (relative path, full path) of each regular file under root that no glob ignores."""
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if not ignored(Path(dirpath, d).relative_to(root).as_posix(), globs))
        for name in sorted(filenames):
            full = Path(dirpath, name)
            if full.is_symlink():
                continue
            rel = full.relative_to(root).as_posix()
            if not ignored(rel, globs):
                yield rel, full


def tree_manifest(root, globs):
    entries = [{"path": rel, "size": full.stat().st_size, "sha256": record.sha256(full)}
               for rel, full in tree_files(root, globs)]
    return sorted(entries, key=lambda e: e["path"])


def make_tar(root, globs, out_path, arcname):
    with tarfile.open(out_path, "w") as tar:
        for rel, full in tree_files(root, globs):
            tar.add(full, arcname=f"{arcname}/{rel}", recursive=False)


def session_dir(session):
    """The session's folder beside its `.jsonl` file: `tool-results/` and other full outputs."""
    return Path(session).with_suffix("")


def copy_session_dir(session, dest):
    """Clone the session folder to `dest` when it exists. Returns the copied files, sorted."""
    src = session_dir(session)
    if not src.is_dir():
        return []
    record.clone(src, dest)
    return sorted(p for p in Path(dest).rglob("*") if p.is_file())


def copy_outputs(work, globs, dest):
    """Clone each file of `work` that matches an output glob to `dest/<relative path>`. Returns the copies."""
    work = Path(work)
    found = []
    for pattern in globs or []:
        for path in sorted(work.glob(pattern)):
            if path.is_file() and not path.is_symlink():
                rel = path.relative_to(work)
                target = Path(dest) / rel
                if not target.exists():
                    record.clone(path, target)
                    found.append(target)
    return found


def _text_or_none(path):
    """The text of a file for a diff, or None when it is binary or over DIFF_TEXT_LIMIT."""
    if path.stat().st_size > DIFF_TEXT_LIMIT:
        return None
    data = path.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def template_diff(template, work, globs):
    """Return (patch text, stat rows) of `work` against `template`, outside the tree_ignore globs.

    A stat row: path, status (added, removed, changed), added and removed line
    counts (None for a binary or large file), and both SHA-256 values.
    """
    a = dict(tree_files(template, globs)) if Path(template).is_dir() else {}
    b = dict(tree_files(work, globs))
    patch, stats = [], []
    for rel in sorted(set(a) | set(b)):
        ha = record.sha256(a[rel]) if rel in a else None
        hb = record.sha256(b[rel]) if rel in b else None
        if ha == hb:
            continue
        status = "added" if ha is None else "removed" if hb is None else "changed"
        ta = _text_or_none(a[rel]) if rel in a else ""
        tb = _text_or_none(b[rel]) if rel in b else ""
        row = {"path": rel, "status": status, "sha256_before": ha, "sha256_after": hb,
               "added": None, "removed": None}
        if ta is None or tb is None:
            patch.append(f"Binary or large file {rel} {status}: {ha} -> {hb}\n")
        else:
            lines = list(difflib.unified_diff(ta.splitlines(keepends=True), tb.splitlines(keepends=True),
                                              f"a/{rel}", f"b/{rel}"))
            patch.extend(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                         for line in lines)
            row["added"] = sum(1 for x in lines if x.startswith("+") and not x.startswith("+++"))
            row["removed"] = sum(1 for x in lines if x.startswith("-") and not x.startswith("---"))
        stats.append(row)
    return "".join(patch), stats


def write_gz_json(path, obj):
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(obj, fh, sort_keys=True)


def copy_to_repo(run_dir, run_id):
    """Copy the run's small files to `docs/bench/runs/<run id>/` (harness 1, rubric A21).

    Returns the folder, or a dict with the error when the repo is not writable
    (the account mode); the run record is not changed by a failed copy.
    """
    dest = record.repo_runs() / run_id
    try:
        if dest.exists():
            record.keep_aside(dest)
        dest.mkdir(parents=True)
        for name in REPO_FILES:
            src = Path(run_dir) / name
            if src.is_file():
                shutil.copyfile(src, dest / name)
        for name in REPO_DIRS:
            src = Path(run_dir) / name
            if src.is_dir():
                shutil.copytree(src, dest / name)
    except OSError as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "dest": str(dest)}
    return str(dest)


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def copy_if(src, dst):
    if Path(src).exists():
        shutil.copyfile(src, dst)


def append_csv(path, header, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if new:
            writer.writerow(header)
        writer.writerow(row)


def record_void(bench, run_id, kind, evidence, reset, wall, out_tokens, label=None):
    """Write the void to log/void.csv and its rerun line to log/reruns.csv (rubric A23, 7.3)."""
    now = stamp()
    who = label or run_id
    append_csv(bench / "log" / "void.csv", VOID_HEADER,
               [now, who, kind, evidence, "" if reset is None else reset, wall, out_tokens])
    append_csv(bench / "log" / "reruns.csv", RERUN_HEADER, [now, who, 1, kind])


def frozen_dir(bench, mode):
    return Path(bench) / "frozen" if mode == "account" else DOCS


def session_file(config_dir, work, sid):
    mangled = re.sub(r"[^A-Za-z0-9]", "-", str(work))
    return Path(config_dir) / "projects" / mangled / f"{sid}.jsonl"


def claude_argv(head, model, effort, settings, session_args):
    """The command of harness 3.1 under caffeinate. `head` holds -p and the prompt or the resume."""
    return [*CAFFEINATE, "claude", *head, "--model", model, "--effort", effort,
            "--output-format", "stream-json", "--verbose", *session_args,
            "--setting-sources", "project", "--strict-mcp-config", "--settings", str(settings),
            "--tools", ",".join(TOOLS), "--allowedTools", *TOOLS,
            "--disallowedTools", *DISALLOWED, "--permission-mode", "acceptEdits",
            "--permission-prompts", "none"]


def start(argv, cwd, env, out_path, err_path):
    with open(out_path, "wb") as out, open(err_path, "wb") as err:
        return subprocess.Popen(argv, cwd=cwd, env=env, stdout=out, stderr=err, start_new_session=True)


def _signal_group(proc, sig):
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        pass


def stop_process(proc):
    """SIGINT to the run's process group, then SIGKILL after KILL_WAIT_S seconds (harness 3.7)."""
    if proc.poll() is not None:
        return
    _signal_group(proc, signal.SIGINT)
    deadline = time.monotonic() + KILL_WAIT_S
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.1)
    if proc.poll() is None:
        _signal_group(proc, signal.SIGKILL)
        proc.wait()


def supervise(proc, ctx):
    """Watch a live run until it exits or the judge stops it. Return (verdict, obs, rc, stopped).

    Each poll appends `[seconds since start, load1, foreign cores]` to `ctx["trace"]` when the
    key is set. Foreign CPU (rubric A37) is recorded only: an agent run is not redone for it.
    """
    t0 = time.monotonic()
    meter = machine.ForeignCPU(roots=(proc.pid,)) if ctx.get("trace") is not None else None
    while True:
        if meter is not None:
            cores = meter.sample()
            ctx["trace"].append([round(time.monotonic() - t0, 1), round(os.getloadavg()[0], 3),
                                 None if cores is None else round(cores, 3)])
        rc = proc.poll()
        obs = observe(ctx)
        verdict = judge(obs, ctx["cfg"], now_utc())
        if verdict is not None:
            stop_process(proc)
            return verdict, observe(ctx), proc.returncode, True
        if rc is not None:
            return None, obs, rc, False
        time.sleep(POLL_S)


def cli_version(env):
    try:
        out = subprocess.run(["claude", "--version"], env=env, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, check=False)
    except FileNotFoundError as exc:
        raise Stop(EXIT_INTERNAL, "claude is not on the launch PATH") from exc
    return out.stdout.strip()


def load_rows(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["rows"] if isinstance(data, dict) else data


def order_row(path, run_id):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data["runs"] if isinstance(data, dict) else data
    for row in rows:
        if row.get("run_id") == run_id:
            return row
    return None


def lock_folders(bench, targets):
    for target in targets:
        done = subprocess.run([sys.executable, str(Path(bench) / "scripts" / "prepare.py"),
                               "lock-tree", str(target)], capture_output=True, text=True, check=False)
        if done.returncode:
            raise Stop(EXIT_INTERNAL, f"lock-tree failed on {target}: {done.stderr.strip()}")


def snapshot(roots):
    """Return {path: [size, mtime]} of every file under the roots (account mode, harness 3.10)."""
    out = {}
    for root in roots:
        for dirpath, _dirnames, filenames in os.walk(root):
            for name in filenames:
                path = os.path.join(dirpath, name)
                try:
                    st = os.lstat(path)
                except OSError:
                    continue
                out[path] = [st.st_size, int(st.st_mtime)]
    return out


def changed_paths(before, after):
    changed = [p for p in after if before.get(p) != after[p]]
    return sorted(changed + [p for p in before if p not in after])


def run_followup(bench, run_dir, work, sid, session, settings, brief, launch_env, cfg, ignore):
    """Harness 4 step 11: the F1 resume of an N1 run. Returns its void kind and its last state."""
    time.sleep(F1_WAIT_S)
    card = spec.load(brief, "note-F1")
    if card.get("id") != "F1":
        raise Stop(EXIT_INTERNAL, "note-F1 does not hold card F1")
    text = card["wording"]
    (run_dir / "f1.txt").write_text(text, encoding="utf-8")
    offset = len(read_lines(session))
    cfg_f1 = {**cfg, "wall_cap_s": int(card["caps"][0]) * 60, "output_cap": int(card["caps"][1])}
    argv = ["/usr/bin/time", "-l", "-o", str(run_dir / "time-f1.txt"),
            *claude_argv(["-p", "--resume", sid, text], cfg["model_id"], cfg["effort"], settings, [])]
    stream_path = run_dir / "stream-f1.jsonl"
    err_path = run_dir / "stderr-f1.log"
    start_f1 = stamp()
    proc = start(argv, work.resolve(), launch_env, stream_path, err_path)
    ctx = {"session": session, "stream": stream_path, "stderr": err_path, "offset": offset,
           "cfg": cfg_f1, "handback": False, "trace": []}
    try:
        verdict, obs, rc, stopped = supervise(proc, ctx)
    finally:
        stop_process(proc)
    end = now_utc()
    final = verdict if stopped else judge(obs, cfg_f1, end)
    kind = final[0] if final else None
    session_ok = session.exists()
    void = void_kind(kind, rc, obs["result"], wrong_models(obs["usage"], cfg["model_id"]), session_ok)
    copy_if(session, run_dir / "session-after-f1.jsonl")
    copy_session_dir(session, run_dir / "session-files-after-f1")
    write_json(run_dir / "tree-manifest-after-f1.json", tree_manifest(work, ignore))
    make_tar(work, ignore, run_dir / "tree-f1.tar", "work")
    reply = (obs["result"] or {}).get("result")
    (run_dir / "f1-reply.txt").write_text(str(reply or ""), encoding="utf-8")
    init = obs.get("init") or next((o for o in read_lines(stream_path) if isinstance(o, dict)
                                    and o.get("type") == "system" and o.get("subtype") == "init"), None)
    return {"void": void, "final": final, "obs": obs, "rc": rc, "session_ok": session_ok,
            "start": start_f1, "end": stamp(end), "bad": wrong_models(obs["usage"], cfg["model_id"]),
            "trace": ctx["trace"], "init": init}


def _run_locked(bench, run_id, ids, row, arm, smoke, mode, run_dir, gate, gate_check=gate_current):
    block = row["block"]
    btype = BLOCK_TYPES.get(block)
    if btype is None:
        raise Stop(EXIT_BAD_INPUT, f"block {block} has no agent prompt")
    frozen = frozen_dir(bench, mode)
    card = spec.load(frozen / "brief.md", f"note-{row['cell']}")
    if str(card.get("block")) != block:
        raise Stop(EXIT_BAD_INPUT, f"card note-{row['cell']} is block {card.get('block')}, the row is {block}")
    model = model_id_of(card["model"])
    effort = card["effort"]
    cfg = {"model_id": model, "effort": effort, "model_field": smoke["model_field"],
           "effort_field": smoke["effort_field"], "wall_cap_s": int(card["caps"][0]) * 60,
           "output_cap": int(card["caps"][1])}
    ignore = arm.get("tree_ignore", [])

    # Step 2: clone, home/ and tmp/, settings (prepare.py clone), then the env check.
    done = subprocess.run([sys.executable, str(bench / "scripts" / "prepare.py"), "clone", run_id],
                          check=False)
    if done.returncode:
        raise Stop(EXIT_INTERNAL, f"prepare.py clone exited {done.returncode}")
    work = run_dir / "work"
    if not work.is_dir():
        raise Stop(EXIT_INTERNAL, "prepare.py clone made no work folder")
    state = "empty" if block == "A" else "ref"
    template = bench / "templates" / arm["arm"] / state
    env = sandbox.env(arm, run_dir)
    fails = sandbox.env_check(env, arm, run_dir)
    if fails:
        raise Stop(EXIT_BAD_INPUT, "env check: " + "; ".join(fails))
    names = bad_env_names(arm)
    if names:
        raise Stop(EXIT_BAD_INPUT, "arm env holds " + ", ".join(names))
    # The claude process keeps the owner's real HOME (Keychain login); the settings hook gives the
    # session's Bash commands the run's HOME and TMPDIR (harness 3.1, 3.3).
    launch_env = {**sandbox.cli_env(env), "CLAUDE_CONFIG_DIR": str(bench / "claude-home"), "DISABLE_AUTOUPDATER": "1"}
    fails = sandbox.cli_env_check(launch_env, run_dir)
    try:
        fails += sandbox.hooks_check(json.loads((run_dir / "settings.json").read_text(encoding="utf-8")), run_dir)
    except (OSError, ValueError) as exc:
        fails.append(f"settings.json: {exc}")
    if fails:
        raise Stop(EXIT_BAD_INPUT, "launch check: " + "; ".join(fails))

    # Step 3: the prompt.
    body = agent_body(read_text(frozen / "agents" / f"{btype}-{arm['arm']}.md"))
    prompt = fill(body, card, sandbox.run_rule(mode))
    (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8")

    # Step 4: the tree before the run.
    write_json(run_dir / "tree-manifest-before.json", tree_manifest(work, ignore))

    # Step 5: the GPU gate row, the machine gate, the machine state.
    rows = load_rows(bench / "log" / "gate-gpu.json")
    if not gate_ok(rows, arm["arm"]):
        raise Stop(EXIT_BAD_INPUT, f"the newest GPU gate row of {arm['arm']} is not a pass")
    current, why = gate_check(bench, arm["arm"])
    if not current:
        raise Stop(EXIT_BAD_INPUT, f"the GPU gate of {arm['arm']} is not current (gate_gpu.py status): {why}")
    if mode in sandbox.UNSANDBOXED:
        lock_folders(bench, [bench / name for name in ACCOUNT_LOCKS])
    try:
        machine_state = gate()
    except machine.DiskLow as exc:
        raise Stop(EXIT_BAD_INPUT, f"disk gate: {exc}") from exc
    env_log = machine.ensure_env_log(ids["round"])
    cli = cli_version(launch_env)
    write_json(run_dir / "machine-start.json", {**machine_state, "cli_version": cli})
    before = snapshot([Path.home(), tempfile.gettempdir()]) if mode == "account" else None
    if before is not None:
        write_gz_json(run_dir / "account-snapshot-before.json.gz", before)

    # Step 6: the run record.
    frozen_hashes = {}
    for name in FROZEN_FILES:
        path = frozen / name
        if not path.exists():
            raise Stop(EXIT_INTERNAL, f"frozen file missing: {path}")
        frozen_hashes[name] = record.sha256(path)
    if not rubric_ok(frozen):
        raise Stop(EXIT_INTERNAL, "rubric.md does not match docs/bench/rubric.sha256")
    scripts = sorted(list((bench / "scripts").glob("*.py")) + list((bench / "scripts" / "benchlib").glob("*.py"))
                     + [p for p in (bench / "scripts" / "uv.lock", bench / "scripts" / "pyproject.toml") if p.is_file()])
    run = {
        "run_id": run_id, "rerun_of": ids["rerun_of"], "arm": arm["arm"], "block": block, "cell": row["cell"],
        "replicate": int(row["replicate"]), "position": row["position"],
        "model": model, "effort": effort, "cli_version": cli,
        "tool": {"version": arm.get("version"), "commit": arm.get("commit"),
                 "lockfile_sha256": arm.get("lockfile_sha256"), "runtimes": arm.get("runtimes", {})},
        "template": {"state": state, "path": str(template),
                     "manifest_sha256": record.sha256(bench / "templates" / arm["arm"] / f"{state}.manifest.json")},
        "env": {"check": "pass", "names": sorted(launch_env), "sha256": sha_text(json.dumps(sorted(launch_env.items())))},
        "run_mode": mode, "run_mode_sha256": record.sha256(bench / "log" / "run-mode.json"),
        "hashes": {"prompt.txt": record.sha256(run_dir / "prompt.txt"),
                   "wrapper": sha_text(wrapper_text(body)),
                   "agent_file": record.sha256(frozen / "agents" / f"{btype}-{arm['arm']}.md"),
                   "assets_manifest": record.sha256(bench / "assets" / "MANIFEST.sha256"),
                   **frozen_hashes,
                   "scripts": {p.relative_to(bench).as_posix(): record.sha256(p) for p in scripts}},
        "env_log": {"path": str(env_log), "sha256": record.sha256(env_log)},
        "start": None, "end": None,
    }
    record.save(run_dir, run)

    # Step 7: the CLI pin, then the launch.
    if not pin_ok(cli, smoke["cli_pin"]):
        raise Stop(EXIT_INTERNAL, f"claude reports {cli!r}, the pin is {smoke['cli_pin']}")
    sid = str(uuid.uuid4())
    session = session_file(bench / "claude-home", work.resolve(), sid)
    settings = run_dir / "settings.json"
    argv = ["/usr/bin/time", "-l", "-o", str(run_dir / "time.txt"),
            *claude_argv(["-p", prompt], model, effort, settings, ["--session-id", sid])]
    run["start"] = stamp()
    proc = start(argv, work.resolve(), launch_env, run_dir / "stream.jsonl", run_dir / "stderr.log")
    ctx = {"session": session, "stream": run_dir / "stream.jsonl", "stderr": run_dir / "stderr.log",
           "offset": 0, "cfg": cfg, "handback": True, "trace": []}
    try:
        verdict, obs, rc, stopped = supervise(proc, ctx)
    finally:
        stop_process(proc)
    end = now_utc()
    run["end"] = stamp(end)
    final = verdict if stopped else judge(obs, cfg, end)
    kind = final[0] if final else None
    if kind == "over_cap":
        run["over_cap"] = final[1]
    if kind == "retro":
        run["retro_stopped"] = True
    if kind == "retro_limit":
        run["retro_missing"] = "usage_limit"
    if obs["init"] is not None:
        run["auth"] = {"apiKeySource": obs["init"].get("apiKeySource"),
                       "permissionMode": obs["init"].get("permissionMode"),
                       "claude_code_version": obs["init"].get("claude_code_version"),
                       "credential_expires_at": (obs["result"] or {}).get("credential_expires_at")}
        run["session"] = {"model": dotted(obs["init"], smoke["model_field"]),
                          "effort": dotted(obs["init"], smoke["effort_field"])}
    bad = wrong_models(obs["usage"], model)
    session_ok = session.exists()
    void = void_kind(kind, rc, obs["result"], bad, session_ok)

    # Step 10: the copies, the tree after the run, the machine at the end.
    outside_void = False
    run["resources"] = time_record(run_dir / "time.txt")
    run["trace"] = ctx["trace"]
    copy_if(session, run_dir / "session.jsonl")
    session_files = copy_session_dir(session, run_dir / "session-files")
    write_json(run_dir / "tree-manifest-after.json", tree_manifest(work, ignore))
    make_tar(work, ignore, run_dir / "tree.tar", "work")
    patch, diff_stats = template_diff(template, work, ignore)
    (run_dir / "diff.patch").write_text(patch, encoding="utf-8")
    write_json(run_dir / "diff-stat.json", diff_stats)
    outputs = copy_outputs(work, arm.get("output_globs"), run_dir / "outputs")
    copy_if(work / "REPORT.md", run_dir / "REPORT.md")
    copy_if(work / "RETRO.md", run_dir / "RETRO.md")
    write_json(run_dir / "machine-end.json", machine.state())
    if mode == "account":
        after = snapshot([Path.home(), tempfile.gettempdir()])
        write_gz_json(run_dir / "account-snapshot-after.json.gz", after)
        outside = changed_paths(before, after)
        exempt = account_exempt(rows, arm["arm"])
        counted = [p for p in outside if p not in exempt]
        write_json(run_dir / "outside-changes.json",
                   {"changed": outside, "exempt_by_gate_row": sorted(set(outside) & exempt), "counted": counted})
        lock_folders(bench, [run_dir / "work", run_dir / "home", run_dir / "tmp"])
        run["outside_changes"] = {"count": len(outside), "counted": len(counted), "file": "outside-changes.json"}
        if counted and void is None:
            void = "other"
            outside_void = True
    elif mode == "open":
        # A38: the owner's home is not snapshotted (too large); the locks of step 7 still hold.
        lock_folders(bench, [run_dir / "work", run_dir / "home", run_dir / "tmp"])
        run["outside_changes"] = {"count": None, "counted": None,
                                  "file": None, "note": "open mode: writes outside $BENCH are not checked (A38)"}
    evidence = void_evidence(void, final, obs, rc, bad, session_ok) if void else None
    if outside_void:
        evidence = f"{run['outside_changes']['counted']} path(s) outside the run's folders changed (outside-changes.json)"
    reset = final[1].get("reset") if (void == "usage_limit" and final) else None
    wall = wall_seconds(obs)
    out_tokens = output_upto(obs["usage"], obs["handback"])
    items = [(run_dir / "tree.tar", "tree")]
    if (run_dir / "session.jsonl").is_file():
        items.append((run_dir / "session.jsonl", "session"))
    items += [(p, "session-file") for p in session_files] + [(p, "agent-output") for p in outputs]
    exit_code = 0
    if void:
        run["void"] = void
        run["void_evidence"] = evidence
        record_void(bench, run_id, void, evidence, reset, wall, out_tokens)
        exit_code = VOID_EXIT[void]
        if void == "usage_limit":
            print("unknown" if reset is None else reset)

    # Step 11: the F1 of an N1 cell, for a run that is not void.
    if void is None and row["cell"] == "N1":
        f1 = run_followup(bench, run_dir, work, sid, session, settings, frozen / "brief.md", launch_env, cfg, ignore)
        items.append((run_dir / "tree-f1.tar", "tree-f1"))
        if (run_dir / "session-after-f1.jsonl").is_file():
            items.append((run_dir / "session-after-f1.jsonl", "session-f1"))
        f1_dir = run_dir / "session-files-after-f1"
        items += [(p, "session-file") for p in sorted(f1_dir.rglob("*")) if p.is_file()] if f1_dir.is_dir() else []
        items += [(p, "agent-output") for p in copy_outputs(work, arm.get("output_globs"), run_dir / "outputs-f1")]
        run["f1"] = {"start": f1["start"], "end": f1["end"], "rc": f1["rc"], "trace": f1["trace"],
                     "resources": time_record(run_dir / "time-f1.txt")}
        if f1["init"] is not None:
            run["f1"]["auth"] = {"apiKeySource": f1["init"].get("apiKeySource"),
                                 "permissionMode": f1["init"].get("permissionMode"),
                                 "claude_code_version": f1["init"].get("claude_code_version")}
            run["f1"]["session"] = {"model": dotted(f1["init"], smoke["model_field"]),
                                    "effort": dotted(f1["init"], smoke["effort_field"])}
        if f1["void"]:
            f1_evidence = void_evidence(f1["void"], f1["final"], f1["obs"], f1["rc"], f1["bad"], f1["session_ok"])
            f1_reset = f1["final"][1].get("reset") if (f1["void"] == "usage_limit" and f1["final"]) else None
            run["f1_void"] = f1["void"]
            record_void(bench, run_id, f1["void"], f1_evidence, f1_reset,
                        wall_seconds(f1["obs"]), output_upto(f1["obs"]["usage"]), label=f"{run_id} f1")
            exit_code = VOID_EXIT[f1["void"]]
            if f1["void"] == "usage_limit":
                print("unknown" if f1_reset is None else f1_reset)
    record.add_artifacts(run_dir, items, "S05")
    record.save(run_dir, run)
    run["repo_copy"] = copy_to_repo(run_dir, run_id)
    record.save(run_dir, run)
    if isinstance(run["repo_copy"], str):
        shutil.copyfile(run_dir / "run.json", Path(run["repo_copy"]) / "run.json")
    else:
        log(f"run_agent: repo copy failed: {run['repo_copy']['error']}")
    return exit_code


def run_one(run_id, order_path, arm_path, gate=machine.gate, gate_check=gate_current):
    """Run harness section 4 for one run id. Returns the exit code."""
    bench = Path(benchlib.BENCH)
    try:
        ids = parse_run_id(run_id)
        if ids is None:
            raise Stop(EXIT_BAD_INPUT, "run id must read <round>-<block>-<cell>-<arm>-r<replicate>[.<2-9>]")
        row = order_row(order_path, ids["base"])
        if row is None:
            raise Stop(EXIT_BAD_INPUT, f"{run_id} is not in {order_path}")
        arm = json.loads(Path(arm_path).read_text(encoding="utf-8"))
        same = (row.get("arm") == arm.get("arm") == ids["arm"]
                and str(row.get("replicate")) == ids["rep"]
                and row.get("block") == ids["block"] and row.get("cell") == ids["cell"])
        if not same:
            raise Stop(EXIT_BAD_INPUT, "the order row, the run id and the arm JSON disagree")
        mode = sandbox.mode()
        smoke = json.loads((bench / "log" / "smoke.json").read_text(encoding="utf-8"))
        for key in ("cli_pin", "model_field", "effort_field"):
            if key not in smoke:
                raise Stop(EXIT_BAD_INPUT, f"log/smoke.json has no {key}")
        run_dir = bench / "runs" / run_id
        if run_dir.exists():
            raise Stop(EXIT_BAD_INPUT, f"{run_dir} exists; a run is never retried")
        (bench / "runs").mkdir(parents=True, exist_ok=True)
        with lock.held(bench / "log" / "busy.lock"):
            return _run_locked(bench, run_id, ids, row, arm, smoke, mode, run_dir, gate, gate_check)
    except Stop as stop:
        log(f"run_agent: {stop}")
        return stop.code
    except (OSError, ValueError, KeyError) as exc:
        log(f"run_agent: input or internal error: {exc!r}")
        log(traceback.format_exc())
        return EXIT_INTERNAL


# ---------------------------------------------------------------- self-test

def mkobs(**kw):
    base = {"init": None, "result": None, "limit": None, "retry_ms": 0, "handback": None,
            "usage": {}, "first": None, "last": None}
    base.update(kw)
    return base


SELF_CFG = {"model_id": "claude-sonnet-5-5", "effort": "low", "model_field": "model",
            "effort_field": "effort", "wall_cap_s": 600, "output_cap": 50000}
SELF_NOW = dt.datetime(2026, 11, 23, 12, 0, tzinfo=dt.timezone.utc)
INIT_OK = {"type": "system", "subtype": "init", "apiKeySource": "none",
           "model": "claude-sonnet-5-5", "effort": "low"}
BODY_TOOL_A = "=====PROMPT BEGIN=====\nStart {{TASK}}\n## Your tool\n\nTool A text\n## Rules\nSame rules.\n=====PROMPT END====="
BODY_TOOL_B = "=====PROMPT BEGIN=====\nStart {{TASK}}\n## Your tool\n\nTool B text\n## Rules\nSame rules.\n=====PROMPT END====="
BODY_PLAIN = "=====PROMPT BEGIN=====\nStart {{TASK}}\n## Your tool\n\nTool A text\n## Rules\nOther rules.\n=====PROMPT END====="
BODY_FILL = "=====PROMPT BEGIN=====\nTask: {{TASK}} caps {{WALL_CAP_MIN}} {{OUTPUT_CAP}} rule {{RUN_RULE}}\n=====PROMPT END====="
LIMIT_ALLOWED = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning"}}
LIMIT_REJECTED = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1800000000}}
T0 = dt.datetime(2026, 11, 23, 11, 0, tzinfo=dt.timezone.utc)


def _ts(dt_value):
    return dt_value.isoformat()


def _safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


def _world(root, scenarios_rows):
    bench = root / "bench"
    docs = root / "docs"
    for d in ["runs", "log", "claude-home", "order", "assets", "templates/fake/empty",
              "templates/fake/ref", "scripts", "fakebin"]:
        (bench / d).mkdir(parents=True, exist_ok=True)
    (docs / "agents").mkdir(parents=True, exist_ok=True)
    write_json(bench / "bench-path.json", {"PATH": f"{bench / 'fakebin'}:/usr/bin:/bin:/bin",
                                           "srt": ["srt", "{SETTINGS}"], "repo_runs": str(root / "repo-runs")})
    write_json(bench / "log" / "run-mode.json", {"mode": "sandbox"})
    write_json(bench / "log" / "smoke.json", {"cli_pin": "2.1.330", "model_field": "model",
                                              "effort_field": "effort"})
    write_json(bench / "log" / "gate-gpu.json", [{"arm": "fake", "time": "2026-11-01T00:00:00Z", "pass": True}])
    (bench / "assets" / "MANIFEST.sha256").write_text("", encoding="utf-8")
    for kind in ("empty", "ref"):
        (bench / "templates" / "fake" / kind / "FILM.md").write_text("film\n", encoding="utf-8")
        write_json(bench / "templates" / "fake" / f"{kind}.manifest.json", {"entries": []})
    (bench / "scripts" / "prepare.py").write_text(
        "import json, shutil, sys\n"
        "from pathlib import Path\n"
        "BENCH = Path(__file__).resolve().parents[1]\n"
        "if sys.argv[1] != 'clone':\n    sys.exit(2)\n"
        "run_id = sys.argv[2]\n"
        "arm, block = run_id.split('-')[3], run_id.split('-')[1]\n"
        "state = 'empty' if block == 'A' else 'ref'\n"
        "run = BENCH / 'runs' / run_id\n"
        "run.mkdir(parents=True, exist_ok=True)\n"
        "shutil.copytree(BENCH / 'templates' / arm / state, run / 'work')\n"
        "for name in ('home', 'tmp'):\n    (run / name).mkdir(exist_ok=True)\n"
        f"sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n"
        "from benchlib import sandbox\n"
        "(run / 'settings.json').write_text(json.dumps({'hooks': sandbox.session_hooks(run, seatbelt=True)}) + '\\n', encoding='utf-8')\n"
        "(run / 'seatbelt.sb').write_text('(version 1)\\n(allow default)\\n', encoding='utf-8')\n",
        encoding="utf-8")
    arm = {"arm": "fake", "version": "0.1", "commit": "abc", "lockfile_sha256": "00",
           "runtimes": {"node": "22"}, "env": {"DO_NOT_TRACK": "1", "FAKE_CACHE": "{RUN}/home/cache"},
           "required_env": {"DO_NOT_TRACK": "1"}, "forbidden_env": ["ANTHROPIC_API_KEY"],
           "tree_ignore": ["node_modules", "out"], "output_globs": ["out/*.mp4"]}
    write_json(root / "fake.json", arm)
    write_json(root / "order.json", {"seed": 1, "runs": scenarios_rows})
    (docs / "brief.md").write_text(
        "## Small notes\n\n```json note-N1\n"
        + json.dumps({"id": "N1", "block": "C", "model": "sonnet", "effort": "low",
                      "caps": [10, 50000], "wording": "Change the title."})
        + "\n```\n\n```json note-F1\n"
        + json.dumps({"id": "F1", "block": "F", "model": "sonnet", "effort": "low",
                      "caps": [5, 20000], "wording": "Resume and reply with one line."})
        + "\n```\n", encoding="utf-8")
    (docs / "agents" / "note-fake.md").write_text(
        "Preamble outside the markers.\n"
        + "=====PROMPT BEGIN=====\nTask: {{TASK}}. Read nothing outside this directory. "
          "Caps {{WALL_CAP_MIN}} min {{OUTPUT_CAP}} tokens. {{RUN_RULE}}\n=====PROMPT END=====\n",
        encoding="utf-8")
    (docs / "film.md").write_text("film\n", encoding="utf-8")
    (docs / "notes.md").write_text("notes\n", encoding="utf-8")
    (docs / "arms.md").write_text("arms\n", encoding="utf-8")
    (docs / "rubric.md").write_text("rubric\n", encoding="utf-8")
    (docs / "rubric.sha256").write_text(record_sha(docs / "rubric.md") + "  rubric.md\n", encoding="utf-8")
    return bench, docs, root / "fake.json", root / "order.json"


def record_sha(path):
    return record.sha256(path)


FAKE_CLAUDE = """#!__PY__
import datetime, json, os, pathlib, re, sys, time
MODE = "__MODE__"
args = sys.argv[1:]
if "--version" in args:
    print("2.1.330 (Claude Code)")
    sys.exit(0)
resume = "--resume" in args
sid = args[args.index("--resume") + 1] if resume else args[args.index("--session-id") + 1]
home = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"])
sess = home / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()) / (sid + ".jsonl")
sess.parent.mkdir(parents=True, exist_ok=True)
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def emit(obj, session=True):
    line = json.dumps(obj)
    print(line, flush=True)
    if session:
        with sess.open("a") as fh:
            fh.write(line + "\\n")
def usage(n):
    return {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": n}
if not resume:
    emit({"type": "system", "subtype": "init",
          "apiKeySource": "ANTHROPIC_API_KEY" if MODE == "auth" else "none",
          "model": "claude-sonnet-5-5", "effort": "high" if MODE == "badeffort" else "low",
          "permissionMode": "acceptEdits", "claude_code_version": "2.1.330"}, session=False)
    if MODE == "auth":
        time.sleep(30)
    if MODE == "limit":
        emit({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1800000000}}, session=False)
        emit({"type": "assistant", "timestamp": now(), "message": {"id": "m0", "model": "claude-sonnet-5-5", "usage": usage(3), "content": [{"type": "text", "text": "You've hit your session limit \\u00b7 resets 3:45pm"}]}})
        sys.exit(1)
    emit({"type": "assistant", "timestamp": now(), "message": {"id": "m1", "model": "claude-sonnet-5-5", "usage": usage(10), "content": [{"type": "thinking", "thinking": "private"}, {"type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": "REPORT.md"}}]}})
    pathlib.Path("REPORT.md").write_text("report\\n", encoding="utf-8")
    pathlib.Path("out").mkdir(exist_ok=True)
    pathlib.Path("out/preview.mp4").write_bytes(b"fake mp4")
    (sess.with_suffix("") / "tool-results").mkdir(parents=True, exist_ok=True)
    (sess.with_suffix("") / "tool-results" / "t1.txt").write_text("full tool output", encoding="utf-8")
    emit({"type": "user", "timestamp": now(), "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}})
    emit({"type": "assistant", "timestamp": now(), "message": {"id": "m2", "model": "claude-sonnet-5-5", "usage": usage(5), "content": [{"type": "text", "text": "done"}]}})
    emit({"type": "result", "is_error": False, "result": "done", "permission_denials": [], "credential_expires_at": "2026-12-01T00:00:00Z"}, session=False)
else:
    emit({"type": "system", "subtype": "init", "apiKeySource": "none", "model": "claude-sonnet-5-5",
          "effort": "low", "permissionMode": "acceptEdits", "claude_code_version": "2.1.330"}, session=False)
    emit({"type": "assistant", "timestamp": now(), "message": {"id": "m3", "model": "claude-sonnet-5-5", "usage": usage(4), "content": [{"type": "text", "text": "out.mp4"}]}})
    emit({"type": "result", "is_error": False, "result": "preview: out.mp4"}, session=False)
"""


def _write_fake(bench, mode):
    path = bench / "fakebin" / "claude"
    path.write_text(FAKE_CLAUDE.replace("__PY__", sys.executable).replace("__MODE__", mode), encoding="utf-8")
    os.chmod(path, 0o755)


def self_test():
    global DOCS, POLL_S, KILL_WAIT_S, F1_WAIT_S
    import contextlib
    import io

    testdata = Path(__file__).resolve().parent / "testdata" / "S05"
    testdata.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="run-", dir=testdata))
    saved = (benchlib.BENCH, DOCS, POLL_S, KILL_WAIT_S, F1_WAIT_S)
    results = []

    def rule(name, good, pass_input, fail_input, note=""):
        p = _safe(lambda: good(pass_input))
        f = _safe(lambda: good(fail_input))
        ok = p and not f
        results.append(ok)
        print(f"{name}: {'ok' if ok else 'FAILED'} (passing case {'accepted' if p else 'rejected'}, "
              f"failing case {'rejected' if not f else 'accepted'}) {note}".rstrip(), flush=True)

    try:
        # Pure rules.
        rule("run_id", lambda s: parse_run_id(s) is not None, "R1-C-N1-fake-r2", "R1-C-N1-fake")
        rule("rerun_id", lambda s: parse_run_id(s) is not None and parse_run_id(s)["base"] == "R1-C-N1-fake-r2"
             and parse_run_id("R1-C-N1-fake-r2.3")["rerun_of"] == "R1-C-N1-fake-r2.2"
             and parse_run_id(s)["rerun_of"] == "R1-C-N1-fake-r2",
             "R1-C-N1-fake-r2.2", "R1-C-N1-fake-r2.1")
        tdir = root / "diff"
        (tdir / "a").mkdir(parents=True)
        (tdir / "a" / "x.txt").write_text("one\ntwo\n")
        shutil.copytree(tdir / "a", tdir / "b")
        (tdir / "b" / "x.txt").write_text("one\nthree\n")
        (tdir / "b" / "node_modules").mkdir()
        (tdir / "b" / "node_modules" / "y.js").write_text("ignored\n")
        rule("template_diff", lambda pair: template_diff(pair[0], pair[1], ["node_modules"])[1]
             == [{"path": "x.txt", "status": "changed", "added": 1, "removed": 1,
                  "sha256_before": record.sha256(tdir / "a" / "x.txt"),
                  "sha256_after": record.sha256(tdir / "b" / "x.txt")}],
             (tdir / "a", tdir / "b"), (tdir / "a", tdir / "a"))
        rule("prompt_fill",
             lambda body: fill(agent_body(body), {"wording": "W", "caps": [10, 50000]}, "RULE")
             == "Task: W caps 10 50000 rule RULE",
             BODY_FILL, "no markers in this text")
        rule("wrapper_same_across_arms",
             lambda pair: wrapper_text(pair[0]) == wrapper_text(pair[1]),
             (BODY_TOOL_A, BODY_TOOL_B), (BODY_TOOL_A, BODY_PLAIN))
        frozen_bad = root / "frozen-bad"
        frozen_bad.mkdir()
        for name in ("rubric.md", "rubric.sha256"):
            shutil.copyfile(DOCS / name, frozen_bad / name)
        (frozen_bad / "rubric.md").write_text("altered\n", encoding="utf-8")
        rule("rubric_hash", lambda d: rubric_ok(d), DOCS, frozen_bad)
        rule("cli_pin", lambda v: pin_ok(v, "2.1.330"), "2.1.330 (Claude Code)", "2.1.331 (Claude Code)")
        rule("gate_newest_row", lambda rows: gate_ok(rows, "fake"),
             [{"arm": "fake", "time": "2026-11-01T00:00:00Z", "pass": True}],
             [{"arm": "fake", "time": "2026-11-01T00:00:00Z", "pass": True}, {"arm": "fake", "time": "2026-11-20T00:00:00Z", "pass": False}])
        rule("env_names", lambda arm: not bad_env_names(arm),
             {"env": {"DO_NOT_TRACK": "1", "CLAUDE_CONFIG_DIR": "x"}},
             {"env": {"ANTHROPIC_API_KEY": "x"}})
        auth_cfg = SELF_CFG
        rule("auth_none", lambda o: judge(o, auth_cfg, SELF_NOW) is None,
             mkobs(init=INIT_OK), mkobs(init={**INIT_OK, "apiKeySource": "ANTHROPIC_API_KEY"}))
        rule("session_model_effort", lambda o: judge(o, auth_cfg, SELF_NOW) is None,
             mkobs(init=INIT_OK), mkobs(init={**INIT_OK, "effort": "high"}))
        rule("limit_signal", lambda objs: find_limit(objs, "") is None,
             [LIMIT_ALLOWED], [LIMIT_REJECTED])
        rule("limit_text", lambda objs: find_limit(objs, "") is None,
             [{"type": "assistant", "message": {"content": [{"type": "text", "text": "fine"}]}}],
             [{"type": "assistant", "message": {"content": [{"type": "text", "text": "You've hit your weekly limit · resets 4pm"}]}}])
        rule("retry_30s", lambda ms: judge(mkobs(retry_ms=ms), auth_cfg, SELF_NOW) is None,
             RETRY_LIMIT_MS, RETRY_LIMIT_MS + 1)
        rule("output_dedupe", lambda entries: output_upto(usage_by_message(entries)) == 30,
             [{"message": {"id": "m1", "usage": {"output_tokens": 10}}, "timestamp": _ts(T0)},
              {"message": {"id": "m1", "usage": {"output_tokens": 30}}, "timestamp": _ts(T0)}],
             [{"message": {"id": "m1", "usage": {"output_tokens": 10}}, "timestamp": _ts(T0)},
              {"message": {"id": "m2", "usage": {"output_tokens": 30}}, "timestamp": _ts(T0)}])
        rule("output_cap", lambda n: judge(mkobs(usage={"m1": (T0, n, "claude-sonnet-5-5")}), auth_cfg, SELF_NOW) is None,
             50000, 50001)
        rule("wall_cap", lambda m: judge(mkobs(first=SELF_NOW - dt.timedelta(minutes=m)), auth_cfg, SELF_NOW) is None,
             9, 11)
        rule("handback_found", lambda e: find_handback(e) is not None,
             [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Write",
                                                             "input": {"file_path": "/x/work/REPORT.md"}}]}},
              {"type": "user", "timestamp": _ts(T0), "message": {"content": [{"type": "tool_result", "tool_use_id": "t1"}]}}],
             [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Write",
                                                             "input": {"file_path": "/x/work/notes.md"}}]}},
              {"type": "user", "timestamp": _ts(T0), "message": {"content": [{"type": "tool_result", "tool_use_id": "t1"}]}}])
        rule("retro_window",
             lambda s: judge(mkobs(handback=T0, first=T0 - dt.timedelta(minutes=5), usage={}), auth_cfg,
                             T0 + dt.timedelta(seconds=s)) is None,
             179, 181)
        rule("assistant_model", lambda usage: wrong_models(usage, "claude-sonnet-5-5") == [],
             {"a": (T0, 1, "claude-sonnet-5-5")},
             {"a": (T0, 1, "claude-sonnet-5-5"), "b": (T0, 1, "claude-opus-5-5")})
        rule("void_kind", lambda args: void_kind(*args) is None,
             ("over_cap", -2, None, [], True), (None, 1, None, [], True))
        rule("exit_code_map", lambda kind: VOID_EXIT[kind] == 10, "usage_limit", "other")
        rule("tree_ignore", lambda rel: ignored(rel, ["node_modules"]),
             "app/node_modules/x.js", "app/src/x.ts")

        # End to end, with a fake claude that the self-test writes per scenario.
        bench, docs, arm_path, order_path = _world(root, [
            {"run_id": f"R1-C-N1-fake-r{i}", "arm": "fake", "block": "C", "cell": "N1",
             "replicate": i, "position": i} for i in (1, 2, 3, 4)])
        benchlib.BENCH = bench
        DOCS = docs
        POLL_S, KILL_WAIT_S, F1_WAIT_S = 0.2, 2, 0
        scenarios = {"ok": 1, "auth": 2, "limit": 3, "badeffort": 4}
        current = lambda _b, _a: (True, "current")  # noqa: E731
        outcomes = {}
        for mode, rep in scenarios.items():
            _write_fake(bench, mode)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                code = run_one(f"R1-C-N1-fake-r{rep}", order_path, arm_path,
                               gate=lambda: machine.state(), gate_check=current)
            outcomes[mode] = {"code": code, "stdout": buf.getvalue(),
                              "run_dir": bench / "runs" / f"R1-C-N1-fake-r{rep}"}
        rule("e2e_finished_with_f1",
             lambda o: o["code"] == 0 and (o["run_dir"] / "stream-f1.jsonl").exists()
             and (o["run_dir"] / "artifacts.json").exists(),
             outcomes["ok"], outcomes["auth"])
        rule("e2e_auth_void",
             lambda o: o["code"] == 12 and record.load(o["run_dir"]).get("void") == "auth_api_key",
             outcomes["auth"], outcomes["ok"])
        rule("e2e_limit_void_prints_reset",
             lambda o: o["code"] == 10 and o["stdout"].strip() == "1800000000",
             outcomes["limit"], outcomes["ok"])
        rule("e2e_effort_void",
             lambda o: o["code"] == 13 and record.load(o["run_dir"]).get("void") == "other",
             outcomes["badeffort"], outcomes["ok"])
        with contextlib.redirect_stderr(io.StringIO()):
            again = run_one("R1-C-N1-fake-r1", order_path, arm_path, gate=lambda: machine.state(),
                            gate_check=current)
        rule("run_never_retried", lambda c: c == EXIT_BAD_INPUT, again, 0)

        def records(o):
            d = o["run_dir"]
            files = json.loads((d / "artifacts.json").read_text())["files"]
            kinds = {f["kind"] for f in files}
            run = record.load(d)
            repo = root / "repo-runs" / d.name
            return ({"tree", "tree-f1", "session", "session-f1", "session-file", "agent-output"} <= kinds
                    and all(Path(f["path"]).is_file() and record.sha256(f["path"]) == f["sha256"] for f in files)
                    and (d / "session-files" / "tool-results" / "t1.txt").is_file()
                    and (d / "outputs" / "out" / "preview.mp4").is_file()
                    and (d / "tree-manifest-after-f1.json").is_file()
                    and any(r["path"] == "REPORT.md" and r["status"] == "added"
                            for r in json.loads((d / "diff-stat.json").read_text()))
                    and run["resources"]["user_s"] is not None and run["trace"]
                    and run["f1"]["session"]["model"] == "claude-sonnet-5-5") \
                and (repo / "run.json").is_file() and (repo / "session-files" / "tool-results" / "t1.txt").is_file() \
                and json.loads((repo / "run.json").read_text())["repo_copy"] == str(repo) \
                and json.loads((d / "machine-start.json").read_text()).get("hardware")
        rule("e2e_records_kept", records, outcomes["ok"], outcomes["limit"])

        # Rerun id, stale gate, disk gate.
        def launch(run_id, **kw):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return run_one(run_id, order_path, arm_path, **kw)
        _write_fake(bench, "ok")
        code = launch("R1-C-N1-fake-r2.2", gate=lambda: machine.state(), gate_check=current)
        rerun = record.load(bench / "runs" / "R1-C-N1-fake-r2.2")
        rule("e2e_rerun_id", lambda c: c == 0 and rerun["rerun_of"] == "R1-C-N1-fake-r2", code, 13)
        stale = launch("R1-C-N1-fake-r3.2", gate=lambda: machine.state(), gate_check=lambda _b, _a: (False, "stale"))
        rule("e2e_stale_gate_refused", lambda c: c == EXIT_BAD_INPUT, stale, 0)

        def full_disk():
            raise machine.DiskLow("1.0 GB free")
        disk = launch("R1-C-N1-fake-r4.2", gate=full_disk, gate_check=current)
        rule("e2e_disk_gate_refused", lambda c: c == EXIT_BAD_INPUT, disk, 0)
    except Exception:
        log(traceback.format_exc())
        results.append(False)
    finally:
        benchlib.BENCH, DOCS, POLL_S, KILL_WAIT_S, F1_WAIT_S = saved
        shutil.rmtree(root, ignore_errors=True)

    if all(results) and results:
        print(f"self-test: all {len(results)} lines ok", flush=True)
        return 0
    print("self-test: FAILED", flush=True)
    return EXIT_INTERNAL


def main(argv=None):
    parser = argparse.ArgumentParser(description="S05: one agent run (harness section 4).")
    parser.add_argument("run_id", nargs="?")
    parser.add_argument("--order")
    parser.add_argument("--arm-json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if not (args.run_id and args.order and args.arm_json):
        parser.error("give a run id, --order and --arm-json, or --self-test")
    return run_one(args.run_id, Path(args.order), Path(args.arm_json))


if __name__ == "__main__":
    sys.exit(main())
