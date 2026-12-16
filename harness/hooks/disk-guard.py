#!/usr/bin/env python3
"""Disk guard (PreToolUse, Bash): keep shell commands from filling the disk.

What it guards, in two rules:
1. Do not move, copy, rename or delete files inside cloud-synced folders from the shell. A sync
   provider can turn a plain move into a full copy, which can fill the disk. Reading and listing
   those folders is fine. The folders come from STEWARD_SYNCED_DIRS (a colon-separated list);
   the default is ~/Desktop and ~/Documents.
2. When free space on the data volume is under a floor (15 GB by default, set with
   DISK_GUARD_FLOOR_GB), block commands that add disk or memory load: builds, test runs,
   installs, worktrees, containers, copies, archives. Read-only commands still run.

How to turn it on: register it as a PreToolUse hook on the Bash tool (see settings.hooks.json).
A deny is exit code 2 with the reason on stderr, which is how Claude Code feeds it back to the model.

Override for one command: start the command with DISK_GUARD=off (a real leading assignment, not
a mention inside quoted text).

Limits: it matches command text, so it cannot see what a script does internally. Heredoc bodies
that are plain data are ignored; bodies fed to an interpreter are treated as code.
"""
import json
import os
import re
import shutil
import sys

SHELL_VERBS = r"(mv|cp|rsync|ditto|rm|trash|unlink|srm)"
CODE_VERBS = (r"(os\.rename|os\.replace|os\.remove|os\.unlink|os\.rmdir|shutil\.(move|copy\w*|rmtree)|"
              r"send2trash|\.rename|\.replace|\.unlink|\.rmdir)\(")
LOADERS = re.compile(
    r"(^|[\s;&|(])(vitest|jest|pytest|playwright|next build|"
    r"npm (ci|install|run (build|test))|npx (next|vitest|playwright)|yarn (install|build|test)|pnpm (install|build|test)|"
    r"uv (sync|pip install)|pip install|brew install|git clone|git worktree add|"
    r"docker (run|build|compose)|cp|rsync|ditto|tar|zip|unzip|dd)(\s|$)"
)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
SPLIT = re.compile(r"&&|\|\||;|\||\n")
INTERPRETER = re.compile(r"(^|[\s;&|(])(python3?|uv run|bash|sh|zsh|node|ruby|perl|osascript|swift)(\s|$)")


def floor_gb():
    try:
        return float(os.environ.get("DISK_GUARD_FLOOR_GB", "15"))
    except ValueError:
        return 15.0


def synced_dirs():
    """Absolute paths of the synced folders to protect."""
    raw = os.environ.get("STEWARD_SYNCED_DIRS")
    if raw:
        items = [p for p in raw.split(":") if p.strip()]
    else:
        items = ["~/Desktop", "~/Documents"]
    return [os.path.expanduser(p.strip()).rstrip("/") for p in items]


def dir_pattern(dirs):
    """Regex matching each folder as ~/x, $HOME/x or its absolute path."""
    home = os.path.expanduser("~").rstrip("/")
    alts = []
    for d in dirs:
        if d == home or not d:
            continue
        if d.startswith(home + "/"):
            rel = re.escape(d[len(home) + 1:])
            alts.append(r"(~|\$HOME|" + re.escape(home) + r")/" + rel)
        else:
            alts.append(re.escape(d))
    if not alts:
        return None
    return "(" + "|".join(alts) + r")(/|\b|$)"


def strip_heredocs(cmd):
    """Drop heredoc bodies that are data. Bodies fed to an interpreter are code and stay in."""
    out, lines, i = [], cmd.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        tags = [m.group(2) for m in HEREDOC.finditer(line)]
        i += 1
        if tags and INTERPRETER.search(line):
            continue
        for tag in tags:
            while i < len(lines) and lines[i].strip() != tag:
                i += 1
            if i < len(lines):
                i += 1
    return "\n".join(out)


def override_present(cmd):
    for seg in SPLIT.split(cmd):
        if re.match(r"^(export\s+)?DISK_GUARD=off\b", seg.strip()):
            return True
    return False


def touches_synced(cmd):
    dirs = synced_dirs()
    pat = dir_pattern(dirs)
    if not pat:
        return False
    shell = re.search(r"(^|[;&|(]\s*|\s)" + SHELL_VERBS + r"\s+[^;&|\n]*" + pat, cmd)
    names = [re.escape(os.path.basename(d)) for d in dirs if os.path.basename(d)]
    code = (re.search(CODE_VERBS, cmd) and names
            and re.search("(" + "|".join(names) + r")['\"/]", cmd))
    return bool(shell or code)


def free_gb():
    for path in ("/System/Volumes/Data", os.path.expanduser("~")):
        try:
            return shutil.disk_usage(path).free / 1e9
        except Exception:
            continue
    return float("inf")


def check(cmd):
    """Return (exit_code, message). 0 allows, 2 denies."""
    if not cmd or override_present(cmd):
        return 0, ""
    cmd = strip_heredocs(cmd)
    if touches_synced(cmd):
        return 2, ("BLOCKED by disk-guard: this moves, copies or deletes files in a cloud-synced folder. "
                   "The sync provider can turn a move into a full copy and fill the disk. Ask the owner, "
                   "or read the files where they are.")
    free = free_gb()
    floor = floor_gb()
    if free < floor and LOADERS.search(cmd):
        return 2, ("BLOCKED by disk-guard: only %.1f GB free (floor %g GB). This command adds disk or "
                   "memory load. Free space first (merged worktrees, regenerable caches), or ask the "
                   "owner. Read-only commands still run." % (free, floor))
    return 0, ""


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (data.get("tool_input") or {}).get("command", "") or ""
    code, msg = check(cmd)
    if msg:
        print(msg, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
