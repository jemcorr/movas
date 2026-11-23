# Integration notes E (cross-owner fixes)

- S10 F1: nothing invokes `score_note.py --note F1` in `bench/scripts/*.py` (`calibrate.py` runs N1 to N8 only). It is run by hand. harness.md change: the F1 call is
  `uv run score_note.py --note F1 --video V --reference R --notes-md M --film-md F --arm-json A --preview P --reply T --run-metrics runs/<id>/metrics.json --n1-master runs/<id>/score/master.mp4 [--out O]`.
- `benchlib.supersede(path, suffix=None)` kept (more callers). `record.keep_aside(path, suffix="superseded")` is now a thin alias: `supersede(path, suffix)`, same `<name>.<suffix>-<n>` naming. Nothing deleted or overwritten.
- S01 `pin_font` kept for font lookup (tiles, logo, missing-font error), because `spec.pins` covers only the wall skip. Removed its wall branch, the `kind_of` parameter and the `wall-pin` self-test lines; replaced by a `pin-font` self-test.

Doc changes merged into brief.md/harness.md on 2026-11-23: harness.md S10 F1 call line.
