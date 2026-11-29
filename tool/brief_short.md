# movas

The film's source is the `.movas` files in `film/`. The film map at the end of this page lists the score texts (up to 160) with their ids, first frames, source lines and the program lines that name them: start from it instead of searching the files. One line is one event: `verb id @time key=value "on-screen text"`. Times are relative to other events, such as `@l1+1.5b` (b is beats). The compiler works out frames. Motion code lives in `film/programs/`, with the tool's own in `programs/`. A scene with no program still plays: `text` lines draw as labels.

## Make a note with one command

./movas do <scene>.<id> "new words"          change on-screen words
./movas do <scene>.<id> hold=+2b             hold a line longer before what follows
./movas do <scene>.<id> key=value            change a key. at=@x+1b sets the time
./movas do insert <scene>.<id> "words"       add a line after this one, with the same verb, panel, side and sound
./movas do remove <scene>.<id>
./movas do [--moves=<ids>]                    after you edit film/ or programs/ by hand
Add --preview only when you need a video file: it also renders the whole film at half size and prints the path, and the first one redraws every frame (about 4 s on a 60 s film; later ones redraw only what changed). `./movas do <scene>.<id> --why` lists the choices for that line, ranked, with what each costs, and changes nothing.

When `do` says NOT DONE or edit by hand, or the note needs a program, edit by hand, then run plain `./movas do`. For a hand edit, prefer your file-edit tool to `sed`: on macOS, `sed -i` needs an empty suffix (`sed -i '' 's/a/b/' file`) and `\n` in its replacement is not a newline. A verb `do` (`./movas do <scene>.<id> ...`) checks its own edit and gives the verdict, DONE or NOT DONE: do not run plain `./movas do` after it. A hand edit ends in plain `./movas do`, which gives the verdict for every change since the last save. After an edit in `film/programs/`, the next `do`, verb or plain, also runs the purity check, which draws the film again on fresh pages in a random order and compares; its `PASS purity` or `FAIL purity` line is part of the verdict, so you do not run `./movas purity` yourself. DONE WITH UNCONFIRMED MOVES means texts moved that the edit did not name: put them back, or, if the note asks for each move, run ./movas do --moves=<ids>. Only when `do` says to run `./movas purity` (a film whose check takes over a minute), run it once in the foreground with a 10-minute timeout (600000 ms); do not run it in the background or poll it. Its last line is the verdict.

`do` chooses word groups, times and panel values by a fixed policy, keeps all later events in sync, updates repeats of changed words, runs the checks and, when the edit moved or changed something in the score, makes one frame and prints its path: read that file to see the change. After a program-only edit, plain `do` prints which frames changed against the last save (at least those: what a program bakes into an image or draws in GL can change more) and a sheet of the first changed range; use `look` for any other range. It prints what it did, the alternative as one command, what it did not check, and a report you can send. Use its numbers. You do not need to redo its arithmetic or read `tool/`.

When a note asks for a number that follows from others (a percentage, a ratio, a rounded value), write it as a formula in the text, {= ... }, and let the compiler work it out; do not type a number you computed in your head.

Give plain words: `do` picks word groups that fit the frame and keeps their count and accent. Write ` / ` or `*` only when the director spells out which words go in which group, on a punch or dock line: `"First / *second group*"`. When the groups are separate lines, run do on each line.

A `do` saves that version only when it ends DONE with no new defects and no unconfirmed moves: the next `do` compares with it, so each note reports only its own change. `./movas undo` goes back one saved version each time, programs included; `./movas do undo` undoes only the last `do` edit.

`./movas render` writes the master to `.work/out/master.mp4`; `--out=out/film.mp4` puts it anywhere in the film folder instead. Use plain `render` while you iterate. It encodes with x264 `ultrafast` at crf 10, the fastest full render, with quality near lossless and larger files. For the file you ship, add `--final`. It encodes with x264 `veryfast` at crf 13: about a fifth of the size at slightly lower quality, about 1 to 2 s slower on a 60 s film, and its first render draws every frame again. `--preset=<x264 preset>` and `--crf=<n>` set the encoder by hand and override both modes. A faster preset needs a lower crf to keep quality: lower crf means higher quality and more bytes. Media paths (music bed, sounds, assets) are relative to the public folder, to the film folder or to its `film/` folder, so your own files can live in `film/`. `./movas check` fails on one that is missing. Every font file in the public `fonts/` folder is loaded, by the weight in its name.

`./movas look <event>` makes the frame where the event has landed and prints its path; `<event>+0f` is its first frame, and a plain number such as `./movas look 60` is that frame of the film. `./movas look <a>..<b>` puts 6 frames of that range on one sheet, for about the cost of one frame: use it to see motion, since one frame cannot show which way something moved. `./movas look <a> <b> <c>` puts the frames you name on one sheet, up to 24: use it instead of several single looks. `./movas check` lists new errors. `./movas do undo` restores the last edit. `./movas help` prints the score syntax: verbs, time syntax, film-level lines. `./movas help programs` and `./movas help rules` cover programs and a film's rules.

The tool reads its pinned renderer, fonts and media from the paths set in its own config. That is the tool's own access, and you do not need to check or approve it.

A program that draws its own pixels (`{op:"gl"}` or a canvas) follows the contract in `./movas help gl`. Draw words inside a canvas with `drawTextLine` from `programs/lib.js`, so lines are shaped whole. Words inside images or programs are not checked: `do` says how many.

For a designed card, table or any layout, a program can draw real HTML and CSS with `{op:"html", html, x,y,w,h}`, which is usually shorter than Canvas: `./movas help programs` shows how, and the checks read its words.
