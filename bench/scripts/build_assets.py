#!/usr/bin/env python3
"""Build the shared assets and the scorer-private files of the benchmark (harness S01).

Writes `<out>/assets/` and `<out>/scorer-private/` as brief section 3 lists them.
Nothing is written to either folder until the loudness gate of step 6 passes.
Rubric 1.5. The film's blocks come from `--film-md`.
"""
from __future__ import annotations

import argparse
import csv
import inspect
import io
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import traceback
import wave
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

from benchlib import audio, record, spec

SR = 48000
FILM_SAMPLES = 2_880_000
SAMPLES_PER_FRAME = 1600
INT_FS = 32767.0
MUSIC_LEVEL = 0.50
GATE_LUFS = -23.0
GATE_TOL_LU = 1.0
GATE_TP_DBTP = -1.0
GAIN_STEPS = 6
LOGO_FONT = "800/120"
WRAP_MIN, WRAP_MAX = 560, 720
BED_ROOTS = [55.0, 55.0, 65.41, 49.0]
PAD_CHORDS = [
    (220.0, 261.63, 329.63),
    (220.0, 261.63, 329.63),
    (261.63, 329.63, 392.0),
    (196.0, 246.94, 293.66),
]
VOICE = [
    ["We", "shipped", "more", "lamps", "this", "week", "than", "ever"],
    ["Each", "one", "is", "made", "by", "hand"],
    ["Order", "yours", "today"],
]
TAKES = {
    "take1": {"lead": 0.50, "word_gap": 0.12, "sentence_gap": 0.50, "file": "vo/take1.wav"},
    "take2": {"lead": 0.90, "word_gap": 0.26, "sentence_gap": 0.80, "file": "vo/take2.wav"},
}
FONT_FILES = {"400": "Inter-Regular.ttf", "600": "Inter-SemiBold.ttf", "800": "Inter-ExtraBold.ttf"}
WOFF2_NAMES = {"400": "inter-latin-400-normal.woff2", "600": "inter-latin-600-normal.woff2",
               "800": "inter-latin-800-normal.woff2"}
GLB_LIMIT = 2_000_000
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"


class BadInput(Exception):
    """An input is missing or does not match the spec. Exit 2."""


class GateFailed(Exception):
    """The loudness gate of step 6 failed. Exit 3, nothing written."""


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def rule(name, passed, measured, expected, detail=""):
    return {"rule": name, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


# ---------------------------------------------------------------- audio helpers

def to_i16(x):
    return np.clip(np.round(np.asarray(x, dtype=np.float64) * INT_FS), -32768, 32767).astype(np.int16)


def to_f(a):
    return np.asarray(a).astype(np.float64) / INT_FS


def stereo16(mono):
    x = np.asarray(mono, dtype=np.float64)
    return to_i16(np.column_stack([x, x]))


def write_wav16(path, arr16):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.ascontiguousarray(arr16, dtype="<i2").tobytes())


def write_float_wav(path, arr):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.ascontiguousarray(arr, dtype="<f4").tobytes()
    _ffmpeg(["-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0",
             "-c:a", "pcm_f32le", str(path)], stdin=data)


def _ffmpeg(args, stdin=None):
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(cmd, input=stdin, capture_output=True, check=False)
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", errors="replace")[-400:]
        raise RuntimeError(f"ffmpeg failed with {proc.returncode}: {tail}")
    return proc.stdout


def decode_pcm16(path):
    """Decode any audio file to stereo int16 at 48 kHz (ffmpeg)."""
    raw = _ffmpeg(["-i", str(path), "-ar", str(SR), "-ac", "2", "-f", "s16le",
                   "-acodec", "pcm_s16le", "pipe:1"])
    return np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(np.int16)


def decode_mono_f32(path):
    raw = _ffmpeg(["-i", str(path), "-ar", str(SR), "-ac", "1", "-f", "f32le", "pipe:1"])
    return np.frombuffer(raw, dtype="<f4").astype(np.float64)


def cut_leading(arr16, thr_db):
    """Drop the leading samples whose level is under `thr_db` dBFS."""
    thr = 10 ** (thr_db / 20.0)
    mag = np.max(np.abs(arr16.astype(np.float64)), axis=1) / INT_FS
    hit = np.nonzero(mag >= thr)[0]
    if hit.size == 0:
        raise BadInput(f"no sample reaches {thr_db} dBFS")
    return arr16[hit[0]:]


def trim_both(x, thr_db):
    """Drop the leading and trailing samples of mono float `x` under `thr_db` dBFS."""
    thr = 10 ** (thr_db / 20.0)
    hit = np.nonzero(np.abs(x) >= thr)[0]
    if hit.size == 0:
        raise BadInput(f"no sample reaches {thr_db} dBFS")
    return x[hit[0]:hit[-1] + 1]


def find_one(root, name):
    hits = sorted(Path(root).rglob(name))
    if len(hits) != 1:
        raise BadInput(f"expected one file named {name} under {root}, found {len(hits)}")
    return hits[0]


def inter_licence(root):
    """Inter's OFL text: `OFL.txt` in older zips, `LICENSE.txt` in Inter 4.1. Must name the SIL OFL 1.1."""
    for name in ("OFL.txt", "LICENSE.txt"):
        hits = sorted(Path(root).rglob(name))
        if len(hits) == 1:
            if "SIL Open Font License, Version 1.1" not in hits[0].read_text(encoding="utf-8"):
                raise BadInput(f"{hits[0]} is not the SIL Open Font License 1.1")
            return hits[0]
    raise BadInput(f"expected one OFL.txt or LICENSE.txt under {root}")


def licence_text(root):
    hits = [p for p in sorted(Path(root).rglob("*.txt")) if re.search(r"licen[cs]e", p.name, re.I)]
    if len(hits) != 1:
        raise BadInput(f"expected one licence file under {root}, found {len(hits)}")
    return hits[0].read_text(encoding="utf-8")


# ---------------------------------------------------------------- generated sounds (F4, step 4)

def whoosh_mono():
    n = int(round(0.600 * SR))
    x = np.random.default_rng(1).uniform(-1.0, 1.0, n)
    y = np.diff(x, prepend=0.0) * np.hanning(n)
    return y / np.max(np.abs(y)) * 0.8


def riser_mono():
    n = int(round(2.000 * SR))
    t = np.arange(n) / SR
    f0, f1, T = 200.0, 1600.0, 2.0
    k = math.log(f1 / f0)
    phase = 2 * math.pi * f0 * T / k * (np.exp(k * t / T) - 1.0)
    noise = np.random.default_rng(2).uniform(-1.0, 1.0, n)
    x = (np.sin(phase) + 0.3 * noise) * (t / 2.0) ** 2
    fade = int(round(0.005 * SR))
    x[-fade:] *= np.linspace(1.0, 0.0, fade)
    return x / np.max(np.abs(x)) * 0.8


# ---------------------------------------------------------------- music bed (step 5)

def bed_mono():
    n = FILM_SAMPLES
    beat = 24000
    eighth = 12000
    out = np.zeros(n)

    t_k = np.arange(int(round(0.30 * SR))) / SR
    kick_phase = 2 * math.pi * (45.0 * t_k + 65.0 * 0.03 * (1.0 - np.exp(-t_k / 0.03)))
    kick = 0.9 * np.sin(kick_phase) * np.exp(-t_k / 0.12)
    for b in range(n // beat):
        s = b * beat
        if s + len(kick) <= n:
            out[s:s + len(kick)] += kick

    rng = np.random.default_rng(20261122)
    hat_len = int(round(0.08 * SR))
    t_h = np.arange(hat_len) / SR
    env_h = np.exp(-t_h / 0.02)
    for k in range(n // beat):
        noise = rng.uniform(-1.0, 1.0, hat_len)
        hp = np.diff(noise, prepend=0.0)
        s = (2 * k + 1) * eighth
        if s + hat_len <= n:
            out[s:s + hat_len] += 0.15 * hp * env_h

    bass_len = int(round(0.24 * SR))
    t_b = np.arange(bass_len) / SR
    env_b = np.exp(-t_b / 0.18)
    for e in range(n // eighth):
        root = BED_ROOTS[(e // 8) % 4]
        sig = np.sin(2 * math.pi * root * t_b) + 0.3 * np.sin(2 * math.pi * 2 * root * t_b)
        s = e * eighth
        if s + bass_len <= n:
            out[s:s + bass_len] += 0.35 * sig * env_b

    bar_len = 2 * SR
    t_p = np.arange(bar_len) / SR
    env_p = np.ones(bar_len)
    a = int(round(0.05 * SR))
    env_p[:a] = np.linspace(0.0, 1.0, a)
    env_p[-a:] = np.linspace(1.0, 0.0, a)
    for b in range(n // bar_len):
        chord = PAD_CHORDS[b % 4]
        pad = sum(0.06 * np.sin(2 * math.pi * f * t_p) for f in chord) * env_p
        out[b * bar_len:(b + 1) * bar_len] += pad

    out[-bar_len:] *= np.linspace(1.0, 0.0, bar_len)
    out *= 0.8 / np.max(np.abs(out))
    return out


# ---------------------------------------------------------------- cues and mix (F4, F5)

def parse_cue(text, first):
    m = re.fullmatch(r"([a-z_]+)(?: at (\d+))?", text.strip())
    if not m:
        raise BadInput(f"unreadable sfx column {text!r}")
    frame = int(m.group(2)) if m.group(2) else first
    return m.group(1), frame


def sfx_cues(film):
    cues = []
    for e in spec.events(film):
        if not e.get("sfx"):
            continue
        if e["level"] is None:
            raise BadInput(f"{e['id']} has an sfx and no level")
        name, frame = parse_cue(e["sfx"], e["first"])
        cues.append((name, frame, e["level"]))
    return cues


def mix_arrays(bed16, sfx16, cues):
    out = np.zeros((FILM_SAMPLES, 2))
    out += MUSIC_LEVEL * to_f(bed16[:FILM_SAMPLES])
    for name, frame, level in cues:
        a = to_f(sfx16[name])
        start = frame * SAMPLES_PER_FRAME
        if start >= FILM_SAMPLES:
            continue
        end = min(FILM_SAMPLES, start + len(a))
        out[start:end] += level * a[:end - start]
    return out


def measure_mix(tmp, name, bed16, sfx16, cues):
    mix = mix_arrays(bed16, sfx16, cues)
    path = tmp / name
    write_float_wav(path, mix)
    r = audio.loudness(path)
    return mix, r["lufs"], r["dbtp"]


def solve_gain(measure, lufs_unit, peak_unit):
    """Find the one common gain of F4 (step 6).

    `measure(gain)` returns `(lufs, dbtp)` of the mix at that gain. `lufs_unit`
    is the loudness at gain 1 and `peak_unit` the largest sample peak (0 to 1)
    of any asset at gain 1. The gain aims at GATE_LUFS. Two limits lower it: no
    asset may pass GATE_TP_DBTP as a sample peak, so none clips at 16 bit, and
    the mix true peak must end at or under GATE_TP_DBTP. Returns the gain and
    every trial as `{"gain", "lufs", "dbtp", "reason"}`, so the scorer keeps the
    raw measurements.
    """
    aim = 10 ** ((GATE_LUFS - lufs_unit) / 20.0)
    cap = 10 ** (GATE_TP_DBTP / 20.0) / peak_unit if peak_unit > 0 else aim
    gain, reason = (cap, "asset peak headroom") if cap < aim else (aim, "loudness target")
    trials = []
    for _ in range(GAIN_STEPS):
        lufs, dbtp = measure(gain)
        trials.append({"gain": gain, "lufs": lufs, "dbtp": dbtp, "reason": reason})
        if dbtp <= GATE_TP_DBTP:
            break
        gain *= 10 ** ((GATE_TP_DBTP - dbtp - 0.02) / 20.0)
        reason = "true peak headroom"
    return trials[-1]["gain"], trials


def gate_passes(lufs, dbtp):
    return abs(lufs - GATE_LUFS) <= GATE_TOL_LU + 1e-9 and dbtp <= GATE_TP_DBTP


# ---------------------------------------------------------------- voice (step 9)

def sentence_ends():
    ends, idx = set(), -1
    for sentence in VOICE[:-1]:
        idx += len(sentence)
        ends.add(idx)
    return ends


def expected_gaps(take, count):
    t = TAKES[take]
    ends = sentence_ends()
    return [int(round((t["sentence_gap"] if i in ends else t["word_gap"]) * SR))
            for i in range(count - 1)]


def compose_take(words, lead_s, word_gap_s, sent_gap_s, ends):
    pieces = [np.zeros(int(round(lead_s * SR)))]
    onsets = []
    pos = len(pieces[0])
    for i, w in enumerate(words):
        onsets.append(pos)
        pieces.append(w)
        pos += len(w)
        if i < len(words) - 1:
            gap = sent_gap_s if i in ends else word_gap_s
            n = int(round(gap * SR))
            pieces.append(np.zeros(n))
            pos += n
    return np.concatenate(pieces), onsets


def build_takes(tmp):
    words = [w for sentence in VOICE for w in sentence]
    if len(words) != 17:
        raise BadInput("the voice line must hold 17 words")
    clips = []
    for i, w in enumerate(words):
        aiff = tmp / f"word-{i:02d}.aiff"
        subprocess.run(["say", "-v", "Samantha", "-o", str(aiff), w], check=True)
        clips.append(trim_both(decode_mono_f32(aiff), -45.0))
    result = {}
    for take, t in TAKES.items():
        audio_mono, onsets = compose_take(clips, t["lead"], t["word_gap"], t["sentence_gap"],
                                          sentence_ends())
        result[take] = {"audio16": stereo16(audio_mono), "onsets": onsets,
                        "lengths": [len(c) for c in clips], "words": words}
    return result, clips


# ---------------------------------------------------------------- text metrics (step 2, F6, F7)

class Shaper:
    def __init__(self):
        self._faces = {}

    def _font(self, path):
        key = str(path)
        if key not in self._faces:
            face = hb.Face(hb.Blob.from_file_path(key))
            font = hb.Font(face)
            font.scale = (face.upem, face.upem)
            self._faces[key] = (font, face.upem)
        return self._faces[key]

    def advance(self, path, size, text):
        font, upem = self._font(path)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        total = sum(p.x_advance for p in buf.glyph_positions)
        return total * size / upem


def greedy_wrap(text, width, measure):
    lines, cur = [], None
    for word in text.split(" "):
        if cur is None:
            cur = word
        elif measure(cur + " " + word) <= width:
            cur = cur + " " + word
        else:
            lines.append(cur)
            cur = word
    if cur is not None:
        lines.append(cur)
    return lines


def choose_wrap_width(bubbles):
    """bubbles: list of (measure, text_flat, pinned_lines). Largest multiple of 4 in 560..720, or None."""
    for width in range(WRAP_MAX, WRAP_MIN - 1, -4):
        if all(greedy_wrap(text, width, measure) == lines for measure, text, lines in bubbles):
            return width
    return None


def pin_font(pin_id, font_of, s5):
    """Return the font of a pinned element (`spec.pins` already leaves out the wall row)."""
    font = font_of.get(pin_id)
    if font is None and pin_id.startswith("s5.tile."):
        font = s5["message"]["font"]
    if font is None and pin_id == "s6.logo":
        font = LOGO_FONT
    if font is None:
        raise BadInput(f"no font for pinned element {pin_id}")
    return font


def load_variants(film, brief):
    """Return the rows of `assets-variants`: from film.md, else from the brief (section 3 holds it)."""
    try:
        return spec.load(film, "assets-variants")
    except KeyError:
        pass
    if brief is None:
        raise BadInput("block assets-variants is not in film.md; pass --brief-md")
    try:
        return spec.load(brief, "assets-variants")
    except KeyError:
        raise BadInput(f"block assets-variants is in neither {film} nor {brief}")


def build_text_metrics(film, shaper, font_src):
    rows = spec.events(film)
    s5 = spec.load(film, "film-s5")
    font_of = {e["id"]: e["font"] for e in rows if e["font"]}
    advance = {}
    for p in spec.pins(film):
        font = pin_font(p["id"], font_of, s5)
        weight, size = font.split("/")[0], float(font.split("/")[1])
        for line in p["lines"]:
            px = round(shaper.advance(font_src[weight], size, line), 3)
            advance.setdefault(font, {})[line] = px
    bubbles = []
    for e in rows:
        if e["kind"].startswith("bubble."):
            weight, size = e["font"].split("/")[0], float(e["font"].split("/")[1])
            measure = (lambda s, p=font_src[weight], z=size: shaper.advance(p, z, s))
            bubbles.append((measure, e["text_flat"], e["lines"]))
    wrap = choose_wrap_width(bubbles)
    return {"advance": advance, "wrap_width": wrap}, wrap


# ---------------------------------------------------------------- lamp (step 7, F3, F8)

def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def srgb_to_linear(hexstr):
    out = []
    for i in (1, 3, 5):
        c = int(hexstr[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def hex_rgb(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (1, 3, 5))


class _Mesh:
    def __init__(self):
        self.pos, self.nrm, self.tris = [], [], []

    def vert(self, p, n):
        self.pos.append(np.asarray(p, dtype=np.float64))
        self.nrm.append(unit(n))
        return len(self.pos) - 1

    def finish(self):
        P = np.array(self.pos)
        N = np.array(self.nrm)
        tris = []
        for a, b, c in self.tris:
            geo = np.cross(P[b] - P[a], P[c] - P[a])
            if float(np.dot(geo, N[a] + N[b] + N[c])) < 0:
                b, c = c, b
            tris.append((a, b, c))
        return P, N, np.array(tris, dtype=np.uint32).reshape(-1)


def _basis(a):
    helper = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 0.0, 1.0])
    u = unit(np.cross(a, helper))
    v = np.cross(a, u)
    return u, v


def solid(m, base, axis, h, r0, r1, seg=48):
    """A cylinder (r0 == r1) or a frustum from `base` along `axis`, with flat caps."""
    a = unit(axis)
    u, v = _basis(a)
    k = (r1 - r0) / h
    top = base + h * a
    dirs = [math.cos(2 * math.pi * i / seg) * u + math.sin(2 * math.pi * i / seg) * v
            for i in range(seg)]
    rb = [m.vert(base + r0 * d, d - k * a) for d in dirs]
    rt = [m.vert(top + r1 * d, d - k * a) for d in dirs]
    for i in range(seg):
        j = (i + 1) % seg
        m.tris.append((rb[i], rb[j], rt[j]))
        m.tris.append((rb[i], rt[j], rt[i]))
    cb = m.vert(base, -a)
    cbr = [m.vert(base + r0 * d, -a) for d in dirs]
    ct = m.vert(top, a)
    ctr = [m.vert(top + r1 * d, a) for d in dirs]
    for i in range(seg):
        j = (i + 1) % seg
        m.tris.append((cb, cbr[i], cbr[j]))
        m.tris.append((ct, ctr[j], ctr[i]))


def sphere(m, centre, r, seg=24, rings=16):
    idx = {}
    for j in range(rings + 1):
        th = math.pi * j / rings
        for k in range(seg):
            ph = 2 * math.pi * k / seg
            d = np.array([math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)])
            idx[(j, k)] = m.vert(centre + r * d, d)
    for j in range(rings):
        for k in range(seg):
            k2 = (k + 1) % seg
            a, b = idx[(j, k)], idx[(j, k2)]
            c, d = idx[(j + 1, k)], idx[(j + 1, k2)]
            m.tris.append((a, c, d))
            m.tris.append((a, d, b))


def lamp_meshes(s4, colours):
    """Return (parts, pedestal, materials) from the F8 block and the F3 colours."""
    lin = {name: srgb_to_linear(hx) for name, hx in colours.items()}
    Y = np.array([0.0, 1.0, 0.0])
    parts, materials = [], {}
    for p in s4["lamp_parts"]:
        m = _Mesh()
        shape = p["shape"]
        if shape == "cylinder":
            r = float(p["radius"])
            if "from" in p:
                p0 = np.array(p["from"], dtype=np.float64)
                axis = np.array(p["to"], dtype=np.float64) - p0
                solid(m, p0, axis, float(np.linalg.norm(axis)), r, r)
            else:
                y0, y1 = p["y"]
                solid(m, np.array([0.0, y0, 0.0]), Y, y1 - y0, r, r)
        elif shape == "frustum":
            if p["axis"] != "y":
                raise BadInput("only a frustum on the y axis is in F8")
            h = float(p["height"])
            c = np.array(p["centre"], dtype=np.float64)
            solid(m, c - (h / 2) * Y, Y, h, float(p["bottom_radius"]), float(p["top_radius"]))
        elif shape == "sphere":
            sphere(m, np.array(p["centre"], dtype=np.float64), float(p["radius"]))
        else:
            raise BadInput(f"unknown F8 shape {shape!r}")
        emissive = bool(p.get("emissive"))
        name = p["colour"] + ("+emissive" if emissive else "")
        materials.setdefault(name, (lin[p["colour"]], lin[p["colour"]] if emissive else None))
        parts.append((p["part"], m.finish(), name))
    ped = s4["pedestal"]
    m = _Mesh()
    y0, y1 = ped["y"]
    solid(m, np.array([0.0, y0, 0.0]), Y, y1 - y0, float(ped["radius"]), float(ped["radius"]))
    materials.setdefault(ped["colour"], (lin[ped["colour"]], None))
    return parts, (m.finish(), ped["colour"]), materials


def build_glb(lamp_parts, pedestal, materials):
    """Binary glTF 2.0. Roots: `lamp` (children = the parts) and `pedestal`. Vertices are in model space."""
    names = list(materials)
    binary = bytearray()
    views, accessors, meshes = [], [], []

    def add_view(data):
        binary.extend(b"\x00" * ((-len(binary)) % 4))
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
        binary.extend(data)
        return len(views) - 1

    def add_accessor(view, ctype, typ, count, extra=None):
        acc = {"bufferView": view, "componentType": ctype, "count": count, "type": typ}
        if extra:
            acc.update(extra)
        accessors.append(acc)
        return len(accessors) - 1

    def add_mesh(name, mesh, material):
        pos, nrm, idx = mesh
        pos = np.asarray(pos, dtype="<f4")
        nrm = np.asarray(nrm, dtype="<f4")
        idx = np.asarray(idx, dtype="<u4")
        pa = add_accessor(add_view(pos.tobytes()), 5126, "VEC3", len(pos),
                          {"min": pos.min(axis=0).tolist(), "max": pos.max(axis=0).tolist()})
        na = add_accessor(add_view(nrm.tobytes()), 5126, "VEC3", len(nrm))
        ia = add_accessor(add_view(idx.tobytes()), 5125, "SCALAR", len(idx))
        meshes.append({"name": name, "primitives": [{
            "attributes": {"POSITION": pa, "NORMAL": na}, "indices": ia,
            "material": names.index(material)}]})
        return len(meshes) - 1

    nodes = [{"name": "lamp", "children": []}]
    for name, mesh, material in lamp_parts:
        nodes.append({"name": name, "mesh": add_mesh(name, mesh, material)})
        nodes[0]["children"].append(len(nodes) - 1)
    ped_mesh, ped_material = pedestal
    nodes.append({"name": "pedestal", "mesh": add_mesh("pedestal", ped_mesh, ped_material)})
    roots = [0, len(nodes) - 1]

    mats = []
    for name in names:
        rgb, emissive = materials[name]
        mat = {"name": name, "pbrMetallicRoughness": {
            "baseColorFactor": [float(c) for c in rgb] + [1.0],
            "metallicFactor": 0.0, "roughnessFactor": 0.6}}
        if emissive is not None:
            mat["emissiveFactor"] = [float(c) for c in emissive]
        mats.append(mat)

    binary.extend(b"\x00" * ((-len(binary)) % 4))
    doc = {"asset": {"version": "2.0", "generator": "alt-bench build_assets.py"},
           "scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes, "meshes": meshes,
           "materials": mats, "accessors": accessors, "bufferViews": views,
           "buffers": [{"byteLength": len(binary)}]}
    jb = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    jb += b" " * ((-len(jb)) % 4)
    bb = bytes(binary)
    total = 12 + 8 + len(jb) + 8 + len(bb)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(jb), b"JSON") + jb
            + struct.pack("<I4s", len(bb), b"BIN\x00") + bb)


def build_logo(font_path, colours):
    img = Image.new("RGBA", (800, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 799, 239), radius=120, fill=hex_rgb(colours["paper"]) + (255,))
    font = ImageFont.truetype(str(font_path), 120)
    d.text((400, 120), "WREN", font=font, fill=hex_rgb(colours["ink_text"]) + (255,), anchor="mm")
    d.ellipse((674, 144, 706, 176), fill=hex_rgb(colours["accent"]) + (255,))
    return img


# ---------------------------------------------------------------- rule checks (also used by the self-test)

def check_woff2(src_glyphs, woff_glyphs, signature):
    return rule("fonts-woff2", src_glyphs == woff_glyphs and signature == b"wOF2",
                {"glyphs": woff_glyphs, "signature": signature.decode("latin-1")},
                {"glyphs": src_glyphs, "signature": "wOF2"})


def check_metric(measured, expected):
    return rule("text-metrics", abs(measured - expected) <= 0.01, round(measured, 3), expected)


def check_wrap_width(bubbles, expected):
    got = choose_wrap_width(bubbles)
    return rule("wrap-width", got == expected, got, expected,
                "null when no width of 560 to 720 gives the pinned lines")


def check_cut_leading(arr16):
    thr = 10 ** (-50 / 20.0)
    first = float(np.max(np.abs(arr16[0].astype(np.float64)))) / INT_FS
    return rule("sfx-trim", first >= thr, round(first, 6), f">= {thr:.6f}",
                "first sample at or above -50 dBFS")


def check_asset(arr16, samples, peak=0.8):
    measured_peak = float(np.max(np.abs(to_f(arr16))))
    ok = len(arr16) == samples and abs(measured_peak - peak) <= 0.001
    return rule("noise-assets", ok, {"samples": len(arr16), "peak": round(measured_peak, 5)},
                {"samples": samples, "peak": peak})


def check_bed(bed16):
    peak = float(np.max(np.abs(to_f(bed16))))
    equal = bool(np.array_equal(bed16[:, 0], bed16[:, 1]))
    ok = len(bed16) == FILM_SAMPLES and equal and abs(peak - 0.8) <= 0.001
    return rule("bed", ok, {"samples": len(bed16), "channels_equal": equal, "peak": round(peak, 5)},
                {"samples": FILM_SAMPLES, "channels_equal": True, "peak": 0.8})


def check_gate(lufs, dbtp):
    return rule("loudness-gate", gate_passes(lufs, dbtp), {"lufs": lufs, "dbtp": dbtp},
                {"lufs": f"{GATE_LUFS} +/- {GATE_TOL_LU}", "dbtp": f"<= {GATE_TP_DBTP}"})


def check_glb(data):
    try:
        magic, version, length = struct.unpack_from("<4sII", data, 0)
        clen, ctype = struct.unpack_from("<I4s", data, 12)
        off = 20 + clen
        blen, btype = struct.unpack_from("<I4s", data, off)
        doc = json.loads(data[20:20 + clen].decode("utf-8"))
    except (struct.error, ValueError) as exc:
        return rule("glb-chunks", False, str(exc), "two valid chunks")
    ok = (magic == b"glTF" and version == 2 and length == len(data)
          and ctype == b"JSON" and clen % 4 == 0
          and btype == b"BIN\x00" and blen % 4 == 0 and off + 8 + blen == len(data))
    children = {c for node in doc["nodes"] for c in node.get("children", [])}
    roots = sorted(doc["nodes"][i]["name"] for i in range(len(doc["nodes"])) if i not in children)
    ok = ok and roots == ["lamp", "pedestal"]
    return rule("glb-chunks", ok, {"length": length, "json_chunk": clen, "bin_chunk": blen,
                                   "roots": roots},
                {"length": len(data), "roots": ["lamp", "pedestal"]})


def check_size(size, limit=GLB_LIMIT):
    return rule("glb-size", size < limit, size, f"< {limit}")


def check_logo(img):
    ok = (img.mode == "RGBA" and img.size == (800, 240)
          and img.getpixel((0, 0))[3] == 0 and img.getpixel((100, 120))[3] == 255)
    return rule("logo", ok, {"mode": img.mode, "size": list(img.size)},
                {"mode": "RGBA", "size": [800, 240]})


def check_trim(x, thr_db):
    thr = 10 ** (thr_db / 20.0)
    ok = abs(x[0]) >= thr and abs(x[-1]) >= thr
    return rule("vo-trim", ok, {"first": float(abs(x[0])), "last": float(abs(x[-1]))},
                f">= {thr:.6f} at both ends")


def check_gaps(onsets, lengths, gaps):
    got = [onsets[i + 1] - (onsets[i] + lengths[i]) for i in range(len(onsets) - 1)]
    return rule("vo-gaps", got == gaps, got, gaps, "samples between a word's end and the next onset")


def check_variants(rows):
    ok = len(rows) == 5 and list(rows[0].keys()) == ["id", "tag", "cta"]
    return rule("variants", ok, len(rows), 5)


def check_no_manifest(folder):
    present = (Path(folder) / "MANIFEST.sha256").exists()
    return rule("manifest-refusal", not present, {"manifest_present": present},
                {"manifest_present": False})


def check_cue(text, first, expected):
    got = parse_cue(text, first)
    return rule("sfx-cues", got == expected, list(got), list(expected))


def check_mix_at(mix, sample, expected):
    got = float(mix[sample, 0])
    return rule("mix-placement", abs(got - expected) <= 1e-6, round(got, 6), expected)


def check_frames(count):
    return rule("footage-frames", count == 120, count, 120)


# ---------------------------------------------------------------- footage and licences (step 10, step 11)

def write_footage(assets, priv):
    clip = assets / "footage" / "clip.mp4"
    clip.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg(["-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=4",
             "-c:v", "libx264", "-g", "1", "-crf", "10", "-pix_fmt", "yuv420p", "-an", str(clip)])
    frames = priv / "footage-frames"
    frames.mkdir(parents=True, exist_ok=True)
    _ffmpeg(["-y", "-i", str(clip), "-start_number", "0", str(frames / "frame_%03d.png")])
    return len(list(frames.glob("frame_*.png")))


def licences_md(ofl, kenney):
    out = ["# Licences of the shared assets", "", "## Inter 4.1 (fonts/)", "", ofl.rstrip(), ""]
    for title, text in kenney:
        out += [f"## {title}", "", text.rstrip(), ""]
    out += ["## Own work", "",
            "The files that build_assets.py makes are dedicated to the public domain under CC0 1.0 "
            f"Universal ({CC0_URL}): music/bed.wav, sfx/whoosh.wav, sfx/riser.wav, model/lamp.glb, "
            "model/lamp.parts.json, img/logo.png, data/variants.csv and footage/clip.mp4. "
            "vo/take1.wav and vo/take2.wav are test input only and ship in no film.", ""]
    return "\n".join(out)


def variants_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def write_manifest(assets):
    lines = []
    for p in sorted(assets.rglob("*")):
        if p.is_file() and p.name != "MANIFEST.sha256":
            lines.append(f"{record.sha256(p)}  {p.relative_to(assets).as_posix()}")
    (assets / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- build

def build(args):
    inter = Path(args.inter_dir)
    kint = Path(args.kenney_interface_dir)
    kimp = Path(args.kenney_impact_dir)
    film = Path(args.film_md)
    out = Path(args.out)
    for d in (inter, kint, kimp):
        if not d.is_dir():
            raise BadInput(f"not a folder: {d}")
    if not film.is_file():
        raise BadInput(f"no such file: {film}")
    assets = out / "assets"
    priv = out / "scorer-private"
    if (assets / "MANIFEST.sha256").exists():
        raise BadInput(f"{assets} already has a manifest")

    colours = {r["name"]: r["hex"] for r in spec.load(film, "film-colours")}
    s4 = spec.load(film, "film-s4")
    sfx_rows = spec.load(film, "film-sfx-assets")
    variants = load_variants(film, Path(args.brief_md) if args.brief_md else None)

    log("fonts and text metrics")
    font_src = {w: find_one(inter, n) for w, n in FONT_FILES.items()}
    shaper = Shaper()
    metrics, wrap = build_text_metrics(film, shaper, font_src)
    rules = [rule("wrap-width", wrap is not None, wrap, "a multiple of 4 from 560 to 720",
                  "null means no width gives the pinned bubble lines")]

    log("sound effects from Kenney")
    cues = sfx_cues(film)
    sfx16 = {}
    for row in sfx_rows:
        if row["source"].startswith("built by"):
            continue
        m = re.fullmatch(r"Kenney (Interface|Impact) Sounds 1\.0 (\S+\.ogg)", row["source"])
        if not m:
            raise BadInput(f"unreadable source for {row['name']}: {row['source']!r}")
        folder = kint if m.group(1) == "Interface" else kimp
        sfx16[row["name"]] = cut_leading(decode_pcm16(find_one(folder, m.group(2))), -50.0)
    sfx16["whoosh"] = stereo16(whoosh_mono())
    sfx16["riser"] = stereo16(riser_mono())
    for name, _, _ in cues:
        if name not in sfx16:
            raise BadInput(f"cue {name!r} has no asset in film-sfx-assets")
    bed16 = stereo16(bed_mono())
    rules.append(check_asset(sfx16["whoosh"], int(round(0.6 * SR))))
    rules.append(check_asset(sfx16["riser"], int(round(2.0 * SR))))
    rules.append(check_bed(bed16))

    log("lamp")
    parts, pedestal, materials = lamp_meshes(s4, colours)
    glb = build_glb(parts, pedestal, materials)
    rules.append(check_glb(glb))
    rules.append(check_size(len(glb)))
    parts_json = json.dumps(s4, indent=2, ensure_ascii=False) + "\n"

    log("logo")
    logo = build_logo(font_src["800"], colours)
    rules.append(check_logo(logo))

    log("voice (say)")
    with tempfile.TemporaryDirectory(prefix="s01-say-") as td:
        takes, clips = build_takes(Path(td))
    trim_ok = [check_trim(c, -45.0)["pass"] for c in clips]
    rules.append(rule("vo-trim", all(trim_ok), sum(trim_ok), len(clips),
                      "words whose two ends reach -45 dBFS"))
    for take, t in takes.items():
        rules.append(check_gaps(t["onsets"], t["lengths"], expected_gaps(take, len(t["words"]))))

    log("loudness gate (step 6)")
    with tempfile.TemporaryDirectory(prefix="s01-mix-") as td:
        tmp = Path(td)
        _mix1, lufs1, dbtp1 = measure_mix(tmp, "trial1.wav", bed16, sfx16, cues)
        peak_unit = max(float(np.max(np.abs(to_f(a)))) for a in [bed16, *sfx16.values()])
        scaled = {}

        def measure(g):
            bed_g = to_i16(to_f(bed16) * g)
            sfx_g = {k: to_i16(to_f(v) * g) for k, v in sfx16.items()}
            mix_g, lu, tp = measure_mix(tmp, f"trial-g{len(scaled) + 2}.wav", bed_g, sfx_g, cues)
            scaled[g] = (bed_g, sfx_g, mix_g)
            return lu, tp

        gain, trials = solve_gain(measure, lufs1, peak_unit)
        bed_s, sfx_s, mix2 = scaled[gain]
        lufs, dbtp = trials[-1]["lufs"], trials[-1]["dbtp"]
        trials.insert(0, {"gain": 1.0, "lufs": lufs1, "dbtp": dbtp1, "reason": "unit gain"})
        gate = check_gate(lufs, dbtp)
        gate["detail"] = json.dumps({"gain": gain, "asset_peak_unit": peak_unit, "trials": trials})
        rules.append(gate)
        if not gate["pass"]:
            raise GateFailed(f"loudness gate failed: lufs {lufs:.3f}, dbtp {dbtp:.3f}; nothing written")

        log("writing assets")
        fonts = assets / "fonts"
        fonts.mkdir(parents=True, exist_ok=True)
        woff_results = []
        for w, name in FONT_FILES.items():
            shutil.copyfile(font_src[w], fonts / name)
            ttf = TTFont(font_src[w])
            ttf.flavor = "woff2"
            ttf.save(fonts / WOFF2_NAMES[w])
            woff = TTFont(fonts / WOFF2_NAMES[w])
            woff_results.append(check_woff2(len(TTFont(font_src[w]).getGlyphOrder()),
                                            len(woff.getGlyphOrder()),
                                            (fonts / WOFF2_NAMES[w]).read_bytes()[:4]))
        shutil.copyfile(inter_licence(inter), fonts / "OFL.txt")
        rules.extend(woff_results)
        (assets / "text-metrics.json").write_text(
            json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        for row in sfx_rows:
            write_wav16(assets / row["file"], sfx_s[row["name"]])
        write_wav16(assets / "music" / "bed.wav", bed_s)

        priv.mkdir(parents=True, exist_ok=True)
        write_float_wav(priv / "reference-mix.wav", mix2)

        (assets / "model").mkdir(parents=True, exist_ok=True)
        (assets / "model" / "lamp.glb").write_bytes(glb)
        (assets / "model" / "lamp.parts.json").write_text(parts_json, encoding="utf-8")
        (assets / "img").mkdir(parents=True, exist_ok=True)
        logo.save(assets / "img" / "logo.png")

        for take, t in takes.items():
            write_wav16(assets / TAKES[take]["file"], t["audio16"])
        vo_words = {take: [{"word": w, "onset_sample": int(o)}
                           for w, o in zip(t["words"], t["onsets"])] for take, t in takes.items()}
        (priv / "vo-words.json").write_text(json.dumps(vo_words, indent=2, sort_keys=True) + "\n",
                                            encoding="utf-8")

        log("footage")
        count = write_footage(assets, priv)
        rules.append(check_frames(count))

        (assets / "data").mkdir(parents=True, exist_ok=True)
        (assets / "data" / "variants.csv").write_text(variants_csv(variants), encoding="utf-8")
        rules.append(check_variants(variants))

        ofl = inter_licence(inter).read_text(encoding="utf-8")
        kenney = [("Kenney Interface Sounds 1.0 (sfx/pop, tick, click_a, click_b)", licence_text(kint)),
                  ("Kenney Impact Sounds 1.0 (sfx/impact, end_hit)", licence_text(kimp))]
        (assets / "LICENSES.md").write_text(licences_md(ofl, kenney), encoding="utf-8")

        (priv / "build-report.json").write_text(
            json.dumps({"rules": rules}, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")

    write_manifest(assets)
    log("done")


# ---------------------------------------------------------------- self-test

def make_test_font(path, names, cmap):
    fb = FontBuilder(1000, isTTF=True)
    order = [".notdef"] + list(names)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    glyphs = {}
    for g in order:
        pen = TTGlyphPen(None)
        if g not in ("space", ".notdef"):
            pen.moveTo((0, 0))
            pen.lineTo((0, 500))
            pen.lineTo((400, 500))
            pen.lineTo((400, 0))
            pen.closePath()
        glyphs[g] = pen.glyph()
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({g: (500, 0) for g in order})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "AltBenchTest", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    fb.save(str(path))


def self_test():
    td = Path(__file__).resolve().parent / "testdata" / "S01"
    td.mkdir(parents=True, exist_ok=True)
    checks = []

    def line(name, pass_result, fail_result, detail):
        ok = pass_result["pass"] and not fail_result["pass"]
        checks.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")

    # woff2 from a test font
    make_test_font(td / "test.ttf", ["space", "A", "B"], {32: "space", 65: "A", 66: "B"})
    make_test_font(td / "test-short.ttf", ["space", "A"], {32: "space", 65: "A"})
    font = TTFont(td / "test.ttf")
    font.flavor = "woff2"
    font.save(td / "test.woff2")
    src = len(TTFont(td / "test.ttf").getGlyphOrder())
    sig = (td / "test.woff2").read_bytes()[:4]
    p = check_woff2(src, len(TTFont(td / "test.woff2").getGlyphOrder()), sig)
    short = TTFont(td / "test-short.ttf")
    short.flavor = "woff2"
    short.save(td / "test-short.woff2")
    f = check_woff2(src, len(TTFont(td / "test-short.woff2").getGlyphOrder()),
                    (td / "test-short.woff2").read_bytes()[:4])
    line("fonts-woff2", p, f, f"full glyph set kept ({p['measured']['glyphs']} glyphs), short set rejected")

    # text metrics with known answers (advance 500 units, upem 1000, size 100 -> 50 px per glyph)
    sh = Shaper()
    p = check_metric(sh.advance(td / "test.ttf", 100, "A B"), 150.0)
    f = check_metric(sh.advance(td / "test.ttf", 100, "AB"), 150.0)
    line("text-metrics", p, f, "'A B' is 150 px at 100 px; 'AB' gives 100 px and is rejected")

    # wrap width
    measure = lambda s: 60 * len(s)
    p = check_wrap_width([(measure, "aaaaaa bbbbbb", ["aaaaaa", "bbbbbb"])], 720)
    f = check_wrap_width([(measure, "aaaaaa bbbbbb", ["aaaaaa bbbbbb"])], 720)
    line("wrap-width", p, f, "greedy wrap gives 720; a line that never breaks gives null and is rejected")

    # sound effect trim
    tone = np.concatenate([np.zeros(int(0.5 * SR)), 0.5 * np.sin(2 * np.pi * 1000 * np.arange(int(0.2 * SR)) / SR)])
    wav = td / "tone-lead.wav"
    write_wav16(wav, stereo16(tone))
    raw = decode_pcm16(wav)
    p = check_cut_leading(cut_leading(raw, -50.0))
    f = check_cut_leading(raw)
    line("sfx-trim", p, f, "leading silence cut to sample 0; uncut file rejected")

    # noise assets and bed
    p = check_asset(stereo16(whoosh_mono()), int(round(0.6 * SR)))
    f = check_asset(stereo16(whoosh_mono()), int(round(0.6 * SR)) + 1)
    line("noise-assets", p, f, "whoosh has 28800 samples at peak 0.8; wrong length rejected")

    bed = stereo16(bed_mono())
    p = check_bed(bed)
    f = check_bed(bed[:-1])
    line("bed", p, f, "2,880,000 samples, equal channels, peak 0.8; a short bed is rejected")

    # gate
    p = check_gate(GATE_LUFS - 0.9, -1.0)
    f = check_gate(GATE_LUFS - 0.2, -0.9)
    line("loudness-gate", p, f, "target -0.9 LU and -1.0 dBTP pass (1.0 LU, -1.0 dBTP); -0.9 dBTP is rejected")
    f = check_gate(GATE_LUFS - 1.1, -1.5)
    line("loudness-tolerance", p, f, "1.1 LU under the target is rejected")

    # gain with headroom: mix loudness = -20 + 20 log10(g), true peak = -20.5 - GATE_LUFS + 20 log10(g),
    # so the gain that meets the target puts the peak at -0.5 dBTP and must be lowered to -1.0
    lin = lambda g: (-20 + 20 * math.log10(g), -20.5 - GATE_LUFS + 20 * math.log10(g))
    g, trials = solve_gain(lin, -20.0, 0.1)
    ok_tp = trials[-1]["dbtp"] <= GATE_TP_DBTP and any(t["reason"] == "true peak headroom" for t in trials)
    p = rule("gain-headroom", ok_tp and gate_passes(trials[-1]["lufs"], trials[-1]["dbtp"]), g, "dbtp <= -1.0", "")
    g2, trials2 = solve_gain(lambda g: (-20 + 20 * math.log10(g), 3.0), -20.0, 0.1)
    f = rule("gain-headroom", trials2[-1]["dbtp"] <= GATE_TP_DBTP, g2, "dbtp <= -1.0", "a peak that ignores gain never fits")
    line("gain-headroom", p, f, "a gain that would clip is lowered to -1.0 dBTP; a peak that gain cannot lower is rejected")

    # say output decodes to 48 kHz mono without the LEI16 flag
    p = rule("say-plain", "--data-format" not in inspect.getsource(build_takes), "plain", "plain", "")
    f = rule("say-plain", False, "flag", "plain", "")
    line("say-plain", p, f, "build_takes calls say with -o only")

    # wall pin and variants location
    try:
        pin_font("s5.caption", {}, {"message": {"font": "400/26/36"}})
        f = rule("pin-font", True, "no error", "BadInput")
    except BadInput:
        f = rule("pin-font", False, "BadInput", "no error")
    p = rule("pin-font", pin_font("s5.tile.c0.j0", {}, {"message": {"font": "400/26/36"}}) == "400/26/36", "tile font", "tile font")
    line("pin-font", p, f, "a tile pin takes the message font; a text pin with no font is rejected")
    blk = "```csv assets-variants\nid,tag,cta\nv1,a,b\n```\n"
    (td / "brief-v.md").write_text(blk, encoding="utf-8")
    (td / "film-nov.md").write_text("no block\n", encoding="utf-8")
    p = rule("variants-source", len(load_variants(td / "film-nov.md", td / "brief-v.md")) == 1, "found", "found")
    try:
        load_variants(td / "film-nov.md", None)
        f = rule("variants-source", True, "no error", "BadInput")
    except BadInput:
        f = rule("variants-source", False, "BadInput", "no error")
    line("variants-source", p, f, "variants load from the brief when film.md lacks them; with neither, input is rejected")

    # lamp
    colours = {"brass": "#C9A227", "shade": "#F2EDE4", "bulb": "#FFE7B0", "pedestal": "#323A50"}
    s4 = {"lamp_parts": [
        {"part": "base", "shape": "cylinder", "radius": 0.55, "y": [0.0, 0.10], "colour": "brass"},
        {"part": "stem", "shape": "cylinder", "radius": 0.04, "y": [0.10, 1.30], "colour": "brass"},
        {"part": "arm", "shape": "cylinder", "radius": 0.03, "from": [0, 1.30, 0], "to": [0, 1.63, 0.40],
         "colour": "brass"},
        {"part": "shade", "shape": "frustum", "axis": "y", "centre": [0, 1.45, 0.40], "top_radius": 0.12,
         "bottom_radius": 0.28, "height": 0.36, "colour": "shade"},
        {"part": "bulb", "shape": "sphere", "centre": [0, 1.30, 0.40], "radius": 0.07, "colour": "bulb",
         "emissive": True}],
        "pedestal": {"shape": "cylinder", "radius": 0.80, "y": [-0.06, 0.0], "colour": "pedestal"}}
    parts, ped, mats = lamp_meshes(s4, colours)
    glb = build_glb(parts, ped, mats)
    p = check_glb(glb)
    f = check_glb(glb[:-4])
    line("glb-chunks", p, f, "header length, two chunks and roots lamp and pedestal pass; a cut file is rejected")
    p = check_size(len(glb))
    f = check_size(GLB_LIMIT)
    line("glb-size", p, f, f"{len(glb)} bytes passes; {GLB_LIMIT} bytes is rejected")

    # logo
    img = build_logo(td / "test.ttf", {"paper": "#F5F6F7", "ink_text": "#111418", "accent": "#FFB020"})
    p = check_logo(img)
    f = check_logo(Image.new("RGB", (800, 240)))
    line("logo", p, f, "800x240 RGBA with transparent corner; an RGB image is rejected")

    # voice
    lead = np.concatenate([np.zeros(100), 0.5 * np.ones(200), np.zeros(100)])
    p = check_trim(trim_both(lead, -45.0), -45.0)
    f = check_trim(lead, -45.0)
    line("vo-trim", p, f, "both ends at or above -45 dBFS after trim; untrimmed clip rejected")

    words = [0.5 * np.ones(4800) for _ in range(17)]
    ends = sentence_ends()
    audio_mono, onsets = compose_take(words, 0.5, 0.12, 0.50, ends)
    lengths = [len(w) for w in words]
    p = check_gaps(onsets, lengths, expected_gaps("take1", 17))
    bad = [int(round(0.13 * SR)) if i == 0 else int(round(0.12 * SR)) for i in range(16)]
    bad = [int(round(0.50 * SR)) if i in ends else b for i, b in enumerate(bad)]
    f = check_gaps(onsets, lengths, bad)
    line("vo-gaps", p, f, "take 1 gaps 0.12 s and 0.50 s at sentence ends; a 0.13 s first gap is rejected")

    # variants, manifest, cues, mix, footage
    rows = [{"id": f"v{i}", "tag": "t", "cta": "c"} for i in range(1, 6)]
    p = check_variants(rows)
    f = check_variants(rows[:4])
    line("variants", p, f, "five rows pass; four rows are rejected")

    empty = td / "no-manifest"
    empty.mkdir(parents=True, exist_ok=True)
    full = td / "with-manifest"
    full.mkdir(parents=True, exist_ok=True)
    (full / "MANIFEST.sha256").write_text("", encoding="utf-8")
    p = check_no_manifest(empty)
    f = check_no_manifest(full)
    line("manifest-refusal", p, f, "a folder without a manifest passes; one with a manifest is refused")

    p = check_cue("click_a at 840", 840, ("click_a", 840))
    f = check_cue("click_a at 840", 840, ("click_a", 841))
    line("sfx-cues", p, f, "'click_a at 840' is frame 840; a wrong frame is rejected")

    cue_bed = np.zeros((FILM_SAMPLES, 2), dtype=np.int16)
    impulse = np.zeros((1, 2), dtype=np.int16)
    impulse[0, :] = 32767
    mix = mix_arrays(cue_bed, {"t": impulse}, [("t", 2, 0.5)])
    p = check_mix_at(mix, 2 * SAMPLES_PER_FRAME, 0.5)
    f = check_mix_at(mix, 2 * SAMPLES_PER_FRAME, 0.25)
    line("mix-placement", p, f, "a cue at frame 2 starts at sample 3200 at level 0.5; a wrong level is rejected")

    p = check_frames(120)
    f = check_frames(119)
    line("footage-frames", p, f, "120 frames pass; 119 are rejected")

    ok = all(checks)
    print(f"{'PASS' if ok else 'FAIL'} self-test: {sum(checks)} of {len(checks)} checks")
    return 0 if ok else 3


# ---------------------------------------------------------------- command line

def main(argv):
    ap = argparse.ArgumentParser(description="Build the shared assets and scorer-private files (S01).")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--inter-dir")
    ap.add_argument("--kenney-interface-dir")
    ap.add_argument("--kenney-impact-dir")
    ap.add_argument("--film-md")
    ap.add_argument("--brief-md", help="file that holds assets-variants when film.md does not")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    if args.self_test:
        try:
            return self_test()
        except Exception:
            traceback.print_exc()
            return 3
    for name in ("inter_dir", "kenney_interface_dir", "kenney_impact_dir", "film_md", "out"):
        if getattr(args, name) is None:
            ap.error(f"--{name.replace('_', '-')} is required")
    try:
        build(args)
        return 0
    except BadInput as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return 2
    except GateFailed as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except Exception:
        traceback.print_exc()
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
