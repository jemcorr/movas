"""Harness S02: freeze film.md, notes.md and arms.md (harness 7.0 and S02; rubric 1.5, 8.3, A1, A5, A20, A27).

Usage:
    uv run scripts/freeze.py film|notes|arms [--docs DIR] [--arms DIR] [--result FILE]
    uv run scripts/freeze.py --self-test

`film` and `notes` copy the text between the marker lines of brief.md byte for
byte, check that every named block parses, and print the SHA-256 of the file.
`film` also runs the arithmetic checks of rubric A1 and A5 first. When one fails,
it writes no film.md. `arms` writes arms.md from the arm JSON files after
checking each one against `arms-schema`. No frozen file is ever overwritten.

Exit codes: 0 the script ran (rule results are in the result file), 2 bad input
or a refusal, 3 internal error.
"""
import argparse
import ast
import colorsys
import contextlib
import copy
import io
import json
import math
import operator
import os
import re
import sys
import tempfile
import traceback
from pathlib import Path

import benchlib
from benchlib import BENCH, record, spec
from benchlib.vis import hue_dist

DOCS = Path.home() / "git" / "movas" / "docs" / "bench"
ARMS = BENCH / "arms"
RESULT_DIR = BENCH / "log"
TESTDATA = Path(__file__).resolve().parent / "testdata" / "S02"

# Pedestal and lamp-base constants of film-s4 (F8): radius times the 3582.77 px focal length.
PEDESTAL_PX = 2866.22  # 0.80 m
LAMP_BASE_PX = 1970.52  # 0.55 m
FOCAL_PX = 3582.77
CROP_MARGIN_PX = 20
CHIP_SCALE = 1.12
TRAVEL_TOL_PX = 0.1
ARM_REQUIRED = ("install_layout", "departures", "prompt_commands")


class BadInput(Exception):
    """Bad input or a refusal: exit code 2."""


def _log(msg):
    print(msg, file=sys.stderr)


def _rule(rule, ok, measured, expected, detail=""):
    return {"rule": rule, "pass": bool(ok), "measured": measured, "expected": expected, "detail": detail}


# ---- easing and expression evaluation (zc comes from film-s4, F8) ----

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _in_out_cubic(t):
    t = min(max(t, 0.0), 1.0)
    return 4 * t**3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


_FUNCS = {"inOutCubic": _in_out_cubic}


def _eval(expr, env):
    """Evaluate a film arithmetic expression: numbers, names from `env`, + - * /, and inOutCubic(x)."""

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id in env:
            return float(env[node.id])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = ev(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS
                and len(node.args) == 1 and not node.keywords):
            return _FUNCS[node.func.id](ev(node.args[0]))
        raise BadInput(f"unsupported expression {expr!r}")

    try:
        return ev(ast.parse(expr, mode="eval"))
    except SyntaxError as exc:
        raise BadInput(f"bad expression {expr!r}: {exc}") from exc


def _zc(expr, frame):
    return _eval(expr, {"f": frame})


def _pedestal_x(zc):
    return 540 - PEDESTAL_PX / math.sqrt(zc * zc - 0.64)


def _pedestal_y(zc, py):
    return 960 + FOCAL_PX * (0.85 - py) / (zc - 0.64 / zc)


def _lamp_base_x(zc):
    return 540 - LAMP_BASE_PX / math.sqrt(zc * zc - 0.3025)


# ---- block access and the marker copy ----

def _block(path, name):
    try:
        return spec.load(path, name)
    except (KeyError, ValueError, OSError) as exc:
        raise BadInput(f"block {name!r} in {path}: {exc}") from exc


def _names(content):
    """Return the name of every fenced block in `content`, in order (spec.load's fence rule)."""
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BadInput(f"section is not UTF-8: {exc}") from exc
    return [m.group(2) for m in (re.fullmatch(r"```(json|csv) (\S+)", line.rstrip())
                                 for line in text.split("\n")) if m]


def _extract(data, name):
    """Return the bytes between `<!-- <name>.md:begin -->` and `<!-- <name>.md:end -->`, byte for byte."""
    begin = f"<!-- {name}.md:begin -->\n".encode()
    end = f"<!-- {name}.md:end -->\n".encode()
    lines = data.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line == begin]
    stops = [i for i, line in enumerate(lines) if line == end]
    if len(starts) != 1 or len(stops) != 1 or stops[0] <= starts[0]:
        raise BadInput(f"brief.md needs exactly one {name}.md begin and end marker line, in that order")
    return b"".join(lines[starts[0] + 1:stops[0]])


def _brief(docs):
    path = docs / "brief.md"
    if not path.is_file():
        raise BadInput(f"missing {path}")
    return path


def _refuse_if_exists(path):
    if path.exists():
        raise BadInput(f"{path} exists and is frozen; it is not overwritten")


def _stage(folder, content):
    """Write `content` to a new temporary file beside the target and return its path."""
    fd, name = tempfile.mkstemp(prefix=".freeze-", suffix=".tmp", dir=folder)
    with os.fdopen(fd, "wb") as fh:
        fh.write(content)
    return Path(name)


def _write_result(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    benchlib.supersede(path)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _parse_all(path, names):
    for name in names:
        _block(path, name)
    return _rule("PARSE", True, len(names), "every named block parses", "")


# ---- film arithmetic (A1, A5) ----

def film_rules(film_md):
    """Return the rule results of rubric A1 and A5 on the film blocks of `film_md`."""
    colours = _block(film_md, "film-colours")
    s4 = _block(film_md, "film-s4")
    try:
        events = spec.events(film_md)
    except (KeyError, ValueError) as exc:
        raise BadInput(f"film-events: {exc}") from exc
    crop = s4["dolly_crop"]
    if len(crop) != 4:
        raise BadInput("dolly_crop must hold four numbers")
    x0, y0, x1, y1 = (float(v) for v in crop)
    expr = s4["zc"]
    frames = range(900, 1260)
    rules = []

    # A1: every row with a hue has a saturation of 0.15 or more and its stated hue within 1 degree.
    rows = [r for r in colours if (r.get("hue_deg") or "").strip()]
    measured, bad = {}, []
    for r in rows:
        h = r["hex"].lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        hue_v, sat, _ = colorsys.rgb_to_hsv(*rgb)
        hue = hue_v * 360
        stated = float(r["hue_deg"])
        measured[r["name"]] = {"hue_deg": round(hue, 3), "saturation": round(sat, 3)}
        if sat < 0.15 or hue_dist(hue, stated) > 1.0:
            bad.append(r["name"])
    rules.append(_rule("A1", bool(rows) and not bad, measured,
                       {"saturation_min": 0.15, "hue_tolerance_deg": 1.0, "rows": [r["name"] for r in rows]},
                       f"failing rows: {bad}" if bad else ""))

    # A5: the pedestal's leftmost point, at Py 0 and -0.06, lies 20 px inside dolly_crop on every side.
    worst = None
    for f in frames:
        z = _zc(expr, f)
        x = _pedestal_x(z)
        for py in (0.0, -0.06):
            y = _pedestal_y(z, py)
            margin = min(x - (x0 + CROP_MARGIN_PX), (x1 - CROP_MARGIN_PX) - x,
                         y - (y0 + CROP_MARGIN_PX), (y1 - CROP_MARGIN_PX) - y)
            if worst is None or margin < worst[0]:
                worst = (margin, f, py, x, y)
    rules.append(_rule("A5 pedestal", worst[0] >= 0,
                       {"margin_px": round(worst[0], 3), "frame": worst[1], "Py": worst[2],
                        "x": round(worst[3], 3), "y": round(worst[4], 3)},
                       f"margin_px >= 0 inside dolly_crop {crop} with {CROP_MARGIN_PX} px to spare",
                       ""))

    # A5: the lamp base's leftmost point lies right of dolly_crop.
    worst = None
    for f in frames:
        x = _lamp_base_x(_zc(expr, f))
        if worst is None or x - x1 < worst[0]:
            worst = (x - x1, f, x)
    rules.append(_rule("A5 lamp base", worst[0] > 0,
                       {"margin_px": round(worst[0], 3), "frame": worst[1], "x": round(worst[2], 3)},
                       f"x > {x1:g} on every frame", ""))

    # A5: no chip box, grown by 1.12 about its centre, meets dolly_crop.
    meets = []
    for e in events:
        if e["kind"] != "chip":
            continue
        box = spec.spec_box(e, {})
        if box is None:
            raise BadInput(f"chip {e['id']} has no box geometry: {e['geometry']!r}")
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        half_w = (box[2] - box[0]) * CHIP_SCALE / 2
        half_h = (box[3] - box[1]) * CHIP_SCALE / 2
        if cx - half_w < x1 and x0 < cx + half_w and cy - half_h < y1 and y0 < cy + half_h:
            meets.append(e["id"])
    rules.append(_rule("A5 chips", not meets, meets, [],
                       f"chips meeting dolly_crop: {meets}" if meets else ""))

    # A5: the travel between frame 900 and frame 1259 matches dolly_travel_px within 0.1 px.
    travel = _pedestal_x(_zc(expr, 900)) - _pedestal_x(_zc(expr, 1259))
    expected = float(s4["dolly_travel_px"])
    rules.append(_rule("A5 travel", abs(travel - expected) <= TRAVEL_TOL_PX,
                       round(travel, 4), expected, f"tolerance {TRAVEL_TOL_PX} px"))
    return rules


# ---- commands ----

def cmd_film(a):
    brief = _brief(a.docs)
    out = a.docs / "film.md"
    _refuse_if_exists(out)
    content = _extract(brief.read_bytes(), "film")
    names = _names(content)
    stage = _stage(a.docs, content)
    moved = False
    try:
        rules = [_parse_all(stage, names)]
        rules.extend(film_rules(stage))
        frozen = all(r["pass"] for r in rules)
        if frozen:
            os.replace(stage, out)
            moved = True
    finally:
        if not moved:
            stage.unlink(missing_ok=True)
    sha = record.sha256(out) if frozen else None
    _write_result(a.result, {"command": "film", "frozen": frozen, "sha256": sha, "results": rules})
    if frozen:
        print(sha)
    else:
        failed = [r["rule"] for r in rules if not r["pass"]]
        _log(f"film.md not written; failed rules: {failed}")
    return 0


def cmd_notes(a):
    brief = _brief(a.docs)
    out = a.docs / "notes.md"
    _refuse_if_exists(out)
    content = _extract(brief.read_bytes(), "notes")
    names = _names(content)
    stage = _stage(a.docs, content)
    moved = False
    try:
        rules = [_parse_all(stage, names)]
        os.replace(stage, out)
        moved = True
    finally:
        if not moved:
            stage.unlink(missing_ok=True)
    sha = record.sha256(out)
    _write_result(a.result, {"command": "notes", "frozen": True, "sha256": sha, "results": rules})
    print(sha)
    return 0


def cmd_arms(a):
    brief = _brief(a.docs)
    out = a.docs / "arms.md"
    _refuse_if_exists(out)
    schema = _block(brief, "arms-schema")
    files = sorted(a.arms.glob("*.json"))
    if not files:
        raise BadInput(f"no arm JSON in {a.arms}")
    rules, arms = [], {}
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise BadInput(f"{f}: {exc}") from exc
        if not isinstance(data, dict):
            raise BadInput(f"{f} is not a JSON object")
        arm = data.get("arm")
        rules.append(_rule(f"name {f.name}", arm == f.stem, arm, f.stem, "the arm field must equal the file name"))
        missing = sorted(set(schema) - set(data))
        extra = sorted(set(data) - set(schema))
        rules.append(_rule(f"schema {arm}", not missing and not extra,
                           {"missing": missing, "extra": extra}, sorted(schema), ""))
        empty = [k for k in ARM_REQUIRED if not data.get(k)]
        rules.append(_rule(f"required {arm}", not empty, {"empty_or_missing": empty},
                           list(ARM_REQUIRED), ""))
        arms[arm] = data
    frozen = all(r["pass"] for r in rules)
    _write_result(a.result, {"command": "arms", "frozen": frozen, "sha256": None, "results": rules})
    if not frozen:
        failed = [r["rule"] for r in rules if not r["pass"]]
        raise BadInput(f"arms refused; failed rules: {failed}")

    lines = ["# Arms", ""]
    for arm in sorted(arms):
        body = json.dumps(arms[arm], sort_keys=True, indent=2, ensure_ascii=False)
        if "```" in body:
            raise BadInput(f"arm {arm} JSON holds a triple backtick")
        lines += [f"## {arm}", "", f"```json arm-{arm}", body, "```", ""]
    content = ("\n".join(lines) + "\n").encode("utf-8")
    stage = _stage(a.docs, content)
    moved = False
    try:
        for arm in arms:
            if _block(stage, f"arm-{arm}") != arms[arm]:
                raise BadInput(f"arm {arm} does not round-trip through its block")
        os.replace(stage, out)
        moved = True
    finally:
        if not moved:
            stage.unlink(missing_ok=True)
    _log(f"wrote {out} with {len(arms)} arms")
    return 0


COMMANDS = {"film": cmd_film, "notes": cmd_notes, "arms": cmd_arms}


# ---- self-test ----

def _variant(folder, name, data):
    path = folder / name
    path.write_bytes(data)
    return path


def _rep(data, old, new):
    """Replace `old` with `new` in `data`. The text must occur exactly once."""
    old_b, new_b = old.encode(), new.encode()
    count = data.count(old_b)
    if count != 1:
        raise RuntimeError(f"self-test: {old!r} occurs {count} times")
    return data.replace(old_b, new_b)


def _quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*args)


def _rule_pass(path, rule_name):
    return next(r for r in film_rules(path) if r["rule"] == rule_name)["pass"]


def _arms_case(folder, arm_json_mutator, schema):
    arm = copy.deepcopy(schema)
    arm_json_mutator(arm)
    docs = folder / "docs"
    arms_dir = folder / "arms"
    docs.mkdir(parents=True)
    arms_dir.mkdir()
    (docs / "brief.md").write_bytes((TESTDATA / "brief.md").read_bytes())
    (arms_dir / "remotion.json").write_text(json.dumps(arm), encoding="utf-8")
    code = _quiet(main, ["arms", "--docs", str(docs), "--arms", str(arms_dir),
                         "--result", str(folder / "result.json")])
    return code, docs, arm


def self_test():
    good = (TESTDATA / "brief.md").read_bytes()
    checks = []  # (label, pass case ok, fail case ok)

    def run(label, pass_fn, fail_fn):
        try:
            p = bool(pass_fn())
        except Exception as exc:  # reported on the line below
            p = False
            _log(f"{label}: pass case raised {exc!r}")
        try:
            f = bool(fail_fn())
        except Exception as exc:
            f = False
            _log(f"{label}: fail case raised {exc!r}")
        checks.append((label, p, f))

    with tempfile.TemporaryDirectory(prefix="freeze-selftest-") as tmp:
        tmp = Path(tmp)
        n = [0]

        def brief_variant(data):
            n[0] += 1
            folder = tmp / f"v{n[0]}"
            folder.mkdir()
            return _variant(folder, "brief.md", data)

        def raises_bad(fn, *args):
            try:
                _quiet(fn, *args)
            except BadInput:
                return True
            return False

        # Markers (F-file copy): one begin and one end marker line.
        run("markers: film copied between its markers",
            lambda: _extract(good, "film").startswith(b"# Base film") and b"<!-- film.md" not in _extract(good, "film"),
            lambda: raises_bad(_extract, _rep(good, "\n<!-- film.md:end -->\n", "\n"), "film"))

        # Blocks parse: every named block in the film and notes regions loads once.
        film_names = _names(_extract(good, "film"))
        notes_names = _names(_extract(good, "notes"))
        run("named blocks: every film and notes block parses once",
            lambda: _parse_all(brief_variant(good), film_names + notes_names)["pass"],
            lambda: raises_bad(_parse_all, brief_variant(
                _rep(good, "\n<!-- film.md:end -->\n", "\n```csv film-colours\nname\n```\n<!-- film.md:end -->\n")),
                film_names))

        # A1: colour hue and saturation.
        run("A1 colours: hue within 1 degree and saturation 0.15 or more",
            lambda: _rule_pass(brief_variant(good), "A1"),
            lambda: not _rule_pass(brief_variant(_rep(good, "accent,#FFB020,39", "accent,#FFB000,39")), "A1"))

        # A5: pedestal leftmost point inside dolly_crop with 20 px to spare.
        run("A5 pedestal: leftmost point 20 px inside dolly_crop",
            lambda: _rule_pass(brief_variant(good), "A5 pedestal"),
            lambda: not _rule_pass(brief_variant(_rep(good, '"dolly_crop": [0, 1320, 200, 1580]',
                                                      '"dolly_crop": [0, 1320, 150, 1580]')), "A5 pedestal"))

        # A5: lamp base leftmost point right of dolly_crop (x1 = 240 makes frame 1259 fail at x 210.2).
        run("A5 lamp base: leftmost point right of dolly_crop",
            lambda: _rule_pass(brief_variant(good), "A5 lamp base"),
            lambda: not _rule_pass(brief_variant(_rep(good, '"dolly_crop": [0, 1320, 200, 1580]',
                                                      '"dolly_crop": [0, 1320, 240, 1580]')), "A5 lamp base"))

        # A5: no chip box, grown by 1.12, meets dolly_crop (chip1 moved to y 1500 meets it).
        run("A5 chips: no grown chip box meets dolly_crop",
            lambda: _rule_pass(brief_variant(good), "A5 chips"),
            lambda: not _rule_pass(brief_variant(_rep(good, "72 1608 450 96 r48", "72 1500 450 96 r48")),
                                   "A5 chips"))

        # A5: travel matches dolly_travel_px within 0.1 px (computed 97.652; stated 97.7).
        run("A5 travel: computed travel matches dolly_travel_px within 0.1 px",
            lambda: _rule_pass(brief_variant(good), "A5 travel"),
            lambda: not _rule_pass(brief_variant(_rep(good, '"dolly_travel_px": 97.7',
                                                      '"dolly_travel_px": 97.0')), "A5 travel"))

        # Film gate: film.md is written only when every rule passes.
        def film_run(data, folder_name):
            folder = tmp / folder_name
            folder.mkdir()
            _variant(folder, "brief.md", data)
            code = _quiet(main, ["film", "--docs", str(folder), "--result", str(folder / "r.json")])
            return code, folder

        def film_ok():
            code, folder = film_run(good, "film_ok")
            return code == 0 and (folder / "film.md").read_bytes() == _extract(good, "film") \
                and json.loads((folder / "r.json").read_text())["frozen"] is True

        def film_stop():
            code, folder = film_run(_rep(good, '"dolly_travel_px": 97.7', '"dolly_travel_px": 97.0'), "film_stop")
            return code == 0 and not (folder / "film.md").exists() \
                and json.loads((folder / "r.json").read_text())["frozen"] is False

        run("film gate: film.md written only when every A1 and A5 rule passes", film_ok, film_stop)

        # Notes: the copy parses and is written; a duplicate block name refuses.
        def notes_run(data, folder_name):
            folder = tmp / folder_name
            folder.mkdir()
            _variant(folder, "brief.md", data)
            code = _quiet(main, ["notes", "--docs", str(folder), "--result", str(folder / "r.json")])
            return code, folder

        def notes_ok():
            code, folder = notes_run(good, "notes_ok")
            return code == 0 and (folder / "notes.md").read_bytes() == _extract(good, "notes")

        def notes_refused():
            code, folder = notes_run(_rep(good, "\n<!-- notes.md:end -->\n",
                                          "\n```json note-N1\n{}\n```\n<!-- notes.md:end -->\n"), "notes_bad")
            return code == 2 and not (folder / "notes.md").exists()

        run("notes: copy written when every block parses", notes_ok, notes_refused)

        # Overwrite: a frozen file is never replaced.
        def overwrite_ok():
            code, folder = film_run(good, "overwrite_first")
            return code == 0

        def overwrite_refused():
            folder = tmp / "overwrite_first"
            before = (folder / "film.md").read_bytes()
            code = _quiet(main, ["film", "--docs", str(folder), "--result", str(folder / "r2.json")])
            return code == 2 and (folder / "film.md").read_bytes() == before

        run("overwrite: a fresh folder writes film.md, an existing film.md refuses", overwrite_ok, overwrite_refused)

        # Arms: the arm JSON matches arms-schema and holds its required keys.
        schema = _block(TESTDATA / "brief.md", "arms-schema")

        def arms_ok():
            code, docs, arm = _arms_case(tmp / "arms_ok", lambda d: None, schema)
            return code == 0 and _block(docs / "arms.md", "arm-remotion") == arm

        def arms_extra_key_refused():
            code, docs, _ = _arms_case(tmp / "arms_extra", lambda d: d.update({"zz_extra": 1}), schema)
            return code == 2 and not (docs / "arms.md").exists()

        run("arms schema: keys match arms-schema and arms.md holds the arm block",
            arms_ok, arms_extra_key_refused)

        def required_ok():
            code, docs, arm = _arms_case(tmp / "req_ok", lambda d: None, schema)
            return code == 0

        def required_refused():
            code, docs, _ = _arms_case(tmp / "req_bad", lambda d: d.update({"departures": []}), schema)
            return code == 2 and not (docs / "arms.md").exists()

        run("arms required: install_layout, departures and prompt_commands are non-empty",
            required_ok, required_refused)

    for label, p, f in checks:
        print(f"{label}: pass case {'ok' if p else 'FAILED'}, fail case {'ok' if f else 'FAILED'}")
    return 0 if all(p and f for _, p, f in checks) else 3


def main(argv):
    parser = argparse.ArgumentParser(description="Freeze film.md, notes.md or arms.md (S02).")
    parser.add_argument("command", nargs="?", choices=sorted(COMMANDS))
    parser.add_argument("--docs", type=Path, default=DOCS, help="folder with brief.md; the frozen file is written here")
    parser.add_argument("--arms", type=Path, default=ARMS, help="folder with the arm JSON files")
    parser.add_argument("--result", type=Path, help="result JSON (default: log/freeze-<command>.json)")
    parser.add_argument("--self-test", action="store_true")
    a = parser.parse_args(argv)
    if a.self_test:
        return self_test()
    if a.command is None:
        parser.error("a command (film, notes or arms) is required")
    if a.result is None:
        a.result = RESULT_DIR / f"freeze-{a.command}.json"
    try:
        return COMMANDS[a.command](a)
    except BadInput as exc:
        _log(f"refused: {exc}")
        return 2
    except Exception:
        traceback.print_exc()
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
