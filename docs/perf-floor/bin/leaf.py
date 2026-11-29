# Self-time per function from a macOS `sample` call graph, per thread and in total.
import re, sys, collections
f = sys.argv[1]; top = int(sys.argv[2]) if len(sys.argv) > 2 else 15
lines = open(f).read().split("Call graph:")[1].split("Total number in stack")[0].splitlines()
rx = re.compile(r"^(\s*)[+!:| ]*\s*(\d+)\s+(.*)$")
stack = []; selfc = collections.Counter(); thread_tot = collections.Counter(); cur_thread = None
nodes = []
for l in lines:
    m = re.match(r"^([ +!:|]*)(\d+) (.*)$", l)
    if not m: continue
    depth = len(m.group(1)); cnt = int(m.group(2)); name = m.group(3)
    name = re.sub(r"\s+\[0x[0-9a-f]+\]$", "", name); name = re.sub(r"\s*\+ \d+$", "", name)
    name = re.sub(r"\(in ([^)]+)\) \+ \d+", r"(\1)", name)
    nodes.append((depth, cnt, name))
for i, (d, c, n) in enumerate(nodes):
    if n.startswith("Thread_"): cur_thread = n[:60]; thread_tot[cur_thread] += c
    ch = 0; j = i + 1
    while j < len(nodes) and nodes[j][0] > d:
        if nodes[j][0] == min(x[0] for x in nodes[i+1:j+1]) : pass
        j += 1
    # children: next nodes with depth == the first child's depth until depth <= d
    k = i + 1; cd = None
    while k < len(nodes) and nodes[k][0] > d:
        if cd is None: cd = nodes[k][0]
        if nodes[k][0] == cd: ch += nodes[k][1]
        k += 1
    s = c - ch
    if s > 0: selfc[(cur_thread, n)] += s
tot = sum(thread_tot.values())
print("threads:"); [print(f"  {c:6d} {t}") for t, c in thread_tot.most_common(8)]
agg = collections.Counter()
for (t, n), c in selfc.items(): agg[n] += c
print("self (all threads, incl. idle waits):")
for n, c in agg.most_common(top): print(f"  {c:6d} {n[:150]}")
print("per thread, top self:")
byt = collections.defaultdict(collections.Counter)
for (t, n), c in selfc.items(): byt[t][n] += c
for t, cnt in thread_tot.most_common():
    busy = sum(c for n, c in byt[t].items() if not any(w in n for w in ("__psynch_cvwait", "kevent", "mach_msg2_trap", "__workq_kernreturn", "__semwait_signal", "__ulock_wait", "__select", "__psynch_mutexwait")))
    if busy < 20: continue
    print(f" {t}: {cnt} samples, busy {busy}")
    for n, c in byt[t].most_common(6): print(f"     {c:6d} {n[:120]}")
