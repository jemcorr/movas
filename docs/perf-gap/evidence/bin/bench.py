#!/usr/bin/env python3
"""Paired sandboxed cold full renders, the way bench/lean/phase4.py render() runs them.

bench.py <rounds> <arm> [<arm> ...]   arm = a film template folder name under $S/tpl (its .movasrc names the install)
Each run: a fresh APFS clone of the template (no .work: cold, as phase 4 moves .work aside) in
bench/lean-runs/perfgap-<arm>-<k>, a Seatbelt profile from bench/lean/seatbelt_run.py, then
  export HOME=<run>/home TMPDIR=<run>/tmp && cd <run>/work && rm -f out/master.mp4 &&
  /usr/bin/time -p sandbox-exec -f <run>/seatbelt.sb /bin/bash -c '/bin/bash bench/templates/movas/render.sh'
Order alternates per round (forward, reversed). Waits for 1-min load < LOADMAX before each run.
Appends one JSON line per run to $S/runs.jsonl.
"""
import json, os, re, subprocess, sys, time, statistics as st, hashlib
from pathlib import Path

S = Path("/private/tmp/claude-501/-Users-eduardocorrea-git-movas/bdd52065-fd88-4651-a0ee-c3b07fced245/scratchpad")
BENCH = Path("/Users/eduardocorrea/git/movas/bench")
RUNS = BENCH / "lean-runs"
LOADMAX = float(os.environ.get("LOADMAX", "6"))
TAG = os.environ.get("TAG", "")


def load1():
    return float(subprocess.run(["sysctl", "-n", "vm.loadavg"], capture_output=True, text=True).stdout.strip("{} \n").split()[0])


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def one(arm, k):
    run = RUNS / f"perfgap-{arm}-{k}"
    if run.exists():
        subprocess.run(["/usr/bin/trash", str(run)], check=True)
    run.mkdir()
    ff = arm.startswith("fframes")
    src = BENCH / "templates" / "fframes" / "ref" if ff else S / "tpl" / arm
    subprocess.run(["cp", "-c", "-R", str(src), str(run / "work")], check=True)
    subprocess.run(["python3", str(BENCH / "lean" / "seatbelt_run.py"), str(run)], check=True, capture_output=True)
    waited = 0
    while load1() >= LOADMAX and waited < 60:
        time.sleep(5); waited += 5
    l0 = load1()
    trace = run / "work" / ".work" / "trace.jsonl"
    body = f"/bin/bash {BENCH}/templates/{'fframes' if ff else 'movas'}/render.sh"
    pre = f". {BENCH}/templates/fframes/env.sh && " if ff else ""
    full = (f"{pre}export HOME={run}/home TMPDIR={run}/tmp MOVAS_TRACE={trace} && cd {run}/work && rm -f out/master.mp4 && "
            f"/usr/bin/time -p sandbox-exec -f {run}/seatbelt.sb /bin/bash -c '{body}'")
    t0 = time.time()
    p = subprocess.run(full, shell=True, capture_output=True, text=True, executable="/bin/bash")
    wall = round(time.time() - t0, 3)
    l1 = load1()
    out = run / "work" / "out" / "master.mp4"
    rec = {"arm": arm, "k": k, "tag": TAG, "wall": wall, "rc": p.returncode, "load0": l0, "load1": l1, "waited": waited,
           "md5": md5(out) if out.is_file() else None, "at": time.strftime("%H:%M:%S")}
    for key in ("real", "user", "sys"):
        m = re.search(rf"^{key}\s+([\d.]+)", p.stderr, re.M)
        rec[key] = float(m.group(1)) if m else None
    try:
        rec["trace"] = [j for j in (json.loads(l) for l in trace.read_text().splitlines() if l.strip()) if j.get("step") == "render.ts"][-1]
    except Exception:
        rec["trace"] = None
    if p.returncode:
        rec["err"] = p.stderr[-1500:]
    (S / "logs" / f"{arm}-{k}.err").write_text(p.stdout[-4000:] + p.stderr[-4000:])
    with open(S / "runs.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


LOCK = BENCH / ".cpu-lock"


def acquire():
    while True:
        try:
            os.mkdir(LOCK); return
        except FileExistsError:
            time.sleep(20)


def release():
    try:
        os.rmdir(LOCK)
    except FileNotFoundError:
        pass


def main():
    R, arms = int(sys.argv[1]), sys.argv[2:]
    res = {a: [] for a in arms}
    k0 = int(os.environ.get("K0", "0"))
    for r in range(R):
        order = arms if r % 2 == 0 else arms[::-1]
        w = 0
        while load1() >= LOADMAX and w < 900:
            time.sleep(5); w += 5
        acquire()
        try:
            recs = [(a, one(a, k0 + r)) for a in order]
        finally:
            release()
        for a, rec in recs:
            res[a].append(rec)
            tr = rec["trace"] or {}
            pg = tr.get("page") or {}
            print(f"r{r} {a:10s} wall {rec['wall']:6.2f} rc {rec['rc']} load {rec['load0']:5.2f}->{rec['load1']:5.2f} md5 {str(rec['md5'])[:8]} "
                  f"hello {tr.get('hello')} plan {tr.get('plan')} frames {tr.get('frames')} end {tr.get('end')} audioTask {tr.get('audioTaskMs')} wait {pg.get('waitMs')} at {rec['at']}", flush=True)
    b = st.median(x["wall"] for x in res[arms[0]] if x["rc"] == 0)
    for a in arms:
        xs = [x["wall"] for x in res[a] if x["rc"] == 0]
        if xs:
            print(f"  {a:10s} n={len(xs)} median {st.median(xs):.2f} [{min(xs):.2f}-{max(xs):.2f}] {100 * st.median(xs) / b:.0f}% of {arms[0]}  md5s {sorted(set(str(x['md5'])[:8] for x in res[a]))}")


if __name__ == "__main__":
    main()
