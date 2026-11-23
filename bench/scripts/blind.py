"""Blinding pipeline (harness S19, section 8; rubric 4.2 and 4.6).

`manifest <session> --out FILE [--table PATH ...]` writes the manifest of one session
from the run records and the gate results: session 1 from each arm's
`templates/<arm>/ref-render/master.mp4`; session 2 from the block A runs, the agent's own
.mp4 of `artifacts.json` (kind agent-output) and the S11 watchable gate in
`runs/<id>/score/first_cut.json`; sessions 3 and 4 from the scorer masters
`runs/<id>/score/master.mp4` and the opened S10 tables (`--table`, each a
`docs/bench/sealed/<batch>/by-arm/S10.json`: arm -> run id -> row with `correct`). Void runs
are left out. Session 3's base views are Remotion's `ref-render/master.mp4`.
`make <session> --manifest FILE` cuts, loudness-sets and labels one session's
clips, writes the sealed key and the scoring sheet, and prints the key's SHA-256.
The sheet has four header lines: the key hash, `# device:`, `# start:` and `# end:`.
`open <session>` checks the sheet and the key (it refuses a blank device, start or end),
joins labels to arms, applies rubric 4.6, and records the rubric 4.5 limits (no session over
45 minutes; 30 minutes or another day between sessions) as rule results. `--self-test`
runs the checks.

Manifest (JSON):
  {"sources": [{"arm", "run_id", "note", "replicate", "passed", "video",
                "model", "effort"}, ...],
   "base": {"N7": {"arm", "video"}, "N8": {"arm", "video"}}}
  note is REF (session 1), A (session 2), N7, N8 (session 3), N3, N4 (session 4).
  "base" is used by session 3 only.
"""
import argparse
import csv
import datetime as dt
import json
import os
import random
import re
import secrets
import shutil
import string
import subprocess
import sys
import tempfile
from pathlib import Path

import benchlib
from benchlib import audio, media, record

ROOT = benchlib.BENCH
DOCS = Path.home() / "git" / "movas" / "docs" / "bench"
TESTDATA = Path(__file__).resolve().parent / "testdata" / "S19"

MTIME = 1_700_000_000
TARGET_LUFS = -16.0
LOUD_TOL = 0.5
PEAK_CEIL = -1.5
MIN_GAP = 3
SESSION_MAX_MIN = 45
BREAK_MIN = 30
SESSION_NOTES = {1: ("REF",), 2: ("A",), 3: ("N7", "N8"), 4: ("N3", "N4")}
HEADER_LINES = 4
SESSIONS = (1, 2, 3, 4)
SONNET_LOW = ("claude-sonnet-5-5", "low")
WINDOWS = {"REF": (0, 1799), "A": (0, 1799), "N7": (1260, 1559),
           "N8": (900, 1259), "N3": (270, 509), "N4": (480, 719)}
COLUMNS = {
    1: ["label", "text_layout", "motion", "sound", "base"],
    2: ["label", "verdict", "pacing", "motion", "sound", "meaning", "defects", "notes", "tool_guess"],
    3: ["label", "seen_at_speed", "accept", "fault_hole", "fault_edge_clip",
        "fault_snap_jitter", "fault_sound", "fault_other"],
    4: ["label", "done_as_written", "sound_wrong"],
}
# notes (session 2) is free text and is not a score field.
SCORE_FIELDS = {
    1: ["text_layout", "motion", "sound", "base"],
    2: ["verdict", "pacing", "motion", "sound", "meaning", "defects", "tool_guess"],
    3: ["seen_at_speed", "accept", "fault_hole", "fault_edge_clip",
        "fault_snap_jitter", "fault_sound", "fault_other"],
    4: ["done_as_written", "sound_wrong"],
}
YESNO = ("yes", "no")
SCALE = ("1", "2", "3", "4", "5")


class BadInput(Exception):
    """Input that the rules refuse. The script exits 2."""


def review_dir(session):
    return ROOT / "review" / str(session)


def key_path(session):
    return DOCS / "sealed" / f"{session}.key.json"


def sheet_path(session):
    return DOCS / "review" / f"{session}.csv"


def log_path(session):
    return ROOT / "log" / f"blind-session-{session}.json"


# ---------------------------------------------------------------- pure rules

def frames_ok(note, first, last):
    """Rule: each clip is cut to its window (session table of section 8)."""
    return WINDOWS.get(note) == (first, last)


def plan_gain(lufs, dbtp):
    """Rule step 2: g = -16 - L, unless P + g > -1.5, then g = -1.5 - P. Returns (gain, peak_limited)."""
    gain = TARGET_LUFS - lufs
    if dbtp + gain > PEAK_CEIL:
        return PEAK_CEIL - dbtp, True
    return gain, False


def gain_ok(lufs, dbtp, gain, limited):
    want, want_limited = plan_gain(lufs, dbtp)
    return limited == want_limited and abs(gain - want) < 1e-9


def loud_ok(after, limited):
    """Rule step 4: -16.0 LUFS within 0.5 LU, unless the clip is peak-limited."""
    return limited or abs(after - TARGET_LUFS) <= LOUD_TOL


def label_ok(label):
    return re.fullmatch(r"[A-Z]{4}", label) is not None


def draw_labels(count, taken=()):
    """Draw `count` distinct 4-letter labels with the secrets module."""
    out = []
    seen = set(taken)
    while len(out) < count:
        label = "".join(secrets.choice(string.ascii_uppercase) for _ in range(4))
        if label not in seen:
            seen.add(label)
            out.append(label)
    return out


def order_ok(order, pairs):
    """Rule step 6: each hidden repeat sits MIN_GAP or more places from its twin."""
    pos = {label: i for i, label in enumerate(order)}
    return all(abs(pos[a] - pos[b]) >= MIN_GAP for a, b in pairs)


def draw_order(blocks, pairs):
    """Shuffle each 'shuffle' block with SystemRandom, keep 'fixed' blocks, redraw until the twin gap holds."""
    rng = random.SystemRandom()
    for _ in range(100000):
        order = []
        for kind, items in blocks:
            items = list(items)
            if kind == "shuffle":
                rng.shuffle(items)
            order.extend(items)
        if order_ok(order, pairs):
            return order
    raise RuntimeError("no play order keeps every hidden repeat MIN_GAP places from its twin")


def pick_block_a(candidates):
    """Session 2: run 1, or the lowest-numbered run that passed the gate. None when no run passed."""
    passing = sorted((c for c in candidates if c.get("passed")), key=lambda c: c["replicate"])
    return passing[0] if passing else None


def model_ok(entry):
    """Session 3: every clip is a Sonnet low run (rubric A31)."""
    return (entry.get("model"), entry.get("effort")) == SONNET_LOW


def validate_rows(session, rows):
    """Return a list of errors: blank score fields and values outside the scale."""
    errors = []
    for row in rows:
        label = row.get("label", "")
        for col in SCORE_FIELDS[session]:
            if (row.get(col) or "").strip() == "":
                errors.append(f"{label}: blank {col}")
        if session == 2:
            for col in ("verdict", "pacing", "motion", "sound", "meaning"):
                if (row.get(col) or "").strip() not in SCALE:
                    errors.append(f"{label}: {col} is not 1 to 5")
            if not (row.get("defects") or "").strip().isdigit():
                errors.append(f"{label}: defects is not a count")
        elif session == 3:
            if (row.get("accept") or "").strip() not in ("1", "2", "3"):
                errors.append(f"{label}: accept is not 1, 2 or 3")
            for col in ("seen_at_speed", "fault_hole", "fault_edge_clip",
                        "fault_snap_jitter", "fault_sound", "fault_other"):
                if (row.get(col) or "").strip() not in YESNO:
                    errors.append(f"{label}: {col} is not yes or no")
        else:
            for col in SCORE_FIELDS[session]:
                if (row.get(col) or "").strip() not in YESNO:
                    errors.append(f"{label}: {col} is not yes or no")
    return errors


def pct(count, total):
    return round(100 * count / total) if total else None


def rule(name, measured, expected, passed, detail):
    return {"rule": name, "pass": bool(passed), "measured": measured,
            "expected": expected, "detail": detail}


def hidden_repeat_verdicts(pairs):
    """Session 2, rubric 4.6: a hidden repeat whose verdicts are 2 or more apart calls no difference."""
    out = []
    for name, a, b in pairs:
        diff = abs(a - b)
        out.append(rule(f"4.6 hidden repeat {name}", diff, "< 2",
                        diff < 2, "verdicts 2 or more apart: no first-cut difference is called"
                        if diff >= 2 else "verdicts within 1 point"))
    return out


def not_blind(right_guesses, clip_count):
    """Session 2, rubric 4.6: 4 or more right tool guesses make the session not blind."""
    return rule("4.6 blind", right_guesses, f"< 4 of {clip_count}", right_guesses < 4,
                "not blind: it can refute a claim for movas and cannot confirm one"
                if right_guesses >= 4 else "blind")


def repeat_agreement(pairs):
    """Session 3, rubric 4.6: the 4 repeats agree on accept or reject in 3 or more pairs, else the threshold is 50."""
    agree = sum(1 for a, b in pairs if (a >= 2) == (b >= 2))
    return rule("4.6 session 3 repeats", agree, ">= 3 of 4 agree", agree >= 3,
                "threshold 25 points" if agree >= 3 else "pooled difference needs 50 points")


def tie_by_threshold(a_count, a_total, b_count, b_total, threshold):
    """Rubric 2.3 tie rule for pooled counts: a share difference under the threshold, or a count difference under 2, is a tie."""
    points = abs(pct(a_count, a_total) - pct(b_count, b_total))
    runs = abs(a_count - b_count)
    return points < threshold or runs < 2


def session4_audit(cells_no):
    """Session 4, rubric 4.6: a 'no' on a run the script passed marks that note's script rule as unreliable.

    `cells_no` holds (arm, note, count of 'no') for every cell of the sheet.
    """
    out = []
    for arm, note, count in cells_no:
        out.append(rule(f"4.6 session 4 audit {arm} {note}", count, "0 no",
                        count == 0, "script rule unreliable for this note; without-rule counts are not in the sheet"
                        if count else "every passed run was done as written"))
    return out


# ---------------------------------------------------------------- ffmpeg

def _ffmpeg(args):
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr.strip()}")


def build_clip(video, first, last, out, work):
    """Cut frames first..last (both included) frame-exact, measure, set the gain, encode once."""
    cut = Path(work) / "cut.mkv"
    _ffmpeg(["-i", str(video), "-map", "0:v:0", "-map", "0:a:0",
             "-vf", f"trim=start_frame={first}:end_frame={last + 1},setpts=PTS-STARTPTS",
             "-af", f"aresample=48000,atrim=start_sample={first * 1600}:end_sample={(last + 1) * 1600},asetpts=PTS-STARTPTS",
             "-c:v", "ffv1", "-c:a", "pcm_s24le", "-ac", "2", str(cut)])
    measured = audio.loudness(cut)
    gain, limited = plan_gain(measured["lufs"], measured["dbtp"])
    before = {"lufs_before": round(measured["lufs"], 2), "dbtp_before": round(measured["dbtp"], 2)}
    gain = round(gain, 4)
    enc = Path(work) / "clip.mp4"
    _ffmpeg(["-i", str(cut), "-c:v", "libx264", "-preset", "slow", "-crf", "12",
             "-profile:v", "high", "-pix_fmt", "yuv420p",
             "-vf", "scale=1080:1920:flags=lanczos,fps=30",
             "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
             "-af", f"volume={gain}dB",
             "-map_metadata", "-1", "-map_chapters", "-1",
             "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact",
             "-movflags", "+faststart", str(enc)])
    after = audio.loudness(enc)["lufs"]
    if not loud_ok(after, limited):
        raise RuntimeError(f"{video}: loudness {after} LUFS is outside -16.0 +/- 0.5 and not peak-limited")
    shutil.copyfile(enc, out)
    return {"gain_db": gain, "peak_limited": limited, "lufs_after": round(after, 2), **before}


# ---------------------------------------------------------------- make

def _need(entry, keys, where):
    missing = [k for k in keys if k not in entry]
    if missing:
        raise BadInput(f"{where}: missing {', '.join(missing)}")


def plan_sources(session, manifest, rng):
    """Return (source items, repeat specs, no_clip list). Each item: arm, run_id, note, kind, video, first, last."""
    sources = manifest.get("sources", [])
    for s in sources:
        _need(s, ["arm", "run_id", "note", "video"], "source")
    items, repeats, no_clip = [], [], []

    def item(s, note, kind="clip"):
        first, last = WINDOWS[note]
        return {"arm": s["arm"], "run_id": s["run_id"], "note": note, "kind": kind,
                "video": s["video"], "first": first, "last": last}

    if session == 1:
        refs = [s for s in sources if s["note"] == "REF"]
        if len({s["arm"] for s in refs}) != len(refs):
            raise BadInput("session 1 wants one reference cut per arm")
        items = [item(s, "REF") for s in refs]
    elif session == 2:
        for arm in sorted({s["arm"] for s in sources if s["note"] == "A"}):
            cands = [s for s in sources if s["note"] == "A" and s["arm"] == arm]
            _need(cands[0], ["replicate"], "session 2 source")
            pick = pick_block_a(cands)
            if pick is None:
                no_clip.append(arm)
            else:
                items.append(item(pick, "A"))
        if items:
            repeats.append(rng.choice(items))
    elif session == 3:
        for note in ("N7", "N8"):
            passing = [s for s in sources if s["note"] == note and s.get("passed")]
            for s in passing:
                if not model_ok(s):
                    raise BadInput(f"{s['run_id']}: session 3 takes Sonnet low runs only (A31)")
                items.append(item(s, note))
        base = manifest.get("base", {})
        for note in ("N7", "N8"):
            if note not in base:
                raise BadInput(f"session 3 needs a base view for {note}")
            _need(base[note], ["arm", "video"], f"base {note}")
        pool = list(items)
        if len(pool) < 4:
            raise BadInput("session 3 needs at least 4 passing clips for the hidden repeats")
        repeats = rng.sample(pool, 4)
    elif session == 4:
        for arm in sorted({s["arm"] for s in sources if s["note"] in ("N3", "N4")}):
            for note in ("N3", "N4"):
                cands = [s for s in sources if s["arm"] == arm and s["note"] == note and s.get("passed")]
                if not cands:
                    no_clip.append(f"{arm}:{note}")
                else:
                    items.append(item(rng.choice(cands), note))
    else:
        raise BadInput(f"unknown session {session}")
    return items, repeats, no_clip


def make(session, manifest_path):
    if session not in SESSIONS:
        raise BadInput(f"session must be one of {SESSIONS}")
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    rng = random.SystemRandom()
    items, repeat_of, no_clip = plan_sources(session, manifest, rng)
    if not items:
        raise BadInput("no clip passes for this session")
    if review_dir(session).exists() or key_path(session).exists() or sheet_path(session).exists():
        raise BadInput(f"session {session} already has a review folder, key or sheet; refusing to overwrite")

    # The base views of session 3 are named, not drawn at random (rubric 4.2 and section 8).
    base_items = []
    if session == 3:
        base = manifest["base"]
        for note in ("N7", "N8"):
            first, last = WINDOWS[note]
            base_items.append({"arm": base[note]["arm"], "run_id": f"BASE-{note}", "note": note,
                               "kind": "base", "video": base[note]["video"],
                               "first": first, "last": last})

    drawn = draw_labels(len(items) + len(repeat_of))
    for it, lab in zip(items, drawn[:len(items)]):
        it["label"] = lab
    for rep, lab in zip(repeat_of, drawn[len(items):]):
        rep_item = {"arm": rep["arm"], "run_id": rep["run_id"], "note": rep["note"], "kind": "repeat",
                    "video": rep["video"], "first": rep["first"], "last": rep["last"],
                    "label": lab, "twin_label": rep["label"]}
        items.append(rep_item)
    for b in base_items:
        b["label"] = b["run_id"]
        items.append(b)

    for it in items:
        if not Path(it["video"]).is_file():
            raise BadInput(f"no source file {it['video']} for {it['run_id']}")
    review = review_dir(session)
    review.mkdir(parents=True)
    clips = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for it in items:
            out = review / f"{it['label']}.mp4"
            src_sha = record.sha256(it["video"])
            if it["kind"] == "repeat":
                twin = next(x for x in items if x.get("label") == it["twin_label"])
                shutil.copyfile(review / f"{twin['label']}.mp4", out)
                info = dict(clips[it["twin_label"]])
                clips[it["label"]] = {"arm": it["arm"], "run_id": it["run_id"], "note": it["note"],
                                      "kind": "repeat", "twin": it["twin_label"],
                                      "source_sha256": info["source_sha256"],
                                      "gain_db": info["gain_db"], "peak_limited": info["peak_limited"],
                                      "lufs_after": info["lufs_after"],
                                      "lufs_before": info.get("lufs_before"),
                                      "dbtp_before": info.get("dbtp_before"),
                                      "frames": [it["first"], it["last"]]}
                clips[it["twin_label"]]["twin"] = it["label"]
                continue
            print(f"cutting {it['label']} ({it['run_id']}) from {it['video']}", file=sys.stderr)
            info = build_clip(it["video"], it["first"], it["last"], out, work)
            clips[it["label"]] = {"arm": it["arm"], "run_id": it["run_id"], "note": it["note"],
                                  "kind": it["kind"], "twin": None, "source_sha256": src_sha,
                                  "gain_db": info["gain_db"], "peak_limited": info["peak_limited"],
                                  "lufs_after": info["lufs_after"],
                                  "lufs_before": info.get("lufs_before"),
                                  "dbtp_before": info.get("dbtp_before"),
                                  "frames": [it["first"], it["last"]]}
            # Session 2 repeat and session 3 repeats: the repeat entry was appended to items after
            # its source, so twins link after the loop below.

    for path in review.glob("*.mp4"):
        os.utime(path, (MTIME, MTIME))

    if session == 3:
        blocks = [("fixed", ["BASE-N7"]),
                  ("shuffle", [k for k, v in clips.items() if v["note"] == "N7" and v["kind"] != "base"]),
                  ("fixed", ["BASE-N8"]),
                  ("shuffle", [k for k, v in clips.items() if v["note"] == "N8" and v["kind"] != "base"])]
    else:
        blocks = [("shuffle", [k for k, v in clips.items() if v["kind"] != "base"])]
    pairs = [(k, v["twin"]) for k, v in clips.items() if v["kind"] == "repeat"]
    order = draw_order(blocks, pairs)

    key = {"session": session, "order": order, "clips": clips, "no_clip": sorted(no_clip)}
    key_text = json.dumps(key, sort_keys=True, indent=2) + "\n"
    kp = key_path(session)
    kp.parent.mkdir(parents=True, exist_ok=True)
    kp.write_text(key_text, encoding="utf-8")
    digest = record.sha256(kp)

    sp = sheet_path(session)
    sp.parent.mkdir(parents=True, exist_ok=True)
    with sp.open("w", encoding="utf-8", newline="") as fh:
        fh.write(f"# key sha256: {digest}\n# device:\n# start:\n# end:\n")
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(COLUMNS[session])
        for label in order:
            writer.writerow([label] + [""] * (len(COLUMNS[session]) - 1))
    return digest


# ---------------------------------------------------------------- open

def committed(path):
    ls = subprocess.run(["git", "-C", str(path.parent), "ls-files", "--error-unmatch", "--", path.name],
                        capture_output=True, text=True)
    if ls.returncode != 0:
        return False
    st = subprocess.run(["git", "-C", str(path.parent), "status", "--porcelain", "--", path.name],
                        capture_output=True, text=True)
    return st.returncode == 0 and st.stdout.strip() == ""


def analyse(session, clips, rows):
    """Return (rules, cells) for the session. `rows` maps label to its sheet row."""
    rules, cells = [], {}
    clip_labels = [k for k, v in clips.items() if v["kind"] != "base"]
    if session == 1:
        for label in clip_labels:
            c = clips[label]
            r = rows[label]
            cells[c["arm"]] = {f: r[f] == "yes" for f in COLUMNS[1][1:]}
    elif session == 2:
        clip_only = {clips[k]["arm"]: rows[k] for k in clip_labels if clips[k]["kind"] == "clip"}
        for arm, r in sorted(clip_only.items()):
            cells[arm] = {"verdict": int(r["verdict"]), "pacing": int(r["pacing"]),
                          "motion": int(r["motion"]), "sound": int(r["sound"]),
                          "meaning": int(r["meaning"]), "defects": int(r["defects"]),
                          "tool_guess": r["tool_guess"].strip(),
                          "right_guess": r["tool_guess"].strip().lower() == arm.lower()}
        arms = sorted(clip_only)
        for i, a in enumerate(arms):
            for b in arms[i + 1:]:
                diff = abs(cells[a]["verdict"] - cells[b]["verdict"])
                rules.append(rule(f"4.6 first-cut verdicts {a} vs {b}", diff, "< 2 for no call",
                                  diff < 2, "difference called" if diff >= 2 else "no call; one cut per arm"))
        repeat_pairs = []
        for label in clip_labels:
            c = clips[label]
            if c["kind"] == "repeat":
                twin = c["twin"]
                repeat_pairs.append((c["arm"], int(rows[label]["verdict"]), int(rows[twin]["verdict"])))
        rules.extend(hidden_repeat_verdicts(repeat_pairs))
        right = sum(1 for label in clip_labels if rows[label]["tool_guess"].strip().lower() == clips[label]["arm"].lower())
        rules.append(not_blind(right, len(clip_labels)))
    elif session == 3:
        acc = {}
        for label in clip_labels:
            c = clips[label]
            if c["kind"] == "repeat":
                continue
            key = (c["arm"], c["note"])
            acc.setdefault(key, []).append(int(rows[label]["accept"]) >= 2)
        for (arm, note), values in sorted(acc.items()):
            cells[f"{arm} {note}"] = {"accepted": sum(values), "runs": len(values),
                                      "share_pct": pct(sum(values), len(values))}
        repeat_pairs = []
        for label in clip_labels:
            c = clips[label]
            if c["kind"] == "repeat":
                repeat_pairs.append((int(rows[label]["accept"]), int(rows[c["twin"]]["accept"])))
        rules.append(repeat_agreement(repeat_pairs))
        agree = sum(1 for a, b in repeat_pairs if (a >= 2) == (b >= 2))
        threshold = 25 if agree >= 3 else 50
        for note in ("N7", "N8"):
            arms = sorted({a for (a, n) in acc if n == note})
            for i, a in enumerate(arms):
                for b in arms[i + 1:]:
                    ca, na = sum(acc[(a, note)]), len(acc[(a, note)])
                    cb, nb = sum(acc[(b, note)]), len(acc[(b, note)])
                    tie = tie_by_threshold(ca, na, cb, nb, threshold)
                    rules.append(rule(f"4.6 acceptance {note} {a} vs {b}",
                                      abs(pct(ca, na) - pct(cb, nb)), f"tie under {threshold} points or 2 runs",
                                      tie, "tie" if tie else "difference"))
    else:
        per = {}
        for label in clip_labels:
            c = clips[label]
            r = rows[label]
            key = (c["arm"], c["note"])
            cell = per.setdefault(key, {"n": 0, "yes": 0, "no": 0, "sound_wrong": 0})
            cell["n"] += 1
            cell["yes" if r["done_as_written"].strip() == "yes" else "no"] += 1
            if r["sound_wrong"].strip() == "yes":
                cell["sound_wrong"] += 1
        rules.extend(session4_audit([(a, n, cell["no"]) for (a, n), cell in sorted(per.items())]))
        cells = {f"{a} {n}": cell for (a, n), cell in per.items()}
    return rules, cells


def sheet_time(line, name):
    """Parse `# <name>: <ISO 8601 time>` of a sheet header. A time with no offset is local time."""
    m = re.fullmatch(rf"# {name}:\s*(\S.*?)\s*", line)
    if not m:
        raise BadInput(f"the sheet's '# {name}:' line is missing or blank")
    try:
        value = dt.datetime.fromisoformat(m.group(1))
    except ValueError as exc:
        raise BadInput(f"the sheet's {name} time is not ISO 8601: {m.group(1)!r}") from exc
    return value if value.tzinfo else value.astimezone()


def load_rules(session, start, end):
    """Rubric 4.5: the session is at most 45 minutes; other sessions are on another day or 30 minutes away."""
    minutes = (end - start).total_seconds() / 60
    out = [rule("4.5 session length", round(minutes, 1), f"<= {SESSION_MAX_MIN} min",
                minutes <= SESSION_MAX_MIN, "from the sheet's start and end lines")]
    gaps = []
    for other in SESSIONS:
        path = log_path(other)
        if other == session or not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if not data.get("start") or not data.get("end"):
            continue
        o_start, o_end = dt.datetime.fromisoformat(data["start"]), dt.datetime.fromisoformat(data["end"])
        same_day = o_start.astimezone().date() == start.date() or o_end.astimezone().date() == start.date()
        gap = max((start - o_end).total_seconds(), (o_start - end).total_seconds()) / 60
        gaps.append({"session": other, "same_day": same_day, "gap_min": round(gap, 1),
                     "ok": (not same_day) or gap >= BREAK_MIN})
    out.append(rule("4.5 break between sessions", gaps, f"another day or >= {BREAK_MIN} min",
                    all(g["ok"] for g in gaps), "against the sessions already opened"))
    return out


def _run_records():
    """Every run folder's run.json under $BENCH/runs, as {run id: (folder, run)}; voids left out."""
    out = {}
    runs = ROOT / "runs"
    for path in sorted(runs.glob("*/run.json")) if runs.is_dir() else []:
        run = json.loads(path.read_text(encoding="utf-8"))
        if not run.get("void"):
            out[path.parent.name] = (path.parent, run)
    return out


def _agent_video(run_dir):
    """The agent's own .mp4 of a block A run, from artifacts.json (kind agent-output); master.mp4 first."""
    try:
        files = record.load_artifacts(run_dir)
    except ValueError:
        return None
    mp4 = [f["path"] for f in files if f.get("kind") == "agent-output" and f["path"].endswith(".mp4")]
    mp4.sort(key=lambda p: (Path(p).name != "master.mp4", p))
    return mp4[0] if mp4 else None


def build_manifest(session, tables=()):
    """The manifest of one session from the run records and the gate results (see the module doc)."""
    if session not in SESSIONS:
        raise BadInput(f"session must be one of {SESSIONS}")
    sources, inputs = [], []
    if session == 1:
        for arm_file in sorted((ROOT / "arms").glob("*.json")):
            arm = arm_file.stem
            video = ROOT / "templates" / arm / "ref-render" / "master.mp4"
            if video.is_file():
                sources.append({"arm": arm, "run_id": f"REF-{arm}", "note": "REF", "video": str(video)})
        return {"session": 1, "sources": sources, "inputs": inputs}
    passed = {}
    if session in (3, 4):
        if not tables:
            raise BadInput("sessions 3 and 4 need the opened S10 tables (--table docs/bench/sealed/<batch>/by-arm/S10.json)")
        for t in tables:
            data = json.loads(Path(t).read_text(encoding="utf-8"))
            inputs.append({"table": str(t), "sha256": record.sha256(t)})
            for arm, by_run in data.items():
                for run_id, row in by_run.items():
                    if not isinstance(row, dict) or "correct" not in row:
                        raise BadInput(f"{t}: {arm} {run_id} has no 'correct'")
                    passed[run_id] = row["correct"] is True
    for run_id, (run_dir, run) in _run_records().items():
        cell = run.get("cell")
        note = "A" if run.get("block") == "A" else cell
        if note not in SESSION_NOTES[session]:
            continue
        entry = {"arm": run["arm"], "run_id": run_id, "note": note, "replicate": run.get("replicate"),
                 "model": run.get("model"), "effort": run.get("effort")}
        if session == 2:
            gate = run_dir / "score" / "first_cut.json"
            data = json.loads(gate.read_text(encoding="utf-8")) if gate.is_file() else {}
            entry["passed"] = ((data.get("watchable") or {}).get("pass") is True)
            entry["video"] = _agent_video(run_dir)
            if gate.is_file():
                inputs.append({"first_cut": str(gate), "sha256": record.sha256(gate)})
        else:
            entry["passed"] = passed.get(run_id, False)
            entry["video"] = str(run_dir / "score" / "master.mp4")
        if entry["video"] is None or not Path(entry["video"]).is_file():
            entry["passed"] = False
            entry["missing_video"] = True
            entry["video"] = entry["video"] or ""
        sources.append(entry)
    out = {"session": session, "sources": sources, "inputs": inputs}
    if session == 3:
        ref = ROOT / "templates" / "remotion" / "ref-render" / "master.mp4"
        out["base"] = {n: {"arm": "remotion", "video": str(ref)} for n in ("N7", "N8")}
    return out


def write_manifest(session, out_path, tables=()):
    """Write the manifest to `out_path`, which must not exist. Returns the path."""
    out = Path(out_path)
    if out.exists():
        raise BadInput(f"{out} exists; a manifest is never overwritten")
    data = build_manifest(session, tables)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return out


def open_session(session):
    if session not in SESSIONS:
        raise BadInput(f"session must be one of {SESSIONS}")
    sheet = sheet_path(session)
    if not sheet.exists():
        raise BadInput(f"no sheet {sheet}")
    lines = sheet.read_text(encoding="utf-8").splitlines()
    if len(lines) < HEADER_LINES + 1:
        raise BadInput("the sheet is too short")
    m = re.fullmatch(r"# key sha256: ([0-9a-f]{64})", lines[0])
    if not m:
        raise BadInput("line 1 of the sheet is not '# key sha256: <hash>'")
    if not re.fullmatch(r"# device:\s*\S.*", lines[1]):
        raise BadInput("line 2 of the sheet does not name the device")
    start, end = sheet_time(lines[2], "start"), sheet_time(lines[3], "end")
    if end <= start:
        raise BadInput("the session's end is not after its start")
    if not committed(sheet):
        raise BadInput(f"{sheet} is not committed, or has changes that are not committed")
    rows = list(csv.DictReader(lines[HEADER_LINES:]))
    errors = validate_rows(session, rows)
    if errors:
        raise BadInput("; ".join(errors[:10]))
    kp = key_path(session)
    if not kp.exists():
        raise BadInput(f"no key {kp}")
    if record.sha256(kp) != m.group(1):
        raise BadInput("the key's SHA-256 does not match line 1 of the sheet")
    key = json.loads(kp.read_text(encoding="utf-8"))
    clips = key["clips"]
    by_label = {r["label"]: r for r in rows}
    if set(by_label) != set(key["order"]):
        missing = set(key["order"]) ^ set(by_label)
        raise BadInput(f"sheet labels do not match the key: {sorted(missing)}")
    rules, cells = analyse(session, clips, by_label)
    rules.extend(load_rules(session, start, end))
    result = {"session": session, "key_sha256": m.group(1), "rules": rules, "cells": cells,
              "no_clip": key.get("no_clip", []), "start": start.isoformat(), "end": end.isoformat(),
              "minutes": round((end - start).total_seconds() / 60, 1), "clips": len(clips)}
    log_path(session).parent.mkdir(parents=True, exist_ok=True)
    if log_path(session).exists():
        record.keep_aside(log_path(session))
    log_path(session).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {log_path(session)}", file=sys.stderr)
    return result


# ---------------------------------------------------------------- self-test

def _ok(name, cases):
    """Print one line for a check. cases: list of (label, bool)."""
    bad = [label for label, good in cases if not good]
    status = "PASS" if not bad else "FAIL"
    print(f"{status} {name}: {len(cases)} cases" + (f" failed: {bad}" if bad else ""))
    return not bad


def _make_source(path, seconds):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y",
           "-f", "lavfi", "-i", f"testsrc2=size=64x112:rate=30:duration={seconds}",
           "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)


def _git(path, *args):
    return subprocess.run(["git", "-C", str(path), "-c", "user.name=blind-test",
                           "-c", "user.email=blind-test@localhost", *args],
                          check=True, capture_output=True, text=True)


def _commit(path, msg):
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "--no-gpg-sign", "-m", msg)


def _value_for(session, col):
    if session == 2:
        return "none" if col == "tool_guess" else "3"
    if session == 3:
        return "2" if col == "accept" else "no"
    return "no" if col == "sound_wrong" else "yes"


def _fill_sheet(session):
    sp = sheet_path(session)
    lines = sp.read_text(encoding="utf-8").splitlines()
    header = next(csv.reader([lines[HEADER_LINES]]))
    start = START_TIMES.get(session, "2026-12-01T10:00:00+00:00")
    end = (dt.datetime.fromisoformat(start) + dt.timedelta(minutes=10)).isoformat()
    out = [lines[0], "# device: self-test", f"# start: {start}", f"# end: {end}", lines[HEADER_LINES]]
    for line in lines[HEADER_LINES + 1:]:
        row = next(csv.reader([line]))
        for i, col in enumerate(header):
            if col in SCORE_FIELDS[session]:
                row[i] = _value_for(session, col)
        out.append(",".join(row))
    sp.write_text("\n".join(out) + "\n", encoding="utf-8")


START_TIMES = {}


def _refused(fn, needle):
    """True when fn raises BadInput and its message holds needle."""
    try:
        fn()
    except BadInput as exc:
        return needle in str(exc)
    return False


def _self_test():
    global ROOT, DOCS, build_clip
    saved = (ROOT, DOCS, build_clip)
    base = TESTDATA / "run"
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    ROOT, DOCS = base / "bench", base / "movas" / "docs" / "bench"
    results = []
    try:
        results.append(_ok("frames_ok (section 8 table)", [
            ("N7 1260-1559 passes", frames_ok("N7", 1260, 1559)),
            ("N7 1260-1560 refused", not frames_ok("N7", 1260, 1560)),
        ]))
        results.append(_ok("plan_gain (step 2, normal)", [
            ("L -30 P -20 gives +14, not limited", gain_ok(-30.0, -20.0, 14.0, False)),
            ("gain 15 refused", not gain_ok(-30.0, -20.0, 15.0, False)),
        ]))
        results.append(_ok("plan_gain (step 2, peak limit)", [
            ("L -30 P -3 gives 1.5, limited", gain_ok(-30.0, -3.0, 1.5, True)),
            ("gain 11 unlimited refused", not gain_ok(-30.0, -3.0, 11.0, False)),
        ]))
        results.append(_ok("loud_ok (step 4)", [
            ("-16.2 passes", loud_ok(-16.2, False)),
            ("-16.8 unlimited refused", not loud_ok(-16.8, False)),
            ("-16.8 peak-limited passes", loud_ok(-16.8, True)),
        ]))
        results.append(_ok("label_ok (rule 5)", [
            ("ABCD passes", label_ok("ABCD")),
            ("abcd refused", not label_ok("abcd")),
            ("AB3D refused", not label_ok("AB3D")),
        ]))
        first = draw_labels(10)
        second = draw_labels(10, taken=first)
        results.append(_ok("draw_labels (rule 5)", [
            ("10 distinct 4-letter labels", len(set(first)) == 10 and all(label_ok(x) for x in first)),
            ("a later draw avoids the taken labels", not set(first) & set(second)),
        ]))
        pairs = [("AAAA", "BBBB")]
        order = draw_order([("shuffle", ["AAAA", "BBBB", "CCCC", "DDDD", "EEEE", "FFFF"])], pairs)
        results.append(_ok("order_ok and draw_order (step 6)", [
            ("drawn order keeps the twin gap", order_ok(order, pairs)),
            ("gap 3 passes", order_ok(["A", "x", "y", "B"], [("A", "B")])),
            ("gap 2 refused", not order_ok(["A", "x", "B"], [("A", "B")])),
        ]))
        results.append(_ok("model_ok (A31, session 3)", [
            ("Sonnet low passes", model_ok({"model": "claude-sonnet-5-5", "effort": "low"})),
            ("Opus high refused", not model_ok({"model": "claude-opus-5-5", "effort": "high"})),
        ]))
        results.append(_ok("pick_block_a (session 2)", [
            ("run 1 passing is picked", pick_block_a([{"replicate": 1, "passed": True},
                                                       {"replicate": 2, "passed": True}])["replicate"] == 1),
            ("run 1 failing picks run 2, not run 3", pick_block_a(
                [{"replicate": 1, "passed": False}, {"replicate": 2, "passed": True},
                 {"replicate": 3, "passed": True}])["replicate"] == 2),
            ("no run passing gives None", pick_block_a([{"replicate": 1, "passed": False}]) is None),
        ]))
        good = {"label": "AAAA", "verdict": "3", "pacing": "3", "motion": "3", "sound": "3",
                "meaning": "3", "defects": "0", "notes": "", "tool_guess": "none"}
        results.append(_ok("validate_rows (session 2 scale and blanks)", [
            ("valid row has no error", validate_rows(2, [good]) == []),
            ("verdict 6 refused", validate_rows(2, [dict(good, verdict="6")]) != []),
            ("blank motion refused", validate_rows(2, [dict(good, motion="")]) != []),
        ]))
        results.append(_ok("not_blind (4.6)", [
            ("3 right guesses is blind", not_blind(3, 6)["pass"]),
            ("4 right guesses is not blind", not not_blind(4, 6)["pass"]),
        ]))
        results.append(_ok("hidden_repeat_verdicts (4.6)", [
            ("verdicts 3 and 3 pass", hidden_repeat_verdicts([("movas", 3, 3)])[0]["pass"]),
            ("verdicts 2 and 4 refused", not hidden_repeat_verdicts([("movas", 2, 4)])[0]["pass"]),
        ]))
        results.append(_ok("repeat_agreement (4.6, session 3)", [
            ("3 of 4 agree passes", repeat_agreement([(3, 3), (1, 1), (2, 2), (1, 3)])["pass"]),
            ("2 of 4 agree refused", not repeat_agreement([(3, 3), (1, 1), (2, 1), (1, 3)])["pass"]),
        ]))
        results.append(_ok("session4_audit (4.6)", [
            ("no 'no' passes", session4_audit([("movas", "N3", 0)])[0]["pass"]),
            ("one 'no' refused", not session4_audit([("movas", "N3", 1)])[0]["pass"]),
        ]))

        # Real ffmpeg: session 4, one arm, a 24 s source, so frames 270 to 719 exist.
        src = base / "src720.mp4"
        _make_source(src, 24)
        m4 = base / "manifest4.json"
        m4.write_text(json.dumps({"sources": [
            {"arm": "movas", "run_id": "R1-N3-movas-r1", "note": "N3", "replicate": 1,
             "passed": True, "video": str(src)},
            {"arm": "movas", "run_id": "R1-N4-movas-r1", "note": "N4", "replicate": 1,
             "passed": True, "video": str(src)},
        ]}), encoding="utf-8")
        DOCS.mkdir(parents=True)
        _git(DOCS, "init", "-q")
        digest = make(4, m4)
        key4 = json.loads(key_path(4).read_text(encoding="utf-8"))
        frames_ok_all, loud_ok_all, mtime_ok = True, True, True
        for label, c in key4["clips"].items():
            clip = review_dir(4) / f"{label}.mp4"
            frames_ok_all &= media.probe(clip)["frames"] == 240
            loud_ok_all &= loud_ok(audio.loudness(clip)["lufs"], c["peak_limited"])
            mtime_ok &= int(clip.stat().st_mtime) == MTIME
        results.append(_ok("make real session 4 (cut, gain, encode, mtime)", [
            ("each clip has 240 frames", frames_ok_all),
            ("each clip measures -16 LUFS within 0.5 or is peak-limited", loud_ok_all),
            ("one mtime on every clip", mtime_ok),
            ("printed key hash is the key file's hash", digest == record.sha256(key_path(4))),
        ]))
        sheet = sheet_path(4)
        _fill_sheet(4)
        _commit(DOCS, "sheet and key")
        opened = open_session(4)
        results.append(_ok("open session 4 on a committed, filled sheet", [
            ("every rule passes when every answer is yes", all(r["pass"] for r in opened["rules"])),
        ]))
        committed_text = sheet.read_text(encoding="utf-8")
        lines = committed_text.splitlines()
        row0 = HEADER_LINES + 1
        blank = lines[:row0] + [lines[row0][:-len("no")] if lines[row0].endswith(",no") else lines[row0]] \
            + lines[row0 + 1:]
        sheet.write_text("\n".join(blank) + "\n", encoding="utf-8")
        _commit(DOCS, "blank field")
        blank_refused = _refused(lambda: open_session(4), "blank")
        sheet.write_text(committed_text, encoding="utf-8")
        _commit(DOCS, "restore sheet")
        key_text = key_path(4).read_text(encoding="utf-8")
        key_path(4).write_text(key_text + " ", encoding="utf-8")
        mismatch_refused = _refused(lambda: open_session(4), "does not match")
        key_path(4).write_text(key_text, encoding="utf-8")
        sheet.write_text(committed_text.replace("yes", "yes ", 1), encoding="utf-8")
        uncommitted_refused = _refused(lambda: open_session(4), "not committed")
        sheet.write_text(committed_text, encoding="utf-8")
        no_start = committed_text.replace(lines[2], "# start:")
        sheet.write_text(no_start, encoding="utf-8")
        _commit(DOCS, "blank start")
        start_refused = _refused(lambda: open_session(4), "start")
        sheet.write_text(committed_text, encoding="utf-8")
        _commit(DOCS, "restore sheet 2")
        log4 = json.loads(log_path(4).read_text(encoding="utf-8"))
        length = next(r for r in log4["rules"] if r["rule"] == "4.5 session length")
        results.append(_ok("session times (rubric 4.5) and key loudness before the gain", [
            ("start and end recorded, 10 min, length rule passes", log4["minutes"] == 10.0 and length["pass"]),
            ("a blank start line is refused", start_refused),
            ("the key holds the loudness and true peak before the gain",
             all(c.get("lufs_before") is not None and c.get("dbtp_before") is not None
                 for c in key4["clips"].values())),
        ]))
        late = dt.datetime.fromisoformat("2026-12-01T10:20:00+00:00")
        near = load_rules(2, late, late + dt.timedelta(minutes=50))
        far = load_rules(2, late + dt.timedelta(days=1), late + dt.timedelta(days=1, minutes=20))
        results.append(_ok("rubric 4.5 limits as rule results", [
            ("50 minutes fails the length rule", not near[0]["pass"]),
            ("10 minutes after session 4 on the same day fails the break rule", not near[1]["pass"]),
            ("the next day passes both", far[0]["pass"] and far[1]["pass"]),
        ]))
        results.append(_ok("open refusals: blank field, key hash, uncommitted sheet", [
            ("a blank field is refused", blank_refused),
            ("a key that does not match the sheet hash is refused", mismatch_refused),
            ("an uncommitted change is refused", uncommitted_refused),
        ]))

        # Manifest producer: sessions 3 and 4 from run records and an opened S10 table.
        for rid, cell, ok in (("R1-D-N3-movas-r1", "N3", True), ("R1-D-N3-movas-r2", "N3", False),
                              ("R1-D-N4-movas-r1", "N4", True), ("R1-D-N4-movas-r9", "N4", True)):
            rd = ROOT / "runs" / rid
            (rd / "score").mkdir(parents=True)
            run = {"arm": "movas", "block": "D", "cell": cell, "replicate": 1, "model": "claude-sonnet-5-5",
                   "effort": "low"}
            if rid.endswith("r9"):
                run["void"] = "usage_limit"
            (rd / "run.json").write_text(json.dumps(run), encoding="utf-8")
            (rd / "score" / "master.mp4").write_bytes(b"m")
        table = base / "S10.json"
        table.write_text(json.dumps({"movas": {"R1-D-N3-movas-r1": {"correct": True},
                                               "R1-D-N3-movas-r2": {"correct": False},
                                               "R1-D-N4-movas-r1": {"correct": True}}}), encoding="utf-8")
        man = build_manifest(4, [table])
        got = {s["run_id"]: s["passed"] for s in man["sources"]}
        results.append(_ok("manifest producer (session 4 from S10 tables)", [
            ("passed runs and the failed run read from the table",
             got == {"R1-D-N3-movas-r1": True, "R1-D-N3-movas-r2": False, "R1-D-N4-movas-r1": True}),
            ("a void run is left out", "R1-D-N4-movas-r9" not in got),
            ("session 4 without a table is refused", _refused(lambda: build_manifest(4, []), "S10 tables")),
            ("an existing manifest file is not overwritten",
             _refused(lambda: write_manifest(4, table, [table]), "never overwritten")),
        ]))

        # Session 3 with a stub cutter: base views, group order, twin gap, Sonnet rule.
        def stub(video, first, last, out, work):
            out.write_bytes(Path(video).read_bytes() + f"{first}-{last}".encode())
            return {"gain_db": 0.0, "peak_limited": False, "lufs_after": -16.0}

        build_clip = stub
        srcs = []
        for note in ("N7", "N8"):
            for rep in (1, 2, 3):
                v = base / f"{note}-{rep}.mp4"
                v.write_bytes(f"{note}{rep}".encode())
                for arm in ("movas", "remotion"):
                    srcs.append({"arm": arm, "run_id": f"R1-{note}-{arm}-r{rep}", "note": note,
                                 "replicate": rep, "passed": True, "video": str(v),
                                 "model": "claude-sonnet-5-5", "effort": "low"})
        bases = {"N7": {"arm": "remotion", "video": str(base / "N7-1.mp4")},
                 "N8": {"arm": "remotion", "video": str(base / "N8-1.mp4")}}
        m3 = base / "manifest3.json"
        m3.write_text(json.dumps({"sources": srcs, "base": bases}), encoding="utf-8")
        DOCS = base / "movas3" / "docs" / "bench"
        DOCS.mkdir(parents=True)
        _git(DOCS, "init", "-q")
        make(3, m3)
        key3 = json.loads(key_path(3).read_text(encoding="utf-8"))
        order = key3["order"]
        clips3 = key3["clips"]
        groups = [clips3[x]["note"] for x in order]
        n8_start = order.index("BASE-N8")
        results.append(_ok("make session 3 stub: base views, groups, twin gap", [
            ("BASE-N7 plays first", order[0] == "BASE-N7"),
            ("N7 clips then BASE-N8 then N8 clips", groups[1:n8_start] == ["N7"] * (n8_start - 1)
             and all(g == "N8" for g in groups[n8_start + 1:])),
            ("every repeat is 3 or more places from its twin", all(
                abs(order.index(k) - order.index(v["twin"])) >= 3
                for k, v in clips3.items() if v["kind"] == "repeat")),
            ("four hidden repeats", sum(1 for v in clips3.values() if v["kind"] == "repeat") == 4),
        ]))
        results.append(_ok("make session 3 refuses an Opus source (A31)", [
            ("Opus high N8 source refused", _refused(lambda: make(3, _opus_manifest(base, srcs, bases)),
                                                     "Sonnet low")),
        ]))
    finally:
        ROOT, DOCS, build_clip = saved
    passed = all(results)
    print("PASS self-test" if passed else "FAIL self-test")
    return 0 if passed else 3


def _opus_manifest(base, srcs, bases):
    bad = [dict(s) for s in srcs]
    bad[-1]["model"] = "claude-opus-5-5"
    bad[-1]["effort"] = "high"
    path = base / "manifest3-opus.json"
    path.write_text(json.dumps({"sources": bad, "base": bases}), encoding="utf-8")
    return path


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--self-test" in argv:
        return _self_test()
    parser = argparse.ArgumentParser(prog="blind.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="build one session's clips and key")
    mk.add_argument("session", type=int, choices=SESSIONS)
    mk.add_argument("--manifest", required=True, type=Path)
    op = sub.add_parser("open", help="check the sheet and apply rubric 4.6")
    op.add_argument("session", type=int, choices=SESSIONS)
    mf = sub.add_parser("manifest", help="write one session's manifest from the run records and gate results")
    mf.add_argument("session", type=int, choices=SESSIONS)
    mf.add_argument("--out", required=True, type=Path)
    mf.add_argument("--table", action="append", default=[], help="an opened by-arm/S10.json (sessions 3 and 4)")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "make":
            print(make(args.session, args.manifest))
        elif args.cmd == "manifest":
            print(write_manifest(args.session, args.out, args.table))
        else:
            open_session(args.session)
        return 0
    except BadInput as exc:
        print(f"blind.py: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - internal errors exit 3 by convention
        print(f"blind.py: internal error: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
