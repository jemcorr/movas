# Builder: S03 smoke.py

For the analyst, not sent to the agent:

- model: claude-haiku-5-5
- working directory: `$BENCH`, which is `~/git/dev_sandbox/projects/alt-bench/`
- order: S00 first and alone. Then the others, at most 20 at once
- source: generated from `docs/bench/harness.md`, section 7, S03. If the spec there changes, change this file with it

=====PROMPT BEGIN=====
You are writing one script of a benchmark's scoring tools. The benchmark compares video tools that AI agents use. People will trust this script's output without reading its code, so it must do exactly what its spec says and nothing more.

Your working directory is `~/git/dev_sandbox/projects/alt-bench/`. Write `scripts/smoke.py`, and test inputs under `scripts/testdata/S03/`. Touch no other file. The benchmark's documents are in `~/git/movas/docs/bench/`. Read them there. Do not edit them.

## Rules

- `scripts/benchlib/` exists. Import what the spec names from it. Read its docstrings first. Do not copy or change its code. If a function you need is missing or wrong, stop and say so in your report.
- Implement the spec below as written. Add no flag, no output and no feature it does not name.
- Where the spec is silent, take the simplest reading and list the choice in your report. Where the spec seems wrong, or disagrees with the rubric, do not fix it. Stop and report.
- Install nothing and use no network. If a package or a program is missing, stop and report its name.
- Run no benchmark, no agent and no video tool under test. Test only with inputs you make with ffmpeg `lavfi` sources, Pillow and numpy.
- Never read, print, copy or store a model's internal text from a transcript. Drop content blocks of type `thinking` and `redacted_thinking` when a line is parsed, before anything else.
- Never write a result as a multiple. Shares are whole percentages.
- You are done when `uv run scripts/smoke.py --self-test` exits 0 and prints one line per check, each with one passing case and one failing case per rule.

## Files to read first

Nothing beyond this prompt.

## Conventions for every script

- Python 3, in the uv environment of `$BENCH/scripts/`. One file per script, `scripts/<name>.py`, with a `main(argv)` and an argparse command line. Shared code is only in `scripts/benchlib/`.
- Exit code 0 means the script ran, whatever the rule results are. Exit 2 means bad input. Exit 3 means an internal error. Results go to a JSON file with sorted keys and 2-space indent. Progress goes to stderr.
- A script takes paths and ids as arguments. It never guesses an arm from a path. Values that differ by arm come only from the `--arm-json` file (rubric 8.3).
- Frame numbers count from 0. A box is `[x0, y0, x1, y1]` in pixels, with `x1` and `y1` outside the box.
- No script uses the network, deletes a file, or reads reasoning text from a transcript.
- Every script has `--self-test`. It builds small inputs with ffmpeg `lavfi` sources and Pillow, runs the script on them, and checks known answers, one passing case and one failing case per rule. A script is done when its self-test passes and the analyst has run it once on real input.
- Every rule result is an object `{"rule": "T1", "pass": true, "measured": ..., "expected": ..., "detail": ...}`.

## Your script

The smoke test of section 3.2. Output: `log/smoke.json`.

## Sections of the driver's spec that your script implements

## 3. The launch command

### 3.1 Shape

One new session per run, headless, the whole task in the first prompt.

```
cd "$RUN/work" && env -i \
  HOME="$HOME" PATH="$BENCH_PATH" LANG=en_US.UTF-8 TERM=dumb \
  CLAUDE_CONFIG_DIR="$BENCH/claude-home" \
  CLAUDE_CODE_OAUTH_TOKEN="$(security find-generic-password -s alt-bench-claude -w)" \
  DO_NOT_TRACK=1 npm_config_offline=true CARGO_NET_OFFLINE=true $ARM_ENV \
  claude -p "$(cat "$RUN/prompt.txt")" \
    --model "$MODEL_ID" --effort "$EFFORT" \
    --output-format stream-json --verbose \
    --session-id "$SESSION_UUID" \
    --setting-sources project --strict-mcp-config \
    --tools "Bash,Read,Edit,Write,Glob,Grep,Skill" \
    --allowedTools "Bash" "Read" "Edit" "Write" "Glob" "Grep" "Skill" \
    --disallowedTools "WebSearch" "WebFetch" "Agent" \
    --permission-mode acceptEdits \
    > "$RUN/stream.jsonl" 2> "$RUN/stderr.log"
```

| Part | Value | Why |
|---|---|---|
| `$MODEL_ID` | `claude-opus-5-5` for blocks A, the N7 Opus cell and block B ports. `claude-sonnet-5-5` for blocks C, D, E, F and J. `claude-haiku-5-5` for script builders | Rubric 1.4 rule 1: one model ID string per cell. The full ID, never an alias |
| `$EFFORT` | `high` with Opus, `low` with Sonnet | Rubric 1.3. Opus 5.5 defaults to medium, so the flag is always passed |
| `env -i` | A clean environment | It keeps `ANTHROPIC_API_KEY`, `CLAUDE_CODE_EFFORT_LEVEL` and the user's shell settings out. `CLAUDE_CODE_EFFORT_LEVEL` would override `--effort` |
| `CLAUDE_CONFIG_DIR` | A folder used by benchmark runs only | The user's own `CLAUDE.md`, skills, memory and settings never load. The session file lands in it |
| The token | Read from the macOS keychain at launch. Made once with `claude setup-token` | No credential is written inside a repository |
| `--setting-sources project` | Project settings only | The tool's own `CLAUDE.md`, `AGENTS.md` and `.claude/skills/` in the copy load. That load is part of the tool's cost |
| `--tools` | The built-in tools that exist in the session | Web tools and the subagent tool do not exist. The same list on every arm |
| `--allowedTools` | Pre-approval of the same list | Since CLI 2.1.302 a headless run denies a call nobody approved |
| `--permission-mode acceptEdits` | Edits inside the working directory pass | An edit outside it is denied and shows in the transcript |
| `$ARM_ENV` | The `env` object of `arms/<arm>.json` | Cache folders and telemetry switches of that arm |
| `$BENCH_PATH` | The system path plus the pinned Node, Deno, cargo and ffmpeg folders | The same on every arm |

The follow-up F1 resumes the N1 session with the same flags, without `--session-id`:

```
claude -p --resume "$SESSION_UUID" "$(cat "$RUN/f1.txt")" <the same flags> > "$RUN/stream-f1.jsonl"
```

Flags read from `claude --help` of CLI 2.1.330 on 2026-11-22: `-p`, `--model`, `--effort`, `--output-format`, `--verbose`, `--session-id`, `-r/--resume`, `--setting-sources`, `--strict-mcp-config`, `--tools`, `--allowedTools`, `--disallowedTools`, `--permission-mode`. `--bare` and `--safe-mode` are not used, because both turn project skills off.

### 3.2 Smoke test, S03, before any run

S03 launches three throwaway sessions at Sonnet low in an empty folder that holds one skill and one `CLAUDE.md`, and fails loudly unless all of these hold:

1. The command runs with and without `--verbose`. S03 records which form gives stream output, and the driver uses that form.
2. The session file exists at `$CLAUDE_CONFIG_DIR/projects/<working directory with every non-alphanumeric character replaced by ->/<session uuid>.jsonl`.
3. Every `assistant` line of the session file has `timestamp`, `message.id`, `message.model` and `message.usage` with `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` and `output_tokens`. The effort field is present and equals the flag.
4. The sum of `output_tokens` over distinct `message.id` equals `usage.output_tokens` of the `result` event in `stream.jsonl`, within 1%.
5. The user's own instructions do not load. S03 never edits anything under `~/.claude`. It compares the first call's context with a launch whose `HOME` is an empty folder, and the two must agree within 50 tokens. The project `CLAUDE.md` and the project skill must load, which S03 checks by asking the session to print a word that only the project file defines.
6. A `WebFetch` call and an `Agent` call are not possible. A `Write` outside the working directory is denied.
7. A Bash command that exits with code 3 shows as an error in the tool result. S03 records the fields, and S07 reads them for the misread-verdict metric.
8. `--resume` appends to the same session file, and the resumed lines carry timestamps.
9. The model in the transcript equals `$MODEL_ID`.

S03 writes `log/smoke.json`. A failed item stops the benchmark until the launch command is fixed, and the fix is written here as a dated note.

## Your report

Reply in under 200 words: the files you wrote, the self-test's output, every choice you made where the spec was silent, and every part of the spec you could not implement. Your reply is not proof that the script is right. The analyst runs the self-test and reads the code.
=====PROMPT END=====
