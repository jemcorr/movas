# Agent prompts

Each file holds one complete first-spawn prompt between the lines `=====PROMPT BEGIN=====` and `=====PROMPT END=====`. The driver sends that text and nothing else, after it replaces `{{TASK}}`, `{{WALL_CAP_MIN}}` and `{{OUTPUT_CAP}}`. No agent gets a second instruction, except the follow-up F1, which is a resume by design.

Within one block type the prompt is the same on every arm once the section "Your tool" is removed. `check_prompts.py` (S22) tests that and prints the hashes that go into each run record.

| File | Launched for | Model and effort |
|---|---|---|
| `a-first-cut-<arm>.md` | Block A, 3 runs per arm | Opus, high |
| `b-port-<arm>.md` | Block B, each porting session | Opus, high |
| `note-<arm>.md` | Blocks C, D and E, 3 runs per note per arm | Sonnet, low. Opus, high for the second N7 cell |
| `f-follow-up-<arm>.md` | Block F, a resume of each N1 session | Sonnet, low |
| `j-flex-<arm>.md` | Block J, 3 runs per task per arm | Sonnet, low |
| `build-S<nn>-<name>.md` | One script of `harness.md` section 7 | Haiku-class |

Arms: remotion, movas, hyperframes, givemotion, fframes, framefields. Kinetograph has no agent.

`docs/bench/steal-rerun.md` holds the one remaining prompt.
