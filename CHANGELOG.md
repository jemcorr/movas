# Changelog

movas follows [Semantic Versioning](https://semver.org/). The version lives in `VERSION`; `./movas version` prints it, and every render manifest records it as `movas`.

While the version is 0.x, a minor bump may break the score syntax, the CLI or the render output; a patch bump does not. From 1.0.0, a breaking change needs a major bump.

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
