# Checks

movas checks a film from three sides: the score (timing and rules), the display lists (what each frame draws), and the encoded file (pixels and sound). This page lists every check, what its verdict means, and what no check proves. How the plan pass and the cache work is in [architecture.md](architecture.md).

| Command | Reads | When to run | Starts the browser |
|---|---|---|---|
| `check` | the score | after every edit | no |
| `do` | score, display lists, programs | to make a note, or after a hand edit | yes |
| `report` | display lists | to list on-screen defects against the last save | yes |
| `look` | rendered stills | to see a frame or a range | yes |
| `verify` | an encoded file | after a render | no |
| `film` | score, display lists, the last preview | after a cut, for review | yes, once per plan |
| `purity` | raw frames from fresh pages | after an edit in `programs/` or `runtime/` | yes |
| `doctor` | every file the render needs | after setup, and when a render changes for no visible reason | no |
| `leak`, `test-rules`, `test-ops` | the install or the film's tests | when the tool or a film's tests change | `test-rules`: no |

Exit codes: `check` exits 1 on an error. `do` exits 0 on DONE and 1 on NOT DONE or DONE WITH NEW DEFECTS. `verify`, `purity` and `doctor` exit 1 on a defect. `film` exits 2 on a bad rule line. `report` exits 1 only when its plan pass cannot run. It does not signal defects in its exit code: read its output.

## `check`

`./movas check` compiles the score in about 20 ms. It runs the score rules in `film/rules.movas`, parses `film/meaning.txt` and the packs it names, and fails (`media.missing`) on a music bed, sound, clip or asset file it cannot find. It prints errors, then only the warnings the last saved version does not have, then what moved since that version. `--full` prints every problem.

`check` checks timing only. It catches reading-floor violations that stills cannot show, and it lists events that left the kick. It does not draw a frame, so it does not see layout, margins or motion.

## `do` and its verdicts

`./movas do` makes the common edits and checks them. Verb forms: `do <scene>.<id> "words"`, `hold=+2b`, `key=value` (`at=@x+1b` sets the time), `do insert <scene>.<id> "words"`, `do remove <scene>.<id>`. Plain `./movas do` checks every change since the last save, including hand edits in `film/` and `film/programs/`.

A verb `do` compares picture hashes before and after. It refuses an edit that changes no frame, a retime whose drawn text does not move, and group markup on a line that has no word groups. Program code is not in those hashes, so the refusal does not apply to an edit that also writes a program.

The first line of the output is the verdict:

- `DONE`: the edit landed with no new defects. `do` saves this version, so the next `do` reports only its own change. With new warnings, it says so and leaves the save to `./movas save`.
- `DONE WITH NEW DEFECTS`: the edit landed, and the plan pass found new defects, a new validated meaning-rule miss, or a purity failure. The version is not saved.
- `NOT DONE: <reason>`: a verb `do` rolls its edit back. Plain `do` does not touch hand edits. Typical reasons: the edit does not compile, it changes no frame, the reference matches more than one line, or the plan pass did not run.

The block after the verdict lists, when they apply: the split chosen and the one not taken, time changes, film length and events that leave the kick, sound rows that moved against their cause, texts that moved with unchanged words, added events, the meaning-rule delta (`meaning rules: N new, N new unvalidated, N gone, N known`), motion lines, and a `not checked:` line. After a program-only edit, a `picture:` line lists the frames whose display lists changed. That count is a lower bound: what a program bakes into an image or draws in GL is not in the hashes.

Rules marked "set on one film" in `tool/packs/craft.meaning` print as `warn (unvalidated)`. They do not change the verdict.

Undo:

- `./movas undo` goes back one saved version each time, programs included. With unsaved work, it saves that work first and returns to the last saved version.
- `./movas do undo` undoes only the last `do` edit, including the program literals that `do` shifted.

`./movas do <scene>.<id> --why` lists the ranked choices for a line and their costs, and changes nothing unless `--take=` picks one.

## `report`

`./movas report` runs a plan pass with no pixels and compares on-screen defects with the last saved version: `N new defects, N gone, N known`, then the same for warnings. It lists texts whose content, visible time or size changed. It flags edge margins and overlaps that `check` cannot see. `--full` prints every defect, warning and text.

## `look`

- `./movas look <scene>.<id>` renders the frame where the event has landed. `<event>+0f` is its first frame. A plain number is that frame of the film.
- `./movas look <a>..<b>` puts 6 frames of the range on one sheet (`--n=` from 2 to 12), for about the cost of one frame.
- `./movas look --sheet <frames...>` puts up to 24 frames, events or scenes on one sheet.

One frame cannot show motion. Use a sheet to see which way something moved.

## `verify`

`./movas verify [--file=] [--preview] [--ranges=a-b,...]` checks one encoded file against the film:

1. Source version: a warning when the manifest names a source other than the working tree.
2. Frame count against the film. A mismatch is a defect.
3. Text stability: jitter and snaps in each punch window, between land and floor. A film with no punch windows prints `text stability: not checked`.
4. Flashes: the general WCAG 2.3.1 limit of 3 per second. Red flashes are not checked.

Without `--file`, it reads the last master, or the last preview with `--preview`. It needs `MOVAS_CHECKS`.

## `film`

`./movas film` prints the cut as text, with no model: flags, outline, drawn-against-declared facts, motion, sound and a ledger of claims. `--section=` picks sections. `--file=` names the encoded file; the default is the last preview. `--nofile` skips the pixel and sound pass. It evaluates the meaning rules in full: craft, packs and the film's own lines (`./movas help rules`).

`film` is a post-cut review step. The owner's ruling: it never goes in a note's brief and is not part of the note loop.

Measured limits, from earlier builds: on a small note its output cost 4 to 8k tokens. Its motion section false-fired on 6 of 11 good scenes and missed a real wall jitter. Its catches came from drawn-against-declared facts and the chat ledger: it caught bad chat bubbles and a mislabel 6 of 6, where frame-only review caught 0 to 1 of 3.

## `purity`

The chunk cache serves a frame drawn in one render to every later render. That is safe only when a frame's pixels depend on its display list alone, not on what the page drew before (GL state, a bake, an image load).

`./movas purity` renders the whole film once, in order, as the reference. Then it starts one fresh page per scene. Each page draws its scene's first chunk first, then a seeded random share of the other chunks in random order. Every chunk is drawn once more, after a history the forward order never gives it. The check compares raw-frame hashes, taken before any encoder, at `--scale` (default 0.5), `--jobs` renders at a time (default 3).

- Noise rule: renders differ a little from run to run. A scene with at most `--noise` differing frames (default 2) passes as noise. A state leak shows as a run of frames: the leak this check was written for differed in 462 of 465 frames.
- A sparse nondeterminism (one frame now and then) can pass as noise.
- `--seed` fixes the split and order. A leak that only some orders show can pass one run and fail the next.
- `--scenes=` starts fresh pages only at those scenes. A PASS is remembered by a key over every input that can change a pixel; `--again` runs anyway.

When `do` runs it: after an edit in `film/programs/`, the next `do` (verb or plain) runs purity itself and prints `PASS purity` or `FAIL purity` in its verdict. A FAIL makes the verdict DONE WITH NEW DEFECTS. If the film's last purity run took over a minute, `do` asks you to run `./movas purity` instead. `--nopurity` skips it. After an edit in the install's `programs/` or `runtime/`, run `./movas purity` yourself.

Programs cannot call `Math.random`, `Date.now`, `performance.now`, `new Date()` with no time, `crypto.getRandomValues` or `crypto.randomUUID` inside frames: they throw. That blocks the common clocks and random sources. It does not prove a program pure. `purity` is the determinism check.

## Motion check

The plan pass tracks the boxes of drawn elements and reports two kinds of defect:

- `motion.step`: an element on a steady path (velocity within 1.5 px for 2 frames before and 2 after) is 10 px or more off that path in one frame, or 4 px or more on a still path (0.5 px a frame or less on both sides).
- `motion.spike`: an element leaves its path for one frame, 10 px or more off the midpoint of its neighbours.

Both count only while the element's centre is in frame at opacity 0.5 or more. Scene starts close all tracks. The check runs only on scenes whose picture changed. `do` and `report` print new keys against the last save, with the program that draws the element.

A GL program is one image to this check. To have it check what moves inside, the program gives a `track(params)` hook beside `draw` or `texture` (`./movas help gl`). Without the hook, `do` prints `motion inside <program> not checked`.

The accepted detection limit: the check misses steps under about 10 px on paths that drift just over 0.5 px a frame, because that is the cutoff between still and steady paths. It also misses steps hidden inside fast camera moves. In its pre-registered gate, a planted wall defect was caught on 4 of 6 frames, and the gate failed on that clause. The owner kept the check and ruled the misses a detection limit. A looser still bound added 8 false events on the approved film. The thresholds were set on one film. Detail: `docs/motion/gate-motion.md` and `docs/motion/fix-motion-gates.md`.

## `doctor`, `leak`, `test-rules`, `test-ops`

- `./movas doctor --freeze` writes `runtime.lock.json`: a hash of every file the render needs, with film paths relative to the film and public folder. It also clones those files into `.work/store`. `./movas doctor` prints one line per changed or missing file, with its fix. `./movas doctor --restore` puts them back from the store. It skips `.DS_Store` and `.deno`.
- `./movas leak` fails when `tool/`, `runtime/` or `programs/` name a machine path. `--self-test` proves it fires on a planted path. It checks machine paths only, not film-specific words.
- `./movas test-rules` runs the rule tests on the films in `fixtures/`. It needs `MOVAS_PUBLIC` with `fonts/` and `sfx/`.
- `./movas test-ops` runs a film's own tests from `film/tools/test_ops.ts`, if the film has them.

## What the checks do not prove

- No check hears sound. The mix is checked for clipping and for sounds off their cue, and `film` reports loudness and sync figures. Stream statistics prove that a track exists, not that it sounds right. Only a person has checked sound.
- No check sees motion beyond steps and spikes. Easing, speed, pacing, slow jitter, pops, flicker, shader-side defects and unhooked GL content are not checked. `do` says so on every run: `not checked: sound, motion other than steps and spikes, how it reads to a person`.
- Words drawn inside images or programs are not checked unless the program declares them with a `words` op. `do` says how many score texts no text op draws.
- Frame-only review cannot sign off on a cut. Judges that read still frames passed cuts the director later scrapped. They cannot see motion, sound, pacing or meaning.
- An agent's own "done" is not proof. On three creative notes at Sonnet low effort on the prototype that became movas, 5 of 9 movas reports were true, against 8 of 9 for Remotion. In a later round of 108 small-note runs on movas (2026-11-25), all 4 failed runs reported DONE, on both tools. Read the frame or the sheet yourself.
- Planted defects: in the first planted-defect phase (2026-11-24, one Sonnet agent, six plants, one run each), movas's documented checks caught 4 of 6. They missed a sound 4 frames late and 10 black frames. A rerun on 0.3.1 caught 6 of 6, but that result is in-sample: its two new checks (sound offset, blank spans) were built from those six plants, its agent was Opus while the original ran Sonnet, and the other tools' rows were not rerun. No measured catch rate exists for those two checks on new plants. The comparison with other tools is in [benchmarks.md](benchmarks.md).
- Renders are not fully byte-deterministic. With the same settings on one machine, a render is usually the same bytes. A frame or two can differ between runs, and output bytes depend on the x264 thread count.
