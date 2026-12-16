#!/usr/bin/env python3
"""Lint scheduled-task prompts for steps an unattended run can never finish.

A scheduled run starts a session nobody is watching. Any tool call that needs a person's yes is refused there,
so a prompt that tells the run to send, merge or archive itself fails every time, quietly.

Checks, for every prompt file given (a .md file, or a folder of them, searched recursively):
  ask     the prompt names a tool or command your settings put on "ask" (read from
          ~/.claude/settings.json permissions.ask, or --settings). This is an error: exit 3.
  archive the prompt calls archive_session. Archiving asks for a yes too; let the app's
          inactive-session auto-archive do it instead. Warning.
  message the prompt uses SendMessage, which cannot reach another session from a run nobody opened.
          Warning.

Usage: lint_tasks.py PATH [PATH ...] [--settings FILE]
Exit: 0 clean or warnings only, 3 when an ask-listed tool is named.
"""
import argparse
import json
import os
import re
import sys


def ask_patterns(settings_path):
    try:
        with open(settings_path) as f:
            asks = json.load(f).get("permissions", {}).get("ask", [])
    except (OSError, ValueError):
        return []
    pats = []
    for rule in asks:
        m = re.match(r"^Bash\((.+?)(?::\*|\*)?\)$", rule)
        if m:
            pats.append((rule, re.escape(m.group(1).strip())))
        elif re.match(r"^[\w-]+$", rule):
            pats.append((rule, r"\b" + re.escape(rule) + r"\b"))
    return pats


def prompt_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for name in sorted(files):
                    if name.endswith(".md"):
                        yield os.path.join(root, name)
        elif os.path.isfile(p):
            yield p


def lint(paths, settings_path):
    pats = ask_patterns(settings_path)
    errors = warnings = 0
    for f in prompt_files(paths):
        text = open(f, encoding="utf-8", errors="replace").read()
        for rule, pat in pats:
            if re.search(pat, text):
                errors += 1
                print("ERROR   %s: names %s, which always asks; an unattended run is refused" % (f, rule))
        if "archive_session" in text:
            warnings += 1
            print("warning %s: calls archive_session, which asks for a yes; rely on auto-archive" % f)
        if re.search(r"\bSendMessage\b", text):
            warnings += 1
            print("warning %s: uses SendMessage, which cannot reach a session from an unattended run" % f)
    return errors, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--settings", default=os.path.expanduser("~/.claude/settings.json"))
    a = ap.parse_args(argv)
    errors, warnings = lint(a.paths, a.settings)
    print("lint_tasks: %d error(s), %d warning(s)" % (errors, warnings))
    return 3 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
