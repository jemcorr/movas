#!/usr/bin/env python3
"""S25 provision.py: the setup downloads, locks, skill snapshots, home watch, verify and teardown.

Harness sections 3.4 and 3.10, rubric A27 and A33. The only script that uses the network, and only
for the URLs of `binaries.json` and the skills archives of pinned commits.

Run: `uv run scripts/provision.py <command>` from the bench root, or `uv run scripts/provision.py --self-test`.
Exit codes: 0 the script ran, 2 bad input, 3 internal error or a failed step, 5 a difference was found.
Results are JSON with sorted keys and 2-space indent: to `--out` when given, else to stdout.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.parse
from pathlib import Path, PurePosixPath

import benchlib
from benchlib import record, sandbox

EXIT_OK, EXIT_BAD_INPUT, EXIT_INTERNAL, EXIT_DIFFERENCE = 0, 2, 3, 5
CURL = "curl"
TRASH = "/usr/bin/trash"
SCRIPTS = Path(__file__).resolve().parent
ARM_RE = re.compile(r"[a-z][a-z0-9-]*")
COMMIT_RE = re.compile(r"[A-Za-z0-9._-]+")
SEMVER_RE = re.compile(r"\d+\.\d+\.\d+")
CRATE_RE = re.compile(r"[A-Za-z0-9_-]+")
SHA256_RE = re.compile(r"[0-9a-f]{64}")
OFFLINE_NAMES = ("npm_config_offline", "CARGO_NET_OFFLINE")
HOME_DIRS = (".claude", ".agents", ".codex")
TEARDOWN_FOLDERS = ("tools", "skills", "smoke", "gate", "scripts/.venv")


class BadInput(Exception):
    """A refusal caused by the arguments or by a file the caller must fix."""


class Difference(Exception):
    """A recorded value and the value on disk differ. Exit 5."""


class StepFailed(Exception):
    """A command the script ran returned non-zero. Exit 3."""


def bench():
    """The bench root, read at call time so the self-test can replace it."""
    return Path(benchlib.BENCH)


def today():
    return datetime.date.today().isoformat()


def log(msg):
    print(msg, file=sys.stderr)


def rule(rid, passed, measured=None, expected=None, detail=""):
    return {"rule": rid, "pass": bool(passed), "measured": measured, "expected": expected, "detail": detail}


def result(command, rules):
    return {"command": command, "pass": all(r["pass"] for r in rules), "rules": rules}


def load_json(path, what):
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"{what} is missing: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BadInput(f"{what} is not JSON: {p}: {exc}") from exc


def save_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def emit(obj, out):
    if out:
        save_json(out, obj)
    else:
        sys.stdout.write(json.dumps(obj, sort_keys=True, indent=2) + "\n")


def under_bench(value):
    """A path from a JSON value: absolute as given, relative to the bench root otherwise."""
    p = Path(value)
    return p if p.is_absolute() else bench() / p


def arm_name(arm):
    if not ARM_RE.fullmatch(arm):
        raise BadInput(f"arm name is not valid: {arm!r}")
    return arm


def load_arm(arm):
    """The arm's JSON, `arms/<arm>.json`, checked to name the same arm."""
    data = load_json(bench() / "arms" / f"{arm_name(arm)}.json", f"arm JSON of {arm}")
    if data.get("arm") != arm:
        raise BadInput(f"arms/{arm}.json names arm {data.get('arm')!r}")
    return data


def copy_no_symlinks(src, dst):
    """Copy the folder `src` to the new folder `dst`. A symbolic link in `src` is bad input."""
    for p in src.rglob("*"):
        if p.is_symlink():
            raise BadInput(f"a symbolic link in the snapshot source is refused: {p}")
    shutil.copytree(src, dst)


def tree_hash(root):
    """SHA-256 over the sorted lines `<relative path> <file SHA-256>`, one per file (A27, 3.4)."""
    root = Path(root)
    lines = []
    for p in root.rglob("*"):
        if p.is_symlink():
            raise BadInput(f"a symbolic link is refused in a skills tree: {p}")
        if p.is_file():
            lines.append(f"{p.relative_to(root).as_posix()} {record.sha256(p)}")
    lines.sort()
    text = "".join(line + "\n" for line in lines)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- transfers

def _transfer(argv):
    """Run one curl command and return its exit code. The self-test replaces this function."""
    return subprocess.run(argv).returncode


def curl_argv(url, dest):
    """The download command of 3.4: curl with failure, redirects and the https protocol only."""
    return [CURL, "--fail", "--location", "--proto", "=https", "--output", str(dest), url]


def run_curl(url, dest):
    rc = _transfer(curl_argv(url, dest))
    if rc != 0:
        raise StepFailed(f"curl exited {rc} for {url}")


# ---------------------------------------------------------------- binary

def binaries_path():
    return bench() / "binaries.json"


def load_binaries(required=True):
    if not binaries_path().is_file():
        if required:
            raise BadInput(f"binaries.json is missing: {binaries_path()}")
        return {}
    data = load_json(binaries_path(), "binaries.json")
    if not isinstance(data, dict):
        raise BadInput("binaries.json must be an object keyed by binary name")
    return data


def bin_local(name, entry):
    """The file of a binary: its `path` when recorded by path, else `tools/_bin/<name>/<file>`."""
    if "path" in entry:
        return Path(entry["path"])
    if "file" not in entry:
        return None
    return bench() / "tools" / "_bin" / name / entry["file"]


def parse_digest(text):
    """A publisher's digest: 64 hex digits, optionally prefixed `sha256:`. Other algorithms are bad input."""
    value = str(text).strip().lower()
    if value.startswith("sha256:"):
        value = value[len("sha256:"):]
    if not SHA256_RE.fullmatch(value):
        raise BadInput(f"digest is not a SHA-256 value: {text!r}")
    return value


def binary_fetch(name):
    bins = load_binaries()
    entry = bins.get(name)
    if not isinstance(entry, dict) or not entry.get("url"):
        raise BadInput(f"binaries.json has no url for {name!r}")
    url = entry["url"]
    file_name = entry.get("file") or Path(url.split("?", 1)[0]).name
    if not file_name or "/" in file_name:
        raise BadInput(f"no file name for {name!r}")
    folder = bench() / "tools" / "_bin" / name
    dest = folder / file_name
    recorded = entry.get("sha256")
    rules = []
    if dest.exists():
        if not recorded:
            raise Difference(f"{dest} exists and has no recorded hash; refusing to replace it")
        have = record.sha256(dest)
        if have != recorded:
            raise Difference(f"{dest} differs from its recorded hash; refusing to replace it")
        rules.append(rule("B0", True, have, recorded, "already fetched and equal to the recorded hash; no download"))
        return result(f"binary fetch {name}", rules), EXIT_OK
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / (file_name + ".part")
    run_curl(url, part)
    sha = record.sha256(part)
    size = part.stat().st_size
    if entry.get("digest"):
        want = parse_digest(entry["digest"])
        ok = want == sha
        rules.append(rule("B1", ok, sha, want, "download equals the publisher digest"))
        if not ok:
            raise Difference(f"download hash {sha} differs from the publisher digest {want}; kept as {part}")
    if recorded and recorded != sha:
        raise Difference(f"download hash {sha} differs from the recorded hash; kept as {part}")
    part.replace(dest)
    entry.update({"file": file_name, "size": size, "sha256": sha, "date": today()})
    save_json(binaries_path(), bins)
    rules.append(rule("B2", True, {"size": size, "sha256": sha}, None, f"recorded for {dest}"))
    return result(f"binary fetch {name}", rules), EXIT_OK


def binary_record(name, path):
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"no file to record at {p}")
    bins = load_binaries(required=False)
    entry = {"date": today(), "path": str(p.resolve()), "sha256": record.sha256(p), "size": p.stat().st_size}
    old = bins.get(name)
    if old is not None:
        same = isinstance(old, dict) and old.get("sha256") == entry["sha256"] and old.get("path") == entry["path"]
        if not same:
            raise Difference(f"{name!r} is recorded with another hash or path; refusing to replace it")
        return result(f"binary record {name}", [rule("R1", True, entry["sha256"], old.get("sha256"),
                                                      "already recorded with the same hash and path")]), EXIT_OK
    bins[name] = entry
    save_json(binaries_path(), bins)
    return result(f"binary record {name}", [rule("R1", True, entry["sha256"], None, f"recorded {p}")]), EXIT_OK


# ---------------------------------------------------------------- lock install

def parse_install_cmd(cmd):
    """Return (kind, argv) for an accepted install command, else bad input (3.4, A27 item 1)."""
    if not isinstance(cmd, str):
        raise BadInput("install.cmd is missing")
    tok = shlex.split(cmd)
    if tok[:2] == ["npm", "ci"] and tok[2:] in ([], ["--ignore-scripts"]):
        return "npm", tok
    if (len(tok) == 6 and tok[:4] == ["cargo", "install", "--locked", "--version"]
            and SEMVER_RE.fullmatch(tok[4]) and CRATE_RE.fullmatch(tok[5])):
        return "cargo", tok
    raise BadInput(f"install.cmd is refused, only `npm ci` or `cargo install --locked --version X.Y.Z <crate>` run: {cmd!r}")


def split_key(key):
    if "@" not in key[1:]:
        raise BadInput(f"integrity key is not name@version: {key!r}")
    name, version = key.rsplit("@", 1)
    return name, version


def check_integrity(lock, kind, integrity):
    """Compare each named package's integrity value with the lockfile (3.4). Returns rules."""
    rules = []
    if not integrity:
        return [rule("L2", True, 0, 0, "no integrity values named by the arm")]
    if kind == "npm":
        pkgs = load_json(lock, "npm lockfile").get("packages")
        if not isinstance(pkgs, dict):
            raise BadInput("the npm lockfile has no packages map (lockfileVersion 2 or 3 is needed)")
        for key, want in integrity.items():
            name, version = split_key(key)
            found = [e.get("integrity") for path, e in pkgs.items()
                     if (path == f"node_modules/{name}" or path.endswith(f"/node_modules/{name}"))
                     and e.get("version") == version]
            rules.append(rule("L2", want in found, found, want, f"npm integrity of {key}"))
    else:
        lock_pkgs = tomllib.loads(lock.read_text(encoding="utf-8")).get("package", [])
        for key, want in integrity.items():
            name, version = split_key(key)
            found = [p.get("checksum") for p in lock_pkgs if p.get("name") == name and p.get("version") == version]
            rules.append(rule("L2", want in found, found, want, f"cargo checksum of {key}"))
    return rules


def run_logged(argv, cwd, env, log_path):
    """Run `argv` in `cwd` with `env`, append its output to `log_path`, and return the exit code."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"$ {' '.join(argv)}   (cwd {cwd})\n")
        fh.flush()
        proc = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace")
        fh.write(proc.stdout)
        fh.write(f"[exit {proc.returncode}]\n")
    return proc.returncode


def lock_install(arm):
    data = load_arm(arm)
    inst = data.get("install")
    if not isinstance(inst, dict) or not inst.get("lockfile") or not inst.get("cwd"):
        raise BadInput(f"arms/{arm}.json has no install.lockfile or install.cwd")
    lock = under_bench(inst["lockfile"])
    if not lock.is_file():
        raise BadInput(f"lockfile is missing: {lock}")
    rules = []
    have = record.sha256(lock)
    want = inst.get("lockfile_sha256")
    rules.append(rule("L1", have == want, have, want, f"lockfile {lock}"))
    kind, argv = parse_install_cmd(inst.get("cmd"))
    rules += check_integrity(lock, kind, inst.get("integrity") or {})
    if not all(r["pass"] for r in rules):
        raise Difference(f"lockfile or integrity values of {arm} differ from arms/{arm}.json; nothing was installed")
    cwd = under_bench(inst["cwd"])
    if not cwd.is_dir():
        raise BadInput(f"install.cwd is not a folder: {cwd}")
    setup_home = bench() / "tools" / arm / "setup-home"
    (setup_home / "home").mkdir(parents=True, exist_ok=True)
    (setup_home / "tmp").mkdir(parents=True, exist_ok=True)
    env = sandbox.env(data, setup_home)
    for name in OFFLINE_NAMES:
        env.pop(name, None)
    log_path = bench() / "arms" / f"{arm}.setup.log"
    code = run_logged(argv, cwd, env, log_path)
    if code != 0:
        raise StepFailed(f"install command exited {code}; see {log_path}")
    rules.append(rule("L3", True, code, 0, f"ran {' '.join(argv)} in {cwd}"))
    if kind == "npm":
        audit = run_logged(["npm", "audit", "signatures"], cwd, env, log_path)
        rules.append(rule("L4", audit == 0, audit, 0, "npm audit signatures"))
        if audit != 0:
            raise Difference(f"npm audit signatures failed for {arm}; see {log_path}")
    return result(f"lock install {arm}", rules), EXIT_OK


# ---------------------------------------------------------------- skills

def skills_fields(data, arm):
    sk = data.get("skills")
    if not isinstance(sk, dict) or not sk.get("commit") or not COMMIT_RE.fullmatch(str(sk["commit"])):
        raise BadInput(f"arms/{arm}.json needs skills.commit (letters, digits, dot, dash, underscore)")
    return sk


def snapshot_dir(arm, commit):
    return bench() / "skills" / arm / commit


def skills_path_parts(path):
    parts = PurePosixPath(path).parts
    if any(part in ("..", "") for part in parts) or PurePosixPath(path).is_absolute():
        raise BadInput(f"skills.path must be a relative path inside the repository: {path!r}")
    return parts


def skills_snapshot(arm):
    data = load_arm(arm)
    sk = skills_fields(data, arm)
    commit = str(sk["commit"])
    target = snapshot_dir(arm, commit)
    rules = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if sk.get("from_package"):
            src = under_bench(sk["from_package"])
        else:
            if not sk.get("repo"):
                raise BadInput(f"arms/{arm}.json needs skills.repo or skills.from_package")
            archive = tmp / "archive.tar.gz"
            run_curl(f"{str(sk['repo']).rstrip('/')}/archive/{commit}.tar.gz", archive)
            extracted = tmp / "repo"
            extracted.mkdir()
            with tarfile.open(archive, "r:*") as tf:
                tf.extractall(extracted, filter="data")
            tops = sorted({name.split("/", 1)[0] for name in os.listdir(extracted)})
            if len(tops) != 1 or not (extracted / tops[0]).is_dir():
                raise BadInput("the archive does not hold exactly one top folder")
            src = extracted / tops[0]
            if sk.get("path"):
                src = src.joinpath(*skills_path_parts(sk["path"]))
        if not src.is_dir():
            raise BadInput(f"skills source folder is missing: {src}")
        staged = tmp / "staged"
        copy_no_symlinks(src, staged)
        digest = tree_hash(staged)
        recorded = sk.get("tree_sha256")
        if target.exists():
            have = tree_hash(target)
            if have != digest:
                raise Difference(f"snapshot {target} exists with other content; refusing to replace it")
            rules.append(rule("S5", True, have, digest, "snapshot already in place and equal"))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(staged, target)
            rules.append(rule("S1", True, digest, None, f"snapshot written to {target}"))
    if recorded and recorded != digest:
        raise Difference(f"skills tree hash {digest} differs from arms/{arm}.json skills.tree_sha256 {recorded}")
    rules.append(rule("S2", True, digest, recorded or None,
                      "tree hash" + ("" if recorded else " (no skills.tree_sha256 recorded yet)")))
    return result(f"skills snapshot {arm}", rules), EXIT_OK


def skills_install(arm, template_dir):
    data = load_arm(arm)
    sk = skills_fields(data, arm)
    snap = snapshot_dir(arm, str(sk["commit"]))
    if not snap.is_dir():
        raise BadInput(f"no snapshot at {snap}; run skills snapshot first")
    digest = tree_hash(snap)
    recorded = sk.get("tree_sha256")
    if not recorded:
        raise BadInput(f"arms/{arm}.json has no skills.tree_sha256 to check the snapshot against")
    if recorded != digest:
        raise Difference(f"snapshot {snap} hashes to {digest}, not {recorded}")
    troot = (bench() / "templates").resolve()
    tdir = Path(template_dir)
    tdir = (tdir if tdir.is_absolute() else Path.cwd() / tdir).resolve()
    if not tdir.is_dir():
        raise BadInput(f"template folder is missing: {tdir}")
    if tdir == troot or troot not in tdir.parents:
        raise BadInput(f"refused: the target {tdir} is not under {troot}")
    target = tdir / ".claude" / "skills"
    if target.exists():
        raise BadInput(f"refused: {target} already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-c", "-R", str(snap), str(target)], check=True)
    copied = tree_hash(target)
    rules = [rule("S3", copied == digest, copied, digest, f"copied to {target}")]
    if copied != digest:
        raise Difference(f"the copy in {target} does not hash like the snapshot")
    return result(f"skills install {arm}", rules), EXIT_OK


# ---------------------------------------------------------------- home watch

def home_listing():
    """Names and modification times (ns) under the owner's agent homes. No file is read."""
    home = Path.home()
    entries = {}
    for name in HOME_DIRS:
        root = home / name
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            for entry in dirnames + filenames:
                full = Path(dirpath) / entry
                entries[full.relative_to(home).as_posix()] = full.lstat().st_mtime_ns
    return entries


def home_watch(action):
    base = bench() / "log" / "home-watch.json"
    now = home_listing()
    if action == "start":
        save_json(base, {"entries": now, "started": today()})
        return result("home-watch start", [rule("H1", True, len(now), None, f"baseline saved to {base}")]), EXIT_OK
    old = load_json(base, "home-watch baseline (run start first)")["entries"]
    added = sorted(set(now) - set(old))
    removed = sorted(set(old) - set(now))
    changed = sorted(k for k in set(now) & set(old) if now[k] != old[k])
    same = not (added or removed or changed)
    rules = [rule("H1", same, {"added": added, "removed": removed, "changed": changed}, "no difference",
                  "names and modification times under ~/.claude, ~/.agents and ~/.codex")]
    return result("home-watch check", rules), (EXIT_OK if same else EXIT_DIFFERENCE)


# ---------------------------------------------------------------- verify

def binary_checks(names, bins):
    rules = []
    for name in names:
        entry = bins.get(name)
        if not isinstance(entry, dict) or not entry.get("sha256"):
            rules.append(rule("V1", False, None, None, f"{name}: no recorded hash"))
            continue
        local = bin_local(name, entry)
        if local is None or not local.is_file():
            rules.append(rule("V1", False, None, entry["sha256"], f"{name}: file is missing at {local}"))
            continue
        have = record.sha256(local)
        rules.append(rule("V1", have == entry["sha256"], have, entry["sha256"], f"{name} at {local}"))
    return rules


def template_entries(root):
    """[path, size, sha256] of every regular file under `root`, sorted. Same shape as prepare.py's manifests."""
    root = Path(root)
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath) / name
            if not full.is_symlink():
                entries.append([full.relative_to(root).as_posix(), full.stat().st_size, record.sha256(full)])
    entries.sort()
    return entries


def template_tree_sha(entries):
    """SHA-256 of the canonical JSON of the entries (the same function as prepare.py `tree_hash`)."""
    canon = json.dumps(entries, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def template_check(arm, kind):
    """V4: the template tree on disk still has the entries and tree hash its manifest recorded."""
    man = bench() / "templates" / arm / f"{kind}.manifest.json"
    tree = bench() / "templates" / arm / kind
    if not man.is_file():
        return rule("V4", False, None, None, f"{arm}: {kind} manifest is missing")
    if not tree.is_dir():
        return rule("V4", False, None, None, f"{arm}: {kind} template folder is missing")
    data = load_json(man, f"{kind} manifest of {arm}")
    entries = template_entries(tree)
    have = template_tree_sha(entries)
    want = data.get("tree_sha256")
    same = bool(want) and have == want and entries == data.get("entries")
    return rule("V4", same, have, want, f"{arm}: {kind} tree recomputed against {man.name}")


def arm_checks(arm):
    data = load_arm(arm)
    inst = data.get("install") if isinstance(data.get("install"), dict) else {}
    rules = []
    lock = under_bench(inst["lockfile"]) if inst.get("lockfile") else None
    if lock is None or not lock.is_file():
        rules.append(rule("V2", False, None, inst.get("lockfile_sha256"), f"{arm}: lockfile is missing"))
    else:
        have = record.sha256(lock)
        rules.append(rule("V2", have == inst.get("lockfile_sha256"), have, inst.get("lockfile_sha256"),
                          f"{arm}: lockfile {lock}"))
    sk = data.get("skills") if isinstance(data.get("skills"), dict) else {}
    if sk.get("commit"):
        snap = snapshot_dir(arm, str(sk["commit"]))
        if snap.is_dir():
            have = tree_hash(snap)
            rules.append(rule("V3", bool(sk.get("tree_sha256")) and have == sk["tree_sha256"], have,
                              sk.get("tree_sha256"), f"{arm}: skills snapshot {snap}"))
        else:
            rules.append(rule("V3", False, None, sk.get("tree_sha256"), f"{arm}: no skills snapshot at {snap}"))
    for kind in ("empty", "ref"):
        rules.append(template_check(arm, kind))
    return rules


def verify(arm):
    bins = load_binaries()
    if arm:
        arm_name(arm)
        names = list(load_arm(arm).get("binaries") or [])
        arms = [arm]
    else:
        names = sorted(bins)
        arms = sorted(p.stem for p in (bench() / "arms").glob("*.json"))
    rules = binary_checks(names, bins)
    for a in arms:
        rules += arm_checks(a)
    res = result(f"verify {arm or 'all'}", rules)
    return res, (EXIT_OK if res["pass"] else EXIT_DIFFERENCE)


# ---------------------------------------------------------------- teardown

def artifact_paths():
    """Every file that an artifacts.json under runs/ or render/ names, as absolute paths."""
    found = list((bench() / "runs").glob("*/artifacts.json")) + list((bench() / "render").rglob("artifacts.json"))
    out = []
    for f in found:
        for item in load_json(f, "artifacts.json").get("files", []):
            out.append(Path(item["path"]).absolute())
    return out


def overlaps(a, b):
    return a == b or a in b.parents or b in a.parents


def verify_artifacts_ok(runs):
    """Run report.py verify-artifacts on the runs folder. True when no record is void (A21)."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "verify-artifacts.json"
        rc = subprocess.run([sys.executable, str(SCRIPTS / "report.py"), "verify-artifacts",
                             "--records", str(runs), "--out", str(out)]).returncode
        if rc != 0:
            return False, f"report.py verify-artifacts exited {rc}"
        data = json.loads(out.read_text(encoding="utf-8"))
    void = sorted(k for k, v in data.items() if v.get("void"))
    return (not void), (f"void records: {void}" if void else f"{len(data)} records, none void")


def tree_ignore(arm):
    p = bench() / "arms" / f"{arm}.json"
    if not p.is_file():
        return []
    return list(json.loads(p.read_text(encoding="utf-8")).get("tree_ignore") or [])


def dir_bytes(p):
    if p.is_symlink() or p.is_file():
        return p.lstat().st_size
    total = 0
    for dirpath, _dirnames, filenames in os.walk(p):
        for f in filenames:
            full = Path(dirpath) / f
            if not full.is_symlink():
                total += full.lstat().st_size
    return total


def read_brew_list():
    """The formulae the Tesseract exception added (log/brew-added.txt), one per line."""
    p = bench() / "log" / "brew-added.txt"
    if not p.is_file():
        raise BadInput(f"brew list is missing: {p}")
    return [line.strip() for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def teardown_plan():
    runs = bench() / "runs"
    ok, detail = verify_artifacts_ok(runs) if runs.is_dir() else (False, "no runs folder")
    if not ok:
        raise Difference(f"verify-artifacts did not pass: {detail}")
    arts = artifact_paths()
    brew = read_brew_list()
    cands = []
    for rel in TEARDOWN_FOLDERS:
        p = bench() / rel
        if p.exists():
            cands.append(p)
    templates = bench() / "templates"
    if templates.is_dir():
        for arm_dir in sorted(p for p in templates.iterdir() if p.is_dir()):
            # templates/<arm>/empty/ stays: S05 diffs each run tree against it (integration-notes-B.md)
            for pat in tree_ignore(arm_dir.name):
                cands += list((arm_dir / "ref").glob(pat))
    if runs.is_dir():
        for run in sorted(p for p in runs.iterdir() if p.is_dir()):
            for name in ("home", "tmp"):
                if (run / name).exists():
                    cands.append(run / name)
            run_json = run / "run.json"
            if run_json.is_file():
                arm = load_json(run_json, f"run.json of {run.name}").get("arm")
                for pat in tree_ignore(arm or ""):
                    cands += list((run / "work").glob(pat))
    unique = sorted({p.absolute() for p in cands}, key=lambda p: (len(p.parts), str(p)))
    kept = []
    for p in unique:
        if any(k in p.parents for k in kept):
            continue
        kept.append(p)
    for p in kept:
        for a in arts:
            if overlaps(p, a):
                raise BadInput(f"a listed path holds or is held by an artifact: {p} and {a}")
    entries = [{"bytes": dir_bytes(p), "path": str(p)} for p in kept]
    plan = {"brew_uninstall": brew, "date": today(), "paths": entries,
            "total_bytes": sum(e["bytes"] for e in entries)}
    benchlib.supersede(bench() / "log" / "teardown.json")
    save_json(bench() / "log" / "teardown.json", plan)
    log("brew uninstall command (run by teardown brew-uninstall): brew uninstall " + " ".join(brew))
    rules = [rule("T1", True, len(entries), None, f"verify-artifacts: {detail}; plan written to log/teardown.json")]
    return result("teardown plan", rules), EXIT_OK


def add_write(p):
    if p.is_symlink() or not p.exists():
        return
    mode = p.lstat().st_mode
    if not mode & stat.S_IWUSR:
        os.chmod(p, mode | stat.S_IWUSR)


def restore_write(path):
    """Add the owner write bit to the parent folder, the folder itself and all that it holds (not links)."""
    if bench() in path.parent.parents:
        add_write(path.parent)
    add_write(path)
    if path.is_dir() and not path.is_symlink():
        for dirpath, dirnames, filenames in os.walk(path):
            add_write(Path(dirpath))
            for f in filenames:
                add_write(Path(dirpath) / f)


def _brew_uninstall(argv):
    """Run the brew uninstall of the Tesseract exception (A33). The self-test replaces this function."""
    return subprocess.run(argv).returncode


def teardown_trash(paths):
    plan_path = bench() / "log" / "teardown.json"
    plan = load_json(plan_path, "log/teardown.json (run teardown plan first)")
    listed = {e["path"] for e in plan["paths"]}
    arts = artifact_paths()
    targets = [str(Path(p).absolute()) for p in paths] if paths else sorted(listed)
    for t in targets:
        if t not in listed:
            raise BadInput(f"refused: not on the teardown list: {t}")
        for a in arts:
            if overlaps(Path(t), a):
                raise BadInput(f"refused: {t} holds or is held by an artifact {a}")
    rules = []
    for t in targets:
        p = Path(t)
        if not p.exists() and not p.is_symlink():
            rules.append(rule("T2", True, "absent", None, f"already gone: {t}"))
            continue
        restore_write(p)
        rc = subprocess.run([TRASH, t]).returncode
        if rc != 0:
            raise StepFailed(f"{TRASH} exited {rc} for {t}")
        rules.append(rule("T2", True, "trashed", None, t))
    return result("teardown trash", rules), EXIT_OK


def teardown_brew():
    """`teardown brew-uninstall`: remove the brew packages that the plan lists. Never part of `trash`."""
    plan = load_json(bench() / "log" / "teardown.json", "log/teardown.json (run teardown plan first)")
    names = plan.get("brew_uninstall") or []
    if not names:
        raise BadInput("the plan lists no brew package")
    argv = ["brew", "uninstall", *names]
    log("brew uninstall command: " + " ".join(argv))
    rc = _brew_uninstall(argv)
    rules = [rule("T3", rc == 0, rc, 0, "brew uninstall of the Tesseract exception list")]
    if rc != 0:
        raise StepFailed(f"brew uninstall exited {rc}")
    return result("teardown brew-uninstall", rules), EXIT_OK


# ---------------------------------------------------------------- command line

def build_parser():
    parser = argparse.ArgumentParser(description="S25 provision: setup downloads, locks, skills, home watch, "
                                                 "verify and teardown (harness 3.4, 3.10).")
    parser.add_argument("--self-test", action="store_true", help="run the self-test and exit")
    sub = parser.add_subparsers(dest="cmd")

    def out(p):
        p.add_argument("--out", help="write the result JSON here (default: stdout)")
        return p

    binary = sub.add_parser("binary")
    bsub = binary.add_subparsers(dest="action", required=True)
    out(bsub.add_parser("fetch")).add_argument("name")
    rec = out(bsub.add_parser("record"))
    rec.add_argument("name")
    rec.add_argument("path")

    lock = sub.add_parser("lock")
    lsub = lock.add_subparsers(dest="action", required=True)
    out(lsub.add_parser("install")).add_argument("arm")

    skills = sub.add_parser("skills")
    ssub = skills.add_subparsers(dest="action", required=True)
    out(ssub.add_parser("snapshot")).add_argument("arm")
    si = out(ssub.add_parser("install"))
    si.add_argument("arm")
    si.add_argument("template_dir")

    hw = out(sub.add_parser("home-watch"))
    hw.add_argument("action", choices=["start", "check"])

    v = out(sub.add_parser("verify"))
    v.add_argument("arm", nargs="?")

    td = sub.add_parser("teardown")
    tsub = td.add_subparsers(dest="action", required=True)
    out(tsub.add_parser("plan"))
    tt = out(tsub.add_parser("trash"))
    tt.add_argument("paths", nargs="*", help="paths from the plan; none means every path of the plan (no brew step)")
    out(tsub.add_parser("brew-uninstall", help="brew uninstall of the plan's list; run only on its own"))
    return parser


def dispatch(a):
    if a.cmd == "binary":
        return binary_fetch(a.name) if a.action == "fetch" else binary_record(a.name, a.path)
    if a.cmd == "lock":
        return lock_install(a.arm)
    if a.cmd == "skills":
        return skills_snapshot(a.arm) if a.action == "snapshot" else skills_install(a.arm, a.template_dir)
    if a.cmd == "home-watch":
        return home_watch(a.action)
    if a.cmd == "verify":
        return verify(a.arm)
    if a.cmd == "teardown":
        if a.action == "plan":
            return teardown_plan()
        return teardown_brew() if a.action == "brew-uninstall" else teardown_trash(a.paths)
    raise BadInput("no command given")


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.self_test:
        return selftest()
    if not args.cmd:
        parser.print_help(sys.stderr)
        return EXIT_BAD_INPUT
    try:
        res, code = dispatch(args)
    except BadInput as exc:
        print(f"provision: bad input: {exc}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except Difference as exc:
        print(f"provision: difference: {exc}", file=sys.stderr)
        return EXIT_DIFFERENCE
    except StepFailed as exc:
        print(f"provision: step failed: {exc}", file=sys.stderr)
        return EXIT_INTERNAL
    except Exception as exc:  # noqa: BLE001
        print(f"provision: internal error: {exc!r}", file=sys.stderr)
        return EXIT_INTERNAL
    emit(res, args.out)
    return code


# ---------------------------------------------------------------- self-test
# Inputs are made with Pillow and ffmpeg lavfi, and kept in scripts/testdata/S25/. Every
# transfer, trash and brew call is a stub inside this process, except the one curl run that
# proves `--proto =https` refuses plain http; it contacts no host.

SELF_DIR = SCRIPTS / "testdata" / "S25"
NPM_INTEGRITY = "sha512-AAAA1111"
TRANSFER_CALLS = []
BREW_CALLS = []
FAKE_NPM = """#!/bin/sh
echo "fake npm $*"
if [ "$1" = "ci" ] && [ -f fail-ci ]; then exit 1; fi
if [ "$1" = "audit" ] && [ -f fail-audit ]; then exit 1; fi
env > "env-$1.txt"
exit 0
"""
FAKE_TRASH = """#!/bin/sh
mv "$1" "$FAKE_TRASH_DIR/$(basename "$1")-$(ls "$FAKE_TRASH_DIR" | wc -l | tr -d ' ')"
"""


def write_exec(path, text):
    Path(path).write_text(text, encoding="utf-8")
    os.chmod(path, 0o755)


def make_fixtures():
    """Write the self-test inputs: a Pillow PNG, a one-frame ffmpeg lavfi clip, a skills archive and a lockfile."""
    from PIL import Image
    import io
    SELF_DIR.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (16, 16), (200, 30, 30)).save(SELF_DIR / "sample.png")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=64x64:d=0.2",
                    "-frames:v", "1", "-c:v", "mpeg4", str(SELF_DIR / "sample.mp4")], check=True)
    arch = SELF_DIR / "repo" / "archive"
    arch.mkdir(parents=True, exist_ok=True)
    members = {
        "repo-abc1234/README.md": b"not a skill\n",
        "repo-abc1234/skills/demo/SKILL.md": b"# demo\n",
        "repo-abc1234/skills/demo/notes.txt": b"notes\n",
        "repo-abc1234/skills/other/SKILL.md": b"# other\n",
    }
    with tarfile.open(arch / "abc1234.tar.gz", "w:gz") as tf:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    lock = {"name": "demo", "lockfileVersion": 3, "requires": True,
            "packages": {"": {"name": "demo"},
                         "node_modules/left-pad": {"version": "1.3.0", "integrity": NPM_INTEGRITY}}}
    (SELF_DIR / "package-lock.json").write_text(json.dumps(lock, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def stub_transfer(argv):
    """Stand-in for curl: checks the protocol flag, then copies a file:// URL. Other URLs fail."""
    if argv[argv.index("--proto") + 1] != "=https":
        return 22
    url = argv[-1]
    TRANSFER_CALLS.append(url)
    if not url.startswith("file://"):
        return 22
    src = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path))
    if not src.is_file():
        return 22
    shutil.copyfile(src, Path(argv[argv.index("--output") + 1]))
    return 0


def stub_brew(argv):
    BREW_CALLS.append(list(argv))
    return 0


def write_arm(root, mutate=None):
    lock = root / "tools" / "demo" / "project" / "package-lock.json"
    data = {
        "arm": "demo", "binaries": ["sample"], "env": {}, "forbidden_env": [], "required_env": {},
        "install": {"cmd": "npm ci", "cwd": "tools/demo/project",
                    "lockfile": "tools/demo/project/package-lock.json",
                    "lockfile_sha256": record.sha256(lock),
                    "integrity": {"left-pad@1.3.0": NPM_INTEGRITY}},
        "skills": {"repo": (SELF_DIR / "repo").as_uri(), "commit": "abc1234", "path": "skills",
                   "from_package": "", "tree_sha256": ""},
        "tree_ignore": ["node_modules"],
    }
    if mutate:
        mutate(data)
    save_json(root / "arms" / "demo.json", data)


def fresh(parent, mutate=None, brew=True):
    """A new bench folder under `parent`, with the fake npm and trash on bench-path's PATH."""
    global TRASH
    root = Path(tempfile.mkdtemp(dir=parent))
    benchlib.BENCH = root
    fake = root / "fakebin"
    fake.mkdir()
    write_exec(fake / "npm", FAKE_NPM)
    write_exec(fake / "trash", FAKE_TRASH)
    TRASH = str(fake / "trash")
    trashbin = root / "trashbin"
    trashbin.mkdir()
    os.environ["FAKE_TRASH_DIR"] = str(trashbin)
    save_json(root / "bench-path.json", {"PATH": [str(fake), "/usr/bin", "/bin"], "srt": ["srt"]})
    proj = root / "tools" / "demo" / "project"
    proj.mkdir(parents=True)
    shutil.copyfile(SELF_DIR / "package-lock.json", proj / "package-lock.json")
    (root / "arms").mkdir()
    (root / "log").mkdir()
    if brew:
        (root / "log" / "brew-added.txt").write_text("tesseract\nleptonica\n", encoding="utf-8")
    write_arm(root, mutate)
    return root


def verdict(ok_pass, ok_fail):
    return ok_pass and ok_fail, f"pass case {'ok' if ok_pass else 'FAILED'}, fail case {'ok' if ok_fail else 'FAILED'}"


def case_B1(parent):
    png = SELF_DIR / "sample.png"
    root = fresh(parent)
    save_json(root / "binaries.json", {"sample": {"url": png.as_uri()}})
    _res, code = binary_fetch("sample")
    e = load_json(root / "binaries.json", "binaries.json")["sample"]
    ok_pass = (code == 0 and e.get("sha256") == record.sha256(png) and e.get("size") == png.stat().st_size
               and e.get("date") == today() and (root / "tools" / "_bin" / "sample" / "sample.png").is_file())
    root2 = fresh(parent)
    save_json(root2 / "binaries.json", {"sample2": {"url": png.as_uri(), "file": "x2.png",
                                                   "digest": "sha256:" + "0" * 64}})
    try:
        binary_fetch("sample2")
        ok_fail = False
    except Difference:
        e2 = load_json(root2 / "binaries.json", "binaries.json")["sample2"]
        ok_fail = "sha256" not in e2 and not (root2 / "tools" / "_bin" / "sample2" / "x2.png").exists()
    return verdict(ok_pass, ok_fail)


def case_B2(parent):
    png = SELF_DIR / "sample.png"
    root = fresh(parent)
    save_json(root / "binaries.json", {"sample": {"url": png.as_uri()}})
    binary_fetch("sample")
    n = len(TRANSFER_CALLS)
    res, code = binary_fetch("sample")
    ok_pass = code == 0 and len(TRANSFER_CALLS) == n and res["rules"][0]["rule"] == "B0"
    dest = root / "tools" / "_bin" / "sample" / "sample.png"
    dest.write_bytes(b"tampered")
    try:
        binary_fetch("sample")
        ok_fail = False
    except Difference:
        ok_fail = dest.read_bytes() == b"tampered"
    return verdict(ok_pass, ok_fail)


def case_B3(parent):
    argv = curl_argv("https://example.invalid/x.tar.gz", parent / "x")
    ok_pass = (argv[argv.index("--proto") + 1] == "=https" and "--fail" in argv and "--location" in argv
               and argv[-1] == "https://example.invalid/x.tar.gz")
    rc = subprocess.run([CURL, "--fail", "--location", "--proto", "=https", "--output", str(parent / "probe.out"),
                         "http://127.0.0.1:9/x"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=60).returncode
    return verdict(ok_pass, rc != 0)


def case_B4(parent):
    mp4 = SELF_DIR / "sample.mp4"
    root = fresh(parent)
    _res, code = binary_record("ff", mp4)
    e = load_json(root / "binaries.json", "binaries.json")["ff"]
    ok_pass = code == 0 and e["sha256"] == record.sha256(mp4) and Path(e["path"]).is_absolute()
    root2 = fresh(parent)
    binary_record("ff", SELF_DIR / "sample.png")
    try:
        binary_record("ff", mp4)
        ok_fail = False
    except Difference:
        ok_fail = True
    return verdict(ok_pass, ok_fail)


def case_L1(parent):
    root = fresh(parent)
    _res, code = lock_install("demo")
    ok_pass = code == 0 and (root / "tools" / "demo" / "project" / "env-ci.txt").is_file()
    root2 = fresh(parent, mutate=lambda d: d["install"].update(lockfile_sha256="0" * 64))
    try:
        lock_install("demo")
        ok_fail = False
    except Difference:
        ok_fail = not (root2 / "tools" / "demo" / "project" / "env-ci.txt").exists()
    return verdict(ok_pass, ok_fail)


def case_L2(parent):
    root = fresh(parent)
    lock = root / "tools" / "demo" / "project" / "package-lock.json"
    ok_pass = all(r["pass"] for r in check_integrity(lock, "npm", {"left-pad@1.3.0": NPM_INTEGRITY}))
    ok_fail = not all(r["pass"] for r in check_integrity(lock, "npm", {"left-pad@1.3.0": "sha512-WRONG"}))
    return verdict(ok_pass, ok_fail)


def case_L3(parent):
    ok_pass = (parse_install_cmd("npm ci")[0] == "npm" and parse_install_cmd("npm ci --ignore-scripts")[0] == "npm"
               and parse_install_cmd("cargo install --locked --version 1.4.1 fframes")[0] == "cargo")
    refused = []
    for cmd in ("npm install", "cargo install fframes", "cargo install --locked --version ^1.4.1 fframes",
                "npm ci && rm -rf x"):
        try:
            parse_install_cmd(cmd)
            refused.append(False)
        except BadInput:
            refused.append(True)
    return verdict(ok_pass, all(refused))


def case_L4(parent):
    root = fresh(parent)
    _res, code = lock_install("demo")
    proj = root / "tools" / "demo" / "project"
    env_text = (proj / "env-ci.txt").read_text(encoding="utf-8")
    log_text = (root / "arms" / "demo.setup.log").read_text(encoding="utf-8")
    ok_pass = (code == 0 and "npm_config_offline" not in env_text and "CARGO_NET_OFFLINE" not in env_text
               and f"HOME={root}/tools/demo/setup-home/home" in env_text
               and "$ npm audit signatures" in log_text and "[exit 0]" in log_text)
    root2 = fresh(parent)
    (root2 / "tools" / "demo" / "project" / "fail-ci").write_text("", encoding="utf-8")
    try:
        lock_install("demo")
        failed_ci = False
    except StepFailed:
        failed_ci = True
    root3 = fresh(parent)
    (root3 / "tools" / "demo" / "project" / "fail-audit").write_text("", encoding="utf-8")
    try:
        lock_install("demo")
        failed_audit = False
    except Difference:
        failed_audit = True
    return verdict(ok_pass, failed_ci and failed_audit)


def case_S1(parent):
    root = fresh(parent)
    skills_snapshot("demo")
    snap = root / "skills" / "demo" / "abc1234"
    files = sorted(p.relative_to(snap).as_posix() for p in snap.rglob("*") if p.is_file())
    ok_pass = files == ["demo/SKILL.md", "demo/notes.txt", "other/SKILL.md"]
    root2 = fresh(parent, mutate=lambda d: d["skills"].update(path="skills/missing"))
    try:
        skills_snapshot("demo")
        ok_fail = False
    except BadInput:
        ok_fail = not (root2 / "skills" / "demo" / "abc1234").exists()
    return verdict(ok_pass, ok_fail)


def case_S2(parent):
    root = fresh(parent)
    skills_snapshot("demo")
    snap = root / "skills" / "demo" / "abc1234"
    lines = sorted(f"{p.relative_to(snap).as_posix()} {record.sha256(p)}" for p in snap.rglob("*") if p.is_file())
    expected = hashlib.sha256("".join(line + "\n" for line in lines).encode("utf-8")).hexdigest()
    ok_pass = tree_hash(snap) == expected
    root2 = fresh(parent, mutate=lambda d: d["skills"].update(tree_sha256="0" * 64))
    try:
        skills_snapshot("demo")
        ok_fail = False
    except Difference:
        ok_fail = True
    return verdict(ok_pass, ok_fail)


def case_S3(parent):
    root = fresh(parent)
    pkg = root / "pkg" / "skills"
    (pkg / "demo").mkdir(parents=True)
    (pkg / "demo" / "SKILL.md").write_text("# pkg\n", encoding="utf-8")
    root_pkg = fresh(parent, mutate=lambda d: d.update(skills={"commit": "pkg1", "from_package": str(pkg),
                                                               "path": "", "repo": "", "tree_sha256": ""}))
    n = len(TRANSFER_CALLS)
    skills_snapshot("demo")
    ok_pass = ((root_pkg / "skills" / "demo" / "pkg1" / "demo" / "SKILL.md").is_file()
               and len(TRANSFER_CALLS) == n)
    root2 = fresh(parent, mutate=lambda d: d.update(skills={"commit": "pkg1",
                                                            "from_package": str(root / "missing"), "path": "",
                                                            "repo": "", "tree_sha256": ""}))
    try:
        skills_snapshot("demo")
        ok_fail = False
    except BadInput:
        ok_fail = True
    return verdict(ok_pass, ok_fail)


def case_S4(parent):
    root = fresh(parent)
    skills_snapshot("demo")
    h = tree_hash(root / "skills" / "demo" / "abc1234")
    write_arm(root, lambda d: d["skills"].update(tree_sha256=h))
    tdir = root / "templates" / "demo" / "empty"
    tdir.mkdir(parents=True)
    skills_install("demo", str(tdir))
    ok_pass = (tdir / ".claude" / "skills" / "demo" / "SKILL.md").is_file()
    other = root / "tools" / "demo" / "project"
    try:
        skills_install("demo", str(other))
        ok_fail = False
    except BadInput:
        ok_fail = not (other / ".claude").exists()
    return verdict(ok_pass, ok_fail)


def case_S5(parent):
    root = fresh(parent)
    skills_snapshot("demo")
    res, code = skills_snapshot("demo")
    ok_pass = code == 0 and any(r["rule"] == "S5" and r["pass"] for r in res["rules"])
    root2 = fresh(parent)
    skills_snapshot("demo")
    (root2 / "skills" / "demo" / "abc1234" / "other" / "SKILL.md").write_text("changed\n", encoding="utf-8")
    try:
        skills_snapshot("demo")
        ok_fail = False
    except Difference:
        ok_fail = True
    return verdict(ok_pass, ok_fail)


def case_H1(parent):
    root = fresh(parent)
    home = root / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude" / "a.txt").write_text("a", encoding="utf-8")
    old_home = os.environ.get("HOME")
    os.environ["HOME"] = str(home)
    try:
        home_watch("start")
        _res, code = home_watch("check")
        ok_pass = code == 0
        (home / ".claude" / "b.txt").write_text("b", encoding="utf-8")
        res2, code2 = home_watch("check")
        ok_fail = code2 == EXIT_DIFFERENCE and ".claude/b.txt" in res2["rules"][0]["measured"]["added"]
    finally:
        if old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old_home
    return verdict(ok_pass, ok_fail)


def verified_root(parent):
    """A bench whose binary, lockfile, skills snapshot and manifests all match their records."""
    png = SELF_DIR / "sample.png"
    root = fresh(parent)
    (root / "tools" / "_bin" / "sample").mkdir(parents=True)
    shutil.copyfile(png, root / "tools" / "_bin" / "sample" / "sample.png")
    save_json(root / "binaries.json", {"sample": {"url": png.as_uri(), "file": "sample.png",
                                                  "sha256": record.sha256(png), "size": png.stat().st_size}})
    skills_snapshot("demo")
    h = tree_hash(root / "skills" / "demo" / "abc1234")
    write_arm(root, lambda d: d["skills"].update(tree_sha256=h))
    for kind in ("empty", "ref"):
        tree = root / "templates" / "demo" / kind
        tree.mkdir(parents=True, exist_ok=True)
        (tree / "f.txt").write_text(f"{kind}\n", encoding="utf-8")
        entries = template_entries(tree)
        (root / "templates" / "demo" / f"{kind}.manifest.json").write_text(
            json.dumps({"entries": entries, "tree_sha256": template_tree_sha(entries)}) + "\n", encoding="utf-8")
    return root


def case_V1(parent):
    root = verified_root(parent)
    code_pass = verify("demo")[1]
    (root / "tools" / "_bin" / "sample" / "sample.png").write_bytes(b"x")
    code_fail = verify("demo")[1]
    return verdict(code_pass == EXIT_OK, code_fail == EXIT_DIFFERENCE)


def case_V2(parent):
    root = verified_root(parent)
    rules = {r["rule"]: r["pass"] for r in arm_checks("demo")}
    ok_pass = rules.get("V2") is True and rules.get("V3") is True
    lock = root / "tools" / "demo" / "project" / "package-lock.json"
    lock.write_text(lock.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    (root / "skills" / "demo" / "abc1234" / "other" / "SKILL.md").write_text("changed\n", encoding="utf-8")
    rules2 = {r["rule"]: r["pass"] for r in arm_checks("demo")}
    ok_fail = rules2.get("V2") is False and rules2.get("V3") is False
    return verdict(ok_pass, ok_fail)


def case_V4(parent):
    root = verified_root(parent)
    ok_pass = template_check("demo", "ref")["pass"] and template_check("demo", "empty")["pass"]
    (root / "templates" / "demo" / "ref" / "f.txt").write_text("changed\n", encoding="utf-8")
    ok_fail = template_check("demo", "ref")["pass"] is False and template_check("demo", "empty")["pass"] is True
    return verdict(ok_pass, ok_fail)


def runs_setup(root, good=True):
    """One run folder with a real artifact, plus the folders the teardown plan lists."""
    run = root / "runs" / "R1-A-N1-demo-r1"
    (run / "work" / "node_modules").mkdir(parents=True)
    (run / "work" / "node_modules" / "x.js").write_text("x", encoding="utf-8")
    art = run / "work" / "out.mp4"
    art.write_bytes(b"artifact")
    (run / "run.json").write_text(json.dumps({"arm": "demo"}), encoding="utf-8")
    save_json(run / "artifacts.json", {"files": [{"path": str(art), "size": art.stat().st_size,
                                                  "sha256": record.sha256(art) if good else "0" * 64}]})
    (run / "home").mkdir()
    (run / "tmp").mkdir()
    for rel in ("smoke", "gate", "skills", "scripts/.venv", "templates/demo/empty"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    return run


def case_T1(parent):
    root = fresh(parent)
    runs_setup(root)
    code_pass = teardown_plan()[1]
    ok_pass = code_pass == EXIT_OK and (root / "log" / "teardown.json").is_file()
    root2 = fresh(parent)
    runs_setup(root2, good=False)
    try:
        teardown_plan()
        ok_fail = False
    except Difference:
        ok_fail = not (root2 / "log" / "teardown.json").exists()
    return verdict(ok_pass, ok_fail)


def case_T2(parent):
    root = fresh(parent)
    run = runs_setup(root)
    teardown_plan()
    listed = {e["path"] for e in load_json(root / "log" / "teardown.json", "teardown.json")["paths"]}
    wanted = [root / "tools", root / "skills", root / "smoke", root / "gate", root / "scripts" / ".venv",
              run / "home", run / "tmp", run / "work" / "node_modules"]
    ok_pass = all(str(p) in listed for p in wanted) and not any("/templates/demo/empty" in x for x in listed)
    root2 = fresh(parent, mutate=lambda d: d.update(tree_ignore=["out.mp4"]))
    runs_setup(root2)
    try:
        teardown_plan()
        ok_fail = False
    except BadInput:
        ok_fail = True
    return verdict(ok_pass, ok_fail)


def case_T3(parent):
    root = fresh(parent)
    runs_setup(root)
    teardown_plan()
    locked = root / "tools" / "demo" / "project" / "locked"
    locked.mkdir(parents=True)
    f = locked / "file.txt"
    f.write_text("x", encoding="utf-8")
    os.chmod(f, 0o444)
    os.chmod(locked, 0o555)
    _res, code = teardown_trash([str(root / "tools")])
    ok_pass = code == EXIT_OK and not (root / "tools").exists() and any((root / "trashbin").iterdir())
    root2 = fresh(parent)
    runs_setup(root2)
    teardown_plan()
    try:
        teardown_trash([str(root2 / "arms")])
        ok_fail = False
    except BadInput:
        ok_fail = (root2 / "arms").exists()
    return verdict(ok_pass, ok_fail)


def case_T4(parent):
    root = fresh(parent)
    run = runs_setup(root)
    teardown_plan()
    plan_path = root / "log" / "teardown.json"
    plan = load_json(plan_path, "teardown.json")
    art = run / "work" / "out.mp4"
    plan["paths"].append({"bytes": 0, "path": str(art)})
    save_json(plan_path, plan)
    try:
        teardown_trash([str(art)])
        ok_fail = False
    except BadInput:
        ok_fail = art.exists()
    try:
        teardown_trash([str(root / "templates" / "demo" / "empty")])
        kept = False
    except BadInput:
        kept = (root / "templates" / "demo" / "empty").exists()
    return verdict(kept, ok_fail)


def case_T5(parent):
    root = fresh(parent)
    runs_setup(root)
    teardown_plan()
    brew = load_json(root / "log" / "teardown.json", "teardown.json")["brew_uninstall"]
    calls_before = len(BREW_CALLS)
    teardown_trash([])
    no_default = len(BREW_CALLS) == calls_before
    teardown_brew()
    ok_pass = (brew == ["tesseract", "leptonica"] and no_default
               and BREW_CALLS[-1] == ["brew", "uninstall", "tesseract", "leptonica"])
    root2 = fresh(parent, brew=False)
    runs_setup(root2)
    try:
        teardown_plan()
        ok_fail = False
    except BadInput:
        ok_fail = True
    return verdict(ok_pass, ok_fail)


CASES = [
    ("B1", "binary fetch writes size, hash and date; refuses a wrong digest", case_B1),
    ("B2", "binary fetch skips a matching file; refuses to replace a changed one", case_B2),
    ("B3", "downloads use --proto =https; plain http is refused", case_B3),
    ("B4", "binary record adds a file; refuses to replace a different one", case_B4),
    ("L1", "lock install checks the lockfile SHA-256 before running", case_L1),
    ("L2", "lock install checks each package's integrity value", case_L2),
    ("L3", "lock install accepts only npm ci or pinned cargo install --locked", case_L3),
    ("L4", "lock install runs with offline variables removed; failed step and failed audit stop it", case_L4),
    ("S1", "skills snapshot keeps only skills.path; a missing path is refused", case_S1),
    ("S2", "skills tree hash is over sorted path and hash lines; a recorded mismatch stops it", case_S2),
    ("S3", "skills snapshot from from_package makes no transfer; a missing package is refused", case_S3),
    ("S4", "skills install copies into templates/ only", case_S4),
    ("S5", "skills snapshot keeps an equal snapshot; refuses a changed one", case_S5),
    ("H1", "home-watch passes when nothing changed; a new file under ~/.claude fails", case_H1),
    ("V1", "verify hashes binaries again and exits 5 on a changed file", case_V1),
    ("V2", "verify hashes the lockfile and the skills tree again", case_V2),
    ("V4", "verify recomputes the template tree against its manifest", case_V4),
    ("T1", "teardown plan requires verify-artifacts to pass", case_T1),
    ("T2", "teardown plan lists the folders of 3.10 and refuses an artifact", case_T2),
    ("T3", "teardown trash moves listed paths only and restores write permission", case_T3),
    ("T4", "teardown trash refuses an artifact path even when listed", case_T4),
    ("T5", "teardown uninstalls exactly the brew-added list", case_T5),
]


def selftest():
    global _transfer, TRASH, _brew_uninstall
    saved = (benchlib.BENCH, _transfer, TRASH, _brew_uninstall, os.environ.get("HOME"),
             os.environ.get("FAKE_TRASH_DIR"))
    _transfer = stub_transfer
    _brew_uninstall = stub_brew
    failures = 0
    try:
        make_fixtures()
        parent = SELF_DIR / "work"
        parent.mkdir(parents=True, exist_ok=True)
        for rid, title, fn in CASES:
            try:
                ok, detail = fn(parent)
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, f"exception {exc!r}"
            failures += 0 if ok else 1
            print(f"{'PASS' if ok else 'FAIL'} {rid} {title}: {detail}")
    finally:
        benchlib.BENCH, _transfer, TRASH, _brew_uninstall = saved[0], saved[1], saved[2], saved[3]
        if saved[4] is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = saved[4]
        if saved[5] is None:
            os.environ.pop("FAKE_TRASH_DIR", None)
        else:
            os.environ["FAKE_TRASH_DIR"] = saved[5]
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
