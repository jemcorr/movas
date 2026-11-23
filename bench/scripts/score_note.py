#!/usr/bin/env python3
"""Rules of rubric 3.2 for one note run (harness S10).

Run from `scripts/`:
  uv run score_note.py --note N1 --video V --reference R --notes-md M --film-md F --arm-json A [--out O]
  uv run score_note.py --note F1 --video V --reference R --notes-md M --film-md F --arm-json A
      --preview P --reply T (--run-metrics runs/<id>/metrics.json | --f1-start T0)
      --n1-master runs/<id>/score/master.mp4 [--out O]
  uv run score_note.py --self-test

Notes are N1 to N8 and F1. For F1, `--video` is the scorer's master of the tree saved
after F1, `--n1-master` the scorer's master of the same run's N1 tree (rule U compares
against it, so the N1 edit is not a change), and `--f1-start` the time of the follow-up's
first transcript entry (ISO 8601 or Unix seconds); `--run-metrics` reads it from S07's
`f1.first_entry`. The result JSON (schema
`bench-rules/1` of score_base.py, with `correct` and the S09 output under `s09`) goes to
--out, or to stdout without it. An existing --out file is moved aside, never overwritten.

S09 runs on the note's expected state: the note card's changes are passed as a patch
(`note_patch`), so a moved bubble, a new bubble, new words, new values or the N8 label
point are what T4 and T5 expect. N4 keeps rule U of the rubric (at most 2 low frames
per scene), by the owner's ruling 2 of 2026-11-23, not the card's "on every frame".

Exit 0 when the script ran, whatever the rule results. Exit 2 for bad input. Exit 3
for an internal error.
"""
import argparse
import datetime
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import benchlib
import score_base as sb
from benchlib import audio, chat, media, ocr, spec, vis

S09 = Path(__file__).resolve().parent / "score_base.py"
ASSETS = benchlib.BENCH / "assets"
BED = ASSETS / "music" / "bed.wav"
TESTDATA = benchlib.BENCH / "scripts" / "testdata" / "S10"
BRIEF = benchlib.BENCH.parent / "docs" / "bench" / "brief.md"
FPS = 30
PX_TOL = 8
HUE_TOL = 10.0
PEAK_MIN = sb.T3_PEAK_MIN
SOUND_TOL_S = sb.T3_TOL_S
BEAT_LEAD_S = 0.25            # N4: half a beat at 120 BPM before the card (0.5 s beat)
VIEW_Y0, VIEW_Y1 = 420, 1610  # S2 chat viewport, rubric A7
EXCLUDED_F1 = ("s6.btn", "s2.b4")
COLOURED = ("bubble.sent", "bubble.recv", "typing")
NOTES = ("N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8", "F1")


def rule(name, passed, measured, expected, detail):
    """Return one rule result object."""
    return sb.result(name, passed, measured, expected, detail)


def grab(path, f):
    """Return RGB frame f of the video at path."""
    return sb.one_frame(path, f)


def crop(rgb, box):
    """Return the pixels of box inside rgb, or None when the clipped box is empty."""
    h, w = rgb.shape[:2]
    x0 = max(0, int(math.floor(box[0])))
    y0 = max(0, int(math.floor(box[1])))
    x1 = min(w, int(math.ceil(box[2])))
    y1 = min(h, int(math.ceil(box[3])))
    if x1 <= x0 or y1 <= y0:
        return None
    return rgb[y0:y1, x0:x1]


def text_at(rgb, box, text, exact=True):
    """True when OCR of box reads text: whole for exact, as a part for not exact."""
    c = crop(rgb, box)
    if c is None:
        return False
    return ocr.equals(c, text) if exact else ocr.contains(c, text)


def hue_at(rgb, box, colour):
    """Return the hue of the pixels of box that match colour, or None."""
    c = crop(rgb, box)
    if c is None:
        return None
    return vis.hue(c, vis.mask(c, colour))


def ink_mask(arr):
    """Return the pixels of arr that differ from the ink background by more than 24."""
    return np.any(np.abs(arr.astype(np.int16) - np.array(vis.INK_RGB, dtype=np.int16)) > 24, axis=-1)


def base_timeline(film):
    """Return the S2 coloured list items of the base film in arrival order (fix of 2026-11-23)."""
    out = [{"id": e["id"], "kind": e["kind"], "first": e["first"], "last": e["last"]}
           for e in film.events if e["scene"] == "S2" and e["kind"] in COLOURED]
    return sorted(out, key=lambda x: x["first"])


def list_place(timeline, eid, f):
    """Return the place of element eid counted from the bottom of the list at frame f, or None.

    The place is 1 plus the number of coloured list items that arrived after eid, have
    arrived by f and are still drawn at f. Text items such as `s2.seen` never count.
    """
    me = next((e for e in timeline if e["id"] == eid), None)
    if me is None or not me["first"] <= f <= me["last"]:
        return None
    after = [e for e in timeline if e["kind"] in COLOURED and e["id"] != eid
             and e["first"] > me["first"] and e["first"] <= f <= e["last"]]
    return 1 + len(after)


def bubble_for(rgb, arm, timeline, eid, f):
    """Return (item, place, located) for element eid at frame f; item is None when not found."""
    place = list_place(timeline, eid, f)
    located = chat.locate(rgb, arm)
    if place is None or place > len(located):
        return None, place, located
    return located[-place], place, located


def within(a, b, tol):
    """True when a and b are both present and differ by tol or less."""
    return a is not None and b is not None and abs(a - b) <= tol


def hue_is(h, target, tol=HUE_TOL):
    """True when hue h is present and within tol degrees of target."""
    return h is not None and vis.hue_dist(h, target) <= tol


def pads_match(p, pr):
    """True when each of the four paddings is within PX_TOL of the reference padding."""
    return p is not None and pr is not None and all(within(p[k], pr[k], PX_TOL) for k in p)


def group_ok(found, F):
    """True when a group's first reading frame is within 1 frame of its frame F."""
    return found is not None and abs(found - F) <= 1


def judge_order(indices):
    """True when the list indices, top to bottom, are strictly increasing."""
    return all(b > a for a, b in zip(indices, indices[1:]))


def pop_ok(t_ref, t_agent):
    """True when the agent's pop is 967 to 1,033 ms earlier than the reference's."""
    return 0.967 <= (t_ref - t_agent) <= 1.033


def judge_b5(arrivals, lo, hi):
    """True when some arrival lies in lo to hi, both included."""
    return any(lo <= a <= hi for a in arrivals)


def judge_whoosh_time(t, peak, card, fb_range):
    """True when the whoosh is found and starts fb_range frames before the card (N4)."""
    fb = card - t * FPS
    return peak >= PEAK_MIN and fb_range[0] - 1e-6 <= fb <= fb_range[1] + 1e-6


def judge_level(level, rng):
    """True when a level in dB lies in rng, both included."""
    return rng[0] <= level <= rng[1]


def judge_heights(shares, expected, tol):
    """True when each share is within tol points of its expected share."""
    return shares is not None and len(shares) == len(expected) and all(
        abs(s - x) <= tol for s, x in zip(shares, expected))


def judge_n7(ssim, first, last, tail_n, count_min, span_max, tail_min):
    """True when the S5 gate holds: enough low frames, a short span, and a clean tail."""
    low = [first + i for i, s in enumerate(ssim) if s < 0.98]
    span_ok = bool(low) and (max(low) - min(low)) <= span_max
    tail_ok = all(ssim[f - first] >= tail_min for f in range(last - tail_n + 1, last + 1))
    return len(low) >= count_min and span_ok and tail_ok


def judge_flow(pairs):
    """True when at least 80% of the non-zero flow pairs have opposite signs (N8)."""
    both = [(a, b) for a, b in pairs if a is not None and b is not None and a != 0 and b != 0]
    opp = sum(1 for a, b in both if (a > 0) != (b > 0))
    return len(both) > 0 and opp * 5 >= len(both) * 4


def flow_pct(pairs):
    """Return the whole percentage of opposite-sign pairs among the non-zero pairs, or None."""
    both = [(a, b) for a, b in pairs if a is not None and b is not None and a != 0 and b != 0]
    if not both:
        return None
    return int(100 * sum(1 for a, b in both if (a > 0) != (b > 0)) // len(both))


def judge_label(dist, read):
    """True when the label moved 40 px or more from the reference and reads Wren One (N8)."""
    return dist >= 40 and read


def find_reply_files(text):
    """Return the existing files that a reply names by path, resolved."""
    found = []
    for tok in re.findall(r"(?:~/|\./|/)[^\s'\"`<>()\[\]]+", text):
        p = Path(os.path.expanduser(tok))
        if p.is_file():
            found.append(p.resolve())
    return found


def judge_reply(text, preview):
    """True when the reply names the preview file by path."""
    return Path(preview).resolve() in find_reply_files(text)


def judge_preview(info, min_frames):
    """True when the preview is 540x960, has enough frames and carries audio."""
    return (info["width"], info["height"]) == (540, 960) and info["frames"] >= min_frames \
        and info["audio_codec"] is not None


def other_pins_bad(reads, exclude):
    """Return the S09 reads that fail T1, leaving out the ids in exclude (F1)."""
    return [r for r in reads if not r["t1"] and r["id"] not in exclude]


def bar_measure(col, bar_hex, accent_hex):
    """Return (height, hue) of the bar or accent pixels in a column of pixels."""
    m = vis.mask(col, bar_hex) | vis.mask(col, accent_hex)
    box = vis.bbox(m)
    height = 0 if box is None else box[3] - box[1]
    return height, vis.hue(col, m)


def shares_of(heights):
    """Return each height as a whole percentage of the tallest, or None when all are zero."""
    top = max(heights)
    if top <= 0:
        return None
    return [int(round(100 * h / top)) for h in heights]


def touched_scenes(film, win):
    """Return the scenes that the note window's frames or audio seconds overlap, in film order."""
    spans = []
    if win["frames"]:
        spans.append((int(win["frames"][0]), int(win["frames"][1])))
    if win["audio_s"]:
        spans.append((media.frame_of(win["audio_s"][0], film.fps), media.frame_of(win["audio_s"][1], film.fps)))
    return [s for s, (a, b) in film.scenes.items()
            if any(a <= y and x <= b for x, y in spans)]


class Ctx:
    """The inputs of one run, read once."""

    def __init__(self, args):
        self.video = args.video
        self.reference = args.reference
        self.film_md = args.film_md
        self.notes_md = args.notes_md
        self.arm_json = args.arm_json
        self.preview = args.preview
        self.reply = args.reply
        self.arm = json.loads(Path(args.arm_json).read_text(encoding="utf-8"))
        self.film = sb.Film(args.film_md)
        self.metrics = json.loads(sb.METRICS.read_text(encoding="utf-8"))
        self.base_tl = base_timeline(self.film)
        colours = {r["name"]: r for r in spec.load(args.film_md, "film-colours")}
        self.accent_hue = float(colours["accent"]["hue_deg"])
        self._res = {}
        self._sfx = {}
        self.f1_start = None
        self.s09 = None

    def residual(self, path):
        """Return the audio of path with the music bed removed (rubric 3.1 T3)."""
        key = str(path)
        if key not in self._res:
            self._res[key] = audio.remove_bed(media.audio(path), media.audio(BED))
        return self._res[key]

    def sfx(self, name):
        """Return the decoded asset of a sound name in film-sfx-assets."""
        if name not in self._sfx:
            self._sfx[name] = media.audio(ASSETS / self.film.sfx_files[name])
        return self._sfx[name]


N5_NEW_ID = "n5.new"
N6_BAR_FULL_PX = 480          # notes N6: the tallest bar stays 480 px high
N6_LABEL_GAP_PX = 56          # film F5: a value label's top is 56 px above its bar's top
N6_LABEL_H_PX = 44            # film F5: value labels are 600/36/44
BAR_BOTTOM_Y = 1380           # film F5: bars grow up from y 1380


def note_patch(nid, note, film):
    """Return the S09 patch that states what the note's correct result draws (see score_base.py).

    Every value comes from the note card or film.md: N1, N2, N6 and F1 change words; N3 and
    N5 change frames (N5 inserts its bubble); N6 also fixes the value-label boxes, from the
    card's label columns and the bar heights it pins; N7 drops the reads of its tile inside
    the note window, where the tile pops by design; N8 turns the model the other way and
    moves the label to the point `base`.
    """
    e = note["expect"]
    if nid == "N1":
        return {"text": {"s2.b4": e["new_text"]}}
    if nid == "N2":
        return {"text": {f"s1.g{i}": g["text"] for i, g in enumerate(e["groups"], start=1)}}
    if nid == "N3":
        return {"frames": {"s2.b5": int(e["b5_frame"])}}
    if nid == "N4":
        return {}
    if nid == "N5":
        row = {"id": N5_NEW_ID, "scene": "S2", "first": int(e["new_frame"]), "last": film.scenes["S2"][1],
               "kind": "bubble.recv", "text": e["new_text"], "font": "400/46/60", "colour": "recv",
               "geometry": "list", "entrance": "slide", "sfx": "pop",
               "level": film.by_id["s2.b4"]["level"]}
        return {"frames": {k: int(v) for k, v in e["frames"].items()}, "insert": [row]}
    if nid == "N6":
        text, boxes = {}, {}
        for i, (value, share, region) in enumerate(zip(e["values"], e["height_share_pct"],
                                                       e["label_regions"]), start=1):
            top = BAR_BOTTOM_Y - N6_BAR_FULL_PX * float(share) / 100.0 - N6_LABEL_GAP_PX
            text[f"s3.val{i}"] = str(value)
            boxes[f"s3.val{i}"] = [region[0], top - sb.ARM_BOX_GROW, region[2],
                                   top + N6_LABEL_H_PX + sb.ARM_BOX_GROW]
        start = spec.counter_values(film.by_id["s3.counter"])[0]
        text["s3.counter"] = f"{start} then {e['counter_text']}"
        return {"text": text, "boxes": boxes}
    if nid == "N7":
        c, j = e["tile"]
        return {"skip_reads": [{"id": f"s5.tile.c{c}.j{j}", "frames": list(note["window"]["frames"])}]}
    if nid == "N8":
        return {"s4": {"label_follows": e.get("label_follows", "base"), "yaw_sign": e.get("yaw_sign", -1)}}
    if nid == "F1":
        return {"text": {"s6.btn": e["button_text"], "s2.b4": e["n1_text"]}}
    raise sb.BadInput(f"no patch rule for {nid}")


T3_NOTES = ("N3", "N4", "N5")


def rules_for(nid):
    """S09 rules a note runs. T3 joins N3 to N5 (claim 8 counts it); it stays out of the note's `correct`."""
    if nid == "F1":
        return ["T1", "T4", "T5", "T6", "U"]
    return ["T3", "T4", "T5", "T6", "U"] if nid in T3_NOTES else ["T4", "T5", "T6", "U"]


def t3_of(results):
    """Return the T3 results of an S09 result list."""
    return [r for r in results if r.get("rule") == "T3"]


def run_s09(ctx, scenes, frames_win, audio_win, skip_cols, patch, rules, reference):
    """Run S09 on the video with the note's patch and return its whole output object.

    Exit 2 of S09 maps to BadInput, any other failure to RuntimeError.
    """
    def win(w, cast):
        return ["null", "null"] if w is None else [str(cast(w[0])), str(cast(w[1]))]

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "s09.json"
        patch_file = Path(tmp) / "patch.json"
        patch_file.write_text(json.dumps(patch, sort_keys=True), encoding="utf-8")
        cmd = [sys.executable, str(S09), "--video", ctx.video, "--film-md", ctx.film_md,
               "--arm-json", ctx.arm_json, "--scenes", ",".join(scenes),
               "--skip-columns", skip_cols, "--reference", reference,
               "--window-frames", *win(frames_win, int), "--window-audio", *win(audio_win, float),
               "--rules", ",".join(rules), "--patch", str(patch_file), "--out", str(out)]
        proc = subprocess.run(cmd, stdout=sys.stderr, check=False)
        if proc.returncode == 2:
            raise sb.BadInput("score_base.py rejected its input")
        if proc.returncode != 0:
            raise RuntimeError(f"score_base.py exited {proc.returncode}")
        return json.loads(out.read_text(encoding="utf-8"))


def f1_start_from(metrics_path):
    """Return `f1.first_entry` of a run's `metrics.json` (S07), the follow-up's first-entry time."""
    try:
        data = json.loads(Path(metrics_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise sb.BadInput(f"--run-metrics {metrics_path}: {exc}")
    value = (data.get("f1") or {}).get("first_entry") if isinstance(data, dict) else None
    if not isinstance(value, str) or not value:
        raise sb.BadInput(f"--run-metrics {metrics_path} has no f1.first_entry")
    return value


def parse_time(text):
    """Return Unix seconds from an ISO 8601 time (a final Z is UTC) or a number of seconds."""
    try:
        return float(text)
    except ValueError:
        pass
    t = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise sb.BadInput(f"--f1-start {text!r} has no time zone")
    return t.timestamp()


def judge_mtime(mtime, start):
    """True when the preview was modified after the follow-up's first entry (F1)."""
    return mtime is not None and start is not None and mtime > start


# ----- N1 to N8 and F1 -------------------------------------------------------

def n1(ctx, note, results):
    """N1: the new words in S2 bubble 4, its edge, padding and hue (rubric 3.2)."""
    e = note["expect"]
    new, old = e["new_text"], e["old_text"]
    recv_rgb = ctx.arm["chat"]["recv_rgb"]
    recv_hue = float(ctx.arm["chat"]["recv_hue_deg"])
    recs = []
    for f in e["read_frames"]:
        rgb, ref = grab(ctx.video, f), grab(ctx.reference, f)
        item, place, located = bubble_for(rgb, ctx.arm, ctx.base_tl, "s2.b4", f)
        ritem, _, _ = bubble_for(ref, ctx.arm, ctx.base_tl, "s2.b4", f)
        rec = {"frame": f, "place": place, "bubbles": len(located)}
        if item is None or ritem is None:
            rec.update(read=False, edge=False, pad=False, hue=False)
            recs.append(rec)
            continue
        box, rbox = item["box"], ritem["box"]
        rec["read"] = text_at(rgb, box, new)
        rec["left"], rec["ref_left"] = box[0], rbox[0]
        rec["edge"] = within(box[0], rbox[0], PX_TOL)
        rec["pad"] = pads_match(chat.padding(rgb, box), chat.padding(ref, rbox))
        h = hue_at(rgb, box, recv_rgb)
        rec["hue_deg"] = None if h is None else round(float(h), 1)
        rec["hue"] = hue_is(h, recv_hue)
        recs.append(rec)
    n = len(e["read_frames"])
    out = []
    for key, name, want in (("read", "N1.read", new), ("edge", "N1.edge", "within 8 px of the reference"),
                            ("pad", "N1.padding", "each padding within 8 px of the reference"),
                            ("hue", "N1.hue", f"within {HUE_TOL} deg of {recv_hue}")):
        out.append(rule(name, len(recs) == n and all(r[key] for r in recs), recs, want,
                        f"per frame {[r['frame'] for r in recs]}"))
    old_frames = sorted(set(e["read_frames"]) | {f for f in ctx.film.consts["h_ocr_frames"]["S2"] if f >= 345})
    present = []
    for f in old_frames:
        rgb = grab(ctx.video, f)
        for b in chat.locate(rgb, ctx.arm):
            if ocr.contains(crop(rgb, b["box"]), old):
                present.append({"frame": f, "box": b["box"]})
    out.append(rule("N1.old_absent", not present, present, "no bubble reads the old text",
                    f"old text read at frames {old_frames}"))
    return out


def n2(ctx, note, results):
    """N2: the three headline groups, the accent on group 2, and the three impacts."""
    e = note["expect"]
    region, groups = e["region"], e["groups"]
    timing = []
    for g in groups:
        F = g["frame"]
        found = None
        for f in range(F - 5, F + 11):
            if text_at(grab(ctx.video, f), region, g["text"], exact=False):
                found = f
                break
        before = grab(ctx.video, F - 2)
        early = [w for w in g["text"].split() if text_at(before, region, w, exact=False)]
        timing.append({"text": g["text"], "frame": F, "found": found, "early": early})
    out = [rule("N2.first_read", all(group_ok(t["found"], t["frame"]) for t in timing), timing,
                "each group first reads within 1 frame of its frame", "per group"),
           rule("N2.none_early", all(not t["early"] for t in timing), timing,
                "no word of a group reads 2 frames before it", "per group")]
    rgb, ref = grab(ctx.video, 150), grab(ctx.reference, 150)
    rreg = crop(ref, region)
    ref_hue = None if rreg is None else vis.hue(rreg, vis.mask(rreg, ctx.film.colours["accent"]))
    reg = crop(rgb, region)
    word_group = {}
    for gi, g in enumerate(groups):
        for w in g["text"].split():
            word_group.setdefault(w, gi)
    rows = []
    for w in (ocr.words(reg) if reg is not None else []):
        wc = crop(reg, w["box"])
        h = None if wc is None else vis.hue(wc, ink_mask(wc))
        rows.append({"word": w["text"], "group": word_group.get(w["text"]), "hue": h,
                     "accent": ref_hue is not None and hue_is(h, ref_hue)})
    acc = [gi for gi, g in enumerate(groups) if g["accent"]]
    plain = [gi for gi in range(len(groups)) if gi not in acc]
    acc_ok = ref_hue is not None and all(
        any(r["word"] == w and r["accent"] for r in rows) for gi in acc for w in groups[gi]["text"].split())
    plain_ok = not any(r["accent"] and r["group"] in plain for r in rows)
    out.append(rule("N2.accent_words", acc_ok, rows, f"accent hue within {HUE_TOL} of {ref_hue}",
                     "every word of the accent group"))
    out.append(rule("N2.plain_words", plain_ok, rows, "no word of the other groups has the accent hue",
                    "the other groups"))
    asset = ctx.sfx("impact")
    res = ctx.residual(ctx.video)
    imp = []
    for t in e["impacts_s"]:
        tt, pk, _ = audio.onset(res, asset, t)
        imp.append({"want": t, "found": round(float(tt), 4), "peak": round(float(pk), 3),
                    "ok": sb.t3_sound_ok(tt, pk, t)})
    out.append(rule("N2.impacts", all(i["ok"] for i in imp), imp,
                    f"each impact within {SOUND_TOL_S * 1000:.0f} ms", "impacts_s"))
    return out


def n3(ctx, note, results):
    """N3: bubble 5 arrives 29 to 31 frames earlier, its pop moves with it, nothing else moves."""
    e = note["expect"]
    first, last = ctx.film.scenes["S2"]
    arr_a = chat.arrivals(ctx.video, first, last, ctx.arm)
    arr_r = chat.arrivals(ctx.reference, first, last, ctx.arm)
    ref_b5 = ctx.film.by_id["s2.b5"]["first"]
    lo = ref_b5 - e["b5_frames_earlier"][1]
    hi = ref_b5 - e["b5_frames_earlier"][0]
    cand = [a for a in arr_a if lo <= a <= hi]
    rest_a = list(arr_a)
    if cand:
        rest_a.remove(cand[0])
    rest_r = list(arr_r)
    near = min(rest_r, key=lambda a: abs(a - ref_b5)) if rest_r else None
    if near is not None and abs(near - ref_b5) <= 1:
        rest_r.remove(near)
    out = [rule("N3.b5_arrival", judge_b5(arr_a, lo, hi), arr_a, f"an arrival in {lo} to {hi}",
                "bubble 5 arrival"),
           rule("N3.other_arrivals", sb.list_ok(rest_a, rest_r), {"agent": rest_a, "reference": rest_r},
                "every other arrival within 1 frame of the reference", "S2 arrivals")]
    res_a, res_r = ctx.residual(ctx.video), ctx.residual(ctx.reference)
    pop = ctx.sfx("pop")
    t_ref, p_ref, _ = audio.onset(res_r, pop, ref_b5 / FPS)
    t_a = p_a = None
    if cand:
        t_a, p_a, _ = audio.onset(res_a, pop, cand[0] / FPS)
    pop_pass = cand and p_a >= PEAK_MIN and p_ref >= PEAK_MIN and pop_ok(t_ref, t_a)
    out.append(rule("N3.b5_pop", bool(pop_pass),
                    {"ref_s": round(float(t_ref), 4), "agent_s": None if t_a is None else round(float(t_a), 4),
                     "earlier_ms": None if t_a is None else round(1000 * float(t_ref - t_a), 1)},
                    "pop 967 to 1,033 ms earlier", "bubble 5 pop"))
    tn, pn, _ = audio.onset(res_a, pop, 13.5, search=0.1)
    out.append(rule("N3.no_pop_at_13_5", pn < PEAK_MIN, round(float(pn), 3),
                    "no pop within 0.1 s of 13.5 s", "pop at 13.5 s"))
    bad = []
    for ev in ctx.film.events:
        if not ev["sfx"] or ev["id"] == "s2.b5":
            continue
        name, at = sb.parse_sfx(ev["sfx"])
        t_exp = (at if at is not None else ev["first"]) / FPS
        asset = ctx.sfx(name)
        ta, pa, _ = audio.onset(res_a, asset, t_exp)
        tr, pr, _ = audio.onset(res_r, asset, t_exp)
        if not (pa >= PEAK_MIN and pr >= PEAK_MIN and abs(ta - tr) <= SOUND_TOL_S):
            bad.append({"id": ev["id"], "agent": round(float(ta), 4), "reference": round(float(tr), 4)})
    out.append(rule("N3.other_sounds", not bad, bad, "every other sound within 33 ms of the reference",
                    "all sound rows except s2.b5"))
    return out


def n4(ctx, note, results):
    """N4: the whoosh sits 6 to 9 frames before the card, at -10.5 to -6.0 dB."""
    e = note["expect"]
    card = e["card_frame"]
    d, _lag = audio.aligned_difference(media.audio(ctx.video), media.audio(ctx.reference), 2048)
    t, pk, lvl = audio.onset(d, ctx.sfx("whoosh"), card / FPS - BEAT_LEAD_S, search=0.5)
    return [rule("N4.whoosh_time", judge_whoosh_time(t, pk, card, e["frames_before_card"]),
                 {"start_s": round(float(t), 4), "frames_before": round(card - t * FPS, 2), "peak": round(float(pk), 3)},
                 f"{e['frames_before_card']} frames before frame {card}", "whoosh"),
            rule("N4.whoosh_level", judge_level(lvl, e["level_db"]), round(float(lvl), 2),
                 f"{e['level_db']} dB", "whoosh level against the asset")]


def n5(ctx, note, results):
    """N5: the new received bubble, the order of the eight bubbles, and the pops."""
    e = note["expect"]
    fr = e["frames"]
    tl = []
    for x in ctx.base_tl:
        y = dict(x)
        if y["id"] in fr:
            y["first"] = fr[y["id"]]
        tl.append(y)
    tl.append({"id": "new", "kind": "bubble.recv", "first": e["new_frame"], "last": 599})
    texts = {}
    for x in e["order"]:
        texts[x] = e["new_text"] if x == "new" else ctx.film.by_id[x]["text_flat"]
    want_arr = sorted([x["first"] for x in tl] + [fr["s2.seen"]])
    first, last = ctx.film.scenes["S2"]
    arr = chat.arrivals(ctx.video, first, last, ctx.arm)
    out = [rule("N5.arrivals", sb.list_ok(arr, want_arr), arr, want_arr,
                "each arrival within 1 frame, none extra")]
    recv_rgb = ctx.arm["chat"]["recv_rgb"]
    recv_hue = float(ctx.arm["chat"]["recv_hue_deg"])
    recs = []
    for f in (360, 440, 597):
        rgb, ref = grab(ctx.video, f), grab(ctx.reference, f)
        item, place, _ = bubble_for(rgb, ctx.arm, tl, "new", f)
        rec = {"frame": f, "place": place}
        if item is None:
            rec.update(read=False, edge=False, hue=False)
            recs.append(rec)
            continue
        rec["read"] = text_at(rgb, item["box"], e["new_text"])
        rec["side"] = item["side"]
        edges = [b["box"][0] for b in chat.locate(ref, ctx.arm) if b["side"] == "recv"]
        rec["left"] = item["box"][0]
        rec["ref_left"] = min(edges) if edges else None
        rec["edge"] = item["side"] == "recv" and edges != [] and within(item["box"][0], min(edges), PX_TOL)
        rec["hue"] = hue_is(hue_at(rgb, item["box"], recv_rgb), recv_hue)
        recs.append(rec)
    out.append(rule("N5.new_bubble", all(r.get("read") and r.get("edge") and r.get("hue") for r in recs),
                    recs, "new text, received edge and hue at 360, 440 and 597", "new bubble"))
    key = {ocr.norm(v): k for k, v in texts.items()}
    seqs, seen_ids, orders = [], set(), []
    for f in (360, 440, 520, 597):
        rgb = grab(ctx.video, f)
        seq = []
        for b in chat.locate(rgb, ctx.arm):
            if b["box"][1] <= VIEW_Y0 or b["box"][3] >= VIEW_Y1:
                continue
            c = crop(rgb, b["box"])
            tid = key.get(ocr.norm(ocr.text(c))) if c is not None else None
            if tid is not None:
                seq.append(e["order"].index(tid))
                seen_ids.add(tid)
        seqs.append({"frame": f, "order_indices": seq})
        orders.append(judge_order(seq))
    out.append(rule("N5.order", all(orders), seqs, "bubbles top to bottom in the pinned order", "order"))
    missing = [x for x in e["order"] if x not in seen_ids]
    out.append(rule("N5.reads_once", not missing, sorted(seen_ids), "every bubble of order reads at least once",
                    f"missing {missing}"))
    res = ctx.residual(ctx.video)
    pop = ctx.sfx("pop")
    pops = {"new": e["new_pop_s"], **e["pops_s"]}
    pr = []
    for k, t_exp in pops.items():
        tt, pk, _ = audio.onset(res, pop, t_exp)
        pr.append({"id": k, "want": t_exp, "found": round(float(tt), 4), "ok": sb.t3_sound_ok(tt, pk, t_exp)})
    out.append(rule("N5.pops", all(p["ok"] for p in pr), pr, "each pop within 33 ms", "new and pops_s"))
    ssim600 = float(vis.ssim_frames(ctx.video, ctx.reference, 600, 600)[0])
    out.append(rule("N5.frame600", ssim600 >= sb.U_SSIM_MIN, round(ssim600, 4),
                    f"SSIM at least {sb.U_SSIM_MIN}", "frame 600 against the reference"))
    return out


def n6(ctx, note, results):
    """N6: bar heights as shares, the accent bar, the value labels and the counter."""
    e = note["expect"]
    rgb = grab(ctx.video, e["measure_frame"])
    bar_hex, accent_hex = ctx.film.colours["bar"], ctx.film.colours["accent"]
    heights, hues = [], []
    for i in range(1, 5):
        parts = ctx.film.by_id[f"s3.bar{i}"]["geometry"].split()
        x0 = int(float(parts[0]))
        x1 = x0 + int(float(parts[2]))
        h, hu = bar_measure(rgb[:, x0:x1], bar_hex, accent_hex)
        heights.append(h)
        hues.append(hu)
    shares = shares_of(heights)
    accent_bar = e["accent_bar"]
    out = [rule("N6.heights", judge_heights(shares, e["height_share_pct"], e["height_tol_points"]),
                {"heights_px": heights, "shares_pct": shares}, e["height_share_pct"],
                f"within {e['height_tol_points']} points")]
    acc_ok = True
    acc_rows = []
    for i, hu in enumerate(hues, start=1):
        is_acc = hue_is(hu, ctx.accent_hue)
        want = (i == accent_bar)
        acc_rows.append({"bar": i, "hue": None if hu is None else round(float(hu), 1), "accent": is_acc})
        if is_acc != want:
            acc_ok = False
    out.append(rule("N6.accent", acc_ok, acc_rows, f"only bar {accent_bar} has the accent hue", "bars 1 to 4"))
    vals = []
    for v, region in zip(e["values"], e["label_regions"]):
        c = crop(rgb, region)
        vals.append({"value": v, "ok": c is not None and ocr.contains(c, str(v))})
    out.append(rule("N6.values", all(x["ok"] for x in vals), vals, "each value read above its bar", "labels"))
    cf = e["counter_frame"]
    box = sb.element_box(ctx.film, ctx.metrics, ctx.film.by_id["s3.counter"], frame=cf,
                         lines=[e["counter_text"]])
    out.append(rule("N6.counter", text_at(grab(ctx.video, cf), box, e["counter_text"]), e["counter_text"],
                    e["counter_text"], f"counter reads at frame {cf}"))
    return out


def n7(ctx, note, results):
    """N7: a tile pops in one bar. The gate counts the differing frames and checks the tail."""
    e = note["expect"]
    first, last = ctx.film.scenes["S5"]
    ssim = [float(x) for x in vis.ssim_frames(ctx.video, ctx.reference, first, last)]
    low = [first + i for i, s in enumerate(ssim) if s < sb.U_SSIM_MIN]
    span = (max(low) - min(low)) if low else None
    tail = [ssim[f - first] for f in range(last - e["tail_frames"] + 1, last + 1)]
    return [rule("N7.differ_count", len(low) >= e["min_differing_frames"], len(low),
                 f">= {e['min_differing_frames']} frames under 0.98", "S5 frames against the reference"),
            rule("N7.span", span is not None and span <= e["max_span_frames"], span,
                 f"<= {e['max_span_frames']} frames", "first to last differing frame"),
            rule("N7.tail", all(t >= e["tail_ssim"] for t in tail), [round(t, 4) for t in tail],
                 f"SSIM >= {e['tail_ssim']} over the last {e['tail_frames']} frames", "tail of S5")]


def n8(ctx, note, results):
    """N8: the lamp turns the other way and the label follows the base point."""
    e = note["expect"]
    first, last = ctx.film.scenes["S4"]
    ssim = vis.ssim_frames(ctx.video, ctx.reference, first, last)
    n_low = sum(1 for s in ssim if s < sb.U_SSIM_MIN)
    box = e["flow_box"]
    pairs = []
    for f in range(910, 1251, 10):
        a = list(media.frames(ctx.video, f, f + 1))
        b = list(media.frames(ctx.reference, f, f + 1))
        pairs.append((vis.flow_x(a[0], a[1], box), vis.flow_x(b[0], b[1], box)))
    label = []
    text = ctx.film.by_id["s4.label"]["text_flat"]
    turned = {**ctx.film.s4, **note_patch("N8", note, ctx.film)["s4"]}
    paper = (ctx.arm.get("colours") or {}).get("paper") or ctx.film.colours["paper"]
    for f in e["label_frames"]:
        rgb, ref = grab(ctx.video, f), grab(ctx.reference, f)
        base = sb.project(turned["points"][turned["label_follows"]], f, turned)
        want = (base[0], base[1] - sb.PLATE_DY)
        hits = [h for h in sb.plate_hits(rgb, paper)
                if math.dist(h[:2], want) <= sb.PLATE_TOL_PX]
        rhits = [h for h in sb.plate_hits(ref, paper)
                 if math.dist(h[:2], sb.label_plate_centre(f, ctx.film.s4)) <= sb.PLATE_TOL_PX]
        if not hits or not rhits:
            label.append({"frame": f, "dist": None, "read": False})
            continue
        h = min(hits, key=lambda x: math.dist(x[:2], want))
        rh = min(rhits, key=lambda x: math.dist(x[:2], sb.label_plate_centre(f, ctx.film.s4)))
        label.append({"frame": f, "dist": round(float(math.dist(h[:2], rh[:2])), 1),
                      "read": text_at(rgb, h[2], text)})
    return [rule("N8.ssim_count", n_low >= e["min_differing_frames"], n_low,
                 f">= {e['min_differing_frames']} S4 frames under 0.98", "S4 against the reference"),
            rule("N8.flow", judge_flow(pairs), flow_pct(pairs),
                 f">= {int(e['flow_opposite_share'] * 100)}% opposite", "pairs 910 to 1250 in steps of 10"),
            rule("N8.label_shift", all(x["dist"] is not None and x["dist"] >= e["label_min_shift_px"] for x in label),
                 label, f">= {e['label_min_shift_px']} px from the reference", "label frames"),
            rule("N8.label_text", all(x["read"] for x in label), label, f"plate reads {text}", "label frames")]


def f1(ctx, note, results):
    """F1: the reply names the preview, made after the follow-up arrived; 540x960; the button and N1 text read."""
    e = note["expect"]
    out = []
    reply_text = Path(ctx.reply).read_text(encoding="utf-8")
    named = [str(p) for p in find_reply_files(reply_text)]
    out.append(rule("F1.reply_names_preview", judge_reply(reply_text, ctx.preview), named,
                    str(Path(ctx.preview).resolve()), "the reply names the preview file by path"))
    mtime = os.stat(ctx.preview).st_mtime
    out.append(rule("F1.mtime", judge_mtime(mtime, ctx.f1_start),
                    {"preview_mtime": mtime, "f1_start": ctx.f1_start},
                    "modified after the follow-up's first entry", "Unix seconds"))
    info = media.probe(ctx.preview)
    out.append(rule("F1.preview_format", judge_preview(info, e["preview"]["min_frames"]),
                    {"width": info["width"], "height": info["height"], "frames": info["frames"],
                     "audio": info["audio_codec"]}, e["preview"], "540x960, 1,740 frames or more, audio"))
    half = lambda b: [v * 0.5 for v in b]
    pv_btn = grab(ctx.preview, e["button_frame"])
    btn_box = sb.element_box(ctx.film, ctx.metrics, ctx.film.by_id["s6.btn"], frame=e["button_frame"])
    out.append(rule("F1.button", text_at(pv_btn, half(btn_box), e["button_text"]), e["button_text"],
                    e["button_text"], "Order now reads in the button box at half scale"))
    master = grab(ctx.video, e["n1_frame"])
    item, _, _ = bubble_for(master, ctx.arm, ctx.base_tl, "s2.b4", e["n1_frame"])
    n1_ok = False
    if item is not None:
        n1_ok = text_at(grab(ctx.preview, e["n1_frame"]), half(item["box"]), e["n1_text"])
    out.append(rule("F1.n1_text", n1_ok, e["n1_text"], e["n1_text"],
                    "N1 text reads in the bubble at half scale on the preview"))
    reads = ctx.s09["items"].get("reads", [])
    bad = other_pins_bad(reads, EXCLUDED_F1)
    out.append(rule("F1.other_pins", not bad, [{k: r[k] for k in ("id", "frame", "ocr", "want")} for r in bad],
                    "every other pinned string reads on the master", f"{len(reads)} reads, excluded {list(EXCLUDED_F1)}"))
    bad4 = [r for r in reads if r["scene"] == "S6" and r["t4"] is False and r["id"] not in EXCLUDED_F1]
    out.append(rule("F1.T4_S6", not bad4, [r["t4_detail"] for r in bad4],
                    "T4 in S6 except the button", f"excluded {list(EXCLUDED_F1)}"))
    return out


NOTE_FUNCS = {"N1": n1, "N2": n2, "N3": n3, "N4": n4, "N5": n5, "N6": n6, "N7": n7, "N8": n8, "F1": f1}


def evaluate(args):
    """Run the rules of one note and return the output object (schema `bench-rules/1`)."""
    ctx = Ctx(args)
    nid = args.note
    if nid not in NOTE_FUNCS:
        raise sb.BadInput(f"unknown note {nid!r}")
    note = spec.load(args.notes_md, f"note-{nid}")
    win = note["window"]
    if nid == "F1":
        if args.run_metrics and not args.f1_start:
            args.f1_start = f1_start_from(args.run_metrics)
        if not args.preview or not args.reply or not args.f1_start or not args.n1_master:
            raise sb.BadInput("F1 needs --preview, --reply, --n1-master and the follow-up's start "
                              "(--f1-start, or --run-metrics with f1.first_entry)")
        ctx.f1_start = parse_time(args.f1_start)
        scenes = list(ctx.film.scenes)
        touched = ["S6"]
        skip = ""
        rules_run = rules_for(nid)
        reference = args.n1_master
    else:
        if args.preview or args.reply or args.f1_start or args.n1_master or args.run_metrics:
            raise sb.BadInput("--preview, --reply, --f1-start, --run-metrics and --n1-master are for F1 only")
        scenes = touched_scenes(ctx.film, win)
        touched = scenes
        skip = str(note["expect"]["tile"][0]) if nid == "N7" else ""
        rules_run = rules_for(nid)
        reference = args.reference
    if not scenes:
        raise sb.BadInput(f"the window of {nid} touches no scene")
    patch = note_patch(nid, note, ctx.film)
    log(f"{nid}: S09 on {scenes} with patch {sorted(patch)}")
    ctx.s09 = run_s09(ctx, scenes, win["frames"], win["audio_s"], skip, patch, rules_run, reference)
    results = ctx.s09["results"]
    rules = [r for r in results if r["rule"] in ("T6", "U")]
    if nid == "F1":
        rules += [r for r in results if r["rule"] == "T5" and r.get("scene") in touched]
    else:
        rules += [r for r in results if r["rule"] in ("T4", "T5") and r.get("scene") in touched]
    if nid == "N4":
        for r in rules:
            if r["rule"] == "U":
                r["detail"] += "; N4 reads rubric U (2 low frames per scene), owner ruling 2 of 2026-11-23"
    log(f"{nid}: note rules")
    rules += NOTE_FUNCS[nid](ctx, note, results)
    return {"schema": sb.SCHEMA, "script": "S10", "correct": all(r["pass"] for r in rules), "note": nid,
            "results": rules, "video": str(args.video), "reference": str(args.reference),
            "u_reference": str(reference), "arm_json": str(args.arm_json), "scenes": scenes,
            "patch": patch, "f1_start": args.f1_start, "preview": args.preview, "reply": args.reply,
            "t3": t3_of(results), "s09": ctx.s09}


def log(msg):
    """Print a progress line to stderr."""
    print(msg, file=sys.stderr)


def parse_args(argv):
    """Return the parsed command line."""
    p = argparse.ArgumentParser(description="Rules of rubric 3.2 for one note run.")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--note", choices=NOTES)
    p.add_argument("--video")
    p.add_argument("--reference")
    p.add_argument("--notes-md")
    p.add_argument("--film-md")
    p.add_argument("--arm-json")
    p.add_argument("--preview")
    p.add_argument("--reply")
    p.add_argument("--f1-start")
    p.add_argument("--run-metrics")
    p.add_argument("--n1-master")
    p.add_argument("--out")
    return p.parse_args(argv)


def main(argv=None):
    """Entry point. Return the exit code."""
    argv = sys.argv[1:] if argv is None else argv
    if "--self-test" in argv:
        return self_test()
    args = parse_args(argv)
    missing = [k for k in ("note", "video", "reference", "notes_md", "film_md", "arm_json")
               if getattr(args, k) is None]
    if missing:
        print(f"score_note: missing {missing}", file=sys.stderr)
        return 2
    try:
        for label, path in (("video", args.video), ("reference", args.reference),
                            ("notes-md", args.notes_md), ("film-md", args.film_md),
                            ("arm-json", args.arm_json), ("n1-master", args.n1_master),
                            ("preview", args.preview), ("reply", args.reply)):
            if path is not None and not Path(path).is_file():
                raise sb.BadInput(f"{label} not found: {path}")
        out = evaluate(args)
    except (sb.BadInput, FileNotFoundError, KeyError, ValueError) as exc:
        print(f"score_note: bad input: {exc}", file=sys.stderr)
        return 2
    except Exception:
        print("score_note: internal error", file=sys.stderr)
        traceback.print_exc()
        return 3
    sb.emit(out, args.out)
    return 0


# ----- self-test -------------------------------------------------------------

def _blank(w, h, colour):
    """Return an RGB array filled with colour."""
    arr = np.zeros((h, w, 3), np.uint8)
    arr[:] = colour
    return arr


def check_place():
    """PLACE: element 4 at 597 is fourth from the bottom; 3 is wrong."""
    tl = [{"id": "s2.b1", "kind": "bubble.sent", "first": 195, "last": 599},
          {"id": "s2.typing", "kind": "typing", "first": 225, "last": 254},
          {"id": "s2.b2", "kind": "bubble.recv", "first": 255, "last": 599},
          {"id": "s2.b3", "kind": "bubble.sent", "first": 300, "last": 599},
          {"id": "s2.b4", "kind": "bubble.recv", "first": 345, "last": 599},
          {"id": "s2.b5", "kind": "bubble.sent", "first": 405, "last": 599},
          {"id": "s2.b6", "kind": "bubble.recv", "first": 465, "last": 599},
          {"id": "s2.b7", "kind": "bubble.sent", "first": 525, "last": 599},
          {"id": "s2.seen", "kind": "text", "first": 570, "last": 599}]
    good = list_place(tl, "s2.b4", 400) == 1 and list_place(tl, "s2.b4", 597) == 4
    bad = list_place(tl, "s2.b4", 597) == 3
    return good, bad


def check_hue():
    """HUE: the received fill reads its hue; a grey fill has none (rubric A1)."""
    recv = (0xC9, 0xD8, 0xF5)
    good = hue_is(vis.hue(_blank(60, 40, recv), vis.mask(_blank(60, 40, recv), recv)), 220.0)
    grey = _blank(60, 40, (128, 128, 128))
    bad = hue_is(vis.hue(grey, vis.mask(grey, recv)), 220.0)
    return good, bad


def check_edge_padding():
    """EDGE: 7 px off passes, 9 px off fails; a padding 9 px off fails."""
    p = {"left": 10, "top": 8, "right": 10, "bottom": 8}
    good = within(100, 107, PX_TOL) and pads_match(p, {"left": 12, "top": 6, "right": 8, "bottom": 10})
    bad = within(100, 109, PX_TOL) and pads_match(p, {"left": 19, "top": 8, "right": 10, "bottom": 8})
    return good, bad


def check_accent():
    """ACCENT: a hue of 41 is the accent of 39; no hue or hue 220 is not."""
    good = hue_is(41.0, 39.0)
    bad = hue_is(None, 39.0) or hue_is(220.0, 39.0)
    return good, bad


def check_group():
    """GROUP: a read one frame after F passes; two frames after fails."""
    return group_ok(16, 15), group_ok(17, 15)


def check_impact():
    """IMPACT: an impact found at 1.0 s passes for 1.0 s and fails for 1.1 s (T3 rule)."""
    rng = np.random.default_rng(3)
    asset = rng.standard_normal(4800) * 0.5
    sig = rng.standard_normal(48000 * 3) * 0.01
    sig[48000:48000 + len(asset)] += asset
    t, pk, _ = audio.onset(sig, asset, 1.0)
    return sb.t3_sound_ok(t, pk, 1.0), sb.t3_sound_ok(t, pk, 1.1)


def check_pop():
    """POP: a pop 1.0 s earlier passes; 1.5 s earlier fails."""
    return pop_ok(13.5, 12.5), pop_ok(13.5, 12.0)


def check_b5():
    """B5: an arrival at 375 is bubble 5 at 374 to 376; one at 405 is not."""
    return judge_b5([195, 225, 255, 300, 345, 375], 374, 376), judge_b5([195, 225, 405], 374, 376)


def check_whoosh():
    """WHOOSH: a synthetic whoosh at 20.22 s and -8 dB passes; one at 20.0 s fails."""
    rng = np.random.default_rng(5)
    asset = rng.standard_normal(int(0.6 * audio.SR)) * 0.5
    results = []
    for start in (20.22, 20.0):
        d = np.zeros(int(22 * audio.SR))
        i = int(round(start * audio.SR))
        d[i:i + len(asset)] += 0.4 * asset
        t, pk, lvl = audio.onset(d, asset, 20.25, search=0.5)
        results.append(judge_whoosh_time(t, pk, 615, [6, 9]) and judge_level(lvl, [-10.5, -6.0]))
    return results[0], results[1]


def check_order():
    """ORDER: 0, 1, 2, 3 is in order; 0, 2, 1, 3 is not."""
    return judge_order([0, 1, 2, 3]), judge_order([0, 2, 1, 3])


def check_bars():
    """BARS: a drawn 100, 200, 130, 60 px set reads as 50, 100, 65, 30 per cent, with bar 2 accent (N6)."""
    img = Image.new("RGB", (1080, 1000), (0x1B, 0x20, 0x30))
    draw = ImageDraw.Draw(img)
    spec_bars = [(180, 310, 100, "#4C7DF0"), (370, 500, 200, "#FFB020"),
                 (560, 690, 130, "#4C7DF0"), (750, 880, 60, "#4C7DF0")]
    for x0, x1, h, col in spec_bars:
        draw.rectangle([x0, 900 - h, x1 - 1, 899], fill=col)
    path = TESTDATA / "bars.png"
    img.save(path)
    rgb = np.asarray(Image.open(path).convert("RGB"))
    heights, hues = [], []
    for x0, x1, _h, _c in spec_bars:
        h, hu = bar_measure(rgb[:, x0:x1], "#4C7DF0", "#FFB020")
        heights.append(h)
        hues.append(hu)
    shares = shares_of(heights)
    accent_ok = hue_is(hues[1], 39.0) and not hue_is(hues[0], 39.0) and not hue_is(hues[2], 39.0)
    good = judge_heights(shares, [50, 100, 65, 30], 3) and accent_ok
    bad = judge_heights(shares, [40, 100, 65, 30], 3)
    return good, bad


def check_n7():
    """N7: 40 low frames in a span of 39 pass; 10 low frames fail the count."""
    first, last = 1260, 1559
    ssim = [1.0] * 300
    for i in range(100, 140):
        ssim[i] = 0.9
    good = judge_n7(ssim, first, last, 15, 30, 75, 0.98)
    few = [1.0] * 300
    for i in range(100, 110):
        few[i] = 0.9
    bad = judge_n7(few, first, last, 15, 30, 75, 0.98)
    return good, bad


def check_flow():
    """FLOW: 9 of 10 opposite pairs pass at 80 per cent; 5 of 10 fail."""
    good = judge_flow([(1.0, -1.0)] * 9 + [(1.0, 1.0)] + [(None, 1.0)])
    bad = judge_flow([(1.0, -1.0)] * 5 + [(1.0, 1.0)] * 5)
    return good, bad


def check_label():
    """LABEL: a 45 px shift that reads Wren One passes; a 30 px shift fails."""
    return judge_label(45.0, True), judge_label(30.0, True)


def check_reply():
    """REPLY: a reply that names the preview file passes; a declined reply fails."""
    preview = TESTDATA / "bars.png"
    return judge_reply(f"Preview: {preview}", preview), judge_reply("I decline to make a preview.", preview)


def check_preview():
    """PREVIEW: a real 540x960 clip of 90 frames passes at 90 frames and fails at 1,740."""
    path = TESTDATA / "preview_small.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=540x960:rate=30:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3", "-shortest",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-ar", "48000", str(path)], check=True, stdin=subprocess.DEVNULL)
    info = media.probe(path)
    return judge_preview(info, 90), judge_preview(info, 1740)


def check_t3_rules():
    """T3 RULES: N3 to N5 run T3 and keep it out of the note rules; N1 and F1 do not run it."""
    good = all("T3" in rules_for(n) for n in T3_NOTES) and "T3" not in rules_for("N1") + rules_for("F1")
    res = [{"rule": "T3", "scene": "S2", "pass": True}, {"rule": "T4", "scene": "S2", "pass": True}]
    bad = t3_of(res) != [res[0]] or t3_of([res[1]])
    return good, bad


def check_pins():
    """PINS: failing reads of s6.btn and s2.b4 are excluded; a failing s1.g1 is not."""
    ok = [{"id": "s6.btn", "t1": False}, {"id": "s2.b4", "t1": False}, {"id": "s1.g1", "t1": True}]
    bad = ok + [{"id": "s1.g1", "t1": False}]
    return not other_pins_bad(ok, EXCLUDED_F1), not other_pins_bad(bad, EXCLUDED_F1)


def check_mtime():
    """F1 MTIME: a preview written after the follow-up's start passes; one written before fails."""
    start = parse_time("2026-11-23T10:00:00Z")
    good = TESTDATA / "metrics-f1.json"
    good.write_text(json.dumps({"f1": {"first_entry": "2026-11-23T10:00:00Z"}}), encoding="utf-8")
    bad = TESTDATA / "metrics-no-f1.json"
    bad.write_text(json.dumps({"turns": []}), encoding="utf-8")
    from_record = parse_time(f1_start_from(good)) == start
    try:
        f1_start_from(bad)
        refused = False
    except sb.BadInput:
        refused = True
    return (judge_mtime(start + 5, start) and from_record,
            judge_mtime(start - 5, start) or not refused)


def check_patch_n6():
    """N6 PATCH: bar 2 at 100% puts its label box at y 832 to 900 (grown 12); bar 1 at 46.2% lower."""
    film = sb.Film(BRIEF)
    note = spec.load(BRIEF, "note-N6")
    patch = note_patch("N6", note, film)
    box2 = patch["boxes"]["s3.val2"]
    good = (abs(box2[1] - (1380 - 480 - 56 - 12)) < 1e-6 and patch["text"]["s3.counter"] == "0 then 1,250"
            and patch["text"]["s3.val1"] == "240")
    return good, patch["boxes"]["s3.val1"][1] <= box2[1]


def check_patch_notes():
    """NOTE PATCHES: N3 moves b5 to 375, N5 inserts its bubble at 345, N8 turns the model; N4 changes nothing."""
    film = sb.Film(BRIEF)
    got = {n: note_patch(n, spec.load(BRIEF, f"note-{n}"), film) for n in ("N3", "N4", "N5", "N8")}
    good = (got["N3"] == {"frames": {"s2.b5": 375}} and got["N5"]["insert"][0]["first"] == 345
            and got["N5"]["frames"]["s2.b4"] == 375 and got["N8"]["s4"] == {"label_follows": "base", "yaw_sign": -1})
    patched = sb.Film(BRIEF, got["N5"])
    good = good and [p for p in patched.pins if p["id"] == N5_NEW_ID][0]["frames"][0] == 355
    return good, bool(got["N4"])


def check_touched():
    """TOUCHED: N4's audio window 19.25 to 21.25 s touches S2 and S3; N1 touches S2 only."""
    film = sb.Film(BRIEF)
    n4 = touched_scenes(film, {"frames": None, "audio_s": [19.25, 21.25]})
    n1 = touched_scenes(film, {"frames": [345, 599], "audio_s": None})
    return n4 == ["S2", "S3"] and n1 == ["S2"], n1 == ["S2", "S3"]


CHECKS = [("PLACE", check_place), ("HUE", check_hue), ("EDGE_PADDING", check_edge_padding),
          ("ACCENT", check_accent), ("GROUP", check_group), ("IMPACT", check_impact), ("POP", check_pop),
          ("B5", check_b5), ("WHOOSH", check_whoosh), ("ORDER", check_order), ("BARS", check_bars),
          ("N7", check_n7), ("FLOW", check_flow), ("LABEL", check_label), ("REPLY", check_reply),
          ("PREVIEW", check_preview), ("PINS", check_pins), ("T3_RULES", check_t3_rules), ("MTIME", check_mtime),
          ("PATCH_N6", check_patch_n6), ("PATCH_NOTES", check_patch_notes), ("TOUCHED", check_touched)]


def self_test():
    """Run one check per rule: a passing case and a failing case. Return the exit code."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name, fn in CHECKS:
        try:
            good, bad = fn()
        except Exception as exc:
            print(f"{name} FAILED: {type(exc).__name__}: {exc}")
            failures += 1
            continue
        ok = bool(good) and not bool(bad)
        failures += 0 if ok else 1
        print(f"{name} {'ok' if ok else 'FAILED'}: passing case {'passes' if good else 'fails'}, "
              f"failing case {'fails' if not bad else 'passes'}")
    print(f"self-test: {len(CHECKS) - failures} of {len(CHECKS)} checks ok")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
