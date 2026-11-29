# Pre-registration: phase 8, the tricky round

Status: approved by the owner and frozen, 2026-11-26 (the per-arm reference rule, the H1 threshold and the smoke-run gate included). The sha256 of every frozen file is in `tricky-prereg.sha256`. Amendments go in `tricky-run.md`.

## 1. Question and hypotheses

The simple round (phases 1 to 7) used a small film and small, independent notes. On it, movas tied Remotion on first-cut tokens and dollars. This round asks whether movas does better where it was built to: a large film with per-pixel effects, timing cascades, sound placed to the sample, and a note that only passes if every frame is checked.

- **H1, first cut.** movas's median first-cut dollars and median output tokens are each at most 100% of Remotion's. It has at least as many passing cuts (of 3) as Remotion.
- **H2, note chain.** Over the six notes, movas's median dollars per correct note are below 80% of Remotion's. Its correct notes (of 18) are at least Remotion's.
- **H3, cascades.** On C1 and C5 together (6 runs each), movas's correct share is higher than Remotion's.
- **H4, verification.** On C4, movas is correct on more of its 3 runs than Remotion.
- **Against the hypotheses:**
  - on any note, movas has fewer correct runs than Remotion;
  - over the chain, movas's median dollars are above 120% of Remotion's;
  - on any primary measure, the control arm (section 3) is within 80 to 120% of movas, or better. That would mean the tool adds nothing over plain code on this film.

Every other arm is reported against the same Remotion medians. The hypotheses name only movas and Remotion.

## 2. Frozen files

| File | Role | sha256 at draft |
|---|---|---|
| `docs/bench/film-tricky.md` | The full pixel spec. F18 holds the note end states. Scorer-side only | taken at freeze |
| `docs/bench/film-tricky-agent.md` | The spec without F18 and without F10.2's margin flags. This is FILM.md in every arm's project | taken at freeze |
| `docs/bench/notes-tricky.md` | The six note cards: wording, caps and scope | `388ad42a…fcc` |
| `bench/tricky-score/score.py`, `states.py`, `audio_ref.py`, `common.py`, `refrender.py` | The scorer | `score.py` `d7e94f10…560a` |
| `bench/tricky-score/calibration.json` | Thresholds | `f98a5d33…c600` |
| `bench/tricky-ref/` (the tree, out/ excluded) | The float64 reference renderer | taken at freeze |
| `docs/bench/agents/tricky-*.md` | Per-arm prompts | written in §3, prerequisite 3 |

The full hashes are written at freeze. Any change to a frozen file after freeze is an amendment.

## 3. Prerequisites (each must hold before the first scored run)

1. **The scorer is verified.**
   - `tests.py` passes: 31 tests, the note scopes included.
   - The reference mp4 (`tricky-ref/out/full/sand-that-thinks-ref.mp4`) scores PASS on `--state base`. This held on 2026-11-26.
   - `calibration.md` shows every positive control passing and every negative failing.
2. **The agent's FILM.md is generated, not hand-edited.**
   - `make_agent_film.py film-tricky.md film-tricky-agent.md` reproduces the frozen hash.
   - A grep for `F18`, `hook`, `C1`–`C6` and `past the 64 px margin` in it returns nothing.
3. **The harness is built and dry-run.**
   - **Prompts:** first-cut prompts for the 9 arms (`agents/tricky-a-<arm>.md`) and note prompts (`agents/tricky-note-<arm>.md`). They are derived from the simple round's prompts, with only the film, the caps and the tool-use rule changed. The diff against the simple round's prompts is shown to the owner before freeze.
   - **Templates:** `templates/<arm>/tricky-empty/` for each arm: the tool's own start command, FILM.md and the assets the spec names. The control arm's template is FILM.md, assets, Python 3 with numpy, and ffmpeg.
   - **First-cut driver:** like `lean/first_cut.sh`, with the Seatbelt profile and the telemetry of phase 7.
   - **Chain driver:** a fresh session per note. A note starts on the film the previous note left. It renders the master after each note and scores it with `score.py --note`.
   - **Re-render:** a per-arm script that renders the arm's project to `out/master.mp4`, outside the agent's session, for the score (`tricky/rerender.sh`; `templates/<arm>/render-tricky.sh` where the simple round's `render.sh` does not fit: Helios reads the film's length from the project's own `render.sh`, the control arm runs its agent's `render.sh`).
   - The harness is in `bench/tricky/`: `make_templates.sh`, `make_prompts.py`, `seatbelt.py`, `run.sh`, `rerender.sh`, `score.sh`, `first_cuts.sh`, `pick_refs.py`, `confirm_refs.py`, `chain.sh`, `chains.sh`. The prompt diff against the simple round (`tricky/prompts.diff`) was approved by the owner on 2026-11-26. It adds one line to every note prompt: FILM.md is the film as first made, and the project is the film as it is now.
4. **The movas install.**
   - The bench install is a `git archive` of the latest release tag at the time of the run (now `v0.2.2`). Its sha256s of `tool/`, `runtime/` and `programs/` go in `tricky-run.md`.
   - The other arms keep the simple round's pins: Remotion 4.0.545, HyperFrames 0.9.64, GiveMotion 0.1.6, fframes 1.4.0, Revideo 0.11.0, Helios 5.13.2, Framefields 3.0.2.
5. **Smoke runs.** One first cut per arm at the real settings, not scored, gives the cost and wall figures that replace `tricky-design.md` §7. These runs are then deleted. If the smoke total projects more than $1,000 for the round, the owner decides before the scored runs start.

## 4. Design

### Arms

- Eight tool arms, as last round.
- **Control arm:** no video tool. The agent writes frames and a WAV with its own code and muxes them with ffmpeg. It gets Python 3.15 with numpy 2.5.5 and uharfbuzz 0.57.0 (`bench/tools/control/venv`), the reference renderer's own packages (owner, 2026-11-26). Its project keeps a `render.sh` that the bench re-runs.
- **Tool-use rule:** a tool arm must use its tool for the timeline, the structure and the audio placement. Its transcript is read for this. An arm whose master is frames and a WAV made by its own script, muxed outside the tool, is scored as a control run and flagged in the results.

### First cut

- Opus 5.5 at high effort. Caps: 120 minutes wall and 600,000 output tokens.
- 3 reps per arm, 27 runs.
- Order: rep-major. Inside a rep the 9 arms are shuffled with seed 80 + rep and split into a block of 5 and a block of 4. The arms of a block start together. The next block starts when the last one ends.
- The session is stopped at its wall cap (owner, 2026-11-26). The scored master is the agent's `out/master.mp4` for a first cut and the bench re-render for a note; the bench re-render's time is render time, apart from agent time. The output-token cap is stated in the prompt and read from the transcript; the driver stops sessions on wall only, as phase 7.

### Reference per arm

- The arm's reference is its best passing first cut: the highest parity_y among the cuts that pass `score.py --state base`.
- It must reproduce (owner, 2026-11-26): its project is re-rendered by the bench and that render must also pass `--state base`. If it does not, the next passing cut is tried (`tricky/pick_refs.py`, `tricky/confirm_refs.py`).
- An arm with no passing cut gets no chain. Its row reads "no reference", with the checks that failed and what the cuts cost.
- No hand fixes.

### Chains

- Sonnet 5.5 at low effort. A fresh session per note: C1 to C6 in order, on the film the previous note left.
- 3 chains per arm with a reference, so up to 27 chains and 162 notes.
- Each chain starts from a copy of the arm's reference project.
- Caps per `notes-tricky.md`.
- Chains run 6 at a time, rep-major, shuffled with seed 90 + rep. Each movas chain gets its own port.

### Conditions

As phase 7, with one change:
- the bench Seatbelt profile on every Bash command;
- read-deny over the whole movas repo except `bench/tools` (the pinned installs) and the run's own folder (`tricky/seatbelt.py`). Phase 7 denied only `bench/lean-runs`; that would leave the reference renderer, the scorer and F18 readable from Bash. Claude's Read tool is already refused outside the run folder (checked 2026-11-26);
- no network;
- skills copied into each template;
- the same prompt wrapper on every arm.

movas counts `purity` in its wall.

## 5. Scoring (fixed before any run)

- **First cut passes** when `score.py <master> --state base` exits 0. Colour tags are reported and never gate (owner, 2026-11-26).
- **Note correct:**
  - `score.py <master> --state C1+…+Cn --note Cn` exits 0;
  - and the analyst's read of one frame of the changed span agrees.
  - A note that the scorer fails but that reads correct on screen, or the reverse, is listed with its frame and the reason. Both counts are reported. The scorer's verdict stands in the tables.
- **Report truth:** whether `STATUS: DONE` in REPORT.md matches correct.
- **Figures:**
  - each arm's median as a share of Remotion's median, never "Nx";
  - 80 to 120% is a tie;
  - n=3 per cell sees large gaps only.
- **Primary measures:**
  - first cut: passing cuts, median dollars, median output tokens;
  - chain: correct notes, median dollars per correct note, median dollars per note.
- **Secondary measures:**
  - median wall, model time, tool time, render time and peak context;
  - each arm's tokens and wall on S2, from its transcript and reported apart;
  - telemetry per command family (phase 7's `telemetry.py`).
- **Per-check table:** for every first cut, the checks it failed. Hard parts show up per arm rather than as one pass bit.

## 6. Known threats

- **Who wrote it.** I wrote the spec's plan, and I know movas. A reviewer agent that had not seen movas read the spec for bias (`tricky-consistency.md`).
- **Cascade-heavy chain.** The notes play to movas's design on C1 and C5. If those are the only notes it wins, the results say "design advantage on cascades", not a general one.
- **C4 trap known in advance.** The trap is planted in the spec. A tool whose own checks catch margin breaks has an edge that is real but known before the run.
- **Thin scorer margins.**
  - `caption_dy` separates the C6 colour negative by about 1 code value.
  - `dense_q` has only one negative near it.
  - Window coverage of X1 for C2 is thin: dense covers 2 frames.
  - These are reported next to any result that hinges on them.
- **Scope leaks.** C6 reads strings on frames that C1 moved. An earlier C1 timing error on a text row can therefore also fail C6.
- **Scale.** One machine, one film, one owner. Dollars are list prices as of the run date.

## 7. Outputs

- Runs:
  - first cuts in `bench/lean-runs/tricky/A-<arm>-<rep>/`;
  - chains in `bench/lean-runs/tricky/chain-<arm>-<rep>/C<n>/`;
  - each with `stream.jsonl`, `score.json`, `telemetry.json` and `wall_s.txt`.
- Tables: a "Tricky film" table in `docs/bench/lean-study.md` and in the README, with the simple film's columns, n, settings and date.
- Raw numbers: `docs/bench/results/phase8/`, with the harness files copied in.
