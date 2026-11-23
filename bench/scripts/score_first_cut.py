#!/usr/bin/env python3
"""S11 score_first_cut: block A scoring of one agent cut (harness 7 S11, rubric 2.9 with A3 and A8).

Usage:
    uv run score_first_cut.py --video <out/master.mp4> --film-md <film.md> \
        --metrics <text-metrics.json> --calibration <calibration-block-a.json>
    uv run score_first_cut.py --self-test

Three parts: the watchable gate, the scenes done (S09 rules T1 to T5 with spec boxes),
and the dead stretches (rubric A3). The result JSON goes to stdout with sorted keys and
2-space indent. Progress goes to stderr.

Exit 0: the script ran, whatever the rule results are. Exit 2: bad input, including a
missing calibration file. Exit 3: internal error. The self-test exits 0 when every check passes.
"""
import argparse
import contextlib
import io
import json
import math
import re
import subprocess
import sys
import traceback
import wave
from pathlib import Path

import numpy as np

import benchlib
from benchlib import audio, media, spec, vis

FPS = 30
SCENES = ["S1", "S2", "S3", "S4", "S5", "S6"]
RULES = ["T1", "T2", "T3", "T4", "T5"]
T5_SCENES = ("S4", "S5")
ONSET_PEAK_MIN = 0.3
EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL = 0, 2, 3
TESTDATA = benchlib.BENCH / "scripts" / "testdata" / "S11"


class BadInput(Exception):
    """An input file is missing or malformed. Exit 2."""


def progress(msg):
    """Write one progress line to stderr."""
    print(msg, file=sys.stderr)


def asset_dir():
    """Return the folder of the sound-effect files: `$BENCH/assets`."""
    return benchlib.BENCH / "assets"


def rule(name, passed, measured, expected, detail=""):
    """Return one rule result object."""
    return {"rule": name, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


def _decode_error(video):
    """Return None when every stream of `video` decodes with no error, else the error text."""
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-f", "null", "-"],
                          capture_output=True, stdin=subprocess.DEVNULL)
    err = proc.stderr.decode(errors="replace").strip()
    if proc.returncode != 0 or err:
        return err[:300] or f"ffmpeg exit {proc.returncode}"
    return None


def _mean_volume(video):
    """Return the mean level in dBFS of the audio of `video` from ffmpeg's volumedetect."""
    proc = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-vn",
                           "-af", "volumedetect", "-f", "null", "-"],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    m = re.search(r"mean_volume:\s*(-?[\d.]+|-?inf) dB", proc.stderr)
    if proc.returncode != 0 or not m:
        raise RuntimeError(f"volumedetect gave no mean_volume for {video}")
    return float(m.group(1))


def watchable(video):
    """Return `(rules, decodes)` for the watchable gate, rules W1 to W6."""
    rules = []
    err = _decode_error(video)
    rules.append(rule("W1", err is None, "decodes" if err is None else err, "decodes with no error"))
    if err is not None:
        for name in ("W2", "W3", "W4", "W5", "W6"):
            rules.append(rule(name, False, None, "not read", "the file does not decode"))
        return rules, False
    info = media.probe(video)
    num, den = (int(v) for v in info["fps"].split("/"))
    fps = num / den
    size = f"{info['width']}x{info['height']}"
    rules.append(rule("W2", size == "1080x1920" and fps == 30, f"{size} at {fps:g} fps",
                      "1080x1920 at 30 fps"))
    frames = info["frames"]
    rules.append(rule("W3", 1740 <= frames <= 1860, frames, "1,740 to 1,860 frames"))
    has_audio = info["audio_codec"] is not None
    rules.append(rule("W4", has_audio, info["audio_codec"], "an audio track"))
    if has_audio:
        level = _mean_volume(video)
        rules.append(rule("W5", level > -40, level, "mean level above -40 dBFS"))
    else:
        rules.append(rule("W5", False, None, "mean level above -40 dBFS", "no audio track"))
    dark = 0
    for arr in media.frames(video, 0, frames - 1, gray=True):
        if float(arr.mean()) <= 17:
            dark += 1
    rules.append(rule("W6", dark <= 30, dark, "at most 30 frames with mean luma 17 or under"))
    return rules, True


def _run_score_base(video, film_md, t1_mode):
    """Run S09 (score_base.py) with spec boxes on all scenes and return its parsed JSON."""
    cmd = [sys.executable, str(benchlib.BENCH / "scripts" / "score_base.py"),
           "--video", str(video), "--film-md", str(film_md), "--spec-boxes", "48",
           "--t1-mode", t1_mode, "--scenes", ",".join(SCENES)]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"score_base.py exited {proc.returncode}")
    return json.loads(proc.stdout)


def _s09_result(data, scene, name):
    """Return S09's result object for `name` on `scene`, or None."""
    for r in data["results"]:
        if r.get("scene") == scene and r.get("rule") == name:
            return r
    return None


def score_scenes(video, film_md, t1_mode):
    """Return `(scenes, done)`: each scene's rules T1 to T5, and the count that pass all five."""
    data = _run_score_base(video, film_md, t1_mode)
    scenes = {}
    for scene in SCENES:
        rules = []
        for name in RULES:
            if name == "T5" and scene not in T5_SCENES:
                rules.append(rule("T5", True, None, "T5 applies to S4 and S5 only", "not applicable"))
                continue
            r = _s09_result(data, scene, name)
            if r is None:
                rules.append(rule(name, False, None, "a result from S09", "S09 gave no result"))
            else:
                rules.append(rule(name, r["pass"], r.get("measured"), r.get("expected"),
                                  r.get("detail", "")))
        scenes[scene] = {"pass": all(x["pass"] for x in rules), "rules": rules}
    done = sum(1 for s in scenes.values() if s["pass"])
    return scenes, done


def sound_onsets(film_md, signal):
    """Return the sorted frames of the sound-effect onsets found in `signal` (rubric A3).

    Each sound row of `film.md` is searched in `signal` near its own frame. A sound
    with a peak under 0.3, or with no room to search, is not found and gives no frame.
    """
    files = {row["name"]: row["file"] for row in spec.load(film_md, "film-sfx-assets")}
    frames = []
    for e in spec.events(film_md):
        if e["kind"] != "sound":
            continue
        if e["sfx"] not in files:
            raise BadInput(f"sound {e['id']} names sfx {e['sfx']!r}, which film-sfx-assets does not list")
        path = asset_dir() / files[e["sfx"]]
        if not path.is_file():
            raise BadInput(f"sound asset is missing: {path}")
        try:
            time_s, peak, _level = audio.onset(signal, media.audio(path), e["first"] / FPS)
        except ValueError:
            continue
        if peak < ONSET_PEAK_MIN:
            continue
        frames.append(math.floor(time_s * FPS))
    return sorted(set(frames))


def dead_stretch_count(video, onset_frames):
    """Return the number of dead stretches of `video`, with the onsets cut out (rubric A3)."""
    return len(vis.still_pieces(video, onset_frames, thr=1.0, min_len=60))


def score(video, film_md, metrics, calibration):
    """Return the block A result object for one cut."""
    for label, p in (("--video", video), ("--film-md", film_md), ("--metrics", metrics),
                     ("--calibration", calibration)):
        if not Path(p).is_file():
            raise BadInput(f"{label} is not a file: {p}")
    try:
        cal = json.loads(Path(calibration).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BadInput(f"calibration file is not JSON: {exc}")
    t1_mode = cal.get("t1_mode")
    if t1_mode not in ("equals", "contains"):
        raise BadInput(f"calibration t1_mode must be equals or contains, not {t1_mode!r}")
    cand = cal.get("candidate8_readable")
    if not isinstance(cand, bool):
        raise BadInput("calibration candidate8_readable must be true or false")
    progress("watchable gate")
    watch, decodes = watchable(video)
    scenes, done, dead = None, None, None
    if decodes:
        progress("scenes done")
        scenes, done = score_scenes(video, film_md, t1_mode)
        progress("dead stretches")
        onsets = sound_onsets(film_md, media.audio(video))
        dead = dead_stretch_count(video, onsets)
    return {
        "candidate8_readable": cand,
        "dead_stretches": dead,
        "scenes": scenes,
        "scenes_done": done,
        "watchable": {"pass": all(r["pass"] for r in watch), "rules": watch},
    }


def main(argv):
    """Run the command line. Return the exit code."""
    parser = argparse.ArgumentParser(description="Block A scoring of one agent cut (rubric 2.9, A3, A8).")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--video")
    parser.add_argument("--film-md")
    parser.add_argument("--metrics")
    parser.add_argument("--calibration")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    for flag in ("video", "film_md", "metrics", "calibration"):
        if getattr(args, flag) is None:
            print(f"missing --{flag.replace('_', '-')}", file=sys.stderr)
            return EXIT_BAD_INPUT
    try:
        result = score(args.video, args.film_md, args.metrics, args.calibration)
    except BadInput as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except Exception:
        traceback.print_exc()
        return EXIT_INTERNAL
    print(json.dumps(result, sort_keys=True, indent=2))
    return EXIT_OK


# ---------------------------------------------------------------- self-test

def _ff(*args):
    """Run ffmpeg with the given arguments, quietly, and raise on failure."""
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args], check=True,
                   stdin=subprocess.DEVNULL)


def _write_wav(path, mono):
    """Write a mono 16-bit 48 kHz wav from float samples."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.round(np.clip(mono, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())


def _film(path, rows):
    """Write a minimal film.md with the film-events rows given and one sound asset named click."""
    head = "id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level"
    body = "\n".join([head] + rows)
    path.write_text("# test film\n\n```csv film-events\n" + body +
                    "\n```\n\n```csv film-sfx-assets\nname,file,seconds,source\n"
                    "click,sfx/click.wav,0.25,test\n```\n", encoding="utf-8")
    return path


def _build_fixtures(folder):
    """Make the test media and films under `folder`. Return a dict of their paths and arrays."""
    folder.mkdir(parents=True, exist_ok=True)
    fx = {}
    fx["good"] = folder / "good.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=60",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=60",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(fx["good"]))
    fx["small"] = folder / "small.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=108x192:r=30:d=60", "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(fx["small"]))
    fx["short"] = folder / "short.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=108x192:r=30:d=60", "-vf", "trim=end_frame=1700",
        "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(fx["short"]))
    fx["silent"] = folder / "silent.mp4"
    _ff("-f", "lavfi", "-i", "testsrc2=s=108x192:r=30:d=2",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(fx["silent"]))
    fx["garbage"] = folder / "garbage.mp4"
    fx["garbage"].write_text("this is not a video\n", encoding="utf-8")
    for n in (30, 31):
        key = f"dark{n}"
        fx[key] = folder / f"{key}.mp4"
        graph = (f"color=c=black:s=108x192:r=30:d=2,trim=end_frame={n}[a];"
                 f"testsrc2=s=108x192:r=30:d=2,trim=end_frame={90 - n}[b];"
                 "[a][b]concat=n=2:v=1:a=0,format=yuv420p[v]")
        _ff("-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264",
            "-preset", "ultrafast", str(fx[key]))
    fx["still"] = folder / "still.mp4"
    graph = ("color=c=gray:s=64x64:r=30:d=4,trim=end_frame=120[a];"
             "testsrc2=s=64x64:r=30:d=4,trim=end_frame=120[b];"
             "[a][b]concat=n=2:v=1:a=0,format=yuv420p[v]")
    _ff("-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264",
        "-preset", "ultrafast", str(fx["still"]))
    rng = np.random.default_rng(11)
    burst = rng.uniform(-0.5, 0.5, 12000)
    _write_wav(folder / "assets" / "sfx" / "click.wav", burst)
    fx["bursts"] = np.zeros(4 * 48000)
    fx["bursts"][48000:48000 + len(burst)] = burst
    fx["bursts"][144000:144000 + len(burst)] = burst
    fx["silent_signal"] = np.zeros(4 * 48000)
    bursts_wav = folder / "bursts.wav"
    _write_wav(bursts_wav, fx["bursts"])
    fx["still_av"] = folder / "still_av.mkv"
    _ff("-i", str(fx["still"]), "-i", str(bursts_wav), "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "pcm_s16le", "-shortest", str(fx["still_av"]))
    fx["film_none"] = _film(folder / "film_none.md", [
        "s1.g1,S1,15,179,text,Your desk,800/96/120,paper,L90 T620,pop,,"])
    fx["film_one"] = _film(folder / "film_one.md", ["s1.click,S1,30,119,sound,,,,,,click,0.5"])
    fx["film_two"] = _film(folder / "film_two.md", [
        "s1.click,S1,30,119,sound,,,,,,click,0.5",
        "s1.click2,S1,90,119,sound,,,,,,click,0.5"])
    fx["metrics"] = folder / "text-metrics.json"
    fx["metrics"].write_text("{}\n", encoding="utf-8")
    fx["cal"] = folder / "calibration-block-a.json"
    fx["cal"].write_text(json.dumps({"candidate8_readable": False, "dead_stretches": 0,
                                     "t1_mode": "equals"}), encoding="utf-8")
    return fx


def _fake_score_base(fail):
    """Return a stand-in for S09 that fails the one (scene, rule) pair `fail`, or none."""
    def run(video, film_md, t1_mode):
        results = [{"rule": name, "scene": scene, "pass": (scene, name) != fail,
                    "measured": 1, "expected": 1, "detail": ""}
                   for scene in SCENES for name in RULES]
        return {"results": results}
    return run


def self_test():
    """Run every check and print one line per check. Return 0 when all pass, else 1."""
    global _run_score_base, asset_dir
    real_run, real_dir = _run_score_base, asset_dir
    fx = _build_fixtures(TESTDATA)
    asset_dir = lambda: TESTDATA / "assets"
    lines = []

    def check(name, case_pass, case_fail):
        ok_a, text_a = case_pass
        ok_b, text_b = case_fail
        ok = ok_a and ok_b
        lines.append(f"{'PASS' if ok else 'FAIL'} {name}: pass case "
                     f"{'ok' if ok_a else 'WRONG'} ({text_a}); fail case "
                     f"{'ok' if ok_b else 'WRONG'} ({text_b})")

    try:
        cache = {}

        def wrules(key):
            if key not in cache:
                cache[key] = {r["rule"]: r for r in watchable(fx[key])[0]}
            return cache[key]

        for name, good, bad in (("W1", "good", "garbage"), ("W2", "good", "small"),
                                ("W3", "good", "short"), ("W4", "good", "small"),
                                ("W5", "good", "silent"), ("W6", "dark30", "dark31")):
            g, b = wrules(good)[name], wrules(bad)[name]
            check(name, (g["pass"] is True, str(g["measured"])),
                  (b["pass"] is False, str(b["measured"])))

        for name in RULES:
            target = "S4" if name == "T5" else "S2"
            _run_score_base = _fake_score_base(None)
            _, done_a = score_scenes(fx["good"], fx["film_two"], "equals")
            _run_score_base = _fake_score_base((target, name))
            scenes_b, done_b = score_scenes(fx["good"], fx["film_two"], "equals")
            check(f"SC-{name}", (done_a == 6, f"{done_a} of 6 scenes pass"),
                  (done_b == 5 and not scenes_b[target]["pass"],
                   f"{done_b} of 6 pass, {target} fails"))
        _run_score_base = _fake_score_base(("S1", "T5"))
        scenes_c, done_c = score_scenes(fx["good"], fx["film_two"], "equals")
        _run_score_base = _fake_score_base(("S4", "T5"))
        scenes_d, _ = score_scenes(fx["good"], fx["film_two"], "equals")
        check("SC-T5-scope", (scenes_c["S1"]["pass"] and done_c == 6,
                              "S1 passes though S09 fails T5 there, T5 not applicable"),
              (not scenes_d["S4"]["pass"], "S4 fails on T5"))

        check("DS-A3", (dead_stretch_count(fx["still"], []) == 1,
                        f"{dead_stretch_count(fx['still'], [])} piece, no sounds"),
              (dead_stretch_count(fx["still"], [30, 90]) == 0,
               f"{dead_stretch_count(fx['still'], [30, 90])} pieces, onsets at 30 and 90 cut it"))
        found = sound_onsets(fx["film_one"], fx["bursts"])
        missing = sound_onsets(fx["film_one"], fx["silent_signal"])
        check("DS-ONSET", (found == [30], f"onsets {found}"),
              (missing == [], f"onsets {missing}, sound left out"))

        _run_score_base = _fake_score_base(None)
        ok_out = score(fx["still_av"], fx["film_two"], fx["metrics"], fx["cal"])
        _run_score_base = _fake_score_base(("S2", "T1"))
        bad_out = score(fx["still_av"], fx["film_two"], fx["metrics"], fx["cal"])
        check("WIRE", (ok_out["dead_stretches"] == 0 and ok_out["scenes_done"] == 6
                       and ok_out["candidate8_readable"] is False,
                       f"dead {ok_out['dead_stretches']}, done {ok_out['scenes_done']}"),
              (bad_out["scenes_done"] == 5, f"done {bad_out['scenes_done']}"))

        argv = ["--video", str(fx["still_av"]), "--film-md", str(fx["film_two"]),
                "--metrics", str(fx["metrics"])]
        with contextlib.redirect_stdout(io.StringIO()):
            rc_ok = main(argv + ["--calibration", str(fx["cal"])])
            rc_missing = main(argv + ["--calibration", str(TESTDATA / "absent.json")])
        check("CAL", (rc_ok == 0, f"exit {rc_ok} with calibration"),
              (rc_missing == EXIT_BAD_INPUT, f"exit {rc_missing} without calibration"))
    finally:
        _run_score_base, asset_dir = real_run, real_dir

    for line in lines:
        print(line)
    return 0 if all(line.startswith("PASS") for line in lines) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
