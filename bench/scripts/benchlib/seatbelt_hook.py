"""PreToolUse hook of a run's Bash tool (rubric A38): run each command inside the run's Seatbelt profile.

Two events, both in the run's settings (benchlib/sandbox.py `seatbelt_hook`):

- PreToolUse: `/usr/bin/python3 -I <this file> <run>/seatbelt.sb || exit 2`. It prints `updatedInput`
  whose `command` is `sandbox-exec -f <profile> /bin/bash -c '<command>'`; every other field stays.
  Any error refuses the command (exit 2), so a broken hook never lets a command run outside the profile.
- PermissionRequest: `... <this file> --approve <run>/seatbelt.sb`. The CLI does not take the PreToolUse
  `allow` for a `bash -c` command it cannot analyse, and asks; with no one to answer in `-p` mode, this
  hook answers. It allows a Bash command only when it is exactly the wrapped form for this profile
  (six shell words), and denies anything else. Any error denies.

Standard library only, Python 3.9 (the system `/usr/bin/python3`).
"""
import json
import os
import shlex
import sys


def wrap(command, profile):
    """The wrapped form: every word single-quoted by shlex, so the outer shell expands nothing."""
    return "sandbox-exec -f " + shlex.quote(profile) + " /bin/bash -c " + shlex.quote(command)


def rewrite(data, profile):
    """Return the hook output for one PreToolUse event. Raises ValueError on anything unexpected."""
    if data.get("tool_name") != "Bash":
        raise ValueError(f"the hook is for Bash, got {data.get('tool_name')!r}")
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        raise ValueError("no tool_input")
    command = tool_input.get("command")
    if not isinstance(command, str) or not command.strip():
        raise ValueError("no command")
    if not os.path.isfile(profile):
        raise ValueError(f"the profile {profile} is missing")
    updated = dict(tool_input)
    updated["command"] = wrap(command, profile)
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                   "permissionDecisionReason": "bench Seatbelt profile (rubric A38)",
                                   "updatedInput": updated}}


def wrapped(command, profile):
    """True when `command` is exactly what `wrap` makes of some inner command for this profile."""
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    return (len(words) == 6 and words[:5] == ["sandbox-exec", "-f", profile, "/bin/bash", "-c"]
            and command == wrap(words[5], profile))


def approve(data, profile):
    """Return the PermissionRequest decision: allow only the wrapped form of a Bash command."""
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    command = tool_input.get("command")
    ok = (data.get("tool_name") == "Bash" and isinstance(command, str) and os.path.isfile(profile)
          and wrapped(command, profile))
    decision = {"behavior": "allow"} if ok else {
        "behavior": "deny", "message": "only commands inside the bench Seatbelt profile run here (rubric A38)"}
    return {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": decision}}


def main(argv):
    if len(argv) == 3 and argv[1] == "--approve":
        try:
            out = approve(json.load(sys.stdin), argv[2])
        except Exception as exc:  # noqa: BLE001 - any failure denies
            out = {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {
                "behavior": "deny", "message": f"bench Seatbelt approval failed: {exc}"}}}
        print(json.dumps(out))
        return 0
    if len(argv) != 2:
        raise ValueError("usage: seatbelt_hook.py <profile> | --approve <profile>")
    print(json.dumps(rewrite(json.load(sys.stdin), argv[1])))
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv)
    except Exception as exc:  # noqa: BLE001 - any failure refuses the command
        print(f"bench Seatbelt hook failed, so the command was not run: {exc}", file=sys.stderr)
        code = 2
    sys.exit(code)
