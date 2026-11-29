# movas

movas makes videos from a text score that an AI agent edits. A film is a folder of `.movas` files: one line is one event, with its words, its time and its sound. The compiler solves every frame number and reading time. Programs in JavaScript draw the look, on Canvas 2D, WebGL, three.js or HTML and CSS, in a pinned headless browser.

## Why it exists

Iterating on a Remotion cut with an AI agent was slow and hard to trust. Every director's note meant a full re-render of the film, and the agent's "done" was a claim, not evidence: the only proof was to watch the whole cut again.

movas is built around the note, not the first cut:

- **A note re-renders only what changed.** The page hashes every frame's display list, and only the 30-frame chunks whose hashes changed are drawn and encoded again. In the benchmark, a one-line note re-rendered in 8% of Remotion's time, and a render with nothing changed took 4% to 5% of it.
- **The tool, not the agent, says what changed.** `./movas do` makes the edit, compares picture hashes before and after, and gives a DONE or NOT DONE verdict with the frames that moved and any new defect.

## The comparison in one table

A study compared movas with seven other video tools on one Mac (M3 Pro), n=3 per cell in most phases. Each figure is movas's median as a share of the other tool's median under the same conditions. Below 100% movas costs less. 80% to 120% is a tie. Rows come from the original rounds, where every tool ran a frozen build, unless marked.

| What | movas vs Remotion | movas vs fframes | Reading |
|---|---|---|---|
| Re-render after a one-line note | 8% of the time | 7% to 12% | movas leads |
| Re-render with nothing changed | 5% (4% on 0.4.0) | 13% (0.4.0) | movas leads |
| Full render of the whole film | 46%; 24% on 0.4.0 `--final` | 171%; 98% on 0.4.0 `--final` | leads Remotion; trailed fframes, now a tie |
| Agent cost of a small note (Sonnet low) | 127% of output tokens, 204% of wall | not compared | movas trails |
| Agent correctness on small notes | 18 of 18, same as Remotion | 18 of 18 each | tie |
| Planted defects caught by the tool's own checks | 4 of 6; Remotion 0 of 6 | fframes 2 of 6 | movas leads |
| A harder film: first cuts passing | 1 of 3; Remotion 0 of 3 | fframes 3 of 3 | mixed |
| A harder film: against plain code with no video tool | the plain-code arm tied movas or beat it on every primary measure | | no tool advantage |

```mermaid
xychart-beta
    title "movas render time as a share of Remotion's (%, lower is faster)"
    x-axis ["Text note", "Timing note", "No change", "Full render", "Full, 0.4.0 --final"]
    y-axis "% of Remotion" 0 --> 100
    bar [8, 8, 5, 46, 24]
```

Where movas loses: on agent work, movas agents were as correct as Remotion's but cost about the same or more, because they check their work more often. On the harder film, plain code with no video tool did as well. Later movas-only reruns mostly tie or lead Remotion on agent cost, but they ran on the same films and notes that the fixes were built from, so they are in-sample. Every figure, its conditions and the audit's verdict on it are in [docs/benchmarks.md](docs/benchmarks.md).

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
