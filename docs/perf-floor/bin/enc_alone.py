# x264 alone: encode the exact chunk files with the render's ffmpeg args, N at a time, in film order.
# usage: enc_alone.py N threads mode(file|pipe) [preset] [crf]
import json, os, subprocess, sys, time, threading
S = "/private/tmp/claude-501/-Users-eduardocorrea-git-movas/bdd52065-fd88-4651-a0ee-c3b07fced245/scratchpad/floor"
N, threads, mode = int(sys.argv[1]), sys.argv[2], sys.argv[3]
preset = sys.argv[4] if len(sys.argv) > 4 else "medium"; crf = sys.argv[5] if len(sys.argv) > 5 else "16"
ch = json.load(open(f"{S}/raw/chunks.json")); seen = set(); todo = []
for c in ch:
    if c["id"] in seen: continue
    seen.add(c["id"]); todo.append(c)
os.makedirs(f"{S}/encout", exist_ok=True)
def args(inp, out):
    return ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1080x1920", "-r", "30", "-i", inp, "-vf", "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv", "-c:v", "libx264", "-preset", preset, "-crf", crf, "-g", "30", "-keyint_min", "30", "-sc_threshold", "0", "-threads", threads, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-an", out]
for c in todo: open(f"{S}/raw/{c['from']:05d}.yuv", "rb").read()  # warm the page cache
running = {}; i = 0; t0 = time.time(); cpu_u = cpu_s = 0.0; spans = []
def feed(p, path):
    with open(path, "rb") as f:
        while True:
            b = f.read(3110400)
            if not b: break
            p.stdin.write(b)
    p.stdin.close()
while i < len(todo) or running:
    while i < len(todo) and len(running) < N:
        c = todo[i]; i += 1; path = f"{S}/raw/{c['from']:05d}.yuv"; out = f"{S}/encout/{c['from']:05d}.mp4"
        if mode == "file": p = subprocess.Popen(args(path, out))
        else:
            p = subprocess.Popen(args("-", out), stdin=subprocess.PIPE); threading.Thread(target=feed, args=(p, path), daemon=True).start()
        running[p.pid] = (c, time.time(), p)
    pid, st, ru = os.wait4(-1, 0)
    if pid in running:
        c, ts, _p = running.pop(pid); _p.returncode = 0; cpu_u += ru.ru_utime; cpu_s += ru.ru_stime; spans.append(time.time() - ts)
wall = time.time() - t0
print(json.dumps({"N": N, "threads": threads, "mode": mode, "preset": preset, "wall": round(wall, 3), "cpu_user": round(cpu_u, 2), "cpu_sys": round(cpu_s, 2), "chunk_wall_median": round(sorted(spans)[len(spans)//2], 3), "load": os.getloadavg()[0]}))
