#!/usr/bin/env python3
"""cpusamp.py <out.json> <match>...: samples ps every 0.1 s until killed (SIGTERM) or 120 s; keeps the last cumulative CPU per pid
for processes whose command line contains any match string. Writes {pid: [cpu_s, command]} on exit."""
import json, signal, subprocess, sys, time
out, matches = sys.argv[1], sys.argv[2:]
seen = {}
def dump(*_):
    json.dump(seen, open(out, "w")); sys.exit(0)
signal.signal(signal.SIGTERM, dump)
def cpu(t):
    p = t.split(":"); s = 0.0
    for x in p: s = s * 60 + float(x)
    return s
t0 = time.time()
while time.time() - t0 < 120:
    o = subprocess.run(["ps", "-axo", "pid=,time=,command="], capture_output=True, text=True).stdout
    for l in o.splitlines():
        if any(m in l for m in matches):
            pid, tm, cmd = l.split(None, 2)
            seen[pid] = [cpu(tm), cmd[:2000]]
    time.sleep(0.1)
dump()
