#!/usr/bin/env python3
"""Per-run metrics from a lean run folder: wall, output tokens, peak context, turns, tool errors, master probe."""
import json, subprocess, sys
from pathlib import Path


def run_metrics(run: Path) -> dict:
    msgs, result, errors, tools = {}, None, 0, 0
    src = run / "stream.jsonl"
    if not src.is_file() or src.stat().st_size == 0:
        # Fallback: the CLI's own session transcript for this work folder.
        key = "-" + str((run / "work").resolve()).strip("/").replace("/", "-").replace("_", "-").replace(".", "-")
        cands = sorted((Path.home() / ".claude" / "projects" / key).glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
        src = cands[-1]
    for line in src.read_text().splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get("type") == "assistant":
            m = o["message"]
            u = m.get("usage", {})
            if u.get("output_tokens", 0) >= msgs.get(m["id"], {}).get("output_tokens", -1):
                msgs[m["id"]] = u
            tools += sum(1 for c in m["content"] if c.get("type") == "tool_use")
        elif o.get("type") == "user" and isinstance(o["message"].get("content"), list):
            errors += sum(1 for c in o["message"]["content"] if c.get("type") == "tool_result" and c.get("is_error"))
        elif o.get("type") == "result":
            result = o
    # Stream events carry partial usage; the final result event carries the session totals.
    out = sum(u.get("output_tokens", 0) for u in msgs.values()) if result is None else ((result.get("usage") or {}).get("output_tokens") or sum(u.get("output_tokens", 0) for u in msgs.values()))
    ctx = [u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
           for u in msgs.values()]
    work = run / "work"
    master = work / "out" / "master.mp4"
    probe = None
    if master.is_file():
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "stream=codec_type,codec_name,width,height,nb_frames,r_frame_rate,sample_rate",
                            "-of", "json", str(master)], capture_output=True, text=True)
        probe = json.loads(p.stdout or "{}").get("streams")
    report = (work / "REPORT.md").read_text().splitlines()[:5] if (work / "REPORT.md").is_file() else None
    return {
        "run": run.name,
        "wall_s": int((run / "wall_s.txt").read_text()) if (run / "wall_s.txt").is_file() else None,
        "output_tokens": out,
        "peak_context": max(ctx, default=0),
        "assistant_messages": len(msgs),
        "tool_calls": tools,
        "tool_errors": errors,
        "cost_usd": (result or {}).get("total_cost_usd"),
        "result_subtype": (result or {}).get("subtype"),
        "report": report,
        "master": probe,
    }


if __name__ == "__main__":
    for d in sys.argv[1:]:
        print(json.dumps(run_metrics(Path(d)), indent=1))
