# movas

movas makes videos from a text score that an AI agent edits. A film is a folder of `.movas` files: one line is one event, with its words, its time and its sound. The compiler solves every frame number and reading time. Programs in JavaScript draw the look, on Canvas 2D, WebGL, three.js or HTML and CSS, in a pinned headless browser. With the same settings on one machine, a render is usually the same bytes; a frame or two can differ between runs.

The aim: a director's note to an existing cut should cost an agent little, re-render only what changed, and come with checks that say what changed on screen instead of trusting the agent's report.

movas runs on macOS on Apple silicon only. Linux and Windows are not supported yet.

## What is in this folder

- `movas`: the launcher. It runs the film in the current folder, or the folder `MOVAS_FILM` names.
- `VERSION` and `CHANGELOG.md`: the tool's version, under Semantic Versioning. `./movas version` prints it; each render manifest records it as `movas`.
- `tool/`: the compiler, the CLI, the checks and the rule language. `tool/brief_short.md` is the page an agent reads first (`./movas brief`); `tool/syntax.md` is the score syntax (`./movas help`).
- `runtime/`: the page, the compositor, the renderer and the audio mix.
- `programs/`: the generic programs: blocking, the chat format, shared helpers.
- `fixtures/`: two small films that the rule tests run on.
- `checks/`: the text-stability check that `./movas verify` runs.
- `vendor/`: the headless shell and three.js. Not in version control; see below.
- `docs/`: the guides and the evidence. Start at [docs/README.md](docs/README.md).

A film lives in its own folder, never in here. It holds `film/` (the score and its own programs), its assets (fonts, sounds, models, music), a `.movasrc` that names this install, and a `./movas` that calls it.

## Set up

Requirements: Deno 2, ffmpeg with `libx264` and `aac_at`, git, and Python 3. Details: [docs/getting-started.md](docs/getting-started.md).

Copy two things into `vendor/` by hand:

- `vendor/chrome-headless-shell-mac-arm64/`: the Chrome for Testing headless shell, pinned at 149.0.7827.155.
- `vendor/three/`: the three.js package folder (0.186.1). Only films that import three.js need it.

Then run `./movas warm` once in the install. It compiles the CLI, the renderer and the audio worker into the install's own Deno cache, so a run that cannot write to the user's Deno cache, such as a sandboxed run, starts from compiled modules.

## Start a film

```
python3 -B tool/new_film.py ~/films/demo --public=<folder holding fonts/ and sfx/>
cd ~/films/demo && ./movas check && ./movas render --preview
```

`./movas doctor --freeze` records every file the render needs in the film's `runtime.lock.json`. After that, `./movas doctor` says what changed.

## Render modes

| Command | Encoder | H.264 profile | Use |
|---|---|---|---|
| `./movas render` | x264 `ultrafast`, crf 10 | Constrained Baseline | while you iterate: the fastest full render, near lossless, large files |
| `./movas render --final` | x264 `veryfast`, crf 13 | High | the file you send: about a fifth of the default's video size |
| `./movas render --preview` | x264 `veryfast`, crf 24, half size | High | a quick look, written to `.work/out/preview.mp4` |

`--preset` and `--crf` set the encoder by hand and override all three. Each setting has its own chunk cache, so the first render in a new mode draws every frame.

A render redraws and re-encodes only the 30-frame chunks whose display lists changed. The rest come from the cache. The audio mix runs in a worker beside the frames and is cached when no sound row changed. Measured numbers are in [docs/performance.md](docs/performance.md).

## How to use it with agents

Give the agent `./movas brief <scene>` and the note. Nothing else about the tool goes in the brief.

- `./movas check` after every edit. It compiles, runs the rules and says what moved. It checks timing only, and says so.
- `./movas do <scene>.<id> "new words"` (also `hold=`, `key=value`, `insert`, `remove`) makes the common edits, keeps repeated lines in sync, checks its own edit and gives a DONE or NOT DONE verdict. Run plain `./movas do` after any edit by hand, including any edit in `programs/`.
- `./movas look <event>` renders one frame; `./movas look <a>..<b>` puts six frames of a range on one sheet. One frame cannot show motion: use the sheet.
- `./movas purity` draws chunks again on fresh pages, in a random order, and compares their raw frames with a full render. A frame that draws differently depending on where the render started would poison the cache. After a program edit, `do` runs it.
- `./movas film` reports the cut as text: measured facts against stated limits, no model. Run it after a cut, for the reviewer. Do not put it in a note's brief.

Do not take an agent's "done" as proof. Read the frame, or the sheet, yourself. More in [docs/agents.md](docs/agents.md) and [docs/checks.md](docs/checks.md).

## Benchmarks

A study compared movas with Remotion, HyperFrames, GiveMotion, fframes, Revideo, Helios and Framefields on one Mac, with n=3 per cell in most phases. In short, from the original rounds, where every arm ran a frozen build, unless marked:

- **Note renders.** movas re-rendered a one-line note in 8% of Remotion's time: its chunk cache redraws only what changed. No other arm's note render was a small share of its full render.
- **Full render.** movas took 46% of Remotion's time and 170% of fframes'. A later paired rerun on 0.4.0 with `--final` measured 98% of fframes' time (a tie) and 24% of Remotion's.
- **Agent notes.** At the same model and effort, movas agents were as correct as Remotion's but cost about the same or more: 127% of Remotion's output tokens and 204% of its wall time on the first note round.
- **Checks.** movas's own checks caught 4 of 6 planted defects, the most of any arm.
- **A harder film.** On a larger film, a plain-code arm with no video tool tied or beat movas on every primary measure.

Later movas-only reruns improved on these, but they ran on the same films and notes the fixes were built from, so they are in-sample. Every figure, its conditions and the audit's verdict on it are in [docs/benchmarks.md](docs/benchmarks.md).

## Limits

- One machine and one owner. No benchmark ran on another Mac, on Linux or on Windows.
- Sound and motion are checked by a person, not by the tool, beyond steps, spikes and sound onsets. `./movas verify` checks text stability and general flashes. Red flashes are not checked.
- The browser stays on purpose: agents already know Canvas 2D, three.js and HTML. A browserless renderer could be faster on full renders.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
