# Tool audit: summary and loosening proposal

Six static audits, 2026-11-22, one per tool, by Opus agents following `../audit-brief.md`. Nothing was installed or run. Each audit read the pinned version's source, registry metadata, install scripts, skills and advisories. None reviewed minified bundles, native addons or prebuilt binaries in full. A static review is not a guarantee.

## Verdicts

| Tool | Pin | Verdict | Main risk |
|---|---|---|---|
| Remotion | 4.0.545 | medium | Patched Chrome from remotion.media, no checksum, runs `--no-sandbox`. Studio binds 0.0.0.0. `create-video` pulls an unpinned template. Release 4 days old, no provenance. |
| HyperFrames | 0.9.83 | medium | Telemetry on by default (PostHog). Skills install globally into `~/.claude/skills`, `~/.agents/skills` and other agents' homes. Skills tell agents to send beacons and upgrade pins. Launcher floats to the newest release. Published the day of the audit. |
| GiveMotion | 0.1.6 | medium | One maintainer, 26-day-old repo, nothing signed. Downloads the day's Stable Chrome, no pin or checksum. Caches in `~/.cache/givemotion`. Defaults to VideoToolbox on a Mac. |
| fframes | 1.4.0 | medium | Build downloads prebuilt FFmpeg (about 58 MB) and Skia with no checksum. The skill from fframes.studio is unpinned and pipes a script from `main` into bash. |
| Framefields | 3.0.2 | medium | Hand-published from a laptop, no provenance, no matching tag. 25 floating deps, no lockfile, 4 with install scripts. Skills from `main`; one describes a payment top-up endpoint. |
| Kinetograph | 0.3.0 | medium | 74 MB native addon and bundled GPL ffmpeg not reviewable. Licence at 0.3.0 is PolyForm Small Business 1.0.0, not Apache-2.0 as the brief says. Daily npm update check. |

No audit found malicious code. No audit found a reason to rate any tool low risk.

## What every audit agreed on

1. The exposure is the agent-written composition code plus an open network, more than the tools. Every tool runs agent code with the owner's rights (in Chrome, Node or a Rust binary).
2. Network during agent runs stays at loopback. All six say so. No render path needs the network after setup.
3. No write outside the run folder is needed once `HOME`, `TMPDIR` and each tool's cache and config variables point into the run or tools folder. So write scope costs nothing to keep.
4. Installs can run outside the sandbox only from a pinned lockfile with integrity hashes (`npm ci`, `cargo install --locked`), never through a tool's own `init`, `create-video`, `skills add` or browser-download command.
5. Skills come from a snapshot taken at the pinned version and hashed, never from `main` or a URL with no version.

## Proposal

Loosen:
- Installs: outside the sandbox, from pinned lockfiles with integrity hashes. Chrome, FFmpeg and Skia binaries are fetched once by the harness and recorded by hash.
- Telemetry: handled by env vars per tool (section 4 of each audit), checked by S04 before a run counts.

Keep:
- Loopback-only network for every agent run and every render.
- Write scope at the run folder, made free by redirecting `HOME`, `TMPDIR` and caches.
- A sandbox for every render of agent-written code, including the harness's scripted renders (S08, S13 to S18). An unsandboxed render only for frozen sources the analyst reviewed (fixtures).

Pins to change before setup:
- Remotion: wait until 2026-11-25 (7 days) or pin an older release.
- HyperFrames: wait until 2026-11-29 or pin a release at least 7 days old.
- Kinetograph: correct the licence in `brief.md`, or pin the first Apache-2.0 release once it is 7 days old.
- Framefields: optional arm with the weakest provenance. Drop it unless the owner wants it.

## Ruling

2026-11-22, owner: proposal accepted as written. Framefields dropped.
