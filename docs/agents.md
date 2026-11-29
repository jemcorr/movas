# Driving movas with an agent

movas is built for an AI agent to edit a film from a director's note, and for the tool, not the agent, to say whether the edit landed. This page covers what to give the agent, the note loop, and what the measurements say about models and effort. The checks themselves are in [checks.md](checks.md). Cost comparisons with other tools are in [benchmarks.md](benchmarks.md).

## The entry point

Give the agent the note and one command: `./movas brief`. Nothing else about the tool goes in its brief.

- `./movas brief` prints the agent page (`tool/brief_short.md`), the pages of any format pack the film uses, the scene list, and the film map.
- The film map lists every score text (up to 160) with its id, verb, first frame, `file:line` and the program lines that name it. An agent finds what a note names from the map instead of searching the score.
- `./movas brief <scene>` prints the agent page, that scene's file and the director's decisions in `film/direction.log` that touch it. A note that reverses one of those decisions needs the director's confirmation, and the agent must say so in its report.
- `./movas help` prints the score syntax. `./movas help programs`, `./movas help gl` and `./movas help rules` cover programs, the GL contract and a film's rules.

The default page is kept small on purpose. In a test of three brief layouts (Sonnet low effort, n=3 per arm per note, on an earlier build), all arms were correct 6 of 6 and their peak tokens differed by less than the run-to-run spread. The smallest page won, and the syntax reference moved to `help`. It costs one `help` call on a note that needs syntax.

## The note loop

1. Read `./movas brief`, or `./movas brief <scene>` for the scene the note names.
2. Make the edit with a verb `do`: `./movas do <scene>.<id> "new words"`, `hold=+2b`, `key=value`, `do insert <scene>.<id> "words"` or `do remove <scene>.<id>`.
3. Read the verdict. A verb `do` checks its own edit. Do not run plain `./movas do` after it.
4. If `do` says NOT DONE or says to edit by hand, or the note needs a program, edit the file by hand. Then run plain `./movas do`, which gives the verdict for every change since the last save.
5. Read the frame or sheet that `do` prints. Use `./movas look <a>..<b>` for any other range. One frame cannot show motion.
6. If the result is wrong, run `./movas do undo` to undo the last `do`, or `./movas undo` to go back one saved version, programs included.
7. Report what `do` printed: what it did, the alternative it names, and what it did not check.

Notes on the loop:

- `do` picks word groups, times and panel values by a fixed policy, and keeps later events and repeated words in sync. The reason: on the prototype that became movas, decisions the tool could make took 34k to 53k of 76k to 87k tokens on small notes. The agent does not need to redo `do`'s arithmetic or read `tool/`.
- Give plain words. Write ` / ` or `*` only when the director names the word groups, on a punch or dock line. When the groups are separate lines, run `do` on each line.
- After an edit in `film/programs/`, the next `do` runs `purity` itself. The agent runs `./movas purity` only when `do` asks for it.
- On macOS, prefer a file-edit tool to `sed` for hand edits. BSD `sed -i` needs an empty suffix, and `\n` in its replacement is not a newline.
- Add `--preview` to `do` only when a video file is needed. It renders the whole film at half size, and the first one redraws every frame.
- When a longer line pushes later events off the kick, there are two ways out: take the time from inside the scene, or hold the line for whole bars. The choice belongs to the director, so the agent names its cost in the report.
- `./movas film` is not part of the loop. It is a post-cut review step and never goes in a note's brief.

## What to put in the agent's brief

A note that leaves a choice open makes parallel runs diverge. They then measure the note, not the tool. Pin every underspecified part:

- The exact word-group split, if the note changes a headline.
- The element id, from the film map. Name the scene when two elements share a description. In one motion-check test, the note "run the tile wall 3 seconds longer" in a film with two walls made one of three runs in one arm edit the wrong wall.
- The allowed lever: words, a hold, a key, or a program edit.
- Every locked decision: what must not move, which labels stay, whether the film may get longer.

An example brief for a small note, with invented ids:

```
You edit a movas film in this folder. Start with ./movas brief s02.

Note from the director: the s02 headline should read "Ship it / *today*."
- Element: s02.title (punch). Two word groups, split exactly as written.
- Lever: words only. Do not edit programs.
- Locked: s02.cta keeps its time; the film may get longer only if the
  headline's reading floor needs it. If events leave the kick, do not fix
  that yourself: name them and their cost in your report.
Report the do verdict and the frame path it printed.
```

The brief names the scene, the id, the split, the lever and what is locked. It does not explain the tool: `./movas brief` does that.

Put the whole assignment in the first message. Two-step launches ("get ready, then wait for the note") failed for more than 30 agents, and low-effort agents refused resumed tasks in 9 of 12 runs.

Do not take the agent's "done" as proof. Read the frame or the sheet yourself. The measured figures are in [checks.md](checks.md#what-the-checks-do-not-prove).

## Models and effort

- Match model and effort on both arms before any comparison. Effort moved the numbers more than the tool did.
- On earlier builds, low effort cut output tokens to about 4% of the unset-effort figure on the prototype that became movas, and to 7 to 13% on Remotion.
- On cold notes on earlier builds, model output was 80 to 97% of wall time. Seconds per turn fit 1.99 + 4.25 × (output tokens in thousands), R² 0.982. Output tokens, not tool time, set the wall time of a typical note.
- Recommended by the owner: Sonnet at low effort for notes on an existing cut, and Opus at high or xhigh effort for a first cut, where quality matters more than time. The lean study's first-cut phases ran Opus at high effort.
- The tool's own time can dominate when a slow check runs often. In one round, `purity` accounted for the whole wall-time gap to Remotion on notes that edited programs. Since 0.3.6, `do` runs it itself after a program edit, beside its other checks, which saves the agent a command.

## Keep the interfaces agents already know

The owner's ruling: "better to be a bit slower than lose time in a new, unknown interface." Programs draw with the browser's Canvas 2D, WebGL2, three.js, and HTML and CSS through the `html` op. Agents already know these. A renderer that drops Canvas 2D and three.js counts as a net loss even if it is faster. For this reason, browserless and native-compositor renderers are parked, although a browserless tool beat movas on full-redraw time (see [benchmarks.md](benchmarks.md) and [performance.md](performance.md)).

## A general tool

movas is a general video tool. The owner's ruling: nothing specific to one film or product goes in the tool.

- Film rules live in the film folder: `film/rules.movas` (score rules), `film/meaning.txt` and `film/packs/` (meaning rules and product truth), `film/programs/` (the film's own programs), `film/direction.log` (decisions).
- Checks compose from generic primitives. A format such as the phone chat is a pack that a film opts into with `use chat`.
- Examples in agent-facing pages must not reuse a benchmark film's values or ids. An audit found such examples, and 0.4.1 removed them.
- `./movas leak` fails only on machine paths in `tool/`, `runtime/` and `programs/`. No check enforces the absence of film-specific words; that rule is kept by review.

## Permissions

The launcher runs the CLI with Deno permissions limited to reading files, writing in the film folder and its work folder, running subprocesses, and network access to 127.0.0.1 only. The renderer runs with write access to the work folder only. The brief tells agents that the tool reads its pinned renderer, fonts and media from its own config, so they do not need to check or approve that access. In a sandbox that cannot write the user's Deno cache, run `./movas warm` once in the install first.
