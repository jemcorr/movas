# movas

movas makes videos from a text score that an AI agent edits. A film is a folder of `.movas` files: one line is one event, with its words, its time and its sound. The compiler solves every frame number and reading time. Programs in JavaScript draw the look, on Canvas 2D, WebGL, three.js or HTML and CSS, in a pinned headless browser.

## Why it exists

Iterating on a Remotion cut with an AI agent was slow and hard to trust. Every director's note meant a full re-render of the film, and the agent's "done" was a claim, not evidence: the only proof was to watch the whole cut again.

movas is built around the note, not the first cut:

- **A note re-renders only what changed.** The page hashes every frame's display list, and only the 30-frame chunks whose hashes changed are drawn and encoded again. In the benchmark, a one-line note re-rendered in 1.6 s against Remotion's 20.8 s, and on the latest build a render with nothing changed takes 0.72 s against 18.96 s.
- **The tool, not the agent, says what changed.** `./movas do` makes the edit, compares picture hashes before and after, and gives a DONE or NOT DONE verdict with the frames that moved and any new defect.

## The comparison

Each column is one tool and shows its latest measured result, all on one Mac (M3 Pro), with the same prompts, sandbox and model on every arm. **Bold** marks the best value in the row. Most cells are medians of 3 runs, so a gap under about 20% is a tie.

| | Remotion | movas | fframes | HyperFrames | Revideo | GiveMotion | Helios | Framefields | Plain code |
|---|---|---|---|---|---|---|---|---|---|
| **Renders** (s, no agent) | | | | | | | | | |
| Full render ¹ | 24.43 | **5.44** | 6.07 | 38.0 | 38.7 | 34.6 | 70.7 | 43.2 | – |
| Nothing changed ¹ | 18.96 | **0.72** | 5.81 | 36.5 | 34.9 | 6.7 | 68.3 | 38.4 | – |
| After a one-line text note ² | 20.8 | **1.6** | 21.6 | 34.0 | 35.6 | 33.4 | 59.3 | 39.3 | – |
| **Small notes** (Sonnet low, 18 runs each) ³ | | | | | | | | | |
| Correct | **18/18** | **18/18** | **18/18** | 17/18 | 17/18 | **18/18** | 17/18 | 17/18 | – |
| Output tokens | 1,691 | **1,208** | 2,338 | 1,783 | 1,894 | 1,949 | 1,882 | 1,922 | – |
| Wall time (s) | 30 | **27** | 72 | 102 | 142 | 74 | 108 | 125 | – |
| Dollars | **$0.098** | $0.101 | $0.137 | $0.134 | $0.103 | $0.113 | **$0.098** | $0.120 | – |
| **Planted defects** caught by the tool's own checks ⁴ | 0/6 | **5/6** | 2/6 | 2/5 | 0/6 | 1/5 | 0/6 | 0/5 | – |
| **Harder film**, first cuts (Opus high, 3 each) ⁵ | | | | | | | | | |
| Passing cuts | 0/3 | **3/3** | **3/3** | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 | 2/3 |
| Median dollars | **$4.35** | $4.66 | $5.66 | $4.46 | $5.70 | $4.74 | $5.89 | $6.35 | $4.73 |
| **Harder film**, chains of six notes (Sonnet low) ⁵ | | | | | | | | | |
| Correct notes | no passing cut | 14/18 | 14/18 | 13/18 | **15/18** | no passing cut | no passing cut | no passing cut | 13/18 |
| Median dollars per correct note | – | $0.28 | $0.29 | $0.34 | **$0.26** | – | – | – | $0.34 |

Where each number comes from:
1. movas 0.5.2 with `--final`, timed in one paired session with Remotion and fframes on 2026-11-29. The other tools were timed once, on 2026-11-24, by the same procedure; their builds have not changed since.
2. Timed once, on 2026-11-24, with movas v0.1.0. No later round re-timed note renders.
3. movas 0.5.2 and Remotion in the same shuffled batch (2026-11-29). The other tools are from the original round (2026-11-24), when Remotion's medians were 1,858 tokens, 42 s and $0.100, and movas v0.1.0's were 2,355 tokens, 85.5 s and $0.126. Wall time moves between batches (the same Remotion build took 30 s in this batch and 43.5 s in an earlier one the same day), so compare it only within a batch. All are medians of 18 runs.
4. The other tools on 2026-11-24. movas 0.5.0 on 2026-11-29, with the same model (Sonnet) and brief; v0.1.0 caught 4 of 6 in the original round. Some of 0.5.0's checks were built after these plants, so its 5 of 6 is in-sample. It missed the sound placed 4 frames late. A denominator of 5 means the tool clamped one planted defect, so it never reached the output.
5. movas 0.5.2 (2026-11-29). The other tools are from the original round (2026-11-27), when movas v0.2.2 passed 1 of 3 cuts and 14 of 18 chain notes at $0.29. "No passing cut" means the tool had no correct first cut to start a chain from. "Plain code" is an arm with no video tool: Python, numpy, uharfbuzz and ffmpeg.

movas's results after its first round are in-sample. They come from builds fixed on these same films and notes, while the other tools ran one frozen build each. A held-out round on a new film is being prepared to test them. Every figure and the audit's verdict on it are in [docs/benchmarks.md](docs/benchmarks.md); the 0.5.x reruns, with the runs set aside and why, are in [docs/bench/rerun-0.5.md](docs/bench/rerun-0.5.md).

```mermaid
xychart-beta
    title "Re-render after a one-line text note (seconds, lower is faster)"
    x-axis ["movas", "Remotion", "fframes", "GiveMotion", "HyperFrames", "Revideo", "Framefields", "Helios"]
    y-axis "seconds" 0 --> 60
    bar [1.6, 20.8, 21.6, 33.4, 34.0, 35.6, 39.3, 59.3]
```

What the table shows:
- **Renders.** movas leads every re-render after a note, because it redraws only the chunks that changed. On the full render it is fastest, within the tie band of fframes, which renders without a browser.
- **Agent work.** movas's latest small-note run got 18 of 18 notes right, as Remotion did, with the fewest output tokens and the shortest wall time. Its dollars tie Remotion's and Helios's.
- **Checks.** movas's own checks caught the most planted defects.
- **The harder film.** movas and fframes made the most passing first cuts. Revideo got the most chain notes right, at the lowest cost per correct note. Plain code with no video tool came close to movas.

## AI-engineering work in this repository

- **Agent-facing tool design.** One page for the agent ([tool/brief_short.md](tool/brief_short.md), printed by `./movas brief`), edit verbs that check themselves and return DONE or NOT DONE, and checks that report what moved instead of trusting the agent ([docs/agents.md](docs/agents.md), [docs/checks.md](docs/checks.md)).
- **Evaluation design.** Preregistered hypotheses and frozen scorers ([docs/bench/tricky-prereg.md](docs/bench/tricky-prereg.md), [docs/bench/cheap-notes-prereg.md](docs/bench/cheap-notes-prereg.md)), paired shuffled batches so both tools run under the same load, a stated tie band, in-sample reruns labelled as such, voided runs kept on record with their cause, and an independent audit whose verdicts decide how each result may be read ([docs/bench/audit-0.4.0.md](docs/bench/audit-0.4.0.md)).
- **Harness engineering.** Every agent runs inside the same Seatbelt sandbox, against a frozen copy of each tool, with per-run telemetry of tokens, dollars and wall time ([docs/bench/README.md](docs/bench/README.md), [docs/bench/lean-study.md](docs/bench/lean-study.md)).
- **Cost and latency work from profiles.** 0.4.0's render changes came from a profile of why another tool rendered faster ([docs/perf-gap/REPORT.md](docs/perf-gap/REPORT.md), [docs/performance.md](docs/performance.md)). The benchmark scorer was made concurrent after a profile, with byte-identical results ([docs/bench/cheap-notes-run.md](docs/bench/cheap-notes-run.md), 0.4.1 section).
- **Honest reporting.** Results are shares, never multiples. In-sample and inflated results are flagged. Failures stay in the record ([docs/benchmarks.md](docs/benchmarks.md)).

## Set up

movas runs on macOS on Apple silicon only. Linux and Windows are not supported yet.

Requirements: Deno 2, ffmpeg with `libx264` and `aac_at`, git and Python 3. Details: [docs/getting-started.md](docs/getting-started.md).

Copy two things into `vendor/` by hand:

- `vendor/chrome-headless-shell-mac-arm64/`: the Chrome for Testing headless shell, pinned at 149.0.7827.155.
- `vendor/three/`: the three.js package folder (0.186.1). Only films that import three.js need it.

Then run `./movas warm` once in the install. It compiles the CLI, the renderer and the audio worker into the install's own Deno cache, so a sandboxed run starts from compiled modules.

A film lives in its own folder, never in this one. It holds `film/` (the score and its own programs), its assets, a `.movasrc` that names this install, and a `./movas` that calls it.

```
python3 -B tool/new_film.py ~/films/demo --public=<folder holding fonts/ and sfx/>
cd ~/films/demo && ./movas check && ./movas render --preview
```

## Render modes

| Command | Encoder | H.264 profile | Use |
|---|---|---|---|
| `./movas render` | x264 `ultrafast`, crf 10 | Constrained Baseline | while you iterate: fastest, near lossless, large files |
| `./movas render --final` | x264 `veryfast`, crf 13 | High | the file you send: the video stream is about a fifth of the default's size |
| `./movas render --preview` | x264 `veryfast`, crf 24, half size | High | a quick look, written to `.work/out/preview.mp4` |

Each mode has its own chunk cache, so the first render in a new mode draws every frame. Measured numbers are in [docs/performance.md](docs/performance.md).

## Using it with an agent

Give the agent `./movas brief` and the note. Nothing else about the tool goes in the prompt.

- `./movas check` compiles, runs the rules and says what moved. It checks timing only, and says so.
- `./movas do <scene>.<id> "new words"` (also `hold=`, `key=value`, `insert`, `remove`) makes the common edits and gives the verdict. Run plain `./movas do` after any edit by hand, including in `programs/`.
- `./movas look <a>..<b>` puts six frames of a range on one sheet. One frame cannot show motion.
- `./movas purity` checks that no frame draws differently depending on where a render started, which would poison the cache. `do` runs it after a program edit.
- `./movas film` reports the cut as text for the reviewer. Run it after a cut, not in a note's prompt.

Do not take an agent's "done" as proof. Read the frame or the sheet yourself.

## Limits

- One Mac and one owner. No benchmark ran on another machine or system.
- Sound and motion are checked by a person, beyond steps, spikes and sound onsets. Red flashes are not checked.
- The browser stays on purpose: agents already know Canvas 2D, three.js and HTML. A browserless renderer can be faster on full renders, as fframes is.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
