#!/usr/bin/env python3
"""Prepare one lean run folder for the bench Seatbelt profile (benchlib/sandbox.py, rubric A38).

Writes <run>/seatbelt.sb and <run>/settings.json. Every Bash command of the claude session then runs as
`sandbox-exec -f <run>/seatbelt.sb /bin/bash -c '<command>'`: writes only under <run>/work, <run>/home,
<run>/tmp (and the Metal shader cache), outbound network to loopback only, no reads of other lean runs,
keychain and pasteboard denied. HOME and TMPDIR of every command point into the run.

Usage: seatbelt_run.py <run folder>
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchlib import sandbox  # noqa: E402

run = Path(sys.argv[1]).resolve()
for d in ("work", "home", "tmp"):
    (run / d).mkdir(parents=True, exist_ok=True)
runs_root = run.parent
# Deny the whole lean-runs tree, not only the sibling folder, when runs sit in a subfolder of it.
while runs_root.name != "lean-runs" and runs_root.parent != runs_root:
    runs_root = runs_root.parent
if runs_root.name != "lean-runs":
    runs_root = run.parent
sbox = {
    "filesystem": {
        "allowWrite": [str(run / "work"), str(run / "home"), str(run / "tmp")],
        "denyRead": [str(runs_root)],
        "allowRead": [str(run)],
    },
    "network": {"allowedDomains": ["localhost", "127.0.0.1"]},
}
sandbox.write_seatbelt(run, sbox)
settings = {
    "hooks": sandbox.session_hooks(run, seatbelt=True),
    "permissions": {"allow": ["Bash"], "deny": ["WebFetch", "WebSearch"]},
}
(run / "settings.json").write_text(json.dumps(settings, indent=1) + "\n", encoding="utf-8")
print(run / "seatbelt.sb")
