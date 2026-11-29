# P4 full render at matched quality: results

Measured on 2026-11-28/29 under the rule in `p4-matched-quality.md`. One Mac (M3 Pro), one film (the bench film: 1800 frames, 1080x1920, 30 fps), n=3 timed renders per setting. Tools: movas 0.3.9 (`templates/movas/ref-039`), fframes and Remotion 4.0.545 (frozen templates).

## Encode quality at each arm's default

Each arm's scored output (`lean-runs/P4r039-<arm>-1/work/out/full.mp4`) against a lossless render of the same film by the same tool. Video only; all three files have 1800 frames, so no alignment was needed. Rep 2 of P4r039 is byte-identical to rep 1 for all three arms.

| Arm | Default encoder setting | Bytes (with audio) | SSIM Y | SSIM All | PSNR avg (dB) |
|---|---|---|---|---|---|
| movas | x264 medium, crf 16 | 5,872,704 | 0.999867 | 0.999767 | 59.006 |
| Remotion | x264 crf 18 (Remotion default; no preset flag, so x264 medium) | 4,609,097 | 0.999833 | 0.999734 | 58.346 |
| fframes | x264 medium, crf 20, tune animation | 5,241,688 | 0.999768 | 0.999646 | 56.496 |

movas's default is the highest of the three on all three metrics, Remotion's is second, and fframes' is the lowest.

## Matched-quality settings

The matched setting is the integer crf with the lowest quality that is still at or above the comparison arm's default on all three metrics (SSIM Y, SSIM All and PSNR). Probe renders are in `lean-runs/P4mq-refs/probes/`.

| Arm, against | crf probes (SSIM Y / SSIM All / PSNR) | Matched crf | Binding metric |
|---|---|---|---|
| movas vs fframes | 17: .999840 / .999732 / 58.13; 18: .999815 / .999691 / 57.41; 19: .999783 / .999645 / 56.61; 20: .999749 / .999595 / 55.85 | 18 | crf 19 is below fframes on SSIM All: 0.999645 vs 0.999646 (34.492 vs 34.510 dB). It is above fframes on SSIM Y and PSNR. |
| movas vs Remotion | 17: .999840 / .999732 / 58.13 | 16 (the default) | crf 17 is below Remotion on SSIM All (0.999732 vs 0.999734) and PSNR (58.13 vs 58.35 dB). |
| Remotion vs fframes | 19: .999802 / .999693 / 57.55; 20: .999767 / .999647 / 56.79; 21: .999727 / .999596 / 56.03 | 19 | crf 20 is below fframes on SSIM Y: 0.999767 vs 0.999768 (36.331 vs 36.348 dB). It is above fframes on SSIM All and PSNR. |

fframes has the lowest default quality, so it has no matched setting. It also has no crf flag: its crf is in the film source (`src/main.rs`).

## Timing

The run was paired and sandboxed (`lean/phase4.py` `render()`, each run's Seatbelt profile). Each render ran alone on a fresh template copy, with render caches moved aside as in `p4r039.py`. Arm order was rotated per rep. Every render held `bench/.cpu-lock`, and each one started only when the 1-min load average was under 8. The machine was shared with another agent's timed renders. The three outputs of each setting are byte-identical, and their measured quality equals the probe or default numbers above.

| Setting | Bytes | SSIM Y / All | PSNR | Median wall (s) | Range (s) | 1-min load before |
|---|---|---|---|---|---|---|
| movas default, crf 16 | 5,872,704 | .999867 / .999767 | 59.006 | 7.49 | 7.21 to 7.66 | 4.88 to 7.56 |
| movas crf 18 (matched to fframes) | 5,415,485 | .999815 / .999691 | 57.413 | 8.46 | 7.13 to 8.95 | 6.10 to 7.57 |
| fframes default | 5,241,688 | .999768 / .999646 | 56.496 | 6.47 | 6.31 to 6.66 | 6.22 to 7.16 |
| Remotion default, crf 18 | 4,609,097 | .999833 / .999734 | 58.346 | 26.57 | 24.49 to 26.82 | 5.35 to 7.01 |
| Remotion crf 19 (matched to fframes) | 4,454,191 | .999802 / .999693 | 57.554 | 24.20 | 23.95 to 27.21 | 6.06 to 7.99 |

As shares of the comparison arm's median time in the same session:

- movas at crf 18 (matched to fframes): 131% of fframes' time. movas at its default crf 16: 116% of fframes' time.
- movas against Remotion: the matched setting is movas's default, at 28% of Remotion's time.
- Remotion at crf 19 (matched to fframes): 374% of fframes' time. Remotion at its default: 411%.

The earlier time-only record stays as it was: in `p4r039.json`, the medians are movas 8.55 s, fframes 6.22 s and Remotion 24.81 s.

## Caveats

- movas at crf 18 was not faster than at crf 16 in this session (median 8.46 s against 7.49 s). The two ranges overlap (7.13 to 8.95 s against 7.21 to 7.66 s). With n=3 on a shared machine, this run does not resolve a time difference between the two crfs. The Remotion crf 19 and crf 18 ranges overlap too.
- Both "at or above" margins are at the last printed digit of SSIM. movas crf 19 and Remotion crf 20 miss fframes by 0.000001 on one SSIM metric (about 0.02 dB) and pass the other two metrics. Requiring all three metrics is this measurement's reading of "at least equal". If one metric alone were used, the matched crf could be one step higher for either arm. Fractional crf values were not tried.
- The arms encode with different x264 options. fframes uses tune animation, Remotion passes no preset, and movas uses closed 30-frame GOPs per chunk (`-g 30 -keyint_min 30 -sc_threshold 0`). So equal crf values do not mean equal quality across arms. Only the measured numbers are compared.
- References: every arm's reference is x264 crf 0 (High 4:4:4 Predictive profile, 8-bit yuv420p, lossless), made by the same tool on a scratch copy of its template. The scored outputs are also yuv420p, so the loss measured is the encoder's loss after each tool's own RGB-to-YUV step. Each tool's colour conversion is shared by its scored output and its reference, but it differs between tools. The colour tags also differ: movas bt709, fframes smpte170m, Remotion bt709 primaries with no matrix tag. Tags do not change the metrics, which compare decoded planes.
- Remotion refuses `--crf=0` for h264, so its reference copy's `remotion.config.ts` rewrites ffmpeg's `-crf` argument to 0 (`overrideFfmpegCommand`). The ffmpeg arguments are logged in `lean-runs/P4mq-refs/remotion-ref-ffmpeg-args.log`. A second reference with JPEG frames at `--jpeg-quality=95` (as in `render.sh`) was byte-identical to the PNG one. Remotion 4.0.545 feeds ffmpeg raw frames through shared memory (`-f remotionshm`), so `--jpeg-quality` does not affect this film's output. Remotion's measured loss is x264's loss alone.
- fframes' reference changed its crf in a copy of `src/main.rs` (diff in `lean-runs/P4mq-refs/fframes-ref-main.rs.diff`). This was a reference copy only. It was never timed, and no fframes setting was changed for timing.
- The metrics cover video only. Audio is unchanged by every crf setting. movas probe files are video-only (`--noaudio`), so their sizes are smaller than the timed outputs.

## Files

- `bench/lean/p4mq_ref.sh`: lossless references and crf probes, on scratch copies, under the lock.
- `bench/lean/p4mq.py`: paired timing and quality of the timed outputs.
- `bench/lean-runs/P4mq-refs/`: references, probes, `refs.json` (default and probe numbers and the matched-setting decisions).
- `bench/lean-runs/p4mq.json`: timed runs (wall time, load, quality, bytes), medians, ranges and shares. Runs: `bench/lean-runs/P4mq-<setting>-<rep>`. Log: `bench/lean-runs/p4mq.log`.
