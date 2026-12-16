#!/usr/bin/env python3
"""zsh guard (PreToolUse, Bash): fix shell words that zsh would choke on, before they run.

What it fixes, by rewriting the command through PreToolUse updatedInput (no permissionDecision is
set, so the normal permission flow still decides and nothing is auto-approved):
1. Bare words of two or more "=" signs, such as `echo =====`. zsh's EQUALS option treats a word that
   starts with "=" as a command lookup and fails with "not found". Each such word is single-quoted.
   Set GUARD_MODE=deny to deny with an explanation instead of rewriting.
2. `timeout N cmd` when no `timeout` program is on PATH (stock macOS has none). It becomes
   `perl -e 'alarm shift; exec @ARGV' N cmd` (s, m, h suffixes converted, rounded up; a timed-out
   command exits 142). `timeout` with options is left alone.
3. Unquoted option values and URLs that contain * ? [ (for example `--include=*.md` or a URL with
   `?a=b`), which zsh would try to expand as file patterns and fail with "no matches found". They
   are single-quoted. Real path globs such as `ls *.pdf` are left alone.

How to turn it on: register it as a PreToolUse hook on the Bash tool (see settings.hooks.json).
Start a command with ZSH_EQUALS_GUARD=off to skip the check for that command.

Limits: it scans text, not shell semantics. Only unquoted words outside heredoc bodies are
touched, and only the patterns above.
"""
import json
import re
import sys

HEREDOC_OPEN = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
WORD_BREAK = set(" \t;|&()<>\n")


def bare_equals_words(line):
    """Return the bare ==+ words in one shell line, ignoring quoted text."""
    return [w for w, _, _ in bare_equals_spans(line)]


def bare_equals_spans(line):
    """(word, start, end) for each bare ==+ word in one shell line, ignoring quoted text."""
    found = []
    start = 0
    i, n = 0, len(line)
    quote = None
    word = ""
    at_start = True
    while i < n:
        c = line[i]
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"':
                i += 1
            i += 1
            at_start = False
            continue
        if c in ("'", '"'):
            quote = c
            word = word + "q"  # a quoted word is never bare
            at_start = False
            i += 1
            continue
        if c == "\\":
            word += "x"
            i += 2
            at_start = False
            continue
        if c in WORD_BREAK:
            if word and re.fullmatch(r"={2,}", word):
                found.append((word, start, i))
            word = ""
            at_start = True
            i += 1
            continue
        if not word:
            start = i
        word += c
        at_start = False
        i += 1
    if word and re.fullmatch(r"={2,}", word):
        found.append((word, start, n))
    return found


def scan(command):
    """Scan a whole command, skipping heredoc bodies. Returns the offending words."""
    hits = []
    delimiter = None
    for line in command.split("\n"):
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            continue
        hits += bare_equals_words(line)
        m = HEREDOC_OPEN.search(line)
        if m:
            delimiter = m.group(2)
    return hits


def rewrite(command):
    """The command with every bare ==+ word (outside quotes and heredoc bodies) single-quoted."""
    out, delimiter = [], None
    for line in command.split("\n"):
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            out.append(line)
            continue
        for word, s, e in reversed(bare_equals_spans(line)):
            line = line[:s] + "'" + word + "'" + line[e:]
        out.append(line)
        m = HEREDOC_OPEN.search(line)
        if m:
            delimiter = m.group(2)
    return "\n".join(out)


PERL_TIMEOUT = "perl -e 'alarm shift; exec @ARGV' "
TIMEOUT_AT_CMD = re.compile(r"(^|[;&|(]\s*|\b(?:then|do|else)\s+)(\s*)timeout\s+(\d+(?:\.\d+)?)([smh]?)\s+(?=[^\s-])")


def outside_quotes(line, pos):
    """True when position pos of one shell line is not inside single or double quotes."""
    quote, i = None, 0
    while i < pos:
        c = line[i]
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"':
                i += 1
        elif c in ("'", '"'):
            quote = c
        elif c == "\\":
            i += 1
        i += 1
    return quote is None


def rewrite_timeout(command):
    """Replace `timeout N cmd` at command position with a perl alarm wrapper (skips quotes and heredoc bodies)."""
    import math
    out, delimiter = [], None
    for line in command.split("\n"):
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            out.append(line)
            continue
        for m in reversed(list(TIMEOUT_AT_CMD.finditer(line))):
            start = m.start(2)
            if not outside_quotes(line, start):
                continue
            secs = float(m.group(3)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(4)]
            line = line[:start] + m.group(2) + PERL_TIMEOUT + str(max(1, math.ceil(secs))) + " " + line[m.end():]
        out.append(line)
        m = HEREDOC_OPEN.search(line)
        if m:
            delimiter = m.group(2)
    return "\n".join(out)


GLOB_CHARS = set("*?[")
LITERAL_WORD = re.compile(r"(--[A-Za-z0-9][\w-]*=|https?://)")


def literal_glob_spans(line):
    """(start, end) of unquoted words that zsh would glob but that are never meant as file patterns: an option
    value (`--include=*.md`) or a URL with ? * [ in it. Words with a quote, backslash or $ inside are left alone."""
    spans, i, n = [], 0, len(line)
    while i < n:
        if line[i] in WORD_BREAK:
            i += 1
            continue
        start = i
        quoted = False
        while i < n and line[i] not in WORD_BREAK:
            c = line[i]
            if c in ("'", '"'):
                quoted = True
                q = c
                i += 1
                while i < n and line[i] != q:
                    i += 2 if (line[i] == "\\" and q == '"') else 1
            elif c == "\\":
                quoted = True
                i += 1
            i += 1
        word = line[start:i]
        if (not quoted and "$" not in word and any(ch in GLOB_CHARS for ch in word)
                and (LITERAL_WORD.match(word) or re.search(r"\?[A-Za-z_]\w*=", word))):
            spans.append((start, i))
    return spans


def rewrite_literal_globs(command):
    out, delimiter = [], None
    for line in command.split("\n"):
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            out.append(line)
            continue
        for s, e in reversed(literal_glob_spans(line)):
            line = line[:s] + "'" + line[s:e] + "'" + line[e:]
        out.append(line)
        m = HEREDOC_OPEN.search(line)
        if m:
            delimiter = m.group(2)
    return "\n".join(out)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if data.get("tool_name") != "Bash":
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    if command.lstrip().startswith("ZSH_EQUALS_GUARD=off"):
        return 0
    import os
    import shutil
    hits = scan(command)
    fixed, notes = command, []
    if hits:
        sample = hits[0]
        reason = (
            "zsh treats a bare word that starts with = as a command name (EQUALS option), so `%s` fails with "
            "\"%s not found\". Quote it (echo \"%s\") or use a dash separator (echo '-----'). %d such word(s) in this command."
            % (sample, sample, sample, len(hits))
        )
        fixed = rewrite(command)
        if os.environ.get("GUARD_MODE") == "deny" or scan(fixed):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
            return 0
        notes.append("quoted %d bare = word(s) so zsh runs them as text" % len(hits))
    if "timeout" in fixed and shutil.which("timeout") is None:
        t = rewrite_timeout(fixed)
        if t != fixed:
            fixed = t
            notes.append("swapped missing `timeout` for a perl alarm wrapper (exit 142 means it timed out)")
    if any(ch in fixed for ch in GLOB_CHARS):
        g = rewrite_literal_globs(fixed)
        if g != fixed:
            fixed = g
            notes.append("quoted option values and URLs with * ? [ so zsh does not glob them")
    if fixed == command:
        return 0
    # Rewrite in place; no permissionDecision, so permission rules and prompts apply to the fixed command as usual.
    new_input = dict(data.get("tool_input") or {})
    new_input["command"] = fixed
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecisionReason": "zsh-equals-guard " + "; ".join(notes),
                                             "updatedInput": new_input}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
