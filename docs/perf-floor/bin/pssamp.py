# ps sampler: every 0.25 s, cumulative CPU of processes whose command matches any pattern. Writes JSON lines.
import subprocess, sys, time, json
out, pats, secs = sys.argv[1], sys.argv[2].split("|"), float(sys.argv[3])
t0 = time.time(); f = open(out, "w")
def cpu(s):
    p = s.split(":"); v = 0.0
    for x in p: v = v * 60 + float(x)
    return v
while time.time() - t0 < secs:
    o = subprocess.run(["ps", "-axo", "pid=,ppid=,time=,command="], capture_output=True, text=True).stdout
    rows = []
    for l in o.splitlines():
        if any(p in l for p in pats) and "pssamp" not in l:
            a = l.split(None, 3)
            rows.append([int(a[0]), int(a[1]), cpu(a[2]), a[3][:160]])
    f.write(json.dumps({"t": time.time(), "rows": rows}) + "\n"); f.flush()
    time.sleep(0.25)
