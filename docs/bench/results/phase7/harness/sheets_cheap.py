#!/usr/bin/env python3
"""Eye-check sheets for the cheap-notes rerun: one PNG per setting and card, a frame of the changed span from each
run's re-rendered master (6 tiles: Remotion reps 1-3 on top, movas reps 1-3 below), plus each arm's reference.
N4 changes sound only, so its sheet shows frame 1350 for the "picture unchanged" read.
Usage: sheets_cheap.py   (writes lean-runs/cheap/sheets/<setting>-<card>.png)
"""
import subprocess
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1]
ROOT = BENCH / "lean-runs" / "cheap"
FRAME = {"N1": 1747, "N2": 95, "N3": 435, "N4": 1350, "N5": 540, "N6": 1440}
SETTINGS = ["sonnet-low", "haiku-medium", "haiku-low"]


def grab(mp4, frame, out):
    if not mp4.is_file():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=540x960", "-frames:v", "1", str(out)], check=True)
        return
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf", f"select=eq(n\\,{frame}),scale=540:960",
                    "-frames:v", "1", str(out)], check=True)


def main():
    out = ROOT / "sheets"
    tmp = out / "tiles"
    tmp.mkdir(parents=True, exist_ok=True)
    for s in SETTINGS:
        for c, f in FRAME.items():
            tiles = []
            for a in ("remotion", "movas"):
                ref = tmp / f"ref-{a}-{c}.png"
                grab(BENCH / "templates" / a / "ref" / "out" / "master.mp4", f, ref)
                tiles.append(ref)
                for r in (1, 2, 3):
                    t = tmp / f"{s}-{c}-{a}-{r}.png"
                    grab(ROOT / s / f"{c}-{a}-{r}" / "work" / "out" / "master.mp4", f, t)
                    tiles.append(t)
            args = sum((["-i", str(t)] for t in tiles), [])
            subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex",
                            f"xstack=inputs=8:layout=0_0|w0_0|w0+w1_0|w0+w1+w2_0|0_h0|w0_h0|w0+w1_h0|w0+w1+w2_h0",
                            str(out / f"{s}-{c}.png")], check=True)
    print(out)


if __name__ == "__main__":
    main()
