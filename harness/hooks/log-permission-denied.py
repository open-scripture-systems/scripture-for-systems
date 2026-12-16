#!/usr/bin/env python3
"""PermissionDenied hook: append one CSV row per auto-mode denial.

Shows which classifier rules cost hand-backs, so auto-mode rules can be tuned on data instead of
anecdotes. Output: ~/.claude/logs/denials.csv (override the folder with STEWARD_LOG_DIR).
Columns: ts, session_id, cwd, tool_name, reason, input. Never blocks and never prints.

How to turn it on: register it under the PermissionDenied event (see settings.hooks.json).

Limits: the input column is cut to 500 characters. Inputs can contain secrets typed into a
command, so keep the log folder private.
"""
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def log_path():
    base = os.environ.get("STEWARD_LOG_DIR") or str(Path.home() / ".claude" / "logs")
    return Path(base).expanduser() / "denials.csv"


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if not isinstance(data, dict):
        return
    tool_input = data.get("tool_input") or {}
    summary = tool_input.get("command") if isinstance(tool_input, dict) and tool_input.get("command") \
        else json.dumps(tool_input, ensure_ascii=False)
    log = log_path()
    log.parent.mkdir(parents=True, exist_ok=True)
    new = not log.exists()
    with log.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["ts", "session_id", "cwd", "tool_name", "reason", "input"])
        w.writerow([
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            data.get("session_id", ""),
            data.get("cwd", ""),
            data.get("tool_name", ""),
            (data.get("reason") or "")[:500],
            summary[:500],
        ])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
