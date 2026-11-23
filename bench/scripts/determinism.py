#!/usr/bin/env python3
"""S18 determinism.py: block K, rubric 2.8 with A13 and A14 (harness 7 S18, section 3.9).

  determinism.py run --arm-json PATH --ref-tree DIR --film-md PATH [--out PATH]
  determinism.py compare A B [--film-md PATH]   class of one pair of videos, per scene of film.md
                                                 (the whole file as one scene without --film-md)
  determinism.py --self-test

`--out` defaults to render/K/<arm>/determinism.json, the path S15 reads (key `k4`
with `pass_n1`, `pass_n3`; `compare` prints JSON with key `class`). Every render
passes the lock and the machine gate (the disk gate included) and is timed by
`benchlib.machine.timed_run`: wall, exit code, CPU time, peak RSS, load trace, the
machine state before and after, stdout and stderr apart. Each comparison keeps its
per-frame data (both framemd5 lists and the PSNR of every frame) in
`compare-<label>.json` beside the output, so which frames differ can be read later.

Exit codes: 0 ran (rule results do not change it), 2 bad input, 3 internal error or a failed self-test.

Paths the spec leaves open:
  - Patches named in the arm JSON resolve against `<folder of the arm JSON>/<arm>/`, as bench_render.py does.
  - Each render folder is `<folder of --out>/<tag>/`, made by `prepare.py render-folder`.
  - Renders run through `sandbox.wrap` with the mode of `log/run-mode.json`, and with no fixture exception.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

import benchlib
from benchlib import lock, machine, media, record, sandbox, spec, vis

PSNR_LIMIT = 50.0
LEAK_RUN = 10
DIFFERS_MIN = 3
NOISE_MIN = 1
K4_CLASSES = ("identical", "noise")
RANK = {"identical": 0, "noise": 1, "differs": 2, "leak": 3, "missing": 4}
S4_MAX = 2
STORED_MODE = {"sandbox": "srt", "account": "account"}
PREPARE = Path(__file__).resolve().parent / "prepare.py"
TESTDATA = Path(__file__).resolve().parent / "testdata" / "S18"


class BadInput(Exception):
    """Exit 2."""


class Internal(Exception):
    """Exit 3."""


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def read_json(path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BadInput(f"cannot read JSON {path}: {exc}") from exc


def write_json(path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- classes (2.8)

def longest_run(flags) -> int:
    best = run = 0
    for flag in flags:
        run = run + 1 if flag else 0
        best = max(best, run)
    return best


def classify(scenes) -> str:
    """The class of 2.8 on the tolerant reading. Each scene holds `tolerant_differing` and `tolerant_longest_run`."""
    if any(s["tolerant_longest_run"] >= LEAK_RUN for s in scenes):
        return "leak"
    if any(s["tolerant_differing"] >= DIFFERS_MIN for s in scenes):
        return "differs"
    if any(s["tolerant_differing"] >= NOISE_MIN for s in scenes):
        return "noise"
    return "identical"


def worst_class(classes) -> str:
    classes = list(classes)
    return max(classes, key=lambda c: RANK[c]) if classes else "missing"


def k4_class_ok(cls) -> bool:
    return cls in K4_CLASSES


def s4_ok(counts) -> bool:
    return all(c is not None and c <= S4_MAX for c in counts)


def k4_verdict(n1_class, n3_class, s4_n1, s4_n3) -> dict:
    """The K4 pass of A13: both patch comparisons in class identical or noise; S4 at most 2 frames in both."""
    pass_n1 = k4_class_ok(n1_class)
    pass_n3 = k4_class_ok(n3_class)
    return {"pass_n1": pass_n1, "pass_n3": pass_n3, "pass": pass_n1 and pass_n3,
            "s4_pass": s4_ok([s4_n1, s4_n3])}


# ---------------------------------------------------------------- comparisons

def frame_md5s(path) -> list:
    """The md5 of every decoded frame of the first video stream, from ffmpeg `framemd5`."""
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v:0",
                           "-an", "-f", "framemd5", "-"], capture_output=True, check=False)
    if proc.returncode != 0:
        raise Internal(f"framemd5 failed on {path}: {proc.stderr.decode('utf-8', 'replace')[-300:]}")
    out = []
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        if line and not line.startswith("#"):
            out.append(line.rsplit(",", 1)[1].strip())
    return out


def read_raw(path):
    """The non-blank lines of a raw-hash file (one hash per frame), or None when the file is missing."""
    if path is None or not Path(path).is_file():
        return None
    return [ln.strip() for ln in Path(path).read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]


def film_scenes(film_md) -> dict:
    """The scene ranges of film.md, `film-constants` scenes, as {id: (first, last)} with both frames included."""
    try:
        scenes = spec.load(film_md, "film-constants")["scenes"]
        return {sid: (int(rng[0]), int(rng[1])) for sid, rng in scenes.items()}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BadInput(f"no scenes in {film_md}: {exc}") from exc


def compare_files(a, b, scenes=None, raw_a=None, raw_b=None, keep=None) -> dict:
    """Compare two videos per scene: strict (framemd5), tolerant (PSNR under 50 dB), file md5, and raw hashes if given.

    Frames a scene holds beyond either file count as differing. A file that is missing gives class missing.
    With `scenes` None the whole file is one scene. With `keep` a path, the per-frame
    data (both framemd5 lists, the PSNR values per scene, the raw hash lists) is
    written there as JSON, and the result names the file.
    """
    if a is None or b is None or not Path(a).is_file() or not Path(b).is_file():
        return {"class": "missing", "file_bytes_equal": False, "scenes": {}, "detail": "a file is missing"}
    a, b = Path(a), Path(b)
    info_a, info_b = media.probe(a), media.probe(b)
    na, nb = info_a["frames"], info_b["frames"]
    if scenes is None:
        scenes = {"film": (0, max(na, nb, 1) - 1)}
    same_size = (info_a["width"], info_a["height"]) == (info_b["width"], info_b["height"])
    avail = min(na, nb)
    strict_a = strict_b = None
    if same_size:
        strict_a, strict_b = frame_md5s(a), frame_md5s(b)
    stats, per_frame = {}, {}
    for sid, (first, last) in scenes.items():
        length = last - first + 1
        if not same_size:
            strict = tolerant = run = length
        else:
            strict = sum(1 for i in range(first, last + 1)
                         if i >= len(strict_a) or i >= len(strict_b) or strict_a[i] != strict_b[i])
            upto = min(last, avail - 1)
            values = vis.psnr_frames(a, b, first, upto) if upto >= first else []
            per_frame[sid] = {"first": first, "psnr_db": [None if v is None else float(v) for v in values]}
            flags = [v < PSNR_LIMIT for v in values]
            flags += [True] * (last - max(upto, first - 1))
            tolerant = sum(flags)
            run = longest_run(flags)
        entry = {"strict_differing": strict, "tolerant_differing": tolerant, "tolerant_longest_run": run}
        if raw_a is not None and raw_b is not None:
            entry["raw_differing"] = sum(1 for i in range(first, last + 1)
                                         if i >= len(raw_a) or i >= len(raw_b) or raw_a[i] != raw_b[i])
        stats[sid] = entry
    result = {
        "class": classify(stats.values()),
        "file_bytes_equal": record.sha256(a) == record.sha256(b),
        "frames": {"a": na, "b": nb},
        "same_size": same_size,
        "scenes": stats,
        "strict_worst": max(s["strict_differing"] for s in stats.values()),
        "tolerant_worst": max(s["tolerant_differing"] for s in stats.values()),
    }
    if any("raw_differing" in s for s in stats.values()):
        result["raw_hash"] = {"used": True, "worst": max(s["raw_differing"] for s in stats.values())}
    else:
        result["raw_hash"] = {"used": False}
    if keep is not None:
        keep = Path(keep)
        if keep.exists():
            record.keep_aside(keep)
        write_json(keep, {"a": str(a), "b": str(b), "framemd5_a": strict_a, "framemd5_b": strict_b,
                          "psnr_limit_db": PSNR_LIMIT, "scenes": per_frame, "raw_a": raw_a, "raw_b": raw_b})
        result["per_frame_file"] = str(keep)
    return result


def build_segment(src, first, last, dst) -> Path:
    """Write frames first to last of `src` to `dst` as lossless ffv1, renumbered from 0 (frame-exact)."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    graph = f"select='between(n,{first},{last})',setpts=PTS-STARTPTS"
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vf", graph,
                           "-an", "-c:v", "ffv1", str(dst)], capture_output=True, check=False)
    if proc.returncode != 0:
        raise Internal(f"segment {first}-{last} failed: {proc.stderr.decode('utf-8', 'replace')[-300:]}")
    return dst


# ---------------------------------------------------------------- rendering

def tokens(value, what) -> list:
    if isinstance(value, list) and value and all(isinstance(t, str) for t in value):
        return list(value)
    if isinstance(value, str) and value.strip():
        return shlex.split(value)
    raise BadInput(f"{what} is empty or not a command")


def thread_fields(arm, name):
    render = arm.get("render") or {}
    for key in ("threads_per_encoder", "encoder_processes"):
        if render.get(key) is None:
            raise BadInput(f"arm {name} does not state render.{key} (rubric A14)")
    return render["threads_per_encoder"], render["encoder_processes"]


def new_folder(ctx, tag: str) -> Path:
    folder = ctx["out_dir"] / tag
    if folder.exists():
        raise BadInput(f"{folder} already exists; move it away before a new run")
    proc = subprocess.run([sys.executable, str(PREPARE), "render-folder", str(ctx["tree"]),
                           "--arm", ctx["name"], "--out", str(folder)],
                          capture_output=True, text=True, check=False)
    if proc.returncode == 2:
        raise BadInput(f"render-folder refused: {proc.stderr.strip()}")
    if proc.returncode != 0:
        raise Internal(f"render-folder exited {proc.returncode}: {proc.stderr.strip()}")
    if not (folder / "work").is_dir():
        raise Internal(f"render-folder made no work/ in {folder}")
    return folder


def apply_patch(ctx, work: Path, key: str) -> None:
    rel = ctx["patches"][key]
    patch = ctx["arm_dir"] / rel
    proc = subprocess.run(["patch", "-p1", "--batch", "--no-backup-if-mismatch", "-d", str(work), "-i", str(patch)],
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise BadInput(f"patch {key} did not apply: {proc.stdout}{proc.stderr}".strip())


def raw_tokens(ctx, folder: Path, tag: str):
    """The raw-hash flag for one render, with its file in work/. ([], None) when the arm has no raw-hash flag."""
    template = ctx["raw_template"]
    if not template:
        return [], None
    path = folder / "work" / f"raw-{tag}.txt"
    return shlex.split(template.replace("{out}", str(path))), path


def do_render(ctx, cell: str, tag: str, folder: Path, argv: list, raw_path) -> dict:
    """Run one render command through sandbox.wrap in the folder's work/. Return its row, output and raw hashes."""
    work = folder / "work"
    arm = ctx["arm"]
    env = sandbox.env(arm, folder)
    fails = sandbox.env_check(env, arm, folder)
    if fails:
        raise BadInput("launch environment check failed: " + "; ".join(fails))
    wrapped = sandbox.wrap(argv, folder, arm, run_mode=ctx["mode"])
    log(f"rendering {tag}")
    with lock.held(Path(benchlib.BENCH) / "log" / "busy.lock"):
        try:
            state = ctx["gate"]()
        except machine.DiskLow as exc:
            raise BadInput(f"disk gate: {exc}") from exc
        rec = machine.timed_run(wrapped, work, env, folder, name=f"render-{cell}", start_state=state)
    produced = work / "out" / "master.mp4"
    output = produced if produced.is_file() else None
    row = {
        "tag": tag,
        "cell": cell,
        "command": shlex.join(argv),
        "srt": wrapped != argv,
        **{k: v for k, v in rec.items() if k != "argv"},
        "threads_per_encoder": ctx["threads"],
        "encoder_processes": ctx["processes"],
        "output": str(output) if output else None,
        "output_sha256": record.sha256(output) if output else None,
        "output_bytes": output.stat().st_size if output else None,
        "raw_hash_file": str(raw_path) if raw_path else None,
        "folder": str(folder),
    }
    if output:
        record.add_artifacts(folder, [(output, "render-output")], "S18")
    ctx["rows"].append(row)
    return {"row": row, "output": output, "raw": read_raw(raw_path), "folder": folder}


def render(ctx, cell: str, tag: str, argv: list, patch=None) -> dict:
    folder = new_folder(ctx, tag)
    if patch:
        apply_patch(ctx, folder / "work", patch)
    flags, raw_path = raw_tokens(ctx, folder, tag)
    return do_render(ctx, cell, tag, folder, argv + flags, raw_path)


def _label_file(label: str) -> str:
    return "compare-" + "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label) + ".json"


def compare_renders(ctx, ra: dict, rb: dict, label: str) -> dict:
    result = compare_files(ra["output"], rb["output"], ctx["scenes"], raw_a=ra["raw"], raw_b=rb["raw"],
                           keep=ctx["out_dir"] / _label_file(label))
    result["label"] = label
    return result


def run_k1(ctx) -> dict:
    masters = [render(ctx, "K1", f"K1-{i}", ctx["base"] + ctx["nocache"]) for i in (1, 2, 3)]
    ctx["masters"] = masters
    pairs = [compare_renders(ctx, masters[i], masters[j], f"K1-{i + 1} vs K1-{j + 1}")
             for i, j in ((0, 1), (0, 2), (1, 2))]
    return {"pairs": pairs, "class": worst_class(p["class"] for p in pairs),
            "file_bytes_equal": all(p["file_bytes_equal"] for p in pairs)}


def run_k2(ctx) -> dict:
    flag = str(ctx["render"].get("one_worker_flag") or "").strip()
    if not flag:
        return {"skipped": "render.one_worker_flag is empty, so the arm cannot set one worker (rubric 2.4 pattern)",
                "default_workers": ctx["render"].get("default_workers")}
    one = render(ctx, "K2", "K2-one-worker", ctx["base"] + ctx["nocache"] + shlex.split(flag))
    cmp = compare_renders(ctx, one, ctx["masters"][0], "K2-one-worker vs K1-1 (default workers)")
    cmp["one_worker_flag"] = flag
    cmp["default_workers"] = ctx["render"].get("default_workers")
    return cmp


def run_k3(ctx) -> dict:
    template = ctx["render"].get("scene_alone")
    if not template:
        return {"skipped": "render.scene_alone is empty, so no scene can be rendered alone"}
    if not isinstance(template, str):
        raise BadInput("render.scene_alone must be a string with {first} and {last}")
    m1 = ctx["masters"][0]
    results = {}
    for sid, (first, last) in ctx["scenes"].items():
        length = last - first + 1
        text = template.replace("{first}", str(first)).replace("{last}", str(last))
        alone = render(ctx, "K3", f"K3-{sid}", tokens(text, "render.scene_alone") + ctx["nocache"])
        if m1["output"] and alone["output"]:
            seg = build_segment(m1["output"], first, last, alone["folder"] / "segment.mkv")
            m1_raw = m1["raw"][first:last + 1] if m1["raw"] is not None else None
            results[sid] = compare_files(alone["output"], seg, {sid: (0, length - 1)},
                                         raw_a=alone["raw"], raw_b=m1_raw,
                                         keep=ctx["out_dir"] / _label_file(f"K3-{sid} vs K1-1"))
        else:
            results[sid] = {"class": "missing", "file_bytes_equal": False, "scenes": {}, "detail": "no output"}
    return {"scenes": results, "class": worst_class(r["class"] for r in results.values()),
            "file_bytes_equal": all(r["file_bytes_equal"] for r in results.values())}


def run_k4(ctx, key: str):
    """A cached render of the patched source against a no-cache render of the same source (A13)."""
    tag_c, tag_n = f"K4-{key}-cached", f"K4-{key}-nocache"
    folder_c = new_folder(ctx, tag_c)
    if ctx["incremental"]:
        warm = do_render(ctx, "K4-warm", f"{tag_c}-warm", folder_c, ctx["base"], None)
        if warm["output"]:
            warm["output"].rename(warm["output"].with_name("warm-master.mp4"))
            warm["row"]["output"] = None
            warm["row"]["note"] = "warm render on the unpatched cut, filling the cache; not compared"
    apply_patch(ctx, folder_c / "work", key)
    flags, raw_c = raw_tokens(ctx, folder_c, tag_c)
    cached = do_render(ctx, "K4-cached", tag_c, folder_c, ctx["base"] + flags, raw_c)
    nocache = render(ctx, "K4-nocache", tag_n, ctx["base"] + ctx["nocache"], patch=key)
    cmp = compare_renders(ctx, cached, nocache, f"K4 {key}: cached vs no-cache")
    s4 = cmp["scenes"].get("S4", {}).get("tolerant_differing") if "S4" in ctx["scenes"] else None
    cmp["s4_tolerant_differing"] = s4
    return cmp


def scenes_out(scenes) -> dict:
    return {sid: [first, last] for sid, (first, last) in scenes.items()}


def cmd_run(args) -> int:
    arm_path = Path(args.arm_json)
    arm = read_json(arm_path)
    name = arm.get("arm")
    if not isinstance(name, str) or not name:
        raise BadInput(f"{arm_path} names no arm")
    render_spec = arm.get("render") or {}
    threads, processes = thread_fields(arm, name)
    tree = Path(args.ref_tree)
    if not tree.is_dir():
        raise BadInput(f"no reference tree {tree}")
    film = Path(args.film_md)
    if not film.is_file():
        raise BadInput(f"no film spec {film}")
    scenes = film_scenes(film)
    try:
        mode = sandbox.mode()
    except (OSError, ValueError, KeyError) as exc:
        raise BadInput(f"log/run-mode.json is needed (harness 3.10): {exc}") from exc
    base = tokens(render_spec.get("master_matched"), "render.master_matched")
    nocache = shlex.split(str(render_spec.get("nocache_flag") or "").strip())
    incremental = render_spec.get("incremental") is True
    if incremental and not nocache:
        raise BadInput("render.nocache_flag is empty for an incremental arm, so no no-cache render exists (A13)")
    raw_template = str(render_spec.get("raw_hash_flag") or "").strip()
    if raw_template and "{out}" not in raw_template:
        raise BadInput("render.raw_hash_flag has no {out} placeholder")
    patches = arm.get("patches") or {}
    arm_dir = arm_path.parent / name
    for key in ("N1", "N3"):
        rel = patches.get(key)
        if not rel:
            raise BadInput(f"arm {name} has no patch {key} (A13)")
        if not (arm_dir / rel).is_file():
            raise BadInput(f"patch file missing: {arm_dir / rel}")
    out = Path(args.out) if args.out else Path(benchlib.BENCH) / "render" / "K" / name / "determinism.json"
    if out.exists():
        raise BadInput(f"{out} exists; move it aside before a new block K run (nothing is overwritten)")
    out.parent.mkdir(parents=True, exist_ok=True)
    ctx = {
        "arm": arm, "name": name, "render": render_spec, "tree": tree, "scenes": scenes,
        "base": base, "nocache": nocache, "incremental": incremental, "raw_template": raw_template,
        "patches": patches, "arm_dir": arm_dir, "out_dir": out.parent, "mode": mode,
        "threads": threads, "processes": processes, "rows": [], "masters": None,
        "gate": getattr(args, "gate", None) or machine.gate,
    }
    k1 = run_k1(ctx)
    k2 = run_k2(ctx)
    k3 = run_k3(ctx)
    n1 = run_k4(ctx, "N1")
    n3 = run_k4(ctx, "N3")
    verdict = k4_verdict(n1["class"], n3["class"], n1["s4_tolerant_differing"], n3["s4_tolerant_differing"])
    k4 = dict(verdict, n1=n1, n3=n3)
    rules = [
        {"rule": "K4.N1", "pass": verdict["pass_n1"], "measured": n1["class"],
         "expected": "identical or noise", "detail": "cached vs no-cache after N1"},
        {"rule": "K4.N3", "pass": verdict["pass_n3"], "measured": n3["class"],
         "expected": "identical or noise", "detail": "cached vs no-cache after N3"},
        {"rule": "K4", "pass": verdict["pass"], "measured": {"N1": n1["class"], "N3": n3["class"]},
         "expected": "K4.N1 and K4.N3 both pass", "detail": "A13"},
        {"rule": "K4.S4", "pass": verdict["s4_pass"],
         "measured": {"N1": n1["s4_tolerant_differing"], "N3": n3["s4_tolerant_differing"]},
         "expected": f"at most {S4_MAX} differing frames in S4 in both", "detail": "claim 7, A13"},
    ]
    result = {
        "arm": name,
        "block": "K",
        "mode": STORED_MODE[mode],
        "reference_tree": str(tree),
        "scenes": scenes_out(scenes),
        "render_threads": {"threads_per_encoder": threads, "encoder_processes": processes},
        "raw_hash": {"used": bool(raw_template), "flag": raw_template},
        "K1": k1,
        "K2": k2,
        "K3": k3,
        "k4": k4,
        "rules": rules,
        "renders": ctx["rows"],
    }
    write_json(out, result)
    log(f"wrote {out}: K1 {k1['class']}, K4 pass {verdict['pass']}")
    return 0


def cmd_compare(a, b, film_md=None, keep=None) -> int:
    for path in (a, b):
        if not Path(path).is_file():
            raise BadInput(f"no file {path}")
    scenes = film_scenes(film_md) if film_md else None
    print(json.dumps(compare_files(a, b, scenes, keep=keep), sort_keys=True, indent=2))
    return 0


# ---------------------------------------------------------------- self-test

SCENES = {"A": (0, 9), "B": (10, 19), "C": (20, 29)}


def write_clip(path: Path, frames) -> Path:
    import numpy as np
    frames = np.ascontiguousarray(frames, dtype=np.uint8)
    n, h, w, _ = frames.shape
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{w}x{h}", "-r", "30", "-i", "-", "-c:v", "ffv1", "-pix_fmt", "rgb24", str(path)]
    subprocess.run(cmd, input=frames.tobytes(), check=True, capture_output=True)
    return path


def bump(frames, idx, amount):
    import numpy as np
    out = frames.copy()
    out[list(idx)] = (out[list(idx)].astype(np.int16) + amount).astype(np.uint8)
    return out


def make_testdata() -> dict:
    import numpy as np
    TESTDATA.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(18)
    base = rng.integers(0, 201, size=(30, 48, 64, 3), dtype=np.uint8)
    one = base.copy()
    one[0:5, 0, 0, 0] += 1
    variants = {
        "base": base,
        "one": one,
        "two": bump(base, [1, 3], 40),
        "three": bump(base, [1, 3, 5], 40),
        "ten": bump(base, range(10, 20), 40),
        "nine": bump(base, range(10, 19), 40),
        "spread": bump(base, [1, 11, 21], 40),
    }
    paths = {}
    for key, frames in variants.items():
        paths[key] = write_clip(TESTDATA / f"{key}.mkv", frames)
    same = TESTDATA / "same.mkv"
    same.write_bytes(paths["base"].read_bytes())
    paths["same"] = same
    paths["scene_b"] = write_clip(TESTDATA / "scene_b.mkv", base[10:20])
    paths["base_frames"] = base
    return paths


def run_self_test_checks(paths: dict) -> list:
    """Return (name, cases) where each case is (label, measured bool, expected bool)."""
    def c(x, y, **kw):
        key = (x, y)
        if key not in cache:
            cache[key] = compare_files(paths[x], paths[y], SCENES, **kw)
        return cache[key]
    cache = {}
    base = "base"
    seg_b = build_segment(paths["base"], 10, 19, TESTDATA / "seg_b.mkv")
    seg_off = build_segment(paths["base"], 11, 20, TESTDATA / "seg_off.mkv")
    lines = [f"hash-{i}" for i in range(30)]
    lines_bad = list(lines)
    lines_bad[3] = "changed"
    raw_same = compare_files(paths["base"], paths["base"], SCENES, raw_a=lines, raw_b=lines)
    raw_diff = compare_files(paths["base"], paths["base"], SCENES, raw_a=lines, raw_b=lines_bad)
    cli = lambda other: subprocess.run([sys.executable, str(Path(__file__).resolve()), "compare",
                                        str(paths["base"]), str(paths[other])],
                                       capture_output=True, text=True, check=False)
    cli_noise = cli("two")
    cli_differs = cli("three")
    cli_noise_class = json.loads(cli_noise.stdout)["class"] if cli_noise.returncode == 0 else None
    cli_differs_class = json.loads(cli_differs.stdout)["class"] if cli_differs.returncode == 0 else None
    film = TESTDATA / "film.md"
    film.write_text("```json film-constants\n" + json.dumps({"scenes": {k: list(v) for k, v in SCENES.items()}})
                    + "\n```\n", encoding="utf-8")
    per_scene = subprocess.run([sys.executable, str(Path(__file__).resolve()), "compare", str(paths["base"]),
                                str(paths["spread"]), "--film-md", str(film)], capture_output=True, text=True)
    whole = cli("spread")
    per_scene_class = json.loads(per_scene.stdout)["class"] if per_scene.returncode == 0 else None
    whole_class = json.loads(whole.stdout)["class"] if whole.returncode == 0 else None
    keep_path = TESTDATA / "keep" / "compare-two.json"
    if keep_path.exists():
        keep_path.unlink()
    kept = compare_files(paths["base"], paths["two"], SCENES, keep=keep_path)
    kept_data = json.loads(keep_path.read_text()) if keep_path.is_file() else {}
    unkept = compare_files(paths["base"], paths["two"], SCENES)
    render_ok, render_disk = _render_cases()
    return [
        ("compare reads film.md scenes (S15 G5 reconciliation)", [
            ("one frame in each of three scenes is noise per scene", per_scene_class == "noise", True),
            ("the same pair as one scene is differs", whole_class == "differs", True),
            ("per scene is not differs", per_scene_class == "differs", False),
        ]),
        ("per-frame data kept (capture audit 3.14)", [
            ("framemd5 lists and PSNR per frame written",
             len(kept_data.get("framemd5_a") or []) == 30 and len(kept_data["scenes"]["A"]["psnr_db"]) == 10
             and kept.get("per_frame_file") == str(keep_path), True),
            ("no keep path writes no file", "per_frame_file" in unkept, False),
        ]),
        ("render passes the machine gate and is timed (harness 4 step 5, audit 1.3)", [
            ("a render row holds wall, CPU time, peak RSS and the machine files", render_ok, True),
            ("the disk gate stops the render with bad input", render_disk, True),
        ]),
        ("framemd5 strict count per scene", [
            ("one pixel in 5 frames gives 5 strict frames in A", c(base, "one")["scenes"]["A"]["strict_differing"] == 5, True),
            ("identical files give 0 strict frames", c(base, base)["scenes"]["A"]["strict_differing"] == 0, True),
            ("two changed frames are not 0 strict frames", c(base, "two")["scenes"]["A"]["strict_differing"] == 0, False),
        ]),
        ("PSNR tolerant count (under 50 dB)", [
            ("one pixel change counts 0 tolerant frames in A", c(base, "one")["scenes"]["A"]["tolerant_differing"] == 0, True),
            ("two frames at +40 count 2 tolerant frames in A", c(base, "two")["scenes"]["A"]["tolerant_differing"] == 2, True),
            ("two frames at +40 do not count 0 tolerant frames", c(base, "two")["scenes"]["A"]["tolerant_differing"] == 0, False),
        ]),
        ("class identical", [
            ("identical files are identical", c(base, base)["class"] == "identical", True),
            ("one pixel in 5 frames is identical on the tolerant reading", c(base, "one")["class"] == "identical", True),
            ("two changed frames are not identical", c(base, "two")["class"] == "identical", False),
        ]),
        ("class noise (1 or 2 frames in a scene)", [
            ("2 frames in A is noise", c(base, "two")["class"] == "noise", True),
            ("3 frames is not noise", c(base, "three")["class"] == "noise", False),
        ]),
        ("class differs (3 or more frames in a scene)", [
            ("3 frames in A is differs", c(base, "three")["class"] == "differs", True),
            ("2 frames is not differs", c(base, "two")["class"] == "differs", False),
        ]),
        ("class leak (10 or more in a row)", [
            ("10 in a row in B is leak", c(base, "ten")["class"] == "leak", True),
            ("9 in a row in B is not leak", c(base, "nine")["class"] == "leak", False),
            ("9 in a row in B is differs", c(base, "nine")["class"] == "differs", True),
        ]),
        ("file bytes equal (md5)", [
            ("a copied file has equal bytes", c(base, "same")["file_bytes_equal"] is True, True),
            ("a one-pixel variant does not have equal bytes", c(base, "one")["file_bytes_equal"] is True, False),
        ]),
        ("K1 worst pair", [
            ("worst of identical and noise is noise", worst_class(["identical", "noise"]) == "noise", True),
            ("worst of noise and differs is not noise", worst_class(["noise", "differs"]) == "noise", False),
        ]),
        ("K3 scene alignment (frames renumbered from the scene's first)", [
            ("scene B of the whole film equals its standalone file",
             compare_files(paths["scene_b"], seg_b, {"B": (0, 9)})["class"] == "identical", True),
            ("scene B shifted by one frame is not identical",
             compare_files(paths["scene_b"], seg_off, {"B": (0, 9)})["class"] == "identical", False),
        ]),
        ("K4 pass per patch (identical or noise)", [
            ("noise passes K4 on one patch", k4_class_ok("noise"), True),
            ("differs does not pass K4 on one patch", k4_class_ok("differs"), False),
        ]),
        ("K4 S4 at most 2 differing frames", [
            ("2 frames in S4 in both comparisons hold", s4_ok([2, 2]), True),
            ("3 frames in one comparison does not hold", s4_ok([2, 3]), False),
        ]),
        ("K4 pass needs both patches", [
            ("noise on N1 and identical on N3 pass K4",
             k4_verdict("noise", "identical", 2, 0)["pass"], True),
            ("differs on N3 fails K4", k4_verdict("noise", "differs", 0, 0)["pass"], False),
        ]),
        ("raw hash lines compared per frame", [
            ("equal raw lines give 0 differing frames", raw_same["scenes"]["A"]["raw_differing"] == 0, True),
            ("one changed raw line counts 1 in A", raw_diff["scenes"]["A"]["raw_differing"] == 1, True),
            ("one changed raw line does not count 0 in A", raw_diff["scenes"]["A"]["raw_differing"] == 0, False),
        ]),
        ("compare command prints the class", [
            ("two changed frames print class noise, exit 0",
             cli_noise.returncode == 0 and cli_noise_class == "noise", True),
            ("three changed frames do not print class noise, exit 0",
             cli_differs.returncode == 0 and cli_differs_class == "noise", False),
        ]),
    ]


def _render_cases():
    """do_render with a stand-in render: one passing gate, one disk gate stop."""
    import tempfile
    saved = benchlib.BENCH
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        benchlib.BENCH = root
        try:
            write_json(root / "bench-path.json", {"PATH": "/usr/bin:/bin", "srt": ["srt", "{SETTINGS}"]})
            script = root / "fake_render.py"
            script.write_text("from pathlib import Path\nPath('out').mkdir()\nPath('out/master.mp4').write_bytes(b'x')\n"
                              "print('rendered')\n", encoding="utf-8")
            arm = {"arm": "fake", "env": {}, "required_env": {}, "forbidden_env": []}

            def ctx_for(gate):
                return {"arm": arm, "mode": "account", "threads": 3, "processes": 1, "rows": [], "gate": gate}
            folder = root / "K1-1"
            for sub in ("work", "home", "tmp"):
                (folder / sub).mkdir(parents=True)
            got = do_render(ctx_for(lambda: {"gate_samples": [1]}), "K1", "K1-1", folder,
                            [sys.executable, str(script)], None)
            row = got["row"]
            ok = (row["exit_code"] == 0 and row["wall_s"] > 0 and row["user_s"] is not None and row["max_rss_bytes"]
                  and (folder / "render-K1.machine-start.json").is_file() and row["output_bytes"] == 1
                  and json.loads((folder / "artifacts.json").read_text())["files"][0]["kind"] == "render-output")

            def full():
                raise machine.DiskLow("1 GB free")
            folder2 = root / "K1-2"
            for sub in ("work", "home", "tmp"):
                (folder2 / sub).mkdir(parents=True)
            try:
                do_render(ctx_for(full), "K1", "K1-2", folder2, [sys.executable, str(script)], None)
                disk = False
            except BadInput:
                disk = not (folder2 / "work" / "out").exists()
        finally:
            benchlib.BENCH = saved
    return ok, disk


def self_test() -> int:
    paths = make_testdata()
    failures = 0
    checks = run_self_test_checks(paths)
    for name, cases in checks:
        bad = [label for label, measured, expected in cases if bool(measured) != expected]
        if bad:
            failures += 1
            print(f"FAIL {name}: {'; '.join(bad)}")
        else:
            print(f"PASS {name}: {len(cases)} cases")
    print(f"{len(checks) - failures} of {len(checks)} checks passed")
    return 0 if failures == 0 else 3


# ---------------------------------------------------------------- command line

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="determinism.py", description="S18: block K determinism (rubric 2.8).")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    p_run = sub.add_parser("run", help="render block K for one arm and write its JSON")
    p_run.add_argument("--arm-json", required=True)
    p_run.add_argument("--ref-tree", required=True)
    p_run.add_argument("--film-md", required=True)
    p_run.add_argument("--out", help="default: render/K/<arm>/determinism.json")
    p_cmp = sub.add_parser("compare", help="print the class of one pair of videos")
    p_cmp.add_argument("a")
    p_cmp.add_argument("b")
    p_cmp.add_argument("--film-md", help="compare per scene of this film.md (default: the file as one scene)")
    p_cmp.add_argument("--keep", help="write the per-frame data to this JSON file")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.command == "run":
            return cmd_run(args)
        if args.command == "compare":
            return cmd_compare(args.a, args.b, args.film_md, args.keep)
        parser.error("a command is needed: run, compare or --self-test")
    except BadInput as exc:
        log(f"bad input: {exc}")
        return 2
    except Internal as exc:
        log(f"internal error: {exc}")
        return 3
    return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
