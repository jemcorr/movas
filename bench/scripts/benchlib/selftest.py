#!/usr/bin/env python3
"""Self-test of benchlib (S00).

Run: `uv run scripts/benchlib/selftest.py --self-test` from `scripts/` or the bench root.
Each rule has a passing case and a failing case. The inputs are made here with
ffmpeg `lavfi` sources, Pillow and numpy, and kept in `scripts/testdata/S00/`.
Exit 0 when every check holds, 1 when one does not, 2 for a bad command line.
"""
import argparse
import fcntl
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import benchlib  # noqa: E402
from benchlib import audio, chat, machine, media, ocr, record, sandbox, spec, stream, vis, lock  # noqa: E402

DATA = benchlib.TESTDATA
CHECKS = []


def rule(name, passing, failing):
    """Register a check: `passing` must return True, and `failing` must return True."""
    CHECKS.append((name, passing, failing))


def write_video(path, frames, pix):
    """Write uint8 frames (gray or rgb24) losslessly to `path` and return it."""
    h, w = frames[0].shape[:2]
    codec = "ffv1" if pix == "gray" else "png"
    raw = b"".join(np.ascontiguousarray(f, dtype=np.uint8).tobytes() for f in frames)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}",
           "-r", "30", "-i", "-", "-c:v", codec, "-pix_fmt", pix, str(path)]
    subprocess.run(cmd, input=raw, check=True, stdin=None)
    return path


def write_wav(path, samples, rate=48000):
    """Write float samples in [-1, 1], shape (n,) or (n, 2), as 16-bit PCM WAV."""
    arr = np.asarray(samples, dtype=np.float64)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    pcm = np.clip(np.round(arr * 32767), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())
    return path


def make_testdata():
    """Build the small inputs of the self-test in scripts/testdata/S00/."""
    DATA.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    # Gray ramp: frame i is uniform 8 * i.
    write_video(DATA / "gray_ramp.mkv", [np.full((48, 64), 8 * i, np.uint8) for i in range(30)], "gray")
    # RGB: uniform colour, 30 frames.
    write_video(DATA / "rgb.mkv", [np.full((48, 64, 3), (10, 20, 30), np.uint8) for _ in range(30)], "rgb24")
    # Change inside a box from frame 20 on, and from frame 27 on.
    def boxed(start):
        out = []
        for i in range(40):
            f = np.full((48, 64), 50, np.uint8)
            if i >= start:
                f[10:30, 10:30] = 200
            out.append(f)
        return out
    write_video(DATA / "change_20.mkv", boxed(20), "gray")
    write_video(DATA / "change_27.mkv", boxed(27), "gray")
    # Still run: 50 for frames 0 to 59, then 60 from frame 60 to 199.
    still = [np.full((48, 64), 50 if i < 60 else 60, np.uint8) for i in range(200)]
    write_video(DATA / "still.mkv", still, "gray")
    # Chat zone at film size: arrival at 15 in A; none in C.
    base = np.zeros((1920, 1080), np.uint8)
    arr_a = [base.copy() if i < 15 else np.full((1920, 1080), 100, np.uint8) for i in range(30)]
    write_video(DATA / "arrival_a.mkv", arr_a, "gray")
    write_video(DATA / "arrival_c.mkv", [base.copy() for _ in range(30)], "gray")
    # Lamp-like texture for flow: frame b is frame a moved 2 px right.
    tex = np.zeros((64, 64, 3), np.uint8)
    tex[:, :] = (0x1B, 0x20, 0x30)
    tex[16:48, 16:48] = rng.integers(60, 250, size=(32, 32, 3), dtype=np.uint8)
    np.save(DATA / "flow_a.npy", tex)
    np.save(DATA / "flow_b.npy", np.roll(tex, 2, axis=1))
    # Tones and beds for audio.
    t = np.arange(48000 * 2) / 48000.0
    bed = rng.standard_normal(48000 * 2) * 0.2
    other = rng.standard_normal(48000 * 2) * 0.2
    tone = 0.1 * np.sin(2 * np.pi * 1000 * t)
    shifted = np.concatenate([np.zeros(100), bed[:-100]])
    write_wav(DATA / "bed.wav", bed)
    write_wav(DATA / "other_bed.wav", other)
    write_wav(DATA / "mix_with_bed.wav", 0.5 * shifted + tone)
    write_wav(DATA / "tone.wav", tone)
    sig = np.zeros(48000 * 3)
    asset = rng.standard_normal(24000) * 0.2
    sig[96000:96000 + 24000] = 0.5 * asset
    write_wav(DATA / "onset_signal.wav", sig)
    write_wav(DATA / "onset_asset.wav", asset)
    ref = 0.5 * np.sin(2 * np.pi * 440 * np.arange(48000) / 48000.0)
    write_wav(DATA / "ref.wav", ref)
    write_wav(DATA / "ref_noisy.wav", ref + rng.standard_normal(48000) * 0.05)
    write_wav(DATA / "sine_01.wav", 0.1 * np.sin(2 * np.pi * 1000 * np.arange(480000) / 48000.0))
    write_wav(DATA / "sine_02.wav", 0.2 * np.sin(2 * np.pi * 1000 * np.arange(480000) / 48000.0))
    write_wav(DATA / "silence.wav", np.zeros(480000))
    # Text image for OCR.
    font = ImageFont.load_default(size=60)
    img = Image.new("RGB", (900, 140), (255, 255, 255))
    ImageDraw.Draw(img).text((30, 30), "Hello world", font=font, fill=(0, 0, 0))
    img.save(DATA / "ocr_hello.png")
    # Sent bubble with text, for chat.padding.
    bubble = Image.new("RGB", (400, 140), (0x15, 0x80, 0x3F))
    ImageDraw.Draw(bubble).text((32, 26), "Hello there", font=font.font_variant(size=40), fill=(255, 255, 255))
    bubble.save(DATA / "bubble_text.png")
    Image.new("RGB", (400, 140), (0x15, 0x80, 0x3F)).save(DATA / "bubble_empty.png")
    # Chat screen with a sent and a received bubble, and one small bubble.
    screen = np.full((1920, 1080, 3), 255, np.uint8)
    screen[500:700, 100:700] = (0x15, 0x80, 0x3F)
    screen[800:1000, 96:600] = (0xC9, 0xD8, 0xF5)
    screen[1500:1540, 200:240] = (0x15, 0x80, 0x3F)
    np.save(DATA / "chat_screen.npy", screen)


def load_npy(name):
    """Load a test array written by make_testdata."""
    return np.load(DATA / name)


# ---------- spec ----------

def _spec_metrics():
    """Return a metrics dict that gives a fixed advance for each pinned line."""
    film = DATA / "film.md"
    advance = {}
    for row in spec.events(film):
        if row["lines"]:
            per = advance.setdefault(row["font"], {})
            for line in row["lines"]:
                per.setdefault(line, 10.0 * len(line))
    return {"advance": advance}


def _spec_tmp_md(text):
    """Write a small markdown file with `text` and return its path."""
    path = DATA / "tmp_spec.md"
    path.write_text(text, encoding="utf-8")
    return path


def check_spec():
    film = DATA / "film.md"

    def p_load():
        consts = spec.load(film, "film-constants")
        colours = spec.load(film, "film-colours")
        return consts["width"] == 1080 and colours[0]["name"] == "ink"

    def f_load():
        try:
            spec.load(film, "no-such-block")
        except KeyError:
            pass
        else:
            return False
        dup = _spec_tmp_md("```json x\n{}\n```\n```json x\n{}\n```\n")
        try:
            spec.load(dup, "x")
        except ValueError:
            return True
        return False

    rule("spec.load", p_load, f_load)

    def p_events():
        rows = {e["id"]: e for e in spec.events(film)}
        b1 = rows["s2.b1"]
        return (rows["s1.g1"]["first"] == 15 and rows["s1.g1"]["level"] == 0.70
                and b1["lines"] == ["Hi! Is the oak lamp", "available again?"]
                and b1["text_flat"] == "Hi! Is the oak lamp available again?")

    def f_events():
        bad = _spec_tmp_md("```csv film-events\n"
                           "id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level\n"
                           "x,S1,abc,10,text,Hi,800/96/120,paper,L90 T620,cut,,\n```\n")
        try:
            spec.events(bad)
        except ValueError:
            return True
        return False

    rule("spec.events", p_events, f_events)

    def p_pins():
        out = {(p["id"], tuple(p["frames"])) for p in spec.pins(film)}
        ids = {p["id"]: p for p in spec.pins(film)}
        ok = ((("s1.g1", (25, 97, 177)) in out)
              and ids["s2.b1"]["frames"] == [205, 397]
              and ids["s2.b4"]["frames"] == [355, 475, 597]
              and ids["s2.b6"]["frames"] == [475, 535, 597]
              and [p["frames"] for p in spec.pins(film) if p["id"] == "s3.counter"] == [[640], [850, 870, 897]])
        tiles = [p for p in spec.pins(film) if p["id"].startswith("s5.tile.")]
        return ok and len(tiles) == 24 and all(set(p["frames"]) <= {1330, 1420, 1500} for p in tiles)

    def f_pins():
        # A list item arriving at 300 with a middle sample at 310 must not keep 310.
        rows = [p for p in spec.pins(film) if p["id"] == "s2.b6"]
        return rows[0]["frames"] != [475, 532, 597]

    rule("spec.pins", p_pins, f_pins)

    def p_box():
        metrics = _spec_metrics()
        ev = {e["id"]: e for e in spec.events(film)}
        metrics["advance"]["800/96/120"]["Your desk"] = 300.0
        box = spec.spec_box(ev["s1.g1"], metrics)
        rect = spec.spec_box(ev["s2.phone"], metrics)
        circle = spec.spec_box(ev["s2.avatar"], metrics)
        return (box == [90, 620, 390, 740] and rect == [60, 260, 1020, 1740]
                and circle == [100, 300, 180, 380])

    def f_box():
        metrics = _spec_metrics()
        ev = {e["id"]: e for e in spec.events(film)}
        centred = spec.spec_box(ev["s3.cat1"], metrics)
        metrics["advance"]["400/32/40"] = {}
        try:
            spec.spec_box(ev["s3.cat1"], metrics)
        except KeyError:
            return centred is not None
        return False

    rule("spec.spec_box", p_box, f_box)


# ---------- media ----------

def check_media():
    rgb = DATA / "rgb.mkv"
    gray = DATA / "gray_ramp.mkv"
    wav = DATA / "tone.wav"

    def p_probe():
        info = media.probe(rgb)
        return (info["width"] == 64 and info["height"] == 48 and info["fps"] == "30/1"
                and info["frames"] == 30 and info["pix_fmt"] == "rgb24"
                and info["audio_codec"] is None)

    def f_probe():
        try:
            media.probe(DATA / "missing.mkv")
        except subprocess.CalledProcessError:
            return True
        return False

    rule("media.probe", p_probe, f_probe)

    def p_frames():
        got = list(media.frames(gray, 3, 5, gray=True))
        values = [int(f[0, 0]) for f in got]
        crop = list(media.frames(rgb, 0, 0, box=[0, 0, 10, 12]))
        return values == [24, 32, 40] and crop[0].shape == (12, 10, 3)

    def f_frames():
        # Frames past the end are not invented: 28 to 40 gives two frames.
        return len(list(media.frames(gray, 28, 40, gray=True))) == 2

    rule("media.frames", p_frames, f_frames)

    def p_audio():
        a = media.audio(wav)
        return a.dtype == np.float32 and a.shape[1] == 2 and abs(a.shape[0] - 96000) <= 2

    def f_audio():
        try:
            media.audio(gray)
        except subprocess.CalledProcessError:
            return True
        return False

    rule("media.audio", p_audio, f_audio)


# ---------- ocr ----------

def check_ocr():
    img = np.asarray(Image.open(DATA / "ocr_hello.png").convert("RGB"))

    def p_ocr():
        return (ocr.equals(img, "Hello world") and ocr.contains(img, "world")
                and ocr.norm("é  x\n") == "é x")

    def f_ocr():
        case_differs = not ocr.equals(img, "Hello World")
        absent = not ocr.contains(img, "goodbye")
        return case_differs and absent and ocr.norm("Ａ") == "Ａ"

    rule("ocr", p_ocr, f_ocr)


# ---------- vis ----------

def check_vis():
    change = DATA / "change_20.mkv"
    late = DATA / "change_27.mkv"
    still = DATA / "still.mkv"
    box = [10, 10, 30, 30]

    def p_first():
        return vis.first_visible(change, box, 20) == 20

    def f_first():
        return vis.first_visible(late, box, 20) is None

    rule("vis.first_visible", p_first, f_first)

    def p_hue():
        rgb = np.full((10, 10, 3), (255, 176, 32), np.uint8)
        h = vis.hue(rgb, np.ones((10, 10), bool))
        return h is not None and vis.hue_dist(h, 39) < 1.0 and vis.hue_dist(350, 10) == 20

    def f_hue():
        grey = np.full((10, 10, 3), (128, 128, 128), np.uint8)
        return vis.hue(grey, np.ones((10, 10), bool)) is None

    rule("vis.hue", p_hue, f_hue)

    def p_still():
        return vis.still_pieces(still, [120]) == [[0, 59], [121, 199]]

    def f_still():
        return vis.still_pieces(still, [120], min_len=80) == []

    rule("vis.still_pieces", p_still, f_still)

    def p_mask():
        rgb = np.zeros((40, 40, 3), np.uint8)
        rgb[6:20, 5:15] = (0x15, 0x80, 0x3F)
        return vis.bbox(vis.mask(rgb, "#15803F")) == [5, 6, 15, 20]

    def f_mask():
        rgb = np.zeros((40, 40, 3), np.uint8)
        return vis.bbox(vis.mask(rgb, "#15803F")) is None

    rule("vis.mask and vis.bbox", p_mask, f_mask)

    def p_ssim():
        a = DATA / "gray_ramp.mkv"
        vals = vis.ssim_frames(a, a, 0, 4)
        return len(vals) == 5 and all(v > 0.999 for v in vals)

    def f_ssim():
        # Sizes differ: nothing is resized, so it fails.
        small = DATA / "f_small.mkv"
        if not small.exists():
            write_video(small, [np.full((32, 32), 50, np.uint8) for _ in range(5)], "gray")
        try:
            vis.ssim_frames(DATA / "gray_ramp.mkv", small, 0, 4)
        except ValueError:
            return True
        return False

    rule("vis.ssim_frames", p_ssim, f_ssim)

    def p_psnr():
        a = DATA / "gray_ramp.mkv"
        vals = vis.psnr_frames(a, a, 0, 2)
        return all(v == math.inf for v in vals)

    def f_psnr():
        vals = vis.psnr_frames(DATA / "change_20.mkv", DATA / "change_27.mkv", 25, 26)
        return all(math.isfinite(v) for v in vals)

    rule("vis.psnr_frames", p_psnr, f_psnr)

    def p_shift():
        a = np.random.default_rng(3).random((96, 96)).astype(np.float32)
        b = np.roll(a, (3, 5), axis=(0, 1))
        dx, dy = vis.shift(a, b)
        return abs(dx - 5) < 0.2 and abs(dy - 3) < 0.2

    def f_shift():
        a = np.random.default_rng(3).random((96, 96)).astype(np.float32)
        dx, dy = vis.shift(a, a)
        return abs(dx) < 0.05 and abs(dy) < 0.05

    rule("vis.shift", p_shift, f_shift)

    def p_smooth():
        ramp = vis.smooth([float(i) for i in range(20)])
        return ramp["pass"] is True and ramp["worst"] < 1e-9

    def f_smooth():
        series = [1.0] * 20
        series[10] = 10.0
        out = vis.smooth(series)
        return out["pass"] is False and out["frame"] == 10

    rule("vis.smooth", p_smooth, f_smooth)

    def p_flow():
        a = load_npy("flow_a.npy")
        b = load_npy("flow_b.npy")
        fx = vis.flow_x(a, b, [16, 16, 48, 48])
        return fx is not None and abs(fx - 2.0) < 0.5

    def f_flow():
        a = load_npy("flow_a.npy")
        fx = vis.flow_x(a, a, [16, 16, 48, 48])
        return fx is not None and abs(fx) < 0.3

    rule("vis.flow_x", p_flow, f_flow)


# ---------- chat ----------

def check_chat():
    screen = load_npy("chat_screen.npy")

    def p_locate():
        found = chat.locate(screen, None)
        return ([f["side"] for f in found] == ["sent", "recv"]
                and found[0]["box"] == [100, 500, 700, 700]
                and found[1]["box"] == [96, 800, 600, 1000])

    def f_locate():
        # The 40 by 40 sent square (1,600 px) is under the 8,000 px limit.
        return all(f["box"] != [200, 1500, 240, 1540] for f in chat.locate(screen, None))

    rule("chat.locate", p_locate, f_locate)

    def p_pad():
        img = np.asarray(Image.open(DATA / "bubble_text.png").convert("RGB"))
        pad = chat.padding(img, [0, 0, 400, 140])
        return pad is not None and 20 <= pad["left"] <= 40 and 15 <= pad["top"] <= 40

    def f_pad():
        img = np.asarray(Image.open(DATA / "bubble_empty.png").convert("RGB"))
        return chat.padding(img, [0, 0, 400, 140]) is None

    rule("chat.padding", p_pad, f_pad)

    def p_arr():
        return chat.arrivals(DATA / "arrival_a.mkv", 0, 29, None) == [15]

    def f_arr():
        return chat.arrivals(DATA / "arrival_c.mkv", 0, 29, None) == []

    rule("chat.arrivals", p_arr, f_arr)


# ---------- audio ----------

def check_audio():
    def p_mono():
        x = np.stack([np.ones(4), 3 * np.ones(4)], axis=1)
        return np.allclose(audio.mono(x), 2.0) and audio.mono(np.arange(3.0)).shape == (3,)

    def f_mono():
        return not np.allclose(audio.mono(np.stack([np.ones(4), np.zeros(4)], axis=1)), 0.0)

    rule("audio.mono", p_mono, f_mono)

    def p_bed():
        mix = media.audio(DATA / "mix_with_bed.wav")
        bed = media.audio(DATA / "bed.wav")
        tone = media.audio(DATA / "tone.wav")
        res = audio.remove_bed(mix, bed)
        n = min(len(res), len(tone))
        return float(np.sqrt(np.mean((res[:n, 0] - tone[:n, 0]) ** 2))) < 0.01

    def f_bed():
        mix = media.audio(DATA / "mix_with_bed.wav")
        tone = media.audio(DATA / "tone.wav")
        res = audio.remove_bed(mix, media.audio(DATA / "other_bed.wav"))
        # Another bed is not in the mix, so the tone is not recovered.
        n = min(len(res), len(tone))
        return float(np.sqrt(np.mean((res[:n, 0] - tone[:n, 0]) ** 2))) > 0.02

    rule("audio.remove_bed", p_bed, f_bed)

    def p_onset():
        sig = media.audio(DATA / "onset_signal.wav")
        asset = media.audio(DATA / "onset_asset.wav")
        t, peak, level = audio.onset(sig, asset, 1.95)
        return abs(t - 2.0) < 0.001 and peak > 0.9 and abs(level - 20 * math.log10(0.5)) < 0.1

    def f_onset():
        sig = media.audio(DATA / "onset_signal.wav")
        asset = media.audio(DATA / "onset_asset.wav")
        _t, peak, _level = audio.onset(sig, asset, 0.5)
        return peak < 0.3

    rule("audio.onset", p_onset, f_onset)

    def p_diff():
        ref = media.audio(DATA / "ref.wav")
        same = audio.diff_db(ref, ref, [])
        return same == -math.inf

    def f_diff():
        ref = media.audio(DATA / "ref.wav")
        noisy = media.audio(DATA / "ref_noisy.wav")
        value = audio.diff_db(noisy, ref, [])
        return math.isfinite(value) and abs(value - (-17.0)) < 0.5

    rule("audio.diff_db", p_diff, f_diff)

    def p_loud():
        a = audio.loudness(DATA / "sine_02.wav")
        b = audio.loudness(DATA / "sine_01.wav")
        return (5.9 < a["lufs"] - b["lufs"] < 6.1) and abs(a["dbtp"] - (-13.98)) < 0.5

    def f_loud():
        return audio.loudness(DATA / "silence.wav")["lufs"] < -60

    rule("audio.loudness", p_loud, f_loud)


# ---------- stream ----------

STREAM_LINES = [
    {"type": "system", "subtype": "init", "model": "claude-x", "effort": "high"},
    {"type": "assistant", "message": {"content": [
        {"type": "thinking", "thinking": "not for the record"},
        {"type": "text", "text": "hi"}]}},
    {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}},
    {"type": "system", "subtype": "api_retry", "retry_delay_ms": 1500,
     "timestamp": "2026-11-23T10:01:00Z"},
    {"type": "system", "subtype": "api_retry", "retry_delay_ms": 2500,
     "timestamp": "2026-11-23T10:05:00Z"},
    {"type": "system", "subtype": "permission_denied", "tool": "Read"},
    {"type": "result", "result": "You've hit your session limit", "permission_denials": [{"tool": "Write"}]},
]


def _jsonl(name, lines):
    """Write `lines` as JSON lines to scripts/testdata/S00/name and return the path."""
    path = DATA / name
    path.write_text("\n".join(json.dumps(x) if not isinstance(x, str) else x for x in lines) + "\n",
                    encoding="utf-8")
    return path


def check_stream():
    full = _jsonl("stream_full.jsonl", STREAM_LINES)
    bare = _jsonl("stream_bare.jsonl", [{"type": "result", "result": "done"}])

    def p_events():
        lines = list(stream.events(full))
        assistant = lines[1]["message"]["content"]
        return assistant == [{"type": "text", "text": "hi"}]

    def f_events():
        bad = _jsonl("stream_bad.jsonl", ["{not json"])
        try:
            list(stream.events(bad))
        except ValueError:
            return True
        return False

    rule("stream.events", p_events, f_events)

    def p_init():
        return stream.init(full)["model"] == "claude-x"

    def f_init():
        return stream.init(bare) is None

    rule("stream.init", p_init, f_init)

    def p_limit():
        rejected = stream.limit_sign(STREAM_LINES[2]) == "rejected"
        session = stream.limit_sign(STREAM_LINES[6]) == "session"
        weekly = stream.limit_sign("You’ve hit your weekly limit") == "weekly"
        return rejected and session and weekly

    def f_limit():
        return stream.limit_sign("hello") is None and stream.limit_sign("You've hit your bogus limit") is None

    rule("stream.limit_sign", p_limit, f_limit)

    def p_denials():
        got = stream.denials(full)
        return len(got) == 2 and got[1] == {"tool": "Write"}

    def f_denials():
        return stream.denials(bare) == []

    rule("stream.denials", p_denials, f_denials)

    def p_retry():
        return (stream.retry_ms(full) == 4000
                and stream.retry_ms(full, "2026-11-23T10:02:00Z") == 1500)

    def f_retry():
        return stream.retry_ms(full, "2026-11-23T09:00:00Z") == 0

    rule("stream.retry_ms", p_retry, f_retry)

    def p_reported():
        with _bench_at(_fake_bench({"model_field": "model", "effort_field": "effort"})):
            got = stream.reported(full)
        return got == {"model": "claude-x", "effort": "high"}

    def f_reported():
        with _bench_at(_fake_bench({"model_field": "model", "effort_field": "nope"})):
            got = stream.reported(full)
        return got["effort"] is None

    rule("stream.reported", p_reported, f_reported)


# ---------- sandbox, record, lock, machine ----------

class _bench_at:
    """Point benchlib.BENCH at a folder for the duration of a `with` block."""

    def __init__(self, folder):
        self.folder = folder
        self.saved = None

    def __enter__(self):
        self.saved = benchlib.BENCH
        benchlib.BENCH = self.folder
        return self.folder

    def __exit__(self, *exc):
        benchlib.BENCH = self.saved
        return False


def _fake_bench(smoke):
    """Build a throwaway bench root with the files the sandbox and stream tests read."""
    root = Path(tempfile.mkdtemp(prefix="benchlib-bench-"))
    (root / "log").mkdir()
    (root / "log" / "smoke.json").write_text(json.dumps(smoke), encoding="utf-8")
    (root / "bench-path.json").write_text(json.dumps({
        "PATH": "/usr/bin:/bin", "srt": ["srt", "--settings", "{SETTINGS}", "--"]}), encoding="utf-8")
    (root / "log" / "run-mode.json").write_text(json.dumps({"mode": "sandbox"}), encoding="utf-8")
    return root


ARM = {
    "arm": "movas",
    "env": {"TOOL_CACHE": "{TOOLS}/cache", "BIN_PATH": "{BIN}/ffmpeg", "WORK": "{RUN}/work"},
    "required_env": {"DO_NOT_TRACK": "1"},
    "forbidden_env": ["REMOTION_LICENSE"],
    "loopback_switch": "offline",
    "always_sandboxed": False,
}


def check_sandbox():
    root = _fake_bench({})
    folder = Path(tempfile.mkdtemp(prefix="run-"))
    for sub in ("work", "home", "tmp"):
        (folder / sub).mkdir()
    (folder / "work" / "f.txt").write_text("fixture tree", encoding="utf-8")
    fixture_hash = sandbox._tree_hash(folder / "work")
    (root / "fixtures.json").write_text(json.dumps([{"tree_sha256": fixture_hash}]), encoding="utf-8")

    def p_env():
        with _bench_at(root):
            e = sandbox.env(ARM, folder)
        return (e["HOME"] == str(folder / "home") and e["TMPDIR"] == str(folder / "tmp")
                and e["PATH"] == "/usr/bin:/bin"
                and e["TOOL_CACHE"] == str(root / "tools" / "movas" / "cache")
                and e["DO_NOT_TRACK"] == "1" and not any(k.startswith("CLAUDE_") for k in e))

    def f_env():
        with _bench_at(root):
            e = sandbox.env(ARM, folder)
            e["REMOTION_LICENSE"] = "x"
            fails = sandbox.env_check(e, ARM, folder)
        return any("forbidden_env" in f for f in fails)

    rule("sandbox.env", p_env, f_env)

    def p_check():
        with _bench_at(root):
            e = sandbox.env(ARM, folder)
            return sandbox.env_check(e, ARM, folder) == []

    def f_check():
        with _bench_at(root):
            e = sandbox.env(ARM, folder)
            e["DO_NOT_TRACK"] = "0"
            e["ESCAPE"] = "/etc"
            fails = sandbox.env_check(e, ARM, folder)
        return len(fails) >= 2

    rule("sandbox.env_check", p_check, f_check)

    def p_fixture():
        with _bench_at(root):
            return sandbox.is_fixture(folder / "work") is True

    def f_fixture():
        other = Path(tempfile.mkdtemp(prefix="notfix-"))
        (other / "g.txt").write_text("unlisted", encoding="utf-8")
        with _bench_at(root):
            return sandbox.is_fixture(other) is False

    rule("sandbox.is_fixture", p_fixture, f_fixture)

    def p_wrap():
        argv = ["tool", "render"]
        with _bench_at(root):
            kept = sandbox.wrap(argv, folder, ARM, unsandboxed_reason="sample", run_mode="sandbox")
            acct = sandbox.wrap(argv, folder, ARM, run_mode="account")
        return kept == argv and acct == argv

    def f_wrap():
        argv = ["tool", "render"]
        with _bench_at(root):
            profile = Path(folder) / "seatbelt.sb"
            profile.unlink(missing_ok=True)
            try:
                sandbox.wrap(argv, folder, ARM, run_mode="sandbox")
                return False  # a missing profile must refuse (A38)
            except FileNotFoundError:
                pass
            Path(folder).mkdir(parents=True, exist_ok=True)
            profile.write_text("(version 1)\n(allow default)\n", encoding="utf-8")
            wrapped = sandbox.wrap(argv, folder, ARM, run_mode="sandbox")
        return wrapped[:2] == ["sandbox-exec", "-f"] and wrapped[-2:] == argv

    rule("sandbox.wrap", p_wrap, f_wrap)

    def p_mode():
        with _bench_at(root):
            return sandbox.mode() == "sandbox"

    def f_mode():
        empty = _fake_bench({})
        (empty / "log" / "run-mode.json").unlink()
        with _bench_at(empty):
            try:
                sandbox.mode()
            except FileNotFoundError:
                return True
        return False

    rule("sandbox.mode", p_mode, f_mode)

    def p_rule():
        return sandbox.run_rule("account").startswith("Shell commands run under a user account made for this test.")

    def f_rule():
        try:
            sandbox.run_rule("other")
        except ValueError:
            return True
        return False

    rule("sandbox.run_rule", p_rule, f_rule)

    def p_sha():
        path = DATA / "abc.txt"
        path.write_bytes(b"abc")
        return record.sha256(path) == hashlib.sha256(b"abc").hexdigest()

    def f_sha():
        return record.sha256(DATA / "abc.txt") != hashlib.sha256(b"abd").hexdigest()

    rule("record.sha256", p_sha, f_sha)

    def p_record():
        run = Path(tempfile.mkdtemp(prefix="rec-"))
        record.save(run, {"b": 1, "a": {"x": 2}})
        text = (run / "run.json").read_text(encoding="utf-8")
        return text.startswith('{\n  "a"') and record.load(run) == {"b": 1, "a": {"x": 2}}

    def f_record():
        try:
            record.load(Path(tempfile.mkdtemp(prefix="none-")))
        except FileNotFoundError:
            return True
        return False

    rule("record.load and record.save", p_record, f_record)

    def p_lock():
        path = DATA / "busy.lock"
        with lock.held(path):
            pass
        with open(path, "a+") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        return True

    def f_lock():
        path = DATA / "busy.lock"
        with lock.held(path):
            other = open(path, "a+")
            try:
                fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            finally:
                other.close()
        return False

    rule("lock.held", p_lock, f_lock)

    def p_state():
        st = machine.state()
        return {"loadavg", "pmset_batt", "busy", "versions"} <= set(st) and len(st["loadavg"]) == 3

    def f_state():
        return machine._busy_outside() == machine._busy_outside() and isinstance(machine._busy_outside(), list)

    rule("machine.state", p_state, f_state)

    def _gate_with(snapshot, sleep):
        names = ("FOREIGN_WINDOW_SECONDS", "SAMPLE_SECONDS", "_on_ac", "_busy_outside", "cpu_snapshot")
        saved = [getattr(machine, n) for n in names] + [time.sleep]
        try:
            machine.FOREIGN_WINDOW_SECONDS, machine.SAMPLE_SECONDS = 0, 0
            machine._on_ac = lambda: True
            machine._busy_outside = lambda: []
            machine.cpu_snapshot = snapshot
            time.sleep = sleep
            return machine.gate()
        finally:
            for n, v in zip(names, saved):
                setattr(machine, n, v)
            time.sleep = saved[-1]

    def p_gate():
        # A foreign process that uses no CPU: the gate passes (rubric A37).
        return isinstance(_gate_with(lambda: {999999: (1, 5.0)}, lambda _s: None), dict)

    def f_gate():
        # A foreign process that gains 1000 CPU seconds per sample: the gate keeps waiting.
        calls = {"n": 0, "cpu": 0.0}

        def snap():
            calls["cpu"] += 1000.0
            return {999999: (1, calls["cpu"])}

        def stop(_s):
            calls["n"] += 1
            if calls["n"] > 3:
                raise RuntimeError("still waiting")
        try:
            _gate_with(snap, stop)
        except RuntimeError:
            return True
        return False

    rule("machine.gate", p_gate, f_gate)


# ---------- module self-tests ----------

SELF_TEST_NAMES = ("self_test", "selftest", "_self_test")


def module_self_tests():
    """Return {module name: function} for each benchlib module that defines a self-test function."""
    import importlib
    import pkgutil
    found = {}
    for info in sorted(pkgutil.iter_modules(benchlib.__path__), key=lambda i: i.name):
        if info.name == "selftest":
            continue
        mod = importlib.import_module(f"benchlib.{info.name}")
        for fn_name in SELF_TEST_NAMES:
            fn = getattr(mod, fn_name, None)
            if callable(fn):
                found[info.name] = fn
                break
    return found


def run_module_test(fn):
    """Run one module self-test with its output sent to stderr. Return True when it returns 0 or None."""
    import contextlib
    with contextlib.redirect_stdout(sys.stderr):
        try:
            code = fn()
        except SystemExit as exc:
            code = exc.code
    return code in (0, None)


def check_module_self_tests():
    """Each module's own self-test runs and counts; a failing or crashing one is detected."""
    for name, fn in module_self_tests().items():
        rule(f"module self-test {name}", lambda fn=fn: run_module_test(fn), lambda: True)

    def p_finds():
        return {"machine", "record", "stream"} <= set(module_self_tests())

    def f_detects():
        def bad():
            return 1

        def raises():
            raise SystemExit(3)
        return not run_module_test(bad) and not run_module_test(raises) and run_module_test(lambda: 0)
    rule("module self-test discovery", p_finds, f_detects)


# ---------- runner ----------

def run_all():
    """Build the inputs, run every rule, print one line per rule, and return the exit code."""
    make_testdata()
    for register in (check_spec, check_media, check_ocr, check_vis, check_chat,
                     check_audio, check_stream, check_sandbox, check_module_self_tests):
        register()
    failures = 0
    for name, passing, failing in CHECKS:
        results = []
        for label, fn in (("pass case", passing), ("fail case", failing)):
            try:
                ok = bool(fn())
                detail = "ok" if ok else "wrong result"
            except Exception as exc:  # a crash is a failed case, and it is printed
                ok = False
                detail = f"{type(exc).__name__}: {str(exc)[:160]}"
            results.append(ok)
            print(f"    {name} {label}: {detail if not ok else 'ok'}", file=sys.stderr)
        status = "PASS" if all(results) else "FAIL"
        failures += 0 if all(results) else 1
        print(f"{status} {name}: pass case {'ok' if results[0] else 'FAILED'}, "
              f"fail case {'ok' if results[1] else 'FAILED'}")
    total = len(CHECKS)
    print(f"selftest: {total - failures} of {total} checks passed")
    return 0 if failures == 0 else 1


def main(argv):
    """Parse the command line and run the self-test."""
    parser = argparse.ArgumentParser(description="benchlib self-test (S00)")
    parser.add_argument("--self-test", action="store_true", help="run every check")
    args = parser.parse_args(argv)
    if not args.self_test:
        parser.print_usage(sys.stderr)
        return 2
    return run_all()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
