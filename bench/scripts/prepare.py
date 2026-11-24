"""Prepare step of the alt-bench harness (S04).

Writes the template manifests and checks, the run clones, the sandbox settings
of a run, a setup or a scripted render, the launch environment check and the
folder locks of the account mode. Harness 3.3, 3.4, 3.9, 3.10 and 4 step 2.
Rubric 1.4 rule 4, 7.1, A12, A24 and A33.

Exit codes: 0 the script ran (rule results are in its output), 2 bad input or
a stop rule of the spec, 3 internal error.
"""
import argparse
import contextlib
import io
import json
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import traceback
from pathlib import Path

import benchlib
from benchlib import record, sandbox

HERE = Path(__file__).resolve().parent
TESTDATA = HERE / "testdata" / "S04"
LOOPBACK = ["127.0.0.1", "localhost"]
RUN_ID = re.compile(r"^(?P<round>[^-]+)-(?P<block>[^-]+)-(?P<cell>[^-]+)-(?P<arm>[^-]+)-r(?P<rep>\d+)$")
DENY_HOME = [".claude", ".agents", ".ssh", ".config", "Library"]
# The bench lives inside the movas repository (owner ruling 2026-11-23). Agents may not read the
# repository (rubric, brief, research, movas source), so every top-level entry of it except bench/
# is denied by name. A deny on git/movas itself would also cover the run folders under bench/.
MOVAS_REL = "git/movas"


def movas_denies(h):
    """Return the home-relative paths of every top-level entry of the movas repository except bench/."""
    root = Path(f"/{h}".replace("//", "/")) / MOVAS_REL
    try:
        names = sorted(n.name for n in root.iterdir() if n.name != "bench")
    except OSError:
        names = []
    return [f"{MOVAS_REL}/{n}" for n in names]
DENY_BENCH_READ = ["scorer-private", "templates", "arms", "claude-home", "scripts", "order", "render",
                   "sealed-work", "review", "gate", "log", "skills"]
DENY_BENCH_EDIT = ["assets", "tools"]
SETUP_OWN_READ = ("templates", "skills")
ASSET_LINE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")


class Stop(Exception):
    """Bad input, or a stop rule of the spec. Exit 2."""


# ---------- small helpers ----------

def bench():
    """The bench root, read at call time so the self-test can replace it."""
    return Path(benchlib.BENCH)


def normal(path):
    """Return the normalised absolute string of a path, without resolving links."""
    return os.path.normpath(os.path.abspath(str(path)))


def inside(path, folder):
    """True when `path` is `folder` or lies under it."""
    p = normal(path)
    f = normal(folder)
    return p == f or p.startswith(f.rstrip("/") + "/")


def uniq(seq):
    """Return the items of `seq` once each, in their first order."""
    out = []
    for item in seq:
        if item not in out:
            out.append(item)
    return out


def owner_home():
    """The owner's real home folder, from the user database, never from $HOME (section 3.3)."""
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def load_json(path, what):
    """Parse a JSON file, or stop when it is missing."""
    p = Path(path)
    if not p.is_file():
        raise Stop(f"{what} is missing: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path, obj):
    """Write `obj` with sorted keys and 2-space indent, creating the folder."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def emit(obj):
    """Print the rule results to stdout as JSON with sorted keys and 2-space indent."""
    print(json.dumps(obj, sort_keys=True, indent=2))


def rule(rule_id, passed, measured, expected, detail=""):
    """Return one rule result object (harness 1.x result shape)."""
    return {"detail": detail, "expected": expected, "measured": measured,
            "pass": bool(passed), "rule": rule_id}


def current_mode():
    """The run mode from log/run-mode.json. Before the decision it is `sandbox` (see report)."""
    if (bench() / "log" / "run-mode.json").is_file():
        return sandbox.mode()
    return "sandbox"


# ---------- trees ----------

def walk_entries(root):
    """Return (entries, symlinks) of a tree. Entries are [path, size, sha256] of regular files, sorted."""
    root = Path(root)
    entries = []
    links = []
    if not root.is_dir():
        return entries, links
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            full = Path(dirpath) / name
            if full.is_symlink():
                links.append(full.relative_to(root).as_posix())
        for name in filenames:
            full = Path(dirpath) / name
            if full.is_symlink():
                continue
            entries.append([full.relative_to(root).as_posix(), full.stat().st_size, record.sha256(full)])
    entries.sort()
    return entries, sorted(links)


def tree_hash(entries):
    """SHA-256 of the canonical JSON of a list of [path, size, sha256] entries."""
    import hashlib
    canon = json.dumps(entries, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def loose_links(links, arm_json):
    """Symbolic links outside the arm's install_globs. A package manager's own links (npm's
    node_modules/.bin) belong to the install; rule 1.4-4 is about the project's files."""
    from fnmatch import fnmatch  # noqa: PLC0415
    globs = (arm_json or {}).get("install_globs", [])
    return [ln for ln in links if not any(fnmatch(ln if isinstance(ln, str) else ln[0], g) for g in globs)]


def docs_entries(tpl, globs):
    """Entries of the files of a template that match the arm's docs_globs."""
    found = set()
    for pattern in globs:
        for p in Path(tpl).glob(pattern):
            if p.is_file() and not p.is_symlink():
                found.add(p)
    return sorted([p.relative_to(tpl).as_posix(), p.stat().st_size, record.sha256(p)] for p in found)


def assets_check(tree):
    """Check `tree/assets/` against `assets/MANIFEST.sha256`. Return (pass, detail)."""
    tree = Path(tree)
    manifest = tree / "assets" / "MANIFEST.sha256"
    if not manifest.is_file():
        return False, "assets/MANIFEST.sha256 is missing"
    listed = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        m = ASSET_LINE.match(line)
        if not m:
            return False, f"bad manifest line: {line!r}"
        listed[m.group(2)] = m.group(1)
    wrong = []
    for rel, digest in sorted(listed.items()):
        f = tree / "assets" / rel
        if not f.is_file() or record.sha256(f) != digest:
            wrong.append(rel)
    present = {e[0] for e in walk_entries(tree / "assets")[0] if e[0] != "MANIFEST.sha256"}
    extra = sorted(present - set(listed))
    missing = sorted(set(listed) - present)
    ok = not (wrong or extra or missing)
    return ok, f"wrong={wrong} extra={extra} missing={missing}"


def tree_modes(root):
    """The folder and every entry under it, symlinks left out. The list is built before any change."""
    root = Path(root)
    paths = [root]
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            paths.append(Path(dirpath) / name)
    return [p for p in paths if not p.is_symlink()]


def set_owner_write(root, on):
    """Take (on=False) or restore (on=True) the owner write bit of every entry. Return the count changed."""
    changed = 0
    for p in tree_modes(root):
        mode = p.stat().st_mode
        if on and not mode & stat.S_IWUSR:
            p.chmod(mode | stat.S_IWUSR)
            changed += 1
        elif not on and mode & stat.S_IWUSR:
            p.chmod(mode & ~stat.S_IWUSR)
            changed += 1
    return changed


def writable_count(root):
    """How many entries under `root` have the owner write bit."""
    return sum(1 for p in tree_modes(root) if p.stat().st_mode & stat.S_IWUSR)


# ---------- arms and bench-path ----------

def load_arm(arm):
    """The arm's JSON, or None for `--arm none`."""
    if arm == "none":
        return None
    return load_json(bench() / "arms" / f"{arm}.json", f"arms/{arm}.json")


def arm_names():
    """Every arm that has a JSON file in arms/."""
    folder = bench() / "arms"
    return sorted(p.stem for p in folder.glob("*.json")) if folder.is_dir() else []


def abs_root(value, what):
    """An absolute path from a JSON value. A path that starts with `~` or is relative stops the run."""
    if not isinstance(value, str) or not value.startswith("/"):
        raise Stop(f"{what} must be an absolute path, not {value!r}")
    return normal(value)


# ---------- sandbox settings (harness 3.3, 3.4, 3.9) ----------

def check_reads(allow_read, deny):
    """Stop when a read root lies under a path that a Read deny rule names (harness 3.3, A24)."""
    for rule_text in deny:
        if not rule_text.startswith("Read(/"):
            continue
        denied = rule_text[len("Read("):-len("/**)")][1:]
        for root in allow_read:
            if inside(root, denied):
                raise Stop(f"read root {root} lies under {denied}, which the deny rule {rule_text} names")


def policy(folder, arm, phase, mode, srt):
    """Return (sandbox block, deny rules, bench-path) of one folder. Harness 3.3 (run), 3.4 (setup), 3.9 (srt)."""
    b = normal(bench())
    h = normal(owner_home())
    r = normal(folder)
    arm_json = load_arm(arm)
    if phase == "setup" and arm_json is None:
        raise Stop("--phase setup needs an arm")
    bp = load_json(bench() / "bench-path.json", "bench-path.json")
    home_roots = [root for root in (abs_root(x, "bench-path read_roots") for x in bp.get("read_roots", []))
                  if inside(root, h)]
    arm_roots = []
    if arm_json is not None:
        arm_roots = [abs_root(x, "sandbox.read_roots") for x in arm_json.get("sandbox", {}).get("read_roots", [])]
    others = [a for a in arm_names() if a != arm]
    if phase == "run":
        allow_write = [f"{r}/work", f"{r}/home", f"{r}/tmp"]
        deny_read = [h]
        allow_read = [f"{r}/work", f"{r}/home", f"{r}/tmp", f"{b}/assets"]
        if arm_json is not None:
            allow_read.append(f"{b}/tools/{arm}")
        allow_read.append(f"{b}/tools/_bin")
        domains = list(LOOPBACK)
        enabled = mode not in sandbox.UNSANDBOXED
    else:
        allow_write = [f"{b}/tools/{arm}", f"{b}/templates/{arm}"]
        allow_read = allow_write + [f"{b}/assets", f"{b}/tools/_bin", f"{b}/skills/{arm}"]
        deny_read = [h]
        domains = LOOPBACK + list(arm_json.get("setup", {}).get("domains", []))
        enabled = True
    allow_read = uniq(allow_read + home_roots + arm_roots)
    deny = [f"Read(/{h}/{p}/**)" for p in DENY_HOME + movas_denies(h)]
    if phase == "setup":
        # Setup reads its own arm's templates/ and skills/ (3.4). Every other arm's stay denied.
        deny += [f"Read(/{b}/{p}/**)" for p in DENY_BENCH_READ if p not in SETUP_OWN_READ]
        deny += [f"Read(/{b}/{p}/{o}/**)" for p in SETUP_OWN_READ for o in others]
    else:
        deny += [f"Read(/{b}/{p}/**)" for p in DENY_BENCH_READ]
    if phase == "setup":
        # The CLI turns Edit denies into sandbox write denies, which win over allowWrite: setup writes
        # its own tools/<arm>/ (3.4), so only the other entries of tools/ are denied.
        tools = bench() / "tools"
        entries = sorted({x.name for x in tools.iterdir() if x.is_dir()} | set(others)) if tools.is_dir() else others
        deny += [f"Edit(/{b}/{p}/**)" for p in DENY_BENCH_EDIT if p != "tools"]
        deny += [f"Edit(/{b}/tools/{t}/**)" for t in entries if t != arm]
    else:
        deny += [f"Edit(/{b}/{p}/**)" for p in DENY_BENCH_EDIT]
    deny += [f"Read(/{b}/tools/{o}/**)" for o in others]
    sbox = {
        "allowUnsandboxedCommands": False,
        "enabled": enabled,
        "excludedCommands": [],
        "failIfUnavailable": True,
        "filesystem": {"allowRead": allow_read, "allowWrite": uniq(allow_write), "denyRead": deny_read},
        "network": {"allowLocalBinding": True, "allowedDomains": domains, "strictAllowlist": True},
    }
    return sbox, deny, bp


def to_srt(sbox, keys):
    """Rename every leaf of the sandbox block with the srt key names of bench-path.json (harness 3.9)."""
    out = {}

    def leaves(d, prefix=""):
        for k, v in d.items():
            if isinstance(v, dict):
                yield from leaves(v, f"{prefix}{k}.")
            else:
                yield f"{prefix}{k}", v

    for dotted, value in leaves(sbox):
        if dotted not in keys:
            raise Stop(f"bench-path.json srt_keys has no srt name for {dotted}")
        if keys[dotted] is None:
            # srt has no such setting (harness 3.9): srt always enforces, never runs a command
            # unsandboxed, and has no excluded commands. Only these four may be dropped.
            if dotted not in SRT_NO_EQUIVALENT:
                raise Stop(f"bench-path.json srt_keys drops {dotted}, which srt must enforce")
            if dotted == "enabled" and value is not True:
                raise Stop("an srt policy with the sandbox disabled is refused")
            if dotted == "excludedCommands" and value:
                raise Stop("srt has no excluded commands, and the policy lists some")
            if dotted == "allowUnsandboxedCommands" and value is not False:
                raise Stop("srt cannot allow unsandboxed commands, and the policy asks for it")
            continue
        node = out
        parts = keys[dotted].split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    # srt 0.0.83 refuses a settings file without these two lists; empty adds no permission.
    if keys.get("network.allowedDomains") == "network.allowedDomains":
        out.setdefault("network", {}).setdefault("deniedDomains", [])
        out.setdefault("filesystem", {}).setdefault("denyWrite", [])
    return out


def settings_for(folder, arm, phase, mode, srt):
    """Return the settings object of one folder: the run or setup file, or the srt policy."""
    sbox, deny, bp = policy(folder, arm, phase, mode, srt)
    if srt:
        keys = bp.get("srt_keys")
        if keys is None:
            raise Stop("bench-path.json has no srt_keys: setup has not recorded the key names of srt")
        return to_srt(sbox, keys)
    check_reads(sbox["filesystem"]["allowRead"], deny)
    # Setup gives Bash HOME and TMPDIR under tools/<arm>/setup-home/, never inside the template (3.4).
    hook_root = bench() / "tools" / arm / "setup-home" if phase == "setup" else folder
    # A38: in the sandbox mode a run's Bash commands go through the bench Seatbelt profile (a
    # PreToolUse hook), because the CLI's sandbox cannot start the browser. The CLI's own sandbox
    # is then off for the run; its block stays as the record of the policy the profile is made from.
    seatbelt = phase == "run" and mode == "sandbox"
    if seatbelt:
        sbox = dict(sbox, enabled=False)
    return {"hooks": sandbox.session_hooks(normal(hook_root), seatbelt=seatbelt),
            "permissions": {"additionalDirectories": [p for p in sbox["filesystem"]["allowRead"]
                                                      if not p.startswith(normal(folder) + "/")],
                            "blockReadsOutsideWorkingDirectories": True,
                            "blockWritesOutsideWorkingDirectories": True,
                            "deny": deny},
            "sandbox": sbox}


# ---------- templates ----------

def template_rules(arm, kind, arm_json, tpl):
    """Write the template's manifest and return its rule results (harness S04 `template`)."""
    entries, links = walk_entries(tpl)
    benchlib.supersede(bench() / "templates" / arm / f"{kind}.manifest.json")
    write_json(bench() / "templates" / arm / f"{kind}.manifest.json",
               {"arm": arm, "entries": entries, "kind": kind, "symlinks": links,
                "tree_sha256": tree_hash(entries)})
    loose = loose_links(links, arm_json)
    rules = [rule("1.4-4", not loose, loose, [], "no symbolic link in the template outside the arm's install_globs")]
    ok, detail = assets_check(tpl)
    rules.append(rule("1.4-4", ok, detail, "assets/ matches assets/MANIFEST.sha256", detail))
    frozen = bench() / "frozen" / "film.md"
    mine = tpl / "FILM.md"
    same = frozen.is_file() and mine.is_file() and record.sha256(frozen) == record.sha256(mine)
    rules.append(rule("1.4-4", same, record.sha256(mine) if mine.is_file() else None,
                      record.sha256(frozen) if frozen.is_file() else None,
                      "FILM.md equals the frozen film.md"))
    docs = docs_entries(tpl, arm_json.get("docs_globs", []))
    got = tree_hash(docs) if docs else None
    want = arm_json.get("skill_sha256")
    if not arm_json.get("docs_globs") and not want:
        # An arm whose docs live only in its install (A20) names no docs glob and no hash.
        rules.append(rule("1.4-4", not docs, got, None,
                          "the arm keeps no docs or skill in the template (A20)"))
    else:
        rules.append(rule("1.4-4", bool(docs) and got == want, got, want,
                          "the tool's docs or skill match the arm JSON hash"))
    bad = []
    for name in (".claude/settings.json", ".claude/settings.local.json"):
        p = tpl / name
        if not p.is_file():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            bad.append(f"{name} is not JSON")
            continue
        for key in ("hooks", "apiKeyHelper"):
            if key in data:
                bad.append(f"{name}: {key}")
        env = data.get("env", {}) if isinstance(data.get("env", {}), dict) else {}
        for env_name in env:
            if env_name.startswith(("ANTHROPIC_", "CLAUDE_")):
                bad.append(f"{name}: env {env_name}")
    rules.append(rule("1.4-4", not bad, bad, [], "no hooks, apiKeyHelper or ANTHROPIC_/CLAUDE_ env in project settings (the bench hook lives in the --settings file only)"))
    commit = arm_json.get("skills", {}).get("commit", "")
    snap = bench() / "skills" / arm / commit if commit else None
    got_skills = tree_hash(walk_entries(tpl / ".claude" / "skills")[0])
    want_skills = tree_hash(walk_entries(snap)[0]) if snap is not None and snap.is_dir() else None
    sk = arm_json.get("skills", {})
    if not (commit or sk.get("repo") or sk.get("from_package")):
        want_skills = tree_hash([])  # an arm with no skills: .claude/skills is absent or empty
    rules.append(rule("1.4-4", want_skills is not None and got_skills == want_skills, got_skills, want_skills,
                      ".claude/skills equals the arm's snapshot"))
    if kind == "empty":
        has_out = (tpl / "out").exists()
        rules.append(rule("A12", not has_out, has_out, False, "no out/ folder in the empty template"))
    else:
        warm = bench() / "templates" / arm / "ref.warm.json"
        rules.append(rule("A12", warm.is_file(), warm.is_file(), True, "ref.warm.json is present"))
    return rules


def cmd_template(args):
    """`prepare.py template <arm> <empty|ref>`."""
    arm_json = load_arm(args.arm)
    if arm_json is None:
        raise Stop("template needs an arm")
    tpl = bench() / "templates" / args.arm / args.kind
    if not tpl.is_dir():
        raise Stop(f"template folder is missing: {tpl}")
    emit(template_rules(args.arm, args.kind, arm_json, tpl))
    return 0


# ---------- clone of a run ----------

def clone_cache(cache, arm_json, run, arm):
    """Copy one arm run cache into the run's home/ at the path its env name gives (harness 4 step 2)."""
    name = cache.get("env", "")
    env = arm_json.get("env", {})
    if not name or name not in env:
        raise Stop(f"run cache {cache.get('name')!r} names no env variable of the arm")
    subs = {"{RUN}": normal(run), "{TOOLS}": normal(bench() / "tools" / arm),
            "{BIN}": normal(bench() / "tools" / "_bin")}
    text = str(env[name])
    for key, repl in subs.items():
        text = text.replace(key, repl)
    dst = normal(text)
    home = normal(run / "home")
    if dst == home or not inside(dst, home):
        raise Stop(f"run cache {name} points outside the run's home/: {dst}")
    src = bench() / cache["from"]
    if not src.exists():
        raise Stop(f"run cache source is missing: {src}")
    if os.path.lexists(dst):
        raise Stop(f"run cache target already exists: {dst}")
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-c", "-R", str(src), dst], check=True)


def cmd_clone(args):
    """`prepare.py clone <run id>`."""
    m = RUN_ID.match(args.run_id)
    if not m:
        raise Stop(f"run id {args.run_id!r} does not match <round>-<block>-<cell>-<arm>-r<n>")
    arm = m.group("arm")
    kind = "empty" if m.group("block") == "A" else "ref"
    run = bench() / "runs" / args.run_id
    manifest = load_json(bench() / "templates" / arm / f"{kind}.manifest.json", f"{kind} manifest of {arm}")
    if (run / "work").exists():
        raise Stop(f"{run / 'work'} already exists")
    tpl = bench() / "templates" / arm / kind
    if not tpl.is_dir():
        raise Stop(f"template folder is missing: {tpl}")
    arm_json = load_arm(arm)
    run.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-c", "-R", f"{tpl}/", str(run / "work")], check=True)
    entries, links = walk_entries(run / "work")
    tree_ok = entries == manifest["entries"] and not loose_links(links, arm_json)
    assets_ok, detail = assets_check(run / "work")
    rules = [rule("7.1", tree_ok, len(entries), len(manifest["entries"]),
                  "the clone matches the template manifest"),
             rule("1.4-4", assets_ok, detail, "work/assets matches its MANIFEST.sha256", detail)]
    if not (tree_ok and assets_ok):
        emit(rules)
        raise Stop("the clone does not match its template; no home/, tmp/ or settings were written")
    for name in ("home", "tmp"):
        folder = run / name
        folder.mkdir(exist_ok=True)
        os.chmod(folder, 0o700)
    for cache in arm_json.get("sandbox", {}).get("run_caches", []):
        clone_cache(cache, arm_json, run, arm)
    mode = current_mode()
    write_json(run / "settings.json", settings_for(run, arm, "run", mode, False))
    if mode == "sandbox":
        sandbox.write_seatbelt(run, policy(run, arm, "run", mode, False)[0])
    emit(rules)
    return 0


# ---------- settings, render folders, env check, locks, warm ----------

def cmd_settings(args):
    """`prepare.py settings <folder> --arm <arm> --phase run|setup --out <file> [--format srt]`."""
    mode = current_mode()
    if args.format == "srt" and mode in sandbox.UNSANDBOXED:
        raise Stop(f"--format srt is not used in the {mode} mode")
    data = settings_for(args.folder, args.arm, args.phase, mode, args.format == "srt")
    write_json(args.out, data)
    if args.phase == "run" and mode == "sandbox":
        sandbox.write_seatbelt(Path(args.folder), policy(args.folder, args.arm, "run", mode, False)[0])
    return 0


def cmd_render_folder(args):
    """`prepare.py render-folder <tree or tar> --arm <arm> --out <folder>`."""
    if load_arm(args.arm) is None:
        raise Stop("render-folder needs an arm")
    out = Path(args.out)
    src = Path(args.src)
    if os.path.lexists(out):
        raise Stop(f"{out} already exists")
    if not src.exists():
        raise Stop(f"{src} is missing")
    out.mkdir(parents=True)
    work = out / "work"
    if src.is_dir():
        # APFS clone (owner ruling 5); links stay links. A G0 project folder takes this path too.
        subprocess.run(["cp", "-c", "-R", str(src), str(work)], check=True)
    elif getattr(args, "project", False):
        raise Stop(f"--project needs a folder: {src}")
    elif tarfile.is_tarfile(src):
        work.mkdir()
        with tarfile.open(src) as tf:
            tf.extractall(work, filter="data")
    else:
        raise Stop(f"{src} is neither a folder nor a tar file")
    for name in ("home", "tmp"):
        folder = out / name
        folder.mkdir()
        os.chmod(folder, 0o700)
    mode = current_mode()
    if mode == "sandbox":
        sandbox.write_seatbelt(out, policy(out, args.arm, "run", mode, False)[0])
    else:
        print(f"{mode} mode: no seatbelt.sb is written", file=sys.stderr)
    return 0


def cmd_env_check(args):
    """`prepare.py env-check <arm> <folder>`: print the failures; exit 0 only when there are none."""
    arm_json = load_arm(args.arm)
    if arm_json is None:
        raise Stop("env-check needs an arm")
    env_map = sandbox.env(arm_json, args.folder)
    fails = sandbox.env_check(env_map, arm_json, args.folder)
    for line in fails:
        print(line)
    return 0 if not fails else 2


def cmd_lock(args):
    """`prepare.py lock-tree <folder>`: take the owner write bit off a folder and its entries."""
    changed = set_owner_write(args.folder, False)
    emit({"changed": changed, "folder": normal(args.folder), "action": "lock"})
    return 0


def cmd_unlock(args):
    """`prepare.py unlock-tree <folder>`: give the owner write bit back to a folder and its entries."""
    changed = set_owner_write(args.folder, True)
    emit({"changed": changed, "folder": normal(args.folder), "action": "unlock"})
    return 0


def cmd_warm(args):
    """`prepare.py warm <arm>`. NOT IMPLEMENTED, on purpose, and it always stops with exit 2.

    Warm runs the arm's own render commands once, and arms/<arm>.json holds only prose under `render`
    (brief 4.3). It needs an executable `render.commands` ({"master": [argv], "preview": [argv]}) that
    setup fills in. Until the brief adds that field, nothing here may guess a command.
    """
    raise Stop(f"warm is not implemented for {args.arm}: arms/<arm>.json holds only prose under render, "
               "and warm needs executable render.commands (see integration-notes-D.md)")


# ---------- self-test ----------

FILM_TEXT = (TESTDATA / "film.md").read_text(encoding="utf-8")
SKILL_TEXT = "# skill one\n"
SRT_NO_EQUIVALENT = {"enabled", "excludedCommands", "failIfUnavailable", "allowUnsandboxedCommands"}


# The key names of srt 0.0.83 (its README, "Configuration"). None: srt has no such setting.
SRT_KEYS_REAL = {
    "allowUnsandboxedCommands": None,
    "enabled": None,
    "excludedCommands": None,
    "failIfUnavailable": None,
    "filesystem.allowRead": "filesystem.allowRead",
    "filesystem.allowWrite": "filesystem.allowWrite",
    "filesystem.denyRead": "filesystem.denyRead",
    "network.allowLocalBinding": "network.allowLocalBinding",
    "network.allowedDomains": "network.allowedDomains",
    "network.strictAllowlist": "network.strictAllowlist",
}


SRT_KEYS = {
    "allowUnsandboxedCommands": "allow_unsandboxed",
    "enabled": "enabled",
    "excludedCommands": "excluded",
    "failIfUnavailable": "fail_if_unavailable",
    "filesystem.allowRead": "fs.read_allow",
    "filesystem.allowWrite": "fs.write_allow",
    "filesystem.denyRead": "fs.read_deny",
    "network.allowLocalBinding": "net.local_bind",
    "network.allowedDomains": "net.domains",
    "network.strictAllowlist": "net.strict",
}


def write_tree(folder, files):
    """Write text files under `folder` from a dict of relative path to text."""
    for rel, text in files.items():
        p = Path(folder) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def build_bench(root):
    """Build a small bench root under `root`: arms, bench-path, a frozen film, two templates, a snapshot."""
    h = normal(owner_home())
    write_json(root / "log" / "run-mode.json", {"mode": "sandbox"})
    write_json(root / "bench-path.json", {
        "PATH": "/usr/bin:/bin",
        "read_roots": [f"{h}/git/movas/bench/tools/_runtime"],
        "srt": ["srt", "--settings", "{SETTINGS}", "--"],
        "srt_keys": SRT_KEYS,
    })
    arms = root / "arms"
    arms.mkdir(parents=True)
    for name in ("arm-movas.json", "arm-remotion.json"):
        (arms / name.replace("arm-", "")).write_text((TESTDATA / name).read_text(encoding="utf-8"),
                                                     encoding="utf-8")
    write_tree(root / "tools" / "movas" / "npx-cache", {"pkg/index.txt": "npx\n"})
    write_tree(root / "tools" / "_bin", {"ffmpeg": "bin\n"})
    write_tree(root / "frozen", {"film.md": FILM_TEXT})
    snapshot = {"s1/SKILL.md": SKILL_TEXT}
    write_tree(root / "skills" / "movas" / "c0ffee", snapshot)
    assets = {"a.txt": "alpha\n"}
    manifest = f"{benchlib_hash(assets['a.txt'])}  a.txt\n"
    for kind in ("empty", "ref"):
        tpl = root / "templates" / "movas" / kind
        write_tree(tpl, {
            "assets/a.txt": assets["a.txt"],
            "assets/MANIFEST.sha256": manifest,
            "FILM.md": FILM_TEXT,
            "docs/SKILL.md": "docs text\n",
            ".claude/skills/s1/SKILL.md": SKILL_TEXT,
            ".claude/settings.json": json.dumps({"permissions": {"allow": ["Bash(ls)"]}}) + "\n",
        })
    write_json(root / "templates" / "movas" / "ref.warm.json", {"master": "x", "preview": "y"})
    arm = json.loads((root / "arms" / "movas.json").read_text(encoding="utf-8"))
    arm["skill_sha256"] = tree_hash(docs_entries(root / "templates" / "movas" / "empty", arm["docs_globs"]))
    write_json(root / "arms" / "movas.json", arm)


def benchlib_hash(text):
    """SHA-256 hex of a text, for the self-test fixtures."""
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@contextlib.contextmanager
def fresh_bench():
    """A new bench root under testdata/S04 with the fixture built, replacing benchlib.BENCH for the block."""
    TESTDATA.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="case-", dir=TESTDATA))
    saved = benchlib.BENCH
    benchlib.BENCH = root
    try:
        build_bench(root)
        yield root
    finally:
        benchlib.BENCH = saved
        set_owner_write(root, True)
        shutil.rmtree(root, ignore_errors=True)


def set_read_roots(root, roots):
    """Rewrite bench-path.json read_roots in a fixture."""
    path = root / "bench-path.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["read_roots"] = roots
    write_json(path, data)


def template_case(mutate, kind, index):
    """Build a fixture, optionally mutate it, return the pass value of one template rule."""
    with fresh_bench() as root:
        if mutate:
            mutate(root)
        arm = json.loads((root / "arms" / "movas.json").read_text(encoding="utf-8"))
        return template_rules("movas", kind, arm, root / "templates" / "movas" / kind)[index]["pass"]


def mut_symlink(root):
    os.symlink("/etc/hosts", root / "templates" / "movas" / "empty" / "link")


def mut_assets(root):
    (root / "templates" / "movas" / "empty" / "assets" / "a.txt").write_text("changed\n", encoding="utf-8")


def mut_film(root):
    (root / "templates" / "movas" / "empty" / "FILM.md").write_text("other\n", encoding="utf-8")


def mut_docs(root):
    (root / "templates" / "movas" / "empty" / "docs" / "SKILL.md").write_text("changed\n", encoding="utf-8")


def mut_no_docs_arm(root):
    """An arm that keeps no docs and no skills in its template (A20)."""
    tpl = root / "templates" / "movas" / "empty"
    shutil.rmtree(tpl / "docs", ignore_errors=True)
    shutil.rmtree(tpl / ".claude" / "skills", ignore_errors=True)
    p = root / "arms" / "movas.json"
    arm = json.loads(p.read_text(encoding="utf-8"))
    arm["docs_globs"], arm["skill_sha256"] = [], ""
    arm["skills"] = {"repo": "", "commit": "", "path": "", "from_package": "", "tree_sha256": ""}
    write_json(p, arm)


def mut_no_docs_arm_stray(root):
    """The same arm, with a stray skill file in the template."""
    mut_no_docs_arm(root)
    stray = root / "templates" / "movas" / "empty" / ".claude" / "skills" / "x" / "SKILL.md"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_text("stray\n", encoding="utf-8")


def mut_hooks(root):
    write_json(root / "templates" / "movas" / "empty" / ".claude" / "settings.json",
               {"hooks": {"PreToolUse": []}, "permissions": {}})


def mut_snapshot(root):
    (root / "skills" / "movas" / "c0ffee" / "s1" / "SKILL.md").write_text("edited\n", encoding="utf-8")


def mut_out(root):
    (root / "templates" / "movas" / "empty" / "out").mkdir()


def mut_no_warm(root):
    (root / "templates" / "movas" / "ref.warm.json").unlink()


def check_clone():
    """Good: a clone matches, home/ and tmp/ are 0700, the cache is copied, settings are written. Bad: a tampered template stops."""
    with fresh_bench() as root:
        arm = json.loads((root / "arms" / "movas.json").read_text(encoding="utf-8"))
        template_rules("movas", "ref", arm, root / "templates" / "movas" / "ref")
        cloned = True
        try:
            cmd_clone(argparse.Namespace(run_id="R1-C-N1-movas-r1"))
        except Stop:
            cloned = False
        run = root / "runs" / "R1-C-N1-movas-r1"
        good = (cloned and (run / "settings.json").is_file()
                and oct(os.stat(run / "home").st_mode & 0o777) == "0o700"
                and (run / "home" / "npx-cache" / "pkg" / "index.txt").is_file())
    with fresh_bench() as root:
        arm = json.loads((root / "arms" / "movas.json").read_text(encoding="utf-8"))
        template_rules("movas", "ref", arm, root / "templates" / "movas" / "ref")
        (root / "templates" / "movas" / "ref" / "FILM.md").write_text("tampered\n", encoding="utf-8")
        try:
            cmd_clone(argparse.Namespace(run_id="R1-C-N1-movas-r2"))
            bad = False
        except Stop:
            bad = not (root / "runs" / "R1-C-N1-movas-r2" / "settings.json").exists()
    return good, bad


def check_read_stop():
    """Good: clean read roots give a policy. Bad: a read root under ~/.config stops it."""
    with fresh_bench() as root:
        good = settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)["sandbox"] is not None
    with fresh_bench() as root:
        h = normal(owner_home())
        set_read_roots(root, [f"{h}/.config/tool"])
        try:
            settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)
            bad = False
        except Stop:
            bad = True
    return good, bad


def check_setup_stop():
    """Good: setup reads its own templates/ and skills/ (denied for other arms), and a run denies both.
    Bad: a run whose read root lies under ~/.ssh stops."""
    with fresh_bench() as root:
        try:
            data = settings_for(root / "runs" / "x", "movas", "setup", "sandbox", False)
            b = normal(root)
            deny = data["permissions"]["deny"]
            run_deny = settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)["permissions"]["deny"]
            good = (f"{b}/templates/movas" in data["sandbox"]["filesystem"]["allowRead"]
                    and f"{b}/skills/movas" in data["sandbox"]["filesystem"]["allowRead"]
                    and f"Read(/{b}/templates/**)" not in deny and f"Read(/{b}/skills/**)" not in deny
                    and f"Read(/{b}/templates/remotion/**)" in deny and f"Read(/{b}/skills/remotion/**)" in deny
                    and f"Read(/{b}/templates/**)" in run_deny and f"Read(/{b}/skills/**)" in run_deny
                    and f"Edit(/{b}/tools/**)" not in deny and f"Edit(/{b}/tools/movas/**)" not in deny
                    and f"Edit(/{b}/tools/remotion/**)" in deny and f"Edit(/{b}/tools/**)" in run_deny)
        except Stop:
            good = False
    with fresh_bench() as root:
        h = normal(owner_home())
        set_read_roots(root, [f"{h}/.ssh/keys"])
        try:
            settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)
            bad = False
        except Stop:
            bad = True
    return good, bad


def check_deny_others():
    """Good: the movas run reads its own install, and denies remotion's. Bad: arm none leaves movas's install out."""
    with fresh_bench() as root:
        b = normal(root)
        data = settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)
        reads = data["sandbox"]["filesystem"]["allowRead"]
        good = (f"{b}/tools/movas" in reads
                and f"Read(//{b[1:]}/tools/remotion/**)" in data["permissions"]["deny"]
                and f"Read(//{b[1:]}/tools/movas/**)" not in data["permissions"]["deny"])
    with fresh_bench() as root:
        b = normal(root)
        data = settings_for(root / "runs" / "x", "none", "run", "sandbox", False)
        bad = f"{b}/tools/movas" not in data["sandbox"]["filesystem"]["allowRead"]
    return good, bad


def check_account():
    """Good: account mode writes enabled false, keeps permissions and has no Seatbelt hook. Bad: the sandbox
    mode differs only by the Seatbelt hook (A38)."""
    with fresh_bench() as root:
        data = settings_for(root / "runs" / "x", "movas", "run", "account", False)
        good = data["sandbox"]["enabled"] is False and "permissions" in data and "PreToolUse" not in data["hooks"]
    with fresh_bench() as root:
        data = settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)
        bad = "PreToolUse" in data["hooks"]
    return good, bad


def check_srt():
    """Good: every leaf is renamed with the srt names. Bad: a bench-path without srt_keys stops."""
    with fresh_bench() as root:
        data = settings_for(root / "runs" / "x", "movas", "run", "sandbox", True)
        good = data["fs"]["read_deny"] == [normal(owner_home())] and data["net"]["strict"] is True
    with fresh_bench() as root:
        bp = json.loads((root / "bench-path.json").read_text(encoding="utf-8"))
        del bp["srt_keys"]
        write_json(root / "bench-path.json", bp)
        try:
            settings_for(root / "runs" / "x", "movas", "run", "sandbox", True)
            bad = False
        except Stop:
            bad = True
    return good, bad


def check_srt_drop():
    """Good: the real srt names drop the four Claude-only keys. Bad: dropping a filesystem key stops."""
    real = dict(SRT_KEYS_REAL)
    with fresh_bench() as root:
        bp = json.loads((root / "bench-path.json").read_text(encoding="utf-8"))
        bp["srt_keys"] = real
        write_json(root / "bench-path.json", bp)
        data = settings_for(root / "runs" / "x", "movas", "run", "sandbox", True)
        good = ("enabled" not in data and "filesystem" in data
                and data["filesystem"]["denyRead"] == [normal(owner_home())]
                and data["network"]["strictAllowlist"] is True)
    with fresh_bench() as root:
        bp = json.loads((root / "bench-path.json").read_text(encoding="utf-8"))
        bp["srt_keys"] = dict(real, **{"filesystem.allowRead": None})
        write_json(root / "bench-path.json", bp)
        try:
            settings_for(root / "runs" / "x", "movas", "run", "sandbox", True)
            bad = False
        except Stop:
            bad = True
    return good, bad


def check_render_folder():
    """Good: a tar input gives work/, home/, tmp/ (0700) and seatbelt.sb. Bad: an existing folder stops."""
    with fresh_bench() as root:
        src = root / "src"
        write_tree(src, {"scene.txt": "scene\n"})
        tar_path = root / "tree.tar"
        with tarfile.open(tar_path, "w") as tf:
            tf.add(src / "scene.txt", arcname="scene.txt")
        out = root / "render-one"
        cmd_render_folder(argparse.Namespace(src=str(tar_path), arm="movas", out=str(out)))
        good = ((out / "work" / "scene.txt").is_file()
                and oct(os.stat(out / "home").st_mode & 0o777) == "0o700"
                and (out / "seatbelt.sb").is_file())
        proj = root / "proj"
        write_tree(proj, {"package.json": "{}\n"})
        out2 = root / "render-proj"
        cmd_render_folder(argparse.Namespace(src=str(proj), arm="movas", out=str(out2), project=True))
        good = good and (out2 / "work" / "package.json").is_file()
        out3 = root / "render-proj-tar"
        try:
            cmd_render_folder(argparse.Namespace(src=str(tar_path), arm="movas", out=str(out3), project=True))
            tar_refused = False
        except Stop:
            tar_refused = True
        try:
            cmd_render_folder(argparse.Namespace(src=str(tar_path), arm="movas", out=str(out)))
            bad = False
        except Stop:
            bad = tar_refused
    return good, bad


def check_env():
    """Good: the movas launch environment passes. Bad: a forbidden name set fails it."""
    with fresh_bench() as root:
        arm = json.loads((root / "arms" / "movas.json").read_text(encoding="utf-8"))
        folder = root / "runs" / "x"
        env_map = sandbox.env(arm, folder)
        good = sandbox.env_check(env_map, arm, folder) == []
        env_map["REMOTION_LICENSE"] = "x"
        bad = sandbox.env_check(env_map, arm, folder) != []
    return good, bad


def check_hook():
    """Good: a run settings file holds exactly the bench hook. Bad: a changed hook, a run HOME in the CLI env, a quoted path."""
    with fresh_bench() as root:
        folder = root / "runs" / "x"
        data = settings_for(folder, "movas", "run", "sandbox", False)
        sandbox.write_seatbelt(folder, policy(folder, "movas", "run", "sandbox", False)[0])
        good = (sandbox.hooks_check(data, normal(folder), "sandbox") == []
                and data["sandbox"]["enabled"] is False and "PreToolUse" in data["hooks"]
                and data["hooks"]["SessionStart"][0]["hooks"][0]["command"].endswith(">> \"$CLAUDE_ENV_FILE\"")
                and "hooks" not in settings_for(folder, "movas", "run", "sandbox", True))
        arm = json.loads((root / "arms" / "movas.json").read_text(encoding="utf-8"))
        cli = sandbox.cli_env(sandbox.env(arm, folder))
        good = good and sandbox.cli_env_check(cli, folder) == []
        data["hooks"]["SessionStart"][0]["hooks"][0]["command"] += "; echo x"
        bad_hook = (sandbox.hooks_check(data, normal(folder), "sandbox") != []
                    and sandbox.hooks_check(dict(data, hooks={"SessionStart": data["hooks"]["SessionStart"]}),
                                            normal(folder), "sandbox") != [])
        bad_env = sandbox.cli_env_check(sandbox.env(arm, folder), folder) != []
        try:
            sandbox.session_hooks(root / "it's")
            quote = False
        except ValueError:
            quote = True
        bad = bad_hook and bad_env and quote
    return good, bad


def check_tilde():
    """Good: the written file has absolute paths only, sorted keys. Bad: a read root that starts with ~ stops."""
    with fresh_bench() as root:
        out = root / "settings.json"
        cmd_settings(argparse.Namespace(folder=str(root / "runs" / "x"), arm="movas", phase="run",
                                        out=str(out), format=None))
        text = out.read_text(encoding="utf-8")
        good = "~" not in text and text == json.dumps(json.loads(text), sort_keys=True, indent=2) + "\n"
    with fresh_bench() as root:
        set_read_roots(root, ["~/.nvm"])
        try:
            settings_for(root / "runs" / "x", "movas", "run", "sandbox", False)
            bad = False
        except Stop:
            bad = True
    return good, bad


def check_lock():
    """Good: lock leaves no owner write bit, unlock restores all of them. Bad: no lock leaves writable entries."""
    with fresh_bench() as root:
        target = root / "templates" / "movas" / "empty"
        set_owner_write(target, False)
        locked = writable_count(target) == 0
        total = len(tree_modes(target))
        set_owner_write(target, True)
        good = locked and writable_count(target) == total
    with fresh_bench() as root:
        bad = writable_count(root / "templates" / "movas" / "empty") != 0
    return good, bad


def check_warm():
    """Good: warm stops with its reason (not implemented). Bad: the template needs ref.warm.json, so its absence fails."""
    with fresh_bench() as root:
        try:
            cmd_warm(argparse.Namespace(arm="movas"))
            good = False
        except Stop:
            good = True
    with fresh_bench() as root:
        bad = template_case(mut_no_warm, "ref", 6) is False
    return good, bad


def selftest():
    """Run each rule's good and bad case. Print one line per check. Exit 0 only when all pass."""
    checks = [
        ("1.4-4", "template symlink", lambda: (template_case(None, "empty", 0) is True,
                                               template_case(mut_symlink, "empty", 0) is False)),
        ("1.4-4", "template assets manifest", lambda: (template_case(None, "empty", 1) is True,
                                                       template_case(mut_assets, "empty", 1) is False)),
        ("1.4-4", "template FILM.md equals frozen film.md", lambda: (template_case(None, "empty", 2) is True,
                                                                     template_case(mut_film, "empty", 2) is False)),
        ("1.4-4", "template docs hash", lambda: (template_case(None, "empty", 3) is True,
                                                 template_case(mut_docs, "empty", 3) is False)),
        ("1.4-4", "arm with no docs in the template (A20)",
         lambda: (template_case(mut_no_docs_arm, "empty", 3) is True,
                  template_case(mut_docs, "empty", 3) is False)),
        ("1.4-4", "arm with no skills: .claude/skills must be absent or empty",
         lambda: (template_case(mut_no_docs_arm, "empty", 5) is True,
                  template_case(mut_no_docs_arm_stray, "empty", 5) is False)),
        ("1.4-4", "project settings hooks and env", lambda: (template_case(None, "empty", 4) is True,
                                                             template_case(mut_hooks, "empty", 4) is False)),
        ("1.4-4", "template skills equal snapshot", lambda: (template_case(None, "empty", 5) is True,
                                                             template_case(mut_snapshot, "empty", 5) is False)),
        ("A12", "empty template has no out/", lambda: (template_case(None, "empty", 6) is True,
                                                       template_case(mut_out, "empty", 6) is False)),
        ("A12", "ref template needs ref.warm.json", lambda: (template_case(None, "ref", 6) is True,
                                                             template_case(mut_no_warm, "ref", 6) is False)),
        ("7.1", "clone matches manifest and writes settings", check_clone),
        ("A24", "read root under a Read deny stops", check_read_stop),
        ("A24", "setup reads own templates/ and skills/, run denies both", check_setup_stop),
        ("A24", "own install readable, other arms denied", check_deny_others),
        ("A33", "account mode writes enabled false", check_account),
        ("3.9", "srt format renames every leaf", check_srt),
        ("3.9", "srt drops only the Claude-only keys", check_srt_drop),
        ("3.9", "render-folder makes work, home, tmp and srt file", check_render_folder),
        ("7.1", "launch environment check", check_env),
        ("3.3", "run settings hold the exact bench hook; CLI env keeps the real HOME", check_hook),
        ("1.4-4", "settings file has absolute paths, no ~", check_tilde),
        ("A33", "lock-tree and unlock-tree", check_lock),
        ("A12", "warm is not implemented, template needs ref.warm.json", check_warm),
    ]
    failed = 0
    for rule_id, name, fn in checks:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                good, bad = fn()
        except Exception:
            traceback.print_exc()
            good, bad = False, False
        ok = good is True and bad is True
        failed += not ok
        print(f"{rule_id} {name}: pass case {'ok' if good is True else 'FAILED'}, "
              f"fail case {'ok' if bad is True else 'FAILED'}")
    print(f"{len(checks)} checks, {failed} failed")
    return 0 if failed == 0 else 3


# ---------- command line ----------

def build_parser():
    """The argparse command line of S04."""
    parser = argparse.ArgumentParser(description="alt-bench S04 prepare")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="cmd")

    p = sub.add_parser("template")
    p.add_argument("arm")
    p.add_argument("kind", choices=["empty", "ref"])
    p.set_defaults(func=cmd_template)

    p = sub.add_parser("clone")
    p.add_argument("run_id")
    p.set_defaults(func=cmd_clone)

    p = sub.add_parser("settings")
    p.add_argument("folder")
    p.add_argument("--arm", required=True)
    p.add_argument("--phase", required=True, choices=["run", "setup"])
    p.add_argument("--out", required=True)
    p.add_argument("--format", choices=["srt"])
    p.set_defaults(func=cmd_settings)

    p = sub.add_parser("render-folder")
    p.add_argument("src")
    p.add_argument("--arm", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--project", action="store_true", help="src is a project folder (G0): clone it, never a tar")
    p.set_defaults(func=cmd_render_folder)

    p = sub.add_parser("env-check")
    p.add_argument("arm")
    p.add_argument("folder")
    p.set_defaults(func=cmd_env_check)

    p = sub.add_parser("warm")
    p.add_argument("arm")
    p.set_defaults(func=cmd_warm)

    p = sub.add_parser("lock-tree")
    p.add_argument("folder")
    p.set_defaults(func=cmd_lock)

    p = sub.add_parser("unlock-tree")
    p.add_argument("folder")
    p.set_defaults(func=cmd_unlock)
    return parser


def main(argv=None):
    """Entry point. Returns the exit code."""
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.self_test:
        return selftest()
    if not hasattr(args, "func"):
        parser.error("a command or --self-test is required")
    try:
        return args.func(args)
    except Stop as exc:
        print(f"prepare: {exc}", file=sys.stderr)
        return 2
    except Exception:
        traceback.print_exc()
        return 3


if __name__ == "__main__":
    sys.exit(main())
