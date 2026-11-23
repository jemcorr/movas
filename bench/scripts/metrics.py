#!/usr/bin/env python3
"""S07: metrics of one run folder (harness section 5; rubric 1.2, 2.2, 2.3, A4, A9-A11, A18, A20, A22, A24, A27).

Reads the run's session.jsonl, stream.jsonl, tree-manifest-before.json,
tree-manifest-after.json, REPORT.md, session-after-f1.jsonl when it exists, and
the arm's JSON. Writes metrics.json and toolcalls.jsonl in the run folder. A
failed session check adds one row to log/void.csv.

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
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import benchlib
from benchlib import stream

EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL = 0, 2, 3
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


def _base(value):
    """Return the last path part of `value`, or an empty string."""
    return os.path.basename(str(value or ""))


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


def _follow_up(path, n1, arm):
    """Return the F1 metrics: wall of the follow-up and verdict-to-render-end.

    The follow-up is every line of `session-after-f1.jsonl` after the first `n1`
    lines, which are the N1 session (`--resume` appends to the same file).
    """
    F = _parse(path)
    idx = range(n1, len(F["lines"]))
    stamps = [F["stamps"][i] for i in idx if F["stamps"][i] is not None]
    if not stamps:
        raise BadInput(f"{path} holds no follow-up entry with a timestamp")
    verdict = arm.get("verdict") or {}
    pats = _patterns([verdict.get(k) for k in ("done_regex", "not_done_regex")])
    render = (arm.get("render") or {}).get("preview") or ""
    follow = [(u, F["results"].get(u["id"])) for u in F["uses"]]
    follow = [(u, r) for u, r in follow if r and r["line"] >= n1]
    vres = next((r for _u, r in follow if any(p.search(r["text"]) for p in pats)), None) if pats else None
    rend = None
    if vres is not None and render:
        rend = next((r for u, r in follow if u["name"] == "Bash"
                     and render in str(u["input"].get("command") or "") and r["line"] >= vres["line"]), None)
    vtr = round((rend["end"] - vres["end"]).total_seconds(), 3) if vres and rend else None
    return {"wall": round((stamps[-1] - stamps[0]).total_seconds(), 3), "verdict_to_render_end": vtr}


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
    report_use = next((u for u in uses if u["name"] == "Write"
                       and _base(u["input"].get("file_path")) == "REPORT.md"), None)
    if report_use is not None:
        res = results.get(report_use["id"])
        hb_line, hb_ts = (res["line"], res["end"]) if res else (report_use["line"], report_use["start"])
        no_report = False
    else:
        hb_line = max(i for i, s in enumerate(stamps) if s is not None)
        hb_ts, no_report = stamps[hb_line], True
    # Metrics end: the last other tool call after the hand-back, except the RETRO.md write (A18).
    later = [u for u in uses if u["line"] > hb_line
             and not (u["name"] == "Write" and _base(u["input"].get("file_path")) == "RETRO.md")]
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

    f1 = _follow_up(run_dir / "session-after-f1.jsonl", len(lines), arm) \
        if (run_dir / "session-after-f1.jsonl").is_file() else None

    toolcalls = []
    for u in uses:
        res = results.get(u["id"])
        toolcalls.append({
            "id": u["id"], "name": u["name"], "input": u["input"],
            "start": u["start"].isoformat(), "end": res["end"].isoformat() if res else None,
            "result": res["text"] if res else None, "is_error": res["is_error"] if res else None,
        })

    metrics = {
        "A22_void_reasons": void_reasons,
        "denied_calls": denied_calls,
        "denied_calls_s": round(denied_s, 3),
        "docs_later_tokens_est": docs_tokens,
        "docs_load": docs_load,
        "edit_after_handback": edit_after,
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
    return metrics, toolcalls


def _void_row(run_dir, reasons):
    """Append `run id, reasons` to log/void.csv of the bench root, once per run."""
    path = Path(benchlib.BENCH) / "log" / "void.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    name = Path(run_dir).name
    if path.is_file() and any(row and row[0] == name for row in csv.reader(path.read_text(encoding="utf-8").splitlines())):
        return
    fresh = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if fresh:
            writer.writerow(["run_id", "reason"])
        writer.writerow([name, ";".join(reasons)])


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
        metrics, toolcalls = analyze(args.run_dir, arm)
    except (BadInput, ValueError, FileNotFoundError) as exc:
        print(f"metrics.py: bad input: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except Exception as exc:  # internal error, exit 3
        print(f"metrics.py: internal error: {exc!r}", file=sys.stderr)
        return EXIT_INTERNAL
    run_dir = Path(args.run_dir)
    (run_dir / "metrics.json").write_text(json.dumps(metrics, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    with (run_dir / "toolcalls.jsonl").open("w", encoding="utf-8") as fh:
        for row in toolcalls:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    if metrics["A22_void_reasons"]:
        _void_row(run_dir, metrics["A22_void_reasons"])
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
        check("A22.model", ok_r["pass"] is True and bad_r["pass"] is False and "model_bad,A22.model" in void_text,
              f"pass case measured {ok_r['measured']}, fail case measured {bad_r['measured']}, void row written")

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
