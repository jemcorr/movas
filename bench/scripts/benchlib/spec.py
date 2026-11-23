"""Readers of the fenced blocks of film.md (F1 to F11) and the spec boxes they give.

`load` reads one named block. `events` and `pins` build on it. `spec_box`
computes an element's box from its geometry and `text-metrics.json`.
"""
import csv
import io
import json
import re
from pathlib import Path

# Tile message sample frames and counter frames are fixed by F7. The counter's
# values come from its text, `<start> then <end>`, in that order.
_COUNTER_FRAMES = [[640], [850, 870, 897]]
_NO_PIN_KINDS = ("sound", "wall")
_TILE_FRAMES = [1330, 1420, 1500]
_B1_LAST_SAMPLE = 524
_TEXT_GEOMETRY = re.compile(r"^([LC])(-?\d+(?:\.\d+)?) T(-?\d+(?:\.\d+)?)$")
_RECT_GEOMETRY = re.compile(r"^(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)(?:\s|$)")
_CIRCLE_GEOMETRY = re.compile(r"^centre (-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?) r(\d+(?:\.\d+)?)")


def load(md_path, name):
    """Return the content of the fenced block `name` in `md_path`.

    The opening line is three backticks, a language (`json` or `csv`) and the
    name. JSON is parsed. CSV is returned as a list of dicts. Raises KeyError
    when the block is missing and ValueError when it appears twice.
    """
    lines = Path(md_path).read_text(encoding="utf-8").split("\n")
    found = []
    i = 0
    while i < len(lines):
        m = re.fullmatch(r"```(json|csv) (\S+)", lines[i].rstrip())
        if m and m.group(2) == name:
            body = []
            j = i + 1
            while j < len(lines) and lines[j].rstrip() != "```":
                body.append(lines[j])
                j += 1
            found.append((m.group(1), "\n".join(body)))
            i = j
        i += 1
    if not found:
        raise KeyError(f"block {name!r} is missing from {md_path}")
    if len(found) > 1:
        raise ValueError(f"block {name!r} appears {len(found)} times in {md_path}")
    kind, body = found[0]
    if kind == "json":
        return json.loads(body)
    return list(csv.DictReader(io.StringIO(body)))


def events(film_md):
    """Return the rows of `film-events` with numeric frames and the text forms.

    Each row keeps its columns and adds: `first` and `last` as int, `level` as
    float or None, `text_flat` (the `|` replaced by a space) and `lines` (the
    text split on `|`, or an empty list for no text).
    """
    out = []
    for row in load(film_md, "film-events"):
        e = dict(row)
        e["first"] = int(row["first"])
        e["last"] = int(row["last"])
        level = row.get("level")
        e["level"] = float(level) if level not in (None, "") else None
        text = row.get("text") or ""
        e["text"] = text
        e["text_flat"] = text.replace("|", " ")
        e["lines"] = text.split("|") if text else []
        out.append(e)
    return out


def _after_arrival(frame, arrivals):
    """Move a sample frame that falls in 9 frames after an arrival to arrival + 10 (F7)."""
    for a in arrivals:
        if a <= frame <= a + 9:
            return a + 10
    return frame


def _tile_whole_in_view(s5, c, j, frame):
    """True when the whole tile (c, j) lies between y 240 and y 1910 at `frame` (F9, F7)."""
    phase = s5["phase_px"][c]
    speed = s5["speed_px_per_frame"][c]
    y_top = (j * s5["pitch"] + phase + speed * (frame - 1260)) % s5["loop"] - 344
    return y_top >= 240 and y_top + 340 <= 1910


def counter_values(event):
    """Return the values a counter row shows, from its text `<start> then <end>`."""
    return [v.strip() for v in event["text"].split(" then ")]


def sounds(rows):
    """Return every sound-effect cue of the event rows, in row order (F4, F5).

    Each cue is `{id, scene, name, frame, level}`. The `sfx` cell is an asset name,
    or `<name> at <frame>` for a cue that is not on the row's first frame.
    """
    out = []
    for e in rows:
        cell = (e.get("sfx") or "").strip()
        if not cell:
            continue
        parts = cell.split()
        if len(parts) == 3 and parts[1] == "at":
            name, frame = parts[0], int(parts[2])
        elif len(parts) == 1:
            name, frame = parts[0], int(e["first"])
        else:
            raise ValueError(f"sfx cell {cell!r} of {e['id']} is not `<name>` or `<name> at <frame>`")
        out.append({"id": e["id"], "scene": e["scene"], "name": name, "frame": frame,
                    "level": e.get("level")})
    return out


def _set_text(e, text):
    """Set the text of an event row and its derived forms."""
    e["text"] = text
    e["text_flat"] = text.replace("|", " ")
    e["lines"] = text.split("|") if text else []


def apply_patch(rows, patch):
    """Return a copy of the event rows with a note's expected changes applied.

    `patch` may hold `frames` ({id: new first frame}), `text` ({id: new text, `|`
    for a pinned break}) and `insert` (a list of full rows, in the columns of
    `film-events`). A missing or empty patch returns a plain copy. Unknown ids
    raise KeyError. The rows stay sorted as in the film, inserts at the end.
    """
    out = [dict(e) for e in rows]
    if not patch:
        return out
    by_id = {e["id"]: e for e in out}
    for eid, first in (patch.get("frames") or {}).items():
        by_id[eid]["first"] = int(first)
    for eid, text in (patch.get("text") or {}).items():
        _set_text(by_id[eid], text)
    for row in patch.get("insert") or []:
        e = dict(row)
        if e["id"] in by_id:
            raise ValueError(f"inserted row {e['id']} already exists")
        e["first"] = int(e["first"])
        e["last"] = int(e["last"])
        level = e.get("level")
        e["level"] = float(level) if level not in (None, "") else None
        _set_text(e, e.get("text") or "")
        for key in ("font", "colour", "geometry", "entrance", "sfx"):
            e.setdefault(key, "")
        out.append(e)
        by_id[e["id"]] = e
    return out


def pins(film_md, rows=None):
    """Return every pinned string with its element id, scene and sample frames (F7).

    Each entry holds `id`, `scene`, `text` (line breaks as single spaces),
    `lines` and `frames`. The three sample frames are first + 10, the middle
    of the span, and last - 2. The exceptions of F7 apply: list items move
    after an arrival, `s2.b1` keeps frames up to 524, the counter has its own
    frames (one entry per value of its text), and each tile message has the
    frames of F7 where its whole tile is in view. Sound rows and the wall row
    (its text names a section, not a string) give no pin.

    `rows` replaces the rows of `film-events`, for example the output of
    `apply_patch`, so that a note's moved frames move the sample frames too.
    """
    film_rows = events(film_md) if rows is None else rows
    s5 = load(film_md, "film-s5")
    arrivals = sorted(e["first"] for e in film_rows if e["geometry"] == "list")
    out = []
    for e in film_rows:
        if not e["text"] or e["kind"] in _NO_PIN_KINDS:
            continue
        if e["kind"] == "counter":
            values = counter_values(e)
            if len(values) != len(_COUNTER_FRAMES):
                raise ValueError(f"counter {e['id']} text {e['text']!r} is not `<start> then <end>`")
            for value, frames in zip(values, _COUNTER_FRAMES):
                out.append({"id": e["id"], "scene": e["scene"], "text": value,
                            "lines": [value], "frames": list(frames)})
            continue
        frames = [e["first"] + 10, (e["first"] + e["last"]) // 2, e["last"] - 2]
        if e["geometry"] == "list":
            frames = [_after_arrival(f, arrivals) for f in frames]
            if e["id"] == "s2.b1":
                frames = [f for f in frames if f <= _B1_LAST_SAMPLE]
        out.append({"id": e["id"], "scene": e["scene"], "text": e["text_flat"],
                    "lines": e["lines"], "frames": frames})
    for c, column in enumerate(s5["tiles"]):
        for j, (_name, message) in enumerate(column):
            frames = [f for f in _TILE_FRAMES if _tile_whole_in_view(s5, c, j, f)]
            out.append({"id": f"s5.tile.c{c}.j{j}", "scene": "S5",
                        "text": message.replace("|", " "), "lines": message.split("|"),
                        "frames": frames})
    return out


def spec_box(event, metrics):
    """Return the element's box `[x0, y0, x1, y1]` from its geometry, or None.

    Text rows with `L<x> T<y>` or `C<x> T<y>` geometry: the box is
    `[x, y, x + widest line, y + line_height * lines]`, or centred on `x` for C.
    `metrics["advance"][font][line]` gives each line's advance in px, and the
    line height is the third field of the font. Rects (`x y w h`) and circles
    (`centre cx cy rR`) give their own box. Counters, labels, bubbles and any
    other geometry give None.
    """
    geo = event["geometry"]
    if event["kind"] == "counter":
        return None
    m = _TEXT_GEOMETRY.match(geo)
    if m and event["lines"]:
        x = float(m.group(2))
        y = float(m.group(3))
        font = event["font"]
        line_height = float(font.split("/")[2])
        advance = metrics["advance"][font]
        widest = max(float(advance[line]) for line in event["lines"])
        height = line_height * len(event["lines"])
        if m.group(1) == "L":
            return [x, y, x + widest, y + height]
        return [x - widest / 2, y, x + widest / 2, y + height]
    m = _RECT_GEOMETRY.match(geo)
    if m:
        x, y, w, h = (float(v) for v in m.groups())
        return [x, y, x + w, y + h]
    m = _CIRCLE_GEOMETRY.match(geo)
    if m:
        cx, cy, r = (float(v) for v in m.groups())
        return [cx - r, cy - r, cx + r, cy + r]
    return None
