"""Shared library of the alt-bench scoring scripts (harness S00).

Every script imports from here. Nothing in this file imports a submodule, so
importing the package stays cheap. The root folder is `BENCH`; the self-test
replaces it with a temporary folder, and each module reads it at call time.
"""
from pathlib import Path

BENCH = Path(__file__).resolve().parents[2]
TESTDATA = BENCH / "scripts" / "testdata" / "S00"
