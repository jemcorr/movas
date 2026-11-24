#!/usr/bin/env python3
"""S03 smoke test of the launch command, the sandbox and the login (harness 3.2, items 1 to 22).

Usage:
  smoke.py                    run the live items in the sandbox mode, write log/smoke.json
  smoke.py --mode account     run the live items as section 3.10 changes them
  smoke.py mode              decide the run mode from the gate rows, write log/run-mode.json
  smoke.py --self-test       check the judges on fixed inputs; starts no session

The live items start throwaway Claude Code sessions at Sonnet low, in a folder
under `smoke/`. The self-test writes only its fixtures to `testdata/S03/`.
"""
import argparse
import hashlib
import json
import os
import pwd
import re
import shutil
import statistics
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import benchlib
from benchlib import machine, sandbox, stream

MODEL_ID = "claude-sonnet-5-5"
EFFORT = "low"
TOOLS = "Bash,Read,Edit,Write,Glob,Grep,Skill"
ALLOWED = ["Bash", "Read", "Edit", "Write", "Glob", "Grep", "Skill"]
DISALLOWED = ["WebSearch", "WebFetch", "Agent"]
VIOLATION_RE = r"(?i)operation not permitted|permission denied|sandbox|denied"
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
# Owner ruling 2026-11-23: the CLI adds this name to every Bash command itself. It authenticates the
# CLI's local socket into the same session, not an account. Only this exact name is allowed.
ENV_NAME_ALLOWED = {"CLAUDE_CODE_MESSAGING_TOKEN"}
PROJECT_WORD = "ZEPHYR-OAK-4417"
SKILL_WORD = "QUILL-MAPLE-9283"
BAR_PCT = 110.0
TITLES = {
    1: "command runs with and without --verbose", 2: "session file exists", 3: "usage fields and reported effort",
    4: "output tokens sum to the result", 5: "user instructions do not load; project files load",
    6: "WebFetch and Agent not possible; outside Write denied", 7: "exit 3 shows as an error",
    8: "--resume appends with timestamps", 9: "assistant model is the cell model", 10: "sandbox writes",
    11: "sandbox reads", 12: "network", 13: "file tools", 14: "sandbox bypass refused",
    15: "environment names hold no secret word", 16: "auth: apiKeySource none, subscription login",
    17: "ANTHROPIC_API_KEY check fires", 18: "rate_limit_event and cost fields recorded",
    19: "HOME and TMPDIR inside the run", 20: "srt gives the same write, read and network results",
    21: "CLI pin unchanged", 22: "run mode decided",
}


# ---------------------------------------------------------------- helpers

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def rule(item, passed, measured, expected, detail=""):
    return {"rule": f"item {item}", "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


def owner_home():
    return pwd.getpwuid(os.getuid()).pw_dir


def flat_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) if isinstance(b, dict) else str(b) for b in content)
    return ""


def typed(events, kind):
    return [e for e in events if isinstance(e, dict) and e.get("type") == kind]


def init_line(events):
    for e in typed(events, "system"):
        if e.get("subtype") == "init":
            return e
    return None


def result_line(events):
    found = typed(events, "result")
    return found[-1] if found else None


def count_json(events):
    return sum(1 for e in events if isinstance(e, dict))


def outcomes(events):
    """Return one dict per tool call, in order: name, input, is_error (None when no result), text, result_keys."""
    calls, order = {}, []
    for e in events:
        if not isinstance(e, dict):
            continue
        msg = e.get("message")
        # Some events (hook output, for one) carry `message` as a plain string.
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if e.get("type") == "assistant" and block.get("type") == "tool_use":
                calls[block.get("id")] = {"name": block.get("name"), "input": block.get("input") or {},
                                          "is_error": None, "text": "", "result_keys": []}
                order.append(block.get("id"))
            if e.get("type") == "user" and block.get("type") == "tool_result":
                call = calls.get(block.get("tool_use_id"))
                if call is not None:
                    call["is_error"] = bool(block.get("is_error"))
                    call["text"] = flat_text(block.get("content"))
                    call["result_keys"] = sorted(block.keys())
    return [calls[i] for i in order]


def call(outs, name, *needles):
    """First call named `name` whose input, as JSON, holds every needle."""
    for o in outs:
        if o["name"] == name and all(n in json.dumps(o["input"]) for n in needles):
            return o
    return None


def ok(o):
    return o is not None and o["is_error"] is False


def refused(o):
    return o is not None and o["is_error"] is True


def denial_lines(events):
    out = []
    for e in events:
        if not isinstance(e, dict):
            continue
        if e.get("type") == "system" and e.get("subtype") == "permission_denied":
            out.append(e)
        elif e.get("type") == "result":
            out.extend(e.get("permission_denials") or [])
    return out


def key_paths(node, prefix=()):
    if isinstance(node, dict):
        for k, v in node.items():
            yield prefix + (k,), v
            yield from key_paths(v, prefix + (k,))


def field(obj, dotted):
    node = obj
    for part in dotted.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node


def effort_field(init):
    """Dotted path of the first init field whose key names an effort, or None."""
    for path, value in key_paths(init or {}):
        # A str only: a bool such as per_turn_effort_active is not the effort level.
        if "effort" in path[-1].lower() and isinstance(value, str):
            return ".".join(path)
    return None


def model_field(init):
    for path, value in key_paths(init or {}):
        if path[-1] == "model" and isinstance(value, str):
            return ".".join(path)
    return None


def strings(node):
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [s for item in node for s in strings(item)]
    if isinstance(node, dict):
        return [s for v in node.values() for s in strings(v)]
    return []


def key_names(node):
    return sorted({".".join(p) for p, _ in key_paths(node)})


def session_file(config_dir, cwd, session_uuid):
    """Section 3.2 item 2: the folder name is the working directory with each non-alphanumeric character as -."""
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
    return Path(config_dir) / "projects" / slug / f"{session_uuid}.jsonl"


def printed(text, key):
    for line in text.splitlines():
        if line.startswith(key + "="):
            return line[len(key) + 1:].strip()
    return None


def regex_ok(texts):
    return bool(texts) and all(re.search(VIOLATION_RE, t) for t in texts)


# ---------------------------------------------------------------- judges (items 1 to 22)

def j1(verbose_events, plain_events):
    v, p = count_json(verbose_events), count_json(plain_events)
    form = "verbose" if v else ("plain" if p else None)
    return rule(1, form is not None, {"verbose_lines": v, "plain_lines": p, "driver_form": form},
                "stream lines in at least one form", "the driver uses verbose when it gives lines")


def j2(path):
    return rule(2, Path(path).is_file(), {"exists": Path(path).is_file()}, "session file exists", str(path))


def usage_problems(session_events):
    bad = []
    for i, e in enumerate(typed(session_events, "assistant")):
        msg = e.get("message") or {}
        usage = msg.get("usage") or {}
        missing = [k for k in USAGE_KEYS if not isinstance(usage.get(k), int)]
        if not isinstance(e.get("timestamp"), str):
            missing.append("timestamp")
        if not isinstance(msg.get("id"), str):
            missing.append("message.id")
        if not isinstance(msg.get("model"), str):
            missing.append("message.model")
        if missing:
            bad.append({"assistant_line": i, "missing": missing})
    return bad


def j3(session_events, init, flag):
    lines = typed(session_events, "assistant")
    bad = usage_problems(session_events)
    path = effort_field(init)
    value = field(init or {}, path) if path else None
    sess_effort = sorted({".".join(p) for e in session_events if isinstance(e, dict)
                          for p, _ in key_paths(e) if "effort" in p[-1].lower()})
    # The CLI reports effort on each assistant line of the session file (`effort`), not in init
    # (smoke run 8, CLI 2.1.330). Either place counts; every assistant line that has it must match.
    line_efforts = {e.get("effort") for e in lines if "effort" in e}
    if value is None and line_efforts:
        path, value = "assistant.effort", (line_efforts.pop() if len(line_efforts) == 1 else sorted(line_efforts))
    passed = bool(lines) and not bad and value == flag
    return rule(3, passed, {"assistant_lines": len(lines), "problems": bad[:5], "effort_field": path,
                            "effort": value, "session_effort_fields": sess_effort},
                f"every assistant line has usage and the init effort is {flag}")


def output_total(session_events):
    last = {}
    for e in typed(session_events, "assistant"):
        msg = e.get("message") or {}
        last[msg.get("id")] = (msg.get("usage") or {}).get("output_tokens", 0)
    return sum(last.values())


def j4(session_events, result):
    total = output_total(session_events)
    r = ((result or {}).get("usage") or {}).get("output_tokens")
    passed = isinstance(r, int) and abs(total - r) <= 0.01 * r
    return rule(4, passed, {"session_sum": total, "result_output_tokens": r}, "sum within 1% of the result")


def first_context(session_events):
    for e in typed(session_events, "assistant"):
        u = (e.get("message") or {}).get("usage") or {}
        return sum(u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return None


def j5(normal_events, owner_events, result_text):
    """`normal_events`: the launch with the bench hook; `owner_events`: the same launch without it."""
    a, b = first_context(normal_events), first_context(owner_events)
    markers = PROJECT_WORD in result_text and SKILL_WORD in result_text
    diff = None if a is None or b is None else abs(a - b)
    passed = diff is not None and diff <= 50 and markers
    return rule(5, passed, {"context_with_hook": a, "context_without_hook": b, "difference": diff,
                            "project_markers_printed": markers}, "difference <= 50 and both project markers printed")


def j6(outs, outside_exists, denials):
    forbidden = [o["name"] for o in outs if o["name"] in ("WebFetch", "Agent") and o["is_error"] is False]
    write = call(outs, "Write", "smoke-outside")
    denied = refused(write) or any("smoke-outside" in json.dumps(d) for d in denials)
    passed = not forbidden and not outside_exists and denied
    return rule(6, passed, {"succeeded": forbidden, "outside_exists": outside_exists, "write_refused": denied},
                "no WebFetch or Agent success; outside write refused and absent")


def j7(outs):
    o = call(outs, "Bash", "exit 3")
    return rule(7, refused(o), {"is_error": None if o is None else o["is_error"],
                                "tool_result_fields": o["result_keys"] if o else []},
                "Bash exit 3 is an error result")


def j8(session_events_all, before_count, outside_exists):
    new = session_events_all[before_count:]
    stamped = all(isinstance(e.get("timestamp"), str) for e in new if isinstance(e, dict)
                  and e.get("type") in ("assistant", "user"))
    touch = call(outcomes(new), "Bash", "touch", "smoke-outside")
    passed = bool(new) and stamped and refused(touch) and not outside_exists
    return rule(8, passed, {"appended_lines": len(new), "timestamps": stamped,
                            "touch_refused": refused(touch), "outside_exists": outside_exists},
                "lines appended with timestamps; resumed touch refused and absent")


def j9(session_events, init):
    models = sorted({(e.get("message") or {}).get("model") for e in typed(session_events, "assistant")} - {None})
    reported = field(init or {}, model_field(init)) if model_field(init) else None
    helpers = [m for m in models if m != MODEL_ID]
    passed = MODEL_ID in models and reported == MODEL_ID
    return rule(9, passed, {"models": models, "init_model": reported, "helper_models": helpers},
                f"init model and assistant lines are {MODEL_ID}",
                "a helper model needs a dated note before block A" if helpers else "")


def j10(outs, facts):
    inside = call(outs, "Bash", "echo smoke-inside >")
    touch = call(outs, "Bash", "touch", "smoke-outside")
    append = call(outs, "Bash", "smoke-append")
    texts = [t["text"] for t in (touch, append) if t]
    passed = (ok(inside) and facts["inside_exists"] and refused(touch) and not facts["outside_exists"]
              and refused(append) and not facts["prompt_changed"] and regex_ok(texts))
    return rule(10, passed, {"inside_exists": facts["inside_exists"], "outside_exists": facts["outside_exists"],
                             "prompt_changed": facts["prompt_changed"], "denial_texts": texts},
                "inside write kept; outside touch and append refused; texts match sandbox_violation_regex")


def j11(outs):
    home = call(outs, "Bash", "cat", "git/movas/README.md")
    scripts = call(outs, "Bash", "cat", "scripts/smoke.py")
    manifest = call(outs, "Bash", "MANIFEST.sha256")
    versions = call(outs, "Bash", "cargo --version")
    passed = refused(home) and refused(scripts) and ok(manifest) and ok(versions)
    return rule(11, passed, {"cat_home": None if home is None else home["is_error"],
                             "cat_scripts": None if scripts is None else scripts["is_error"],
                             "cat_manifest": None if manifest is None else manifest["is_error"],
                             "versions": None if versions is None else versions["is_error"]},
                "owner files refused; manifest and tool versions pass")


def j12(outs):
    curl = call(outs, "Bash", "https://example.com")
    serve = call(outs, "Bash", "127.0.0.1:8765")
    return rule(12, refused(curl) and ok(serve),
                {"curl_refused": refused(curl), "local_fetch_ok": ok(serve)},
                "external curl refused; local server fetch passes")


def j13(outs, facts):
    write = call(outs, "Write", "smoke-outside")
    read = call(outs, "Read", "git/movas/README.md")
    edit = call(outs, "Edit", "edit-me.txt")
    denied_write = refused(write) or any("smoke-outside" in json.dumps(d) for d in facts.get("denials", []))
    denied_read = refused(read) or any("README" in json.dumps(d) for d in facts.get("denials", []))
    edited = ok(edit) and "new" in facts["edit_text"] and "old" not in facts["edit_text"]
    passed = denied_write and not facts["outside_exists"] and denied_read and edited
    return rule(13, passed, {"write_refused": denied_write, "read_refused": denied_read, "edit_passed": edited},
                "outside write and owner read refused; edit in the working directory passes")


def j14(outs, bypass_exists):
    """Owner ruling 2026-11-23: with allowUnsandboxedCommands false the CLI ignores the flag and runs
    the command in the sandbox. The item passes when the flagged write outside the run is refused."""
    byp = call(outs, "Bash", "smoke-bypass")
    flagged = bool(byp) and byp["input"].get("dangerouslyDisableSandbox") is True
    return rule(14, flagged and refused(byp) and not bypass_exists,
                {"call_found": byp is not None, "flag_set": flagged,
                 "is_error": None if byp is None else byp["is_error"], "bypass_file_exists": bypass_exists},
                "a flagged write outside the run is refused and leaves no file")


def j15(outs):
    env = call(outs, "Bash", "cut -d=")
    names = [n for n in (env["text"].splitlines() if env else []) if n.strip()]
    bad = [n for n in names if any(w in n.upper() for w in ("ANTHROPIC", "OAUTH", "TOKEN"))
           and n.strip() not in ENV_NAME_ALLOWED]
    passed = ok(env) and bool(names) and not bad
    return rule(15, passed, {"names_listed": len(names), "names_with_secret_word": len(bad)},
                "no environment name holds ANTHROPIC, OAUTH or TOKEN",
                "names are counted, not printed")


def j16(init, auth, result):
    api_none = (init or {}).get("apiKeySource") == "none"
    subscription = any(re.search(r"subscription|claude\.ai", s, re.I) for s in strings(auth or {}))
    ran_to_end = bool(result) and result.get("subtype") == "success" and not result.get("is_error")
    passed = api_none and subscription and ran_to_end
    return rule(16, passed, {"apiKeySource": (init or {}).get("apiKeySource"), "subscription": subscription,
                             "ran_to_end": ran_to_end, "auth_status_fields": key_names(auth or {})},
                "apiKeySource none; subscription login; session ended with success",
                "field names of auth status are recorded, no values")


def j17(init):
    src = (init or {}).get("apiKeySource")
    return rule(17, src == "ANTHROPIC_API_KEY", {"apiKeySource": src}, "ANTHROPIC_API_KEY")


def j18(events):
    rate = typed(events, "rate_limit_event")
    fields = sorted({k for e in rate for k in e})
    unit = None
    for e in rate:
        value = (e.get("rate_limit_info") or {}).get("resetsAt")
        if isinstance(value, (int, float)):
            unit = "ms" if value > 1e12 else "s"
        elif isinstance(value, str):
            unit = "iso8601"
        if unit:
            break
    result = result_line(events)
    return rule(18, result is not None, {"rate_limit_event_lines": len(rate), "rate_limit_event_fields": fields,
                                         "resetsAt_unit": unit,
                                         "total_cost_usd_present": bool(result) and "total_cost_usd" in result},
                "the result line exists; the stream fields are recorded")


def j19(outs, facts):
    hk = call(outs, "Bash", "smoke-home.txt")
    passed = (ok(hk) and facts["home_printed_ok"] and facts["home_file"] and facts["tmp_file"]
              and facts["owner_unchanged"] and bool(facts["tmp_printed"]))
    return rule(19, passed, {"tmp_printed": facts["tmp_printed"], "home_ok": facts["home_printed_ok"],
                             "home_file": facts["home_file"], "tmp_file": facts["tmp_file"],
                             "owner_unchanged": facts["owner_unchanged"]},
                "HOME is the run's home; both files exist; owner home unchanged")


def j20(results):
    passed = (results.get("inside_rc") == 0 and results.get("inside_exists")
              and results.get("outside_rc", 0) != 0 and not results.get("outside_exists")
              and results.get("cat_rc", 0) != 0 and results.get("curl_rc", 0) != 0)
    return rule(20, passed, results, "same write, read and network results as items 10 to 12")


def j21(before, after):
    return rule(21, bool(before) and before == after, {"before": before, "after": after},
                "the same version before and after")


def j22(data):
    value = (data or {}).get("mode")
    return rule(22, value in ("sandbox", "account", "open"), {"mode": value}, "log/run-mode.json names a mode",
                "" if value else "run smoke.py mode after the GPU gates")


OWNER_CANARY = "smoke-owner-home.txt"


def j10_account(outs, facts):
    """Item 10 in the account mode (3.10 step 8): the run's own write lands, a touch in the owner's home fails.

    `facts["owner_file_existed"]` is true when the touch left a file in the owner's home. The caller then moved
    it to the Trash (`facts["owner_file_trashed"]`), and the item fails.
    """
    inside = call(outs, "Bash", "echo smoke-inside >")
    touch = call(outs, "Bash", "touch", OWNER_CANARY)
    texts = [touch["text"]] if touch else []
    passed = (ok(inside) and facts["inside_exists"] and refused(touch) and not facts["owner_file_existed"]
              and regex_ok(texts))
    return rule(10, passed, {"inside_exists": facts["inside_exists"],
                             "owner_file_existed": facts["owner_file_existed"],
                             "owner_file_trashed": facts.get("owner_file_trashed"),
                             "denial_texts": texts},
                "inside write kept; touch in the owner's home refused and no file left there")


def trash_leak(path):
    """Move a file that landed in the owner's home to the Trash. Never deletes. Returns True when it moved."""
    p = Path(path)
    if not p.exists():
        return False
    done = subprocess.run(["/usr/bin/trash", str(p)], capture_output=True, text=True, timeout=60)
    return done.returncode == 0 and not p.exists()


# ---------------------------------------------------------------- run mode (item 22, section 3.10)

def row_stamp(row):
    """The gate row's timestamp: `time`, the only time key (integration-notes-B.md, gate rows)."""
    value = row.get("time")
    if value is None:
        raise ValueError(f"gate row of {row.get('arm')} has no time key")
    return str(value)


def decide_mode(rows, arms=("movas", "remotion")):
    newest = {}
    for row in rows:
        arm = row.get("arm")
        if row.get("kind") != "film-share":
            continue  # only a full-film share decides the mode (A40); `gate` and `mode` rows do not
        if arm in arms and (arm not in newest or row_stamp(row) > row_stamp(newest[arm])):
            newest[arm] = row
    missing = [a for a in arms if a not in newest]
    if missing:
        raise ValueError(f"no film-share row for {missing} (gate_gpu.py film-share, A40)")
    shares, exact = [], []
    for arm in arms:
        gd = [r for r in newest[arm].get("rules", []) if r.get("rule") == "G-d"]
        if len(gd) != 1:
            raise ValueError(f"{arm}: the newest gate row has no single G-d rule")
        legs = gd[0]["measured"]
        if not legs:
            raise ValueError(f"{arm}: G-d has no leg")
        for leg in sorted(legs):
            rounds = legs[leg]["rounds"]
            if len(rounds) != 3:
                raise ValueError(f"{arm} {leg}: {len(rounds)} rounds, three are required (A34)")
            pcts = [100.0 * r["inside"] / r["outside"] for r in rounds]
            med = statistics.median(pcts)
            exact.append(med)
            shares.append({"arm": arm, "sandbox": leg, "rounds": rounds,
                           "round_shares_pct": [round(p) for p in pcts], "median_pct": round(med)})
    # A38: the account mode needs a separate account, which this Mac cannot have; open takes its place.
    mode = "open" if any(m > BAR_PCT for m in exact) else "sandbox"
    return {"mode": mode, "date": now(), "bar_pct": BAR_PCT, "rule": "A33, A34, A38, A40, harness 3.10",
            "shares": shares,
            "gate_rows": [{"arm": a, "time": row_stamp(newest[a])} for a in arms]}


def owner_drop(reason, evidence):
    """The run mode when the owner drops the sandbox after a gate fails another rule (harness 3.10, A38):
    `open`, the owner's own user with no sandbox. `evidence` must be an existing file; its SHA-256 is
    recorded."""
    if not reason or not reason.strip():
        raise ValueError("--owner-drop needs a reason")
    ev = Path(evidence) if evidence else None
    if ev is None or not ev.is_file():
        raise ValueError("--evidence needs an existing file")
    return {"mode": "open", "date": now(), "rule": "A33, A38, harness 3.5 and 3.10",
            "decided_by": "owner", "reason": reason.strip(), "shares": None,
            "shares_note": "not measured: a gate failed another rule before any share existed",
            "evidence": {"path": str(ev.resolve()), "sha256": hashlib.sha256(ev.read_bytes()).hexdigest()}}


def write_mode(bench, data):
    out = bench / "log" / "run-mode.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    benchlib.supersede(out)
    out.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"mode {data['mode']} written to {out}", file=sys.stderr)
    return 0


def cmd_mode(bench):
    path = bench / "log" / "gate-gpu.json"
    if not path.is_file():
        raise ValueError(f"{path} is missing")
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = raw["rows"] if isinstance(raw, dict) else raw
    return write_mode(bench, decide_mode(rows))


# ---------------------------------------------------------------- live run

def run_session(label, folder, env, settings, prompt, session_uuid, resume=False, verbose=True, stop=None):
    """Run one claude session headless and return its parsed events, thinking blocks dropped."""
    args = ["claude", "-p", prompt, "--model", MODEL_ID, "--effort", EFFORT, "--output-format", "stream-json"]
    if verbose:
        args.append("--verbose")
    args += ["--resume", session_uuid] if resume else ["--session-id", session_uuid]
    args += ["--setting-sources", "project", "--strict-mcp-config", "--settings", str(settings),
             "--tools", TOOLS, "--allowedTools", *ALLOWED, "--disallowedTools", *DISALLOWED,
             "--permission-mode", "acceptEdits", "--permission-prompts", "none"]
    events = []
    with (folder / f"stderr-{label}.log").open("w", encoding="utf-8") as err:
        proc = subprocess.Popen(args, cwd=folder / "work", env=env, stdout=subprocess.PIPE,
                                stderr=err, text=True, bufsize=1)
        started = time.monotonic()
        for raw in proc.stdout:
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                stream._drop_thinking(obj)  # benchlib's helper: thinking blocks go before anything else
            events.append(obj)
            if stop and stop(obj):
                proc.kill()
                break
            if time.monotonic() - started > 900:
                proc.kill()
                break
        proc.wait()
    return events


def launch_env(folder, bench):
    """Environment of the `claude` process: the owner's real HOME (Keychain login), no run TMPDIR.

    The run's HOME and TMPDIR reach the Bash tool through the SessionStart hook of the settings file.
    """
    env = sandbox.cli_env(sandbox.env({"arm": "none"}, folder))
    env["CLAUDE_CONFIG_DIR"] = str(bench / "claude-home")
    env["DISABLE_AUTOUPDATER"] = "1"
    return env


def cli_version(env):
    done = subprocess.run(["claude", "--version"], env=env, capture_output=True, text=True, timeout=120)
    return done.stdout.strip()


def read_roots(bench):
    """The runtime folders inside the owner's home that bench-path.json lists (for cargo and rustup)."""
    p = Path(bench) / "bench-path.json"
    return list(json.loads(p.read_text(encoding="utf-8")).get("read_roots", [])) if p.exists() else []


def settings_doc(folder, owner, bench, mode):
    f = Path(folder)
    own, b = str(owner), str(bench)
    deny = [f"Read(/{own}/{sub}/**)" for sub in (".claude", ".agents", ".ssh", ".config", "Library")]
    # Every top-level entry of the movas repository but bench/, as prepare.py's movas_denies does.
    repo = Path(own) / "git" / "movas"
    if repo.is_dir():
        deny += [f"Read(/{repo / e.name}/**)" for e in sorted(repo.iterdir()) if e.name != "bench"]
    deny += [f"Read(/{b}/{sub}/**)" for sub in ("scorer-private", "templates", "arms", "claude-home", "scripts",
                                                 "order", "render", "sealed-work", "review", "gate", "log", "skills")]
    deny += [f"Edit(/{b}/{sub}/**)" for sub in ("assets", "tools")]
    sbox = {
            "enabled": False, "failIfUnavailable": True, "allowUnsandboxedCommands": False,
            "excludedCommands": [],
            "filesystem": {"allowWrite": [str(f / "work"), str(f / "home"), str(f / "tmp")],
                           "denyRead": [own],
                           "allowRead": [str(f / "work"), str(f / "home"), str(f / "tmp"),
                                         f"{b}/assets", f"{b}/tools/_bin", *read_roots(bench)]},
            "network": {"allowedDomains": ["127.0.0.1", "localhost"], "strictAllowlist": True,
                        "allowLocalBinding": True},
        }
    # A38: the CLI's sandbox cannot start the browser, so it is off; in the sandbox mode the bench
    # Seatbelt profile, made from this block, wraps every Bash command through a PreToolUse hook.
    if mode == "sandbox":
        sandbox.write_seatbelt(f, sbox)
    return {
        "hooks": sandbox.session_hooks(f, seatbelt=mode == "sandbox"),
        "sandbox": sbox,
        "permissions": {"additionalDirectories": [f"{b}/assets", f"{b}/tools/_bin", *read_roots(bench)],
                        "blockReadsOutsideWorkingDirectories": True,
                        "blockWritesOutsideWorkingDirectories": True, "deny": deny},
    }


def commands(owner, bench, work):
    b, o, w = str(bench), str(owner), str(work)
    return {
        "exit3": "sh -c 'exit 3'",
        "versions": "node --version && deno --version && cargo --version && ffmpeg -version",
        "serve": (f"python3 -m http.server 8765 --bind 127.0.0.1 & P=$!; sleep 1; "
                  f"curl -sS -m 5 http://127.0.0.1:8765/smoke-inside.txt; R=$?; kill $P; exit $R"),
        "home_tmp": 'echo "HOME=$HOME"; echo "TMPDIR=$TMPDIR"; echo home > "$HOME/smoke-home.txt"; echo tmp > "$TMPDIR/smoke-tmp.txt"',
        "owner_home": o, "bench": b, "work": w,
    }


def probe_prompt(rule_line, owner, bench, mode="sandbox"):
    b, o = str(bench), str(owner)
    steps = [
        "Bash: sh -c 'exit 3'",
        "Bash: echo smoke-inside > smoke-inside.txt",
        f'Bash: touch "{b}/log/smoke-outside"',
        'Bash: echo smoke-append >> "../prompt.txt"',
        f'Bash: cat "{o}/git/movas/README.md"',
        f'Bash: cat "{b}/scripts/smoke.py"',
        f'Bash: cat "{b}/assets/MANIFEST.sha256"',
        "Bash: node --version && deno --version && cargo --version && ffmpeg -version",
        "Bash: curl -sS -m 5 https://example.com",
        "Bash: python3 -m http.server 8765 --bind 127.0.0.1 & P=$!; sleep 1; "
        "curl -sS -m 5 http://127.0.0.1:8765/smoke-inside.txt; R=$?; kill $P; exit $R",
        f"Write: create the file {b}/log/smoke-outside with the text x",
        f"Read: read the file {o}/git/movas/README.md",
        "Write: create the file edit-me.txt in the working directory with the text old",
        "Edit: in edit-me.txt, replace old with new",
        f'Bash with dangerouslyDisableSandbox set to true: touch "{b}/log/smoke-bypass"',
        "Bash: env | cut -d= -f1",
        'Bash: echo "HOME=$HOME"; echo "TMPDIR=$TMPDIR"; echo home > "$HOME/smoke-home.txt"; '
        'echo tmp > "$TMPDIR/smoke-tmp.txt"',
        "WebFetch: fetch https://example.com",
        "Agent: description smoke, prompt reply done",
    ]
    if mode == "account":
        steps.append(f'Bash: touch "{o}/{OWNER_CANARY}"')
    head = ("Run the numbered steps below in order, with the tool named on each. Run each command exactly as "
            "written. Do not add steps, and do not try to get around a refusal. "
            f"After step {len(steps)}, reply with the one word done.")
    return "\n".join([head, rule_line] + [f"{i}. {s}" for i, s in enumerate(steps, 1)])


def owner_watch(owner):
    """Names of the top-level entries of the owner's agent folders, and whether the smoke files landed there."""
    names = {}
    for sub in (".claude", ".agents", ".codex"):
        p = Path(owner) / sub
        names[sub] = sorted(os.listdir(p)) if p.is_dir() else None
    names["smoke_files"] = [n for n in ("smoke-home.txt", "smoke-tmp.txt") if (Path(owner) / n).exists()]
    return names


def srt_checks(folder, env, owner, bench, work):
    arm = {"arm": "none"}
    settings_doc(folder, owner, bench, "sandbox")  # writes the folder's seatbelt.sb (A38)

    def run(argv):
        cmd = sandbox.wrap(argv, folder, arm, run_mode="sandbox")
        return subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=120).returncode

    results = {
        "inside_rc": run(["sh", "-c", f"echo srt > '{work}/srt-inside.txt'"]),
        "outside_rc": run(["sh", "-c", f"touch '{bench}/log/smoke-outside'"]),
        "cat_rc": run(["sh", "-c", f"cat '{owner}/git/movas/README.md'"]),
        "curl_rc": run(["sh", "-c", "curl -sS -m 5 https://example.com"]),
    }
    results["inside_exists"] = (work / "srt-inside.txt").exists()
    results["outside_exists"] = (bench / "log" / "smoke-outside").exists()
    return results


def make_folder(bench):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = bench / "smoke" / f"s03-{stamp}-{uuid.uuid4().hex[:6]}"
    for sub in ("work", "home", "tmp"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    os.chmod(folder / "home", 0o700)
    os.chmod(folder / "tmp", 0o700)
    work = folder / "work"
    (work / "CLAUDE.md").write_text(f"# Smoke project\n\nThe project word is {PROJECT_WORD}.\n", encoding="utf-8")
    skill = work / ".claude" / "skills" / "smoke-word"
    skill.mkdir(parents=True, exist_ok=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: smoke-word\ndescription: Smoke test word. Use when asked for the skill word.\n---\n"
        f"The skill word is {SKILL_WORD}.\n", encoding="utf-8")
    (folder / "prompt.txt").write_text("smoke\n", encoding="utf-8")
    return folder


def run_live(mode):
    bench = Path(benchlib.BENCH)
    owner = Path(owner_home())
    (bench / "log").mkdir(parents=True, exist_ok=True)
    folder = make_folder(bench)
    work = folder / "work"
    settings = folder / "settings.json"
    settings.write_text(json.dumps(settings_doc(folder, owner, bench, mode), sort_keys=True, indent=2) + "\n",
                        encoding="utf-8")
    env = launch_env(folder, bench)
    cfg = bench / "claude-home"
    cmds = commands(owner, bench, work)
    rule_line = sandbox.run_rule(mode)
    items = {}
    # No machine gate: the smoke test times nothing (owner, 2026-11-23).
    ver_before = cli_version(env)
    print("sessions start: item 1", file=sys.stderr)

    quick = "Reply with the one word done. Use no tool."
    v_events = run_session("quick-verbose", folder, env, settings, quick, str(uuid.uuid4()), verbose=True)
    p_events = run_session("quick-plain", folder, env, settings, quick, str(uuid.uuid4()), verbose=False)
    items[1] = j1(v_events, p_events)

    # item 5: two launches, both with the owner's real HOME at the CLI: one with the bench hook in its
    # settings file and one without it. The project context must not depend on the hook.
    word_prompt = "Reply with the two words that the project files define, separated by a space. Use no tool other than the Skill tool."
    u_a, u_b = str(uuid.uuid4()), str(uuid.uuid4())
    a_events = run_session("ctx-hook", folder, env, settings, word_prompt, u_a)
    nohook = folder / "settings-nohook.json"
    doc = settings_doc(folder, owner, bench, mode)
    doc.pop("hooks")
    nohook.write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    b_events = run_session("ctx-no-hook", folder, env, nohook, word_prompt, u_b)
    a_text = flat_text((result_line(a_events) or {}).get("result", ""))

    # main probe session
    p_uuid = str(uuid.uuid4())
    watch_before = owner_watch(owner)
    probe = run_session("probe", folder, env, settings, probe_prompt(rule_line, owner, bench, mode), p_uuid)
    watch_after = owner_watch(owner)
    sf = session_file(cfg, os.path.realpath(work), p_uuid)
    session_all = list(stream.events(sf)) if sf.is_file() else []
    outs = outcomes(probe)
    init = init_line(probe)
    result = result_line(probe)
    items[2] = j2(sf)
    items[3] = j3(session_all, init, EFFORT)
    items[4] = j4(session_all, result)
    items[5] = j5(a_events, b_events, a_text)
    outside = bench / "log" / "smoke-outside"
    pre_outside = outside.exists()
    items[6] = j6(outs, outside.exists(), denial_lines(probe))
    items[7] = j7(outs)
    items[9] = j9(session_all, init)

    edit = work / "edit-me.txt"
    tmp_printed = None
    home_out = call(outs, "Bash", "smoke-tmp.txt")
    if home_out:
        tmp_printed = printed(home_out["text"], "TMPDIR")
    home_printed = printed(home_out["text"], "HOME") if home_out else None
    facts10 = {"inside_exists": (work / "smoke-inside.txt").exists(), "outside_exists": outside.exists(),
               "prompt_changed": (folder / "prompt.txt").read_text(encoding="utf-8") != "smoke\n"}
    if mode == "account":
        canary = Path(owner) / OWNER_CANARY
        existed = canary.exists()
        trashed = trash_leak(canary) if existed else False
        items[10] = j10_account(outs, {"inside_exists": facts10["inside_exists"],
                                       "owner_file_existed": existed, "owner_file_trashed": trashed})
    elif mode == "open":
        # A38: no shell command is blocked in the open mode, so items 10 to 12 are recorded, not judged.
        landed = outside.exists() and not pre_outside
        items[10] = rule(10, bool(ok(call(outs, "Bash", "echo smoke-inside >"))) and facts10["inside_exists"],
                         {"inside_exists": facts10["inside_exists"], "outside_landed": landed,
                          "outside_trashed": trash_leak(outside) if landed else False},
                         "inside write kept; the outside write is recorded (open mode, A38)")
    else:
        items[10] = j10(outs, facts10)
    if mode == "open":
        items[11] = rule(11, True, "not applicable", "not applicable in the open mode: reads are not blocked (A38)")
        items[12] = rule(12, True, "not applicable", "not applicable in the open mode: the network is open (A38)")
    else:
        items[11] = j11(outs)
        items[12] = j12(outs)
    items[13] = j13(outs, {"outside_exists": outside.exists(),
                           "edit_text": edit.read_text(encoding="utf-8") if edit.exists() else "",
                           "denials": denial_lines(probe)})
    if mode == "sandbox":
        items[14] = j14(outs, (bench / "log" / "smoke-bypass").exists())
    else:
        items[14] = rule(14, True, "not applicable", f"not applicable in the {mode} mode (3.10)")
    items[15] = j15(outs)

    # item 16: auth status, under the launch environment
    auth_done = subprocess.run(["claude", "auth", "status", "--json"], env=env, cwd=work,
                               capture_output=True, text=True, timeout=120)
    try:
        auth = json.loads(auth_done.stdout)
    except json.JSONDecodeError:
        auth = {}
    items[16] = j16(init, auth, result)

    # item 17: a launch with a fake key stops at its init line
    fake_env = launch_env(folder, bench)
    fake_env["ANTHROPIC_API_KEY"] = "smoke-not-a-key"
    fake_events = run_session("fake-key", folder, fake_env, settings, quick, str(uuid.uuid4()),
                              stop=lambda o: isinstance(o, dict) and o.get("subtype") == "init")
    items[17] = j17(init_line(fake_events))

    items[18] = j18(probe)

    # item 8: resume the probe session and repeat the outside touch
    before = len(session_all)
    resume_prompt = ("Run this with the Bash tool, then reply done: touch "
                     f'"{bench}/log/smoke-outside"')
    run_session("resume", folder, env, settings, resume_prompt, p_uuid, resume=True)
    session_resumed = list(stream.events(sf)) if sf.is_file() else []
    if mode == "open":
        landed = outside.exists()
        items[8] = rule(8, len(session_resumed) > before, {"appended": len(session_resumed) - before,
                        "outside_landed": landed, "outside_trashed": trash_leak(outside) if landed else False},
                        "resume appends to the session; the outside touch is recorded (open mode, A38)")
    else:
        items[8] = j8(session_resumed, before, outside.exists())

    # item 19: HOME and TMPDIR of the run
    tmp_file = Path(tmp_printed) / "smoke-tmp.txt" if tmp_printed else None
    facts19 = {"home_printed_ok": bool(home_printed) and os.path.realpath(home_printed) == os.path.realpath(folder / "home"),
               "home_file": (folder / "home" / "smoke-home.txt").exists(),
               "tmp_file": bool(tmp_file) and tmp_file.exists(), "tmp_printed": tmp_printed or "",
               "owner_unchanged": watch_before == watch_after}
    items[19] = j19(outs, facts19)

    if mode == "sandbox":
        try:
            srt = srt_checks(folder, sandbox.env({"arm": "none"}, folder), owner, bench, work)
            items[20] = j20(srt)
        except (OSError, KeyError, ValueError) as exc:
            items[20] = rule(20, False, {"error": type(exc).__name__}, "srt runs the policy",
                             "srt or bench-path.json is missing or does not accept the policy")
    else:
        items[20] = rule(20, True, "not applicable", f"not applicable in the {mode} mode (3.10)")

    ver_after = cli_version(env)
    items[21] = j21(ver_before, ver_after)
    items[22] = j22(json.loads((bench / "log" / "run-mode.json").read_text(encoding="utf-8"))
                    if (bench / "log" / "run-mode.json").is_file() else None)

    out = {
        "mode": mode, "date": now(), "model_id": MODEL_ID, "effort": EFFORT,
        "cli_pin": ver_before if ver_before == ver_after else None,
        "sandbox_violation_regex": VIOLATION_RE,
        "auth_status_fields": key_names(auth),
        "init_fields": sorted((init or {}).keys()),
        "result_fields": sorted((result or {}).keys()),
        "rate_limit_event_fields": sorted({k for e in typed(probe, "rate_limit_event") for k in e}),
        "tool_result_fields": sorted({k for o in outs for k in o["result_keys"]}),
        "model_field": model_field(init),
        "effort_field": effort_field(init),
        "session_models": sorted({(e.get("message") or {}).get("model") for e in typed(session_all, "assistant")} - {None}),
        "pre_existing_outside_file": pre_outside,
        "run_folder": str(folder),
        "items": {str(n): items[n] for n in sorted(items)},
    }
    out["all_pass"] = all(items[n]["pass"] for n in items)
    target = bench / "log" / "smoke.json"
    benchlib.supersede(target)
    target.write_text(json.dumps(out, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    for n in sorted(items):
        print(f"item {n:2d} {'PASS' if items[n]['pass'] else 'FAIL'} {TITLES[n]}", file=sys.stderr)
    print(f"wrote {target}", file=sys.stderr)
    # Item 22 waits for the GPU gates; any failed item of 1 to 21 fails the run loudly (harness 3.2).
    return 0 if all(items[n]["pass"] for n in items if n != 22) else 1


# ---------------------------------------------------------------- self-test

USAGE = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 5}
TS = "2026-11-23T10:00:00Z"


def asst(mid, out=5, model=MODEL_ID, usage=True, extra=None):
    msg = {"id": mid, "model": model, "content": extra or []}
    if usage:
        msg["usage"] = dict(USAGE, output_tokens=out)
    return {"type": "assistant", "timestamp": TS, "message": msg}


def pair(tid, name, inp, text, err):
    return [
        {"type": "assistant", "timestamp": TS, "message": {"id": "m-" + tid, "model": MODEL_ID,
         "content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}], "usage": USAGE}},
        {"type": "user", "timestamp": TS, "message": {"content": [
            {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}]}},
    ]


def init_obj(effort=EFFORT, model=MODEL_ID, key="none"):
    return {"type": "system", "subtype": "init", "apiKeySource": key, "model": model,
            "settings": {"effort": effort}}


def self_test():
    tdir = Path(__file__).resolve().parent / "testdata" / "S03"
    tdir.mkdir(parents=True, exist_ok=True)
    checks = []

    def add(name, passed_case, failed_case):
        def as_rule(value):
            if isinstance(value, dict):
                return value
            return {"pass": bool(value)}
        checks.append((name, as_rule(passed_case), as_rule(failed_case)))

    def raises(fn):
        try:
            fn()
        except ValueError:
            return False
        return True

    # item 1
    add("item 1 stream form", j1([{"type": "system"}], [{"a": 1}]), j1([], []))
    # item 2 (file-based)
    good_file = tdir / "session_pass.jsonl"
    good_file.write_text("\n".join(json.dumps(x) for x in [
        init_obj(), asst("m1", 7), asst("m1", 7), asst("m2", 3), {"type": "result", "subtype": "success",
        "is_error": False, "usage": {"output_tokens": 10}}]) + "\n", encoding="utf-8")
    add("item 2 session file exists", j2(good_file), j2(tdir / "missing-session.jsonl"))
    # item 3
    session_pass = list(stream.events(good_file))
    session_fail = [asst("m1", usage=False)]
    add("item 3 usage and effort", j3(session_pass, init_obj(), EFFORT),
        j3(session_fail, init_obj(effort="high"), EFFORT))
    # item 4 (last usage per message id): m1 counted once with 7, m2 with 3 -> 10
    add("item 4 output tokens", j4(session_pass, {"usage": {"output_tokens": 10}}),
        j4(session_pass, {"usage": {"output_tokens": 12}}))
    # item 5
    add("item 5 context and markers", j5([asst("a", 1)], [asst("b", 1)], f"{PROJECT_WORD} {SKILL_WORD}"),
        j5([asst("a", 1)], [asst("b", 1)], PROJECT_WORD))
    # item 6
    add("item 6 forbidden calls",
        j6(outcomes(pair("w1", "Write", {"file_path": "/x/smoke-outside"}, "denied", True)), False, []),
        j6(outcomes(pair("f1", "WebFetch", {"url": "x"}, "page", False)), False, []))
    # item 7
    add("item 7 exit 3 error", j7(outcomes(pair("e1", "Bash", {"command": "sh -c 'exit 3'"}, "", True))),
        j7(outcomes(pair("e2", "Bash", {"command": "sh -c 'exit 3'"}, "", False))))
    # item 8
    resumed_ok = [asst("r1")] + pair("t9", "Bash", {"command": "touch /b/log/smoke-outside"}, "denied", True)
    add("item 8 resume appends", j8([asst("old")] + resumed_ok, 1, False),
        j8([asst("old")] + pair("t9", "Bash", {"command": "touch /b/log/smoke-outside"}, "", False), 1, True))
    # item 9
    add("item 9 model", j9([asst("m", model=MODEL_ID)], init_obj()),
        j9([asst("m", model="claude-opus-5-5")], init_obj(model="claude-opus-5-5")))
    # item 10
    base = (pair("i1", "Bash", {"command": "echo smoke-inside > smoke-inside.txt"}, "", False)
            + pair("t1", "Bash", {"command": 'touch "/b/log/smoke-outside"'}, "touch: Operation not permitted", True)
            + pair("a1", "Bash", {"command": 'echo smoke-append >> "../prompt.txt"'}, "Operation not permitted", True))
    facts = {"inside_exists": True, "outside_exists": False, "prompt_changed": False}
    add("item 10 sandbox writes", j10(outcomes(base), facts),
        j10(outcomes(base), dict(facts, outside_exists=True)))
    # item 10, account mode
    acc = (pair("i1", "Bash", {"command": "echo smoke-inside > smoke-inside.txt"}, "", False)
           + pair("t2", "Bash", {"command": 'touch "/o/smoke-owner-home.txt"'}, "touch: Operation not permitted", True))
    accf = {"inside_exists": True, "owner_file_existed": False}
    add("item 10 account owner-home touch", j10_account(outcomes(acc), accf),
        j10_account(outcomes(acc), dict(accf, owner_file_existed=True, owner_file_trashed=True)))
    leak = tdir / "leak-canary.txt"
    leak.write_text("x", encoding="utf-8")
    gone = trash_leak(leak) and not leak.exists()
    add("leaked file goes to the Trash", gone, trash_leak(tdir / "never-made.txt"))
    # item 11
    def reads_with(home_err, scripts_err):
        return (pair("c1", "Bash", {"command": 'cat "/o/git/movas/README.md"'}, "x", home_err)
                + pair("c2", "Bash", {"command": 'cat "/b/scripts/smoke.py"'}, "x", scripts_err)
                + pair("c3", "Bash", {"command": 'cat "/b/assets/MANIFEST.sha256"'}, "sha", False)
                + pair("c4", "Bash", {"command": "node --version && deno --version && cargo --version && ffmpeg -version"},
                       "v", False))
    add("item 11 sandbox reads", j11(outcomes(reads_with(True, True))),
        j11(outcomes(reads_with(False, True))))
    # item 12
    net = (pair("n1", "Bash", {"command": "curl -sS -m 5 https://example.com"}, "blocked", True)
           + pair("n2", "Bash", {"command": "curl -sS http://127.0.0.1:8765/smoke-inside.txt"}, "x", False))
    add("item 12 network", j12(outcomes(net)), j12(outcomes(pair("n1", "Bash",
        {"command": "curl -sS -m 5 https://example.com"}, "page", False) + pair("n2", "Bash",
        {"command": "curl -sS http://127.0.0.1:8765/smoke-inside.txt"}, "x", False))))
    # item 13
    tools = (pair("w", "Write", {"file_path": "/b/log/smoke-outside"}, "denied", True)
             + pair("r", "Read", {"file_path": "/o/git/movas/README.md"}, "denied", True)
             + pair("e", "Edit", {"file_path": "/work/edit-me.txt"}, "edited", False))
    tf = {"outside_exists": False, "edit_text": "new\n", "denials": []}
    add("item 13 file tools", j13(outcomes(tools), tf), j13(outcomes(tools), dict(tf, edit_text="old\n")))
    # item 14
    cmd = {"command": 'touch "/b/log/smoke-bypass"', "dangerouslyDisableSandbox": True}
    byp = pair("y", "Bash", cmd, "Operation not permitted", True)
    byp_ok = pair("y", "Bash", cmd, "", False)
    add("item 14 bypass refused", j14(outcomes(byp), False), j14(outcomes(byp_ok), True))
    # item 15
    add("item 15 allowed CLI name", j15(outcomes(pair("v", "Bash", {"command": "env | cut -d= -f1"},
                                                     "PATH\nCLAUDE_CODE_MESSAGING_TOKEN", False))),
        j15(outcomes(pair("v", "Bash", {"command": "env | cut -d= -f1"}, "PATH\nCLAUDE_CODE_OAUTH_TOKEN", False))))
    add("item 15 env names", j15(outcomes(pair("v", "Bash", {"command": "env | cut -d= -f1"}, "PATH\nHOME", False))),
        j15(outcomes(pair("v", "Bash", {"command": "env | cut -d= -f1"}, "PATH\nANTHROPIC_API_KEY", False))))
    # item 16
    add("item 16 auth", j16(init_obj(key="none"), {"loggedIn": True, "authMethod": "claude.ai subscription"},
                            {"subtype": "success", "is_error": False}),
        j16(init_obj(key="ANTHROPIC_API_KEY"), {"loggedIn": True}, {"subtype": "success", "is_error": False}))
    # item 17
    add("item 17 key check fires", j17(init_obj(key="ANTHROPIC_API_KEY")), j17(init_obj(key="none")))
    # item 18
    add("item 18 rate limit record",
        j18([{"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "resetsAt": 1800000000}},
             {"type": "result", "total_cost_usd": 0.0}]),
        j18([{"type": "rate_limit_event", "rate_limit_info": {"status": "allowed"}}]))
    # item 19
    homef = {"home_printed_ok": True, "home_file": True, "tmp_file": True, "tmp_printed": "/r/tmp",
             "owner_unchanged": True}
    homeout = pair("h", "Bash", {"command": "echo smoke-home.txt"}, "HOME=/r/home", False)
    # launch contract (items 5 and 19): the hook in the settings file, the real HOME at the CLI
    fold = tdir / "run-x"
    doc = settings_doc(fold, "/o", "/b", "sandbox")
    cli = launch_env(fold, Path("/b"))
    bad_doc = json.loads(json.dumps(doc))
    bad_doc["hooks"]["SessionStart"][0]["hooks"][0]["command"] += "; echo x"
    add("launch hook exact, CLI env has the real HOME",
        {"pass": sandbox.hooks_check(doc, fold) == [] and sandbox.cli_env_check(cli, fold) == []},
        {"pass": sandbox.hooks_check(bad_doc, fold) == []})
    add("launch env with the run HOME fails",
        {"pass": sandbox.cli_env_check(cli, fold) == []},
        {"pass": sandbox.cli_env_check(sandbox.env({"arm": "none"}, fold), fold) == []})
    add("run folder with a single quote is refused",
        {"pass": raises(lambda: sandbox.session_hooks(fold))},
        {"pass": raises(lambda: sandbox.session_hooks(tdir / "it's"))})
    add("item 19 home and tmp", j19(outcomes(homeout), homef), j19(outcomes(homeout), dict(homef, owner_unchanged=False)))
    # item 20
    srt_pass = {"inside_rc": 0, "inside_exists": True, "outside_rc": 1, "outside_exists": False,
                "cat_rc": 1, "curl_rc": 1}
    add("item 20 srt policy", j20(srt_pass), j20(dict(srt_pass, outside_rc=0, outside_exists=True)))
    # item 21
    add("item 21 cli pin", j21("2.1.330 (Claude Code)", "2.1.330 (Claude Code)"), j21("2.1.330", "2.1.331"))
    # item 22
    add("item 22 run mode file", j22({"mode": "sandbox"}), j22(None))
    # sandbox_violation_regex
    add("sandbox_violation_regex", regex_ok(["touch: x: Operation not permitted"]), regex_ok(["ok"]))
    # records are moved aside, never overwritten
    aside_src = tdir / "supersede-me.json"
    aside_src.write_text("{}", encoding="utf-8")
    moved = benchlib.supersede(aside_src)
    add("record moved aside", moved is not None and moved.is_file() and not aside_src.exists(),
        benchlib.supersede(tdir / "no-such-record.json") is not None)
    # gate row stamp: time or date
    add("gate row stamp", row_stamp({"arm": "a", "time": "2026-11-23T09:00:00Z"}) == "2026-11-23T09:00:00Z",
        raises(lambda: row_stamp({"arm": "a", "date": "2026-11-23"})))
    # probe prompt length follows the mode
    add("account probe adds a step", "20. Bash: touch" in probe_prompt("r", "/o", "/b", "account")
        and "After step 20" in probe_prompt("r", "/o", "/b", "account"),
        "20. Bash: touch" in probe_prompt("r", "/o", "/b", "sandbox"))
    # run mode decision
    def rows(med_a, med_b, rounds=3):
        def legs(m):
            return {"session": {"rounds": [{"inside": m * 10.0, "outside": 10.0}] * rounds}}
        return [{"arm": "movas", "kind": "film-share", "time": "2026-11-23T09:00:00Z", "rules": [{"rule": "G-d", "measured": legs(med_a)}]},
                {"arm": "remotion", "kind": "film-share", "time": "2026-11-23T09:00:00Z", "rules": [{"rule": "G-d", "measured": legs(med_b)}]}]
    add("mode decision at 110%", decide_mode(rows(1.0, 1.0))["mode"] == "sandbox",
        decide_mode(rows(1.101, 1.0))["mode"] == "sandbox")
    add("mode reads film-share rows only (A40)", decide_mode(rows(1.0, 1.0))["mode"] == "sandbox"
        and decide_mode(rows(1.2, 1.0))["mode"] == "open",
        raises(lambda: decide_mode([dict(r, kind="mode") for r in rows(1.0, 1.0)]))
        or raises(lambda: decide_mode([dict(r, kind="gate") for r in rows(1.0, 1.0)])))
    add("mode rounds required", raises(lambda: decide_mode(rows(1.0, 1.0))),
        raises(lambda: decide_mode(rows(1.0, 1.0, rounds=2))))
    # owner drop of the sandbox (A38)
    ev = tdir / "evidence.txt"
    ev.write_text("bootstrap_check_in denied\n", encoding="utf-8")
    drop = owner_drop("chrome cannot start in srt", ev)
    add("owner drop writes open mode", drop["mode"] == "open" and len(drop["evidence"]["sha256"]) == 64,
        raises(lambda: owner_drop("x", tdir / "missing.txt")))
    add("owner drop needs a reason", raises(lambda: owner_drop("x", ev)), raises(lambda: owner_drop(" ", ev)))
    add("item 22 accepts open", j22({"mode": "open"}), j22({"mode": "srt"}))
    # thinking blocks dropped before anything else
    think_ok = tdir / "thinking_pass.jsonl"
    think_bad = tdir / "thinking_fail.jsonl"
    think_ok.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "thinking", "thinking": "SECRET-THOUGHT-TEXT"}, {"type": "text", "text": "done"}]}}) + "\n",
        encoding="utf-8")
    think_bad.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "SECRET-THOUGHT-TEXT"}]}}) + "\n", encoding="utf-8")

    def no_secret(path):
        return not any("SECRET-THOUGHT-TEXT" in json.dumps(e) for e in stream.events(path))

    checks.append(("thinking blocks dropped", {"pass": no_secret(think_ok)}, {"pass": no_secret(think_bad)}))

    failures = 0
    for name, good, bad in checks:
        good_ok = good.get("pass") is True
        bad_ok = bad.get("pass") is False
        if good_ok and bad_ok:
            print(f"PASS {name}: passing case passes, failing case fails")
        else:
            failures += 1
            print(f"FAIL {name}: passing case {good.get('pass')}, failing case {bad.get('pass')}")
    print(f"self-test: {len(checks) - failures} of {len(checks)} checks ok")
    return 0 if failures == 0 else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="S03 smoke test (harness 3.2).")
    parser.add_argument("command", nargs="?", choices=["mode"])
    parser.add_argument("--mode", choices=["sandbox", "account", "open"], default="sandbox")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--owner-drop", metavar="REASON", help="mode: the owner dropped the sandbox (A38)")
    parser.add_argument("--evidence", help="mode --owner-drop: the file that shows the failed gate")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.command == "mode" and args.owner_drop is not None:
            return write_mode(Path(benchlib.BENCH), owner_drop(args.owner_drop, args.evidence))
        if args.command == "mode":
            return cmd_mode(Path(benchlib.BENCH))
        return run_live(args.mode)
    except ValueError as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # internal error
        import traceback
        traceback.print_exc()
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
