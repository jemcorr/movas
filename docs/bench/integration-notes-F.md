# Integration notes F: closed requests of C (2026-11-23)

Closed from "Requests to other owners" in `integration-notes-C.md`.

1. S17 `plants.py`: `summary` now holds `false_flags_by_class` (`{full|note_loop: {class: n}}`, absolute, run 0 of the clean cut, a line with two classes counts under each), `false_flags_by_command` and `false_flags_delta_by_command` (`{set: {cmd: n}}`). Old fields unchanged. Self-test: "false flags per class and command".
2. S10 `score_note.py`: N3, N4 and N5 now run T3 in S09. The T3 results sit in `s09.results` (what `report.py` reads) and in a new top-level `t3` list. T3 stays out of the note's `results` and `correct`. Self-test: `T3_RULES`.
3. S15 `bench_render.py`: a G3 row gets `redraw_frames_s4` when the arm JSON key `render.redraw_count_s4_regex` (first group = integer) matches the render log. Otherwise the key is absent and `redraw_frames_s4_unread` gives the reason (report.py then prints "not measured"). Self-test: "G3 rows carry redraw_frames_s4".
4. `benchlib/selftest.py`: runs each benchlib module's `self_test`, `selftest` or `_self_test` (machine, record, stream today), one named line each; exit code 0 or None passes. Discovery has its own pass and fail case.

## Requested doc text

Brief arm JSON (owner: brief), `render` block: add `"redraw_count_s4_regex": ""` after `redraw_count_regex`, with: "First group is the count of S4 frames the tool redrew in G3. Claim 7 reads it. Empty means claim 7 prints not measured." Each arm's real regex needs the tool's log format, which is known only after the first render.
