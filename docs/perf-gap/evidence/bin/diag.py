#!/usr/bin/env python3
"""diag.py <arm> <k>: one sandboxed cold render as bench.py runs it, with MOVAS_TL / MOVAS_PROF timelines; prints the outer timeline."""
import json, subprocess, sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import bench as B
arm, k = sys.argv[1], int(sys.argv[2])
run = B.RUNS / f"perfgap-{arm}-{k}"
if run.exists(): subprocess.run(["/usr/bin/trash", str(run)], check=True)
run.mkdir(); subprocess.run(["cp", "-c", "-R", str(B.S / "tpl" / arm), str(run / "work")], check=True)
subprocess.run(["python3", str(B.BENCH / "lean" / "seatbelt_run.py"), str(run)], check=True, capture_output=True)
(run / "work" / ".work").mkdir()
import os
if os.environ.get("PRESEED"): subprocess.run(["cp", "-c", "-R", os.environ["PRESEED"], str(run / "work" / ".work" / "shell-profile-4871")], check=True)
tl, prof = run / "work" / ".work" / "tl.txt", run / "work" / ".work" / "prof.json"
body = f"/bin/bash {B.BENCH}/templates/movas/render.sh"
extra = f" MOVAS_SHELL_EXTRA='{os.environ['XFLAGS']}'" if os.environ.get("XFLAGS") else ""
ffw = f" PATH={B.S}/wrap:$PATH FFWRAP_LOG={run}/work/.work/ff.log" if os.environ.get("FFW") else ""
bands = f" MOVAS_BANDS={run}/work/.work/bands.json" if os.environ.get("BANDS") else ""
full = (f"export HOME={run}/home TMPDIR={run}/tmp MOVAS_TL={tl} MOVAS_PROF={prof}{bands}{ffw}{extra} && cd {run}/work && rm -f out/master.mp4 && "
        f"/usr/bin/time -p sandbox-exec -f {run}/seatbelt.sb /bin/bash -c '{body}'")
B.acquire()
try:
    samp = subprocess.Popen(["python3", str(B.S / "bin" / "cpusamp.py"), str(run / "cpu.json"), str(run), str(B.S / arm) + "/"]) if os.environ.get("CPU") else None
    cores = subprocess.Popen([str(B.S / "bin" / "cpusamp"), "100", "60"], stdout=open(run / "cores.txt", "w")) if os.environ.get("CORES") else None
    l0 = B.load1(); t0 = time.time() * 1000
    p = subprocess.run(full, shell=True, capture_output=True, text=True, executable="/bin/bash")
    t1 = time.time() * 1000
    if samp: samp.terminate(); samp.wait()
    if cores: cores.terminate(); cores.wait()
finally:
    B.release()
ev = [(0.0, "py.start")] + sorted((float(l.split()[0]) - t0, l.split()[1]) for l in tl.read_text().splitlines()) + [(t1 - t0, "py.end")]
md5 = B.md5(run / "work" / "out" / "master.mp4") if (run / "work" / "out" / "master.mp4").is_file() else None
print(f"load {l0} rc {p.returncode} md5 {md5}")
prev = 0
for t, k2 in ev:
    print(f"{t:8.1f}  +{t - prev:7.1f}  {k2}"); prev = t
print(p.stderr[-400:])

import re
m = {k: float(v) for k, v in re.findall(r"^(user|sys)\s+([\d.]+)", p.stderr, re.M)}
print("time user+sys", m)
if os.environ.get("CPU"):
    import json, collections
    d = json.load(open(run / "cpu.json")); agg = collections.defaultdict(float)
    for pid, (c, cmd) in d.items():
        k = ("ffmpeg-enc" if "libx264" in cmd else "ffmpeg-other") if "ffmpeg" in cmd else ("chrome-" + (re.search(r"--type=([a-z-]+)", cmd).group(1) + ("-" + re.search(r"--utility-sub-type=([\w.]+)", cmd).group(1) if "--utility-sub-type" in cmd else "") if "--type=" in cmd else "browser")) if "chrome-headless-shell" in cmd else ("deno-render" if "render.ts" in cmd else "deno-cli" if "cli.ts" in cmd else cmd[:40])
        agg[k] += c
    for k, v in sorted(agg.items(), key=lambda x: -x[1]): print(f"  {v:7.2f}  {k}")

if os.environ.get("CORES"):
    tlv = {k2: t for t, k2 in ev}
    a, b = t0 + tlv["rts.plan"], t0 + tlv["rts.frames"]
    rows = [list(map(float, l.split())) for l in open(run / "cores.txt") if l.strip()]
    rows = [r for r in rows if a <= r[0] * 1000 <= b]
    import statistics as st
    if rows:
        e = [sum(r[1:7]) for r in rows]; pc = [sum(r[7:12]) for r in rows]
        print(f"frames phase {len(rows)} samples: E cores busy {st.mean(e):.2f}/6, P cores busy {st.mean(pc):.2f}/5")

if os.environ.get("FFW"):
    L = [l.split(None, 6) for l in open(run / "work" / ".work" / "ff.log")]
    enc = [l for l in L if l[6].strip().endswith(".tmp.mp4")]; oth = [l for l in L if l not in enc]
    print(f"ffmpeg encoders n={len(enc)} cpu {sum(float(l[2]) + float(l[3]) for l in enc):.2f} (user {sum(float(l[2]) for l in enc):.2f}); other ffmpeg n={len(oth)} cpu {sum(float(l[2]) + float(l[3]) for l in oth):.2f}")
