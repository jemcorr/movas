import json, sys, statistics as st
D = sys.argv[1]
prof = json.load(open(f"{D}/prof.json")); ev = prof["ev"]
t0 = float(open(f"{D}/t0").read()); t1 = float(open(f"{D}/t1").read())
o = prof["origin"] / 1000
def rel(ms): return ms / 1000 - t0
laps = {e["lap"]: rel(e["t"]) for e in ev if e["k"] == "lap"}
start = rel([e for e in ev if e["k"] == "start"][0]["t"])
print(f"script wall {t1-t0:.2f} s; render.ts start at {start:.2f} s")
for k, v in laps.items(): print(f"  lap {k:8s} {v:6.2f} s")
done = [rel(e["t"]) for e in ev if e["k"] == "done"]
arr = [rel(e["t"]) for e in ev if e["k"] == "arr"]; acks = [rel(e["t"]) for e in ev if e["k"] == "ack"]
print(f"frames: first arrival {arr[0]:.2f} last {arr[-1]:.2f} n={len(arr)}; page done msg {done[0] if done else None:.2f}")
q = sum(1 for e in ev if e["k"] == "qfull"); print(f"qfull events {q}")
ch = {}
for e in ev:
    if "ci" in e: ch.setdefault(e["ci"], {})[e["k"]] = rel(e["t"])
waits = [c["openGo"] - c["openReq"] for c in ch.values() if "openGo" in c]
print(f"chunks {len(ch)}; slot wait total {sum(waits):.2f} s, max {max(waits):.3f}, n>10ms {sum(1 for w in waits if w>0.01)}")
enc = [c["exit"] - c["closed"] for c in ch.values() if "exit" in c]
feed = [c["close"] - c["openGo"] for c in ch.values() if "close" in c]
print(f"per chunk: feed (open->close) median {st.median(feed):.3f} s; flush (stdin closed->exit) median {st.median(enc):.3f} max {max(enc):.3f}")
last_exit = max(c["exit"] for c in ch.values() if "exit" in c)
print(f"last encoder exit {last_exit:.2f}")
# ffmpeg wrapper
ff = [l.split(None, 6) for l in open(f"{D}/ff.log")]
encs = [x for x in ff if x[6].strip().endswith(".tmp.mp4")]
others = [x for x in ff if not x[6].strip().endswith(".tmp.mp4")]
cpu = sum(float(x[2]) + float(x[3]) for x in encs)
print(f"encoders n={len(encs)} CPU {cpu:.1f} s (user {sum(float(x[2]) for x in encs):.1f}, sys {sum(float(x[3]) for x in encs):.1f}); wall each median {st.median(float(x[1])-float(x[0]) for x in encs):.3f} s")
for x in others: print(f"  other ffmpeg {float(x[0])-t0:.2f}-{float(x[1])-t0:.2f} cpu {float(x[2])+float(x[3]):.2f} {x[6].strip()[-40:]}")
# concurrency of encoders over time
import bisect
evs = sorted([(float(x[0]) - t0, 1) for x in encs] + [(float(x[1]) - t0, -1) for x in encs])
cur = 0; area = 0; last = evs[0][0]; mx = 0
for tt, d in evs: area += cur * (tt - last); last = tt; cur += d; mx = max(mx, cur)
print(f"encoders alive: first start {evs[0][0]:.2f}, last end {evs[-1][0]:.2f}, mean alive {area/(evs[-1][0]-evs[0][0]):.2f}, max {mx}")
# cores
rows = [list(map(float, l.split())) for l in open(f"{D}/cores.txt")]
def busy(a, b):
    r = [x for x in rows if a <= x[0] - t0 <= b]
    if not r: return None
    E = sum(sum(x[1:7]) for x in r) / len(r); P = sum(sum(x[7:12]) for x in r) / len(r)
    return E, P, len(r)
fs, fe = laps.get("plan", 0), laps.get("frames", 0)
for name, a, b in [("before render.ts", 0, start), ("compile..plan", start, fs), ("frames phase", fs, fe), ("after frames", fe, t1 - t0)]:
    r = busy(a, b)
    if r: print(f"  cores busy {name:16s} {a:5.2f}-{b:5.2f}: E {r[0]:.2f}/6  P {r[1]:.2f}/5  (n={r[2]})")
# ps final cpu per process
last = {}
for l in open(f"{D}/ps.jsonl"):
    j = json.loads(l)
    for pid, ppid, c, cmd in j["rows"]: last[pid] = (c, cmd)
kinds = {}
for pid, (c, cmd) in last.items():
    k = "ffmpeg" if "ffmpeg" in cmd else "renderer" if "--type=renderer" in cmd else "gpu" if "--type=gpu" in cmd else "network" if "network.mojom" in cmd else "utility" if "--type=utility" in cmd else "browser" if "chrome-headless-shell" in cmd else "deno-render" if "render.ts" in cmd else "deno-cli" if "cli.ts" in cmd else "other"
    kinds.setdefault(k, []).append(c)
for k, v in sorted(kinds.items()): print(f"  ps last-sample CPU {k:12s} {sum(v):6.2f} s (n={len(v)})")
for l in prof.get("ps") or []: print("  psdone:", l[:150])
