#!/usr/bin/env python3
"""Second frame read for C3, C4 and C6, labelled post hoc (docs/bench/tricky-run.md, "Analyst frame reads").

The fixed-rule frames of frame_reads.py barely change on these notes (C3 1.3% of pixels, C6 at most 13 code values,
C4 none: the card is at rest). Here the frame and the crop come from the references only, never from an agent's
output:
  C3, C6: among sampled frames of the note's window (C3 every 5th frame; C6 the middle frame of each contiguous run),
          the frame where reference-before and reference-after differ in the most pixels (> 8 code values); the crop
          is the bounding box of those pixels plus 40 px, at full resolution.
  C4:     the frame of the window where the spec's base spring puts the card's left edge furthest past the 64 px
          margin (its overshoot). Full-width strip over the card's rows, with the 64 px margin lines drawn in red on
          every panel. The base spring breaks the margin there; a correct C4 card is inside both lines.
Writes <root>/reads2/<chain>-<note>.png (before | after | agent) and reads2/frames.json.
Usage: tricky-score/.venv/bin/python tricky/frame_reads2.py [root]
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.argv = sys.argv[:2]
import frame_reads as R  # noqa: E402  (builds nothing new: its triptychs exist and are skipped)

out = R.root / "reads2"
out.mkdir(exist_ok=True)


def win(n):
    return sorted(R.states.State(R.states.parse_state(R.state(n))).window(f"C{n}")[0])


def runs(fr):
    rs, cur = [], [fr[0]]
    for f in fr[1:]:
        if f == cur[-1] + 1:
            cur.append(f)
        else:
            rs.append(cur); cur = [f]
    return rs + [cur]


def diff_pick(n, cands):
    best = None
    for f in cands:
        d = np.abs(R.ref(R.state(n - 1), f).astype(int) - R.ref(R.state(n), f).astype(int)).max(2) > 8
        if best is None or d.sum() > best[1].sum():
            best = (f, d)
    f, d = best
    ys, xs = np.nonzero(d)
    box = (max(0, ys.min() - 40), min(R.H, ys.max() + 41), max(0, xs.min() - 40), min(R.W, xs.max() + 41))
    return f, box, int(d.sum())


picks = {}
picks["C3"] = diff_pick(3, win(3)[::5])
picks["C6"] = diff_pick(6, [r[len(r) // 2] for r in runs(win(6))])
fr4 = win(4)
s4a = 840 + 60  # S4 tau = f - 840 (tricky-ref/scenes/s4.py), shifted 60 by C1
f4 = min((f for f in fr4 if f - s4a >= 20), key=lambda f: R.states.base_card_x(f - s4a))
picks["C4"] = (f4, (400, 1500, 0, R.W), round(R.states.base_card_x(f4 - s4a), 1))
(out / "frames.json").write_text(json.dumps(picks, default=int) + "\n")
print(picks)


def mark(a, n):
    a = a.copy()
    if n == 4:
        a[:, 62:66] = (255, 0, 0)
        a[:, R.W - 66:R.W - 62] = (255, 0, 0)
    return a


for note, (f, (y0, y1, x0, x1), _) in picks.items():
    n = int(note[1])
    before = mark(R.ref(R.state(n - 1), f)[y0:y1, x0:x1], n)
    after = mark(R.ref(R.state(n), f)[y0:y1, x0:x1], n)
    for d in sorted(R.root.glob(f"chain-*/{note}")):
        name = f"{d.parent.name}-{note}.png"
        if (out / name).exists() or not (d / "score_rc.txt").exists():
            continue
        m = R.master(d / "work/out/master.mp4", f)
        mid = mark(m[y0:y1, x0:x1], n) if m is not None else np.zeros_like(after)
        gap = np.full((y1 - y0, 12, 3), 128, np.uint8)
        R.common.write_png(str(out / name), np.concatenate([before, gap, after, gap, mid], axis=1))
        print(name)
