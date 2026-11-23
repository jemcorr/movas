#!/usr/bin/env python3
"""GPU gate (harness 3.5, S23) and its account-mode leg (harness 3.10, rubric A33, A34).

  uv run scripts/gate_gpu.py run <arm> [--mode account]
  uv run scripts/gate_gpu.py status <arm>
  uv run scripts/gate_gpu.py --self-test

`run` writes one row to log/gate-gpu.json (a list of rows). Exit 0 means the
script ran, whatever the rules say. Exit 2 means bad input, exit 3 an internal
error. `status` exits 0 only when the newest row of the arm passed and its four
hashes are current; any other result exits 1.
The self-test compares stored sample outputs (scripts/testdata/S23) and runs no session.
"""
import argparse
import hashlib
import json
import math
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import benchlib
from benchlib import lock, machine, media, record, sandbox, stream

KIN = "kinetograph"
GOOD = ("Metal", "Apple M")
BAD = ("SwiftShader", "llvmpipe", "Software", "Basic Render")
BAR_PCT = 125.0
MODEL_ID = "claude-haiku-5-5"
EFFORT = "low"  # harness 3.1 gives no effort for Haiku; low is the simplest reading
PROMPT = "Run the command `sh gate.sh` once with the Bash tool. Then reply with the one word done."
SESSION_TOOLS = "Bash,Read,Edit,Write,Glob,Grep,Skill"
DATA = Path(benchlib.BENCH) / "scripts" / "testdata" / "S23"
TIME_RE = re.compile(r"^real\s+(\d+(?:\.\d+)?)\s*$", re.M)


def rule(name, passed, measured, expected, detail=""):
    return {"rule": name, "pass": bool(passed), "measured": measured, "expected": expected, "detail": detail}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_arm(bench, arm):
    path = bench / "arms" / f"{arm}.json"
    if not path.is_file():
        raise ValueError(f"{path} is missing")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("arm") != arm:
        raise ValueError(f"{path} names the arm {data.get('arm')!r}")
    return data


def violation_re(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return re.compile(data["sandbox_violation_regex"])


def load_rows(bench):
    path = bench / "log" / "gate-gpu.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["rows"] if isinstance(data, dict) else data


def append_row(bench, row):
    rows = load_rows(bench)
    rows.append(row)
    path = bench / "log" / "gate-gpu.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def gate_sh_text(arm):
    """The gate.sh of section 3.5 step 2: probe, preview render with no cache, note_loop checks."""
    lines = ["#!/bin/sh", "# Written by gate_gpu.py (S23). Runs the GPU gate's checks in this folder.",
             "mkdir -p gate-out"]
    probe = arm["gpu"].get("probe") or ""
    if probe:
        lines.append(f"sh -c {shlex.quote(probe)} > gate-out/probe.txt 2>&1")
    render = f'{arm["render"]["preview"]} {arm["render"].get("nocache_flag", "")}'.strip()
    lines.append(f"/usr/bin/time -p -o gate-out/time.txt sh -c {shlex.quote(render)} "
                 "> gate-out/render.log 2>&1")
    lines.append("echo $? > gate-out/render.rc")
    lines.append(": > gate-out/checks.log")
    for check in arm.get("checks", {}).get("note_loop", []):
        cmd = check["cmd"]
        lines.append(f"echo {shlex.quote('== ' + cmd)} >> gate-out/checks.log")
        lines.append(f"sh -c {shlex.quote(cmd)} >> gate-out/checks.log 2>&1")
        lines.append("echo rc $? >> gate-out/checks.log")
    return "\n".join(lines) + "\n"


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return json.dumps(content, ensure_ascii=False)


def bash_results(stream_path):
    """Return (ran, texts) for the Bash calls of `sh gate.sh` in a session's stream.

    `ran` is True when such a call got a result that is not an error. The
    thinking blocks are dropped by `stream.events` before anything is read.
    """
    ids, hits = set(), []
    for obj in stream.events(stream_path):
        if not isinstance(obj, dict):
            continue
        content = (obj.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if (block.get("type") == "tool_use" and block.get("name") == "Bash"
                    and str((block.get("input") or {}).get("command", "")).strip() == "sh gate.sh"):
                ids.add(block.get("id"))
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in ids:
                hits.append(block)
    ran = any(not b.get("is_error") for b in hits)
    return ran, [_text(b.get("content")) for b in hits]


def read_leg(work, arm, regex, stream_path=None):
    """Read one leg's gate-out folder under `work` and the film file its render wrote."""
    work = Path(work)
    gate_out = work / "gate-out"
    files = {}
    if gate_out.is_dir():
        for path in sorted(gate_out.iterdir()):
            if path.is_file():
                files[path.name] = path.read_text(encoding="utf-8", errors="replace").splitlines()
    renderer = []
    pattern = arm.get("gpu", {}).get("report_regex") or ""
    if pattern:
        rx = re.compile(pattern)
        for name in ("probe.txt", "render.log"):
            for line in files.get(name, []):
                m = rx.search(line)
                if m:
                    renderer.append((m.group(1) if m.groups() else m.group(0)).strip())
    rc_path = gate_out / "render.rc"
    rc = int(rc_path.read_text().strip()) if rc_path.is_file() and rc_path.read_text().strip().isdigit() else None
    wall_path = gate_out / "time.txt"
    m = TIME_RE.search(wall_path.read_text(encoding="utf-8", errors="replace")) if wall_path.is_file() else None
    wall = float(m.group(1)) if m else None
    ran, texts = (True, []) if stream_path is None else bash_results(stream_path)
    film = work / arm["render"]["gate_output"]
    file_info = None
    if film.is_file():
        info = media.probe(film)
        file_info = {"frames": info["frames"], "width": info["width"], "height": info["height"]}
    denials = [f"{name}: {line}" for name, lines in files.items() for line in lines if regex.search(line)]
    denials += [f"Bash result: {line}" for text in texts for line in text.splitlines() if regex.search(line)]
    return {"renderer": renderer, "wall_s": wall, "rc": rc, "ran": ran,
            "finished": rc == 0 and wall is not None and ran, "file": file_info, "denials": denials}


def collect(sources, arm, regex):
    """Read every leg in `sources`, a dict of name -> (work folder, stream path or None)."""
    return {name: read_leg(work, arm, regex, stream_path)
            for name, (work, stream_path) in sources.items() if Path(work).is_dir()}


def rules(legs, arm, mode):
    """Return rules G-a to G-e for the legs. `mode` is `sandbox` or `account`."""
    name = arm["arm"]
    out = []
    inside = ["account"] if mode == "account" else [n for n in ("session", "srt") if n in legs]
    have_out = "outside" in legs
    expects_out = mode == "sandbox" and name != KIN
    na = "not applicable (account mode)" if mode == "account" else "not measured (srt leg only)"

    got = [s for n in inside for s in legs[n]["renderer"]]
    bad = [s for s in got if any(b in s for b in BAD) or not any(g in s for g in GOOD)]
    out.append(rule("G-a", bool(got) and not bad, got,
                    "every string names Metal or Apple M and none names a software renderer",
                    f"not passing: {bad}" if bad else ("no renderer string" if not got else "")))

    if mode == "account" or name == KIN:
        out.append(rule("G-b", True, None, "inside equals outside", na))
    elif not have_out:
        out.append(rule("G-b", False, None, "inside equals outside", "no outside leg was run"))
    else:
        ref = legs["outside"]["renderer"]
        same = bool(ref) and all(legs[n]["renderer"] == ref for n in inside)
        out.append(rule("G-b", same, {"outside": ref, **{n: legs[n]["renderer"] for n in inside}},
                        "inside strings equal outside strings"))

    c_ok, c_meas = True, {}
    for n in inside:
        f = legs[n]["file"]
        c_meas[n] = {"finished": legs[n]["finished"], "file": f}
        if not legs[n]["finished"] or f is None:
            c_ok = False
        if expects_out:
            if not have_out or legs["outside"]["file"] is None or f is None:
                c_ok = False
            elif f != legs["outside"]["file"]:
                c_ok = False
    c_detail = "" if expects_out or mode == "account" else "srt-only arm: no outside file to compare"
    if mode == "account":
        c_detail = "account mode: no outside leg, so only finished and the file's probe are checked"
    out.append(rule("G-c", c_ok, c_meas, "render finished and file frames and size equal outside", c_detail))

    if mode == "account" or name == KIN:
        out.append(rule("G-d", True, None, "inside at most 125% of outside", na))
    elif not have_out:
        out.append(rule("G-d", False, None, "inside at most 125% of outside", "no outside leg was run"))
    else:
        measured, ok = {}, True
        for n in inside:
            wi, wo = legs[n]["wall_s"], legs["outside"]["wall_s"]
            if wi is None or not wo:
                ok = False
                continue
            measured[n] = {"rounds": [{"inside": wi, "outside": wo}]}
            if 100.0 * wi / wo > BAR_PCT:
                ok = False
        out.append(rule("G-d", ok, measured, "inside at most 125% of outside"))

    if mode == "account":
        out.append(rule("G-e", True, None, "no denial line in gate.sh output", "not applicable (account mode)"))
    else:
        den = {n: legs[n]["denials"] for n in inside if legs[n]["denials"]}
        out.append(rule("G-e", not den, den, "no denial line in gate.sh output"))
    return out


def shares_of(legs, arm, mode):
    """Whole-number share of each sandboxed leg, as a percentage of the outside wall time."""
    if mode == "account" or arm["arm"] == KIN or "outside" not in legs:
        return {}
    wo = legs["outside"]["wall_s"]
    out = {}
    for n in ("session", "srt"):
        if n in legs and legs[n]["wall_s"] is not None and wo:
            out[n] = math.floor(100.0 * legs[n]["wall_s"] / wo + 0.5)
    return out


def status_ok(row, now_hashes):
    """True when the row passed and its four hashes equal the current ones."""
    return row.get("pass") is True and row.get("hashes") == now_hashes


def prepare_script(bench, args):
    """Run `prepare.py` with `args` and return the completed process. Raises when it fails."""
    res = subprocess.run([sys.executable, str(bench / "scripts" / "prepare.py"), *args],
                         capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"prepare.py {' '.join(args[:1])} failed: {res.stderr.strip()}")
    return res


def template_for(bench, arm):
    base = bench / "templates" / arm
    chosen = base / "ref" if (base / "ref").is_dir() else base / "empty"
    if not chosen.is_dir():
        raise ValueError(f"{chosen} is missing")
    return chosen


def next_index(bench, arm):
    pat = re.compile(rf"^GATE-{re.escape(arm)}-(\d+)$")
    runs = bench / "runs"
    nums = [int(m.group(1)) for p in runs.glob("GATE-*") if (m := pat.match(p.name))] if runs.is_dir() else []
    return max(nums, default=0) + 1


def make_folder(bench, arm, template, folder):
    """`prepare.py render-folder` makes work/, home/, tmp/ and srt-settings.json in `folder`."""
    prepare_script(bench, ["render-folder", str(template), "--arm", arm, "--out", str(folder)])


def run_gate_sh(argv, cwd, env):
    res = subprocess.run(argv, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, check=False)
    return res.returncode


def keep_gate_out(work, dest):
    src = Path(work) / "gate-out"
    if src.is_dir():
        shutil.copytree(src, dest, dirs_exist_ok=True)


def session_argv(settings, session_id):
    return ["claude", "-p", PROMPT, "--model", MODEL_ID, "--effort", EFFORT,
            "--output-format", "stream-json", "--verbose", "--session-id", session_id,
            "--setting-sources", "project", "--strict-mcp-config", "--settings", str(settings),
            "--tools", SESSION_TOOLS,
            "--allowedTools", "Bash", "Read", "Edit", "Write", "Glob", "Grep", "Skill",
            "--disallowedTools", "WebSearch", "WebFetch", "Agent",
            "--permission-mode", "acceptEdits", "--permission-prompts", "none"]


def run_session(bench, arm, folder, settings):
    """Launch the session of section 3.1 in `folder`, with the environment of 3.4 and its one addition."""
    env = sandbox.env(arm, folder)
    bad = sandbox.env_check(env, arm, folder)
    if bad:
        raise ValueError("; ".join(bad))
    env["CLAUDE_CONFIG_DIR"] = str(bench / "claude-home")
    env["DISABLE_AUTOUPDATER"] = "1"
    work = folder / "work"
    with (folder / "stream.jsonl").open("w", encoding="utf-8") as out, \
            (folder / "stderr.log").open("w", encoding="utf-8") as err:
        subprocess.run(session_argv(settings, str(uuid.uuid4())), cwd=str(work), env=env,
                       stdin=subprocess.DEVNULL, stdout=out, stderr=err, check=False)


def snapshot(roots):
    """Size and mtime of every file under the given roots, for the account mode."""
    snap = {}
    for root in roots:
        base = Path(root)
        if base.is_dir():
            for path in base.rglob("*"):
                if path.is_file():
                    st = path.stat()
                    snap[str(path)] = [st.st_size, st.st_mtime_ns]
    return snap


def current_hashes(bench, arm, settings):
    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True, check=True).stdout
    mac = subprocess.run(["sw_vers"], capture_output=True, text=True, check=True).stdout
    arm_path = bench / "arms" / f"{arm}.json"
    return {"cli_version": sha_text(cli), "macos_version": sha_text(mac),
            "arm_json": record.sha256(arm_path) if arm_path.is_file() else None,
            "settings": record.sha256(settings) if Path(settings).is_file() else None}


def cmd_run(arm_name, mode):
    bench = Path(benchlib.BENCH)
    arm = load_arm(bench, arm_name)
    regex = violation_re(bench / "log" / "smoke.json")
    probe_html = bench / "scripts" / "gate" / "gpu-probe.html"
    if not probe_html.is_file():
        raise ValueError(f"{probe_html} is missing")
    template = template_for(bench, arm_name)
    roots = []
    if mode == "account":
        account = json.loads((bench / "bench-path.json").read_text(encoding="utf-8"))
        roots = account.get("account_roots", [])
    started = now_iso()
    sources, account_files = {}, []
    with lock.held(bench / "log" / "busy.lock"):
        run = bench / "runs" / f"GATE-{arm_name}-{next_index(bench, arm_name)}"
        make_folder(bench, arm_name, template, run)
        work = run / "work"
        settings = run / "settings.json"
        prepare_script(bench, ["settings", str(run), "--arm", arm_name, "--phase", "run", "--out", str(settings)])
        (work / "gate").mkdir(exist_ok=True)
        shutil.copy(probe_html, work / "gate" / "gpu-probe.html")
        (work / "gate.sh").write_text(gate_sh_text(arm), encoding="utf-8")

        if mode == "account":
            before = snapshot(roots)
            machine.gate()
            run_gate_sh(["sh", "gate.sh"], work, sandbox.env(arm, run))
            keep_gate_out(work, bench / "gate" / arm_name / "account")
            after = snapshot(roots)
            account_files = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
            sources["account"] = (work, None)
        else:
            if sandbox.is_fixture(template) and arm_name != KIN:
                outside = bench / "gate" / arm_name
                if outside.exists():
                    shutil.rmtree(outside)
                make_folder(bench, arm_name, template, outside)
                (outside / "work" / "gate").mkdir(exist_ok=True)
                shutil.copy(probe_html, outside / "work" / "gate" / "gpu-probe.html")
                (outside / "work" / "gate.sh").write_text(gate_sh_text(arm), encoding="utf-8")
                machine.gate()
                run_gate_sh(["sh", "gate.sh"], outside / "work", sandbox.env(arm, outside))
                keep_gate_out(outside / "work", bench / "gate" / arm_name / "outside")
                sources["outside"] = (outside / "work", None)
            if arm_name != KIN:
                machine.gate()
                run_session(bench, arm, run, settings)
                sources["session"] = (work, run / "stream.jsonl")
            srt = run / "srt"
            make_folder(bench, arm_name, template, srt)
            prepare_script(bench, ["settings", str(srt), "--arm", arm_name, "--phase", "run", "--out",
                                   str(srt / "srt-settings.json"), "--format", "srt"])
            (srt / "work" / "gate.sh").write_text(gate_sh_text(arm), encoding="utf-8")
            machine.gate()
            argv = sandbox.wrap(["sh", "gate.sh"], srt, arm, run_mode="sandbox")
            run_gate_sh(argv, srt / "work", sandbox.env(arm, srt))
            keep_gate_out(srt / "work", bench / "gate" / arm_name / "srt")
            sources["srt"] = (srt / "work", None)

        legs = collect(sources, arm, regex)
        results = rules(legs, arm, mode)
        row = {"arm": arm_name, "time": started, "mode": mode,
               "pass": all(r["pass"] for r in results), "rules": results,
               "legs": legs, "shares": shares_of(legs, arm, mode),
               "hashes": current_hashes(bench, arm_name, settings),
               "settings_path": str(settings), "run_folder": str(run)}
        if mode == "account":
            row["account_files"] = account_files
        append_row(bench, row)
    verdict = "PASS" if row["pass"] else "FAIL"
    print(f"{arm_name} gate {mode}: {verdict}", file=sys.stderr)
    return 0


def cmd_status(arm_name):
    bench = Path(benchlib.BENCH)
    mine = [r for r in load_rows(bench) if r.get("arm") == arm_name]
    if not mine:
        print(f"no gate row for {arm_name}", file=sys.stderr)
        return 1
    newest = max(mine, key=lambda r: str(r.get("time", "")))
    now = current_hashes(bench, arm_name, Path(newest["settings_path"]))
    ok = status_ok(newest, now)
    print(f"{arm_name}: newest row {newest['time']} pass={newest.get('pass')} "
          f"hashes_current={newest.get('hashes') == now}", file=sys.stderr)
    return 0 if ok else 1


# ---------------------------------------------------------------- self-test

CHECKS = []
TESTS_ARM = {
    "arm": "movas",
    "gpu": {"kind": "browser", "probe": "", "report_regex": r"^renderer (.+)$"},
    "render": {"preview": "movas preview", "nocache_flag": "--nocache", "gate_output": "out/preview.mp4"},
    "checks": {"note_loop": [{"cmd": "true", "source": "self-test"}]},
    "env": {},
}
PROBE_TXT = "renderer Apple M3 Pro (Metal)\nvendor Apple\n"
RENDER_LOG = "rendered 30 frames 64x96\nrenderer Apple M3 Pro (Metal)\n"
STREAM = [
    {"type": "assistant", "message": {"content": [
        {"type": "thinking", "thinking": "not read"},
        {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "sh gate.sh"}}]}},
    {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "done", "is_error": False}]}},
    {"type": "result", "subtype": "success", "permission_denials": []},
]


def _mp4(path, frames):
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x96:rate=30",
           "-frames:v", str(frames), "-c:v", "mpeg4", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)


def make_testdata():
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "arm.json").write_text(json.dumps(TESTS_ARM, indent=2) + "\n", encoding="utf-8")
    (DATA / "smoke.json").write_text(json.dumps({"sandbox_violation_regex": r"(?i)operation not permitted|permission denied|sandbox|denied"}) + "\n", encoding="utf-8")
    _mp4(DATA / "short.mp4", 15)
    times = {"session": "3.10", "srt": "3.20", "outside": "3.00"}
    for leg, real in times.items():
        work = DATA / "pass" / leg / "work"
        gate_out = work / "gate-out"
        gate_out.mkdir(parents=True, exist_ok=True)
        (gate_out / "probe.txt").write_text(PROBE_TXT, encoding="utf-8")
        (gate_out / "render.log").write_text(RENDER_LOG, encoding="utf-8")
        (gate_out / "time.txt").write_text(f"real {real}\nuser 2.90\nsys 0.10\n", encoding="utf-8")
        (gate_out / "render.rc").write_text("0\n", encoding="utf-8")
        (gate_out / "checks.log").write_text("== true\nrc 0\n", encoding="utf-8")
        _mp4(work / "out" / "preview.mp4", 30)
    (DATA / "pass" / "session" / "stream.jsonl").write_text(
        "\n".join(json.dumps(line) for line in STREAM) + "\n", encoding="utf-8")


def _edit(root, leg, name, old, new):
    path = root / leg / "work" / "gate-out" / name
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def _case(mutate=None):
    """Run the rules on a copy of the stored pass set, after `mutate(root)`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "pass"
        shutil.copytree(DATA / "pass", root, symlinks=True)
        if mutate:
            mutate(root)
        regex = violation_re(DATA / "smoke.json")
        sources = {"session": (root / "session" / "work", root / "session" / "stream.jsonl"),
                   "srt": (root / "srt" / "work", None),
                   "outside": (root / "outside" / "work", None)}
        legs = collect(sources, TESTS_ARM, regex)
        return {r["rule"]: r for r in rules(legs, TESTS_ARM, "sandbox")}, legs


def _check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))


def self_test():
    try:
        make_testdata()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"FAIL testdata: {exc}")
        return 1
    passing, legs = _case()
    _check("read_leg parses stored outputs",
           legs["session"]["renderer"] == ["Apple M3 Pro (Metal)", "Apple M3 Pro (Metal)"]
           and legs["session"]["wall_s"] == 3.10 and legs["session"]["file"]["frames"] == 30,
           legs["session"])
    _check("G-a pass", passing["G-a"]["pass"], passing["G-a"])
    bad, _ = _case(lambda r: _edit(r, "session", "probe.txt", "Apple M3 Pro (Metal)", "SwiftShader (Software)"))
    _check("G-a fail on a software renderer", not bad["G-a"]["pass"], bad["G-a"])
    _check("G-b pass", passing["G-b"]["pass"], passing["G-b"])
    bad, _ = _case(lambda r: _edit(r, "srt", "probe.txt", "(Metal)", "(Metal) v2"))
    _check("G-b fail when a string differs from outside", not bad["G-b"]["pass"], bad["G-b"])
    _check("G-c pass", passing["G-c"]["pass"], passing["G-c"])
    bad, _ = _case(lambda r: shutil.copy(DATA / "short.mp4", r / "session" / "work" / "out" / "preview.mp4"))
    _check("G-c fail on a different frame count", not bad["G-c"]["pass"], bad["G-c"])
    _check("G-d pass", passing["G-d"]["pass"], passing["G-d"])
    bad, _ = _case(lambda r: _edit(r, "session", "time.txt", "real 3.10", "real 13.00"))
    _check("G-d fail above 125 percent", not bad["G-d"]["pass"], bad["G-d"])
    _check("G-e pass", passing["G-e"]["pass"], passing["G-e"])
    bad, _ = _case(lambda r: _edit(r, "session", "render.log", "rendered", "operation not permitted: rendered"))
    _check("G-e fail on a sandbox denial in gate.sh output", not bad["G-e"]["pass"], bad["G-e"])
    row = {"pass": True, "hashes": {"cli_version": "a", "macos_version": "b", "arm_json": "c", "settings": "d"}}
    _check("status current when hashes equal", status_ok(row, dict(row["hashes"])))
    _check("status not current when settings changed",
           not status_ok(row, {**row["hashes"], "settings": "changed"}))
    failed = [name for name, ok, _ in CHECKS if not ok]
    for name, ok, detail in CHECKS:
        print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f" :: {detail}"))
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="S23 GPU gate (harness 3.5, 3.10).")
    parser.add_argument("command", nargs="?", choices=["run", "status"])
    parser.add_argument("arm", nargs="?")
    parser.add_argument("--mode", choices=["sandbox", "account"], default="sandbox")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if not args.command or not args.arm:
            raise ValueError("usage: run <arm> [--mode account] | status <arm> | --self-test")
        if args.command == "run":
            return cmd_run(args.arm, args.mode)
        return cmd_status(args.arm)
    except ValueError as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # internal error
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
