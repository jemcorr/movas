#!/usr/bin/env python3
"""Per-run telemetry from a lean run folder's stream.jsonl (cheap-notes prereg, docs/bench/cheap-notes-prereg.md).

Fields: dollars, input / cache-read / cache-write / output tokens, peak context, assistant turns, tool calls,
tool errors; wall split into model time (API), tool time (union of tool-call intervals) and the rest; tool time
and calls per command family; calls spent on a fault named in REPORT.md's FAULTS line; STATUS DONE or not.

A tool call's interval runs from the timestamp of the assistant event that carries its tool_use block to the
timestamp of the user event that carries its tool_result. Family time sums each call's own interval, so parallel
calls count in full in each family; tool_s is the union and never double counts.

Usage: telemetry.py <run folder>... [--json] [--dry]   (writes <run>/telemetry.json unless --dry)
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

# Command families, first match wins, checked in this order over the whole Bash command text.
FAMILIES = [
    ("purity", r"\./movas\s+purity\b"),
    ("render", r"\./movas\s+render\b|remotion\s+(render|still)\b|\b(hyperframes|framefields|givemotion|helios)\s+render\b"
               r"|npm\s+run\s+(render|frames)\b|cargo\s+run\b"),
    ("film", r"\./movas\s+film\b"),
    ("report", r"\./movas\s+report\b"),
    ("check", r"\./movas\s+(check|verify|doctor)\b"),
    ("look", r"\./movas\s+look\b"),
    ("do", r"\./movas\s+do\b|\./movas\s+undo\b"),
    ("brief", r"\./movas\s+(brief|help)\b"),
    ("tsc", r"\btsc\b"),
    ("lint", r"\beslint\b|npm\s+run\s+lint\b"),
    # Other arms' own checks (phase 1 and 3 baseline only; not a family of either arm of the cheap rerun).
    ("tool_check", r"\b(hyperframes|givemotion|framefields|fframes)\s+(check|lint|validate|inspect|snapshot|doctor|review"
                   r"|analyze|audio|measure|timeline|frame)\b|npm\s+run\s+check\b"),
    ("probe", r"\bff(mpeg|probe)\b"),
    ("wait", r"^\s*sleep\b"),
]
FILE_TOOLS = {"Read", "Edit", "Write", "MultiEdit", "NotebookEdit", "Glob", "Grep"}
# A fault named in FAULTS is matched by any of its distinctive words (>= 5 letters, not in this list, not in the
# card wording) found in a call's command or the first 4,000 characters of its result. Known signatures are added
# when the FAULTS line names their class. The analyst may override per run in <run>/faults.json, with a reason.
STOP = set("""about after again against all along also another because before being below between both cannot
change changed changes check checks could does doing done error errors every fault faults files first found frame
frames from have into known later line lines might none nothing notes other output point print printed reads
report run runs said same scene seems should shows since still than that their them then there these thing this
those through under until using were what when where which while with within without would
movas remotion render rendered renders final process start started fails failed cause whether lists directory
outside viewed unchecked unverified investigated tested looked command commands printed passes passed""".split())
SIGNATURES = {
    "purity": r"hashed \d+ frames but its manifest|FAIL purity|purity",
    "port": r"AddrInUse|os error 48|address already in use",
}


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def family(name, inp):
    if name in FILE_TOOLS:
        return "files"
    if name != "Bash":
        return "other"
    cmd = inp.get("command", "")
    for fam, pat in FAMILIES:
        if re.search(pat, cmd, re.M):
            return fam
    if re.match(r"\s*(cat|ls|grep|sed|head|tail|wc|perl|awk|find|diff|cp|mv|rm|mkdir|echo|printf|cd)\b", cmd):
        return "files"
    return "other"


def union(iv):
    tot, end = 0.0, None
    for a, b in sorted(iv):
        if end is None or a > end:
            tot += b - a
            end = b
        elif b > end:
            tot += b - end
            end = b
    return tot


def fault_matcher(run, faults_line, wording):
    over = run / "faults.json"
    if over.is_file():
        o = json.loads(over.read_text())
        return re.compile(o["pattern"], re.I) if o.get("pattern") else None
    if not faults_line or re.fullmatch(r"\s*none\.?\s*", faults_line, re.I):
        return None
    card = set(w.lower() for w in re.findall(r"[A-Za-z]{5,}", wording))
    words = {w.lower() for w in re.findall(r"[A-Za-z_]{5,}", faults_line)} - STOP - card
    pats = [re.escape(w) for w in sorted(words)]
    for key, sig in SIGNATURES.items():
        if re.search(key, faults_line, re.I):
            pats.append(sig)
    return re.compile("|".join(pats), re.I) if pats else None


def result_text(c):
    x = c.get("content")
    if isinstance(x, list):
        return " ".join(str(i.get("text", "")) for i in x if isinstance(i, dict))
    return str(x or "")


def telemetry(run: Path, wording=""):
    msgs, calls, res = {}, {}, None
    first_ts = None
    for line in (run / "stream.jsonl").read_text(errors="replace").splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        t = o.get("type")
        if t == "assistant":
            m = o["message"]
            u = m.get("usage", {})
            if u.get("output_tokens", 0) >= msgs.get(m["id"], {}).get("output_tokens", -1):
                msgs[m["id"]] = u
            when = ts(o["timestamp"]) if o.get("timestamp") else None
            first_ts = first_ts or when
            for c in m["content"]:
                if c.get("type") == "tool_use":
                    calls[c["id"]] = {"name": c["name"], "input": c.get("input") or {}, "start": when, "end": None,
                                      "error": False, "family": family(c["name"], c.get("input") or {}), "text": ""}
        elif t == "user" and isinstance(o["message"].get("content"), list):
            when = ts(o["timestamp"]) if o.get("timestamp") else None
            for c in o["message"]["content"]:
                if c.get("type") == "tool_result" and c.get("tool_use_id") in calls:
                    k = calls[c["tool_use_id"]]
                    k["end"], k["error"], k["text"] = when, bool(c.get("is_error")), result_text(c)[:4000]
        elif t == "result":
            res = o
    u = (res or {}).get("usage") or {}
    ctx = [v.get("input_tokens", 0) + v.get("cache_read_input_tokens", 0) + v.get("cache_creation_input_tokens", 0)
           for v in msgs.values()]
    iv = [(k["start"], k["end"]) for k in calls.values() if k["start"] and k["end"]]
    tool_s = union(iv)
    wall = int((run / "wall_s.txt").read_text()) if (run / "wall_s.txt").is_file() else None
    api_s = (res or {}).get("duration_api_ms", 0) / 1000
    fams = {}
    for k in calls.values():
        f = fams.setdefault(k["family"], {"calls": 0, "s": 0.0, "errors": 0})
        f["calls"] += 1
        f["errors"] += k["error"]
        if k["start"] and k["end"]:
            f["s"] += k["end"] - k["start"]
    for f in fams.values():
        f["s"] = round(f["s"], 1)
    rpt = run / "work" / "REPORT.md"
    head = rpt.read_text(errors="replace").splitlines()[:5] if rpt.is_file() else []
    field = lambda n: next((l.split(":", 1)[1].strip() for l in head if l.startswith(n + ":")), None)
    fm = fault_matcher(run, field("FAULTS"), wording)
    fcalls = [k for k in calls.values()
              if fm and (fm.search(json.dumps(k["input"])) or fm.search(k["text"]))]
    return {
        "run": run.name,
        "cost_usd": (res or {}).get("total_cost_usd"),
        "model": list(((res or {}).get("modelUsage") or {}).keys()),
        "input_tokens": u.get("input_tokens"),
        "cache_read_tokens": u.get("cache_read_input_tokens"),
        "cache_write_tokens": u.get("cache_creation_input_tokens"),
        "output_tokens": u.get("output_tokens") if u else sum(v.get("output_tokens", 0) for v in msgs.values()),
        "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"),
        "peak_context": max(ctx, default=0),
        "assistant_turns": len(msgs),
        "num_turns": (res or {}).get("num_turns"),
        "tool_calls": len(calls),
        "tool_errors": sum(k["error"] for k in calls.values()),
        "wall_s": wall,
        "session_s": round((res or {}).get("duration_ms", 0) / 1000, 1),
        "model_s": round(api_s, 1),
        "tool_s": round(tool_s, 1),
        "rest_s": round(wall - api_s - tool_s, 1) if wall is not None else None,
        "families": fams,
        "status": field("STATUS"),
        "said_done": bool(field("STATUS")) and field("STATUS").startswith("DONE"),
        "faults": field("FAULTS"),
        "fault_pattern": fm.pattern if fm else None,
        "fault_calls": len(fcalls),
        "fault_s": round(sum(k["end"] - k["start"] for k in fcalls if k["start"] and k["end"]), 1),
        "result_subtype": (res or {}).get("subtype"),
        "coverage": {  # what this transcript lacks, if anything
            "result_event": res is not None,
            "api_time": bool(res and "duration_api_ms" in res),
            "calls_untimed": sum(1 for k in calls.values() if not (k["start"] and k["end"])),
            "calls_without_result": sum(1 for k in calls.values() if k["end"] is None),
        },
        "cap_hit": "wall cap hit" in ((run / "stderr.log").read_text(errors="replace") if (run / "stderr.log").is_file() else ""),
    }


def card_wording(card):
    notes = (Path(__file__).resolve().parents[2] / "docs" / "bench" / "notes-engine.md").read_text()
    m = re.search(rf"```json note-{card}\n(.*?)```", notes, re.S)
    return json.loads(m.group(1))["wording"] if m else ""


if __name__ == "__main__":
    for d in (a for a in sys.argv[1:] if not a.startswith("--")):
        run = Path(d)
        t = telemetry(run, card_wording(run.name.split("-")[0]))
        if "--dry" not in sys.argv:
            (run / "telemetry.json").write_text(json.dumps(t, indent=1) + "\n")
        if "--json" in sys.argv:
            print(json.dumps(t, indent=1))
        else:
            fam = " ".join(f'{k}:{v["calls"]}/{v["s"]:.0f}s' for k, v in sorted(t["families"].items()))
            print(f'{t["run"]:22} ${t["cost_usd"] or 0:.3f} out {t["output_tokens"]} wall {t["wall_s"]} '
                  f'model {t["model_s"]} tool {t["tool_s"]} fault {t["fault_calls"]} | {fam}')
