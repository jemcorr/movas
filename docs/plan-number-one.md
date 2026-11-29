# Plan: movas first on every bench test, by generic fixes

Owner goal (2026-11-27): movas ranks first on every test, without gaming the benchmark. Every item below must help any
film; none may name the tricky film, its spec or its scorer. Evidence: `docs/bench/diag-first-cut.md`,
`docs/bench/diag-chains.md`, `docs/bench/diag-standings.md`.

## Bugs (correctness; land first)

| # | Item | Evidence | Expected effect |
|---|---|---|---|
| B1 | Chunk-cache key misses `scenes/`, program subfolders and imported modules (`runtime/render.ts`) | movas-2 first cut: final render drew 0 frames after a program edit, the master missed the edit; movas-3 deleted the cache by hand (594 s of no-cache renders) | No stale masters; no hand cache deletes |
| B2 | Multi-colour text runs shaped per span (`reelrt.js` `bakeText`) | Shaping, kerning and contextual alternates lost across colour boundaries | Correct glyphs in spanned text. Done 2026-11-27 |
| B3 | Program canvases start with browser text defaults (`fontKerning` auto: Blink shapes word by word) | Both failing movas first cuts drew plain glyphs where whole-line shaping gives contextual ones; movas-3 passed only by setting `fontKerning = "normal"` itself | Every 2D context on the page starts with movas's text defaults |
| B4 | `do` prints "Checks clean" when no text was checkable (all words inside `image` or `gl` ops) | movas-1 and movas-3 first cuts | Coverage line instead of a false clean |
| B5 | `check` accepts a missing media file the render then fails on | movas-1 lost a 5-minute render | Fail at `check`, in about 20 ms |
| B6 | `look` crashes on a scene id (`cli.ts:568`) and refuses transition ids | chain diagnosis | Error or frame instead of a stack trace |

## Agent cost and friction

| # | Item | Evidence | Expected effect |
|---|---|---|---|
| E1 | `do` baseline: the last DONE moves it; report the note's own change, the saved-version change on a second line; brief names `save` | 18 of 18 chain notes saw earlier notes' changes as their own; 15 of 18 retros | Fewer calls and reads per note |
| E2 | `purity` cost: reuse the last render's raw-frame hashes as the reference pass; cache the verdict when inputs are byte-identical | purity 2,420 s of 2,684 s movas chain tool time (90%), 0 catches in 21 runs | About half of purity's wall per call; repeat calls free |
| E3 | Document the `gl` program contract with a minimal example; `help gl` works | 3 of 3 first cuts probed it by throwing errors | Fewer first-cut tokens |
| E4 | `textCtx`/`shapeLine` helpers for programs, and a way for a program to register the words it draws so checks read them | agents bypassed the text op inside GL programs | Text drawn in programs is shaped right and checked |
| E5 | `render` writes the master where the agent asks (relative `--out`), progress lines | 3 of 3 first cuts copied `.work/out` by hand | Fewer calls |

Order: B1, B3, B4, B5, B6, then E1 to E5. Each lands with its test; perf items (E2) land together. Re-measuring the
bench needs the owner (new runs, cost, conditions).
