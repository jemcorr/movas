"""Readers of a session's stream.jsonl. Thinking blocks are dropped before anything else."""
import json
import re
from datetime import datetime
from pathlib import Path

import benchlib

_DROP_BLOCKS = {"thinking", "redacted_thinking"}
_LIMIT_WORDS = {"session", "weekly", "opus", "sonnet"}
_LIMIT_TEXT = re.compile(r"You[’']ve hit your (\w+) limit")


def _drop_thinking(obj):
    """Remove every content block of a thinking type from a parsed line, in place."""
    if not isinstance(obj, dict):
        return obj
    holders = [obj]
    if isinstance(obj.get("message"), dict):
        holders.append(obj["message"])
    for holder in holders:
        content = holder.get("content")
        if isinstance(content, list):
            holder["content"] = [b for b in content
                                 if not (isinstance(b, dict) and b.get("type") in _DROP_BLOCKS)]
    return obj


def events(path):
    """Yield each parsed line of `path` with thinking content blocks dropped."""
    with Path(path).open(encoding="utf-8") as fh:
        for number, raw in enumerate(fh, 1):
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} line {number} is not JSON") from exc
            yield _drop_thinking(obj)


def init(path):
    """Return the first `system` line with subtype `init`, or None."""
    for obj in events(path):
        if isinstance(obj, dict) and obj.get("type") == "system" and obj.get("subtype") == "init":
            return obj
    return None


def _texts(node):
    """Collect every string inside a parsed value, skipping thinking blocks."""
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [t for item in node for t in _texts(item)]
    if isinstance(node, dict):
        if node.get("type") in _DROP_BLOCKS:
            return []
        return [t for value in node.values() for t in _texts(value)]
    return []


def limit_sign(obj):
    """Return the limit a line or text reports, or None.

    `rejected` for a `rate_limit_event` whose status is `rejected`. For a
    parsed line or a plain text, `session`, `weekly`, `opus` or `sonnet` when
    its text holds `You've hit your <word> limit` with that word.
    """
    if isinstance(obj, dict):
        info = obj.get("rate_limit_info") or {}
        if obj.get("type") == "rate_limit_event" and info.get("status") == "rejected":
            return "rejected"
        text = " ".join(_texts(obj))
    else:
        text = str(obj)
    m = _LIMIT_TEXT.search(text)
    if m and m.group(1).lower() in _LIMIT_WORDS:
        return m.group(1).lower()
    return None


def denials(path):
    """Return the permission denials of `path`, in order.

    These are each `system` line with subtype `permission_denied`, and each
    entry of the `permission_denials` of the `result` line.
    """
    out = []
    for obj in events(path):
        if not isinstance(obj, dict):
            continue
        if obj.get("type") == "system" and obj.get("subtype") == "permission_denied":
            out.append(obj)
        elif obj.get("type") == "result":
            out.extend(obj.get("permission_denials") or [])
    return out


def _stamp(value):
    """Parse an ISO 8601 timestamp, with a trailing Z read as UTC."""
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def retry_ms(path, until=None):
    """Return the sum of `retry_delay_ms` over the `api_retry` lines up to `until`.

    `until` is an ISO 8601 timestamp, compared with each line's `timestamp`.
    Lines without a timestamp count only when `until` is None.
    """
    limit = None if until is None else (until if isinstance(until, datetime) else _stamp(until))
    total = 0
    for obj in events(path):
        if not isinstance(obj, dict) or obj.get("subtype") != "api_retry":
            continue
        if limit is not None:
            if obj.get("timestamp") is None or _stamp(obj["timestamp"]) > limit:
                continue
        total += obj.get("retry_delay_ms") or 0
    return total


def reported(path):
    """Return `{model, effort}` that the `init` line of `path` reports, or None.

    The field names come from `log/smoke.json`: its `model_field` and
    `effort_field` keys, each a dotted path into the `init` line.
    """
    smoke = json.loads((Path(benchlib.BENCH) / "log" / "smoke.json").read_text(encoding="utf-8"))
    line = init(path)
    if line is None:
        return None

    def pick(dotted):
        node = line
        for part in dotted.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return node

    return {"model": pick(smoke["model_field"]), "effort": pick(smoke["effort_field"])}


# ---------------------------------------------------------------- the hand-back (rubric A18; S05 and S07)

_REDIRECT = r"(?:>>?|\btee\b(?:\s+-a)?|\b(?:cp|mv)\s+(?:-\S+\s+)*\S+)\s*[\"']?(?:[^\s\"'<>|;&]*/)?{name}(?=[\s\"'<>|;&)]|$)"


def writes_file(block, name):
    """True when a tool_use block writes the file `name` (a base name such as REPORT.md).

    A file tool (`Write`, `Edit`, `MultiEdit`, `NotebookEdit`) counts when its
    path's last part is `name`. A Bash command counts when it redirects into
    the file (`>`, `>>`), sends it through `tee`, or copies or moves a file
    onto it. S05 and S07 both call this, so they agree on the hand-back.
    """
    if not isinstance(block, dict):
        return False
    tool = block.get("name")
    inp = block.get("input") or {}
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        return path.replace("\\", "/").rsplit("/", 1)[-1] == name
    if tool == "Bash":
        command = str(inp.get("command") or "")
        return re.search(_REDIRECT.format(name=re.escape(name)), command) is not None
    return False


def writes_report(block):
    """True when a tool_use block writes REPORT.md (the hand-back call of rubric A18)."""
    return writes_file(block, "REPORT.md")


def _self_test():
    """Pass and fail cases of the hand-back test. Returns the exit code."""
    import sys
    passing = [
        {"name": "Write", "input": {"file_path": "/x/work/REPORT.md"}},
        {"name": "Edit", "input": {"file_path": "REPORT.md"}},
        {"name": "MultiEdit", "input": {"file_path": "./REPORT.md"}},
        {"name": "Bash", "input": {"command": "cat > REPORT.md <<'EOF'\nSTATUS: DONE\nEOF"}},
        {"name": "Bash", "input": {"command": "printf 'x' >> ./REPORT.md"}},
        {"name": "Bash", "input": {"command": "echo x | tee REPORT.md"}},
        {"name": "Bash", "input": {"command": "cp /tmp/r.md REPORT.md"}},
    ]
    failing = [
        {"name": "Read", "input": {"file_path": "REPORT.md"}},
        {"name": "Write", "input": {"file_path": "REPORT.md.bak"}},
        {"name": "Bash", "input": {"command": "cat REPORT.md"}},
        {"name": "Bash", "input": {"command": "grep x REPORT.md > out.txt"}},
        {"name": "Bash", "input": {"command": "echo hi > OLD-REPORT.md"}},
    ]
    results = [writes_report(b) for b in passing] + [not writes_report(b) for b in failing]
    for block, ok in zip(passing + failing, results):
        print(f"{'ok  ' if ok else 'FAIL'} {block['name']}: {block['input']}")
    print(f"stream self-test: {sum(results)} of {len(results)} ok")
    return 0 if all(results) else 1


if __name__ == "__main__":
    import sys as _sys
    _sys.exit(_self_test())
