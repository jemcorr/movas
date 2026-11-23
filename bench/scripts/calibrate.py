#!/usr/bin/env python3
"""S14 calibrate: rubric 2.11 and amendments A3, A5, A7, A8 and A15, per arm.

Usage:
    uv run scripts/calibrate.py run --arm NAME --arm-json ARM.json --tree TREE \
        --film-md FILM.md --metrics text-metrics.json --notes-md NOTES.md \
        --assets-dir ASSETS --out DIR
    uv run scripts/calibrate.py block-a --calibration C1.json ... --out calibration-block-a.json
    uv run scripts/calibrate.py --self-test

`run` renders the arm's untouched reference cut, runs the checks in the order of
2.11, and writes `calibration.json` into DIR. A failing rule names itself in
`stopped_at` and ends the run. `block-a` joins the five arms' files.

Exit 0: the script ran (rule results are in the JSON). Exit 2: bad input.
Exit 3: internal error, or a helper script or render failed.
"""
import argparse
import json
import math
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import benchlib
from benchlib import chat, lock, machine, media, ocr, record, sandbox, spec, vis

import score_first_cut

EXIT_OK, EXIT_BAD, EXIT_INTERNAL = 0, 2, 3
SCRIPTS = Path(__file__).resolve().parent
PREPARE = SCRIPTS / "prepare.py"
LOCK = benchlib.BENCH / "log" / "render.lock"
TESTDATA = SCRIPTS / "testdata" / "S14"
FPS = 30
G1_RUNS = 5
G1_RANGE_LIMIT = 0.10
DOLLY_FIRST, DOLLY_LAST = 900, 1259
DOLLY_TOL = 0.20
ARRIVALS_WANT = [195, 225, 255, 300, 345, 405, 465, 525, 570]
ARRIVALS_TOL = 1
NOTE_IDS = ["N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8"]
GATES = ("N7", "N8")
T_RULES = ("T1", "T2", "T3", "T4", "T5", "T6")
BLOCK_A_RULES = ("T1", "T2", "T3", "T4", "T5")
F1_BUTTON_ID, F1_BUBBLE_ID = "s6.btn", "s2.b4"
F1_BUTTON_FRAME, F1_BUBBLE_FRAME, F1_BUBBLE_FROM_BOTTOM = 1780, 500, 4
SCENE_KEY = re.compile(r"^S\d+$")
CHECK_TIMEOUT_S = 600


class BadInput(Exception):
    """A path, key or file is missing or wrong. Exit 2."""


class Internal(Exception):
    """A helper script, a render or a tool failed after the input was accepted. Exit 3."""


class Stop(Exception):
    """A rule failed: the block ends here. `rule` names it."""

    def __init__(self, rule):
        super().__init__(rule)
        self.rule = rule


def log(message):
    """Write a progress line to stderr."""
    print(message, file=sys.stderr)


def rule(name, passed, measured, expected, detail=""):
    """Return one rule result in the shape of the scorer (section 1 of the rubric)."""
    return {"rule": name, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


def load_json(path, what):
    """Return the parsed JSON of `path`; BadInput when it is missing or not JSON."""
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"{what} {p} is missing")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BadInput(f"{what} {p} is not JSON: {exc}") from exc


def write_json(path, obj):
    """Write `obj` with sorted keys and 2-space indent. A record already there is moved aside first
    (`benchlib.supersede`, ruling 4)."""
    benchlib.supersede(Path(path))
    Path(path).write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def render_tokens(arm, key):
    """Return the command under arm['render'][key] as a token list."""
    value = arm.get("render", {}).get(key)
    if isinstance(value, list) and value and all(isinstance(t, str) for t in value):
        return list(value)
    if isinstance(value, str) and value.strip():
        return shlex.split(value)
    raise BadInput(f"render.{key} is not a command in the arm JSON")


def uv_env():
    """Environment for `uv run` in the bench's scripts folder, with the scorer's uv cache."""
    return {**os.environ, "UV_CACHE_DIR": str(benchlib.BENCH / "tools" / "_scorer" / "uv-cache")}


def run_script(name, args, out_path):
    """Run one of the scorer's scripts with `--out`, and return its JSON.

    Exit 2 of the helper is bad input here, any other failure is internal.
    """
    cmd = ["uv", "run", str(SCRIPTS / name), *args, "--out", str(out_path)]
    p = subprocess.run(cmd, cwd=str(SCRIPTS), env=uv_env(), capture_output=True, text=True)
    if p.returncode == EXIT_BAD:
        raise BadInput(f"{name} rejected its input: {p.stderr.strip()[-300:]}")
    if p.returncode != 0:
        raise Internal(f"{name} exited {p.returncode}: {p.stderr.strip()[-300:]}")
    return load_json(out_path, f"{name} output")


# Replaced by the self-test, so no video tool runs there.
RUN_SCRIPT = run_script


def rule_objects(obj, scene=None, out=None):
    """Return `(scene, rule object)` for every dict holding `rule` and `pass`.

    The scene is the `scene` field of the object, or else the nearest enclosing
    key that reads as a scene (S1, S2, ...). Objects with no scene give None.
    """
    if out is None:
        out = []
    if isinstance(obj, dict):
        if "rule" in obj and "pass" in obj:
            out.append((obj.get("scene") or scene, obj))
        for key, value in obj.items():
            rule_objects(value, key if SCENE_KEY.match(str(key)) else scene, out)
    elif isinstance(obj, list):
        for value in obj:
            rule_objects(value, scene, out)
    return out


def named(pairs, names):
    """Return the rule objects of `pairs` whose `rule` is one of `names`."""
    return [obj for _scene, obj in pairs if obj.get("rule") in names]


def scenes_passing(pairs, names):
    """Count the scenes whose rule objects in `names` all pass, with at least one T1 object.

    A scene with no `T1` object does not count. Scenes with a None name do not count.
    """
    by_scene = {}
    for scene, obj in pairs:
        if scene is None or obj.get("rule") not in names:
            continue
        by_scene.setdefault(scene, []).append(obj)
    count = 0
    for scene, objs in by_scene.items():
        has_t1 = any(o.get("rule") == "T1" for o in objs)
        if has_t1 and all(o["pass"] for o in objs):
            count += 1
    return count


def frame_at(path, n, box=None, gray=False):
    """Return frame `n` of the video at `path`, cropped to `box` when given."""
    for frame in media.frames(path, n, n, box=box, gray=gray):
        return frame
    raise Internal(f"frame {n} of {path} could not be decoded")


def dolly_dx_sum(frames):
    """Return the sum of the phase-correlation dx over consecutive frames (A5)."""
    total = 0.0
    for prev, cur in zip(frames, frames[1:]):
        dx, _dy = vis.shift(prev, cur)
        total += dx
    return total


def rule_dolly(dx_sum, travel):
    """A5: the size of the summed dx is within 20% of the travel in film.md."""
    ok = abs(abs(dx_sum) - travel) <= DOLLY_TOL * travel
    return rule("A5 dolly", ok, round(dx_sum, 3), travel,
                f"|sum| within {int(DOLLY_TOL * 100)}% of dolly_travel_px")


def rule_arrivals(got, want=ARRIVALS_WANT):
    """A7: the arrivals are the wanted frames, each within 1 frame, with none extra."""
    got = sorted(got)
    ok = len(got) == len(want) and all(abs(a - b) <= ARRIVALS_TOL for a, b in zip(got, want))
    return rule("A7 list arrivals", ok, got, list(want), "each within 1 frame, none extra")


def scene_range(film_md, scene):
    """Return `(first, last)` frames of `scene` from film-constants."""
    first, last = spec.load(film_md, "film-constants")["scenes"][scene]
    return int(first), int(last)


def median(values):
    """Return the median of a non-empty list of numbers."""
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def rule_g1(times):
    """2.11 step 5: the range of the five G1 times is within 10% of their median."""
    med = median(times)
    share = (max(times) - min(times)) / med if med > 0 else math.inf
    return rule("G1 five renders", share <= G1_RANGE_LIMIT, round(share, 4),
                G1_RANGE_LIMIT, "range / median, alone")


def rule_t_rules(pairs):
    """2.11 step 1: S09 rules T1 to T6 are each present and pass."""
    found = {}
    for obj in named(pairs, T_RULES):
        found.setdefault(obj["rule"], []).append(obj["pass"])
    missing = [r for r in T_RULES if r not in found]
    failing = [r for r, passes in found.items() if not all(passes)]
    ok = not missing and not failing
    return rule("S09 T1-T6", ok, {"missing": missing, "failing": failing},
                {"missing": [], "failing": []})


def rule_u(pairs):
    """2.11 step 2: rule U between two no-cache renders passes."""
    objs = named(pairs, ("U",))
    ok = bool(objs) and all(o["pass"] for o in objs)
    return rule("U between two no-cache renders", ok, [o["pass"] for o in objs], [True])


def rule_pins(pairs):
    """2.11 step 3: every pinned string reads, which is T1 on every pin at every sample frame."""
    objs = named(pairs, ("T1",))
    read = sum(1 for o in objs if o["pass"])
    ok = bool(objs) and read == len(objs)
    share = 100.0 * read / len(objs) if objs else 0.0
    return rule("pins read", ok, round(share, 3), 100.0, f"{read} of {len(objs)} T1 reads")


def rule_gates(note_results):
    """2.11 step 1: on the untouched cut the N7 and N8 gates fail.

    `note_results` maps a note id to its S10 output (schema bench-rules/1). A gate
    fails when S10 scores the note not correct (`correct` false). A gate with no
    output, or one S10 scores correct, fails this rule.
    """
    failing = [g for g in GATES
               if g not in note_results or note_results[g].get("correct") is not False]
    return rule("S10 N7 and N8 gates fail", not failing, failing, [], "S10 `correct` false for N7 and N8")


def rule_f1(button_ok, bubble_ok):
    """A15: on the half-size preview both F1 boxes read their base strings."""
    ok = bool(button_ok) and bool(bubble_ok)
    return rule("A15 F1 preview boxes", ok, {"button": bool(button_ok), "bubble": bool(bubble_ok)},
                {"button": True, "bubble": True})


def half_box(box):
    """Return a full-scale box at half scale, in whole pixels."""
    return [int(round(v / 2.0)) for v in box]


def f1_button_reads(preview, row, metrics):
    """Return True when the button box reads its string at the pinned frame, at half scale."""
    box = half_box(spec.spec_box(row, metrics))
    img = frame_at(preview, F1_BUTTON_FRAME, box=box)
    return ocr.equals(img, row["text_flat"])


def f1_bubble_reads(preview, arm, row):
    """Return True when bubble 4 from the bottom reads its base text at frame 500, at half scale."""
    chat_arm = arm["chat"]
    viewport = half_box(chat_arm["viewport"])
    half_arm = {"chat": {"viewport": viewport, "sent_rgb": chat_arm["sent_rgb"],
                         "recv_rgb": chat_arm["recv_rgb"]}}
    rgb = frame_at(preview, F1_BUBBLE_FRAME)
    bubbles = chat.locate(rgb, half_arm)
    if len(bubbles) < F1_BUBBLE_FROM_BOTTOM:
        return False
    x0, y0, x1, y1 = bubbles[-F1_BUBBLE_FROM_BOTTOM]["box"]
    return ocr.equals(np.asarray(rgb)[y0:y1, x0:x1], row["text_flat"])


def dead_stretch_onsets(video, film, assets_dir):
    """Return `(frames, missing, cues)`: the onsets S11 cuts the still pieces at (A3).

    This is S11's own `sound_onsets`, so calibration and S11 cut the same pieces:
    every sound-effect cue of `film.md`, searched in the mix with the music bed
    removed, frames in exact arithmetic. `assets_dir` holds `music/bed.wav` and the
    `sfx/` files that film-sfx-assets names. `missing` lists the cues not found.
    """
    try:
        frames, cues = score_first_cut.sound_onsets(film, media.audio(video), assets_dir)
    except score_first_cut.BadInput as exc:
        raise BadInput(str(exc))
    return frames, [c["id"] for c in cues if c["frame_found"] is None], cues


def block_a_mode(arms):
    """Return ('equals' | 'contains' | None) for the five arms' block A counts (A8).

    `equals` when every arm counts 6 with equals. Otherwise `contains` when every
    arm counts 6 with contains. Otherwise None, and the owner rules.
    """
    if all(a.get("scenes_equals") == 6 for a in arms.values()):
        return "equals"
    if all(a.get("scenes_contains") == 6 for a in arms.values()):
        return "contains"
    return None


def render(arm, arm_json_name, args, label, which, out_name, nocache):
    """Render one copy of the tree and return `{ok, path, seconds, folder, exit_code, record}`.

    The render folder is made by `prepare.py render-folder`. The command runs
    through `sandbox.wrap` in the folder's `work/`, with `sandbox.env`, under the
    render lock and the machine gate, timed by `machine.timed_run` (stdout and stderr
    apart, CPU time, peak RSS, load trace, machine state at start and end), whose
    record is kept as `render.json`. Its output must be `work/out/<out_name>`, and is
    listed in the folder's `artifacts.json`.
    """
    folder = Path(args.out) / "renders" / label
    if folder.exists():
        raise BadInput(f"{folder} already exists; remove it before a new run")
    folder.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(["uv", "run", str(PREPARE), "render-folder", str(args.tree),
                        "--arm", arm_json_name, "--out", str(folder)],
                       cwd=str(SCRIPTS), env=uv_env(), capture_output=True, text=True)
    if p.returncode != 0:
        raise Internal(f"prepare.py render-folder failed: {p.stderr.strip()[-300:]}")
    cmd = render_tokens(arm, which)
    if nocache:
        flag = arm.get("render", {}).get("nocache_flag")
        if not isinstance(flag, str) or not flag.strip():
            raise BadInput("render.nocache_flag is empty")
        cmd += shlex.split(flag)
    argv = sandbox.wrap(cmd, folder, arm)
    env = sandbox.env(arm, folder)
    work = folder / "work"
    with lock.held(LOCK):
        gate = machine.gate()
        rec = machine.timed_run(argv, work, env, folder, name="render", start_state=gate)
    write_json(folder / "render.json", rec)
    produced = work / "out" / out_name
    ok = rec["exit_code"] == 0 and produced.is_file()
    if ok:
        record.add_artifacts(folder, [(produced, "render-output")], "S14")
    return {"ok": ok, "path": str(produced), "seconds": rec["wall_s"], "folder": str(folder),
            "exit_code": rec["exit_code"], "record": str(folder / "render.json")}


def block_i_baseline(arm, folder):
    """Run every block I command of the clean cut and return its flags (2.11 step 4).

    `calls_model` commands are left out. Each record keeps the exit code and both
    output streams. Nothing is judged here.
    """
    work = Path(folder) / "work"
    records = []
    for group in ("note_loop", "full"):
        for item in arm.get("checks", {}).get(group, []):
            cmd = shlex.split(item["cmd"])
            argv = sandbox.wrap(cmd, Path(folder), arm)
            r = subprocess.run(argv, cwd=str(work), env=sandbox.env(arm, Path(folder)),
                               capture_output=True, text=True, timeout=CHECK_TIMEOUT_S)
            records.append({"group": group, "cmd": item["cmd"], "source": item.get("source", ""),
                            "exit_code": r.returncode, "stdout": r.stdout, "stderr": r.stderr})
    return records


def calibrate(args):
    """Run the calibration of one arm and write its calibration.json."""
    arm = load_json(args.arm_json, "arm JSON")
    for name, path in (("film.md", args.film_md), ("notes", args.notes_md),
                       ("metrics", args.metrics)):
        if not Path(path).is_file():
            raise BadInput(f"{name} {path} is missing")
    if not Path(args.tree).exists():
        raise BadInput(f"tree {args.tree} is missing")
    if not (Path(args.assets_dir) / "sfx").is_dir():
        raise BadInput(f"assets folder {args.assets_dir} has no sfx/")
    out = Path(args.out)
    if (out / "calibration.json").exists():
        raise BadInput(f"{out / 'calibration.json'} already exists")
    out.mkdir(parents=True, exist_ok=True)
    metrics = load_json(args.metrics, "metrics")
    film, notes = str(args.film_md), str(args.notes_md)
    record = {"arm": args.arm, "stopped_at": None, "rules": []}

    def check(r):
        record["rules"].append(r)
        if not r["pass"]:
            raise Stop(r["rule"])

    try:
        g1 = []
        for k in range(1, G1_RUNS + 1):
            res = render(arm, args.arm, args, f"g1-{k}", "master_matched", "master.mp4", nocache=True)
            if not res["ok"]:
                record["rules"].append(rule("render G1", False, res, True, f"G1 run {k}"))
                raise Stop("render G1")
            g1.append(res)
        record["g1"] = {"seconds": [r["seconds"] for r in g1], "median_s": median([r["seconds"] for r in g1])}
        video, second = g1[0]["path"], g1[1]["path"]
        log(f"renders done: {video}")

        s09 = RUN_SCRIPT("score_base.py", ["--video", video, "--film-md", film,
                                             "--arm-json", str(args.arm_json)],
                         out / "s09-reference.json")
        pairs = rule_objects(s09)
        check(rule_t_rules(pairs))
        check(rule_pins(pairs))

        u_run = RUN_SCRIPT("score_base.py", ["--video", second, "--film-md", film,
                                              "--arm-json", str(args.arm_json),
                                              "--reference", video],
                           out / "s09-u.json")
        check(rule_u(rule_objects(u_run)))

        note_results = {}
        for note in NOTE_IDS:
            note_results[note] = RUN_SCRIPT("score_note.py", ["--note", note, "--video", video,
                                                              "--reference", video,
                                                              "--notes-md", notes, "--film-md", film,
                                                              "--arm-json", str(args.arm_json)],
                                            out / f"s10-{note}.json")
        check(rule_gates(note_results))

        record["block_i_baseline"] = block_i_baseline(arm, g1[0]["folder"])

        check(rule_g1([r["seconds"] for r in g1]))

        dolly = spec.load(film, "film-s4")
        # A5: the series over S4 only, so the first pair is (900, 901), never the cut into S4.
        dolly_frames = list(media.frames(video, DOLLY_FIRST, DOLLY_LAST, box=dolly["dolly_crop"], gray=True))
        check(rule_dolly(dolly_dx_sum(dolly_frames), float(dolly["dolly_travel_px"])))

        s2_first, s2_last = scene_range(film, "S2")
        got = chat.arrivals(video, s2_first, s2_last, arm)
        check(rule_arrivals(got))

        block_pairs = rule_objects(RUN_SCRIPT("score_base.py", ["--video", video, "--film-md", film,
                                                                 "--spec-boxes", "48", "--t1-mode", "equals"],
                                             out / "s09-block-a-equals.json"))
        scenes_equals = scenes_passing(block_pairs, BLOCK_A_RULES)
        block_a = {"scenes_equals": scenes_equals}
        if scenes_equals < 6:
            contains_pairs = rule_objects(RUN_SCRIPT("score_base.py", ["--video", video, "--film-md", film,
                                                                        "--spec-boxes", "48", "--t1-mode", "contains"],
                                                    out / "s09-block-a-contains.json"))
            block_a["scenes_contains"] = scenes_passing(contains_pairs, BLOCK_A_RULES)
        record["block_a"] = block_a

        onsets, missing, cues = dead_stretch_onsets(video, film, args.assets_dir)
        pieces = vis.still_pieces(video, onsets, thr=1.0, min_len=60)
        record["dead_stretches"] = len(pieces)
        record["dead_stretch_pieces"] = pieces
        record["onset_frames"] = onsets
        record["sound_cues"] = cues
        record["sound_rows_not_found"] = missing

        preview = render(arm, args.arm, args, "preview", "preview", "preview.mp4", nocache=False)
        if not preview["ok"]:
            record["rules"].append(rule("render preview", False, preview, True, "half-size preview"))
            raise Stop("render preview")
        events = {e["id"]: e for e in spec.events(film)}
        button_ok = f1_button_reads(preview["path"], events[F1_BUTTON_ID], metrics)
        bubble_ok = f1_bubble_reads(preview["path"], arm, events[F1_BUBBLE_ID])
        check(rule_f1(button_ok, bubble_ok))
    except Stop as s:
        record["stopped_at"] = s.rule
        log(f"stopped at {s.rule}")
    write_json(out / "calibration.json", record)
    return EXIT_OK


def block_a_result(arms):
    """Return the block A reading of the five arms: `t1_mode`, `stopped` and `candidate8_readable`.

    `candidate8_readable` is false when any arm has 1 or more dead stretches (A3).
    """
    mode = block_a_mode(arms)
    return {"arms": arms, "t1_mode": mode, "stopped": mode is None,
            "candidate8_readable": all(a["dead_stretches"] == 0 for a in arms.values())}


def calibrate_block_a(args):
    """Join the five arms' calibration files into calibration-block-a.json (A8, A3)."""
    arms = {}
    for path in args.calibration:
        data = load_json(path, "calibration file")
        name = data.get("arm")
        if not name:
            raise BadInput(f"{path} has no arm name")
        if name in arms:
            raise BadInput(f"arm {name} appears twice")
        if "block_a" not in data or "dead_stretches" not in data:
            raise BadInput(f"{path} did not finish its calibration (stopped_at {data.get('stopped_at')})")
        arms[name] = {"scenes_equals": data["block_a"]["scenes_equals"],
                      "scenes_contains": data["block_a"].get("scenes_contains"),
                      "dead_stretches": data["dead_stretches"]}
    if len(arms) != 5:
        raise BadInput(f"block-a needs the five arms, got {len(arms)}")
    result = block_a_result(arms)
    if result["stopped"]:
        log("block A stopped: the arms do not agree on a T1 mode; the owner rules")
    write_json(args.out, result)
    return EXIT_OK


def main(argv):
    """Parse the command line and run the chosen block."""
    parser = argparse.ArgumentParser(description="S14 calibrate (rubric 2.11, A3, A5, A7, A8, A15).")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="cmd")
    run_p = sub.add_parser("run")
    for flag in ("--arm", "--arm-json", "--tree", "--film-md", "--metrics", "--notes-md", "--assets-dir", "--out"):
        run_p.add_argument(flag, required=True)
    block_p = sub.add_parser("block-a")
    block_p.add_argument("--calibration", action="append", required=True)
    block_p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.cmd is None:
        parser.error("give a command: run or block-a, or --self-test")
    try:
        if args.cmd == "run":
            return calibrate(args)
        return calibrate_block_a(args)
    except BadInput as exc:
        log(f"bad input: {exc}")
        return EXIT_BAD
    except Internal as exc:
        log(f"internal error: {exc}")
        return EXIT_INTERNAL


# ---------------------------------------------------------------- self-test

def _write_gray(path, frames):
    """Write uint8 gray frames losslessly with ffmpeg and return the path."""
    h, w = frames[0].shape
    data = np.stack(frames).astype(np.uint8).tobytes()
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
           "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(path)]
    subprocess.run(cmd, input=data, check=True)
    return path


def _pairs(obj):
    """Shortcut for `rule_objects` in the self-test."""
    return rule_objects(obj)


def _result(rules, scene=None):
    """Build a fake scorer output from `(rule, pass)` pairs under one scene."""
    body = [{"rule": r, "pass": p, "measured": None, "expected": None, "detail": ""} for r, p in rules]
    return {scene: body} if scene else {"results": body}


def case_dolly():
    """A5: the summed dx of a real shift matches the travel, and a wrong travel fails."""
    rng = np.random.default_rng(14)
    texture = rng.integers(0, 255, (120, 160)).astype(np.uint8)
    frames = [np.roll(texture, -2 * k, axis=1) for k in range(6)]
    total = dolly_dx_sum(frames)
    ok_pass = rule_dolly(total, 10.0)["pass"] and rule_dolly(-18.0, 20.0)["pass"]
    ok_fail = not rule_dolly(-10.0, 20.0)["pass"] and not rule_dolly(total, 30.0)["pass"]
    return ok_pass and ok_fail


def case_arrivals():
    """A7: the wanted list passes with 1 frame of jitter, and a missing or extra arrival fails."""
    jitter = [a + 1 for a in ARRIVALS_WANT]
    missing = ARRIVALS_WANT[:-1]
    extra = ARRIVALS_WANT + [600]
    return (rule_arrivals(ARRIVALS_WANT)["pass"] and rule_arrivals(jitter)["pass"]
            and not rule_arrivals(missing)["pass"] and not rule_arrivals(extra)["pass"])


def case_g1():
    """2.11 step 5: a 2% range passes, and a 20% range fails."""
    return (rule_g1([10.0, 10.1, 9.9, 10.05, 10.0])["pass"]
            and not rule_g1([10.0, 12.0, 10.0, 11.0, 10.0])["pass"])


def case_t_rules():
    """2.11 step 1: T1 to T6 all pass; a failing or missing T6 fails the rule."""
    all_pass = _pairs(_result([(t, True) for t in T_RULES], "S1"))
    one_fail = _pairs(_result([(t, t != "T6") for t in T_RULES], "S1"))
    missing = _pairs(_result([(t, True) for t in T_RULES[:-1]], "S1"))
    return (rule_t_rules(all_pass)["pass"] and not rule_t_rules(one_fail)["pass"]
            and not rule_t_rules(missing)["pass"])


def case_pins():
    """2.11 step 3: every pin read passes; one unread pin fails."""
    all_read = _pairs(_result([("T1", True)] * 4))
    one_miss = _pairs(_result([("T1", True)] * 3 + [("T1", False)]))
    return rule_pins(all_read)["pass"] and not rule_pins(one_miss)["pass"]


def case_u():
    """2.11 step 2: rule U passes between two renders; a failing U fails."""
    return (rule_u(_pairs(_result([("U", True)])))["pass"]
            and not rule_u(_pairs(_result([("U", False)])))["pass"])


def case_gates():
    """2.11 step 1: S10 scores N7 and N8 not correct on the unchanged cut; a correct gate,
    or a missing one, fails the rule. Nested S09 rules named like a gate do not count."""
    nested = {"schema": "bench-rules/1", "correct": False,
              "results": [{"rule": "N7.x", "pass": False}],
              "s09": {"results": [{"rule": "T1", "scene": "S5", "pass": True}]}}
    closed = {"N7": nested, "N8": {"correct": False, "results": []}}
    open_gate = {"N7": {"correct": True, "results": []}, "N8": {"correct": False, "results": []}}
    missing = {"N8": {"correct": False, "results": []}}
    return (rule_gates(closed)["pass"] and not rule_gates(open_gate)["pass"]
            and not rule_gates(missing)["pass"])


def case_dolly_range():
    """A5: the dolly series starts at S4's first frame, so the cut into S4 is no pair."""
    film = _brief()
    first, last = scene_range(film, "S4")
    src = Path(__file__).read_text(encoding="utf-8")
    return (first, last) == (DOLLY_FIRST, DOLLY_LAST) and "DOLLY_FIRST - 1" not in src.replace(
        '"DOLLY_FIRST - 1" not in', "")


def case_arrivals_range():
    """A7: arrivals are read over S2 only; frame 0 is never the first frame read."""
    film = _brief()
    first, last = scene_range(film, "S2")
    calls = []
    real = chat.arrivals
    chat.arrivals = lambda path, a, b, arm: calls.append((a, b)) or []
    try:
        chat.arrivals("v.mp4", *scene_range(film, "S2"), {})
    finally:
        chat.arrivals = real
    return calls == [(first, last)] and first > 0 and last < 1799


def case_onsets_shared():
    """A3: calibration cuts pieces at S11's onsets, every sfx cue (a text row's pop too);
    a silent mix gives no onset and names the cues not found."""
    folder = TESTDATA / "onsets"
    (folder / "sfx").mkdir(parents=True, exist_ok=True)
    film = folder / "film.md"
    film.write_text("\n".join([
        "```csv film-sfx-assets", "name,file,seconds,source", "click,sfx/click.wav,0.05,test", "```",
        "```csv film-events",
        "id,scene,first,last,kind,text,font,colour,geometry,entrance,sfx,level",
        "s1.t,S1,30,119,text,Hi,800/96/120,paper,L90 T620,pop,click,0.5", "```", ""]), encoding="utf-8")
    sr = 48000
    rng = np.random.default_rng(5)
    burst = rng.standard_normal(2400).astype(np.float32) * 0.5
    _write_wav(folder / "sfx" / "click.wav", burst, sr)
    mix = np.zeros(sr * 3, np.float32)
    mix[sr:sr + 2400] += burst
    loud = _write_av(folder / "loud.mkv", mix, sr)
    quiet = _write_av(folder / "quiet.mkv", np.zeros(sr * 3, np.float32), sr)
    got, missing, _ = dead_stretch_onsets(loud, film, folder)
    none, missing_q, _ = dead_stretch_onsets(quiet, film, folder)
    return got == [30] and missing == [] and none == [] and missing_q == ["s1.t"]


def case_render_logs():
    """Ruling 4 and the machine gate: a render keeps stdout and stderr apart and keeps the gate
    record; a second render into the same folder is refused, not overwritten."""
    import types
    out = TESTDATA / "render-logs"
    if out.exists():
        benchlib.supersede(out)
    stubs = {"run": subprocess.run, "gate": machine.gate, "held": lock.held,
             "wrap": sandbox.wrap, "env": sandbox.env, "timed": machine.timed_run}

    class Held:
        def __init__(self, _p):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_run(argv, cwd=None, **kw):
        if "render-folder" in argv:
            (Path(argv[argv.index("--out") + 1]) / "work" / "out").mkdir(parents=True)
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError("the render must go through machine.timed_run")

    def fake_timed(argv, cwd, env, out_dir, name="render", start_state=None, timeout=None):
        (Path(cwd) / "out" / "master.mp4").write_bytes(b"x")
        (Path(out_dir) / f"{name}.stdout.log").write_text("OUT")
        (Path(out_dir) / f"{name}.stderr.log").write_text("ERR")
        return {"argv": argv, "exit_code": 0, "wall_s": 1.5, "start_state": start_state}

    subprocess.run, machine.gate, lock.held = fake_run, (lambda: {"load1": 0.1}), Held
    machine.timed_run = fake_timed
    sandbox.wrap, sandbox.env = (lambda cmd, folder, arm: cmd), (lambda arm, folder: {})
    try:
        args = types.SimpleNamespace(out=str(out), tree="tree")
        arm = {"render": {"master_matched": "render --master"}}
        res = render(arm, "a", args, "g1-1", "master_matched", "master.mp4", nocache=False)
        folder = Path(res["folder"])
        kept = json.loads((folder / "render.json").read_text())
        listed = [f["path"] for f in json.loads((folder / "artifacts.json").read_text())["files"]]
        apart = ((folder / "render.stdout.log").read_text() == "OUT"
                 and (folder / "render.stderr.log").read_text() == "ERR"
                 and kept["start_state"] == {"load1": 0.1} and res["seconds"] == 1.5
                 and listed == [str(Path(res["path"]).resolve())])
        try:
            render(arm, "a", args, "g1-1", "master_matched", "master.mp4", nocache=False)
            refused = False
        except BadInput:
            refused = True
    finally:
        subprocess.run, machine.gate, lock.held = stubs["run"], stubs["gate"], stubs["held"]
        sandbox.wrap, sandbox.env = stubs["wrap"], stubs["env"]
        machine.timed_run = stubs["timed"]
    return res["ok"] and apart and refused


def _brief():
    """Return the path of the bench brief, which holds film.md."""
    return str(benchlib.BENCH.parent / "docs" / "bench" / "brief.md")


def _write_wav(path, x, sr):
    """Write mono float samples as a 16-bit stereo WAV."""
    import wave
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.stack([pcm, pcm], 1).tobytes())
    return path


def _write_av(path, x, sr):
    """Write a black 64x64 30 fps video with `x` as its AAC-free PCM audio, and return the path."""
    wav = _write_wav(Path(str(path) + ".wav"), x, sr)
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
           f"color=black:s=64x64:r={FPS}:d={len(x) / sr}", "-i", str(wav),
           "-c:v", "ffv1", "-c:a", "pcm_s16le", "-shortest", str(path)]
    subprocess.run(cmd, check=True)
    return str(path)


def case_f1():
    """A15: the two F1 reads are real OCR on a drawn half-size button; a miss fails the rule."""
    font = ImageFont.load_default(size=60)
    canvas = Image.new("L", (600, 132), 255)
    ImageDraw.Draw(canvas).text((10, 10), "See the collection", fill=0, font=font)
    img = np.asarray(canvas.convert("RGB"))
    other = Image.new("L", (600, 132), 255)
    ImageDraw.Draw(other).text((10, 10), "Order now", fill=0, font=font)
    read_yes = ocr.equals(img, "See the collection")
    read_no = ocr.equals(np.asarray(other.convert("RGB")), "See the collection")
    return (read_yes and not read_no and rule_f1(True, True)["pass"]
            and not rule_f1(True, False)["pass"])


def case_block_a_mode():
    """A8: all six with equals gives equals, five with equals and six with contains gives
    contains, and a split gives no mode."""
    def arm(eq, ct=None):
        return {"scenes_equals": eq, "scenes_contains": ct, "dead_stretches": 0}
    equals = {f"a{i}": arm(6) for i in range(5)}
    contains = {f"a{i}": arm(5, 6) for i in range(5)}
    split = {f"a{i}": arm(6) for i in range(4)}
    split["a4"] = arm(5, 5)
    return (block_a_mode(equals) == "equals" and block_a_mode(contains) == "contains"
            and block_a_mode(split) is None)


def case_candidate8():
    """A3: candidate 8 reads when no arm has a dead stretch; one dead stretch makes it unreadable."""
    clean = {f"a{i}": {"scenes_equals": 6, "scenes_contains": None, "dead_stretches": 0} for i in range(5)}
    dirty = dict(clean)
    dirty["a4"] = {"scenes_equals": 6, "scenes_contains": None, "dead_stretches": 1}
    return block_a_result(clean)["candidate8_readable"] and not block_a_result(dirty)["candidate8_readable"]


def case_scenes_count():
    """A8: scenes whose T1 and other rules all pass are counted; a scene with a failing T1 is not."""
    good = _pairs({"S1": [{"rule": "T1", "pass": True}], "S2": [{"rule": "T1", "pass": True},
                                                               {"rule": "T2", "pass": True}]})
    bad = _pairs({"S1": [{"rule": "T1", "pass": True}], "S2": [{"rule": "T1", "pass": False}],
                  "S3": [{"rule": "T2", "pass": True}]})
    return scenes_passing(good, BLOCK_A_RULES) == 2 and scenes_passing(bad, BLOCK_A_RULES) == 1


def case_dead_stretches():
    """A3: a 90-frame still with no onset is one piece; an onset at frame 45 cuts it into two short pieces."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(3)
    still = [np.zeros((64, 64), np.uint8)] * 90
    moving = [rng.integers(0, 255, (64, 64)).astype(np.uint8) for _ in range(90)]
    path = _write_gray(TESTDATA / "still_then_move.mkv", still + moving)
    one = vis.still_pieces(path, [])
    cut = vis.still_pieces(path, [45])
    return len(one) == 1 and len(cut) == 0


CASES = [
    ("A5 dolly", case_dolly),
    ("A7 list arrivals", case_arrivals),
    ("G1 five renders", case_g1),
    ("S09 T1-T6", case_t_rules),
    ("pins read", case_pins),
    ("U between renders", case_u),
    ("S10 N7 and N8 gates", case_gates),
    ("A5 dolly range", case_dolly_range),
    ("A7 arrivals range", case_arrivals_range),
    ("A3 onsets shared with S11", case_onsets_shared),
    ("render logs and gate", case_render_logs),
    ("A15 F1 preview boxes", case_f1),
    ("A8 block A mode", case_block_a_mode),
    ("A3 candidate 8", case_candidate8),
    ("A8 scenes count", case_scenes_count),
    ("A3 dead stretches", case_dead_stretches),
]


def self_test():
    """Run every check, print one line each, and return 0 when all pass."""
    failed = 0
    for name, fn in CASES:
        try:
            ok = bool(fn())
        except Exception as exc:  # a check that raises is a failure, with its cause printed
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            failed += 1
            continue
        print(f"{'ok  ' if ok else 'FAIL'} {name}: passing case and failing case")
        failed += 0 if ok else 1
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
