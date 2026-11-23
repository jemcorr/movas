#!/usr/bin/env python3
"""Block H output quality on sealed ids (harness S16, rubric 2.5, A14, A28).

For each id and setting (H1 = the arm's default master, H2 = the matched setting
with x264 threads=3 per encoder process) this script measures: file size in MB,
VMAF (libvmaf, model vmaf_v0.6.1, mean and 1st percentile of the per-frame log),
mean luma SSIM, OCR word accuracy at the frames of `h_ocr_frames`, integrated
loudness and true peak, and the largest absolute cue error in ms over every
sound-effect cue (every row with an `sfx` cell, at its frame or its `at` frame). It
sets no pass or fail; the report applies the tie bands.

Raw data is kept (capture audit): beside `--out`, the folder `<out stem>.raw/<H1|H2>/`
holds `vmaf.json` (libvmaf's per-frame log), `ssim.txt` (the ssim filter's per-frame
stats) and `ocr.json` (every pinned word at every OCR frame, read or not, with the OCR
words of its crop). The result names each input with its size and SHA-256, and H2's
row carries the x264 thread counts read from the encoder's own SEI string in the file
(`threads_seen`), so the threads=3 label is checked, not assumed. An arm whose
`render.cannot_set` names `threads` gets `threads_per_encoder: "cannot set"`.

VMAF of a file against itself (the self-test's 98.9): with model vmaf_v0.6.1, an
identical frame scores 100 when the reference moves (motion2 > 0) and 97.428 when it is
static (motion2 = 0), because the model's motion feature is zero on a still frame. The
self-test clip has 5 still frames of 12, so its mean is 98.93. That is the model, not
the call: the per-frame log shows it. A still film stretch lowers VMAF the same way on
every arm.

Run: `uv run --project scripts scripts/quality.py --self-test` from the bench root.
Exit 0 when the run or the self-test holds, 2 for bad input or a bad command line,
3 for an internal error.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[0]))

import benchlib  # noqa: E402
from benchlib import audio, chat, media, ocr, record, spec  # noqa: E402

VMAF_MODEL = "vmaf_v0.6.1"
H2_THREADS_PER_ENCODER = 3          # A14: x264 threads=3 in each encoder process
ONSET_FOUND_PEAK = 0.3              # audio.onset: a peak under 0.3 means not found
B1_LAST_FRAME = 524                 # F7: s2.b1 is sampled only up to frame 524
VIEW_TOP, VIEW_BOTTOM = 240, 1910   # F9: a tile is fully visible between these y
TILE_W, TILE_H = 234, 340           # F9: tile size
TILE_TEXT_Y = 112                   # F9: message offset from the tile's top-left
TILE_Y_OFFSET = 344                 # F9: y_top = mod(...) - 344
S5_FRAME_BASE = 1260                # F9: speed term counts from frame 1260
MB = 1_000_000                      # megabyte as 10^6 bytes


class BadInput(Exception):
    """An input does not meet the film or the arm's JSON. Exit code 2."""


def _progress(msg):
    """Write a progress line to stderr."""
    print(f"quality: {msg}", file=sys.stderr)


def _ffmpeg(args, cwd=None):
    """Run ffmpeg quietly and raise BadInput with its message on a non-zero exit."""
    proc = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", *args],
                          cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if proc.returncode != 0:
        raise BadInput(f"ffmpeg failed: {proc.stderr.strip()[:300]}")


def _frame(path, index):
    """Return the RGB frame `index` of `path` as a numpy array."""
    try:
        gen = media.frames(path, index, index)
        arr = next(gen)
        gen.close()
    except (RuntimeError, StopIteration) as exc:
        raise BadInput(f"cannot decode frame {index} of {path}: {exc}") from exc
    return arr


def file_size_mb(path):
    """Return the size of `path` in megabytes (10^6 bytes)."""
    return os.path.getsize(path) / MB


def _raw_dir(keep):
    """Return a folder for a raw log: `keep` (created), or a new temporary one."""
    if keep is None:
        return tempfile.TemporaryDirectory()
    Path(keep).mkdir(parents=True, exist_ok=True)

    class Kept:
        def __enter__(self):
            return str(keep)

        def __exit__(self, *exc):
            return False
    return Kept()


def vmaf_frames(master, lossless, keep=None):
    """Return the per-frame VMAF values of `master` against `lossless`, keeping
    libvmaf's JSON log as `keep/vmaf.json` when `keep` is given (a log already there
    is moved aside first)."""
    with _raw_dir(keep) as tmp:
        benchlib.supersede(Path(tmp) / "vmaf.json")
        graph = ("[0:v]format=yuv420p[d];[1:v]format=yuv420p[r];"
                 f"[d][r]libvmaf=model=version={VMAF_MODEL}:log_fmt=json:log_path=vmaf.json")
        _ffmpeg(["-i", str(master), "-i", str(lossless), "-lavfi", graph, "-f", "null", "-"],
                cwd=tmp)
        data = json.loads((Path(tmp) / "vmaf.json").read_text(encoding="utf-8"))
    return [float(f["metrics"]["vmaf"]) for f in data["frames"]]


def vmaf(master, lossless, frames, keep=None):
    """Return `(mean, first_percentile)` of the per-frame VMAF of `master` against `lossless`.

    Both inputs are converted to yuv420p. The first distorted input is the
    master, the second the reference, as libvmaf requires. The 1st percentile
    is numpy's linear percentile of the per-frame values.
    """
    values = np.array(vmaf_frames(master, lossless, keep))
    if len(values) != frames:
        raise BadInput(f"VMAF log has {len(values)} frames, expected {frames}")
    return float(values.mean()), float(np.percentile(values, 1))


def ssim_mean(master, lossless, frames, keep=None):
    """Return the mean of the per-frame luma SSIM of `master` against `lossless`.

    Both inputs are converted to yuv420p, because the ssim filter needs one
    pixel format on both inputs. The luma value `Y` is used, as vis.ssim_frames does.
    With `keep`, the filter's per-frame stats stay as `keep/ssim.txt`.
    """
    with _raw_dir(keep) as tmp:
        benchlib.supersede(Path(tmp) / "ssim.txt")
        graph = ("[0:v]format=yuv420p[d];[1:v]format=yuv420p[r];"
                 "[d][r]ssim=stats_file=ssim.txt")
        _ffmpeg(["-i", str(master), "-i", str(lossless), "-lavfi", graph, "-f", "null", "-"],
                cwd=tmp)
        text = (Path(tmp) / "ssim.txt").read_text(encoding="utf-8")
    values = [float(m.group(1)) for m in re.finditer(r"\bY:(\S+)", text)]
    if len(values) != frames:
        raise BadInput(f"SSIM log has {len(values)} frames, expected {frames}")
    return float(np.mean(values))


def _tokens(crop):
    """Return the normalised OCR words of an RGB crop."""
    return [ocr.norm(w["text"]) for w in ocr.words(crop)]


def _pinned(text):
    """Return the normalised words of a pinned string, split on whitespace."""
    return [ocr.norm(w) for w in text.split()]


def _match(pinned, tokens, log=None, where=None):
    """Return `(read, total)`: pinned words matched once each against the OCR words.

    With `log`, one record per pinned word is appended: `where`, the word, whether
    it was read, and the OCR words of the crop.
    """
    have = Counter(tokens)
    want = Counter(pinned)
    read = sum(min(n, have[w]) for w, n in want.items())
    if log is not None:
        left = Counter(tokens)
        for w in pinned:
            got = left[w] > 0
            left[w] -= 1 if got else 0
            log.append({**(where or {}), "word": w, "read": bool(got), "ocr": list(tokens)})
    return read, sum(want.values())


def _s2_frame(rgb, index, arm, events, log=None):
    """Return `(read, total)` of the S2 bubbles visible at `index`, by side."""
    tokens = {"sent": [], "recv": []}
    for bubble in chat.locate(rgb, arm):
        x0, y0, x1, y1 = bubble["box"]
        tokens[bubble["side"]].extend(_tokens(rgb[y0:y1, x0:x1]))
    pinned = {"sent": [], "recv": []}
    for e in events:
        if e["scene"] != "S2" or e["kind"] not in ("bubble.sent", "bubble.recv"):
            continue
        if not e["first"] <= index <= e["last"]:
            continue
        if e["id"] == "s2.b1" and index > B1_LAST_FRAME:
            continue
        side = "sent" if e["kind"] == "bubble.sent" else "recv"
        pinned[side].extend(_pinned(e["text_flat"]))
    read = total = 0
    for side in ("sent", "recv"):
        r, t = _match(pinned[side], tokens[side], log, {"scene": "S2", "frame": index, "side": side})
        read += r
        total += t
    return read, total


def _s5_frame(rgb, index, s5, log=None):
    """Return `(read, total)` of the S5 messages of the tiles fully visible at `index`."""
    read = total = 0
    for c, column in enumerate(s5["tiles"]):
        for j, (_name, message) in enumerate(column):
            y_top = (j * s5["pitch"] + s5["phase_px"][c] + s5["speed_px_per_frame"][c]
                     * (index - S5_FRAME_BASE)) % s5["loop"] - TILE_Y_OFFSET
            if not (VIEW_TOP <= y_top and y_top + TILE_H <= VIEW_BOTTOM):
                continue
            x0 = s5["column_x"][c]
            crop = rgb[y_top:y_top + TILE_H, x0:x0 + TILE_W]
            r, t = _match(_pinned(message.replace("|", " ")), _tokens(crop), log,
                          {"scene": "S5", "frame": index, "tile": [c, j]})
            read += r
            total += t
    return read, total


def ocr_words(master, arm, film_md, log=None):
    """Return `(read, total)` pinned words read exactly at the frames of `h_ocr_frames`.

    With `log` (a list), every pinned word's record is appended (see `_match`).
    """
    film = spec.load(film_md, "film-constants")
    events = spec.events(film_md)
    s5 = spec.load(film_md, "film-s5")
    read = total = 0
    for scene, frames in film["h_ocr_frames"].items():
        for index in frames:
            rgb = _frame(master, index)
            if scene == "S2":
                r, t = _s2_frame(rgb, index, arm, events, log)
            elif scene == "S5":
                r, t = _s5_frame(rgb, index, s5, log)
            else:
                raise BadInput(f"h_ocr_frames names scene {scene!r}")
            read += r
            total += t
    if total == 0:
        raise BadInput("no pinned word falls on the h_ocr_frames")
    return read, total


def loudness(master):
    """Return `(lufs, dbtp)` of the master's audio by ffmpeg's ebur128."""
    result = audio.loudness(master)
    return result["lufs"], result["dbtp"]


def cue_errors(master, film_md, assets, fps):
    """Return `(largest_ms, cues)` for every sound-effect cue of `film_md` in the master's mix.

    The cues are `spec.sounds`: every row with an `sfx` cell, at its frame or its
    `at` frame, not only `sound` rows. The expected time is the cue frame over fps,
    exact (`media.exact`). The bed `music/bed.wav` is removed from the mix first. A
    cue is found where the onset peak reaches 0.3. The largest is over absolute
    errors, or None when any cue is not found.
    """
    assets = Path(assets)
    mix = media.audio(master)
    bed = media.audio(assets / "music" / "bed.wav")
    clean = audio.remove_bed(mix, bed)
    files = {row["name"]: row["file"] for row in spec.load(film_md, "film-sfx-assets")}
    cues = []
    decoded = {}
    for cue in spec.sounds(spec.events(film_md)):
        name = cue["name"]
        if name not in files:
            raise BadInput(f"cue {cue['id']} names unknown asset {name!r}")
        if name not in decoded:
            decoded[name] = media.audio(assets / files[name])
        expected = media.exact(cue["frame"]) / media.exact(fps)
        time, peak, _level = audio.onset(clean, decoded[name], float(expected))
        found = peak >= ONSET_FOUND_PEAK
        cues.append({
            "id": cue["id"],
            "sfx": name,
            "frame": cue["frame"],
            "found": bool(found),
            "found_s": round(float(time), 6),
            "peak": round(float(peak), 4),
            "error_ms": round(float((media.exact(time) - expected) * 1000), 3) if found else None,
        })
    if not cues:
        raise BadInput(f"{film_md} has no sound-effect cue")
    if any(not c["found"] for c in cues):
        return None, cues
    return round(max(abs(c["error_ms"]) for c in cues), 3), cues


def encoder_row(arm, setting):
    """Return `{encoder, threads_per_encoder, encoder_processes}` for H1 or H2.

    H1 is the arm's default master: its hardware encoder when `render.hardware_default`
    names one, else x264, and its `threads_per_encoder` (0 reads as "default").
    H2 is x264 with threads=3 in each encoder process (A14).
    """
    render = arm["render"]
    procs = render.get("encoder_processes")
    if setting == "H1":
        encoder = render.get("hardware_default") or "x264"
        threads = render.get("threads_per_encoder") or "default"
    else:
        encoder = "x264"
        threads = H2_THREADS_PER_ENCODER
        if "threads" in (render.get("cannot_set") or []):
            threads = "cannot set"
    return {"encoder": encoder, "threads_per_encoder": threads, "encoder_processes": procs}


X264_SEI = re.compile(rb"x264 - core \d+[^\x00]*?options: ([^\x00]*)")
X264_THREADS = re.compile(rb"(?<![_a-z])threads=(\d+)")


def x264_threads(path, chunk=1 << 24, overlap=4096):
    """Return the `threads=` values of every x264 SEI string in the file, in file order.

    x264 writes its options as a user-data SEI at the start of each stream it
    encodes, so a master joined from chunks holds one per chunk. An empty list
    means no x264 SEI (another encoder, or one that strips it). The file is read
    in blocks that overlap by `overlap` bytes; a string is counted once, by offset.
    """
    found = {}
    with open(path, "rb") as fh:
        base, prev = 0, b""
        while True:
            block = fh.read(chunk)
            if not block:
                break
            data = prev + block
            start = base - len(prev)
            for m in X264_SEI.finditer(data):
                t = X264_THREADS.search(m.group(1))
                found.setdefault(start + m.start(), int(t.group(1)) if t else None)
            base += len(block)
            prev = data[-overlap:]
    return [found[k] for k in sorted(found)]


def file_record(path):
    """Return `{path, size, sha256}` of an input file."""
    p = Path(path).resolve()
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return {"path": str(p), "size": p.stat().st_size, "sha256": h.hexdigest()}


def _check_video(path, film):
    """Raise BadInput unless `path` has the film's size, frame rate and frame count."""
    info = media.probe(path)
    num, den = (int(v) for v in info["fps"].split("/"))
    if (info["width"], info["height"]) != (film["width"], film["height"]):
        raise BadInput(f"{path} is {info['width']}x{info['height']}, film is "
                       f"{film['width']}x{film['height']}")
    if num != film["fps"] * den:
        raise BadInput(f"{path} runs at {info['fps']} fps, film is {film['fps']}")
    if info["frames"] != film["frames"]:
        raise BadInput(f"{path} has {info['frames']} frames, film has {film['frames']}")


def raw_folder(out, setting):
    """Return `<out stem>.raw/<setting>/` beside the result file."""
    out = Path(out)
    return out.with_name(out.stem + ".raw") / setting


def measure_setting(setting, master, lossless, arm, args, film):
    """Return the measures of one setting for one id. Raw logs go to `raw_folder`."""
    keep = raw_folder(args.out, setting)
    _progress(f"{args.id} {setting}: VMAF and SSIM")
    _check_video(master, film)
    vmaf_mean, vmaf_p1 = vmaf(master, lossless, film["frames"], keep)
    ssim = ssim_mean(master, lossless, film["frames"], keep)
    _progress(f"{args.id} {setting}: OCR")
    words = []
    read, total = ocr_words(master, arm, args.film_md, words)
    benchlib.supersede(keep / "ocr.json")
    (keep / "ocr.json").write_text(json.dumps(words, indent=1) + "\n", encoding="utf-8")
    _progress(f"{args.id} {setting}: loudness and cues")
    lufs, dbtp = loudness(master)
    largest, cues = cue_errors(master, args.film_md, args.assets, film["fps"])
    row = encoder_row(arm, setting)
    row["threads_seen"] = x264_threads(master)
    if setting == "H2" and row["threads_per_encoder"] != "cannot set":
        seen = row["threads_seen"]
        row["threads_verified"] = bool(seen) and all(t == H2_THREADS_PER_ENCODER for t in seen)
    row.update({
        "raw": {"vmaf": str(keep / "vmaf.json"), "ssim": str(keep / "ssim.txt"),
                "ocr": str(keep / "ocr.json")},
        "size_mb": round(file_size_mb(master), 3),
        "vmaf_mean": round(vmaf_mean, 3),
        "vmaf_p1": round(vmaf_p1, 3),
        "ssim_mean": round(ssim, 5),
        "ocr_words_read": read,
        "ocr_words_pinned": total,
        "ocr_word_accuracy_pct": round(100 * read / total),
        "lufs": round(lufs, 2),
        "dbtp": round(dbtp, 2),
        "largest_cue_error_ms": largest,
        "cues": cues,
    })
    return row


def measure(args):
    """Measure the two settings of one id and return the result object."""
    arm = json.loads(Path(args.arm_json).read_text(encoding="utf-8"))
    film = spec.load(args.film_md, "film-constants")
    _check_video(args.lossless, film)
    result = {"id": args.id, "inputs": {name: file_record(path) for name, path in
                                        (("lossless", args.lossless), ("h1", args.h1), ("h2", args.h2))}}
    for setting, master in (("H1", args.h1), ("H2", args.h2)):
        result[setting] = measure_setting(setting, master, args.lossless, arm, args, film)
    return result


# ----------------------------------------------------------------------------
# Self-test: small inputs from ffmpeg, Pillow and numpy, one pass and one fail case per check.
# ----------------------------------------------------------------------------

TESTDATA = benchlib.BENCH / "scripts" / "testdata" / "S16"
TEST_FRAMES = 12
TEST_FPS = 30
TEST_W, TEST_H = 1080, 1920
TEST_SFX = {"pop": 2, "tick": 8}  # sound rows: asset name and frame
PAPER = (245, 246, 247)
MUTE = (90, 100, 115)
INK = (27, 32, 48)
SENT_RGB = (21, 128, 63)
RECV_RGB = (201, 216, 245)
SENT_TEXT = (255, 255, 255)
GOOD_BUBBLES = [("Hi! Is the oak lamp", "sent", (600, 500, 984, 672)),
                ("Yes! Restocked just", "recv", (96, 700, 480, 872))]
BAD_BUBBLES = ["Qzx Vbn Plm", "Wrk Tsd Gfh"]
GOOD_TILES = ["Love the warm", "Solid heavy", "Lovely desk", "Easy to dim"]
BAD_TILES = ["Xqz Vbn Kpl", "Wrt Ghj Fdq", "Zxc Mnb Ltr", "Pwo Iuy Rew"]
S5_TILES = [[(f"N{c}{j}", GOOD_TILES[(c + j) % 4]) for j in range(6)]
            for c in range(4)]
S5_FILM = {"column_x": [36, 294, 552, 810], "speed_px_per_frame": [-2, 3, -4, 5],
           "phase_px": [0, 108, 216, 54], "pitch": 378, "loop": 2268, "tiles": S5_TILES}
S2_FRAMES = [2, 4]
S5_FRAMES = [6, 8]
ARM = {"name": "selftest", "render": {"threads_per_encoder": 0, "encoder_processes": 6,
                                      "hardware_default": ""},
       "chat": {"viewport": [60, 420, 1020, 1610], "sent_rgb": list(SENT_RGB),
                "recv_rgb": list(RECV_RGB)}}


def _font():
    """Return the Pillow default font at a readable size."""
    return ImageFont.load_default(size=30)


def _draw_frame(index, good):
    """Return an RGB frame of the synthetic film with the S2 bubbles and S5 tiles drawn.

    With `good` the pinned strings are drawn. Otherwise other words are drawn, and
    the frame gets fixed noise.
    """
    img = Image.new("RGB", (TEST_W, TEST_H), (27, 32, 48))
    draw = ImageDraw.Draw(img)
    font = _font()
    bubble_texts = [b[0] for b in GOOD_BUBBLES] if good else BAD_BUBBLES
    if index in S2_FRAMES:
        for (_text, side, box), shown in zip(GOOD_BUBBLES, bubble_texts):
            fill = SENT_RGB if side == "sent" else RECV_RGB
            ink = SENT_TEXT if side == "sent" else INK
            draw.rounded_rectangle(box, radius=30, fill=fill)
            draw.text((box[0] + 32, box[1] + 26), shown, font=font, fill=ink)
    s5 = S5_FILM
    for c, column in enumerate(s5["tiles"] if index in S5_FRAMES else []):
        for j, (_name, message) in enumerate(column):
            y_top = (j * s5["pitch"] + s5["phase_px"][c] + s5["speed_px_per_frame"][c]
                     * (index - S5_FRAME_BASE)) % s5["loop"] - TILE_Y_OFFSET
            x0 = s5["column_x"][c]
            draw.rounded_rectangle((x0, y_top, x0 + TILE_W, y_top + TILE_H), radius=24,
                                   fill=PAPER)
            text = message.replace("|", " ") if good else BAD_TILES[(c + j) % 4]
            draw.text((x0 + 20, y_top + TILE_TEXT_Y), text, font=font, fill=MUTE)
    arr = np.asarray(img).astype(np.int16)
    if not good:
        rng = np.random.default_rng(1600 + index)
        arr = np.clip(arr + rng.integers(-120, 121, arr.shape), 0, 255)
    return arr.astype(np.uint8)


def _write_wav(path, samples):
    """Write float samples (n, 2) in [-1, 1] as 48 kHz stereo 16-bit WAV."""
    pcm = np.clip(np.round(samples * 32767), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())


def _sfx_sound(kind):
    """Return the sound effect of the test: a decaying tone for pop, a noise burst for tick."""
    n = int(0.1 * 48000)
    t = np.arange(n) / 48000
    if kind == "pop":
        rng = np.random.default_rng(3)
        mono = 0.3 * rng.standard_normal(n)
    else:
        rng = np.random.default_rng(7)
        mono = 0.4 * rng.standard_normal(n) * np.exp(-t / 0.005)
    return np.stack([mono, mono], axis=1)


def _bed(n):
    """Return a steady stereo bed of n samples."""
    t = np.arange(n) / 48000
    mono = 0.2 * np.sin(2 * np.pi * 220 * t) + 0.05 * np.sin(2 * np.pi * 330 * t)
    return np.stack([mono, mono], axis=1)


def _place(mix, sound, frame, shift_ms=0.0):
    """Add `sound` into `mix` at frame `frame` plus `shift_ms`."""
    start = int(round(frame / TEST_FPS * 48000 + shift_ms * 48.0))
    end = min(len(mix), start + len(sound))
    mix[start:end] += sound[:end - start]
    return mix


def _encode(frames, audio_wav, out, extra):
    """Encode raw RGB frames with the audio of `audio_wav` to `out` (mkv)."""
    raw = b"".join(f.tobytes() for f in frames)
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{TEST_W}x{TEST_H}",
           "-r", str(TEST_FPS), "-i", "-", "-i", str(audio_wav),
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           *extra, "-c:a", "pcm_s16le", "-shortest", str(out)]
    proc = subprocess.run(cmd, input=raw, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"encode failed: {proc.stderr.decode(errors='replace')[:300]}")


def _film_md(path):
    """Write the self-test film.md with the blocks the script reads."""
    film = {"width": TEST_W, "height": TEST_H, "fps": TEST_FPS, "frames": TEST_FRAMES,
            "h_ocr_frames": {"S2": S2_FRAMES, "S5": S5_FRAMES}}
    events = [
        "id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level",
        "s2.b1,S2,0,11,bubble.sent,Hi! Is the oak lamp,400/46/60,sent,list,slide,,",
        "s2.b2,S2,0,11,bubble.recv,Yes! Restocked just,400/46/60,recv,list,slide,,",
        f"s1.pop,S1,{TEST_SFX['pop']},11,sound,,,,,,pop,0.70",
        f"s1.tick,S1,{TEST_SFX['tick']},11,text,Hi,400/46/60,paper,L90 T200,cut,tick,0.50",
    ]
    sfx = ["name,file,seconds,source", "pop,sfx/pop.wav,from file,selftest",
           "tick,sfx/tick.wav,from file,selftest"]
    text = "\n".join([
        "# Self-test film", "",
        "```json film-constants", json.dumps(film), "```", "",
        "```csv film-events", *events, "```", "",
        "```json film-s5", json.dumps(S5_FILM), "```", "",
        "```csv film-sfx-assets", *sfx, "```", ""])
    path.write_text(text, encoding="utf-8")


def _arm_json(path, arm):
    """Write an arm JSON for the self-test."""
    path.write_text(json.dumps(arm, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _build_inputs():
    """Make every self-test input under TESTDATA and return a dict of their paths."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    (TESTDATA / "assets" / "music").mkdir(parents=True, exist_ok=True)
    (TESTDATA / "assets" / "sfx").mkdir(parents=True, exist_ok=True)
    n_audio = int(TEST_FRAMES / TEST_FPS * 48000)
    bed = _bed(n_audio)
    _write_wav(TESTDATA / "assets" / "music" / "bed.wav", bed)
    _write_wav(TESTDATA / "assets" / "sfx" / "pop.wav", _sfx_sound("pop"))
    _write_wav(TESTDATA / "assets" / "sfx" / "tick.wav", _sfx_sound("tick"))
    good_mix = bed * 0.5
    _place(good_mix, _sfx_sound("pop"), TEST_SFX["pop"])
    _place(good_mix, _sfx_sound("tick"), TEST_SFX["tick"])
    late_mix = bed * 0.5
    _place(late_mix, _sfx_sound("pop"), TEST_SFX["pop"], shift_ms=50.0)
    _place(late_mix, _sfx_sound("tick"), TEST_SFX["tick"])
    good_wav = TESTDATA / "good_mix.wav"
    late_wav = TESTDATA / "late_mix.wav"
    _write_wav(good_wav, good_mix)
    _write_wav(late_wav, late_mix)
    good_frames = [_draw_frame(i, good=True) for i in range(TEST_FRAMES)]
    bad_frames = [_draw_frame(i, good=False) for i in range(TEST_FRAMES)]
    paths = {"lossless": TESTDATA / "lossless.mkv", "h1": TESTDATA / "h1.mkv",
             "h2": TESTDATA / "h2.mkv", "film": TESTDATA / "film.md",
             "arm": TESTDATA / "arm.json", "assets": TESTDATA / "assets"}
    _encode(good_frames, good_wav, paths["lossless"], ["-qp", "0"])
    _encode(good_frames, good_wav, paths["h1"], ["-crf", "18", "-threads", "3"])
    _encode(bad_frames, late_wav, paths["h2"], ["-crf", "35", "-threads", "1"])
    _film_md(paths["film"])
    _arm_json(paths["arm"], ARM)
    return paths


def self_test():
    """Build the inputs, run each check on a pass case and a fail case, and print one line each."""
    paths = _build_inputs()
    film = spec.load(paths["film"], "film-constants")
    arm = json.loads(paths["arm"].read_text(encoding="utf-8"))
    checks = []

    def check(name, pass_ok, fail_ok, pass_text, fail_text):
        checks.append((name, bool(pass_ok), bool(fail_ok), pass_text, fail_text))

    # size: a known byte count gives its megabytes, and a different count does not
    size_a = TESTDATA / "size_2mb.bin"
    size_a.write_bytes(b"\0" * 2_000_000)
    size_b = TESTDATA / "size_1mb.bin"
    size_b.write_bytes(b"\0" * 1_000_000)
    check("size", file_size_mb(size_a) == 2.0, file_size_mb(size_b) != 2.0,
          f"{file_size_mb(size_a)} MB", f"{file_size_mb(size_b)} MB")

    # VMAF: a file against itself scores high, and a damaged master scores low
    v_same = vmaf(paths["lossless"], paths["lossless"], TEST_FRAMES)
    v_h1 = vmaf(paths["h1"], paths["lossless"], TEST_FRAMES)
    v_h2 = vmaf(paths["h2"], paths["lossless"], TEST_FRAMES)
    check("vmaf", v_same[0] > 97.0 and v_h1[0] > 95.0, v_h2[0] < 90.0,
          f"same {v_same[0]:.2f}, h1 {v_h1[0]:.2f} (p1 {v_h1[1]:.2f})", f"h2 {v_h2[0]:.2f}")

    # VMAF on identical input: 100 on a moving frame, 97.428 on a still one (model vmaf_v0.6.1,
    # motion2 = 0); every frame is one of the two, and the per-frame log is kept.
    keep = TESTDATA / "raw-vmaf"
    per = vmaf_frames(paths["lossless"], paths["lossless"], keep)
    kinds = {round(v, 3) for v in per}
    check("vmaf identical", kinds <= {100.0, 97.428} and (keep / "vmaf.json").is_file(),
          min(vmaf_frames(paths["h2"], paths["lossless"])) < 97.0,
          f"per-frame values {sorted(kinds)} kept in {keep.name}/vmaf.json", "damaged master below 97")

    # SSIM: identical frames score 1, and a damaged master scores low
    s_same = ssim_mean(paths["lossless"], paths["lossless"], TEST_FRAMES)
    s_h1 = ssim_mean(paths["h1"], paths["lossless"], TEST_FRAMES)
    s_h2 = ssim_mean(paths["h2"], paths["lossless"], TEST_FRAMES)
    check("ssim", s_same >= 0.999 and s_h1 > 0.99, s_h2 < 0.99,
          f"same {s_same:.4f}, h1 {s_h1:.4f}", f"h2 {s_h2:.4f}")

    # OCR: pinned words drawn on the frame are read, and other words are not
    log1, log2 = [], []
    r1, t1 = ocr_words(paths["h1"], arm, paths["film"], log1)
    r2, t2 = ocr_words(paths["h2"], arm, paths["film"], log2)
    check("ocr", t1 > 0 and 100 * r1 / t1 >= 90, t2 > 0 and 100 * r2 / t2 <= 10,
          f"h1 {r1} of {t1} words", f"h2 {r2} of {t2} words")
    check("ocr records", len(log1) == t1 and sum(w["read"] for w in log1) == r1,
          len(log2) == t2 and sum(w["read"] for w in log2) == r2,
          f"{len(log1)} word records, {sum(w['read'] for w in log1)} read",
          f"{len(log2)} word records, {sum(w['read'] for w in log2)} read")

    # threads: H2's label is checked against the x264 SEI in the file
    seen1, seen2 = x264_threads(paths["h1"]), x264_threads(paths["h2"])
    cannot = encoder_row({"render": {"cannot_set": ["threads"]}}, "H2")["threads_per_encoder"]
    check("x264 threads", seen1 == [3] and cannot == "cannot set", seen2 == [1],
          f"h1 SEI threads {seen1}; cannot_set gives {cannot!r}", f"h2 SEI threads {seen2}")

    # loudness: an amplitude of 0.5 is 6.02 dB above 0.25, and the same level gives 0 dB
    loud = TESTDATA / "sine_05.wav"
    quiet = TESTDATA / "sine_025.wav"
    tone = np.sin(2 * np.pi * 1000 * np.arange(3 * 48000) / 48000)
    _write_wav(loud, np.stack([0.5 * tone, 0.5 * tone], axis=1))
    _write_wav(quiet, np.stack([0.25 * tone, 0.25 * tone], axis=1))
    lu_loud = audio.loudness(loud)
    lu_quiet = audio.loudness(quiet)
    diff = lu_loud["lufs"] - lu_quiet["lufs"]
    same = lu_loud["lufs"] - audio.loudness(loud)["lufs"]
    check("loudness", abs(diff - 6.02) < 0.1 and abs(lu_loud["dbtp"] + 6.02) < 0.3,
          abs(same - 6.02) > 0.1, f"step {diff:.2f} LU, peak {lu_loud['dbtp']:.2f} dBTP",
          f"equal levels give step {same:.2f} LU, not 6.02")

    # cue: a sound at its frame is found within 1 ms, and one 50 ms late is not
    good_cue, good_list = cue_errors(paths["h1"], paths["film"], paths["assets"], TEST_FPS)
    late_cue, _ = cue_errors(paths["h2"], paths["film"], paths["assets"], TEST_FPS)
    check("cue", good_cue is not None and good_cue <= 1.0
          and [c["id"] for c in good_list] == ["s1.pop", "s1.tick"],
          late_cue is not None and 45.0 <= late_cue <= 55.0,
          f"largest {good_cue} ms", f"largest {late_cue} ms")

    # encoder rows: H1 reads the arm, H2 is x264 with 3 threads per process
    h1_default = encoder_row(ARM, "H1")
    h2_row = encoder_row(ARM, "H2")
    hw_arm = json.loads(json.dumps(ARM))
    hw_arm["render"]["hardware_default"] = "VideoToolbox"
    h1_hw = encoder_row(hw_arm, "H1")
    check("encoder", h1_default["threads_per_encoder"] == "default"
          and h2_row == {"encoder": "x264", "threads_per_encoder": 3, "encoder_processes": 6},
          h1_hw["encoder"] == "VideoToolbox" and h2_row["encoder"] == "x264",
          f"H1 {h1_default}, H2 {h2_row}", f"H1 with hardware {h1_hw['encoder']}")

    # frame count check: a file that differs from the film is refused
    film_bad = dict(film)
    film_bad["frames"] = TEST_FRAMES + 1
    refused = False
    try:
        _check_video(paths["h1"], film_bad)
    except BadInput:
        refused = True
    check("input", _check_video(paths["h1"], film) is None and refused, refused,
          "matching film accepted", "frame count mismatch refused")

    failures = 0
    for name, pass_ok, fail_ok, pass_text, fail_text in checks:
        status = "PASS" if pass_ok and fail_ok else "FAIL"
        failures += 0 if status == "PASS" else 1
        print(f"{status} {name}: pass case {'ok' if pass_ok else 'FAILED'} ({pass_text}), "
              f"fail case {'ok' if fail_ok else 'FAILED'} ({fail_text})")
    print(f"selftest: {len(checks) - failures} of {len(checks)} checks passed")
    return 0 if failures == 0 else 1


# ----------------------------------------------------------------------------


def main(argv):
    """Parse the command line, run the measures or the self-test, and return the exit code."""
    parser = argparse.ArgumentParser(description="Block H output quality (S16)")
    parser.add_argument("--self-test", action="store_true", help="run every check")
    parser.add_argument("--id", help="sealed id of the run")
    parser.add_argument("--arm-json", help="the sealed arm JSON of the id")
    parser.add_argument("--film-md", help="the frozen film.md")
    parser.add_argument("--assets", help="the assets folder (music/bed.wav and the sfx files)")
    parser.add_argument("--lossless", help="the arm's lossless render of the same source")
    parser.add_argument("--h1", help="the default master (master_default)")
    parser.add_argument("--h2", help="the matched master with threads=3 (master_matched_h2)")
    parser.add_argument("--out", help="the JSON file to write")
    args = parser.parse_args(argv)
    if args.self_test:
        try:
            return self_test()
        except Exception as exc:  # internal error in the self-test itself
            _progress(f"internal error: {type(exc).__name__}: {exc}")
            return 3
    required = ["id", "arm_json", "film_md", "assets", "lossless", "h1", "h2", "out"]
    missing = [name for name in required if getattr(args, name) is None]
    if missing:
        parser.error("missing " + ", ".join("--" + m.replace("_", "-") for m in missing))
    try:
        result = measure(args)
    except (BadInput, FileNotFoundError, KeyError, ValueError) as exc:
        _progress(f"bad input: {exc}")
        return 2
    except Exception as exc:
        _progress(f"internal error: {type(exc).__name__}: {exc}")
        return 3
    benchlib.supersede(Path(args.out))
    Path(args.out).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n",
                              encoding="utf-8")
    raw = [Path(result[s]["raw"][k]) for s in ("H1", "H2") for k in ("vmaf", "ssim", "ocr")]
    record.add_artifacts(Path(args.out).parent, [(p, "probe") for p in raw], "S16")
    _progress(f"{args.id}: wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
