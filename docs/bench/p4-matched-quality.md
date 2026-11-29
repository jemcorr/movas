# P4 full render at matched quality: test-condition change

Approved by Eduardo on 2026-11-28 ("I think 2 is fair so long as we don't jeopardize the rest"). Recorded before any matched-quality measurement.

## What changes

Until now, P4 timed each arm's full re-render at that arm's own encoder settings. Output quality was not measured. From here on, the P4 full render is also judged at matched encode quality:

1. For each arm, the encode loss is measured on its own content: its default `full` output against a lossless render of the same film by the same tool. The metrics are SSIM (Y and All) and PSNR, from ffmpeg's `ssim` and `psnr` filters over every frame.
2. Matched-quality time:
   - An arm whose default output has higher measured quality than the comparison arm's may also be timed at the encoder setting (the crf only) that brings its quality down to the comparison arm's.
   - The setting must give quality at least equal to the comparison arm's, never below it.
   - The arm's own encoder flags are the only lever. Its source is not edited.
3. Both numbers are reported side by side: default time and matched-quality time, each with its measured quality. The time-only result stays in the record.

## What does not change

- movas's defaults, including x264 medium and crf 16, and every other test: notes, first cuts, chains, tricky, the noop render.
- The other arms' templates, settings and timings. Their lossless reference renders are made on copies and are never timed.
- Paired timing procedure: `lean/phase4.py`, Seatbelt profile, one render at a time, arm order rotated, n=3.

## Status

Measured on 2026-11-28/29: see `p4-matched-quality-results.md` (data in `bench/lean-runs/p4mq.json` and `bench/lean-runs/P4mq-refs/`).
