# Integration notes G: real HOME for the CLI, run HOME and TMPDIR by hook (2026-11-23)

Owner ruling 2026-11-23. Under `HOME=$RUN/home` the CLI cannot read the macOS Keychain login ("Not logged in"). The `claude` process now keeps the owner's real `HOME`. A `SessionStart` hook in the `--settings` file gives every Bash command of the session the run's `HOME` and `TMPDIR`. Verified live on CLI 2.1.330, `-p`, Bash sandbox on.

Code: `benchlib/sandbox.py` (`real_home`, `session_hooks`, `hooks_check`, `cli_env`, `cli_env_check`), `prepare.py` (`settings_for` writes `hooks` in run and setup settings, not in the srt policy; self-test `check_hook`), `smoke.py` (`launch_env`, `settings_doc`, items 5 and 19), `run_agent.py` (launch env and a launch check), `gate_gpu.py` (session env). Scripted renders keep `sandbox.env` and `sandbox.wrap`: they still get the run's `HOME` and `TMPDIR` directly.

## 3.1 shape block and env table

In the command block replace the first two env lines with:

```
cd "$RUN/work" && env -i \
  HOME="$OWNER_HOME" PATH="$BENCH_PATH" LANG=en_US.UTF-8 TERM=dumb \
  CLAUDE_CONFIG_DIR="$BENCH/claude-home" \
```

(`TMPDIR` is not set for the CLI.) Replace the row of the env table for `HOME`, `TMPDIR` with:

| `HOME`, `TMPDIR` | For a tool process (render, script): two folders inside the run folder, made empty by S04. For the `claude` process: `HOME` is the owner's real home, read from the user database (`sandbox.real_home`), and `TMPDIR` is not set. The settings file of 3.3 holds a `SessionStart` hook that gives each Bash command of the session `HOME=$RUN/home` and `TMPDIR=$RUN/tmp` | The CLI needs the real `HOME` to read its Keychain login (owner ruling, 2026-11-23, which replaces the ruling of 2026-11-22 for the `claude` process only). A tool that writes to `~` or to the temp folder in a Bash command or a render writes inside the run |

Add after the table: "The hook is the only one in the benchmark. `sandbox.session_hooks(run)` builds it, and `sandbox.hooks_check` compares a settings file with it."

## 3.3 settings

Add to the settings JSON example a top-level `hooks` key and a paragraph after the example:

```json
"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "printf 'export HOME=%s\\nexport TMPDIR=%s\\n' '$RUN/home' '$RUN/tmp' >> \"$CLAUDE_ENV_FILE\""}]}]}
```

"S04 writes this hook into the run file and the setup file, never into the srt policy. `$RUN` is the absolute run folder, single-quoted. S04 refuses a run folder whose path holds a single quote. Hooks run outside the sandbox, but this one only appends two lines to `$CLAUDE_ENV_FILE`, which Claude Code sources before each Bash command. Replace the line of the `~` rule: `~` in a settings file follows the real `HOME` now, but the file still holds absolute paths only."

Replace line 235 (hooks outside the sandbox) ending with: "So S04 fails a template whose project settings hold `hooks`, `apiKeyHelper`, or an `env` name that starts with `ANTHROPIC_` or `CLAUDE_`. The bench hook is allowed in the `--settings` file only. S05 refuses to launch when the `hooks` block of `$RUN/settings.json` is not equal to `sandbox.session_hooks($RUN)`, and when the `claude` environment has a `HOME` other than the real home, or a `HOME` or `TMPDIR` inside the run folder."

Replace the first sentence of the paragraph before the JSON: "`$OWNER_HOME` is the owner's real home folder, read from the user database and never from `$HOME`." (the clause "which points into the run" is removed.)

## 3.4 (setup) and the env check

Line 251: replace "with `HOME` and `TMPDIR` under `tools/<arm>/setup-home/`" with "with the real `HOME` for the `claude` process and the setup settings file's `SessionStart` hook giving Bash `HOME` and `TMPDIR` under `tools/<arm>/setup-home/`". The third condition of `env-check` stays as written: it checks the tool environment (`sandbox.env`), not the `claude` process. Add: "S05 also runs `sandbox.cli_env_check` on the `claude` environment."

## 3.6 login

Replace the two opening sentences of the Login bullet's last part and the Fallback trigger with: "The `claude` process runs with the owner's real `HOME` and `CLAUDE_CONFIG_DIR="$BENCH/claude-home"`. With `HOME` set to the run's `home/` the CLI does not find the Keychain entry and answers 'Not logged in' (verified 2026-11-23); with the real `HOME` and this config folder the login works." Delete the "run-local `HOME`" and "`TMPDIR`" open questions of the list near line 390: both are answered. Keep the fallback (`setup-token`) unchanged; its trigger is now "S03 item 16 fails under the real `HOME`".

## 3.2 items

Item 5. Replace with: "5. The user's own instructions do not load. S03 never edits anything under `~/.claude`. Both launches now have the owner's real `HOME` at the CLI, so the old comparison (run `HOME` against real `HOME`) no longer varies anything. S03 compares the first call's context of a launch whose settings file holds the bench hook with a launch whose settings file lacks it, and the two must agree within 50 tokens: the hook changes nothing the model sees. What keeps the owner's `~/.claude` instructions out of the context is `CLAUDE_CONFIG_DIR=$BENCH/claude-home` and `--setting-sources project`, and the project `CLAUDE.md` and the project skill must load, which S03 checks by asking the session to print a word that only the project file defines."

Note: with the real `HOME`, a user-level `~/.claude/CLAUDE.md` is still not read because `CLAUDE_CONFIG_DIR` replaces it. Item 3 or 4 of S03 (context contents) already checks this; if the owner wants a direct check, add an item that plants a marker word in a scratch config and not in `claude-home`. Not added here.

Item 16 (auth). Add: "It runs under the launch environment, that is, the real `HOME`."

Item 19. Replace with: "19. Home and temp folder. A Bash call prints `$HOME` and `$TMPDIR`. Both come from the `SessionStart` hook: `$HOME` is the run's `home/` and `$TMPDIR` is the run's `tmp/`. A file written to `$HOME` and one written to `$TMPDIR` exist afterwards in those folders, and nothing under the owner's real home changed (`.claude`, `.agents`, `.codex` and the two smoke files). The login of item 16 works with the real `HOME` of the `claude` process."

Add to the S03 self-test list: the exact hook passes and a changed hook fails (`sandbox.hooks_check`); a `claude` environment with the run's `HOME` fails (`sandbox.cli_env_check`); a run folder with a single quote is refused (`sandbox.session_hooks`).

## Lines 281, 408, 597 (benchlib)

- Line 281 (env-check conditions): add "(of the tool environment)" after "`HOME` and `TMPDIR` point inside the run or render folder".
- Line 408 (render folders): unchanged, scripted renders keep `env -i` with `HOME` and `TMPDIR` in the render folder.
- Line 597: add "`sandbox.real_home()`: the owner's home from the user database. `sandbox.session_hooks(folder)`: the `hooks` block of 3.3, raising `ValueError` for a path with a single quote. `sandbox.hooks_check(settings_doc, folder)`: failures when `hooks` is not exactly that block. `sandbox.cli_env(env_map)`: `env_map` with the real `HOME` and no `TMPDIR`. `sandbox.cli_env_check(env_map, folder)`: failures when `HOME` is not the real home or `HOME` or `TMPDIR` lies inside the folder."
- Line 634 (`prepare.py settings`): add "The run and setup files hold the `hooks` block of 3.3. The srt file does not."

## Not verified

No `claude` session was started for this change. The hook shape was tested live by the owner; the scripts only build and compare it. Smoke items 5 and 19 and the gate session leg have not run live with the new env.

Merged into harness.md on 2026-11-23
