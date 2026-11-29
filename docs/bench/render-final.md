# Bench renders of movas use `--final`: test-condition change

Approved by Eduardo on 2026-11-29 ("the honest ship version is the correct number to use, still faster even if technical tie"). It answers findings 1 and 2 of `docs/bench/audit-0.4.0.md`.

## What changes

- **The scored file.** From movas 0.4.0 on, every bench render that produces movas's scored file runs `./movas render --final`, which is x264 `veryfast` crf 13 at H.264 High profile. That covers the P4 timed renders, the note re-renders and the tricky re-renders, all through `bench/templates/movas/render.sh`. The plain default (`ultrafast` crf 10, Constrained Baseline) is movas's iterate mode. Timing it against the other arms' shipping encodes compared unlike outputs.
- **Reporting.** P4 reports `--final` as the result. The default's time may be listed beside it, labelled as iterate mode, and never as the comparison.
- **The tie band.** The 80 to 120% tie band applies unchanged.

## What does not change

- **The other arms:** their render scripts, settings and timings.
- **movas's own default and brief.** Agents are told to use `--final` for the file they ship (`tool/brief_short.md`). A movas first cut that an agent renders itself is scored on whatever file it wrote, as for every arm.

## Earlier results

- **The 0.4.0 P4 run of 2026-11-29** (`lean-runs/p4r040.json`, movas at 75% of fframes' time) timed the iterate default. It stays in the record as iterate mode only.

## Result

P4 on 0.4.0 with `--final` (`lean-study.md`, `lean-runs/p4r040f.json`): full render 98% of fframes' time (a tie) and 24% of Remotion's; noop 13% and 4%.
