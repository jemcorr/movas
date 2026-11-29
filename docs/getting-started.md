# Getting started

This page sets up a movas install, creates a film, and renders it. How the pieces fit is in [architecture.md](architecture.md). The checks are in [checks.md](checks.md), and agent use is in [agents.md](agents.md).

## Requirements

- macOS on Apple silicon (arm64). The renderer starts the headless shell with ANGLE on Metal. Linux and Windows are not supported yet.
- Deno 2. The measurements in these docs used Deno 2.9.8.
- ffmpeg and ffprobe on the `PATH`. The build must have the `libx264` video encoder and the `aac_at` (AudioToolbox) audio encoder. Check with `ffmpeg -hide_banner -encoders | grep -E "libx264|aac_at"`.
- git. Each film keeps its saved versions in a git repository at `.movas/history`.
- Python 3 for `tool/new_film.py`, `purity`, `verify` and `leak`. `verify` and the pixel pass of `film` also need numpy and Pillow.

## Vendor files

The `vendor/` folder is not in version control. Put two things in it by hand:

| Path | What | Version |
|---|---|---|
| `vendor/chrome-headless-shell-mac-arm64/` | Chrome for Testing headless shell for mac-arm64. The binary is `chrome-headless-shell` inside this folder. | 149.0.7827.155 |
| `vendor/three/` | The three.js npm package folder, with `build/` and `examples/`. Only films that import three.js need it. | 0.186.1 |

The shell is pinned. Before 0.4.0, movas pinned a Chromium 157.0.8080.0 DCHECK build. With the release 149 build, readback in a full render fell from about 5.0 s to 0.55 s, and the output bytes stayed the same (`CHANGELOG.md`, 0.4.0).

`./movas doctor --freeze` records the hash of every file the render needs, the shell included. After that, `./movas doctor` reports any file that changed.

## Warm the module cache

Run this once in the install:

```
./movas warm
```

It compiles the CLI, the renderer and the audio worker into `<install>/.deno`. A run that cannot write to the user's Deno cache, such as a run in a sandbox, then starts from compiled modules. Any run with write access keeps the cache current.

## Create a film

A film lives in its own folder, never inside the install. `tool/new_film.py` writes a new one:

```
python3 -B tool/new_film.py <dest> --public=<folder holding fonts/ and sfx/>
```

| Flag | Default | Meaning |
|---|---|---|
| `--format=WxH` | `1080x1920` | The film's default format. |
| `--fps=N` | `30` | Frames per second. |
| `--port=N` | `4871` | The local port for the page server. Give each film that runs at the same time its own port. |
| `--public=<dir>` | `MOVAS_PUBLIC` from the install's `.movasrc` | The folder with the film's `fonts/` and `sfx/`. Every font file in `fonts/` is loaded, by the family, weight and style in its file name. |

The script refuses a folder that exists and is not empty. It takes the shell, three.js and checks paths from the install's own `.movasrc` when that file exists, and otherwise from `vendor/` and `checks/`.

## The film folder

- `film/film.movas`: film-level lines: name, fps, format, time grid, music, scene order.
- `film/s01-open.movas`: one file per scene. Each starts with its `scene` line.
- `film/rules.movas`: the score rules: reading floors, minimum text size, style defaults.
- `film/assets.movas`: sound roots and other assets.
- `film/meaning.txt`: the film's meaning rules and the packs it uses (`use chat`). See `./movas help rules`.
- `film/programs/`: the film's own programs (optional). A file here wins over one of the same name in the install's `programs/`.
- `film/packs/`: the film's own rule packs (optional).
- `film/direction.log`: the director's decisions (optional). `brief` and `help` print the ones that touch a scene.
- `.movasrc`: the film's settings. `./movas`: a launcher that calls the install that `.movasrc` names.
- `.movas/`: saved versions and known issues. `.work/`: the cache, renders and stills. `runtime.lock.json`: written by `doctor --freeze`.

## `.movasrc` keys

| Key | Meaning |
|---|---|
| `MOVAS_HOME` | The install. The film's `./movas` runs `$MOVAS_HOME/movas`. |
| `MOVAS_WORK` | The work folder. Default `<film>/.work`. |
| `MOVAS_PORT` | The page server's port. If the port is taken, the render falls back to a free port. |
| `MOVAS_PUBLIC` | The folder with `fonts/` and `sfx/`. |
| `MOVAS_SHELL` | The headless shell binary. |
| `MOVAS_THREE` | The three.js package folder. |
| `MOVAS_CHECKS` | The folder with the text-stability check (`checks/` in the install). `verify` needs it. |

Precedence: for `MOVAS_PUBLIC`, `MOVAS_SHELL`, `MOVAS_THREE` and `MOVAS_CHECKS`, a value already in the environment wins over `.movasrc`. For `MOVAS_WORK` and `MOVAS_PORT`, a value in `.movasrc` wins over the environment. `MOVAS_FILM` names the film folder; the film's own `./movas` sets it to its folder. `MOVAS_SET='{"name":"value"}'` overrides `var` lines for one run.

## A minimal score

`new_film.py` writes `grid seconds`, so `b` means one second. With `grid beat bpm=120`, `b` is a beat. This scene file compiles as is:

```
scene s01 "Open"
punch p @start+0.5s step=0.5s size=120 top=400 "Small notes, / *fast*."
dock d @p.out+0.25s size=64 left=80 top=1300 out=@d.on+4s "A caption docks here\nand leaves on its own"
text tag @d.docked+0.5s "v1"
end @d.out+0.5s
```

- `punch` shows word groups split on ` / `. `*fast*` is the accent. The compiler adds `p.g1`, `p.g2`, `p.floor` (the reading floor) and `p.out`.
- `dock` shows a caption that docks. The compiler adds `d.on`, `d.docked`, `d.undock` and `d.out`.
- Each time names a cause and an offset. A longer line moves its floor later, and every event that depends on it follows.
- A scene with no program plays as blocking: real words and timing on a plain background.

`./movas help` prints the full syntax. `./movas help programs` and `./movas help gl` cover programs.

## First run

Run these in the film folder:

1. `./movas check`. It compiles the score, runs the score rules, and fails on missing media. It checks timing only.
2. `./movas save "first version"`. It records the baseline that `do`, `report` and `check` compare with.
3. `./movas brief`. It prints the agent page and the film map: every score text with its id, first frame and source line.
4. `./movas look s01.p`. It renders the frame where the event has landed and prints the PNG path. `./movas look s01.p..s01.d` puts six frames of the range on one sheet.
5. `./movas render --preview`. It renders at half size with x264 `veryfast` crf 24 to `.work/out/preview.mp4`.
6. `./movas render`. It renders the master to `.work/out/master.mp4` with x264 `ultrafast` crf 10: the fastest full render, near-lossless, with large files and the H.264 Constrained Baseline profile. Use it while you iterate.
7. `./movas render --final`. It renders with x264 `veryfast` crf 13 in the H.264 High profile, at about a fifth of the default's video size. Use it for the file you ship. Each encoder setting has its own cache, so the first `--final` render draws every frame again.

## Render flags

- `--out=<path>`: a path relative to the current folder, anywhere in the film folder except `film/` and `.movas/`.
- `--preset=<x264 preset>` and `--crf=<n>` set the encoder by hand and override both modes. `--preset=vt` uses VideoToolbox, where `--crf` is its `-q:v`.
- `--scale`, `--threads` (default 3), `--encoders` (default 6), `--chunk` (default 30 frames).
- `--scenes=s01,s03` and `--range=<from>-<to>` (frames) render only that part, with no audio. `--nocache` draws every frame. `--noaudio` skips the mix.

A render draws and encodes only the 30-frame chunks whose display lists changed. The rest come from the cache. Render timings are in [performance.md](performance.md).
