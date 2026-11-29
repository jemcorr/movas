#!/usr/bin/env python3
"""Analyst frame reads for the tricky chains (docs/bench/tricky-prereg.md §5: "the analyst's read of one frame of
the changed span agrees").

Frame rule, fixed before any frame was looked at (2026-11-27 17:30): for note Cn, the middle frame of the first
contiguous run of the note's changed frames in state C1+..+Cn (states.State.window). One frame per note, the same for
every run. Each read is a triptych: reference before the note (state C1+..+Cn-1, same frame number), reference after
the note (state C1+..+Cn), and the run's bench master (work/out/master.mp4) at that frame.

C4 has no single expected picture (the card follows the arm's own spring); its "after" panel uses the spec's base
spring, which is the one that breaks the margin.

Usage: tricky/frame_reads.py [root]   (default lean-runs/tricky). Writes <root>/reads/<chain>-<note>.png (half size)
and <root>/reads/ref/. Run with the scorer's venv: tricky-score/.venv/bin/python.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SCORE = HERE.parent / "tricky-score"
sys.path.insert(0, str(SCORE))
import common  # noqa: E402
import states  # noqa: E402

W, H = 1080, 1920
root = Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / "lean-runs/tricky").resolve()
out = root / "reads"
(out / "ref").mkdir(parents=True, exist_ok=True)


def state(n):
    return "+".join(f"C{i}" for i in range(1, n + 1)) or "base"


def read_frame(n):
    fr = sorted(states.State(states.parse_state(state(n))).window(f"C{n}")[0])
    run = [fr[0]]
    for f in fr[1:]:
        if f != run[-1] + 1:
            break
        run.append(f)
    return run[len(run) // 2]


def ref(st, f):
    d = out / "ref" / st
    p = d / f"f{f:04d}.png"
    if not p.exists():
        subprocess.run([str(SCORE / ".venv/bin/python"), "refrender.py", "--notes", st, "--frames", str(f), "--out", str(d)],
                       cwd=SCORE, check=True, stdout=subprocess.DEVNULL)
    return common.read_png(str(p))


def master(mp4, f):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"select=eq(n\\,{f})", "-vframes", "1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if len(r.stdout) != W * H * 3:
        return None
    return np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3)


def half(a):
    return a.reshape(H // 2, 2, W // 2, 2, 3).mean(axis=(1, 3)).astype(np.uint8)


frames = {n: read_frame(n) for n in range(1, 7)}
print("frames", frames)
for n, f in frames.items():
    before, after = half(ref(state(n - 1), f)), half(ref(state(n), f))
    for d in sorted(root.glob(f"chain-*/C{n}")):
        name = f"{d.parent.name}-C{n}.png"
        if (out / name).exists() or not (d / "score_rc.txt").exists():
            continue
        m = master(d / "work/out/master.mp4", f)
        gap = np.full((H // 2, 12, 3), 128, np.uint8)
        mid = half(m) if m is not None else np.zeros_like(after)
        common.write_png(str(out / name), np.concatenate([before, gap, after, gap, mid], axis=1))
        print(name, "no master" if m is None else "")
