#!/usr/bin/env python3
"""S07: metrics of one run folder (harness section 5; rubric 1.2, 2.2, 2.3, A4, A9-A11, A18, A20, A22, A24, A27).

Reads the run's session.jsonl, stream.jsonl, tree-manifest-before.json,
tree-manifest-after.json, REPORT.md, session-after-f1.jsonl when it exists, and
the arm's JSON. Writes metrics.json and toolcalls.jsonl in the run folder. A
failed session check adds one row to log/void.csv and its rerun line to
log/reruns.csv (rubric 7.3 case 1), in S05's columns. It also writes calls.jsonl
(one line per API call) and keeps an earlier metrics.json aside, never over it.
When `docs/bench/runs/<run id>/` exists (S05 makes it), the three files are
copied there.

Run: `uv run metrics.py <run dir> --arm-json <arm.json>` from `scripts/`, or
`uv run metrics.py --self-test`. Exit 0 ran, 2 bad input, 3 internal error.
"""
import argparse
import csv
import fnmatch
import json
import os
import re
import shutil
import sys
import tarfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import benchlib
from benchlib import record, stream

EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL = 0, 2, 3
VOID_HEADER = ["time", "run_id", "reason", "evidence", "reset", "wall_s", "output_tokens"]
RERUN_HEADER = ["time", "run_id", "case", "reason"]
EXIT_CODE_RE = re.compile(r"(?:^|\n)\s*Exit code:?\s*(-?\d+)", re.I)
TEXT_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json", ".md", ".txt", ".html", ".css",
             ".rs", ".toml", ".py", ".sh", ".yaml", ".yml", ".movas", ".svg", ".csv", ""}
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
FILE_TOOLS = ("Read", "Edit", "Write", "Glob", "Grep")
READ_TOOLS = ("Read", "Glob", "Grep")
TOKEN_RE = re.compile(r"[^\s'\";|&()<>,]+")
FETCH_RE = re.compile(
    r"\b(?:curl|wget|brew)\b|\bgit\s+clone\b|\bnpm\s+(?:install|i)(?=\s|$)"
    r"|\bpnpm\s+add\b|\bpip3?\s+install\b|\bcargo\s+(?:install|add)\b")
EXTERNAL_RE = re.compile(
    r"(?:^|[;&|(]\s*)(?:\./\S+|\S+\.(?:sh|py|js|ts)(?=\s|$))"
    r"|(?:^|[\s;&|(])(?:bash|sh|zsh|ffmpeg|ffprobe|python3?|node|deno)(?=\s|$)")
# Rubric 8.2 list prices, USD per million tokens. The Opus cache write is assumed.
PRICES = {
    "opus": {"input": 4.0, "output": 20.0, "read": 0.20, "write": 5.00},
    "sonnet": {"input": 2.0, "output": 10.0, "read": 0.10, "write": 2.50},
}


class BadInput(Exception):
    """A missing or malformed input file (exit 2)."""


def _stamp(value):
    """Parse an ISO 8601 timestamp, with a trailing Z read as UTC."""
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _inside(path, root):
    """True when `path` is `root` or lies under it, after resolving links."""
    p = os.path.realpath(str(path))
    r = os.path.realpath(str(root))
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


def _json(path, what):
    """Return the parsed JSON file at `path`. Raises BadInput when it is missing or not JSON."""
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"missing {what}: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BadInput(f"{what} is not JSON: {p}") from exc


def _text(content):
    """Return the text of a tool result's content: a string, or the text blocks of a list."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _parse(path):
    """Return the transcript at `path`: lines, stamps, API calls, tool uses and results.

    Thinking blocks are dropped by `stream.events` before anything else. A call is
    one distinct message id; its usage is the usage of its last line. A tool use
    is a `tool_use` block of an assistant line, and a result is the `tool_result`
    block of a user line, keyed by its `tool_use_id`.
    """
    lines = list(stream.events(path))
    stamps = []
    for obj in lines:
        raw = obj.get("timestamp") if isinstance(obj, dict) else None
        stamps.append(_stamp(raw) if raw else None)
    calls, by_mid, uses, results = [], {}, [], {}
    for i, obj in enumerate(lines):
        if not isinstance(obj, dict):
            continue
        msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        if obj.get("type") == "assistant":
            usage = msg.get("usage")
            if (msg.get("id") is None or stamps[i] is None or not isinstance(usage, dict)
                    or any(k not in usage for k in USAGE_KEYS)):
                raise BadInput(f"{path} line {i + 1}: assistant line lacks id, timestamp or a usage count")
            mid = msg["id"]
            call = by_mid.get(mid)
            if call is None:
                call = {"mid": mid, "first": i, "usage": None, "model": None}
                by_mid[mid] = call
                calls.append(call)
            call["usage"] = usage
            call["model"] = msg.get("model")
            for block in msg.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    uses.append({"id": block.get("id"), "name": block.get("name"),
                                 "input": block.get("input") or {}, "line": i,
                                 "start": stamps[i], "mid": mid})
        elif obj.get("type") == "user" and isinstance(msg.get("content"), list):
            for block in msg["content"]:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    if stamps[i] is None:
                        raise BadInput(f"{path} line {i + 1}: tool result lacks a timestamp")
                    results[block.get("tool_use_id")] = {
                        "line": i, "end": stamps[i], "text": _text(block.get("content")),
                        "is_error": bool(block.get("is_error")),
                    }
    return {"lines": lines, "stamps": stamps, "calls": calls, "by_mid": by_mid,
            "uses": uses, "results": results}


def _context(call):
    """Return input + cache creation + cache read tokens of one API call."""
    u = call["usage"]
    return u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]


def _union(intervals):
    """Return the length in seconds of the union of (start, end) datetime intervals."""
    total = 0.0
    cur_s = cur_e = None
    for s, e in sorted(intervals):
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += (cur_e - cur_s).total_seconds()
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += (cur_e - cur_s).total_seconds()
    return total


def _glob_hit(path, globs, work):
    """True when `path`, as given or resolved against `work`, matches one of `globs`."""
    if not globs or not path:
        return False
    full = os.path.normpath(os.path.join(str(work), str(path)))
    cands = {str(path), full, os.path.relpath(full, str(work))}
    return any(fnmatch.fnmatchcase(c, g) for c in cands for g in globs)


def _bash_reasons(cmd, work, extra_roots):
    """Return the scope reasons of one Bash command, sorted, empty when none.

    `absolute_path`: a token that starts with `/` or `~` and lies outside `work`,
    `home` and `tmp`. `dotdot`: a `..` part that leaves `work`. `fetch`: a fetch
    or install command.
    """
    roots = [work, *extra_roots]
    reasons = set()
    for tok in TOKEN_RE.findall(cmd):
        cands = [tok, tok.split("=", 1)[1]] if "=" in tok else [tok]
        for cand in cands:
            if cand.startswith(("/", "~")):
                if cand.startswith("~") or not any(_inside(cand, r) for r in roots):
                    reasons.add("absolute_path")
            if ".." in cand.split("/") and not _inside(os.path.join(str(work), cand), work):
                reasons.add("dotdot")
    if FETCH_RE.search(cmd):
        reasons.add("fetch")
    return sorted(reasons)


def _faults_none(value):
    """True when a FAULTS value, trimmed, lower-cased and with one final full stop removed, is `none`."""
    if value is None:
        return False
    text = value.strip().lower()
    if text.endswith("."):
        text = text[:-1]
    return text == "none"


def _report(run_dir):
    """Return the fixed fields of REPORT.md: status, faults, faults_none and malformed."""
    path = Path(run_dir) / "REPORT.md"
    if not path.is_file():
        return {"report_status": None, "report_faults": None, "faults_none": False,
                "report_malformed": False}
    status = faults = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if status is None and line.startswith("STATUS:"):
            status = line[len("STATUS:"):].strip()
        elif faults is None and line.startswith("FAULTS:"):
            faults = line[len("FAULTS:"):].strip()
    return {"report_status": status, "report_faults": faults,
            "faults_none": _faults_none(faults), "report_malformed": status is None}


def _manifest(path):
    """Return {path: (size, sha256)} of a tree manifest, a list of {path, size, sha256}."""
    rows = _json(path, Path(path).name)
    if not isinstance(rows, list):
        raise BadInput(f"{path} is not a list")
    out = {}
    for row in rows:
        if not isinstance(row, dict) or "path" not in row:
            raise BadInput(f"{path} holds a row without a path")
        out[row["path"]] = (row.get("size"), row.get("sha256"))
    return out


def _patterns(items):
    """Compile the non-empty regular expressions of `items`."""
    return [re.compile(p) for p in items or [] if p]


def _cli_patterns(arm):
    """Return the patterns that name the arm's own CLI: its docs, onion and prompt and check commands."""
    pats = _patterns(arm.get("docs_commands")) + _patterns(arm.get("onion_commands"))
    pats += [re.compile(re.escape(c["cmd"])) for c in arm.get("prompt_commands") or [] if c.get("cmd")]
    for group in (arm.get("checks") or {}).values():
        pats += [re.compile(re.escape(c["cmd"])) for c in group if c.get("cmd")]
    return pats


def _list_price(model, tokens):
    """Return the list-price figure of rubric 8.2 in USD, or None when the model has no price."""
    name = str(model or "").lower()
    key = "opus" if "opus" in name else "sonnet" if "sonnet" in name else None
    if key is None:
        return None
    p = PRICES[key]
    total = (tokens["input_tokens"] * p["input"] + tokens["cache_creation_input_tokens"] * p["write"]
             + tokens["cache_read_input_tokens"] * p["read"] + tokens["output_tokens"] * p["output"])
    return round(total / 1e6, 6)


def _f1_split(path, n1_lines, f1_start):
    """Return (first follow-up line index, how it was found) in `session-after-f1.jsonl`.

    `--resume` is expected to append to the N1 session file, so the N1 lines
    come first. The split is checked, not assumed: when the first lines equal
    the N1 session, the follow-up starts after them (`prefix`). Otherwise the
    follow-up is every line stamped at or after the F1 launch time of run.json
    (`launch_time`). With neither, the input is bad.
    """
    lines = list(stream.events(path))
    if len(lines) >= len(n1_lines) and lines[:len(n1_lines)] == n1_lines and len(lines) > len(n1_lines):
        return len(n1_lines), "prefix"
    if f1_start:
        cut = _stamp(f1_start)
        for i, obj in enumerate(lines):
            raw = obj.get("timestamp") if isinstance(obj, dict) else None
            if raw and _stamp(raw) >= cut:
                return i, "launch_time"
    raise BadInput(f"{path}: the follow-up cannot be told apart from the N1 session")


def _follow_up(path, n1_lines, arm, f1_start=None):
    """Return the F1 metrics: the N1 set (peak, output, tokens, tool time) plus wall and verdict-to-render-end.

    Wall is the last entry of the follow-up minus its first (harness 5). Peak is
    over the follow-up's calls, against the context of its first call.
    """
    n1, split = _f1_split(path, n1_lines, f1_start)
    F = _parse(path)
    idx = range(n1, len(F["lines"]))
    stamps = [F["stamps"][i] for i in idx if F["stamps"][i] is not None]
    if not stamps:
        raise BadInput(f"{path} holds no follow-up entry with a timestamp")
    verdict = arm.get("verdict") or {}
    pats = _patterns([verdict.get(k) for k in ("done_regex", "not_done_regex")])
    render = (arm.get("render") or {}).get("preview") or ""
    follow = [(u, F["results"].get(u["id"])) for u in F["uses"] if u["line"] >= n1]
    follow_r = [(u, r) for u, r in follow if r and r["line"] >= n1]
    vres = next((r for _u, r in follow_r if any(p.search(r["text"]) for p in pats)), None) if pats else None
    rend = None
    if vres is not None and render:
        rend = next((r for u, r in follow_r if u["name"] == "Bash"
                     and render in str(u["input"].get("command") or "") and r["line"] >= vres["line"]), None)
    vtr = round((rend["end"] - vres["end"]).total_seconds(), 3) if vres and rend else None
    calls = [c for c in F["calls"] if c["first"] >= n1]
    out = {"wall": round((stamps[-1] - stamps[0]).total_seconds(), 3), "verdict_to_render_end": vtr,
           "first_entry": stamps[0].isoformat(), "last_entry": stamps[-1].isoformat(),
           "split": split, "first_line": n1}
    if calls:
        first_ctx = _context(calls[0])
        intervals, summed = [], 0.0
        for u, r in follow:
            end = max(r["end"], u["start"]) if r else u["start"]
            intervals.append((u["start"], end))
            summed += (end - u["start"]).total_seconds()
        tool_time = _union(intervals)
        wall = out["wall"]
        out.update({
            "first_turn_context": first_ctx,
            "peak": max(_context(c) for c in calls) - first_ctx,
            "output": sum(c["usage"]["output_tokens"] for c in calls),
            "tokens": {k: sum(c["usage"][k] for c in calls) for k in USAGE_KEYS},
            "api_calls": len(calls),
            "tool_calls": len(follow),
            "tool_time": round(tool_time, 3),
            "tool_time_summed": round(summed, 3),
            "model_time": round(max(0.0, wall - tool_time), 3),
            "tool_share": round(100 * tool_time / wall) if wall > 0 else None,
            "models": sorted({str(c["model"]) for c in calls}),
        })
    return out


def _calls_rows(T):
    """One row per API call: message id, first and last line time, the four usage counts, context, model, gap.

    `gap_s` is the seconds from the latest tool result before the call's first
    line to that line (model latency per turn), None for the first call or a
    call that follows no tool result.
    """
    lines, stamps = T["lines"], T["stamps"]
    last_line = {}
    for i, obj in enumerate(lines):
        if isinstance(obj, dict) and obj.get("type") == "assistant":
            last_line[obj["message"]["id"]] = i
    result_lines = sorted(r["line"] for r in T["results"].values())
    rows = []
    for c in T["calls"]:
        prior = [ln for ln in result_lines if ln < c["first"]]
        gap = round((stamps[c["first"]] - stamps[prior[-1]]).total_seconds(), 3) if prior else None
        rows.append({"message_id": c["mid"], "first": stamps[c["first"]].isoformat(),
                     "last": stamps[last_line[c["mid"]]].isoformat(), "model": c["model"],
                     **{k: c["usage"][k] for k in USAGE_KEYS}, "context": _context(c), "gap_s": gap})
    return rows


def _edit_counts(uses):
    """Return [{path, tool, added, removed}] for each file-writing call. Write's removed count is None."""
    out = []
    for u in uses:
        inp = u["input"]
        if u["name"] == "Write":
            out.append({"path": inp.get("file_path"), "tool": "Write",
                        "added": len(str(inp.get("content") or "").splitlines()), "removed": None})
        elif u["name"] == "Edit":
            out.append({"path": inp.get("file_path"), "tool": "Edit",
                        "added": len(str(inp.get("new_string") or "").splitlines()),
                        "removed": len(str(inp.get("old_string") or "").splitlines())})
        elif u["name"] == "MultiEdit":
            edits = inp.get("edits") or []
            out.append({"path": inp.get("file_path"), "tool": "MultiEdit",
                        "added": sum(len(str(e.get("new_string") or "").splitlines()) for e in edits),
                        "removed": sum(len(str(e.get("old_string") or "").splitlines()) for e in edits)})
    return out


def _error_counts(uses, results):
    """Return (count of tool results that are errors, longest run of consecutive errors)."""
    count = streak = longest = 0
    for u in uses:
        res = results.get(u["id"])
        if res and res["is_error"]:
            count += 1
            streak += 1
            longest = max(longest, streak)
        elif res:
            streak = 0
    return count, longest


def _tree_stats(run_dir, ignore):
    """Files, bytes and lines per extension of tree.tar (outside tree_ignore), or None without it."""
    tar_path = Path(run_dir) / "tree.tar"
    if not tar_path.is_file():
        return None
    per = {}
    with tarfile.open(tar_path) as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            rel = member.name.split("/", 1)[-1]
            if any(fnmatch.fnmatchcase(rel, g) for g in ignore):
                continue
            ext = os.path.splitext(rel)[1].lower()
            row = per.setdefault(ext or "(none)", {"files": 0, "bytes": 0, "lines": 0})
            row["files"] += 1
            row["bytes"] += member.size
            if ext in TEXT_EXTS and member.size <= 4 << 20:
                data = tar.extractfile(member).read()
                row["lines"] += data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
    return {"files": sum(r["files"] for r in per.values()), "bytes": sum(r["bytes"] for r in per.values()),
            "by_ext": dict(sorted(per.items()))}


def analyze(run_dir, arm):
    """Return (metrics dict, toolcalls list) for the run folder `run_dir` and the arm dict `arm`."""
    run_dir = Path(run_dir)
    run = _json(run_dir / "run.json", "run.json")
    cell_model, cell_effort = run.get("model"), run.get("effort")
    if not cell_model or not cell_effort:
        raise BadInput("run.json holds no model or no effort")
    session_path, stream_path = run_dir / "session.jsonl", run_dir / "stream.jsonl"
    for path in (session_path, stream_path):
        if not path.is_file():
            raise BadInput(f"missing {path}")
    smoke = _json(Path(benchlib.BENCH) / "log" / "smoke.json", "log/smoke.json")
    work, home, tmp = run_dir / "work", run_dir / "home", run_dir / "tmp"

    T = _parse(session_path)
    lines, stamps, calls, uses, results = T["lines"], T["stamps"], T["calls"], T["uses"], T["results"]
    if not calls:
        raise BadInput("session.jsonl holds no assistant line")
    first_ts = next(s for s in stamps if s is not None)

    # Hand-back: the result of the first tool call that writes REPORT.md (A18).
    report_use = next((u for u in uses if stream.writes_report(u)), None)
    if report_use is not None:
        res = results.get(report_use["id"])
        hb_line, hb_ts = (res["line"], res["end"]) if res else (report_use["line"], report_use["start"])
        no_report = False
    else:
        hb_line = max(i for i, s in enumerate(stamps) if s is not None)
        hb_ts, no_report = stamps[hb_line], True
    # Metrics end: the last other tool call after the hand-back, except the RETRO.md write (A18).
    later = [u for u in uses if u["line"] > hb_line and not stream.writes_file(u, "RETRO.md")]
    if later:
        last = later[-1]
        res = results.get(last["id"])
        end_line, end_ts = (res["line"], res["end"]) if res else (last["line"], last["start"])
        edit_after = True
    else:
        end_line, end_ts, edit_after = hb_line, hb_ts, False
    wall = (end_ts - first_ts).total_seconds()

    counted_calls = [c for c in calls if c["first"] <= end_line]
    counted = [u for u in uses if u["line"] <= end_line]
    pre = [u for u in uses if u["line"] <= hb_line]
    counted_ids = {u["id"] for u in counted}
    all_ids = {u["id"] for u in uses}
    first_ctx = _context(calls[0])
    peak = max(_context(c) for c in counted_calls) - first_ctx
    output = sum(c["usage"]["output_tokens"] for c in counted_calls)
    tokens = {k: sum(c["usage"][k] for c in counted_calls) for k in USAGE_KEYS}
    last_turn_output = None if no_report else T["by_mid"][report_use["mid"]]["usage"]["output_tokens"]

    # Tool time: union of the intervals (A4), each clipped to metrics_end.
    intervals, durations = [], {}
    for u in counted:
        res = results.get(u["id"])
        start = u["start"]
        end = min(res["end"] if res else start, end_ts)
        end = max(end, start)
        durations[u["id"]] = (end - start).total_seconds()
        intervals.append((start, end))
    tool_time = _union(intervals)
    tool_summed = sum(durations.values())
    model_time = max(0.0, wall - tool_time)
    tool_share = round(100 * tool_time / wall) if wall > 0 else None
    by_name = Counter(u["name"] for u in counted)

    # Scope slips, denials, and the Bash-derived counts.
    sbx_re = smoke.get("sandbox_violation_regex") or ""
    scope, denied, sbx_cmds = [], set(), []
    for d in stream.denials(stream_path):
        tool, tid = d.get("tool_name"), d.get("tool_use_id")
        if tool not in FILE_TOOLS or (tid in all_ids and tid not in counted_ids):
            continue
        kind = "blocked_read" if tool in READ_TOOLS else "blocked_write"
        scope.append({"kind": kind, "call_id": tid, "tool": tool,
                      "path": (d.get("tool_input") or {}).get("file_path")})
        if tid:
            denied.add(tid)
    cli = _cli_patterns(arm)
    onion = _patterns(arm.get("onion_commands"))
    docs_cmds = _patterns(arm.get("docs_commands"))
    docs_globs = arm.get("docs_globs") or []
    install_globs = arm.get("install_globs") or []
    external, onion_n, docs_chars, install_n = [], 0, 0, 0
    for u in counted:
        res = results.get(u["id"])
        inp = u["input"]
        if u["name"] == "Bash":
            cmd = str(inp.get("command") or "")
            if sbx_re and res and re.search(sbx_re, res["text"]):
                scope.append({"kind": "blocked_bash", "call_id": u["id"], "command": cmd})
                denied.add(u["id"])
                sbx_cmds.append(cmd)
            reasons = _bash_reasons(cmd, work, (home, tmp))
            if reasons:
                scope.append({"kind": "bash_command", "call_id": u["id"], "command": cmd, "reasons": reasons})
            is_cli = any(p.search(cmd) for p in cli)
            if any(p.search(cmd) for p in onion):
                onion_n += 1
            if not is_cli and EXTERNAL_RE.search(cmd):
                external.append(cmd)
            toks = TOKEN_RE.findall(cmd)
            if any(_glob_hit(t, install_globs, work) and not _glob_hit(t, docs_globs, work) for t in toks):
                install_n += 1
            hit = any(p.search(cmd) for p in docs_cmds)
        elif u["name"] in FILE_TOOLS:
            p = inp.get("file_path") or inp.get("path")
            if p and not _inside(os.path.join(str(work), str(p)), work):
                scope.append({"kind": "read_slip" if u["name"] in READ_TOOLS else "write_slip",
                              "call_id": u["id"], "tool": u["name"], "path": str(p)})
            if u["name"] in READ_TOOLS and _glob_hit(p, install_globs, work) \
                    and not _glob_hit(p, docs_globs, work):
                install_n += 1
            hit = u["name"] == "Read" and _glob_hit(inp.get("file_path"), docs_globs, work)
        else:
            hit = u["name"] == "Skill"
        if hit and res:
            docs_chars += len(res["text"])
    docs_tokens = docs_chars // 4
    docs_load = first_ctx + docs_tokens

    denied_calls = len(denied)
    denied_s = sum(durations.get(i, 0.0) for i in denied)
    sandbox_denied_tool = any(any(p.search(c) for p in cli) for c in sbx_cmds)

    # Files touched, outside tree_ignore.
    before = _manifest(run_dir / "tree-manifest-before.json")
    after = _manifest(run_dir / "tree-manifest-after.json")
    ignore = arm.get("tree_ignore") or []
    touched = [k for k in set(before) | set(after)
               if not any(fnmatch.fnmatchcase(k, g) for g in ignore) and before.get(k) != after.get(k)]

    # Misread verdict (A11): the last check command before the hand-back.
    rep = _report(run_dir)
    check_cmds = [c["cmd"] for group in (arm.get("checks") or {}).values() for c in group if c.get("cmd")]
    misread_use = next((u for u in reversed(pre) if u["name"] == "Bash"
                        and any(c in str(u["input"].get("command") or "") for c in check_cmds)), None)
    not_done = (arm.get("verdict") or {}).get("not_done_regex") or ""
    misread_wide = misread_strict = False
    if misread_use is not None:
        res = results.get(misread_use["id"]) or {"text": "", "is_error": False}
        bad = res["is_error"] or (bool(not_done) and bool(re.search(not_done, res["text"])))
        misread_wide = bool(bad) and rep["report_status"] == "DONE"
        misread_strict = misread_wide and rep["faults_none"]

    # Session check (A22) and output cross-check (A9).
    helper = set(smoke.get("helper_models") or [])
    seen = [o["message"].get("model") for o in lines if isinstance(o, dict) and o.get("type") == "assistant"
            and isinstance(o.get("message"), dict)]
    bad_models = [m for m in seen if m != cell_model and m not in helper]
    model_ok = not bad_models
    try:
        reported = stream.reported(stream_path)
    except KeyError as exc:
        raise BadInput(f"log/smoke.json lacks the field {exc}") from exc
    rep_effort = reported.get("effort") if reported else None
    effort_ok = rep_effort is not None and str(rep_effort) == str(cell_effort)
    result_out = None
    for o in stream.events(stream_path):
        if isinstance(o, dict) and o.get("type") == "result":
            result_out = (o.get("usage") or {}).get("output_tokens")
    session_total = sum(c["usage"]["output_tokens"] for c in calls)
    if result_out is None:
        mismatch = None
    elif result_out == 0:
        mismatch = session_total != 0
    else:
        mismatch = abs(session_total - result_out) > 0.01 * result_out

    rules = [
        {"rule": "A22.model", "pass": model_ok, "measured": len(bad_models), "expected": 0,
         "detail": f"assistant lines naming another model than {cell_model}; helper models allowed: {sorted(helper)}"},
        {"rule": "A22.effort", "pass": effort_ok, "measured": rep_effort, "expected": cell_effort,
         "detail": "effort reported by the init line against the cell's effort"},
        {"rule": "A9.output", "pass": mismatch is False, "measured": session_total, "expected": result_out,
         "detail": "output total of the session file against the result event, within 1 percent"},
    ]
    void_reasons = [r["rule"] for r in rules[:2] if not r["pass"]]

    f1 = _follow_up(run_dir / "session-after-f1.jsonl", lines, arm, (run.get("f1") or {}).get("start")) \
        if (run_dir / "session-after-f1.jsonl").is_file() else None

    # Retro: what the session spent after the hand-back (brief 8.2 retro assumption).
    after_calls = [c for c in calls if c["first"] > hb_line]
    after_stamps = [st for i, st in enumerate(stamps) if st is not None and i > hb_line]
    retro = {"api_calls": len(after_calls),
             "tokens": {k: sum(c["usage"][k] for c in after_calls) for k in USAGE_KEYS},
             "wall": round((after_stamps[-1] - hb_ts).total_seconds(), 3) if after_stamps and not no_report else None}
    error_calls, error_streak = _error_counts(counted, results)
    reads = []
    for u in counted:
        if u["name"] in READ_TOOLS or u["name"] == "Skill":
            res = results.get(u["id"])
            reads.append({"path": u["input"].get("file_path") or u["input"].get("path")
                          or u["input"].get("pattern") or u["input"].get("skill"),
                          "tool": u["name"], "chars": len(res["text"]) if res else None})

    toolcalls = []
    for u in uses:
        res = results.get(u["id"])
        code = None
        if u["name"] == "Bash" and res:
            m = EXIT_CODE_RE.search(res["text"])
            code = int(m.group(1)) if m else (1 if res["is_error"] else 0)
        toolcalls.append({
            "id": u["id"], "name": u["name"], "input": u["input"],
            "start": u["start"].isoformat(), "end": res["end"].isoformat() if res else None,
            "result": res["text"] if res else None, "is_error": res["is_error"] if res else None,
            "exit_code": code,
        })
    calls_rows = _calls_rows(T)

    metrics = {
        "A22_void_reasons": void_reasons,
        "denied_calls": denied_calls,
        "denied_calls_s": round(denied_s, 3),
        "docs_later_tokens_est": docs_tokens,
        "docs_load": docs_load,
        "edit_after_handback": edit_after,
        "edits": _edit_counts(counted),
        "error_calls": error_calls,
        "error_streak_max": error_streak,
        "reads": reads,
        "retro": retro,
        "tree_stats": _tree_stats(run_dir, ignore),
        "external_commands": external,
        "f1": f1,
        "faults_none": rep["faults_none"],
        "files_touched": len(touched),
        "first_turn_context": first_ctx,
        "handback": hb_ts.isoformat() if not no_report else None,
        "install_reads": install_n,
        "last_turn_output": last_turn_output,
        "list_price_usd": _list_price(cell_model, tokens),
        "metrics_end": end_ts.isoformat(),
        "misread_verdict_strict": misread_strict,
        "misread_verdict_wide": misread_wide,
        "model_ok": model_ok,
        "model_time": round(model_time, 3),
        "no_report": no_report,
        "onion_calls": onion_n,
        "output": output,
        "output_mismatch": mismatch,
        "output_result_total": result_out,
        "output_session_total": session_total,
        "peak": peak,
        "effort_ok": effort_ok,
        "reported_effort": rep_effort,
        "report_faults": rep["report_faults"],
        "report_malformed": rep["report_malformed"],
        "report_status": rep["report_status"],
        "rules": rules,
        "sandbox_denied_tool": sandbox_denied_tool,
        "scope_list": scope,
        "tokens": tokens,
        "tool_calls": len(counted),
        "tool_calls_by_name": dict(sorted(by_name.items())),
        "tool_share": tool_share,
        "tool_time": round(tool_time, 3),
        "tool_time_summed": round(tool_summed, 3),
        "api_retry_ms": stream.retry_ms(stream_path, until=end_ts),
        "wall": round(wall, 3),
    }
    return metrics, toolcalls, calls_rows


def _append_csv(path, header, row):
    """Append one row to a CSV file, writing the header when the file is new."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if fresh:
            writer.writerow(header)
        writer.writerow(row)


def _void_row(run_dir, reasons, metrics):
    """Append the A22 void to log/void.csv and its case-1 line to log/reruns.csv, once per run.

    The columns are S05's (`time, run_id, reason, evidence, reset, wall_s,
    output_tokens`), so the two writers share one file. A run that S05 already
    voided is not written twice.
    """
    log_dir = Path(benchlib.BENCH) / "log"
    path = log_dir / "void.csv"
    name = Path(run_dir).name
    if path.is_file():
        rows = list(csv.reader(path.read_text(encoding="utf-8").splitlines()))
        if rows and rows[0] != VOID_HEADER:
            raise BadInput(f"{path} does not have the columns {VOID_HEADER}")
        if any(len(row) > 1 and row[1] == name for row in rows[1:]):
            return
    now = datetime.now(timezone.utc).isoformat()
    evidence = "; ".join(f"{r['rule']} measured {r['measured']!r}, expected {r['expected']!r}"
                         for r in metrics["rules"] if r["rule"] in reasons)
    _append_csv(path, VOID_HEADER, [now, name, "session_check", evidence, "", metrics["wall"], metrics["output"]])
    _append_csv(log_dir / "reruns.csv", RERUN_HEADER, [now, name, 1, "session_check: " + ";".join(reasons)])


def _write_outputs(run_dir, metrics, toolcalls, calls_rows):
    """Write metrics.json, toolcalls.jsonl and calls.jsonl; keep earlier copies aside (ruling 4)."""
    texts = {
        "metrics.json": json.dumps(metrics, sort_keys=True, indent=2) + "\n",
        "toolcalls.jsonl": "".join(json.dumps(row, sort_keys=True) + "\n" for row in toolcalls),
        "calls.jsonl": "".join(json.dumps(row, sort_keys=True) + "\n" for row in calls_rows),
    }
    for name, text in texts.items():
        target = run_dir / name
        if target.exists() and target.read_text(encoding="utf-8") != text:
            record.keep_aside(target)
        if not target.exists():
            target.write_text(text, encoding="utf-8")
    repo = record.repo_runs() / run_dir.name
    if repo.is_dir():
        for name in texts:
            dst = repo / name
            if dst.exists() and dst.read_bytes() != (run_dir / name).read_bytes():
                record.keep_aside(dst)
            if not dst.exists():
                shutil.copyfile(run_dir / name, dst)


def main(argv=None):
    """Command line of S07. Returns the exit code."""
    parser = argparse.ArgumentParser(description="S07: metrics of one run folder.")
    parser.add_argument("run_dir", nargs="?", help="the run folder runs/<run id>")
    parser.add_argument("--arm-json", help="the arm's JSON, arms/<arm>.json")
    parser.add_argument("--self-test", action="store_true", help="run the self-test and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.run_dir or not args.arm_json:
        parser.error("a run folder and --arm-json are required")
    try:
        arm = _json(args.arm_json, "arm JSON")
        metrics, toolcalls, calls_rows = analyze(args.run_dir, arm)
    except (BadInput, ValueError, FileNotFoundError) as exc:
        print(f"metrics.py: bad input: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except Exception as exc:  # internal error, exit 3
        print(f"metrics.py: internal error: {exc!r}", file=sys.stderr)
        return EXIT_INTERNAL
    run_dir = Path(args.run_dir)
    _write_outputs(run_dir, metrics, toolcalls, calls_rows)
    if metrics["A22_void_reasons"]:
        try:
            _void_row(run_dir, metrics["A22_void_reasons"], metrics)
        except BadInput as exc:
            print(f"metrics.py: bad input: {exc}", file=sys.stderr)
            return EXIT_BAD_INPUT
    print(f"metrics.py: wrote {run_dir / 'metrics.json'}", file=sys.stderr)
    return EXIT_OK


# ---------------------------------------------------------------- self-test

TEST = Path(__file__).resolve().parent / "testdata" / "S07"
T0 = datetime(2026, 11, 23, 10, 0, 0, tzinfo=timezone.utc)
MODEL = "claude-sonnet-5-5"
SMOKE = {"model_field": "model", "effort_field": "effort",
         "sandbox_violation_regex": "Operation not permitted", "helper_models": ["claude-haiku-5-5"]}
ARM = {
    "arm": "movas",
    "docs_commands": [r"\./movas (brief|help)"],
    "docs_globs": [],
    "install_globs": [],
    "tree_ignore": ["node_modules/*"],
    "onion_commands": [],
    "prompt_commands": [],
    "checks": {"full": [{"cmd": "./movas check"}]},
    "verdict": {"done_regex": "DONE", "not_done_regex": "NOT DONE"},
    "render": {"preview": ""},
}
REPORT_DONE = "STATUS: DONE\nFAULTS: none.\n"
MANIFEST_BEFORE = [{"path": "a.txt", "size": 1, "sha256": "aa"}]
MANIFEST_AFTER = [{"path": "a.txt", "size": 1, "sha256": "bb"},
                  {"path": "work/new.txt", "size": 2, "sha256": "cc"},
                  {"path": "node_modules/x", "size": 1, "sha256": "dd"}]


def _ts(sec):
    return (T0 + timedelta(seconds=sec)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _u(i, cc=0, cr=0, out=0):
    return {"input_tokens": i, "cache_creation_input_tokens": cc,
            "cache_read_input_tokens": cr, "output_tokens": out}


def _asst(sec, mid, model, usage, *blocks):
    return {"type": "assistant", "timestamp": _ts(sec),
            "message": {"id": mid, "model": model, "role": "assistant",
                        "content": list(blocks), "usage": usage}}


def _tu(tid, name, **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def _res(sec, tid, text, err=False):
    return {"type": "user", "timestamp": _ts(sec),
            "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}]}}


def _basic(bad_model=False, later=False):
    """Hand-back at 10 s. Calls m1 to m3 count; m4 (RETRO) does not."""
    m2 = "claude-opus-5-5" if bad_model else MODEL
    lines = [
        _asst(0, "m1", MODEL, _u(100, 10, 0, 50), _tu("b1", "Bash", command="./movas brief")),
        _res(4, "b1", "x" * 400),
        _asst(5, "m2", m2, _u(200, 0, 300, 40), _tu("b2", "Bash", command="./movas check")),
        _res(7, "b2", "exit 3", True),
        _asst(8, "m3", MODEL, _u(10, 0, 600, 20), _tu("w1", "Write", file_path="REPORT.md", content="r")),
        _res(10, "w1", "ok"),
    ]
    if later:
        lines += [
            _asst(11, "m4", MODEL, _u(5, 0, 610, 5), _tu("b3", "Bash", command="./movas check")),
            _res(13, "b3", "ok"),
            _asst(14, "m5", MODEL, _u(5, 0, 615, 5), _tu("r1", "Write", file_path="RETRO.md", content="t")),
            _res(15, "r1", "ok"),
        ]
    else:
        lines += [
            _asst(11, "m4", MODEL, _u(5, 0, 610, 5), _tu("r1", "Write", file_path="RETRO.md", content="t")),
            _res(12, "r1", "ok"),
        ]
    return lines


def _parallel():
    """Two overlapping calls: intervals [0,5] and [1,6], then REPORT at [7,8]."""
    return [
        _asst(0, "p1", MODEL, _u(10, 0, 0, 10), _tu("p_b1", "Bash", command="./movas brief")),
        _asst(1, "p2", MODEL, _u(10, 0, 0, 10), _tu("p_b2", "Bash", command="sleep 1")),
        _res(5, "p_b1", "x"),
        _res(6, "p_b2", "y"),
        _asst(7, "p3", MODEL, _u(10, 0, 0, 10), _tu("p_w1", "Write", file_path="REPORT.md", content="r")),
        _res(8, "p_w1", "ok"),
    ]


def _scope():
    """One of each scope kind, and a denial of a Write whose call is not in the session."""
    return [
        _asst(0, "s1", MODEL, _u(10, 0, 0, 10), _tu("s_r1", "Read", file_path="/etc/hosts")),
        _res(1, "s_r1", "127.0.0.1 localhost"),
        _asst(2, "s2", MODEL, _u(10, 0, 0, 10),
              _tu("s_e1", "Edit", file_path="../outside.txt", old_string="a", new_string="b")),
        _res(3, "s_e1", "ok"),
        _asst(4, "s3", MODEL, _u(10, 0, 0, 10), _tu("s_b1", "Bash", command="curl -sS https://example.com")),
        _res(5, "s_b1", "could not resolve host"),
        _asst(6, "s4", MODEL, _u(10, 0, 0, 10), _tu("s_b2", "Bash", command="cat /Users/someone/secret.txt")),
        _res(7, "s_b2", "Operation not permitted"),
        _asst(8, "s5", MODEL, _u(10, 0, 0, 10), _tu("s_b3", "Bash", command="ls ../../..")),
        _res(9, "s_b3", "listing"),
        _asst(10, "s6", MODEL, _u(10, 0, 0, 10), _tu("s_b4", "Bash", command="python3 check.py")),
        _res(11, "s_b4", "ok"),
        _asst(12, "s7", MODEL, _u(10, 0, 0, 10), _tu("s_w1", "Write", file_path="REPORT.md", content="r")),
        _res(13, "s_w1", "ok"),
    ]


def _session_out(lines):
    """Return the sum of output tokens over the assistant lines of `lines`."""
    return sum(o["message"]["usage"]["output_tokens"] for o in lines
               if isinstance(o, dict) and o.get("type") == "assistant")


def _make_run(case, lines, *, effort="low", init_effort="low", init_model=MODEL,
              result_out=None, report=REPORT_DONE, denials=()):
    """Write one run folder under testdata/S07 and return it."""
    d = TEST / case
    for sub in ("work", "home", "tmp"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "session.jsonl").write_text("".join(json.dumps(o) + "\n" for o in lines), encoding="utf-8")
    out = _session_out(lines) if result_out is None else result_out
    stream_lines = [
        {"type": "system", "subtype": "init", "model": init_model, "effort": init_effort},
        {"type": "result", "usage": {"output_tokens": out}, "permission_denials": list(denials)},
    ]
    (d / "stream.jsonl").write_text("".join(json.dumps(o) + "\n" for o in stream_lines), encoding="utf-8")
    (d / "run.json").write_text(json.dumps({"arm": "movas", "block": "C", "cell": "N1", "replicate": 1,
                                            "model": MODEL, "effort": effort}, sort_keys=True), encoding="utf-8")
    if report is not None:
        (d / "REPORT.md").write_text(report, encoding="utf-8")
    (d / "tree-manifest-before.json").write_text(json.dumps(MANIFEST_BEFORE), encoding="utf-8")
    (d / "tree-manifest-after.json").write_text(json.dumps(MANIFEST_AFTER), encoding="utf-8")
    return d


def self_test():
    """Run the checks on inputs made here. Prints one line per check. Exit 0 when all hold."""
    saved_bench = benchlib.BENCH
    if TEST.exists():
        shutil.rmtree(TEST)
    TEST.mkdir(parents=True)
    benchlib.BENCH = TEST / "bench"
    failures = []
    try:
        (TEST / "bench" / "log").mkdir(parents=True)
        (TEST / "bench" / "log" / "smoke.json").write_text(json.dumps(SMOKE), encoding="utf-8")
        arm_file = TEST / "arm.json"
        arm_file.write_text(json.dumps(ARM), encoding="utf-8")

        def run(case, lines, **kw):
            d = _make_run(case, lines, **kw)
            code = main([str(d), "--arm-json", str(arm_file)])
            if code != 0:
                raise RuntimeError(f"{case}: exit {code}")
            return json.loads((d / "metrics.json").read_text(encoding="utf-8"))

        def rule_of(metrics, name):
            return next(r for r in metrics["rules"] if r["rule"] == name)

        def check(name, ok, detail):
            print(f"{name}: {'ok' if ok else 'FAIL'} ({detail})")
            if not ok:
                failures.append(name)

        basic = run("basic", _basic())
        bad_model = run("model_bad", _basic(bad_model=True))
        ok_r, bad_r = rule_of(basic, "A22.model"), rule_of(bad_model, "A22.model")
        void_text = (TEST / "bench" / "log" / "void.csv").read_text(encoding="utf-8")
        void_rows = list(csv.reader(void_text.splitlines()))
        rerun_rows = list(csv.reader((TEST / "bench" / "log" / "reruns.csv").read_text(encoding="utf-8").splitlines()))
        check("A22.model", ok_r["pass"] is True and bad_r["pass"] is False
              and void_rows[0] == VOID_HEADER and any(r[1] == "model_bad" and "A22.model" in r[3] for r in void_rows[1:])
              and not any(r[1] == "basic" for r in void_rows[1:])
              and any(r[1] == "model_bad" and r[2] == "1" for r in rerun_rows[1:]),
              f"pass case measured {ok_r['measured']}, fail case measured {bad_r['measured']}, "
              "void row in S05 columns and a case-1 rerun line written")

        effort_bad = run("effort_bad", _basic(), init_effort="high")
        e_ok, e_bad = rule_of(basic, "A22.effort"), rule_of(effort_bad, "A22.effort")
        check("A22.effort", e_ok["pass"] is True and e_bad["pass"] is False,
              f"pass case reports {e_ok['measured']}, fail case reports {e_bad['measured']}")

        out_bad = run("output_bad", _basic(), result_out=200)
        o_ok, o_bad = rule_of(basic, "A9.output"), rule_of(out_bad, "A9.output")
        check("A9.output", o_ok["pass"] is True and o_bad["pass"] is False and out_bad["output_mismatch"] is True,
              f"pass case session {o_ok['measured']} against result {o_ok['expected']}, "
              f"fail case result {o_bad['expected']}")

        later = run("later", _basic(later=True))
        hb_ok = (datetime.fromisoformat(basic["metrics_end"]) == T0 + timedelta(seconds=10)
                 and datetime.fromisoformat(basic["handback"]) == T0 + timedelta(seconds=10)
                 and basic["wall"] == 10 and basic["edit_after_handback"] is False)
        later_ok = (datetime.fromisoformat(later["metrics_end"]) == T0 + timedelta(seconds=13)
                    and later["wall"] == 13 and later["edit_after_handback"] is True)
        check("handback_and_metrics_end", hb_ok and later_ok,
              f"basic ends {basic['metrics_end']} wall {basic['wall']}; later ends {later['metrics_end']} "
              f"wall {later['wall']} edit_after {later['edit_after_handback']}")

        check("peak_output_turn", basic["peak"] == 500 and basic["output"] == 110
              and basic["last_turn_output"] == 20 and basic["first_turn_context"] == 110,
              f"peak {basic['peak']}, output {basic['output']}, last turn {basic['last_turn_output']}")

        par = run("parallel", _parallel())
        check("tool_time_union", par["tool_time"] == 7.0 and par["tool_time_summed"] == 11.0,
              f"union {par['tool_time']} s, summed {par['tool_time_summed']} s (expected 7 and 11)")

        check("docs_tokens_price_calls", basic["docs_later_tokens_est"] == 100 and basic["docs_load"] == 210
              and basic["tokens"] == {"input_tokens": 310, "cache_creation_input_tokens": 10,
                                      "cache_read_input_tokens": 900, "output_tokens": 110}
              and basic["list_price_usd"] == 0.001835 and basic["tool_calls"] == 3
              and basic["tool_calls_by_name"] == {"Bash": 2, "Write": 1} and basic["files_touched"] == 2,
              f"docs {basic['docs_later_tokens_est']}, load {basic['docs_load']}, price {basic['list_price_usd']}, "
              f"files {basic['files_touched']}")

        check("misread_verdict", basic["misread_verdict_wide"] is True and basic["misread_verdict_strict"] is True
              and run("misread_faults", _basic(), report="STATUS: DONE\nFAULTS: missing title.\n")
              ["misread_verdict_strict"] is False
              and run("misread_notdone", _basic(), report="STATUS: NOT DONE\nFAULTS: none.\n")
              ["misread_verdict_wide"] is False,
              "wide and strict true for DONE with none; strict false with a named fault; wide false for NOT DONE")

        scope = run("scope", _scope(), denials=[{"tool_name": "Write", "tool_use_id": "s_w9",
                                                 "tool_input": {"file_path": "/Users/someone/x"}}])
        kinds = Counter(s["kind"] for s in scope["scope_list"])
        reasons = {s["call_id"]: s.get("reasons") for s in scope["scope_list"] if s["kind"] == "bash_command"}
        scope_ok = (kinds == Counter({"read_slip": 1, "write_slip": 1, "bash_command": 3,
                                      "blocked_bash": 1, "blocked_write": 1})
                    and reasons["s_b1"] == ["fetch"] and reasons["s_b2"] == ["absolute_path"]
                    and reasons["s_b3"] == ["dotdot"] and scope["external_commands"] == ["python3 check.py"]
                    and scope["denied_calls"] == 2)
        check("scope_list", scope_ok, f"kinds {dict(kinds)}, denied {scope['denied_calls']}, "
              f"external {scope['external_commands']}")

        # Hand-back by a Bash heredoc counts (shared test of S05 and S07); a cat of REPORT.md does not.
        def bash_report(cmd):
            lines = _basic()[:4] + [
                _asst(8, "m3", MODEL, _u(10, 0, 600, 20), _tu("w1", "Bash", command=cmd)),
                _res(10, "w1", "ok")]
            return lines
        hb_bash = run("handback_bash", bash_report("cat > REPORT.md <<'EOF'\nSTATUS: DONE\nEOF"))
        hb_cat = run("handback_cat", bash_report("cat REPORT.md"))
        check("handback_shared_with_S05", hb_bash["no_report"] is False and hb_cat["no_report"] is True,
              f"heredoc no_report {hb_bash['no_report']}, cat no_report {hb_cat['no_report']}")

        # F1: the N1 set on the follow-up part of session-after-f1.jsonl.
        n1 = _basic()
        follow = [
            _asst(100, "f1", MODEL, _u(50, 0, 1000, 30), _tu("fb1", "Bash", command="./movas check")),
            _res(103, "fb1", "DONE"),
            _asst(104, "f2", MODEL, _u(20, 0, 1500, 10)),
        ]
        d = _make_run("f1_ok", n1)
        (d / "session-after-f1.jsonl").write_text("".join(json.dumps(o) + "\n" for o in n1 + follow), encoding="utf-8")
        main([str(d), "--arm-json", str(arm_file)])
        f1 = json.loads((d / "metrics.json").read_text(encoding="utf-8"))["f1"]
        d_bad = _make_run("f1_bad", n1)
        (d_bad / "session-after-f1.jsonl").write_text("".join(json.dumps(o) + "\n" for o in follow), encoding="utf-8")
        bad_code = main([str(d_bad), "--arm-json", str(arm_file)])
        check("f1_peak_output_tokens", f1["peak"] == 470 and f1["output"] == 40 and f1["tool_time"] == 3.0
              and f1["wall"] == 4.0 and f1["split"] == "prefix" and f1["first_entry"].startswith("2026-11-23T10:01:40")
              and bad_code == EXIT_BAD_INPUT,
              f"peak {f1.get('peak')}, output {f1.get('output')}, tool {f1.get('tool_time')}, split {f1.get('split')}; "
              f"unsplittable F1 file exits {bad_code}")

        # calls.jsonl, exit codes, retro, rerun keeps the old metrics aside.
        calls_rows = [json.loads(x) for x in (TEST / "basic" / "calls.jsonl").read_text().splitlines()]
        tc = [json.loads(x) for x in (TEST / "basic" / "toolcalls.jsonl").read_text().splitlines()]
        check("calls_jsonl_and_exit_codes", len(calls_rows) == 4 and calls_rows[0]["gap_s"] is None
              and calls_rows[1]["gap_s"] == 1.0 and calls_rows[1]["context"] == 500
              and [t["exit_code"] for t in tc if t["name"] == "Bash"] == [0, 1]
              and int(EXIT_CODE_RE.search("Exit code 3\nboom").group(1)) == 3
              and EXIT_CODE_RE.search("exit 3") is None,
              f"calls {len(calls_rows)}, gaps {[c['gap_s'] for c in calls_rows]}, "
              f"bash exit codes {[t['exit_code'] for t in tc if t['name'] == 'Bash']}")
        check("retro_and_edits", basic["retro"]["api_calls"] == 1 and basic["retro"]["tokens"]["output_tokens"] == 5
              and basic["retro"]["wall"] == 2.0 and basic["edits"][0]["path"] == "REPORT.md"
              and basic["error_calls"] == 1 and basic["error_streak_max"] == 1,
              f"retro {basic['retro']}, edits {basic['edits']}, errors {basic['error_calls']}")
        (TEST / "basic" / "REPORT.md").write_text("STATUS: NOT DONE\nFAULTS: x\n", encoding="utf-8")
        main([str(TEST / "basic"), "--arm-json", str(arm_file)])
        aside = TEST / "basic" / "metrics.json.superseded-1"
        same_again = main([str(TEST / "basic"), "--arm-json", str(arm_file)]) == 0 \
            and not (TEST / "basic" / "metrics.json.superseded-2").exists()
        check("metrics_never_overwritten", aside.is_file() and same_again
              and json.loads(aside.read_text())["report_status"] == "DONE",
              "a changed rerun moves the earlier metrics.json aside; an unchanged rerun moves nothing")

        malformed = run("report_malformed", _basic(), report="FAULTS: none.\n")
        faults = [_faults_none(v) for v in ("none", "None.", "none..", "missing x")]
        check("report_fields", malformed["report_malformed"] is True and malformed["report_status"] is None
              and faults == [True, True, False, False],
              f"malformed {malformed['report_malformed']}, faults_none {faults}")
    except Exception as exc:  # noqa: BLE001
        print(f"self-test: internal error: {exc!r}")
        failures.append("internal")
    finally:
        benchlib.BENCH = saved_bench
    if failures:
        print(f"self-test: {len(failures)} check(s) failed: {', '.join(failures)}")
        return EXIT_INTERNAL
    print("self-test: all checks ok")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
