#!/usr/bin/env python3
"""List phrases that make a draft read as machine-written, so a person can reread those lines.

It guides; it does not block. Each hit is a line to reread, not an error. Most of the patterns come from
Wikipedia's editor guide "Signs of AI writing" (Wikipedia:Signs_of_AI_writing), summarized as short
patterns, plus the dash characters many readers now take as a tell.

Usage: check_ai_tells.py FILE [FILE ...]   (or text on stdin)
Exit: 0 always; prints one line per hit and a count.
"""
import re
import sys

PATTERNS = [
    ("[" + chr(0x2013) + chr(0x2014) + "]", "en or em dash"),
    (r"\bserves as an?\b", "'serves as a' (say 'is')"),
    (r"\bstands as an?\b", "'stands as a' (say 'is')"),
    (r"\ba testament to\b", "'a testament to'"),
    (r"\bboasts\b", "'boasts'"),
    (r"\bshowcas(?:e|es|ed|ing)\b", "'showcase'"),
    (r"\b(?:evolving|ever.changing|dynamic) landscape\b", "'evolving landscape'"),
    (r"\brich (?:tapestry|history of)\b", "'rich tapestry'"),
    (r"\bplays? a (?:vital|key|pivotal|crucial) role\b", "'plays a key role'"),
    (r"\bdelve(?:s|d)? into\b", "'delve into'"),
    (r"\bit'?s worth noting\b", "'it is worth noting'"),
    (r"\bin today'?s (?:fast.paced|digital) world\b", "'in today's world'"),
    (r"\bnot (?:just|only) .{1,40}, but\b", "'not just X, but Y'"),
    (r"^(?:Short answer|Bottom line|TL;DR):", "label opener"),
    (r"\bI hope this (?:email|message) finds you well\b", "stock opener"),
]
RX = [(re.compile(p, re.I | re.M), why) for p, why in PATTERNS]


def scan(name, text):
    hits = 0
    for n, line in enumerate(text.splitlines(), 1):
        for rx, why in RX:
            if rx.search(line):
                hits += 1
                print("%s:%d: %s: %s" % (name, n, why, line.strip()[:120]))
    return hits


def main(argv):
    total = 0
    if not argv:
        total = scan("stdin", sys.stdin.read())
    for f in argv:
        total += scan(f, open(f, encoding="utf-8", errors="replace").read())
    print("check_ai_tells: %d line(s) to reread" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
