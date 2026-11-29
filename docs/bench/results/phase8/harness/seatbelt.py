#!/usr/bin/env python3
"""Tricky round Seatbelt profile: phase 7's (lean/seatbelt_run.py), plus no reads anywhere in the movas repo but
bench/tools (the pinned installs) and the run's own folder. Phase 7 denied only bench/lean-runs, which left the
tricky reference renderer, the scorer and docs/bench (F18, the note cards) readable from Bash.
Usage: tricky/seatbelt.py <run folder>"""
import subprocess, sys
from pathlib import Path
bench = Path(__file__).resolve().parents[1]
repo = bench.parent
run = Path(sys.argv[1]).resolve()
subprocess.run([sys.executable, str(bench / "lean" / "seatbelt_run.py"), str(run)], check=True, stdout=subprocess.DEVNULL)
sb = run / "seatbelt.sb"
lines = sb.read_text().splitlines()
q = lambda p: '"' + str(p).replace("\\", "\\\\").replace('"', '\\"') + '"'
# The JS arms' shared browser (tools/_bin/chrome-nosb) lives in the Remotion template's node_modules: only that folder.
shell = bench / "templates" / "remotion" / "empty" / "node_modules" / ".remotion" / "chrome-headless-shell"
extra = [f"(deny file-read-data (subpath {q(repo)}))",
         f"(allow file-read-data (literal {q(repo)}) (literal {q(bench)}) (subpath {q(bench / 'tools')}) (subpath {q(shell)}) (subpath {q(run)}))"]
i = lines.index("(allow default)") + 1
mode = sb.stat().st_mode
sb.chmod(0o644)
sb.write_text("\n".join(lines[:i] + extra + lines[i:]) + "\n")
sb.chmod(mode)
print(sb)
