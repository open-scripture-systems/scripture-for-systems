#!/usr/bin/env python3
"""Tool-call log (PostToolUse and Stop): append one JSON line per tool call.

Output: ~/.claude/logs/harness.jsonl (override the folder with STEWARD_LOG_DIR). Lines have a
"type" of tool_call, session_start or session_end, plus session_id and a UTC timestamp. Input and
output values longer than 2000 characters are replaced by a short preview. Calls that touch paths
that look sensitive (.env, secrets, .pem, .key, id_rsa) are skipped.

How to turn it on:
  PostToolUse (matcher ".*"):  python3 ~/.claude/hooks/steward/log_tool_call.py
  Stop:                        python3 ~/.claude/hooks/steward/log_tool_call.py --finalize

Limits: it never blocks and never prints, and swallows every error. The log is for tuning your
setup (which hooks fire, what fails). Inputs can still hold secrets typed into commands, so keep
the log folder private.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

MAX_VALUE_CHARS = 2000
SENSITIVE_PATH_KEYWORDS = (".env", "secrets", ".pem", ".key", "id_rsa")


def log_file():
    base = os.environ.get("STEWARD_LOG_DIR") or str(Path.home() / ".claude" / "logs")
    return Path(base).expanduser() / "harness.jsonl"


def marker_dir():
    return Path(os.environ.get("STEWARD_LOG_DIR") or tempfile.gettempdir()).expanduser()


def now():
    return datetime.now(timezone.utc).isoformat()


def truncate(obj):
    s = json.dumps(obj)
    return {"_truncated": True, "preview": s[:MAX_VALUE_CHARS]} if len(s) > MAX_VALUE_CHARS else obj


def append(record):
    f = log_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a") as fh:
        fh.write(json.dumps(record) + "\n")


def main():
    finalize = "--finalize" in sys.argv
    try:
        event = json.load(sys.stdin)
    except Exception:
        event = {}
    if not isinstance(event, dict):
        event = {}
    session_id = str(event.get("session_id", "unknown"))
    if finalize:
        append({"type": "session_end", "session_id": session_id, "ts": now()})
        return
    tool_name = event.get("tool_name", "unknown")
    tool_input = event.get("tool_input") or {}
    tool_response = event.get("tool_response") or {}
    if tool_name in {"Read", "Write", "Edit"} and isinstance(tool_input, dict):
        path = str(tool_input.get("file_path", tool_input.get("path", "")))
        if any(kw in path for kw in SENSITIVE_PATH_KEYWORDS):
            return
    safe = "".join(c for c in session_id if c.isalnum() or c in "-_")[:80] or "unknown"
    marker = marker_dir() / ("claude-log-" + safe)
    if not marker.exists():
        append({"type": "session_start", "session_id": session_id, "ts": now()})
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    append({"type": "tool_call", "session_id": session_id, "tool": tool_name,
            "input": truncate(tool_input), "output": truncate(tool_response), "ts": now()})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
