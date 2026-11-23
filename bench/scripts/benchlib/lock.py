"""The benchmark's exclusive lock file (`log/busy.lock`)."""
import fcntl
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def held(path):
    """Hold an exclusive flock on `path` for the body of the `with` block.

    The call waits until the lock is free. The lock file is created when it
    is missing. The lock is released when the block ends.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a+") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield fh
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
