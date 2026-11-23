# Kinetograph 0.3.0: safety audit

Pinned: npm `kinetograph@0.3.0`, GitHub tag `v0.3.0`, commit `4361a7573c7c45b0cc5ba44ffb03552b365f4629` (`P` below). The native platform package `@kinetographdev/native-darwin-arm64@0.3.0` was built from commit `ebfa0bd001ad6249ac1f3d3b48d9f699f53d1040` (`N` below). `N` is one commit before `P`, and the only file that differs is `.github/workflows/publish.yml`.

## 1. Verdict

**Medium risk.** This is a static review. It covers registry metadata, npm provenance, install scripts, the CLI TypeScript source at `P`, the remote-asset, sound and font fetch code, the external ffmpeg driver, and the two shipped skills. It does not cover the 74 MB native addon, the bundled ffmpeg binary, or the Rust engine beyond the files named below.

The main risk factors are:

- The project is one month old and has one maintainer.
- The tag is unsigned.
- A closed 74 MB native addon and a 16.7 MB GPL ffmpeg executable run as the owner's user.
- The CLI downloads remote assets into `~/.cache/kinetograph` by default.

No install script, telemetry or auto-update was found.

**License correction.** The brief says Apache-2.0. That is wrong for 0.3.0. At `P`, `LICENSE.md`, `packages/cli/LICENSE.md` and `crates/node/LICENSE.md` are PolyForm Small Business 1.0.0. The npm `license` field of every 0.3.0 package says the same. The repository was relicensed to Apache-2.0 on main later, in `a90012c5d` on 2026-11-08.

## 2. Findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| 1 | Repository owner is a user account, created 2026-10-23. It has 544 stars and 41 forks. Contributors: `0xS4N4TG` (2119 commits), `claude` (214), one other (2). One npm maintainer (`0xs4n4tg`). Releases: 0.1.0 on 10-23, 0.2.0 on 10-26, 0.2.5 on 10-28, 0.3.0 on 11-03, 0.4.0-rc.1 on 11-14. Cadence is fast and the project is young. | `gh api repos/0xS4N4TG/kinetograph`, `npm view kinetograph@0.3.0` | medium |
| 1 | npm provenance (SLSA v1) exists for `kinetograph@0.3.0`. Workflow `publish.yml` on `refs/heads/main`, commit `P`, GitHub-hosted runner. The repository field (`packages/cli`) and the publisher match the repo. | `https://registry.npmjs.org/-/npm/v1/attestations/kinetograph@0.3.0` | none |
| 1 | `native-darwin-arm64@0.3.0` has provenance for commit `N`. The binaries are artifacts of a separate `native.yml` run. `publish.yml` checks that run: workflow `native`, event `push`, branch `main`, same SHA, conclusion success. Provenance therefore attests the publish job, not the build job directly. | `.github/workflows/publish.yml:46-64` at `P` | low |
| 1 | Tag `v0.3.0` is an annotated tag and is unsigned. Commit `P` is unverified. | `gh api .../git/tags/6f18813c...` gives `verification.reason: unsigned` | low |
| 1 | 0.3.0 was published 2026-11-03T18:22Z, 19 days before this audit. That is more than 7 days. It is still `latest`. | `npm view` time field | none |
| 2 | No `preinstall`, `install`, `postinstall` or `prepare` script in `kinetograph`, in the `@kinetographdev/*` packages (core, audio, scene, compat, native, native-darwin-arm64, studio, react), or in parse5, ws, zod, typescript, postcss, @modelcontextprotocol/sdk, node-web-audio-api or @agentclientprotocol/sdk. | `npm view <pkg>@<ver> scripts` | none |
| 2 | `esbuild@0.28.2` has `postinstall: node install.js`. That is esbuild's standard check of the `@esbuild/darwin-arm64` optional dependency. It can fall back to a registry download if the optional package is missing. | `npm view esbuild@0.28.2 scripts` | low |
| 2 | The Rust `build.rs` files (`crates/core`, `crates/node`, `crates/track`, `crates/libmv-sys`, `crates/skia/node`) run only in a source build. `crates/core/build.rs:61-65` runs `git` against `github.com/rust-skia/skia`. They do not run on a prebuilt npm install. | `crates/core/build.rs` at `P` | none |
| 2 | `@kinetographdev/studio` depends on `@agentclientprotocol/sdk` with the range `^2.0.2`, which is not exact. It resolves to 2.9.1 today. `node-web-audio-api@2.2.0` has the ranges `node-fetch ^3.3.2`, `caller ^1.1.0` and `webidl-conversions ^8.0.1`. | `npm view` | low |
| 3 | No binary is downloaded at install or first run. The addon `kinetograph.darwin-arm64.node` (74,403,328 B) and a GPL `bin/ffmpeg` (16,703,480 B) ship inside `@kinetographdev/native-darwin-arm64@0.3.0`. They are verified only by the npm tarball integrity `sha512-q7XzY4I3MtYPoFZ66fLJRlW02Fi180scqHT8ulX5D3Ngez4iEZRu78jDmJ00h4yRUzfq++ZnPMHTluuBU7T0AQ==`. There is a prebuilt binary for Apple silicon. | jsdelivr file listing of the package; `packages/cli/src/native.ts:10-29` | low |
| 3 | The external ffmpeg is chosen in this order: `KINETOGRAPH_FFMPEG`, then the bundled `bin/ffmpeg`, then `ffmpeg` on `PATH` if it lists libx264. It is run with `Command::new`, with no shell. | `crates/cli/src/external.rs:1-18, 73, 89-110, 439, 728` | low |
| 4 | Update check: one GET to `https://registry.npmjs.org/kinetograph/latest` at most once a day, with a 1.5 s timeout. It is on by default. It is off with `KINETOGRAPH_NO_UPDATE_CHECK=1`. `CI` also silences it, except in `doctor`, which checks only `KINETOGRAPH_NO_UPDATE_CHECK`. Nothing is installed. | `packages/cli/src/update-notice.ts:1-16, 60-63, 115-140, 288` | low |
| 4 | Remote assets are downloaded by default before frame 0: HyperFrames CDN scripts, modules, data, media and fonts, Remotion remote `<Img>`/`<Video>`/CSS `url()` files, Google Fonts, and `@remotion/sfx` sounds. Each is pinned by sha256 in `kinetograph.lock.json` beside the entry. Downloads are https only, and HyperFrames hosts are allow-listed (`--allow-host`). It is off with `--offline` or `KINETOGRAPH_OFFLINE=1`. | `packages/cli/src/prefetch.ts:3, 24-28`; `packages/core/src/remote-assets.ts:1-40`; `packages/core/src/google-fonts.ts:8, 119`; `packages/core/src/sound-source.ts:2-35`; skill `AUTHORING.md:1572-1585` | medium |
| 4 | No telemetry or analytics code was found in the CLI source (no posthog, sentry or telemetry module). A code search on main found "posthog" 0 times. | `packages/cli/src` at `P` (58 files) | none |
| 4 | `mcp.ts:159` fetches only a studio URL given with `--studio`, and needs `KINETOGRAPH_STUDIO_TOKEN`. `registry/source.ts:10` uses `https://kinetograph.dev/r`, only for `add`. Neither is on the render path. | `packages/cli/src/mcp.ts:159, 309`; `registry/source.ts:10` | none |
| 5 | Writes outside the project: `~/.cache/kinetograph/{update-check.json, assets, fonts, sfx, cdn, rive, skia}`. The CDN cache path can be moved with `KINETOGRAPH_CDN_CACHE`. The assets, fonts and sfx paths are hard-coded to `homedir()`. Other writes: `os.tmpdir()/kinetograph-tailwind-*`, and in the project `node_modules/.cache/kinetograph`, `out/` and `kinetograph.lock.json`. | `update-notice.ts:79-81`; `hyperframes/deps.ts:42-44`; `remote-assets.ts:16`; `sound-source.ts:19`; `css.ts:111`; `bundle.ts:348-354` | medium |
| 5 | The update check reads (does not write) `SKILL.md` under the skill folders in the home folder and in parent folders, including `.claude/skills`, `$CLAUDE_CONFIG_DIR/skills` and `$CODEX_HOME/skills`. It looks only for the `kinetograph` and `kinetograph-migrate` skills. | `update-notice.ts:175-215` | low |
| 6 | `css.ts:116` runs the project's `node_modules/.bin/tailwindcss` with execFile, with no shell. `css.ts:137` runs `node -e` with a script built through `JSON.stringify` of paths. `mcp.ts:33` respawns the CLI. `registry/packages.ts:77-90` runs a package manager for `add`, with `shell: true` only on Windows. No shell string is built from untrusted input on macOS. | the cited lines at `P` | low |
| 6 | The studio (`kinetograph studio`) has a chat with "the person's coding agent" through `@agentclientprotocol/sdk`. Not reviewed. It is not used by the benchmark. | skill `SKILL.md:72`; `AUTHORING.md:1417` | low (not on render path) |
| 7 | The npm package ships `skills/kinetograph` and `skills/kinetograph-migrate`. It does not install them: install is a separate `npx skills add 0xS4N4TG/kinetograph`. Neither skill asks an agent to fetch and run remote code, send data out, change permissions, or read outside the project. They do ask the agent to ask the user before updating. The repo-root `AGENTS.md`, `CLAUDE.md` and `.claude/settings.json` are not in the npm package. | `packages/cli/package.json` `files`: `dist`, `skills`, `assets` | none |
| 8 | OSV reports no advisories for kinetograph, @kinetographdev/native, core or studio 0.3.0, or for esbuild 0.28.2, ws 8.22.0, @modelcontextprotocol/sdk 1.32.1, postcss 8.5.30, parse5 8.0.1, zod 4.6.7, node-web-audio-api 2.2.0, @agentclientprotocol/sdk 2.9.1, react-reconciler 0.34.0 or typescript 5.9.3. There are no deprecation notices and no repository security advisories. | `api.osv.dev/v1/query`; `gh api .../security-advisories` (0) | none |
| 9 | 0.3.0 is under PolyForm Small Business 1.0.0, not Apache-2.0. Use is permitted for a company with fewer than 100 people and under USD 1M (2019) revenue. Personal use falls under the same grant. The bundled `bin/ffmpeg` is GPLv2, run only as a separate process. Internal benchmarking with no redistribution is fine if the owner meets the small-business test. Publishing results is not restricted by the license text. | `LICENSE.md` at `P`; `FFMPEG-LICENSE.md`, `COPYING.GPLv2` in the native package | medium (license, not safety) |

## 3. Constraints

- **(a) Network during agent runs beyond loopback.** Do not loosen. Kinetograph gets no agent, and renders need no network once assets are cached. Run renders with `--offline` and `KINETOGRAPH_OFFLINE=1`. If a source needs remote files, prefetch them once with `kinetograph fetch-deps <entry>` during setup, then commit `kinetograph.lock.json`.
- **(b) Write scope beyond the run folder.** Loosen only to `~/.cache/kinetograph`, or better, point `HOME` at a per-run folder so that the hard-coded `~/.cache/kinetograph/{assets,fonts,sfx}` land inside the run. Set `KINETOGRAPH_CDN_CACHE` inside the run folder. Nothing else outside the project needs writing, apart from `$TMPDIR/kinetograph-tailwind-*`.
- **(c) Scripted renders outside any sandbox.** Keep the sandbox. The 74 MB addon and the ffmpeg binary could not be reviewed. A render needs only the project folder, the cache and the GPU, so a sandbox costs little.
- **(d) Installs outside a sandbox.** Can loosen, on two conditions: install with `npm ci` from a lockfile that pins the exact versions and integrities below, and pass `--ignore-scripts`. With `--ignore-scripts`, confirm that `@esbuild/darwin-arm64` is present, because esbuild's postinstall is the only install script. A lockfile pins the `^` ranges.
- **(e) Telemetry left at default.** Can loosen. No telemetry was found. The update check sends no user data. Still set `KINETOGRAPH_NO_UPDATE_CHECK=1` so that runs make no network call and timing is stable.

## 4. Pins and setup actions

- Record these npm integrities in the lockfile:
  - `kinetograph@0.3.0`: `sha512-aevI9T4iu6p6GAS8WCkLSA91E7IOBqEEANKtW3CKtC1+U1ccmTxFtEAtbIKUBL2MSdGK/7hLHoRZgYAG0/zaEw==`
  - `@kinetographdev/native-darwin-arm64@0.3.0`: `sha512-q7XzY4I3MtYPoFZ66fLJRlW02Fi180scqHT8ulX5D3Ngez4iEZRu78jDmJ00h4yRUzfq++ZnPMHTluuBU7T0AQ==`
- Run `npm audit signatures` after install to check the registry signatures and provenance.
- After install, record the sha256 of `node_modules/@kinetographdev/native-darwin-arm64/kinetograph.darwin-arm64.node` and of `.../bin/ffmpeg`. The jsdelivr listing gives these base64 sha256 values: addon `y6lKdyG7UHmAKVvA6Cn8Ba1NZARLvsDN3/MPkmeEGX8=`, ffmpeg `EC6nZ6S6sDYoDvZWlir83iYwVOxQ9q1uakh68zYTBgI=`. Compare them.
- Set these environment variables:
  - `KINETOGRAPH_NO_UPDATE_CHECK=1`
  - `KINETOGRAPH_OFFLINE=1`
  - `KINETOGRAPH_CDN_CACHE=<run>/cache/cdn`
  - `HOME=<run>/home`, or accept writes to `~/.cache/kinetograph`
  - Optionally `KINETOGRAPH_FFMPEG=<abs path to bundled bin/ffmpeg>`, so that a `PATH` ffmpeg is never picked.
- Render flags confirmed at `P`:
  - `--scale` (`--draft` = 0.5)
  - `--codec` (h264 default)
  - `--encoder` (default libx264, through the bundled GPL ffmpeg)
  - `--crf`
  - `--pixel-format`
  - `--range a..b` (end exclusive) or `a..=b`
  - `--concurrency`
  - `--comp`
  - `--props`
  - `-o`
  - `--strict`
  - `--offline`
- No frame or chunk render cache flag was found in `commands/render.ts`. The caches are for bundles and assets only. This bears on K3 and K4.
- Fix the brief: change the 0.3.0 license from Apache-2.0 to PolyForm Small Business 1.0.0.

## 5. Agent-directed text found

None of it asks for an unsafe action. All of it tells agents to ask the user first.

- `packages/cli/src/update-notice.ts:16` appends to every update notice: "(coding agents: tell the user and ask first)".
- Skill `kinetograph/SKILL.md:39-41`: "tell the user and ask whether to update. Don't update without a yes."
- `AGENTS.md` (repo root, not shipped): "Ask the user whether to install the agent skills and the MCP server."

## 6. Not checked, and why

- **The native addon and the bundled ffmpeg.** They are compiled binaries, and the audit is read-only and allows no download. Their Rust and C sources (engine, Skia, Blitz, libmv) are thousands of files. Only `crates/cli/src/external.rs`, `crates/dom/src/net.rs` (states "There is no network", local files and `data:` URLs only), and `build.rs` were read.
- **That the published binaries match the source.** A reproducible build was not attempted.
- **The studio, the MCP server and `add`/registry install code paths.** They are not used for benchmark renders.
- **`packages/core` in full.** Only the remote-asset, Google Fonts and sound-source modules were read.
- **Transitive dependencies below the direct ones.** Only install scripts and OSV for the direct dependencies were checked.
- **The skill reference files.** `AUTHORING.md`, `ENGINE.md`, `INTERNALS.md`, `SCENE.md` and the migrate references (about 5,600 lines) were searched for fetch, install, home-path, permission and shell patterns, not read line by line. The two `SKILL.md` files and `AGENTS.md` were read in full.
- **Behaviour at run time.** Nothing was run.
