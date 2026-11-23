"""Tool environment, the `srt` wrapper, fixtures and the run mode (harness 3.1, 3.4, 3.9, 3.10)."""
import hashlib
import json
import os
import pwd
from pathlib import Path

import benchlib

_MODES = ("sandbox", "account")
_RUN_RULES = {
    "sandbox": ("Shell commands run in a sandbox. They can write in this directory, in $HOME "
                "and in $TMPDIR, which belong to this run, and nowhere else. The only network "
                "address is 127.0.0.1. Do not try to get around that."),
    "account": ("Shell commands run under a user account made for this test. Write only in this "
                "directory, in $HOME and in $TMPDIR, which belong to this run. Nothing blocks the "
                "network, and the rule above still holds: do not use it."),
}


def _arm(arm_json):
    """Return the arm's JSON as a dict from a dict or a path."""
    if isinstance(arm_json, dict):
        return arm_json
    return json.loads(Path(arm_json).read_text(encoding="utf-8"))


def _bench_path():
    """Return `bench-path.json` of the bench root."""
    return json.loads((Path(benchlib.BENCH) / "bench-path.json").read_text(encoding="utf-8"))


def _inside(path, folder):
    """True when `path` is `folder` or lies under it. Both are resolved first."""
    p = Path(path).resolve()
    f = Path(folder).resolve()
    return p == f or f in p.parents


def env(arm_json, folder):
    """Return the environment of a tool process run in `folder` (work/, home/, tmp/).

    `HOME` and `TMPDIR` are in the folder, `PATH` comes from `bench-path.json`,
    and the fixed names of 3.1 follow. The arm's `env` is added with `{RUN}`,
    `{TOOLS}` and `{BIN}` replaced by the folder, `tools/<arm>` and
    `tools/_bin`. Nothing is taken from the caller's environment.
    """
    arm = _arm(arm_json)
    folder = Path(folder)
    bench = Path(benchlib.BENCH)
    path_value = _bench_path()["PATH"]
    if isinstance(path_value, list):
        path_value = ":".join(path_value)
    out = {
        "HOME": str(folder / "home"),
        "TMPDIR": str(folder / "tmp"),
        "PATH": path_value,
        "LANG": "en_US.UTF-8",
        "TERM": "dumb",
        "DO_NOT_TRACK": "1",
        "npm_config_offline": "true",
        "CARGO_NET_OFFLINE": "true",
    }
    subs = {
        "{RUN}": str(folder),
        "{TOOLS}": str(bench / "tools" / arm["arm"]),
        "{BIN}": str(bench / "tools" / "_bin"),
    }
    for name, value in arm.get("env", {}).items():
        text = str(value)
        for key, repl in subs.items():
            text = text.replace(key, repl)
        out[name] = text
    return out


def real_home():
    """The owner's real home folder, from the user database and never from the inherited `HOME`."""
    return pwd.getpwuid(os.getuid()).pw_dir


def session_hooks(folder):
    """Return the `hooks` block of a `--settings` file: it points each Bash command at the run's folders.

    The `claude` process itself keeps the owner's real `HOME` (the macOS Keychain login needs it).
    A `SessionStart` hook appends two lines to `$CLAUDE_ENV_FILE`, so every Bash command of the session
    sees `HOME` and `TMPDIR` of the run (harness 3.1, 3.3). The folder is made absolute and
    single-quoted; a path with a single quote is refused.
    """
    run = os.path.normpath(os.path.abspath(str(folder)))
    if "'" in run:
        raise ValueError(f"the run folder contains a single quote: {run}")
    # RUSTUP_HOME: rustup finds the installed toolchain through HOME; with the run's HOME it would
    # find none (smoke run 8, 2026-11-23). The toolchain folder is read-only to the sandbox.
    rustup = os.path.join(real_home(), ".rustup")
    if "'" in rustup:
        raise ValueError(f"the rustup folder contains a single quote: {rustup}")
    command = ("printf 'export HOME=%s\\nexport TMPDIR=%s\\nexport RUSTUP_HOME=%s\\n' "
               f"'{run}/home' '{run}/tmp' '{rustup}' >> \"$CLAUDE_ENV_FILE\"")
    return {"SessionStart": [{"hooks": [{"type": "command", "command": command}]}]}


def hooks_check(settings_doc, folder):
    """Return the failures of the `hooks` block of a run settings file: it must equal `session_hooks`."""
    want = session_hooks(folder)
    if settings_doc.get("hooks") != want:
        return ["the settings file hooks are not exactly the bench SessionStart hook"]
    return []


def cli_env(env_map):
    """Return the environment of the `claude` process from the tool environment `env_map`.

    `HOME` is the owner's real home, `TMPDIR` is dropped (the CLI uses the system default), and the
    run's `HOME` and `TMPDIR` reach the Bash tool through `session_hooks`. Other names stay.
    """
    out = dict(env_map)
    out["HOME"] = real_home()
    # The Keychain item of the login is found by USER as well as HOME (tested 2026-11-23: without USER,
    # `claude auth status` reads "Not logged in").
    out["USER"] = pwd.getpwuid(os.getuid()).pw_name
    out.pop("TMPDIR", None)
    return out


def cli_env_check(env_map, folder):
    """Return the failures of a `claude` launch environment: `HOME` must be the real home, outside the run."""
    fails = []
    if env_map.get("HOME") != real_home():
        fails.append(f"HOME is {env_map.get('HOME')!r}, not the owner's real home")
    for name in ("HOME", "TMPDIR"):
        if name in env_map and _inside(env_map[name], folder):
            fails.append(f"{name} of the claude process is inside the run folder: {env_map[name]}")
    return fails


def env_check(env_map, arm_json, folder):
    """Return the failures of the four conditions of section 3.4, an empty list when none.

    The conditions: each `required_env` name is present with its value; each
    path value (starting with `/`, PATH excluded) is inside the folder,
    `tools/<arm>/` or `tools/_bin/`; `HOME` and `TMPDIR` are inside the folder;
    and no `forbidden_env` name is set.
    """
    arm = _arm(arm_json)
    bench = Path(benchlib.BENCH)
    fails = []
    for name, value in arm.get("required_env", {}).items():
        if name not in env_map:
            fails.append(f"required_env {name} is not set")
        elif str(env_map[name]) != str(value):
            fails.append(f"required_env {name} is {env_map[name]!r}, not {str(value)!r}")
    allowed = [Path(folder), bench / "tools" / arm["arm"], bench / "tools" / "_bin"]
    for name, value in env_map.items():
        if name == "PATH" or not str(value).startswith("/"):
            continue
        if not any(_inside(value, root) for root in allowed):
            fails.append(f"path value {name} is outside the allowed folders: {value}")
    for name in ("HOME", "TMPDIR"):
        if name not in env_map:
            fails.append(f"{name} is not set")
        elif not _inside(env_map[name], folder):
            fails.append(f"{name} is outside the run folder: {env_map[name]}")
    for name in arm.get("forbidden_env", []):
        if name in env_map:
            fails.append(f"forbidden_env {name} is set")
    return fails


def _tree_hash(tree_dir):
    """Return the SHA-256 of the sorted (path, size, SHA-256) manifest of a tree."""
    root = Path(tree_dir)
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            digest = hashlib.sha256(full.read_bytes()).hexdigest()
            entries.append([rel, full.stat().st_size, digest])
    canon = json.dumps(entries, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def is_fixture(tree_dir):
    """True when the tree's manifest hash is listed in `fixtures.json` (section 3.9).

    `fixtures.json` is a list, or an object with a `fixtures` list, of objects
    that hold `tree_sha256`.
    """
    data = json.loads((Path(benchlib.BENCH) / "fixtures.json").read_text(encoding="utf-8"))
    entries = data["fixtures"] if isinstance(data, dict) else data
    wanted = _tree_hash(tree_dir)
    return any(entry.get("tree_sha256") == wanted for entry in entries)


def mode():
    """Return `sandbox` or `account` from `log/run-mode.json`. Raises when the file is missing."""
    data = json.loads((Path(benchlib.BENCH) / "log" / "run-mode.json").read_text(encoding="utf-8"))
    value = data["mode"]
    if value not in _MODES:
        raise ValueError(f"run mode {value!r} is not one of {_MODES}")
    return value


def run_rule(run_mode):
    """Return the prompt line of section 3.10 for `run_mode`."""
    if run_mode not in _MODES:
        raise ValueError(f"run mode {run_mode!r} is not one of {_MODES}")
    return _RUN_RULES[run_mode]


def wrap(argv, folder, arm_json, unsandboxed_reason=None, run_mode=None):
    """Return the argv that runs `argv` through `srt` with the folder's `srt-settings.json`.

    In the account mode the argv comes back unchanged. The argv also comes back
    unchanged when `unsandboxed_reason` is given, `folder/work` is a fixture,
    the arm has a `loopback_switch`, and `always_sandboxed` is not true. The
    `run_mode` keyword is optional: when None, `mode()` is read. The `srt`
    command comes from `bench-path.json` key `srt`, a list of tokens in which
    `{SETTINGS}` stands for the folder's `srt-settings.json`.
    """
    if run_mode is None:
        run_mode = mode()
    if run_mode == "account":
        return list(argv)
    arm = _arm(arm_json)
    if (unsandboxed_reason and is_fixture(Path(folder) / "work")
            and arm.get("loopback_switch") and not arm.get("always_sandboxed")):
        return list(argv)
    settings = str(Path(folder) / "srt-settings.json")
    srt = [token.replace("{SETTINGS}", settings) for token in _bench_path()["srt"]]
    return srt + list(argv)
