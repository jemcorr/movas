"""Shared library of the alt-bench scoring scripts (harness S00).

Every script imports from here. Nothing in this file imports a submodule, so
importing the package stays cheap. The root folder is `BENCH`; the self-test
replaces it with a temporary folder, and each module reads it at call time.
"""
from pathlib import Path

BENCH = Path(__file__).resolve().parents[2]
TESTDATA = BENCH / "scripts" / "testdata" / "S00"


def supersede(path, suffix=None):
    """Move an existing record aside before a new one is written (owner ruling 4 of 2026-11-23).

    Renames `path` to `<name>.<UTC stamp>.superseded` (a counter is added when that name is taken)
    and returns the new path, or None when `path` does not exist. Nothing is deleted or truncated.
    With `suffix`, the new name is `<name>.<suffix>-<n>` (n is the first free number); works on folders too.
    """
    import os
    import time
    p = Path(path)
    if not os.path.lexists(p):
        return None
    if suffix is not None:
        n = 1
        while os.path.lexists(p.with_name(f"{p.name}.{suffix}-{n}")):
            n += 1
        aside = p.with_name(f"{p.name}.{suffix}-{n}")
        os.rename(p, aside)
        return aside
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    aside = p.with_name(f"{p.name}.{stamp}.superseded")
    n = 1
    while os.path.lexists(aside):
        n += 1
        aside = p.with_name(f"{p.name}.{stamp}-{n}.superseded")
    os.rename(p, aside)
    return aside
