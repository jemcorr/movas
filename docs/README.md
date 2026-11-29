# movas docs

## Read in this order

1. [getting-started.md](getting-started.md): requirements, the pinned headless shell, a first film, the render modes.
2. [agents.md](agents.md): driving movas with an AI agent, and why the agent surface looks the way it does.
3. [checks.md](checks.md): every check and verdict, and what the checks do not prove.
4. [architecture.md](architecture.md): how a render works, from score to mp4, and the contract programs must follow.
5. [performance.md](performance.md): render modes measured, what bounds a full render, what was tried and dropped.
6. [benchmarks.md](benchmarks.md): the benchmark study against other video tools, with the audit's verdict on each result.

The tool's own agent-facing pages ship in `tool/` and print from the CLI: `./movas brief`, `./movas help`, `./movas help programs`, `./movas help rules`, `./movas help gl`.

## Evidence

These folders hold dated records. They are kept as written and are not guides.

- [bench/](bench/README.md): the benchmark study, its frozen preregistrations and how to verify them.
- [perf-gap/](perf-gap/REPORT.md): why another tool rendered faster, and the 0.4.0 changes that followed.
- [perf-floor.md](perf-floor.md) and `perf-floor/`: the CPU and startup floor of a full render on 0.3.8.
- [perf-full-redraw.md](perf-full-redraw.md): an older full-redraw breakdown, on an older build and film.
- [perf-stage-gpu.md](perf-stage-gpu.md): a change that was measured and dropped.
- [motion/](motion/plan-motion.md): the motion check's frozen plan, its gate and the fixes after it.
- [research-alternatives.md](research-alternatives.md): a survey of other video tools.

## Moved or removed paths

Records written before 2026-11-29 cite some paths that have since moved or left the tree. Removed files remain in the git history.

| Old path | Now |
|---|---|
| `docs/plan-motion.md`, `gate-motion.md`, `fix-motion-gates.md`, `settle-motion-replay.md` | `docs/motion/` |
| `docs/bench/brief.md`, `harness.md`, `run-mode.json`, `retro-template.md`, `integration-*`, `audit/`, `review/`, `agents/build-S*`, `agents/b-port-*`, `agents/f-follow-up-*`, `agents/j-flex-*`, `agents/INDEX.md` and the other files of the full harness that never ran | removed in `5826913`; read them at `5826913^` |
| `bench/scripts/` | removed in `e1d2d69`; read it at `e1d2d69^` |
| `docs/deliberation-agent-surface.md`, `docs/plan-number-one.md` | removed in `5826913`; the reasoning is summarized in `agents.md` |
| `docs/perf-floor/inst/` | removed in `15b0d7f`; it equalled tag `v0.3.8` plus `perf-floor/prof-instrumentation.patch` |
