"""Run records: SHA-256 of a file, and load and save of a run's run.json."""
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
