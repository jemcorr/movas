# rounds.py <rounds> <shell> "label|args" ... : runs every variant once per round, order reversed on odd rounds.
import subprocess, sys, json, shlex
S = "/private/tmp/claude-501/-Users-eduardocorrea-git-movas/bdd52065-fd88-4651-a0ee-c3b07fced245/scratchpad/floor"
R, shell = int(sys.argv[1]), sys.argv[2]
vs = [v.split("|", 1) for v in sys.argv[3:]]
res = {l: [] for l, _ in vs}
for r in range(R):
    order = vs if r % 2 == 0 else vs[::-1]
    for label, a in order:
        env_extra = {}
        o = subprocess.run([f"{S}/bin/run.sh", label, shell, *shlex.split(a)], capture_output=True, text=True)
        if "IDLE-STARTED" in o.stdout: print("IDLE-STARTED: stopping"); sys.exit(99)
        try: rec = json.loads(o.stdout.strip().splitlines()[-1])
        except Exception: print("FAIL", label, o.stdout[-500:], o.stderr[-500:]); continue
        res[label].append(rec)
        p = rec["page"] or {}
        print(f"r{r} {label:14s} real {rec['real']:6.2f} frames {rec['ms']['frames']:5d} wait {p.get('waitMs')} load {rec['load']:5.2f} md5 {rec['md5'][:8]} conf {rec['conf']}", flush=True)
import statistics as st
print("summary (real s): median [min-max], share of first variant's median")
b = st.median(x["real"] for x in res[vs[0][0]])
for l, _ in vs:
    xs = [x["real"] for x in res[l]]
    if xs: print(f"  {l:14s} n={len(xs)} median {st.median(xs):.2f} [{min(xs):.2f}-{max(xs):.2f}] {100*st.median(xs)/b:.0f}%  md5s {sorted(set(x['md5'][:8] for x in res[l]))}")
