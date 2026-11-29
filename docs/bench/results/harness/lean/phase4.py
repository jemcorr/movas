#!/usr/bin/env python3
"""Phase 4: render speed, one render at a time, n=3, arm order rotated per rep.

Per arm and rep, in lean-runs/P4-<arm>-<rep>: a fresh copy of templates/<arm>/ref, then four timed renders
with templates/<arm>/render.sh inside the run's Seatbelt profile (as lean/rerender.sh):
  full  render caches moved aside (movas .work, GiveMotion out/.gm-parts); build caches stay warm
  noop  the same film again
  n1    the source files the N1 rep-1 agent changed, copied over
  n3    N1 files restored from the reference, the N3 rep-1 agent's files copied over
Kinetograph renders copies of the Remotion and HyperFrames references (lean-runs/P4-kinetograph-<src>-<rep>).
Afterwards every output is compared (SSIM) with the film it should equal. Results: lean-runs/phase4.json
"""
import json
import shutil
import subprocess
import time
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1]
RUNS = BENCH / "lean-runs"
ARMS = "movas remotion hyperframes givemotion fframes revideo helios framefields".split()
COLD = {"movas": [".work"], "givemotion": ["out/.gm-parts"]}
SKIP = {"node_modules", "target", "out", ".work", "dist", ".gm-parts", "REPORT.md", "RETRO.md", ".hyperframes",
        "output", ".movas", "frames", "public"}
KIN = BENCH / "tools" / "kinetograph"
KIN_ENTRY = {"remotion": "src/index.ts", "hyperframes": "index.html"}


def changed_files(arm, card):
    ref, work = BENCH / "templates" / arm / "ref", RUNS / f"{card}-{arm}-1" / "work"
    out = []
    for p in work.rglob("*"):
        rel = p.relative_to(work)
        if any(part in SKIP for part in rel.parts) or not p.is_file() or p.is_symlink():
            continue
        q = ref / rel
        if not q.is_file() or q.read_bytes() != p.read_bytes():
            out.append(str(rel))
    return out


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def render(run, arm, label, cmd=None):
    """One timed render in the run's profile; output saved as out/<label>.mp4."""
    env_sh = BENCH / "templates" / arm / "env.sh"
    body = cmd or f"/bin/bash {BENCH}/templates/{arm}/render.sh"
    pre = f". {env_sh} && " if env_sh.is_file() else ""
    full = (f"{pre}export HOME={run}/home TMPDIR={run}/tmp && cd {run}/work && rm -f out/master.mp4 && "
            f"/usr/bin/time -p sandbox-exec -f {run}/seatbelt.sb /bin/bash -c '{body}'")
    t0 = time.time()
    p = sh(full, executable="/bin/bash")
    wall = round(time.time() - t0, 2)
    (run / f"render-{label}.log").write_text(p.stdout[-4000:] + p.stderr[-4000:])
    src = run / "work" / "out" / ("k.mp4" if cmd else "master.mp4")
    ok = p.returncode == 0 and src.is_file()
    if ok:
        shutil.move(src, run / "work" / "out" / f"{label}.mp4")
    print(f"{run.name:28} {label:5} rc={p.returncode} {wall:7.2f}s", flush=True)
    return {"label": label, "wall_s": wall, "rc": p.returncode, "ok": ok}


def prep(name, arm):
    run = RUNS / name
    if run.exists():
        run.rename(run.with_name(f"{name}.old-{int(time.time())}"))
    run.mkdir()
    subprocess.run(["cp", "-c", "-R", str(BENCH / "templates" / arm / "ref"), str(run / "work")], check=True)
    subprocess.run(["python3", str(BENCH / "lean" / "seatbelt_run.py"), str(run)], check=True, capture_output=True)
    return run


def overlay(run, arm, files, card):
    src = RUNS / f"{card}-{arm}-1" / "work" if card else BENCH / "templates" / arm / "ref"
    for rel in files:
        dst = run / "work" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if (src / rel).is_file():
            shutil.copy2(src / rel, dst)
        elif dst.exists():
            dst.rename(dst.with_name(dst.name + ".p4-aside"))


def arm_rep(arm, rep, diffs):
    run = prep(f"P4-{arm}-{rep}", arm)
    for rel in COLD.get(arm, []):
        p = run / "work" / rel
        if p.exists():
            p.rename(run / ("cold-aside-" + rel.replace("/", "_")))
    res = [render(run, arm, "full"), render(run, arm, "noop")]
    overlay(run, arm, diffs["N1"], "N1")
    res.append(render(run, arm, "n1"))
    overlay(run, arm, diffs["N1"], None)
    overlay(run, arm, diffs["N3"], "N3")
    res.append(render(run, arm, "n3"))
    return res


def kin_rep(src, rep):
    run = prep(f"P4-kinetograph-{src}-{rep}", src)
    cmd = f". {KIN}/env.sh && kinetograph render {KIN_ENTRY[src]} -o out/k.mp4"
    return [render(run, src, "full", cmd), render(run, src, "noop", cmd)]


def ssim(a, b):
    p = sh(f"ffmpeg -nostdin -v info -i '{a}' -i '{b}' -lavfi '[0:v][1:v]ssim' -f null - 2>&1 | grep -o 'All:[0-9.]*'")
    return float(p.stdout.strip().split(":")[1]) if p.stdout.strip() else None


def main():
    diffs = {a: {c: changed_files(a, c) for c in ("N1", "N3")} for a in ARMS}
    print(json.dumps(diffs, indent=1), flush=True)
    results = {"diffs": diffs, "runs": {}}
    for rep in (1, 2, 3):
        k = (rep - 1) * 3
        order = ARMS[k % 8:] + ARMS[:k % 8]
        for arm in order:
            results["runs"][f"{arm}-{rep}"] = arm_rep(arm, rep, diffs[arm])
        for src in ("remotion", "hyperframes"):
            results["runs"][f"kinetograph-{src}-{rep}"] = kin_rep(src, rep)
        (RUNS / "phase4.json").write_text(json.dumps(results, indent=1))
    # correctness of every output against the film it should equal
    for key, rs in results["runs"].items():
        name = f"P4-{key}"
        arm = key.split("-")[1] if key.startswith("kinetograph") else key.rsplit("-", 1)[0]
        want = {"full": BENCH / "templates" / arm / "ref" / "out" / "master.mp4",
                "noop": BENCH / "templates" / arm / "ref" / "out" / "master.mp4",
                "n1": RUNS / f"N1-{arm}-1" / "work" / "out" / "master.mp4",
                "n3": RUNS / f"N3-{arm}-1" / "work" / "out" / "master.mp4"}
        for r in rs:
            out = RUNS / name / "work" / "out" / f"{r['label']}.mp4"
            r["ssim"] = ssim(out, want[r["label"]]) if r["ok"] else None
    (RUNS / "phase4.json").write_text(json.dumps(results, indent=1))
    print("phase4 finished", flush=True)


if __name__ == "__main__":
    main()
