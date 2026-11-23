# Safety audit: fframes 1.4.0

Audited on 2026-11-22. Static, read-only review of tag `v1.4.0` (commit `aefe56fd3dbe12e0c652bdc8857881f3c02dd500`) of `github.com/dmtrKovalenko/fframes`, plus registry metadata and the build scripts of the two crates that download binaries. Nothing was installed, built or run.

## 1. Verdict

**Medium risk.** Scope: the fframes crates' non-test Rust source at `v1.4.0` (160 files under `fframes/`, `fframes-media/`, `fframes-skia-renderer/`, `fframes-native-player/`, `fframes-3d/`, the macro crates and `webvtt-parser/`), `cargo-fframes/src/main.rs`, the build scripts of `ffmpeg-sys-fframes` 9.0.0 and of `skia-bindings` 0.153.3, and the agent skill.

The tool itself shows no telemetry, no network calls and no shell strings built from input. The risk comes from the supply chain. First, the first build downloads about 58 MB of prebuilt static FFmpeg and a prebuilt Skia with `curl`, and no code checks a checksum or signature. Second, the release is single-maintainer, unsigned and has no crates.io trusted publishing. Third, the published agent skill has no version, does not match 1.4.0, and tells agents to pipe a script from the repository's `main` branch into `bash`.

## 2. Findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| 1 | One owner, `dmtrKovalenko`. The repository was created 2021-11-22 and has 3,131 stars. The owner made 271 commits; the next contributor made 6. | `gh api repos/dmtrKovalenko/fframes`, `/contributors` | low |
| 1 | `cargo-fframes` and `fframes` 1.4.0 were published 2026-11-02 (20 days ago, so older than the 7-day risk window). `dmtrKovalenko` published both. `trustpub_data` is null, so there is no trusted-publishing provenance. `fframes` 1.4.0 has no `repository` field; `cargo-fframes` points to the right repository. | crates.io API `/crates/cargo-fframes/versions`, `/crates/fframes/1.4.0` | low |
| 1 | The `v1.4.0` tag is annotated but unsigned (`verification.reason = "unsigned"`). Tag `v1.4.1` exists, but crates.io has no stable 1.4.1. The newest stable crate is 1.4.0; the newest pre-release is 1.4.2-rc.11. Every push to `main` publishes a nightly `-rc` of all crates. | `gh api .../git/tags/0d1dac5...`; AGENTS.md:268-271 | low |
| 1 | Release cadence is very fast: more than 57 versions of `cargo-fframes` between 2026-10-04 and 2026-11-15, most of them `-rc`. Cargo does not pick pre-releases for a `1.4.0` requirement. | crates.io versions list | low |
| 2 | `fframes/build.rs` only prints a VideoToolbox warning. No other fframes crate has a build script. `cargo-fframes` depends only on `clap` and `dialoguer`. | `fframes/build.rs:1-20` at v1.4.0 | none |
| 2,3 | `ffmpeg-sys-fframes` 9.0.0 (the owner's fork of `ffmpeg-sys-next`) has a build script that downloads `https://github.com/dmtrKovalenko/rust-ffmpeg-sys/releases/download/binaries-9.0.0/ffmpeg-<key>.tar.gz` with `curl --fail --location`, then unpacks it with `tar -xzf`. It checks no checksum or signature: it only checks that `lib/`, `include/` and `extralibs.txt` exist. GitHub release assets can be replaced by the repository owner. The docs.rs source of 9.0.0 matches. | `build_prebuilt.rs:30-31, 112-170` (branch `fframes`, commit `b9f5987`, 11 minutes before the crate was published); docs.rs `/crate/ffmpeg-sys-fframes/9.0.0/source/build_prebuilt.rs` | medium |
| 2,3 | If that download fails, the script runs `git clone --depth=1 -b release/9.0 https://github.com/FFmpeg/FFmpeg` and compiles FFmpeg from source. `release/9.0` is a moving branch with no pinned commit. | `build.rs:163-185, 1133-1138` (ffmpeg-sys-fframes, branch `fframes`) | low |
| 3 | `skia-bindings` 0.153.3 (pulled in through `skia-safe` with `binary-cache`, the default in `fframes_skia_renderer`) downloads `https://github.com/rust-skia/skia-binaries/releases/download/{tag}/skia-binaries-{key}.tar.gz` with `curl`. It checks no checksum (the source has `// TODO: verify key`). On a miss it fetches the Skia source from `codeload.github.com/rust-skia/skia` and compiles it for about 20 minutes. | `skia-bindings/build_support/binary_cache/download.rs:144-220`, `env.rs:17-24` at rust-skia tag `0.153.3` | medium |
| 3 | The prebuilt FFmpeg for the template's feature set on Apple Silicon is likely `ffmpeg-aarch64-apple-darwin-avcodec-avdevice-avfilter-avformat-gpl-swresample-swscale-x264.tar.gz`: 58,158,355 bytes, GitHub asset digest `sha256:3b12452ce8de036f78de10748712ca08d02de0ce1151bb6cafa5707bbf785e30`, uploaded 2026-09-29. The key is inferred from the template features (`h264`, `libav-agree-gpl`), not observed. | `gh api .../rust-ffmpeg-sys/releases/tags/binaries-9.0.0`; `cargo-fframes/src/main.rs:510-519` | info |
| 4 | No telemetry, analytics, update check, license check or cloud API call in non-test source. A search for `TcpStream`, `reqwest`, `ureq`, `hyper`, `http(s)://` calls, `telemetry`, `sentry` and `posthog` finds only SVG namespace strings. | grep over 160 `.rs` files at v1.4.0 | none |
| 5 | The FFmpeg archive is cached in `~/Library/Caches/ffmpeg-sys-fframes/binaries-9.0.0/` unless `FFMPEG_BINARIES_CACHE` is set. Skia is cached in the build's `OUT_DIR` (inside `target/`). | `build_prebuilt.rs:172-187`; skia `utils.rs:10-23` | low |
| 5 | Renders write segment folders to `std::env::temp_dir()/fframes-<uuid>` and `fframes-skia-<uuid>` (the `TMPDIR` folder), unless `RenderOptions.tmp_files_directory` is set. The CLI writes `frames/`, `strip.png`, `onion.png` and `out.mp4` relative to the project. | `fframes/src/renderer/cpu.rs:152-156`; `fframes-skia-renderer/src/skia_pipeline.rs:149-153`; `fframes/src/renderer/cli.rs:660,751` | low |
| 5 | `cargo fframes new` writes only inside the new project folder. One exception: when an ancestor folder holds a `[workspace]` `Cargo.toml` and `fframes/Cargo.toml` (an fframes checkout), it adds the project to that workspace's `members` list. | `cargo-fframes/src/main.rs:343-381, 536-559` | low |
| 6 | Process execution happens only in build scripts: `curl`, `tar`, `git`, `sh configure`, `make`, `xcrun`. Arguments are passed as an argv vector, not as shell strings. The URL can be overridden with the env vars `FFMPEG_BINARIES_URL` and `SKIA_BINARIES_URL`. Runtime crates run no subprocess outside tests. | `build_prebuilt.rs:130-164`; ffmpeg-sys `build.rs:167,333-352,783,794` | low |
| 7 | The skill at v1.4.0 (`skills/fframes-video/`, 4 files) has instructions that address agents. It says to install with `curl -fsSL https://raw.githubusercontent.com/.../main/scripts/new-video.sh \| bash`. That script runs `cargo install --locked cargo-fframes` with no version. The skill also prints `sudo apt-get` and `brew install` lines, and tells the agent not to write tests. It has no instruction to send data out, change permissions or read files outside the project. | `skills/fframes-video/SKILL.md` "2. Create a project", "3. The loop"; `scripts/new-video.sh:34-41` | medium |
| 7 | `npx skills add https://fframes.studio` installs whatever the site serves now, not the 1.4.0 skill. The live index lists 6 files (`3d.md` and `captions.md` are added). The live SKILL.md adds `FFRAMES_REINSTALL=1`, says to "Update `cargo-fframes` before scaffolding each new video", and names flags that are not at 1.4.0 (`inspect --pops`, `frame --crop`). | `https://fframes.studio/.well-known/agent-skills/index.json`; `scripts/build-skills-index.mjs` | medium |
| 8 | No GitHub or RustSec advisories for `fframes`, `cargo-fframes`, `fframes-media`, `ffmpeg-sys-fframes`, `skia-safe`, `skia-bindings`, `gltf`, `usvgr`, `winit` or `cpal`. The `image` and `ash` advisories affect only old versions (`image` < 0.23.12, `ash` from 2021); fframes uses `image` 0.25 and `ash` 0.38. | `gh api /advisories?ecosystem=rust&affects=...`; `rustsec/advisory-db/crates/` | none |
| 9 | fframes is MIT. `ffmpeg-sys-fframes` is WTFPL. The template turns on `libav-agree-gpl` with x264, so the linked FFmpeg is GPL. Running it for an internal benchmark has no licence issue; distributing binaries would carry GPL duties. | `cargo-fframes/Cargo.toml`; `main.rs:513-518`; ffmpeg-sys `Cargo.toml` | none |
| - | glTF: `fframes-3d` reads glTF through the `gltf` crate (no default features). It loads only `data:` URIs and files the caller resolves, with no network. The template does not depend on `fframes-3d`. | `fframes-3d/src/gltf.rs:121-160`; `fframes-3d/Cargo.toml` | none |
| - | Verified CLI subcommands at 1.4.0: `render` (with `--draft`), `frame`, `strip`, `onion`, `svg`, `timeline`, `inspect`, `snapshot`, `audio` (`render`, `analyze`, `at`), `preview`. `--json` is global. | `fframes/src/renderer/cli.rs:41,93,108-129,256-272` | info |

## 3. Constraints

- **(a) Network during agent runs beyond loopback.** Can be loosened only to fetch crates from crates.io and GitHub release assets, and only if their hashes are checked (see 4). It is better kept closed. After the first build, every edit-and-compile cycle needs no network as long as `Cargo.lock`, `~/.cargo/registry` (or a `cargo vendor` folder), the FFmpeg cache and `target/` stay. The runtime makes no network calls. Keep the network closed during agent runs and do the first build in setup.
- **(b) Write scope beyond the run folder.** Can be loosened only to `TMPDIR` and the FFmpeg cache. Point both into the run folder (`TMPDIR=<run>/tmp`, `FFMPEG_BINARIES_CACHE=<tools>/fframes/ffmpeg-cache`, `CARGO_HOME`, `CARGO_TARGET_DIR`), and the need goes away.
- **(c) Scripted renders outside any sandbox.** Acceptable under these conditions: the build used the pinned and hashed FFmpeg and Skia archives, `Cargo.lock` is frozen, and `cargo` runs with `--locked --offline`. The agent writes the Rust code, so a render runs code the agent wrote as the user. The tool adds little risk beyond that, but the agent's own code is not covered by this audit.
- **(d) Installs outside a sandbox.** Do not loosen without these pins. Unpinned, the install runs unverified binaries from two GitHub release pages, plus build scripts of a few hundred transitive crates that this audit did not read. With the pins in section 4, the risk is that of an ordinary `cargo install --locked`.
- **(e) Telemetry left at default.** Can be loosened: no telemetry was found in the fframes source.

## 4. Pins and setup actions

1. Install with `cargo install --locked cargo-fframes --version 1.4.0` and `CARGO_HOME=tools/fframes/cargo`. Record the crate checksums: `cargo-fframes` 1.4.0 `b3877a812de3fd9ef5a772dce04cfe9973d92c76265650752640b1ccaccdcd8f`, `fframes` 1.4.0 `03a0bab244ad6e999d0280607845cbcbdb7336ac11eac783e240f00500da92fe`. Cargo checks these against the index on its own.
2. Run the generator with `--yes` and without `--git`, so the project pins `version = "=1.4.0"` for `fframes`, `fframes_skia_renderer` and `fframes_native_player`. The internal crates (`fframes-media`, `svgr-macro` and others) use caret `1.4.0` requirements. Generate `Cargo.lock` once, save it with its hash, and build with `--locked` afterwards.
3. FFmpeg: download the archive in setup, check it against the GitHub asset digest (for example `3b12452c...5e30` for the expected `aarch64` `gpl-...-x264` key), and put it at `$FFMPEG_BINARIES_CACHE/binaries-9.0.0/ffmpeg-<key>.tar.gz`. The build script then never downloads (`build_prebuilt.rs:113-118`). Read the real key from the build's `cargo:warning=Using prebuilt FFmpeg binaries` line or the "No prebuilt ... at <url>" line, and check that it matches. Set `FFMPEG_BINARIES_CACHE` to a folder under `tools/fframes`.
4. Skia: download the matching `skia-binaries-<key>.tar.gz` in setup, record its sha256 (from the GitHub asset `digest`), and point `SKIA_BINARIES_URL=file://<path>/skia-binaries-{key}.tar.gz` at the checked file.
5. Set `TMPDIR` to a folder inside the run folder, so the render segment folders stay in scope. Set `CARGO_TARGET_DIR` inside `tools/` or the run folder.
6. After the first build, test `cargo vendor` plus `cargo build --release --offline --locked` (open question from the brief). The FFmpeg and Skia archives must stay in the cache or in `target/`, or the build tries to download them again.
7. Skill: do not run `npx skills add https://fframes.studio` during the benchmark. Install the four files of `skills/fframes-video/` from tag `v1.4.0` (`SKILL.md`, `references/api.md`, `references/audio.md`, `references/design.md`) and record their hashes. Remove or neutralise the `curl ... | bash` line, or block the network, so an agent that follows it fails safely. The live skill describes a newer version than 1.4.0.
8. Note: `preview` opens a native GUI window and blocks until it is closed. The skill tells agents to offer it to the user.

## 5. Agent-directed text found

Quoted from `skills/fframes-video/SKILL.md` at `v1.4.0` (instructions to the agent; none were acted on):

- "curl -fsSL https://raw.githubusercontent.com/dmtrKovalenko/fframes/main/scripts/new-video.sh | bash -s -- my-video --yes" (fetches and runs remote code from `main`).
- "Always pass `--yes` so nothing waits for input."
- "**Do not write tests at all when using this skill.**"
- "Explicitly offer to run that preview for the user."
- "do not require another confirmation if that request is already explicit."

Quoted from the live `https://fframes.studio/.well-known/agent-skills/fframes-video/SKILL.md` (through a summarising fetch, so the wording may be inexact):

- "curl ... | FFRAMES_REINSTALL=1 bash -s -- my-video --yes"
- "Update `cargo-fframes` before scaffolding each new video"
- It also says not to write Python, shell or ffmpeg scripts that cut, retime or grade media, and not to "work around it with an external tool".

No text was found that tells an auditing agent to do anything, sends data out, or changes agent permissions. The repository's `AGENTS.md` (803 lines, written for contributors, not installed by the skill) was searched by keyword only. It repeats the `curl | bash` bootstrap (`AGENTS.md:259`).

## 6. Not checked

- The published `.crate` tarballs were not compared with the git tag, because the rules forbid downloading packages. One exception: the docs.rs source of `ffmpeg-sys-fframes` 9.0.0 `build_prebuilt.rs` was compared and matches.
- The contents of the prebuilt FFmpeg and Skia archives, and how they were built (CI logs, reproducibility), were not checked.
- Build scripts and source of transitive dependencies other than `ffmpeg-sys-fframes` and `skia-bindings` (for example `wgpu`, `winit`, `cpal`, `bindgen`, `svgr`/`usvgr`) were not read. They come from crates.io under `--locked`.
- OSV (`api.osv.dev`) was not queried directly. It needs a POST, which WebFetch cannot send. GitHub advisories and the RustSec repository were checked instead.
- FFmpeg 9.0 and Skia CVEs (native code that parses media input) were not reviewed.
- `AGENTS.md` and the skill reference files were searched by keyword, not read line by line. `SKILL.md` was read in full.
- The exact FFmpeg and Skia cache keys for this Mac were inferred, not observed.
- `examples/`, `fframes-editor` (web editor, npm `@fframes/editor`) and `render-bench` were not reviewed, because the benchmark does not use them.
