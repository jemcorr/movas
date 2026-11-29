#!/usr/bin/env python3
"""Draw the whole engine film straight from the spec (preview.py pictures, film.py sounds) as a scorer fixture.

Not a reference cut: flat PIL shapes, no pops, no 3D shading. It exists so the scorer can be tested on a file
whose every frame and sound is known. Usage: spec_render.py <out.mp4> [--frames A-B]
"""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import film  # noqa: E402
import preview  # noqa: E402

SR = 48000


def read_wav(path):
    with wave.open(str(path)) as w:
        n, ch, sw = w.getnframes(), w.getnchannels(), w.getsampwidth()
        assert w.getframerate() == SR, path
        raw = w.readframes(n)
    dt = {2: "<i2", 4: "<i4"}[sw]
    x = np.frombuffer(raw, dtype=dt).astype(np.float64) / (2 ** (8 * sw - 1))
    x = x.reshape(-1, ch)
    return np.repeat(x, 2, axis=1) if ch == 1 else x[:, :2]


def mix(n_frames):
    n = n_frames * 1600
    out = np.zeros((n, 2))
    bed = read_wav(film.ASSETS / "music" / "bed.wav")[:n]
    out[:len(bed)] += 0.5 * bed
    for f, name, level, _ in film.sounds():
        if f >= n_frames:
            continue
        a = read_wav(film.ASSETS / film.SFX[name])
        s = f * 1600
        m = min(len(a), n - s)
        out[s:s + m] += level * a[:m]
    return out.astype("<f4")


def main():
    out = sys.argv[1]
    a, b = 0, 1799
    if "--frames" in sys.argv:
        a, b = (int(v) for v in sys.argv[sys.argv.index("--frames") + 1].split("-"))
    tmp = Path(out).with_suffix(".f32")
    mix(b + 1)[a * 1600:(b + 1) * 1600].tofile(tmp)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920",
           "-r", "30", "-i", "-", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", str(tmp),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "256k", "-shortest", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(a, b + 1):
        p.stdin.write(preview.frame(f).tobytes())
    p.stdin.close()
    rc = p.wait()
    tmp.unlink()
    sys.exit(rc)


if __name__ == "__main__":
    main()
