#!/usr/bin/env python3
"""./movas purity: checks that a frame draws the same whatever the render started with.

The chunk cache serves a frame drawn in one render to every later render. That is only safe when a frame's pixels depend on
its display list alone, not on what the page drew before it (GL state, a bake, an image load). A note render can start at any
chunk, on a fresh page, so a frame whose pixels depend on its history poisons the cache with frames a full render never draws.

This check renders the whole film once, in order, as the reference. Then it renders one fresh page per scene: each page draws
its scene's first chunk first, then a seeded random share of the other chunks in a random order. The pages split the film, so
every chunk is drawn once more, on a fresh page and after a history the forward order never gives it; every scene start is
drawn first on a page of its own. The raw frames' hashes, taken before any encoder, are compared with the reference.

Renders oscillate a little: now and then one frame draws differently from one run to the next. So a scene with at most
--noise frames that differ (default 2) is reported as noise and passes; a state leak shows as a run of frames (the avatar
flip it was written for was 462 of 465). Exit 1 on any defect. --seed picks the split and the order (printed; a new one each
run unless given), so a leak that only some orders show can pass one run and fail the next. --scenes=s03,s07 starts fresh
pages only at those scenes; the pages still split the whole film. Renders hash raw frames with no encoder (--hashonly), at
--scale (default 0.5), --jobs at a time (default 3), each lane in a work folder of its own. It touches neither the film's
cache nor its outputs.

A PASS is remembered by a key over every input that can change a pixel: the film folder's film/, the tool's programs/ and
runtime/, render.sh, tool/*.ts (the compiler), the public folder's, the shell's and three.js's file sizes and times, and --scale, --noise and
--scenes. A rerun with the same key prints the remembered PASS at once; --again runs it anyway, with a new seed.
"""
import argparse
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
MOVAS = os.path.dirname(HERE)
FILM = os.environ.get("MOVAS_FILM") or MOVAS  # the film's root, which the launcher names
WORK = os.environ.get("MOVAS_WORK") or os.path.join(FILM, ".work")
PUBLIC = os.environ.get("MOVAS_PUBLIC") or sys.exit("MOVAS_PUBLIC is not set. Add MOVAS_PUBLIC=<folder holding fonts/ and sfx/> to .movasrc.")
PORT = os.environ.get("MOVAS_PORT") or "3517"


def tree_files(root):
    for d, subs, files in os.walk(root):
        subs[:] = sorted(x for x in subs if not x.startswith("."))
        for f in sorted(files):
            if f != ".DS_Store":
                yield os.path.join(d, f)


def input_key(a):
    """sha256 over the inputs that can change a frame. Contents for the film and the tool, size and time for public media."""
    h = hashlib.sha256()
    for root in (os.path.join(FILM, "film"), os.path.join(MOVAS, "programs"), os.path.join(MOVAS, "runtime")):
        for f in tree_files(root):
            h.update(os.path.relpath(f, FILM if f.startswith(FILM) else MOVAS).encode() + b"\0")
            with open(f, "rb") as fh:
                h.update(hashlib.sha256(fh.read()).digest())
    for f in [os.path.join(MOVAS, "render.sh"), *(os.path.join(MOVAS, "tool", x) for x in sorted(os.listdir(os.path.join(MOVAS, "tool"))) if x.endswith(".ts"))]:
        with open(f, "rb") as fh:
            h.update(os.path.basename(f).encode() + b"\0" + hashlib.sha256(fh.read()).digest())
    # The shell and three.js are pinned builds; their size and time stand for their contents.
    for root in (os.environ.get("MOVAS_SHELL"), os.environ.get("MOVAS_THREE")):
        for f in ([root] if root and os.path.isfile(root) else tree_files(root) if root else []):
            st = os.stat(f)
            h.update(f"{f}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
    for f in tree_files(PUBLIC):
        st = os.stat(f)
        h.update(f"{os.path.relpath(f, PUBLIC)}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
    h.update(json.dumps([os.environ.get("MOVAS_SHELL"), os.environ.get("MOVAS_THREE"), a.scale, a.noise, a.scenes]).encode())
    return h.hexdigest()


def scenes():
    """{scene id: start frame}, from the compiler, so the ids and frames are the render's own."""
    src = (f"import {{ loadFilm, solve }} from {json.dumps('file://' + os.path.join(MOVAS, 'tool', 'movas.ts'))};"
           f"const s: any = solve(await loadFilm({json.dumps(os.path.join(FILM, 'film'))}), {json.dumps(PUBLIC)});"
           "console.log(JSON.stringify(s.scenes.map((x: any) => [x.id, x.startFrame])));")
    p = subprocess.run(["deno", "eval", "--no-prompt", src], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"purity: the score did not compile:\n{p.stderr[-2000:]}")
    return dict(json.loads(p.stdout.strip().splitlines()[-1]))


def render(dir, tag, flags, port, scale):
    """One --hashonly --nocache render into dir. Returns {frame: raw-frame hash} for every frame it drew."""
    pix = os.path.join(dir, f"{tag}.pix.json")
    args = [os.path.join(MOVAS, "render.sh"), f"--port={port}", f"--work={dir}", f"--public={PUBLIC}", "--hashonly", f"--scale={scale}",
            "--nocache", "--noaudio", f"--pixhash={pix}", *flags]
    t0 = time.time()
    p = subprocess.run(args, cwd=MOVAS, env={**os.environ, "MOVAS_WORK": dir, "MOVAS_FILM": FILM}, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"purity: the {tag} render failed (exit {p.returncode}):\n{p.stderr[-2000:]}")
    hashes = {int(f): h for f, h in json.load(open(pix)).items()}
    print(f"{tag}: {len(hashes)} frames hashed in {time.time() - t0:.1f} s", flush=True)
    return hashes


def main():
    ap = argparse.ArgumentParser(description="Draw every chunk again on fresh pages in a random order and compare its raw frames with a full render.")
    ap.add_argument("--scenes", help="comma-separated scene ids whose starts get a fresh page; default all")
    ap.add_argument("--noise", type=int, default=2, help="differing frames per scene still read as run-to-run noise")
    ap.add_argument("--seed", type=int, help="split and order of the fresh pages; default a new one each run")
    ap.add_argument("--scale", default="0.5", help="frame scale of every purity render")
    ap.add_argument("--jobs", type=int, default=3, help="renders at a time, each in a lane of its own")
    ap.add_argument("--again", action="store_true", help="run even when these exact inputs passed before")
    a = ap.parse_args()
    memo_path = os.path.join(WORK, "purity-memo.json")
    try:
        memo = json.load(open(memo_path))
    except (OSError, ValueError):
        memo = {}
    key = input_key(a)
    hit = memo.get("pass", {}).get(key)
    if hit and not a.again and a.seed is None:
        print(f"PASS purity (remembered): these exact inputs passed at {hit['at']}, --seed={hit['seed']}, {hit['frames']} frames. "
              "Nothing that can change a frame has changed since. --again runs it anyway with a new seed.")
        sys.exit(0)
    last = memo.get("last_secs")
    print(f"purity: {'the last run here took ' + format(last, '.0f') + ' s' if last else 'this takes a little longer than one full render, minutes on a long GL film'}. "
          "If your shell stops commands sooner, give it a longer limit or run it in the background; the verdict is the last line.", flush=True)
    t_start = time.time()
    starts = scenes()
    ids = a.scenes.split(",") if a.scenes else list(starts)
    unknown = [s for s in ids if s not in starts]
    if unknown:
        sys.exit(f"purity: no scene {', '.join(unknown)}. Scenes: {', '.join(starts)}")
    ids.sort(key=lambda s: starts[s])
    firsts = ",".join(str(starts[s]) for s in ids)
    seed = a.seed if a.seed is not None else int.from_bytes(os.urandom(3), "big")
    jobs = max(1, a.jobs)
    dir = os.path.join(WORK, "purity")
    shutil.rmtree(dir, ignore_errors=True)
    lanes = queue.Queue()
    for k in range(jobs):
        os.makedirs(os.path.join(dir, f"lane{k}"))
        lanes.put(k)

    def job(tag, flags):
        k = lanes.get()
        try:
            return render(os.path.join(dir, f"lane{k}"), tag, flags, str(int(PORT) + k), a.scale)
        finally:
            lanes.put(k)

    with ThreadPoolExecutor(jobs) as ex:
        full_f = ex.submit(job, "full", [])
        page_f = [ex.submit(job, f"from-{s}", [f"--shuffle={seed}", f"--firsts={firsts}", f"--group={k}"]) for k, s in enumerate(ids)]
        full = full_f.result()
        pages = [f.result() for f in page_f]
    drawn = {}
    for p in pages:
        drawn.update(p)
    if set(drawn) != set(full):
        sys.exit(f"purity: the fresh pages drew {len(drawn)} frames, the full render {len(full)}.")
    order = sorted(starts.items(), key=lambda kv: kv[1])
    scene_of = lambda f: max((s for s, st in order if st <= f), key=lambda s: starts[s], default=order[0][0])
    by = {}
    for f, h in drawn.items():
        if full[f] != h:
            by.setdefault(scene_of(f), []).append(f)
    print(f"  fresh pages from {len(ids)} scene starts, --seed={seed}")
    bad = 0
    for s, _ in order:
        if s not in by:
            continue
        diff = sorted(by[s])
        if len(diff) <= a.noise:
            print(f"  noise {s}: {len(diff)} frame(s) differ, {', '.join(map(str, diff))}; at most --noise={a.noise}, so not a defect")
            continue
        bad += len(diff)
        print(f"  DEFECT {s}: {len(diff)} frames differ from the full render, frames {diff[0]}..{diff[-1]}")
    print(f"{'FAIL' if bad else 'PASS'} purity: {len(full)} frames, {len(ids)} fresh pages, {bad} frames differ")
    shutil.rmtree(dir, ignore_errors=True)
    memo["last_secs"] = round(time.time() - t_start, 1)
    if not bad and input_key(a) == key:  # inputs did not change while it ran
        memo.setdefault("pass", {})[key] = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "seed": seed, "frames": len(full)}
        memo["pass"] = dict(list(memo["pass"].items())[-20:])
    with open(memo_path + ".tmp", "w") as fh:
        json.dump(memo, fh)
    os.replace(memo_path + ".tmp", memo_path)
    sys.exit(1 if bad else 0)


main()
