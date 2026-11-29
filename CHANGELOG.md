# Changelog

movas follows [Semantic Versioning](https://semver.org/). The version lives in `VERSION`; `./movas version` prints it, and every render manifest records it as `movas`.

While the version is 0.x, a minor bump may break the score syntax, the CLI or the render output; a patch bump does not. From 1.0.0, a breaking change needs a major bump.

## 0.5.2 (2026-11-29)

### Fixed

- The brief again gives the macOS `sed -i` form and says that `do` ends with a report you can send. 0.5.0's shorter brief had dropped both, and agents lost a turn to a failed `sed -i`.

## 0.5.1 (2026-11-29)

### Fixed

- The formula example in `./movas help` and in this changelog no longer reuses a value from a bench film's note.

## 0.5.0 (2026-11-29)

### Added

- A quoted text may hold `{= expr }`. The compiler writes in its value, so a derived number is never typed by hand: `text share "Share: {= round(100*3/7) }%"` shows `Share: 43%`. A broken formula is a `text.formula` error.

### Changed

- `do` ends DONE WITH UNCONFIRMED MOVES when a text moved that the edit did not name, and does not save that version. `./movas do --moves=<ids>` confirms the named moves; the edited line's own texts are confirmed already. Before, the move was an info line and the version was saved.
- When `do` adds a line, it also gives the new line's time as a beat offset from the line before, `@<prev>+<n>b`.
- When `do` asks for `./movas purity` on a slow film, it and the brief say to run it once in the foreground with a 10-minute timeout, not in the background.
- Media files also resolve under the film's `film/` folder, after the public folder and the film folder.
- `./movas look` with two or more frames and no range puts them on one sheet, as `--sheet` does.
- `./movas help gl` prints the `drawTextLine` signature.
- The film map names each program file once per row: `a.js:12,40`.
- The brief is about 40% shorter (3.8k characters, from 6.5k). The encoder options and font loading moved to `./movas help`.

### Fixed

- The meaning-rule delta now scans the saved version with that version's own programs, as the picture baseline does.

## 0.4.2 (2026-11-29)

### Changed

- The brief gives the first `do --preview` as about 4 s on a 60 s film (measured 3.9 s cold, 0.9 s warm), not about 20 s.

### Fixed

- The chunk cache key includes the headless shell's and ffmpeg's version lines. Before, a new shell or ffmpeg build kept serving chunks drawn or encoded by the old one. Every cached chunk misses once.
- The audio cache and the clip decode cache are keyed by each clip's content (SHA-256) instead of its size, so a clip replaced by another of the same size is mixed again. Every cached mix and decoded clip misses once.
- `./movas help gl` prints the GL program contract outside a film folder; it used to fail while loading the film.
- `do` and `report` no longer report changes that only a new movas build made. Saved picture hashes, text rest boxes and known issues now record the build that made them (VERSION, the install's programs, runtime and tool, the fonts and the shell's version line). One saved by another build, or with no build recorded, is re-derived from the saved version under this build, with that version's own programs, then kept: the first do after an upgrade costs one more plan pass and prints a note. Before, a film saved under 0.3.8 showed 198 of 1800 frames changed on a plain `do` with no edit. The plan cache key now holds the shell's version line too, so every cached plan misses once.

## 0.4.1 (2026-11-29)

### Changed

- Examples in the syntax help, the compiler's `nudge=` error, the GL precision notes and this changelog no longer reuse values and ids from the bench films.
- The brief gives `--final` as about 1 to 2 s slower than the default on a 60 s film.

## 0.4.0 (2026-11-29)

### Changed

- **Default master encode:** the default is now x264 `ultrafast` crf 10, replacing `medium` crf 16. On the bench film (1,800 frames, 1080x1920), a full render took 4.0 s against 5.6 to 6.2 s unsandboxed. Quality rose from SSIM Y .999867 and PSNR 59.0 dB to .999988 and 72.4 dB, measured against a lossless render. The video stream grew from 3.4 to 19.7 MB, and the profile changed from H.264 High to Constrained Baseline (no CABAC, no B-frames): use `--final` where a High-profile or smaller file is required. Every master's bytes change, and old cache entries no longer match. Measurements: `docs/perf-gap/REPORT.md` sections 9 to 11.
- **Renderer:** the pinned headless shell is now the release Chrome for Testing 149.0.7827.155, replacing the 157.0.8080.0 DCHECK build. Readback in a full render fell from about 5.0 s to 0.55 s. The output bytes are the same, and purity passes.
- **Encoder input:** the encoders read frames from a loopback TCP socket instead of stdin.
- **Frame transfer:** the page sends only the 16 KB blocks of a frame that changed, and Deno rebuilds each frame whole. Output bytes are unchanged, and purity passes.
- **Module cache:** the install keeps its own Deno module cache in `<install>/.deno`. Fill it once with `./movas warm`. doctor skips that folder.
- Together, the last three changes bring a sandboxed cold full render to 88% of 0.3.9's time. Most of the module-cache share comes from the sandbox's fresh `HOME`, which made Deno recompile every module on every run; a user with a warm Deno cache sees little of it.

### Added

- **`render --final`:** x264 `veryfast` crf 13, for the file you ship. It writes H.264 High. Its video stream is about a fifth (22%) of the default's; the whole file, audio included, is 31%. Luma quality (SSIM Y .999889, PSNR Y 58.7 dB) is above the old medium crf 16 default (.999867, 58.0 dB). Chroma is slightly below it: PSNR U 60.8 against 61.4 dB, PSNR V 62.7 against 63.5 dB, SSIM All .000006 lower. It takes about 1 s longer on a 60 s film. Cache entries are kept per encoder setting, so the first `--final` render redraws every frame.

## 0.3.8 (2026-11-28)

### Added

- `do` lists texts that rest somewhere new while their words are unchanged (`texts moved (words unchanged): <scene>.<id> x -147 px`). The plan pass records each text's box on the first frame it shows whole, and the saved version keeps those boxes. In the 0.3.7 cheap-notes round, all 4 failing movas runs had moved a label that the note keeps in place, and nothing they read named it. Replayed on all 54 movas runs of that round, the line prints on those 4 and on none of the 50 passing runs.

### Changed

- A verb `do` on a tree that is the saved version takes the before picture from that save, not from a plan pass: one browser launch, not two. A text note's `do` goes from 3.1 to 1.5 s on an idle machine.

## 0.3.7 (2026-11-28)

### Added

- `do` lists the sound rows an edit moved against their cause, grouped by file and shift (`sounds: 23 rows move against their cause: hit.wav x8 f900-930 +15f, ...`). Before, its length line counted only score events, so a hand edit that shifted every sound row after a frame showed no sound at all. In the 0.3.6 tricky chains, a C5 agent moved 8 sounds the note keeps in place, and nothing it read named them.

### Changed

- The brief says what `do --preview` costs (a half-size render of the whole film) and to add it only when a video file is needed: 2 of 54 agents in the 0.3.6 cheap-notes round added it to a text note, which took their `do` from about 3 s to 23 s.

## 0.3.6 (2026-11-28)

Added
- A bare `./movas brief` ends with a map of the film: each scene with its frames, and each event with its frame, its `file:line`, its text and the program line that names it, so an agent finds what a note names without searching the score.
- After an edit in `film/programs/`, the next `do`, verb or plain, runs the purity check itself, beside its own checks, and prints its `PASS purity` or `FAIL purity` line; a FAIL makes the verdict DONE WITH NEW DEFECTS and keeps the version from being saved. On the engine film this took 6.6 s against 8.3 s for `do` and `purity` run one after the other, and it saves the agent a command. A film whose last purity run took over a minute still asks for `./movas purity`; `--nopurity` skips it.
- A hand `do` prints a `picture:` line, the frames whose display lists changed against the last saved version, program edits included, and, when no score event changed, a sheet of six frames from the first changed range. After a program edit the count is a lower bound, and the line says so: what a program bakes into an image or draws in GL is not in the hashes. Each save keeps its picture hashes in `.movas/saved-picture.json` for this.

Changed
- `./movas do <ref> --why --take=X` applies the option it takes as the verb `do` would (`at=`, `out=` and the panel keys), with that `do`'s checks, frame-literal shift in programs, purity, frame, verdict and save. It used to write the score line and print a compile count only, so a line a program draws from its own frame did not move on screen.
- A verb `do` that shifts a program's frame literal draws its still in the same browser as the re-check, instead of in a launch of its own after it: three browser launches instead of four (4.1 s to 3.7 s on a cold plan, engine film).
- The frame literals a verb `do` shifts in a program do not start the purity check by themselves; programs edited by hand before the `do` still do.
- The brief no longer tells an agent to run plain `./movas do` after a verb `do`, which already gives the verdict. In the 0.3.5 notes round, 9 of 54 movas runs spent a command on that plain `do` with nothing left to check.

## 0.3.5 (2026-11-28)

Changed
- A verb `do` that retimes a line a program draws from a frame literal of its own (`if (F >= 450)`) now gives that literal the same shift as the score (450 to 420) and re-checks, instead of refusing with "make the score edit by hand". It prints a `program:` line naming the file, line and values; `do undo` puts back both files. It does this only when every such line names one literal that occurs once on its line, and refuses as before otherwise.
- `bed:` lines no longer keep a hand `do` from saving its version. A note that changes the bed on purpose left the next note's `do` reporting the previous note's changes as its own.
- A `new:` line from `do` says when the same rule already stands as known issues elsewhere, how many, how many carry the same value, and which (`new: min.text <scene>.<id>: largest 34.0 px, rule 48 (23 known min.text issues already stand, 6 with the same value: <scene>.<id>, ...)`), so an element made like its siblings reads as that.

## 0.3.4 (2026-11-28)

Added
- A hand `do` that changes a bed the film builds itself (a music file inside `film/`) compares it with the saved bed in 512-sample blocks, each moved as the score events around it moved, and prints a `bed:` line for each place where the sound is not there: a cue baked into the bed that stayed behind names its event, where it should be and where it is. Stretches between events that moved apart are not compared. Such a `do` is not saved until the lines are resolved or `./movas save` accepts them. A `do` that moves events while such a bed is unchanged says so.
- A `do` refused for `*` or ` / ` markup on a text line prints the program lines that draw those ids, so the colour each is drawn in can be read there.
- The brief says to prefer a file-edit tool to `sed` for hand edits, and how macOS `sed -i` differs.

Changed
- `do` is about 40% faster at idle (a verb edit of one line: 2.6 s to 1.5 s on the engine film). The plan pass also writes the scan the meaning rules read, so `do` and `report` launch the browser once for both, and the still `do` shows is drawn beside the checks instead of after them (after a panel fit, on a line in a panel, it still waits for the final tree). Every plan in the plan cache misses once, since the tool is part of its key.

## 0.3.3 (2026-11-27)

Added
- `do` prints an `added:` line for each event the edit adds: its frame and time, and how far it lands after the event before it in its scene, in beats and seconds. A time written in frames by hand (`@start+330f`) where the note counted beats shows as the wrong beat count.

## 0.3.2 (2026-11-27)

Added
- Text a program draws across the left or right edge of its 2D canvas prints a `page log: text:` warning with its alignment, anchor and span (at most 8, one per anchor). The compositor's own canvases are not audited, and text across the top or bottom edge is not warned, as scrolling text crosses those on purpose.
- The first `globalCompositeOperation = "lighter"` on a program's 2D canvas prints a `page log: canvas:` note: canvas adds in 8 bits and clips at white, so a later blur or bloom reads clipped light.
- `help gl` says where precision is lost (RGBA8 framebuffer and canvases) and how to keep values above 1 in a float target.
- `sfx file @t nudge=200` (samples at 48 kHz) or `nudge=-2.5ms` starts a sound less than a frame from its score time, in the mix only, so a sample-exact cue no longer needs a hand-built premix.
- `render` prints `progress:` lines on stderr as it goes: how many frames it will draw and how many chunks come from the cache, then the frames drawn every 10 s. They show when the output is redirected.
- `purity` says up front that it takes a little longer than one full render, and how long the last run took.
- A plain `do` says when `film/` is unchanged since the last saved version, so a hand edit that did not land (a failed `sed`) is not read as checked.

## 0.3.1 (2026-11-27)

Fixed
- 0.3.0's coverage line ("K of M score texts are drawn by no text op") counted every score text as unchecked: it read the plan's texts from the wrong level and doubled the scene prefix of the ids. Films whose words are all in text ops got a false warning on every `do`.
- A render whose browser exits or never loads the page fails at once with the browser's own error, instead of at the 600 s timeout. A port the browser refuses (Chromium's restricted list, such as 6000) falls back to a free port instead of hanging.
- The local server refuses request paths with `..` segments.
- `look start`, `look end` and `start+Nf` name the film's first and last frames, as `@start` does in the score.
- A missing media file names the path that reaches it.
- Every font file in the public `fonts/` folder loads as a face, with family, weight and style from its file name: fontsource names (`roboto-mono-latin-ext-400-italic.woff2`, family "Roboto Mono") or foundry names (`NotoSans-BoldItalic.otf`, family "Noto Sans", also declared as "NotoSans"). One file per face: the latin subset first, then woff2, woff, otf, ttf (`runtime/fonts.ts`). Before, the page loaded only Inter 600 and 800, so a text asking for 400 silently drew SemiBold. HTML bakes carry the same faces.

Added
- `{op:"words", id, text, x, y, size, align, weight, family}`: a program that draws words itself declares them, and every text check reads them as a text op. It draws nothing.
- A program's `console.log`, `info` and `warn` print as `page log:` lines in `look`, `render` and `do`. A canvas font whose weight is not in `fonts/` prints a `page log: font:` warning.
- `look --sheet <frames...>` puts any frames, events or scenes on one sheet, up to 24.
- A failed render prints its message first and at most three stack lines.
- Media paths may point into the film folder (`film/audio/mix.wav`) as well as the public folder; the public folder wins when both hold the file.

## 0.3.0 (2026-11-27)

Breaking for agents and scripts: a clean `do` now saves its version, `undo` walks back saved versions, `check` fails on missing media, and canvas text in programs is shaped differently.

Added
- A `do` (verb or hand form) that ends DONE with no new defects, warnings or validated meaning misses saves that version, so the next `do` reports only its own change. With new warnings it says so and leaves the save to `./movas save`. The first `do` on a film with no saved version saves it as the first version.
- `check` fails (`media.missing`) on a music bed, sound, clip or asset file it cannot find under the public folder, instead of the render failing minutes later.
- `do` and `report` say how many score texts no text op draws ("K of M score texts are drawn inside images or programs and were not checked") instead of "Checks clean".
- `help gl` prints the GL program contract with a minimal program; `help programs` prints all of `programs.md`.
- `drawTextLine` in `programs/lib.js` draws one line of text in a program's own canvas, shaped whole, with coloured spans.
- `purity` remembers a PASS by a key over every input that can change a frame (film/, programs/, runtime/, the compiler in tool/, render.sh, and the public files', shell's and three.js's sizes and times) and prints it at once on a rerun with the same inputs (`--again` runs anyway). It prints the last run's duration before it starts.
- `render --out=` takes a path relative to the current folder, anywhere in the film folder except `film/` and `.movas/`; the renderer still writes only to the work folder, and the CLI moves the file and its manifest from a temporary name, so the default output is not overwritten. `render` prints the written path.

Changed
- Every 2D canvas context on the page starts with `fontKerning = "normal"` (`runtime/canvas-defaults.js`). Blink's default shapes canvas text word by word, so kerning and contextual alternates were lost across spaces. Programs that drew canvas text without setting it draw slightly different glyph positions: on the benchmark film, 336 frames of the s07 wall (atlas text).
- Text with colour spans is shaped as one line and coloured by clip, so kerning and alternates cross span boundaries.
- `undo` goes back one saved version each call; the undone version's id is printed. With unsaved work it saves that work first (printing its id) and goes back to the last saved version.
- `look` and frame queries accept a scene id (its middle frame for `look`, its start elsewhere); errors from the CLI print one line instead of a stack trace.

Known limits
- Canvas contexts made inside a worker keep the browser's text defaults. A glyph that crosses a colour-span boundary is split between the two colours.

Fixed
- The chunk-cache key covered only a program folder's top-level files. It now hashes every `.js` file under each program folder, the modules they import (relative, `/programs/` and `/runtime/` paths), the `scenes/` folders, `runtime/page.html`, `runtime/page.js` and `runtime/canvas-defaults.js`. A program edit in a subfolder or helper module no longer serves stale chunks to a master. Every cached chunk misses once.

## 0.2.2 (2026-11-25)

Changed
- The compositor skips ops a later opaque full-frame fill paints over, and sends GL state and uniforms only when they change. Pixels are unchanged on the benchmark film and the rule-test fixtures at full and half scale; page draw time falls by about 0.85 s a film pass on the benchmark film. Every cached chunk misses once.

## 0.2.1 (2026-11-25)

Fixed
- The compositor makes every text, text-shadow and image texture a frame draws before the frame's first draw. On ANGLE Metal a texture made between two draws of a frame moved a few of its pixels by 1 level, so a frame drawn after another history than the forward render's could differ from it: the recurring 1-frame `purity` noise. Forward renders keep their pixels. Uploads a GL program makes itself are not covered. Every cached chunk misses once, since the compositor is part of the cache key.

## 0.2.0 (2026-11-25)

Breaking for agents and scripts: `do` refuses edits it used to accept, `report` and `film` flag new defects, and `purity` changed what it renders and its flags.

Added
- `do` refuses a retime whose drawn text does not move, and group markup on a line with no word groups.
- `do` and `check` diff sound rows by frame and warn (`sound.offset`) on a sound off its cue.
- Plan and `film` flag blank spans and text gaps (`blank.span`), text that overflows its container (`text.overflow`), and mix clipping (`sound.clip`).
- `do` confirms words a program draws across line breaks and under two-part ids.
- `render.ts --hashonly`, `--shuffle=<seed>`, `--firsts=` and `--group=`, for purity.

Changed
- `purity` renders the film forward once, then one fresh page per scene that draws its scene's first chunk first and a seeded random share of the other chunks in random order. It hashes raw frames at half scale with no encoder, three renders at a time. New flags: `--seed`, `--scale` (default 0.5), `--jobs` (default 3). On the benchmark film it takes 28.7 to 29.8 s, against 52.6 to 56.6 s before, and catches order-dependent leaks the scene-alone renders missed.
- A count-up under one id collapses into one numeric defect. `do` migrates baseline keys of the old form.
- Score errors point at the line of a glued id. The plan pass retries only transient failures.
- `film` measures each event sound by its own clip.
- The doctor lock stores film paths relative to the film.
- A render whose port is taken falls back to a free port.

Fixed
- `purity` keys raw-frame hashes by frame, so a film with duplicate chunks no longer fails its count check.
- The `craft.flow` rule test now plants its jitter over the whole picture; it had been hidden behind the cards and failed since 0.1.0.

## 0.1.0 (2026-11-22)

First versioned release. Covers everything up to commit 38c1b9c.
