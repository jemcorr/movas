#!/usr/bin/env python3
"""GPU gate (harness 3.5, S23) and its account-mode leg (harness 3.10, rubric A33, A34).

  uv run scripts/gate_gpu.py run <arm> [--mode account]
  uv run scripts/gate_gpu.py mode <arm>
  uv run scripts/gate_gpu.py status <arm>
  uv run scripts/gate_gpu.py --self-test

`run` writes one row of kind `gate` (one round) to log/gate-gpu.json (a list of
rows). `mode` writes one row of kind `mode`: the three time-paired rounds of
rubric A34, inside first in rounds 1 and 3 and outside first in round 2, each leg
under the lock and the machine gate. G-d reads the median of the rounds. The row
format is in docs/bench/integration-notes-B.md ("Gate rows"); `time` is the only
time key. Every leg's raw output stays under gate/<arm>/<stamp>/r<n>/<leg>/, and
nothing under gate/ is deleted on a re-gate. Exit 0 means the script ran, whatever
the rules say. Exit 2 means bad input (the disk gate included), exit 3 an internal
error. `status` exits 0 only when the newest row of the arm (any kind) passed and
its four hashes are current; any other result exits 1.
The self-test compares stored sample outputs (scripts/testdata/S23) and runs no session.
"""
import argparse
import hashlib
import json
import math
import re
import shlex
import shutil
import statistics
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
MODE_ROUNDS = 3
INSIDE_LEGS = ("session", "srt")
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


def stamp_of(time_text):
    """The folder name of a row's time: 2026-11-23T09:00:00Z -> 20261123T090000Z."""
    return time_text.replace("-", "").replace(":", "")


def round_order(n):
    """A34: inside first in rounds 1 and 3, outside first in round 2 (odd rounds inside first)."""
    return "inside-first" if n % 2 == 1 else "outside-first"


def preview_output(arm):
    """The preview file a render writes, relative to the project: arm `render.preview_output`."""
    render = arm.get("render") or {}
    value = render.get("preview_output")
    if not value:
        raise ValueError(f"arm {arm.get('arm')}: render.preview_output is missing (the file the preview writes)")
    return value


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
    """The gate.sh of section 3.5 step 2: probe, a discarded warm-up render (A39), the timed preview
    render with no cache, note_loop checks."""
    lines = ["#!/bin/sh", "# Written by gate_gpu.py (S23). Runs the GPU gate's checks in this folder.",
             "mkdir -p gate-out"]
    probe = arm["gpu"].get("probe") or ""
    if probe:
        lines.append(f"sh -c {shlex.quote(probe)} > gate-out/probe.txt 2>&1")
    render = f'{arm["render"]["preview"]} {arm["render"].get("nocache_flag", "")}'.strip()
    # A39: one discarded warm-up render first, the same command, so the timed render of every leg
    # starts with warm system caches (the first leg of a round paid a cold start in the 2026-11-23 gate).
    lines.append(f"sh -c {shlex.quote(render)} > gate-out/warmup.log 2>&1")
    lines.append("echo $? > gate-out/warmup.rc")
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
    film = work / preview_output(arm)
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


def _by_round(legs):
    """Return {round name: {leg: data}}. A dict of legs alone is round r1."""
    if legs and all(re.fullmatch(r"r\d+", k) for k in legs):
        return dict(sorted(legs.items(), key=lambda kv: int(kv[0][1:])))
    return {"r1": legs}


def _round_pct(wi, wo):
    return 100.0 * wi / wo


def rules(legs, arm, mode, orders=None):
    """Return rules G-a to G-e for the legs. `mode` is `sandbox` or `account`.

    `legs` is one round's {leg: data} or {"r1": {...}, "r2": {...}, ...}. G-a,
    G-b, G-c and G-e must hold in every round. G-d reads, per sandbox leg, the
    median of the round shares (A34; one round gives one share).
    """
    name = arm["arm"]
    rounds = _by_round(legs)
    orders = orders or {}
    out = []
    expects_out = mode == "sandbox" and name != KIN
    na = f"not applicable ({mode} mode)" if mode in sandbox.UNSANDBOXED else "not measured (srt leg only)"

    def inside_of(rl):
        return [mode] if mode in sandbox.UNSANDBOXED else [n for n in INSIDE_LEGS if n in rl]

    got, bad = [], []
    for rl in rounds.values():
        for n in inside_of(rl):
            got += rl[n]["renderer"]
    bad = [s for s in got if any(b in s for b in BAD) or not any(g in s for g in GOOD)]
    out.append(rule("G-a", bool(got) and not bad, got,
                    "every string names Metal or Apple M and none names a software renderer",
                    f"not passing: {bad}" if bad else ("no renderer string" if not got else "")))

    if mode in sandbox.UNSANDBOXED or name == KIN:
        out.append(rule("G-b", True, None, "inside equals outside", na))
    elif any("outside" not in rl for rl in rounds.values()):
        out.append(rule("G-b", False, None, "inside equals outside", "a round has no outside leg"))
    else:
        same, meas = True, {}
        for rn, rl in rounds.items():
            ref = rl["outside"]["renderer"]
            ok = bool(ref) and all(rl[n]["renderer"] == ref for n in inside_of(rl))
            same = same and ok
            meas[rn] = {"outside": ref, **{n: rl[n]["renderer"] for n in inside_of(rl)}}
        out.append(rule("G-b", same, meas if len(rounds) > 1 else meas["r1"], "inside strings equal outside strings"))

    c_ok, c_meas = True, {}
    for rn, rl in rounds.items():
        have_out = "outside" in rl
        for n in inside_of(rl):
            f = rl[n]["file"]
            c_meas.setdefault(rn, {})[n] = {"finished": rl[n]["finished"], "file": f}
            if not rl[n]["finished"] or f is None:
                c_ok = False
            if expects_out:
                if not have_out or rl["outside"]["file"] is None or f is None or f != rl["outside"]["file"]:
                    c_ok = False
    c_detail = "" if expects_out or mode in sandbox.UNSANDBOXED else "srt-only arm: no outside file to compare"
    if mode in sandbox.UNSANDBOXED:
        c_detail = f"{mode} mode: no outside leg, so only finished and the file's probe are checked"
    out.append(rule("G-c", c_ok, c_meas if len(rounds) > 1 else c_meas.get("r1", {}),
                    "render finished and file frames and size equal outside", c_detail))

    if mode in sandbox.UNSANDBOXED or name == KIN:
        out.append(rule("G-d", True, None, f"inside at most {BAR_PCT:g}% of outside", na))
    elif any("outside" not in rl for rl in rounds.values()):
        out.append(rule("G-d", False, None, f"inside at most {BAR_PCT:g}% of outside", "a round has no outside leg"))
    else:
        measured, ok = {}, True
        for n in INSIDE_LEGS:
            if not any(n in rl for rl in rounds.values()):
                continue
            rows, pcts = [], []
            for rn, rl in rounds.items():
                k = int(rn[1:])
                wi = rl[n]["wall_s"] if n in rl else None
                wo = rl["outside"]["wall_s"]
                rows.append({"round": k, "order": orders.get(rn, round_order(k)), "inside": wi, "outside": wo})
                if wi is None or not wo:
                    ok = False
                else:
                    pcts.append(_round_pct(wi, wo))
            med = statistics.median(pcts) if pcts and len(pcts) == len(rows) else None
            measured[n] = {"rounds": rows, "median_pct": med}
            if med is None or med > BAR_PCT:
                ok = False
        out.append(rule("G-d", ok, measured, f"inside at most {BAR_PCT:g}% of outside, median of the rounds"))

    if mode in sandbox.UNSANDBOXED:
        out.append(rule("G-e", True, None, "no denial line in gate.sh output", f"not applicable ({mode} mode)"))
    else:
        den = {}
        for rn, rl in rounds.items():
            for n in inside_of(rl):
                if rl[n]["denials"]:
                    den[n if len(rounds) == 1 else f"{rn}.{n}"] = rl[n]["denials"]
        out.append(rule("G-e", not den, den, "no denial line in gate.sh output"))
    return out


def shares_of(legs, arm, mode):
    """Whole-number share of each sandboxed leg: the median of its round shares, rounded half up."""
    if mode in sandbox.UNSANDBOXED or arm["arm"] == KIN:
        return {}
    gd = next(r for r in rules(legs, arm, mode) if r["rule"] == "G-d")
    out = {}
    for n, m in (gd["measured"] or {}).items():
        if m.get("median_pct") is not None:
            out[n] = math.floor(m["median_pct"] + 0.5)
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
    """Copy a leg's gate-out/ to `dest`, which must not exist yet (nothing is overwritten)."""
    src = Path(work) / "gate-out"
    if Path(dest).exists():
        raise FileExistsError(f"{dest} exists; a gate leg is never overwritten")
    if src.is_dir():
        shutil.copytree(src, dest)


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
    env = sandbox.cli_env(env)
    env["CLAUDE_CONFIG_DIR"] = str(bench / "claude-home")
    env["DISABLE_AUTOUPDATER"] = "1"
    work = folder / "work"
    with (folder / "stream.jsonl").open("w", encoding="utf-8") as out, \
            (folder / "stderr.log").open("w", encoding="utf-8") as err:
        subprocess.run(session_argv(settings, str(uuid.uuid4())), cwd=str(work), env=env,
                       stdin=subprocess.DEVNULL, stdout=out, stderr=err, check=False)


def account_roots():
    """Harness 3.10: the bench account's home folder and its system temp folder."""
    return [str(Path.home()), tempfile.gettempdir()]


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


def _gate(dest):
    """The machine gate before a leg; its state, samples included, goes to `dest` (never overwritten)."""
    state = machine.gate()
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    if Path(dest).exists():
        raise FileExistsError(f"{dest} exists")
    Path(dest).write_text(json.dumps(state, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return state


def _clone(bench, arm_name, arm, template, folder, probe_html, settings_format=None):
    """A clone with work/gate/gpu-probe.html and work/gate.sh (section 3.5 steps 1 and 2)."""
    make_folder(bench, arm_name, template, folder)
    (folder / "work" / "gate").mkdir(exist_ok=True)
    shutil.copy(probe_html, folder / "work" / "gate" / "gpu-probe.html")
    (folder / "work" / "gate.sh").write_text(gate_sh_text(arm), encoding="utf-8")
    if settings_format == "run":
        prepare_script(bench, ["settings", str(folder), "--arm", arm_name, "--phase", "run",
                               "--out", str(folder / "settings.json")])
    elif settings_format == "srt":
        prepare_script(bench, ["settings", str(folder), "--arm", arm_name, "--phase", "run", "--out",
                               str(folder / "srt-settings.json"), "--format", "srt"])


def cmd_gate(arm_name, mode, kind="gate"):
    """Run the gate: one round (`gate`) or the three paired rounds of A34 (`mode`). Writes one row."""
    bench = Path(benchlib.BENCH)
    arm = load_arm(bench, arm_name)
    preview_output(arm)
    if kind == "mode" and (mode != "sandbox" or arm_name == KIN):
        raise ValueError("`mode` measures the sandbox share: it needs the sandbox mode and an arm with an outside leg")
    regex = violation_re(bench / "log" / "smoke.json")
    probe_html = bench / "scripts" / "gate" / "gpu-probe.html"
    if not probe_html.is_file():
        raise ValueError(f"{probe_html} is missing")
    template = template_for(bench, arm_name)
    n_rounds = MODE_ROUNDS if kind == "mode" else 1
    started = now_iso()
    gate_root = bench / "gate" / arm_name / stamp_of(started)
    if gate_root.exists():
        raise ValueError(f"{gate_root} exists; wait one second and run again")
    legs, orders, account_files = {}, {}, []
    with lock.held(bench / "log" / "busy.lock"):
        run = bench / "runs" / f"GATE-{arm_name}-{next_index(bench, arm_name)}"
        run.mkdir(parents=True)
        settings = None
        for k in range(1, n_rounds + 1):
            rn = f"r{k}"
            order = round_order(k)
            orders[rn] = order
            rdir = gate_root / rn
            sources = {}
            if mode in sandbox.UNSANDBOXED:
                folder = run / rn
                _clone(bench, arm_name, arm, template, folder, probe_html, "run")
                settings = settings or folder / "settings.json"
                before = snapshot(account_roots()) if mode in sandbox.UNSANDBOXED else {}
                _gate(rdir / f"{mode}.machine.json")
                run_gate_sh(["sh", "gate.sh"], folder / "work", sandbox.env(arm, folder))
                keep_gate_out(folder / "work", rdir / mode)
                after = snapshot(account_roots()) if mode in sandbox.UNSANDBOXED else {}
                account_files += sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
                sources[mode] = (folder / "work", None)
            else:
                steps = []
                outside = rdir / "clone-outside"
                if sandbox.is_fixture(template) and arm_name != KIN:
                    _clone(bench, arm_name, arm, template, outside, probe_html)
                    steps.append("outside")
                session = run / rn
                if arm_name != KIN:
                    _clone(bench, arm_name, arm, template, session, probe_html, "run")
                    settings = settings or session / "settings.json"
                    steps.append("session")
                srt = run / f"{rn}-srt"
                _clone(bench, arm_name, arm, template, srt, probe_html, "srt")
                if settings is None:
                    prepare_script(bench, ["settings", str(srt), "--arm", arm_name, "--phase", "run",
                                           "--out", str(srt / "settings.json")])
                    settings = srt / "settings.json"
                steps.append("srt")
                if order == "outside-first":
                    steps.sort(key=lambda x: x != "outside")
                else:
                    steps.sort(key=lambda x: x == "outside")
                for leg in steps:
                    _gate(rdir / f"{leg}.machine.json")
                    if leg == "outside":
                        run_gate_sh(["sh", "gate.sh"], outside / "work", sandbox.env(arm, outside))
                        keep_gate_out(outside / "work", rdir / "outside")
                        sources["outside"] = (outside / "work", None)
                    elif leg == "session":
                        run_session(bench, arm, session, session / "settings.json")
                        keep_gate_out(session / "work", rdir / "session")
                        sources["session"] = (session / "work", session / "stream.jsonl")
                    else:
                        argv = sandbox.wrap(["sh", "gate.sh"], srt, arm, run_mode="sandbox")
                        run_gate_sh(argv, srt / "work", sandbox.env(arm, srt))
                        keep_gate_out(srt / "work", rdir / "srt")
                        sources["srt"] = (srt / "work", None)
            legs[rn] = collect(sources, arm, regex)
        results = rules(legs, arm, mode, orders)
        row = {"arm": arm_name, "time": started, "kind": kind, "mode": mode,
               "pass": all(r["pass"] for r in results), "rules": results,
               "legs": legs, "shares": shares_of(legs, arm, mode),
               "hashes": current_hashes(bench, arm_name, settings),
               "settings_path": str(settings), "run_folder": str(run), "gate_folder": str(gate_root)}
        if mode == "account":
            row["account_files"] = sorted(set(account_files))
        append_row(bench, row)
    verdict = "PASS" if row["pass"] else "FAIL"
    print(f"{arm_name} gate {kind} {mode}: {verdict} shares {row['shares']}", file=sys.stderr)
    return 0


FILM_TIMEOUT_S = 1800


def _film_leg(bench, arm, folder, inside, render):
    """One leg of a film-share round: machine gate, a discarded warm-up render, then the timed render
    (A39, A40). A timed render that A37 voids is kept and the leg is redone, at most VOID_REDO_MAX times."""
    argv = ["sh", "-c", render]
    if inside:
        argv = sandbox.wrap(argv, folder, arm, run_mode="sandbox")
    env = sandbox.env(arm, folder)
    work = folder / "work"
    voids = []
    for _ in range(machine.VOID_REDO_MAX):
        start = machine.gate()
        warm = machine.timed_run(argv, work, env, folder, name=f"warmup-{len(voids) + 1}", start_state=start,
                                 timeout=FILM_TIMEOUT_S)
        rec = machine.timed_run(argv, work, env, folder, name="render", start_state=machine.state(),
                                timeout=FILM_TIMEOUT_S)
        if not rec.get("foreign_over"):
            (folder / "render.json").write_text(json.dumps(rec, indent=2) + "\n")
            return {"wall_s": rec["wall_s"], "rc": rec["exit_code"], "user_s": rec["user_s"], "sys_s": rec["sys_s"],
                    "foreign_mean_cores": rec["foreign_mean_cores"], "warmup_wall_s": warm["wall_s"],
                    "warmup_rc": warm["exit_code"], "voids": voids, "argv": [str(a) for a in argv]}
        voids.append(machine.void_record(folder, "render", rec))
    raise RuntimeError(f"{folder}: {machine.VOID_REDO_MAX} timed renders in a row were void for foreign CPU")


def film_rule(rounds):
    """G-d for a film share (A40): every render rc 0 and the median inside/outside share at most
    125%. The one inside leg stands for both sandboxes, so `measured` names both."""
    ran = all(r["legs"][leg]["rc"] == 0 for r in rounds for leg in ("outside", "inside"))
    pcts = [100.0 * r["inside"] / r["outside"] for r in rounds]
    med = statistics.median(pcts)
    one = {"rounds": [{k: r[k] for k in ("round", "order", "inside", "outside")} for r in rounds], "median_pct": med}
    gd = rule("G-d", ran and med <= 125.0, {"session": one, "scripted": one},
              "every render rc 0; median share at most 125%",
              "A40: full-length preview, warm-up first (A39), one inside leg for both sandboxes (A38)")
    return gd, pcts, med


def cmd_film_share(arm_name, project):
    """Rubric A40: the run-mode share on a full-length preview of the arm's film project.

    Three paired rounds (A34 order), each with an outside leg and an inside leg under the bench
    Seatbelt profile (A38), each leg a warm-up and a timed no-cache preview render (A39), under the
    machine gate and the foreign-CPU rule (A37). The session leg runs under the same profile, so one
    inside leg stands for both. Appends a `film-share` row to log/gate-gpu.json.
    """
    import prepare  # noqa: PLC0415
    bench = Path(benchlib.BENCH)
    arm = load_arm(bench, arm_name)
    if sandbox.current() != "sandbox":
        raise ValueError("film-share measures the sandbox share: it needs the sandbox mode")
    project = Path(project).resolve()
    if not project.is_dir():
        raise ValueError(f"{project} is not a folder")
    entries, links = prepare.walk_entries(project)
    render = f'{arm["render"]["preview"]} {arm["render"].get("nocache_flag", "")}'.strip()
    started = now_iso()
    root = bench / "gate" / arm_name / (stamp_of(started) + "-film")
    rounds = []
    with lock.held(bench / "log" / "busy.lock"):
        for n in range(1, MODE_ROUNDS + 1):
            order = round_order(n)
            legs = {}
            for leg in ("outside", "inside"):
                make_folder(bench, arm_name, project, root / f"r{n}" / leg)
            for leg in (("inside", "outside") if order == "inside-first" else ("outside", "inside")):
                legs[leg] = _film_leg(bench, arm, root / f"r{n}" / leg, leg == "inside", render)
                print(f"film-share {arm_name} r{n} {leg}: {legs[leg]['wall_s']} s rc {legs[leg]['rc']}", file=sys.stderr)
            rounds.append({"round": n, "order": order, "inside": legs["inside"]["wall_s"],
                           "outside": legs["outside"]["wall_s"], "legs": legs})
    gd, pcts, med = film_rule(rounds)
    row = {"arm": arm_name, "time": started, "kind": "film-share", "mode": "sandbox", "pass": gd["pass"],
           "project": str(project), "project_tree_sha256": prepare.tree_hash(entries), "project_links": len(links),
           "command": render, "rounds": rounds, "gate_folder": str(root), "rules": [gd]}
    append_row(bench, row)
    print(f"{arm_name} film-share: {'PASS' if row['pass'] else 'FAIL'} median {med:.1f}% "
          f"(rounds {', '.join(f'{p:.1f}%' for p in pcts)})", file=sys.stderr)
    return 0 if row["pass"] else 1


def cmd_run(arm_name, mode):
    return cmd_gate(arm_name, mode, "gate")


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
    "render": {"preview": "movas preview", "nocache_flag": "--nocache", "preview_output": "out/preview.mp4"},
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
    def rounds_case(session_times):
        with tempfile.TemporaryDirectory() as tmp:
            legs = {}
            for k, t in enumerate(session_times, 1):
                root = Path(tmp) / f"r{k}"
                shutil.copytree(DATA / "pass", root, symlinks=True)
                _edit(root, "session", "time.txt", "real 3.10", f"real {t:.2f}")
                regex = violation_re(DATA / "smoke.json")
                legs[f"r{k}"] = collect({"session": (root / "session" / "work", root / "session" / "stream.jsonl"),
                                         "srt": (root / "srt" / "work", None),
                                         "outside": (root / "outside" / "work", None)}, TESTS_ARM, regex)
            return {r["rule"]: r for r in rules(legs, TESTS_ARM, "sandbox")}, shares_of(legs, TESTS_ARM, "sandbox")
    three, three_shares = rounds_case([3.10, 4.50, 3.20])
    gd = three["G-d"]["measured"]["session"]
    _check("A34 mode: median of three rounds passes with one round over the bar",
           three["G-d"]["pass"] and len(gd["rounds"]) == 3 and abs(gd["median_pct"] - 320 / 3) < 1e-9
           and [r["order"] for r in gd["rounds"]] == ["inside-first", "outside-first", "inside-first"]
           and three_shares == {"session": 107, "srt": 107}, (three["G-d"], three_shares))
    over, _ = rounds_case([3.90, 3.90, 3.00])
    _check("A34 mode: median over 125 percent fails", not over["G-d"]["pass"], over["G-d"])
    _check("round order alternates (A34)", [round_order(k) for k in (1, 2, 3)]
           == ["inside-first", "outside-first", "inside-first"])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "w"
        (work / "gate-out").mkdir(parents=True)
        (work / "gate-out" / "time.txt").write_text("real 1\n")
        keep_gate_out(work, Path(tmp) / "keep" / "r1" / "srt")
        try:
            keep_gate_out(work, Path(tmp) / "keep" / "r1" / "srt")
            refused = False
        except FileExistsError:
            refused = True
        _check("a kept leg is never overwritten (no rmtree on re-gate)",
               refused and (Path(tmp) / "keep" / "r1" / "srt" / "time.txt").is_file())
    _check("row folder stamp", stamp_of("2026-11-23T09:00:00Z") == "20261123T090000Z")
    try:
        preview_output({"arm": "x", "render": {"gate_output": "a.mp4"}})
        missing = False
    except ValueError:
        missing = True
    _check("preview_output pass and fail (no invented gate_output key)",
           missing and preview_output(TESTS_ARM) == "out/preview.mp4")
    row = {"pass": True, "hashes": {"cli_version": "a", "macos_version": "b", "arm_json": "c", "settings": "d"}}
    _check("status current when hashes equal", status_ok(row, dict(row["hashes"])))
    _check("status not current when settings changed",
           not status_ok(row, {**row["hashes"], "settings": "changed"}))
    def film_rounds(times, rc=0):
        return [{"round": n, "order": round_order(n), "inside": i, "outside": o,
                 "legs": {"inside": {"rc": rc}, "outside": {"rc": 0}}} for n, (i, o) in enumerate(times, 1)]
    gd, _, med = film_rule(film_rounds([(15.7, 15.0), (16.0, 15.1), (15.5, 15.2)]))
    _check("A40 film share: median of three passes and names both sandboxes",
           gd["pass"] and abs(med - 100 * 15.7 / 15.0) < 1e-9
           and gd["measured"]["session"] == gd["measured"]["scripted"], gd)
    gd, _, _ = film_rule(film_rounds([(20.0, 15.0), (19.5, 15.0), (15.0, 15.0)]))
    _check("A40 film share: median over 125 percent fails", not gd["pass"], gd)
    gd, _, _ = film_rule(film_rounds([(15.0, 15.0)] * 3, rc=1))
    _check("A40 film share: a failed render fails", not gd["pass"], gd)
    failed = [name for name, ok, _ in CHECKS if not ok]
    for name, ok, detail in CHECKS:
        print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f" :: {detail}"))
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="S23 GPU gate (harness 3.5, 3.10).")
    parser.add_argument("command", nargs="?", choices=["run", "mode", "status", "film-share"])
    parser.add_argument("arm", nargs="?")
    parser.add_argument("project", nargs="?", help="film-share: the arm's full-length film project (A40)")
    parser.add_argument("--mode", choices=["sandbox", "account", "open"], default="sandbox")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if not args.command or not args.arm:
            raise ValueError("usage: run <arm> [--mode account] | mode <arm> | status <arm> | --self-test")
        if args.command == "run":
            return cmd_run(args.arm, args.mode)
        if args.command == "mode":
            return cmd_gate(args.arm, "sandbox", "mode")
        if args.command == "film-share":
            if not args.project:
                raise ValueError("usage: film-share <arm> <project folder>")
            return cmd_film_share(args.arm, args.project)
        return cmd_status(args.arm)
    except machine.DiskLow as exc:
        print(f"bad input: disk gate: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # internal error
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
