# movas 0.5.x reruns (2026-11-29)

All results here are in-sample: 0.5.0 was built from the failures of earlier rounds on these same films and notes. The other arms keep their frozen builds. Shares are of Remotion's median in the same batch; 80 to 120% is a tie.

## What changed in the tool

0.5.0 came from an analysis of the README rows where movas was not first:

- formulas in score text (`{= expr }`);
- `do` ends DONE WITH UNCONFIRMED MOVES and saves nothing when a text moved that the edit did not name;
- slow purity runs once in the foreground;
- media resolve under `film/`;
- `look a b c` makes one sheet;
- `help gl` prints `drawTextLine`;
- a brief about 40% shorter.

0.5.1 and 0.5.2 fixed two faults of 0.5.0 that the bench found. Each fix is listed below with what it voided.

## Harness change

Every earlier movas run started Claude Code with analytics on and two extra plugins. Each other arm's `templates/<arm>/env.sh` turned telemetry off, and movas had no such file. From 0.5.0 movas has one, with the same variables as Remotion's.

This lowers movas's wall time against earlier rounds. It does not change any other arm.

## Faults found and runs set aside

| Build | Fault | Runs affected | What was done |
|---|---|---|---|
| 0.5.0 | The formula example in `./movas help` was N6's expected text. All 9 movas N6 runs read `help` | P7 0.5.0, movas N6 (9 runs) | Not counted. 0.5.1 uses a neutral example. `bench/lean/answer_leak.py` now checks every frozen copy for card answers before a batch |
| 0.5.1 | The shorter brief dropped the macOS `sed -i ''` note. Every movas N6 Sonnet run lost a turn to a failed `sed -i` | P7 N6 on 0.5.1 (18 runs, both arms); P8 on 0.5.1, stopped about 1 minute in (VOID) | 0.5.2 restores the note. `bench/lean/brief_gate.py` now fails a release whose brief drops a registered phrase |

The README uses only 0.5.2 for P4, P7 and P8, and 0.5.0 for P5, which does not read the brief.

## P4: renders (no agent)

movas 0.5.2 `--final`, fframes and Remotion. Paired session, one render at a time, arm order rotated, n=3 (`bench/lean/p4r052.py`).

| Arm | Full render, median (runs) | Nothing changed, median |
|---|---|---|
| movas 0.5.2 | 5.44 s (5.39, 5.44, 5.47) | 0.72 s |
| fframes | 6.07 s (6.89, 6.07, 6.05) | 5.81 s |
| Remotion | 24.43 s (28.23, 24.43, 24.32) | 18.96 s |

movas's full render is 90% of fframes', a tie.

## P5: planted defects

movas 0.5.0, Sonnet, the original brief with paths changed (`bench/lean/P5-BRIEF-v050.md`), judged by a separate agent with the original rule.

Result: 5 of 6 caught.

- **Caught:** d1 overflow, d3 clip, d4 snap and d5 black, each by `report` as a new defect. d6 early leave, by `film` and `report` as an unvalidated warning.
- **Missed:** d2, a sound 4 frames late. The agent planted it as a free `sfx` row instead of an offset on the cue. The late-sound check reads only sounds attached to a cue.
- **Noise on the clean film:** `report` keeps 2 known defects and 23 known warnings. Every other check prints nothing new. The original round's `report` kept 84 known defects.

## P7: cheap small notes

movas 0.5.2 and Remotion in one shuffled batch (seed 520 + rep), 6 at a time, 108 runs (`bench/lean/cheap052.sh`).

| Setting | Arm | Correct | $ | Output tokens | Wall | Shares (movas of Remotion) |
|---|---|---|---|---|---|---|
| Sonnet low | Remotion | 18/18 | 0.0976 | 1,691 | 30 s | |
| | movas | 18/18 | 0.1011 | 1,208 | 27 s | $ 104% tie, output 71%, wall 90% tie |
| Haiku medium | Remotion | 16/18 | 0.0134 | 4,561 | 48 s | |
| | movas | 17/18 | 0.0121 | 4,260 | 43.5 s | $ 90%, output 93%, wall 91%: all ties |
| Haiku low | Remotion | 15/18 | 0.0123 | 4,030 | 42.5 s | |
| | movas | 17/18 | 0.0096 | 3,258 | 37.5 s | $ 78%, output 81% tie, wall 88% tie |

Every failure on either arm is N6, the BDC label moving. The same Remotion build took 43.5 s at Sonnet low in the 0.5.0 batch earlier the same day: compare wall time only within a batch.

## P8: the harder film

movas 0.5.2. First cuts and chains ran at the same time (`bench/tricky/v052.sh`); the chains start from the fixed 0.3.6 reference. The other arms are from the original round (2026-11-27).

- **First cuts:** 3 of 3 pass. Their costs were $5.40, $4.26 and $4.66, median $4.66, which is 107% of Remotion's $4.35, a tie.
- **Chains:** 14 of 18 notes correct, at $0.28 per correct note (0.4.1: 14 of 18 at $0.32). Revideo leads with 15 of 18 at $0.26, which is 109%, a tie on dollars.
  - C6 failed in all 3 chains: its strings and caption colour. Revideo also passed 0 of 3 on C6.
  - C2 failed in 1 chain: the iris.
  - No general tool change was found for either miss (`bench/notfirst-analysis.md`).
- **Wall time:** sessions ran under heavy load (load average 64 to 80 while P7 was scored). Wall time is not compared.
