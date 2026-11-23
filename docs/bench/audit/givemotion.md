# GiveMotion 0.1.6: tool safety audit

Audited 2026-11-22. Target: npm `givemotion@0.1.6`, git tag `v0.1.6` at commit `a2b02980f18d6392ce311acb7697751f43d4d429`. Source links below use `S` = `https://github.com/givemotion/givemotion/blob/a2b02980f18d6392ce311acb7697751f43d4d429`.

## 1. Verdict

**Medium risk.** Scope: a static read of npm registry metadata and of the git tree at the pinned commit (all of `src/` CLI and server code, the Chrome installer, the skill pack, the generated `AGENTS.md` section, the starter template), plus OSV and GitHub advisory lookups. I did not verify that the npm tarball matches the git tag, and I did not run anything.

The code itself looks clean: zero runtime dependencies, no install scripts, no telemetry, no model calls, `spawn` with argument arrays only. The risk comes from provenance and from the defaults: a one-person project under a month old, no npm provenance or signatures on tag or commit, an unpinned and unchecked Chrome download, a cache in `~/.cache`, and Chrome pages with open internet access.

## 2. Findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| 1 | Repo `github.com/givemotion/givemotion` is an org repo created 2026-10-27 (26 days old). One contributor (`leonardogrig`, 243 commits). One npm maintainer (`leonardogrig`). 7 versions in 14 days (0.1.0 on 2026-10-31 to 0.1.6 on 2026-11-13). | `gh api repos/givemotion/givemotion`, `.../contributors`; `npm view givemotion time` | medium |
| 1 | 0.1.6 published 2026-11-13T15:24Z, 9 days ago: just past the 7-day risk window. npm `repository` and `gitHead` (`a2b0298…`) match the repo and pinned commit. | `npm view givemotion@0.1.6 --json` | low |
| 1 | No npm provenance attestation (`dist.attestations` absent). CI does not publish (only `npm test` and `npm pack --dry-run`), so the tarball was published from a local machine (npm 11.20.0, Node 26.12.1). Tag `v0.1.6` (tag object `a1940975…`) and its commit are both unsigned. | `npm view … dist`; `S/.github/workflows/ci.yml`; `gh api …/git/tags/a1940975…` → `"reason":"unsigned"` | medium |
| 2 | No `preinstall`, `install`, `postinstall` or `prepare` script. Zero runtime dependencies; only devDependencies `typescript` and `@types/node` (not installed by `npx`). | `S/package.json` | none |
| 3 | `givemotion install`, and any `render`/`still`/`check`/`audio`/`analyze` when no Chrome is found, downloads chrome-headless-shell. It reads the **current Stable** channel from `https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json`, so the version is not pinned. No checksum or signature check: zip is streamed to a `mkdtemp` folder, `unzip -o` into `~/.cache/givemotion/chrome-headless-shell/<plat>-<version>/`, `chmod 755`. | `S/src/browser.js#L12`, `#L73-L98`; auto-install `#L100-L105` called from `S/src/render.js#L132`, `S/src/audio-cli.js#L10`, `S/src/analyze.js#L1417` | medium |
| 3 | Chrome lookup order: `GIVEMOTION_CHROME`, `CHROME_PATH` (if headless-shell), own cache, `~/.cache/puppeteer`, Playwright caches, then `/Applications/Google Chrome.app`. Chrome is started with no `--user-data-dir`. If it falls through to the user's own Chrome, isolation from the real profile depends on Chrome's headless default (temporary profile); I did not confirm that default for this Chrome version. | `S/src/browser.js#L41-L69`, `#L188`; `S/src/cdp.js#L10-L15` | low |
| 3 | ffmpeg is not downloaded: it uses `GIVEMOTION_FFMPEG`, `FFMPEG_PATH` or `ffmpeg` on `PATH`. | `S/src/ffmpeg.js#L9-L18` | none |
| 4 | No telemetry, analytics, update check, license check or model/cloud API call in `src/` (searched for `fetch(`, URLs, `sendBeacon`, `XMLHttpRequest`, `WebSocket`, API key names). The only Node-side outbound requests are the two Chrome-download fetches. `review`, `captions` and `words` call no model and download none: `words` parses a transcript JSON you supply (`S/src/words.js`), `captions` renders a local block in a temp folder (`S/src/cli.js#L374-L397`), `review` writes images plus `REVIEW.md` (`S/src/review.js`). | grep over `src/`, `src/runtime/`, `src/player/`, `src/studio/` | none |
| 4 | Pages rendered in Chrome have full internet access. Nothing blocks remote URLs (Chrome runs with `--disable-background-networking` etc., which only stops Chrome's own background traffic). SECURITY.md says so. The `lottie` block loads `https://cdn.jsdelivr.net/npm/lottie-web@5.12.2/build/player/lottie.min.js` by default, without SRI. | `S/src/browser.js#L126-L160`; `S/SECURITY.md`; `S/blocks/lottie.html#L6` | medium |
| 4 | Local server binds `127.0.0.1`, rejects non-loopback `Host` headers, refuses hidden path segments, sends no CORS headers. `dev --open` spawns `open <url>`. | `S/src/server.js#L256-L266`, `#L338`, `#L408-L418`; `S/src/dev.js#L20-L24` | low |
| 5 | Writes outside the project: `~/.cache/givemotion/` (or `$XDG_CACHE_HOME/givemotion`, or `$GIVEMOTION_CACHE`) holds the Chrome build, `run/<pid>.json` browser-budget files, `frames/<hash>/` decoded video frames (pruned after 14 days), `hardware-encoders.json`. Temp folders under `os.tmpdir()` (`gm-chrome-`, `gm-hwcheck-`, `gm-captions-`, render tmp), removed after use. Render parts go to `.gm-parts/` next to the output, or `--cache-dir`. | `S/src/machine.js#L10-L11`, `#L70-L81`; `S/src/server.js#L196`, `#L363-L374`; `S/src/ffmpeg.js#L325-L342`; `S/src/render.js#L299-L302` | low |
| 5 | `skill [dir]` and `init [dir]` write `<dir>/.claude/skills/givemotion/`, `<dir>/.agents/skills/givemotion/` and `<dir>/AGENTS.md` (appends a delimited section to an existing `AGENTS.md`; deletes and replaces an earlier `givemotion` skill folder in place). Default `dir` is the current folder. It does not touch `~/.claude`, shell rc files, or global installs unless `dir` is pointed there. `doctor` only reads `~` to list installed packs. | `S/src/cli.js#L448-L455`, `#L507-L578`, `#L623` | low |
| 5 | Reads outside the project: symlinks inside the project are followed outside it (refused into `.ssh`, `.aws`, `.gnupg`, `.git`, `.config` and hidden files); `<gm-include>` can read `.html`/`.svg` outside the project. Composition JS can only reach files through the server, so this matters only for compositions or symlinks the agent writes. | `S/SECURITY.md`; `S/src/server.js#L30-L47`, `#L413-L430` | low |
| 6 | All process starts use `spawn`/`spawnSync`/`execFileSync` with argument arrays, never `shell: true`: Chrome (`cdp.js`), ffmpeg/ffprobe (`ffmpeg.js`, `server.js`, `analyze.js`), `unzip`/`tar` (installer), `open`/`xdg-open` (`dev --open`). The concat list file escapes single quotes. `GIVEMOTION_CHROME_ARGS` appends env-supplied Chrome flags. | `S/src/cdp.js#L11`; `S/src/ffmpeg.js#L139`, `#L200`, `#L277`; `S/src/browser.js#L90-L91`, `#L153` | none |
| 7 | Skill pack (39 files, `skills/givemotion/`) and generated `AGENTS.md` section read and grepped. No instruction to fetch or run remote code, send data out, change agent permissions, or read files outside the project. Two agent-directed nudges relevant to the sandbox: SKILL.md step 0 tells the agent to use web search "if you have one"; `review.md` and the generated `review/REVIEW.md` tell the agent to give a sub-agent a critic prompt. Both are quoted in section 5. | `S/skills/givemotion/SKILL.md#L16`; `S/skills/givemotion/references/review.md#L24`; `S/src/review.js#L150-L153` | low |
| 8 | No OSV entry for `givemotion@0.1.6`; no GitHub advisory (global or repo); no npm deprecation. No runtime dependencies to check. | `api.osv.dev/v1/query` → `{}`; `gh api /advisories?ecosystem=npm&affects=givemotion` → 0 | none |
| 9 | MIT for the package. Bundled fonts are OFL (licence files in `src/runtime/fonts/`). Downloaded chrome-headless-shell is under Google's Chrome for Testing terms. No restriction on an internal benchmark. | `S/LICENSE`, `S/THIRD_PARTY_NOTICES.md` | none |

## 3. Constraints

- **(a) Network during agent runs beyond loopback:** do not loosen. The tool needs none after setup, but agent-written pages can fetch anything, the skill pushes web search, and `lottie` pulls from jsDelivr. Allow only loopback; if the benchmark must allow web search for parity, allow it for the agent's search tool only, not for Chrome.
- **(b) Write scope beyond the run folder:** can loosen to the run folder plus one harness-owned cache folder, on the condition that `GIVEMOTION_CACHE` points there. Otherwise it writes `~/.cache/givemotion/`. Keep `~/.claude` and `~` closed.
- **(c) Scripted renders outside any sandbox:** only for compositions the harness controls (fixtures). Agent-written compositions are code (the project's own SECURITY.md says so) and should render inside the sandbox with Chrome network blocked.
- **(d) Installs outside a sandbox:** can loosen for `npm` install of the pinned tarball, on the condition that the harness records and checks its integrity hash: no install scripts and no runtime dependencies. Do not let `givemotion install` run; provision Chrome separately.
- **(e) Telemetry left at default:** can loosen. There is no telemetry to turn off.

## 4. Pins and setup actions

1. Install by exact version and integrity: `givemotion@0.1.6`, `sha512-r9taQsWtD5nMeY+6ezuzZs7JbglNf7/SIHEEj8yBFwyZ1X6vkYz83cW2gLy0Y76GmUC91eiRO8LDfsLCpldLdw==` (shasum `1133b1996dcaa0a68805133b83acc3f8084e9d6c`). Install with `--ignore-scripts` anyway.
2. Provision chrome-headless-shell yourself into `tools/givemotion/`: pick one Chrome for Testing version by number, record the zip URL and its sha256 in the harness. The CfT JSON publishes no checksum, so the recorded sha256 is the only check. Set `GIVEMOTION_CHROME=<path to chrome-headless-shell>` so lookup never reaches `/Applications/Google Chrome.app` and render never auto-downloads.
3. Set `GIVEMOTION_CACHE=<run folder or harness cache>` so nothing lands in `~/.cache/givemotion`.
4. Set `GIVEMOTION_FFMPEG=<pinned ffmpeg path>` (and `GIVEMOTION_FFPROBE` if not beside it).
5. Block Chrome network beyond loopback with `GIVEMOTION_CHROME_ARGS="--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"` or a `--proxy-server` to a closed port (env is split on whitespace, so check the quoting at setup), in addition to the sandbox rule.
6. Optional profile isolation: add `--user-data-dir=<run folder>/chrome-profile` to `GIVEMOTION_CHROME_ARGS`.
7. Encoder for G1: `--crf <n>` exists in the CLI help but not the README (`S/src/cli.js#L60`). On a Mac, hardware VideoToolbox is on by default when it encodes reproducibly (`S/src/cli.js#L62-L63`, `S/src/ffmpeg.js#L98`); pass `--no-hardware` to keep x264 so the encoder matches the other arms.
8. Point `skill`/`init` only at the run folder (pass the folder explicitly).

## 5. Agent-directed text found

Skill files are written for agents by design; nothing in them asks the agent to fetch code, exfiltrate data or change permissions. Two lines bear on the sandbox:

- `skills/givemotion/SKILL.md` line 16: "research only what is still open, with a web search if you have one".
- `src/review.js` lines 151-153 write into `review/REVIEW.md`: "Give a sub-agent this, word for word", followed by a critic prompt that starts "You are a strict senior motion designer reviewing a video you did not make." The same advice is in `skills/givemotion/references/review.md` line 24.

The repo-root `AGENTS.md` and `CLAUDE.md` (shipped in the tarball, not installed into projects) address contributor agents only (code style, tests, clean-room policy).

## 6. Not checked, and why

- Tarball contents against the git tag: checking needs downloading the tarball, which the rules forbid. `gitHead` and file list match; byte equality is unverified.
- `src/check.js` (173 KB), `src/analyze.js` (96 KB) and `src/runtime/*.js` (about 500 KB) were grepped for network, process and filesystem calls, not read line by line.
- `examples/` and `blocks/` other than `lottie` and `captions` were not read; they run only if an agent copies them in. `blocks/lottie.html` was checked only for its remote script URL.
- Whether Chrome's headless mode uses a temporary profile when `--user-data-dir` is absent, for the Chrome version that would be used: not confirmed from documentation. Setup action 6 removes the question.
- Behaviour at runtime (what the page actually fetches, what lands on disk): static review only, nothing was run.
- Maintainer identity and account security (2FA on npm, GitHub) cannot be seen from public data.
