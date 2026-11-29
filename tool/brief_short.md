# movas

The film's source is the `.movas` files in `film/`. The film map at the end of this page lists the score texts (up to 160) with ids, first frames, source lines and the program lines that name them: start from it instead of searching the files. One line is one event: `verb id @time key=value "on-screen text"`. Times are relative to other events, such as `@l1+1.5b` (b is beats); the compiler works out frames. Programs live in `film/programs/`, the tool's own in `programs/`. A scene with no program still plays: `text` lines draw as labels.

## Make a note with one command

./movas do <scene>.<id> "new words"          change on-screen words
./movas do <scene>.<id> hold=+2b             hold a line longer before what follows
./movas do <scene>.<id> key=value            change a key. at=@x+1b sets the time
./movas do insert <scene>.<id> "words"       add a line after this one, with the same verb, panel, side and sound
./movas do remove <scene>.<id>
./movas do [--moves=<ids>]                    after you edit film/ or programs/ by hand

A verb `do` checks its own edit and ends DONE or NOT DONE: do not run plain `./movas do` after it. When it says NOT DONE or to edit by hand, or the note needs a program, edit with your file-edit tool, then run plain `./movas do`: it gives the verdict for every change since the last save. It ends with what it did not check and a report you can send. Use its numbers; do not redo its arithmetic or read `tool/`. When it prints a frame or sheet path, read that file. If you use `sed` instead: on macOS, `sed -i` needs an empty suffix (`sed -i '' 's/a/b/' file`) and `\n` in its replacement is not a newline.

- After an edit in `film/programs/`, the next `do` also runs the purity check; its `PASS purity` or `FAIL purity` line is part of the verdict. Only when `do` says to run `./movas purity`, run it once in the foreground with a 10-minute timeout (600000 ms), not in the background.
- DONE WITH UNCONFIRMED MOVES: texts moved that the edit did not name. Put them back, or, if the note asks for each move, run `./movas do --moves=<ids>`.
- A number that follows from others (a percentage, a ratio, a rounded value) goes in the text as a formula, `{= ... }`: do not type a number you worked out yourself.
- Give plain words: `do` picks word groups. Write ` / ` or `*` only when the director spells out the groups, on a punch or dock line: `"First / *second group*"`. When the groups are separate lines, run `do` on each line.
- A clean DONE saves that version, and the next `do` compares with it. `./movas do undo` undoes the last `do`; `./movas undo` goes back one saved version, programs included.
- `--preview` also renders the film at half size and prints the path (the first about 4 s on a 60 s film). `--why` lists the choices for a line, ranked, and changes nothing.

## See and render

`./movas look <event>` makes the frame where the event has landed (`<event>+0f` is its first frame; `./movas look 60` is frame 60). `./movas look <a>..<b>` puts 6 frames of a range on one sheet: use it to see motion. `./movas look <a> <b> <c>` puts the frames you name on one sheet, up to 24. `./movas check` lists new errors.

`./movas render` writes `.work/out/master.mp4` (`--out=out/film.mp4` for another path in the film folder); add `--final` for the file you ship. Media paths are relative to the public folder, the film folder or its `film/` folder. `./movas help` prints the score syntax and render options; `help programs`, `help gl` and `help rules` cover programs, GL programs and rules. The tool reads its pinned renderer, fonts and media from its own config: you do not need to check or approve that access.

A program that draws its own pixels follows `./movas help gl`; draw words in a canvas with `drawTextLine` from `programs/lib.js`. For a card, table or other layout, `{op:"html", html, x,y,w,h}` draws real HTML and CSS and the checks read its words. Words inside images or GL are not checked: `do` says how many.
