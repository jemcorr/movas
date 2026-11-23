"""Run records: SHA-256, run.json, the one artifacts.json schema, and keeping records aside."""
import hashlib
import json
from pathlib import Path


def sha256(path):
    """Return the SHA-256 hex digest of the file at `path`, read in chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(run_dir):
    """Return the parsed `run.json` of `run_dir`. Raises when it is missing."""
    return json.loads((Path(run_dir) / "run.json").read_text(encoding="utf-8"))


def save(run_dir, obj):
    """Write `obj` as `run.json` in `run_dir` with sorted keys and 2-space indent."""
    text = json.dumps(obj, sort_keys=True, indent=2) + "\n"
    (Path(run_dir) / "run.json").write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- artifacts.json (rubric A21, 7.1)

ARTIFACTS_SCHEMA = 1
ARTIFACT_KINDS = ("tree", "tree-f1", "session", "session-f1", "session-file", "agent-output",
                  "scorer-master", "render-output", "render-log", "lossless-ref", "probe", "diff")


def _now():
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_artifacts(folder):
    """Return the `files` list of `folder/artifacts.json`, [] when the file is missing.

    Raises ValueError on an old shape (a dict keyed by file name, or an
    `artifacts` list), so that a record written before the one schema is
    found instead of read wrong.
    """
    path = Path(folder) / "artifacts.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("files"), list):
        raise ValueError(f"{path} is not of the one artifacts schema ({{'schema': 1, 'files': [...]}})")
    return data["files"]


def artifact(path, kind, writer):
    """Return one artifacts.json entry for an existing file: path, size, sha256, kind, writer, time."""
    p = Path(path).resolve()
    if kind not in ARTIFACT_KINDS:
        raise ValueError(f"artifact kind {kind!r} is not one of {ARTIFACT_KINDS}")
    if not p.is_file():
        raise ValueError(f"artifact {p} is not a file")
    return {"path": str(p), "size": p.stat().st_size, "sha256": sha256(p),
            "kind": kind, "writer": str(writer), "time": _now()}


def add_artifacts(folder, items, writer):
    """Add `(path, kind)` items to `folder/artifacts.json` and return the full files list.

    The same path with the same SHA-256 stays as it is. The same path with
    another SHA-256 raises ValueError: a recorded file never changes, and the
    writer moves the old file aside with `keep_aside` first.
    """
    files = load_artifacts(folder)
    by_path = {f["path"]: f for f in files}
    for path, kind in items:
        entry = artifact(path, kind, writer)
        old = by_path.get(entry["path"])
        if old is None:
            files.append(entry)
            by_path[entry["path"]] = entry
        elif old["sha256"] != entry["sha256"] or int(old["size"]) != entry["size"]:
            raise ValueError(f"{entry['path']} changed after it was recorded in artifacts.json")
    text = json.dumps({"schema": ARTIFACTS_SCHEMA, "files": files}, sort_keys=True, indent=2) + "\n"
    (Path(folder) / "artifacts.json").write_text(text, encoding="utf-8")
    return files


# ---------------------------------------------------------------- the repo copy (harness 1, rubric A21)

def repo_runs():
    """Return `docs/bench/runs/` of the movas repository, where a run's small files are copied.

    `bench-path.json` key `repo_runs` wins (the account mode, where the repo
    is not under the bench account's home); else `~/git/movas/docs/bench/runs`.
    """
    import benchlib
    cfg = Path(benchlib.BENCH) / "bench-path.json"
    if cfg.is_file():
        value = json.loads(cfg.read_text(encoding="utf-8")).get("repo_runs")
        if value:
            return Path(value)
    return Path.home() / "git" / "movas" / "docs" / "bench" / "runs"


# ---------------------------------------------------------------- keeping records (ruling 4, ruling 5)

def keep_aside(path, suffix="superseded"):
    """Alias of `benchlib.supersede(path, suffix)`: move a file or folder to `<name>.<suffix>-<n>`; return it or None."""
    import benchlib
    return benchlib.supersede(path, suffix)


def next_attempt(folder, prefix="a"):
    """Return `folder/<prefix><n>`, the first attempt folder that does not exist, created."""
    base = Path(folder)
    base.mkdir(parents=True, exist_ok=True)
    n = 1
    while (base / f"{prefix}{n}").exists():
        n += 1
    target = base / f"{prefix}{n}"
    target.mkdir()
    return target


def clone(src, dst):
    """Copy a file or a tree as an APFS clone (`cp -c`), with a plain copy where cloning fails.

    The destination must not exist.
    """
    import shutil
    import subprocess
    s, d = Path(src), Path(dst)
    if d.exists():
        raise FileExistsError(f"{d} exists")
    d.parent.mkdir(parents=True, exist_ok=True)
    flags = ["-c", "-R", "-p"] if s.is_dir() else ["-c", "-p"]
    done = subprocess.run(["cp", *flags, str(s), str(d)], capture_output=True, check=False)
    if done.returncode == 0:
        return d
    if d.exists():
        raise OSError(f"cp -c left a partial copy at {d}: {done.stderr.decode(errors='replace')}")
    if s.is_dir():
        shutil.copytree(s, d, symlinks=True)
    else:
        shutil.copy2(s, d)
    return d


def _self_test():
    """Pass and fail cases of the parts added in the integration pass. Returns the exit code."""
    import sys
    import tempfile
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print(f"{'ok  ' if ok else 'FAIL'} {name}")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        a = root / "a.bin"
        a.write_bytes(b"abc")
        files = add_artifacts(root, [(a, "tree")], "S05")
        data = json.loads((root / "artifacts.json").read_text())
        case("artifacts pass: one schema with path, size, sha256, kind",
             data["schema"] == 1 and files[0]["size"] == 3 and files[0]["kind"] == "tree"
             and files[0]["sha256"] == sha256(a))
        add_artifacts(root, [(a, "tree")], "S05")
        case("artifacts: the same file twice is one entry", len(load_artifacts(root)) == 1)
        a.write_bytes(b"abd")
        try:
            add_artifacts(root, [(a, "tree")], "S05")
            case("artifacts fail: a changed recorded file is refused", False)
        except ValueError:
            case("artifacts fail: a changed recorded file is refused", True)
        (root / "old").mkdir()
        (root / "old" / "artifacts.json").write_text('{"tree.tar": {"path": "x"}}')
        try:
            load_artifacts(root / "old")
            case("artifacts fail: an old shape is refused", False)
        except ValueError:
            case("artifacts fail: an old shape is refused", True)
        try:
            artifact(a, "nonsense", "S05")
            case("artifacts fail: an unknown kind is refused", False)
        except ValueError:
            case("artifacts fail: an unknown kind is refused", True)
        moved = keep_aside(a)
        a.write_bytes(b"new")
        moved2 = keep_aside(a)
        case("keep_aside pass: numbered, nothing lost",
             moved.name == "a.bin.superseded-1" and moved2.name == "a.bin.superseded-2"
             and moved.read_bytes() == b"abd")
        case("keep_aside fail case: a missing path returns None", keep_aside(root / "none") is None)
        first, second = next_attempt(root / "p"), next_attempt(root / "p")
        case("next_attempt numbers attempts", first.name == "a1" and second.name == "a2")
        (root / "tree").mkdir()
        (root / "tree" / "f.txt").write_text("x")
        clone(root / "tree", root / "tree2")
        case("clone pass: a tree is copied", (root / "tree2" / "f.txt").read_text() == "x")
        try:
            clone(root / "tree", root / "tree2")
            case("clone fail: an existing destination is refused", False)
        except FileExistsError:
            case("clone fail: an existing destination is refused", True)
    print(f"record self-test: {sum(results)} of {len(results)} ok")
    return 0 if all(results) else 1


if __name__ == "__main__":
    import sys as _sys
    _sys.exit(_self_test())
