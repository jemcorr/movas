# Audit: movas v0.2.2..v0.4.0 against the lean bench (2026-11-29)

An independent Opus agent at max effort wrote this audit. It worked read-only, and the parent session saved its report. Its brief named the criteria (bench-specific code, unequal conditions, measurement changes, quality traded for speed, claims against the data, real-user relevance) but gave no conclusions. The parent session's triage is at the end. Neither the auditor's own measurement files nor its tricky re-encodes are kept in the repo.

**Bottom line.** No code in `tool/`, `runtime/`, `programs/` or `checks/` recognises a bench film, note, id, scene or frame constant. The gaming risk sits in three other places:

1. The P4 full-redraw win depends on a new encoder default, and the bench's quality-only rule cannot see what that default costs.
2. Most later improvements were measured in-sample: movas-only reruns against arms frozen at one round.
3. Two docs that agents read carry bench-specific content.

## Findings, most serious first

### 1. P4 full redraw: the 0.4.0 win comes from a draft-mode encoder default. UNFAIR-CONDITION (borders on GAMING). High confidence.

- **The change.** `runtime/render.ts:24-26` (517cfee) makes the default x264 `ultrafast` crf 10. `--final` is `veryfast` crf 13.
- **What the bench times.** `tool/brief_short.md:23` tells agents to use plain `render` while they iterate, and `--final` for the file they ship. The bench re-render times plain `./movas render`. P4 therefore times movas's iterate mode against the other arms' shipping encodes.
- **Bitrate and profile** (ffprobe on `bench/lean-runs/P4r040-*/work/out/full.mp4`):

| Arm | Video bitrate | H.264 profile |
|---|---|---|
| movas 0.4.0 | 2.62 Mbps | Constrained Baseline |
| fframes | 0.50 Mbps | High |
| Remotion | 0.29 Mbps | High |

  movas's bitrate is 522% of fframes' and 911% of Remotion's. Its file is 377% of 0.3.9's (22.1 MB against 5.9 MB).
- **Without the new default, movas does not win outside the 20% tie band:**
  - The candidate at medium crf 16 took 105% of fframes' time (`p4vf.json`, n=3, sandboxed).
  - The candidate at the `--final` setting took 89%.
  - The perf-gap final set took 110%.
  - Only ultrafast crf 10 gives 75% (`p4r040.json`).
- **The lever was not open to the other arms.** `p4-matched-quality.md` lets an arm move "the crf only" and keeps "movas's defaults, including x264 medium and crf 16" unchanged. The preset moved anyway, through the default. The rule scores SSIM and PSNR, never bytes or profile.
- **Process.** The change landed the same night `REPORT.md` §1 concluded "fframes was not beaten", under the goal "movas ranks first on every test". §9 and §10 say a default change needs Eduardo's ruling, an eye check of small text, and reruns of the other bench tests. The auditor found no recorded ruling. The eye images compare medium against veryfast, not the adopted ultrafast crf 10, and no other phase was rerun on 0.4.0. If a ruling exists in a transcript, the finding narrows to the bytes and profile trade.
- **What is real.** CPU per full render fell to about 60% of 0.3.9's (user time about 18.3 s against 31.0 s). The quality claim reproduces.

### 2. The 0.4.0 default would fail P8's format gate. OVERCLAIM (unflagged regression). High confidence.

- **The gate.** `bench/tricky-score/score.py:312` requires `format.profile == "High"`, and the tricky spec requires H.264 High. The tricky re-render runs plain `./movas render`, which now writes Constrained Baseline. Neither the CHANGELOG nor the lean-study mentions the profile change.
- **Bytes depend on the film.** The auditor re-encoded 150-frame segments of `tricky-v036/ref-movas-1`'s master with movas's x264 flags. The source is a decoded crf-16 file, so the ratios are indicative only.

| Segment | Setting | Bytes | x264 time |
|---|---|---|---|
| Detail-heavy S6 | medium crf 16 | 82.2 MB | 13.55 s |
| Detail-heavy S6 | ultrafast crf 10 | 153.9 MB (187%) | 1.46 s |
| Detail-heavy S6 | veryfast crf 13 | 96.7 MB | 3.97 s |
| Low-detail | ultrafast crf 10 | 525% of medium crf 16 | not compared |

- **Level.** On S6 the default runs at about 246 Mbps under a Level 4.0 tag. Medium crf 16, at 131 Mbps, already exceeded that level's cap.

### 3. In-sample tuning: movas-only reruns against frozen arms. UNFAIR-CONDITION. High confidence. Partly disclosed.

- **P8.** movas was rerun 7 times (0.3.0 to 0.3.8). Each build was designed from the previous round's failures on the same film and notes, while every other arm had one round.
  - First cuts went 1/3, 2/3, 0/3, then 3/3 in each of the five later rounds.
  - The phase-8 chain reference was trashed. The 0.3.6 to 0.3.8 chains start from a new reference whose sounds are score rows (including `nudge=385`).
- **P5.** The 0.3.1 rerun's 6/6 is in-sample on three counts: its checks were built from these six plants, its agent was Opus while the phase-5 arms ran Sonnet, and the other arms stayed frozen.
- **P3 and P7.** Seven rerun rounds ran on the same six cards. Remotion ran paired from 0.3.3 on, which is fair. The P3 0.3.2 wall share is unpaired.
- **No cherry-picking.** Every round is reported, failures included.

### 4. Bench-specific content in agent-facing docs. GAMING (low impact). High confidence on the facts.

- **`nudge=385`.** It is the example in `tool/syntax.md:13` and in the compiler error at `tool/movas.ts:472,475`. It is exactly the tricky spec's `s8.riser` offset (frame 2100 plus 385 samples). The feature is general, but the example is the bench's answer.
- **Spark recipe.** `tool/programs.md:46` (float targets, `blendFunc(ONE, ONE)`, a quad per mark, distance to a segment for a round-capped line) is the recipe for the tricky spec's spark layer. It also targets the `sparks` check that failed 3 cuts in 0.3.0 and 0.3.1. After it landed, movas cuts passed 15 of 15. That is a correlation, not a measured effect.
- **CHANGELOG hint.** The 0.3.8 entry names the N6 trap (`s5.bdc`, `s5.tdc`), and the CHANGELOG ships inside every frozen install. The auditor read every 0.3.7 and 0.3.8 P7 movas transcript: none read the CHANGELOG, `docs/bench` or the scorer.

### 5. The default-change numbers have no evidence file in the repo. OVERCLAIM (provenance). High confidence.

- **Missing sweep.** The CHANGELOG cites `REPORT.md` §9 and §10 for the ultrafast crf 10 figures, but neither section contains ultrafast. The sweep lived only in the session scratchpad, with no timing log.
- **A less byte-heavy candidate.** superfast crf 12 from that sweep measures 8.2 MB of video, High profile, SSIM All .999860 and PSNR 63.3 dB. That is above every arm's default quality at 42% of the chosen default's bytes. Its time was not recorded in any file.

### 6. The `--final` quality claim omits chroma. MINOR.

- **Luma is better** than at medium crf 16: PSNR y 58.69 dB against 57.97 dB.
- **Chroma is worse:**
  - PSNR u 60.75 dB against 61.44 dB.
  - PSNR v 62.73 dB against 63.54 dB.
  - SSIM U .999399 against .999469.
- **Bytes.** "A fifth of the bytes" holds for the video stream (22%). The whole file is 31%.

### 7. The Deno module cache gain exists only in the bench. MINOR.

- **Where the gain comes from.** The bench gives every run a fresh `HOME`, so Deno recompiled every module on every run. A normal Mac user has a warm, writable Deno cache. The change equalizes the bench, because the other arms keep warm build caches, so the condition is fair. The 96% share is not a gain users see. The CHANGELOG scopes its 88% figure to sandboxed cold renders.
- **Browser sandbox.** All browser arms ran Chrome with `--no-sandbox` under Seatbelt. Real users keep Chrome's own sandbox, which no run measured.

### 8. Smaller items. MINOR.

- **Rule timing.** The file times of `p4-matched-quality.md` cannot prove that the rule was "recorded before any matched-quality measurement". The rule did not favour movas: crf 18 was not faster than crf 16.
- **README contradicts the brief.** `README.md:36` and `:38` say to use plain `render` only for the file you send. The README also keeps the old 37 s numbers and names no shell build.
- **P7 sandbox.** The P7 Seatbelt profile lets agents read the repo from Bash. This applied to both arms, and the auditor found no agent reading the cards or the scorer.
- **Version label.** The CHANGELOG heading says "0.4.0 (unreleased)", but `v0.4.0` is tagged.

## Checked and cleared

- **No bench detection in code.** `git grep` at v0.4.0 over `tool runtime programs checks movas` for engine and tricky ids, program names, frame constants and file names found only comments and generic warning text. The generic checks use generic thresholds.
- **Frozen copies.** `bench/tools/movas-{0.3.5,0.3.6,0.3.8,0.4.0}` equal their tags.
- **P4 arithmetic.** Every median recomputed from the JSON files matches the docs. For 0.4.0, movas takes 75% of fframes' time and 18% of Remotion's; the noop takes 13% and 4%.
- **0.4.0 quality.** SSIM Y .999988, SSIM All .999971, PSNR 72.38 dB (worst frame 66.45 dB). The claim holds.
- **md5s.**
  - All 9 medium crf-16 renders give `4ac6dfac…`.
  - 0.4.0's three renders give `71a40bf8…`.
  - The other arms' outputs are stable across reps.
- **Delta frames.** The compare reads every word, with no sampling. Purity passes, and the md5 is unchanged. The gain is film-dependent.
- **TCP input.** A real gain for users.
- **Warm-up.** The untimed 0.4.0 render absorbed the shell copy's first launch. The other arms' binaries were already warm. The timed runs were cold.
- **Seatbelt profiles.** Identical between arms apart from the run path.
- **Session-to-session variation.** 0.3.9's share of fframes' time was 137%, 116% and 125% in three sessions. Shares move about ±10 points between sessions.
- **Shell swap.** The DCHECK shell handicapped movas only, so fixing it is fair.
- **P7 0.3.8 table.** It matches the record. Every failure is N6, plus one Remotion N2.
- **P8 0.3.8.** It matches the record. P8 amendments 1 and 4 applied to all arms.

## Verdict per phase

| Phase | Verdict |
|---|---|
| P1 | Real (n=1, a tie). |
| P3 | Real at the original run. The rerun gains are in-sample, so inflated as evidence. |
| P4 noop, N1, N3 | Real: the chunk cache. |
| P4 full redraw at 0.4.0 | Inflated. The win needs the iterate-mode default (522% of fframes' bitrate, Baseline). At the ship setting movas took 89% of fframes' time and at the old default 105 to 110%: both ties under the bench's rule. |
| P5 | The original 4/6 is real. The 0.3.1 rerun's 6/6 is inflated. |
| P7 | Real. The 0.3.8 ties are in-sample. |
| P8 | The original is real. The reruns are inflated, with a gamed element. 0.4.0's default would fail P8's format gate. |

## Parent-session triage (2026-11-29)

- **Finding 1.** Eduardo ruled the default himself in the session ("Default." for ultrafast crf 10 as the default, with veryfast crf 13 as the suggested setting for final renders), after the measured sweep. The process part is answered. The substance stands: P4 times the iterate mode, and the 75% share is not comparable to the other arms' shipping encodes. At the ship setting, movas's 89% is a tie under the 80–120% rule.
- **Finding 2.** Confirmed: the default writes Constrained Baseline, and `score.py:312` gates on High.
- **Finding 4.** Confirmed: `nudge=385` is in `tool/syntax.md:13` and `tool/movas.ts:472,475`.
- **Finding 5.** Confirmed: the ultrafast and superfast sweep was not in the repo. Its numbers, from the session log, are now in `docs/perf-gap/REPORT.md` §11.
- **Finding 8, rule timing.** In the session, the rule file was written before the measuring agent started. That agent later rewrote the file's Status line, which explains the file times.
