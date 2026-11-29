# What is best for an agent driving movas: an adversarial deliberation

2026-11-08. Three topics from the overcommitment audit that change the design. Each topic had two Opus agents, one per side, reading the code and the measured evidence (`CLAUDE.local.md` agent findings, the README benchmarks, the Reel 2 evidence files in `dev_sandbox/docs/ai-video-suite/evidence/`). Round 1: each side made its case. Round 2: each side read the other's case, conceded or rebutted. Nothing here is decided. "Best for an agent" was defined as: fewer tokens and wrong turns per note, works at Sonnet low, done-ness judged by the tool and not the agent's self-report, and a low chance of a silent wrong result.

The evidence base is thin in one way that matters for every topic: all agent measurements come from Reel 2 snapshots rd1 to rd18, not this build, and no agent has run a benchmarked note on movas itself.

## T1. The agent-facing surface: briefs, edit paths, undo, `options`, `apply`

Facts: `./movas brief` prints the short brief, which is built around `do`. `./movas help` prints `brief.md`, which teaches a different loop (hand edit, `check`, `options`, `apply`, `undo`), never mentions `do`, and describes `brief s09` wrongly. There are two undo commands with different scopes: `./movas undo` excludes `film/programs` (cli.ts:581); `do undo` restores program files; a hand edit to `programs/` has no undo at all (do.ts:1141). `options` (243 lines) is copied inside `do` (do.ts:25).

Sides: CONSOLIDATE (one brief, one path, one undo) against KEEP (two rungs: `do` first, hand edit as the fallback).

Converged after round 2:
- `brief` stays `do`-first and gains one fallback line: "When `do` says NOT DONE or edit by hand, or the note needs a program, edit by hand, then run plain `./movas do`." Both sides accepted this wording. `do` itself sends agents to the hand path (do.ts:665-666, 1229), and one Reel 2 run recovered that way (v2-effort.md:101).
- Every edit, by `do` or by hand, ends in plain `do`, never in `check` alone. Plain `do` gives the tool's DONE/NOT DONE verdict, the defect diff and the "not checked" line; `check` is timing only.
- `options` folds into `do --why` (a ranked table for review). Evidence: deciding is the cost ("decisions the tool could make take 34k to 53k of 76k to 87k on small notes… 27.8k in options alone", profile-agent.md:78); `options` "does not save tokens" (cold-edit.md:139).
- `apply` leaves the docs. If a note ever needs atomic multi-file edits, add `do --batch`.
- One undo that covers `film/` and `programs/`.

Still open:
1. Where the score syntax reference lives. CONSOLIDATE: `help` prints only a short grammar and time-syntax reference, cut from `brief.md`, with no workflow prose. KEEP: `help` prints the `do`-first page plus the syntax reference and the programs and rules pages; the default `brief` stays at about 2.3 KB because the brief is the largest tool text an agent reads (13.1 kc of about 20k on S9, profile-agent.md:56). Both agree the syntax reference stays out of the default `brief`, and that `brief.md` as it is today must not be printed.
2. Whether the single undo keeps a one-step level for the last `do`, separate from "back to the last save". KEEP wants it, so a low-effort agent that never ran `save` does not lose more than it meant to.

Caveat raised by KEEP: the `do`-versus-`options` token numbers (11.3k against 42-84k) may come from rounds with different model or effort; effort moved numbers more than the tool did. The direction holds; the size is uncertain.

Cheapest settling tests:
- Model-free: grep the Reel 2 transcripts (v2-effort runs, creative h4-h6, first cuts rd13) for `do` refusals, hand fallbacks and how they ended. A refusal rate above about 10% on non-trivial notes means the fallback line and good refusal messages carry real weight.
- Agent run: Sonnet low, n=3 per arm, one at a time, model and effort matched. Arm A today's surface; arm B one brief (text only); arm C one brief with the syntax reference on `help` only. Measure first-turn peak tokens, output tokens, wrong turns (calls to a command the other brief contradicts) and the share of reports the tool confirms.

## T2. Where checks run, and what they claim

Facts: the richest checks run only in `./movas film`, which the owner ruled post-cut only: the per-element motion tracker, pixel cell-flow, decoded-audio sound metrics, and the film's own `meaning.txt` per-element rules. `check` only parses `meaning.txt`; `report` and `do` see timing and text layout. 13 limits and 11 rules in `craft.meaning` are marked "set on one film" yet run as "Always on" (rules.md:7). The motion detector false-fires on 6 of 11 good scenes and missed the one real motion defect. `do` ends with "not checked: sound, motion, how it reads to a person" (do.ts:1052, 1084).

Sides: MOVE-IN (bring list-side checks into the note loop) against KEEP-LEAN (keep the loop to `do`/`check`/`report`; heavy checks post-cut).

Converged after round 2:
- `do` and `report` evaluate the film's own `meaning.txt` per-element rules (for example `rule r where id=s01.a4 expect full>=2`) on list-side fields, as defects, diffed against the last save ("N new / gone"). The director wrote these rules, so a hit cannot be a false alarm about intent. Both sides put it in `do` as well as `report`, because the brief sends agents to `do` and a low-effort agent may never run `report`.
- The `film` 6-of-6 catches came from drawn-versus-declared facts and the chat ledger, not from motion or sound metrics. MOVE-IN conceded that this evidence does not support motion in the loop.
- Motion and sound stay out of the note loop for now. `do` keeps its "not checked: sound, motion" line.
- The 24 one-film craft entries print as advisory ("warn (unvalidated)") in every command.
- The chat ledger and chat meaning facts move into the chat pack and are hidden on non-chat films.
- `film` stays post-cut and never goes in a brief. Both read the owner's ruling as "no full `film` report in the loop".

Still open: only when a list-side motion warning may enter the loop. KEEP-LEAN: diff-gating removes chronic noise elsewhere, but edit-scoping points the detector at exactly the scene the agent just changed, where a retime moves boxes and new flags read as caused by the edit; with a 6-of-11 false-fire rate and 0 of 1 catches, ship nothing until a replay gate passes. MOVE-IN accepted that gate in round 2. The remaining difference is only order: validate before shipping (KEEP) or ship warning-only and A/B (MOVE-IN, now largely withdrawn).

Gate both sides accept for motion: a model-free replay over recorded notes on the benchmark film, with per-column (not whole-frame) jitter measurement, must show zero new flags on clean notes and catch the pre-fix wall jitter. Only then an agent A/B (Sonnet low, n=3 per arm): B = report/do with the meaning-rule delta, C = B plus scoped motion warnings; C must beat B on shipped defects without more wrong edits. Stem-based cue lag waits for a positive `craft.sync` test.

## T3. Determinism and cache-correctness guards

Facts:
- Confirmed bug, by both sides from the code: the plan cache key (`planKey`, cli.ts:98-101) hashes the file trees only. `MOVAS_SET` (variant values, movas.ts:62,69) and the flags passed to `planFor` (report passes user flags, cli.ts:388-389) are not in it, and a hit returns before the renderer starts (cli.ts:107-108). So `report`, `do`, `options` and the analysis can silently reuse another variant's or another format's plan, and `do`'s no-change refusal compares picture hashes from that cache, so across variants it can wrongly refuse or accept an edit. The render chunk cache is not affected: its key is built from display-list hashes. `purity` cannot see this bug: it renders `--nocache` in its own folder and never sets `MOVAS_SET`.
- The page bans `Math.random` and `Date.now` inside frames but leaves `performance.now`, `new Date()` and `crypto.getRandomValues` open, while its comment says "time and chance are not available to programs". `realNow` is bound before the ban (page.js:42), so banning `performance.now` costs the page nothing. three.js calls `performance.now` only in `Clock` and `Timer`, not in the render path.
- `purity --noise=2` passes up to 2 differing frames per scene, so a sparse nondeterminism (a threshold flip, a one-off spawn) can pass as noise. Dense jitter is caught.

Sides: TIGHTEN (close the bans, key every cache on every input) against RELY-ON-PURITY (end-to-end checks; no guard that claims more than it enforces).

Converged after round 2:
- Fix the plan key by content, not by a list: key = hash of the solved score (`JSON.stringify(compile())`, after `${var}` substitution, about 20 ms) + the program, runtime and font trees + the render arguments. Any future input that changes the score then changes the key automatically. The hand-enumerated key is how this bug got in.
- Ban `Math.random`, `Date.now`, `performance.now`, zero-argument `new Date()` / `Date()`, `crypto.getRandomValues` and `crypto.randomUUID` inside programs. Purity's side withdrew its objections after checking `realNow` and three.js.
- Relabel the ban honestly: "common clocks and random sources are blocked; `purity` is the determinism check". It must not claim totality: GL, bake and image-load state (the FLIP_Y class, 462 of 465 frames) stay outside any API ban.
- `do` and the brief require `purity` after edits under `programs/` or `runtime/`.
- Rule for every cache: its key is a hash of every input its producer reads, stated as consumed content.
- RELY-ON-PURITY added: `purity` should print its noise frames per scene with frame numbers, so a repeat offender shows across runs.

Still open: nothing of substance. The plan-key fix is a bug fix rather than a design choice.

## Settling runs, 2026-11-08

### T1, model-free: `do` refusals in the Reel 2 transcripts

`scratchpad/t1scan.py` read the 802 subagent transcripts of the dev_sandbox sessions. 120 ran `do`. 13 had at least one NOT DONE. 8 of those 13 were "the plan pass did not run", the render race fixed in rd8. The rest: 2 "does not compile", 1 bad id, 1 "no time to lengthen", 1 "changes nothing". 3 runs fell back to a hand edit, all after the race. Several of the 13 are tool-building agents, not note runs. Real refusal rate on note runs: about 3%, under the 10% bar the deliberation set.

### T1, agent arms

Sonnet low, n=3 per arm per note, 18 runs, fresh film clone each, identical prompt, three install copies that differ only in text. A: today's surface (`brief` = `brief_short.md`, `help` = `brief.md`). B: one brief with the fallback line and the syntax reference inside it (6.1 KB), `help` prints the same page. C: the same brief without the syntax reference (2.6 KB), `help` prints only the syntax. Ran 3 then 6 then 9 at once; tokens do not depend on load, wall does.

- n1, a word change in S5 whose highlight span names the old words: "the assistant's first reply should read: Oi! Aqui é o assistente da loja. O T-Cross já foi reservado. Posso mostrar outras opções?"
- n2, needs syntax: "add a short whoosh (syn/whoosh_short at volume .4) half a beat before the Renegade card appears, and make the 'Reservado' tag appear one beat later than it does now."

| | A | B | C |
|---|---|---|---|
| Correct (grader: exact words, span inside them, timing and sound lines, `check` 0 errors) | 6/6 | 6/6 | 6/6 |
| Peak context, n1 (k tokens) | 67.0 to 69.7 | 68.0 to 68.2 | 66.7 to 67.1 |
| Peak context, n2 | 67.4 to 70.0 | 68.1 to 68.7 | 67.6 to 69.3 |
| Output tokens, n1 / n2 (k) | 1.39-1.89 / 1.26-2.09 | 1.16-1.64 / 1.58-1.79 | 1.28-1.80 / 1.32-1.92 |
| `help` calls on n2 | 1 of 3 | 0 of 3 | 3 of 3 |
| Wrong turns (`options`, `apply`, `undo`, reading `tool/`) | 0 | 0 | 0 |

About 60k of every peak is harness overhead, so the arms differ by less than the run-to-run spread. Findings that do not depend on the arm:

- n1: `do` refused the word change in 9 of 9 runs, because `a2Mark span="está reservado"` no longer matched. Every run then edited the line and the span by hand and ended with plain `do` (DONE). Arm A has no fallback line and recovered 3 of 3, so `do`'s own refusal message carries the recovery. Tool gap: `do` should move a mark span with the words it names.
- n2: the note is ambiguous about what follows the tag. 2 of 3 A runs pinned `tcrossLeaves` so the film kept its length. 6 of 6 B and C runs let the chain push the film +60 f and named the 3 events that left the kick as the director's call. B and C both carry the "two honest ways out" music paragraph (C through `help`). Not scored.
- No run used `undo`, so open point 2 has no data from this test.

### T1 decision

- C. The arms tie on correctness, tokens and wrong turns, so the smaller default page wins. The syntax reference costs one `help` call on a syntax note. B adds 3.9 KB to every brief and bought nothing measurable. `brief.md` as it is today must go: it still teaches `options` and `apply`.
- The fallback line goes in. It is one line and agrees with the behaviour seen. It is not what saved the runs.
- One undo covering `film/` and `programs/`, keeping the one-step `do undo` for the last `do`. Decided on mechanism, not data: no run used either, and the one-step level costs nothing.
- New work: `do` updates `mark ... span=` when the words it names change.

### T2, motion replay gate

Full report: `docs/settle-motion-replay.md`. Scripts and per-note data: `.work/settle-2026-11-08/`. The detector was fixed before any note or defect render: per-cell motion spikes on a 9 x 16 grid of a half-scale lossless render, T = 10.98 (90th percentile of moving cells on the clean film), a flag is new only if the edit touched those frames and the saved version had no comparable spike in that cell or a neighbour.

- Clause 1, clean notes: 0 new flags on 12 of 12 notes (chats, the three.js wall, stage scenes). But every note had 18 to 816 raw spikes in its touched frames. The "explained" rule excused them all.
- Clause 2, defect, reconstructed as a new 2D tile wall (s12): the 400-wrap and 428-wrap were caught (132 and 57 new flags), the per-tile fix was not.
- Follow-up, same detector: a snap planted in the s07 three.js wall (28 to 74 px, 9 snaps) and in the s05 cars (18 to 20 px, 5 one-frame jumps). Missed both: 17 of 19 planted frames were over T, and 0 were flagged, because the scenes already had comparable spikes. G1 was in a busy wall, so the gate fails where it matters.

### T2 decision

Motion stays out of the note loop. `do` keeps its "not checked: sound, motion" line. A delta-against-save design cannot tell a new snap from motion the scene already had; the next attempt needs a per-element (display-list) tracker that knows which element moved and how its velocity changed, which this run did not build. The meaning-rule delta in `do` and `report`, advisory one-film craft limits, and the chat ledger in the chat pack go ahead as converged.

### T3

Nothing was open. Decision as converged: plan key from the solved score plus program, runtime and font trees plus render arguments; ban the remaining clocks and random sources in programs and say "`purity` is the determinism check"; `purity` prints its noise frames per scene; `do` and the brief require `purity` after edits in `programs/` or `runtime/`.
