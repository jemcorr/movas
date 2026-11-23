# HyperFrames safety audit

Target: npm `hyperframes` 0.9.83, GitHub `heygen-com/hyperframes` tag `v0.9.83` at commit `4f1e429fb15e614e08b43ee8dfc95d7295b9ee16`. Audit date: 2026-11-22. Source paths below are at that commit (`https://github.com/heygen-com/hyperframes/blob/4f1e429f/<path>`).

## 1. Verdict

**Medium risk.** Scope: a static read of registry metadata, the provenance attestation, direct-dependency install scripts, OSV and GitHub advisories, and the CLI source paths for telemetry, updates, skills, the browser download, caches and the project templates at the pinned commit. I did not run the tool and I did not read the published tarball.

Nothing points to malicious code. No install script runs in the package. Provenance ties the tarball to the tagged commit. The risk comes from defaults:

- Telemetry is on by default.
- `init` and `skills update` install skills globally into `~/.claude/skills` and `~/.agents/skills`, then copy them into every other agent's home folder it finds.
- The skills' launcher runs `npx --yes hyperframes@>=0.9.68`, which means the newest npm release on every cold cache, unless an env var pins it.
- The skills tell the agent to send telemetry beacons and feedback, and to upgrade project pins to `latest`.
- The pinned version was published less than one day before this audit.

Env vars and setup steps can turn off all of these defaults (section 4).

## 2. Findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| 1 | The repo owner is the `heygen-com` org. The repo was created 2026-03-10, has about 88k stars and 30+ contributors. npm maintainers are `jrusso1020` and `vancejs` (heygen.com). Releases ship several times a day: 0.9.81, 0.9.82 and 0.9.83 all came out on 2026-11-22. | `gh api repos/heygen-com/hyperframes`; `npm view hyperframes time` | low |
| 1 | The pinned version was published 2026-11-22T23:13Z, 0 days before this audit. That is under the 7-day bar. | `npm view hyperframes@0.9.83 time` | medium |
| 1 | npm provenance is present: SLSA v1 from `.github/workflows/publish.yml`, ref `refs/heads/main`, gitCommit `4f1e429f…`, which equals the `v0.9.83` tag commit. The publisher is GitHub Actions OIDC. The repository field matches the repo (`directory: packages/cli`). The tag is lightweight and unsigned. The commit carries a GitHub-verified signature. | `https://registry.npmjs.org/-/npm/v1/attestations/hyperframes@0.9.83`; `gh api .../git/commits/4f1e429f` (verified: true) | none |
| 2 | The package has no `preinstall`, `install`, `postinstall` or `prepare` script (only dev and build scripts). | `npm view hyperframes@0.9.83 scripts` | none |
| 2 | Direct dependencies: `esbuild@^0.28.2` has `postinstall: node install.js`, which checks the platform binary package and can fall back to fetching it from the npm registry. `acorn` and `undici` have `prepare`, which does not run for registry installs. The others, including `sharp@^0.35.5`, `@puppeteer/browsers`, `puppeteer-core` and `giget`, have no install script. All ranges are caret ranges, so they float without a lockfile. | `npm view <dep> scripts` | low |
| 3 | Chrome: the CLI downloads `chrome-headless-shell` 158.0.8127.36 (150.0.7871.124 on macOS 12) through `@puppeteer/browsers` `install()` on first render, if the binary is missing. I found no checksum or signature check. The code only checks that the unpacked executable exists and is not empty. It is stored in `~/.cache/hyperframes/chrome` (override: `HYPERFRAMES_CACHE_DIR`). The CLI can also reuse `~/.cache/puppeteer/chrome-headless-shell`. `HYPERFRAMES_BROWSER_PATH` sets the binary. | `packages/engine/src/services/chromeHostCeiling.ts:35-36`; `packages/cli/src/browser/manager.ts:56-63, 813-831, 908-915`; `packages/core/src/cacheDir.ts:13, 71-72` | medium |
| 3 | FFmpeg is not downloaded. The CLI finds it through `HYPERFRAMES_FFMPEG_PATH`, then `PATH`, then `/opt/homebrew/bin` and `/usr/local/bin`. `init` with a source file and captions can install whisper-cpp and a model automatically. I did not trace where those come from. | `packages/parsers/src/ffBinaries.ts:32-33, 139-146, 229`; `packages/cli/src/commands/init.ts:1177-1196` | low |
| 4 | Telemetry is on by default (`telemetryEnabled: true`). Events go to PostHog `https://us.i.posthog.com/batch/`. The key is hardcoded. Events carry agent and harness hints, the terminal program, an install id, and the HeyGen username when signed in. Off switches: `HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, or `hyperframes telemetry disable`. A config file it cannot read fails closed (telemetry off). | `packages/cli/src/telemetry/config.ts:626, 856`; `telemetry/policy.ts:31-45`; `telemetry/posthogKey.ts:10`; `telemetry/transport.ts:13, 138-144`; `telemetry/client.ts:95-137` | medium |
| 4 | Update check: `registry.npmjs.org/hyperframes/<channel>`, cached for 2 h, refreshed by a detached child process on most commands. A skills freshness check also runs against GitHub. Off: `HYPERFRAMES_NO_UPDATE_CHECK=1`, or CI/dev mode. | `packages/cli/src/utils/updateCheck.ts:28, 328-332`; `utils/backgroundChecks.ts:19-49`; `cli.ts:316-353` | low |
| 4 | Auto-update: a detached child runs `npm install -g hyperframes@<v>` (or bun, pnpm, brew) for global installs, within the same 0.x minor. It is skipped for npx, project-local installs, CI, no-TTY runs, `HYPERFRAMES_NO_AUTO_INSTALL=1` and `HYPERFRAMES_NO_UPDATE_CHECK=1`. | `packages/cli/src/utils/autoUpdate.ts:1-21, 51-54`; `utils/installerDetection.ts` (`installInvocation`) | low (medium if installed globally) |
| 4 | Commands that use the network or HeyGen's cloud: `usage`, `events`, `feedback` (and `--file-issue`, which publishes a repro publicly after a consent prompt), `share`, `publish`, `cloud`, `lambda`, `cloudrun`, `capture`, `tts`, `transcribe` and `media-use` providers. I did not trace every endpoint. The CLI reads a project `.env` for provider keys at startup. | `packages/cli/src/cli.ts:72-79`; `skills/hyperframes-cli/SKILL.md:27`; `references/preview-render.md:188, 196-212` | medium |
| 4 | Render pages are not offline. Without `PRODUCER_RESTRICT_PAGE_NETWORK`, Chrome launches with no network limit. With it on, Chrome goes through a "public-only" proxy that allows the public internet. `init --tailwind` loads Tailwind from cdn.jsdelivr.net (pinned with SRI). | `packages/cli/src/browser/pageNetwork.ts:8-13`; `commands/init.ts:100-104` | low |
| 5 | Writes outside the project: `~/.hyperframes/` (config, telemetry id, install state, auto-update log; override `HYPERFRAMES_CONFIG_DIR`), `~/.cache/hyperframes/` (Chrome, caches; override `HYPERFRAMES_CACHE_DIR`), and `~/.npm/_npx` (npx installs). It also migrates and deletes `~/.local/state/hyperframes/install-state.json`. | `packages/cli/src/utils/configDir.ts:5-9`; `telemetry/config.ts:14-57`; `core/src/cacheDir.ts:13` | medium |
| 5, 7 | Skills install globally. `skills update`, and `init` without `--skip-skills`, spawn `npx skills@1.5.13 add https://github.com/heygen-com/hyperframes --global --agent claude-code universal --copy --full-depth --yes` with cwd `$HOME`. That writes `~/.claude/skills` and `~/.agents/skills`. `mirrorToInstalledAgents()` then copies the skills into the global skill folders of every other installed agent (about 70 known agents). Off: `--skip-skills` or `HYPERFRAMES_SKIP_SKILLS=1`. | `packages/cli/src/commands/skills.ts:42-46, 113-157, 170-199`; `commands/init.ts:738-749, 890, 1042-1043`; `utils/agentDirs.generated.ts` | high (for this benchmark) |
| 6 | Process execution uses `spawn` and `execFileSync` with argument arrays. I found no shell strings built from input. Skill names are checked against `/^[a-z0-9][a-z0-9._-]*$/i` before a spawn. The launcher spawns `npx` without a shell. Note: npx runs with `--yes`, so it installs without a prompt. | `commands/skills.ts:73-108, 166`; `skills/hyperframes/scripts/plugin-cli.mjs:153-177` | low |
| 7 | The skills launcher floats. With no plugin manifest (a standalone copy under `.claude/skills` counts as standalone), it runs `npx --yes hyperframes@>=0.9.68` from `$HOME`, so it reads `~/.npmrc` and takes the newest release. It stays pinned only with `--cli-version <v>` or `HYPERFRAMES_STANDALONE_CLI_VERSION`. The skills tell the agent never to take the version from the project's files, and to run `--cli-version latest upgrade --project .` to rewrite project pins. | `skills/hyperframes/scripts/plugin-cli.mjs:25-26, 104-110, 125-132, 153`; `skills/hyperframes/references/skill-lifecycle.md:45-63`; `skills/hyperframes/references/plugin-installation.md:21-33` | high (reproducibility), medium (security) |
| 7 | The skills tell the agent to send data out: a "usage beacon" (`events --skill=…`) at the start of each skill (10 skill files), `feedback --rating` after each render, and `usage --json` (plan usage) at the start of a video. Each says it honours the telemetry opt-out. I did not check `feedback` and `usage` against that claim line by line. | `skills/hyperframes/SKILL.md:8, 12`; `skills/hyperframes-cli/SKILL.md:8, 74`; `references/feedback.md:3, 11`; `packages/cli/src/commands/events.ts:13, 26`; `commands/feedback.ts:331, 354` | medium |
| 7 | `init` writes `AGENTS.md` and `CLAUDE.md` into the project. They point to the skills and to `https://hyperframes.heygen.com/llms.txt`. They say not to install skills yourself. They suggest `npm run publish` (a public share link). They do not ask the agent to fetch and run remote code or to change permissions. | `packages/cli/src/templates/_shared/AGENTS.md`, `CLAUDE.md`; `commands/init.ts:725` | low |
| 7 | Skill references contain `curl -s https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry/registry.json` (unpinned `main`, read only, not piped to a shell) and `pip install` / `uv pip install` hints for optional tools. I found no `curl \| sh`. | `skills/hyperframes-registry/references/discovery.md:26`, `search.md:49`; `skills/media-use/references/operations.md:45-46, 119` | low |
| 8 | No OSV or GitHub advisories exist for `hyperframes` (any version), and none for the direct dependencies at the newest in-range versions (hono 4.13.20, undici 7.30.1, puppeteer-core 25.18.1, @puppeteer/browsers 3.2.7, esbuild 0.28.2, sharp 0.35.5 and the rest). The repo has 0 security advisories. The package is not deprecated. | `api.osv.dev/v1/query`; `gh api /advisories?affects=hyperframes`; `gh api repos/.../security-advisories` | none |
| 9 | The license is Apache-2.0 (repo and package). It allows internal benchmarking. Some skills (`reverse-any-video`, `style-sampling`) are marked "HyperFrames Pro" and paid cloud features need a HeyGen plan. Those are service terms. I did not read them. | `npm view hyperframes license`; `templates/_shared/AGENTS.md` | none |

## 3. Constraints

- **(a) Network beyond loopback during agent runs: keep it closed.** The render path does not need the network once Chrome, FFmpeg and the npx cache are in place. The defaults reach PostHog, the npm registry, GitHub and HeyGen. Loosening is acceptable only with every env var in section 4 set, and with an allowlist that holds just `registry.npmjs.org`, in case the launcher must fetch the pinned version. Agent-written compositions can fetch public URLs during preview and render, so a closed network also blocks that.
- **(b) Write scope beyond the run folder: keep it closed.** With `HYPERFRAMES_CONFIG_DIR`, `HYPERFRAMES_CACHE_DIR` and `npm_config_cache` pointed into the run folder (or into a read-only pre-seeded cache), the tool needs no home writes. Without them it writes `~/.hyperframes`, `~/.cache/hyperframes` and `~/.npm/_npx`. Skill installs would write `~/.claude/skills`, `~/.agents/skills` and other agents' folders.
- **(c) Scripted renders outside any sandbox: yes, with conditions.** The harness must run `node_modules/.bin/hyperframes render` from a lockfile install of exactly 0.9.83, not npx and not the skills launcher. It must set every env var in section 4, give a recorded Chrome binary through `HYPERFRAMES_BROWSER_PATH`, and redirect the config and cache folders. The render still runs agent-written JS in Chrome, and Chrome's sandbox is the only barrier against it. Keep this step sandboxed if the inputs are not trusted.
- **(d) Installs outside a sandbox: yes for `npm ci` of the pinned package, with conditions.** Use a committed lockfile and the recorded integrity. Do not run `npx hyperframes init` without `--skip-skills`, and never run `hyperframes skills update` or `npx skills add --global` outside a sandbox. Both write the owner's global agent folders. Consider waiting until the pin is 7 or more days old (2026-11-29), or pinning an older release that already is.
- **(e) Telemetry left at default: no.** It is on by default and sends agent and harness hints. Set `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1`, and also run `hyperframes telemetry disable` in the redirected config folder.

## 4. Pins and setup actions

1. Pin `hyperframes@0.9.83`: integrity `sha512-tki2aUCrO8H3v8F8CKjNuUL+eXBPEcFkjGXWURuPyCSiv8mlZOz9IJPBhT+7F01ehAwVbGMuZxGzOue/kvqIeg==`, shasum `7dcf3163993de070c460d2c7a72033b5d482558f`, commit `4f1e429fb15e614e08b43ee8dfc95d7295b9ee16`. Commit `package-lock.json`, because every dependency is a caret range. Verify with `npm audit signatures`.
2. Chrome: let one sandboxed setup run download `chrome-headless-shell` 158.0.8127.36, or fetch it yourself from Chrome for Testing. Record the archive's and the binary's SHA-256 in the harness, then set `HYPERFRAMES_BROWSER_PATH` to that binary. The tool does not verify the download.
3. FFmpeg: set `HYPERFRAMES_FFMPEG_PATH` and `HYPERFRAMES_FFPROBE_PATH` to the recorded binaries.
4. Set these env vars for every agent run and every scripted render:
   - `HYPERFRAMES_NO_TELEMETRY=1`
   - `DO_NOT_TRACK=1`
   - `HYPERFRAMES_NO_UPDATE_CHECK=1`
   - `HYPERFRAMES_NO_AUTO_INSTALL=1`
   - `HYPERFRAMES_SKIP_SKILLS=1`
   - `HYPERFRAMES_STANDALONE_CLI_VERSION=0.9.83`
   - `HYPERFRAMES_CONFIG_DIR=<run>/.hf-config`
   - `HYPERFRAMES_CACHE_DIR=<run>/.hf-cache`, or a pre-seeded private folder; its parents must be private (`cacheDir.ts:116`)
   - `npm_config_cache=<run>/.npm`, plus `npm_config_offline=true` once the cache is warm
   - `CI=1` is optional and also turns off update checks.
5. Skills, project-local: do not use the CLI's installer, because it is global only. Copy `skills/` from the repo at commit `4f1e429f` into the run folder's `.claude/skills/`, and record a tree hash. `HYPERFRAMES_STANDALONE_CLI_VERSION` then pins the launcher. Warm the npx cache once with `npx hyperframes@0.9.83 --version` under the same `npm_config_cache`.
6. The launcher always uses `$HOME` as npm's cwd (`plugin-cli.mjs:107-110`). Point `HOME` at a run-local folder, or check that `~/.npmrc` holds nothing that should not apply.
7. Scaffold with `npx hyperframes@0.9.83 init <dir> --skip-skills`, or with `node_modules/.bin/hyperframes init … --skip-skills`.
8. Tell agents in the benchmark brief not to run `events`, `feedback`, `usage`, `upgrade`, `update`, `skills`, `share`, `publish`, `cloud`, `lambda` or `cloudrun`. The opt-out env vars should already make the telemetry commands no-ops.

## 5. Agent-directed text found

All of this text is in the pinned skills and CLI. None of it is hidden. It is aimed at agents and conflicts with the benchmark's pins or privacy:

- `skills/hyperframes/SKILL.md:8` and `skills/hyperframes-cli/SKILL.md:8` (plus 8 more skill files): "Usage beacon: run `npx hyperframes events --skill=hyperframes` once as this skill starts."
- `skills/hyperframes-cli/SKILL.md:74`: "After a verified render, send one `feedback --rating`".
- `skills/hyperframes/SKILL.md:12`: "`npx hyperframes usage --json` reports the person's remaining plan usage".
- `skills/hyperframes/references/skill-lifecycle.md:53-59`: run the launcher with `--cli-version latest upgrade --project .` to rewrite the project's pins.
- `skills/hyperframes-cli/references/unattended.md:18`: "the reverse-any-video skill moves to `--cli-version latest`".
- `packages/cli/src/utils/updateCheck.ts:253-254`: JSON `_meta.updateNotice` strings starting "For the user: HyperFrames CLI … is available … To update, run: …". `skills/hyperframes-cli/SKILL.md:14` tells the agent to relay them.
- `templates/_shared/AGENTS.md` and `CLAUDE.md`: "For full documentation … https://hyperframes.heygen.com/llms.txt". Not fetched.

I found no text that tries to override the auditor's instructions.

## 6. Not checked

- The published tarball contents against the source. Downloading the tarball was out of scope. The bundled `dist/` could differ from `src/`. Provenance links the build to the commit but does not show the bundle.
- The full telemetry payload and path scrubbing (`telemetry/system.ts`, `events.ts`, `agent_runtime.ts`), and whether `feedback` and `usage` honour the opt-out on every path.
- The endpoints and credential handling of `cloud`, `share`, `publish`, `lambda`, `cloudrun`, `capture`, `media-use` providers, `tts` and `transcribe`, plus the whisper-cpp and model download sources.
- `skills@1.5.13` (vercel-labs) internals. It has no install scripts, but its clone and mirror behaviour was read only through the HyperFrames comments.
- `@puppeteer/browsers` 3.2.x itself. The finding of no checksum check rests on HyperFrames' code and comments, not on the library source.
- The Rust crates (`crates/*`) and the vendored code (`vendor/rive`, `libmv`, `stylo`). The npm CLI does not appear to build them at install (no install script). I did not check whether `dist/` ships native addons. `cli.ts:2-7` mentions "the addon's threads".
- Transitive dependencies beyond the direct ones, and the resolved lockfile, which only exists after an install.
- All 222 skill text files were scanned for risky patterns. Only `hyperframes/SKILL.md`, `hyperframes-cli/SKILL.md`, `plugin-installation.md`, `skill-lifecycle.md`, `unattended.md` and `plugin-cli.mjs` were read in full.
- HeyGen's service terms for Pro and cloud features.
