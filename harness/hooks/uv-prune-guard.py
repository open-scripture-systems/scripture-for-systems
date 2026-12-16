#!/usr/bin/env python3
"""uv prune guard (PreToolUse, Bash): deny `uv cache prune` and `uv cache clean`.

Why: MCP servers started with uvx run from inside the uv cache. Pruning or cleaning that cache
deletes the folder under every open Claude Code session, and each one then fails with import or
"Internal server error" messages until its server is restarted. To free disk, remove node_modules
or other build folders instead.

How to turn it on: register it as a PreToolUse hook on the Bash tool (see settings.hooks.json).
A deny is printed as hookSpecificOutput JSON with permissionDecision "deny".

Override: start the command with UV_PRUNE_GUARD=off (only when no Claude Code session is open).

Limits: it matches the command text, so a prune hidden inside a script is not seen.
"""
import json
import re
import sys

RX = re.compile(r"(?m)(^|[;&|(])[ \t]*(sudo[ \t]+)?uv[ \t]+cache[ \t]+(prune|clean)\b")


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if cmd.lstrip().startswith("UV_PRUNE_GUARD=off"):
        return 0
    if RX.search(cmd):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "uv cache prune/clean breaks the uvx MCP servers of every open "
            "Claude Code session. Free disk by removing node_modules or build folders instead."}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
