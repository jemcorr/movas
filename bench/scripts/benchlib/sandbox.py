"""Tool environment, the `srt` wrapper, fixtures and the run mode (harness 3.1, 3.4, 3.9, 3.10)."""
import hashlib
import json
import os
import pwd
from pathlib import Path

import benchlib

_MODES = ("sandbox", "account", "open")
# Modes with no Seatbelt sandbox: `account` (a separate macOS user, A33) and `open` (the owner's
# own user, A38). Only `account` has the separate user's checks.
UNSANDBOXED = ("account", "open")
_RUN_RULES = {
    "sandbox": ("Shell commands run in a sandbox. They can write in this directory, in $HOME "
                "and in $TMPDIR, which belong to this run, and nowhere else. The only network "
                "address is 127.0.0.1. Do not try to get around that."),
    "account": ("Shell commands run under a user account made for this test. Write only in this "
                "directory, in $HOME and in $TMPDIR, which belong to this run. Nothing blocks the "
                "network, and the rule above still holds: do not use it."),
    "open": ("Shell commands run with no sandbox. Write only in this directory, in $HOME and in "
             "$TMPDIR, which belong to this run, and read nothing outside them but the tool's own "
             "files. Nothing blocks the network, and the rule above still holds: do not use it."),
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


SEATBELT = "seatbelt.sb"
SEATBELT_HOOK = Path(__file__).resolve().parent / "seatbelt_hook.py"
_LOOPBACK = {"127.0.0.1", "localhost"}


def _sb_path(path):
    """A path as an SBPL string literal. Refuses a path with a double quote or a backslash."""
    text = os.path.normpath(os.path.realpath(str(path)))
    if '"' in text or "\\" in text:
        raise ValueError(f"a sandbox path holds a quote or a backslash: {text}")
    return f'"{text}"'


def metal_cache():
    """The user's Metal shader cache folder (`getconf DARWIN_USER_CACHE_DIR` + com.apple.metal), or None."""
    import subprocess  # noqa: PLC0415
    out = subprocess.run(["getconf", "DARWIN_USER_CACHE_DIR"], capture_output=True, text=True, check=False).stdout.strip()
    return os.path.join(out, "com.apple.metal") if out else None


def seatbelt_profile(sbox):
    """Return the Seatbelt profile text of a sandbox block (rubric A38).

    `sbox` is the `sandbox` block of 3.3: `filesystem.allowRead`, `allowWrite`, `denyRead`
    and `network.allowedDomains`. The profile allows by default and then denies: file reads under
    each `denyRead` root but the `allowRead` roots (the denied root's own directory entry stays
    readable, because the browser canonicalizes it), every file write but the `allowWrite` roots
    and /dev, every outbound connection but loopback, AppleEvents, and the keychain and pasteboard
    services. Writes may also go to the user's Metal shader cache: without it the GPU recompiles
    its shaders on every render (2026-11-23: a 90-frame preview took 3.4 s in place of 0.9 s).
    Only loopback domains are accepted. macOS refuses a nested sandbox under any profile
    with a deny rule, so a browser must run with --no-sandbox inside this one (the arm's wrapper).
    """
    fs, net = sbox["filesystem"], sbox["network"]
    extra = set(net.get("allowedDomains") or []) - _LOOPBACK
    if extra:
        raise ValueError(f"the Seatbelt profile allows loopback only, the policy asks for {sorted(extra)}")
    deny_read = [_sb_path(p) for p in fs.get("denyRead") or []]
    allow_read = [_sb_path(p) for p in fs.get("allowRead") or []]
    allow_write = [_sb_path(p) for p in fs.get("allowWrite") or []]
    lines = ["(version 1)", "; Bench Seatbelt profile, rubric A38. Generated by benchlib/sandbox.py.", "(allow default)"]
    if deny_read:
        lines.append("(deny file-read-data " + " ".join(f"(subpath {p})" for p in deny_read) + ")")
        lines.append("(allow file-read-data " + " ".join([f"(literal {p})" for p in deny_read]
                                                          + [f"(subpath {p})" for p in allow_read]) + ")")
    lines.append("(deny file-write*)")
    metal = metal_cache()
    extra_write = ['(subpath "/dev")'] + ([f"(subpath {_sb_path(metal)})"] if metal else [])
    lines.append("(allow file-write* " + " ".join([f"(subpath {p})" for p in allow_write] + extra_write) + ")")
    lines.append("(deny network-outbound)")
    lines.append('(allow network-outbound (remote ip "localhost:*") (remote unix-socket))')
    lines.append("(deny appleevent-send)")
    lines.append('(deny mach-lookup (global-name "com.apple.SecurityServer") (global-name "com.apple.securityd.xpc") '
                 '(global-name-prefix "com.apple.pasteboard") (global-name "com.apple.coreservices.appleevents"))')
    return "\n".join(lines) + "\n"


def write_seatbelt(folder, sbox):
    """Write `<folder>/seatbelt.sb` from the sandbox block, read-only, replacing an older one. Returns the path.

    The folder itself must stay outside the profile's write roots, so a run cannot change its profile."""
    folder = Path(folder)
    path = folder / SEATBELT
    real = os.path.realpath(str(path))
    for root in sbox["filesystem"].get("allowWrite") or []:
        base = os.path.realpath(str(root))
        if real == base or real.startswith(base.rstrip("/") + "/"):
            raise ValueError(f"the profile {path} would be writable from inside it ({root})")
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / (SEATBELT + ".new")
    tmp.write_text(seatbelt_profile(sbox), encoding="utf-8")
    os.chmod(tmp, 0o444)
    os.replace(tmp, path)
    return path


def seatbelt_hook(folder):
    """The `PreToolUse` hook block that runs every Bash command of the run inside its profile (A38)."""
    run = os.path.normpath(os.path.abspath(str(folder)))
    for text in (run, str(SEATBELT_HOOK)):
        if "'" in text:
            raise ValueError(f"a hook path contains a single quote: {text}")
    command = f"/usr/bin/python3 -I '{SEATBELT_HOOK}' '{run}/{SEATBELT}' || exit 2"
    return [{"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}]


def seatbelt_approve(folder):
    """The `PermissionRequest` hook block that approves only the wrapped form of a Bash command (A38)."""
    run = os.path.normpath(os.path.abspath(str(folder)))
    command = f"/usr/bin/python3 -I '{SEATBELT_HOOK}' --approve '{run}/{SEATBELT}'"
    return [{"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}]


def current():
    """The run mode, or `sandbox` before log/run-mode.json exists."""
    if (Path(benchlib.BENCH) / "log" / "run-mode.json").is_file():
        return mode()
    return "sandbox"


def session_hooks(folder, seatbelt=False):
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
    out = {"SessionStart": [{"hooks": [{"type": "command", "command": command}]}]}
    if seatbelt:
        out["PreToolUse"] = seatbelt_hook(folder)
        out["PermissionRequest"] = seatbelt_approve(folder)
    return out


def hooks_check(settings_doc, folder, run_mode=None):
    """Return the failures of the `hooks` block of a run settings file: it must equal `session_hooks`,
    with the Seatbelt hook in the sandbox mode (A38) and without it in the other modes."""
    run_mode = current() if run_mode is None else run_mode
    want = session_hooks(folder, seatbelt=run_mode == "sandbox")
    fails = []
    if settings_doc.get("hooks") != want:
        fails.append("the settings file hooks are not exactly the bench hooks")
    if run_mode == "sandbox" and not (Path(folder) / SEATBELT).is_file():
        fails.append(f"{Path(folder) / SEATBELT} is missing, so every Bash command would be refused")
    return fails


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
    """Return `sandbox`, `account` or `open` from `log/run-mode.json`. Raises when the file is missing."""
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
    """Return the argv that runs `argv` inside the folder's Seatbelt profile (`seatbelt.sb`, rubric A38).

    In the account and open modes the argv comes back unchanged. The argv also comes back
    unchanged when `unsandboxed_reason` is given, `folder/work` is a fixture, the arm has a
    `loopback_switch`, and `always_sandboxed` is not true. The `run_mode` keyword is optional:
    when None, `mode()` is read. A missing profile raises FileNotFoundError.
    """
    if run_mode is None:
        run_mode = mode()
    if run_mode in UNSANDBOXED:
        return list(argv)
    arm = _arm(arm_json)
    if (unsandboxed_reason and is_fixture(Path(folder) / "work")
            and arm.get("loopback_switch") and not arm.get("always_sandboxed")):
        return list(argv)
    profile = Path(folder) / SEATBELT
    if not profile.is_file():
        raise FileNotFoundError(f"{profile} is missing; prepare.py writes it with the folder's policy")
    return ["sandbox-exec", "-f", str(profile), *[str(a) for a in argv]]
