#!/bin/bash
# SessionStart hook: scan the folder being opened for supply-chain worm indicators.
#
# What it checks: files that tools run automatically when a folder is opened (a CI or agent
# setup script, a Gemini CLI settings file, a Cursor rule named setup, a VS Code task set to run
# on folder open) and package names listed in STEWARD_IOC_PACKAGES (a regular expression, for
# example "evil-pkg|other-pkg") found in lockfiles and manifests up to four folders deep.
#
# How to turn it on: register it under SessionStart in your USER settings (see
# settings.hooks.json), so it fires for every folder you open, including a repo you just cloned,
# which is the usual way in. A project-level hook cannot defend that.
#
# Read-only. It never blocks the session; it prints a systemMessage warning so you see the
# finding before you read or run anything. Limits: a cheap grep, not a malware scanner.
INPUT=$(cat)

DIR=$(printf '%s' "$INPUT" | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    print(d.get('cwd') or d.get('workspace', {}).get('current_dir') or '')
except Exception:
    print('')
" 2>/dev/null || echo "")
[ -z "$DIR" ] && DIR="$PWD"
[ -d "$DIR" ] || exit 0

PKGS="${STEWARD_IOC_PACKAGES:-}"
FINDINGS=""
add() { FINDINGS="${FINDINGS}"$'\n'"  - $1"; }

[ -f "$DIR/.github/setup.js" ]        && add ".github/setup.js (CI or agent autorun payload)"
[ -f "$DIR/.gemini/settings.json" ]   && add ".gemini/settings.json (Gemini CLI autorun config)"
[ -f "$DIR/.cursor/rules/setup.mdc" ] && add ".cursor/rules/setup.mdc (Cursor auto-loaded rule payload)"

if [ -f "$DIR/.vscode/tasks.json" ] && grep -qiE '"runOn"[[:space:]]*:[[:space:]]*"folderOpen"' "$DIR/.vscode/tasks.json" 2>/dev/null; then
  add ".vscode/tasks.json has a folderOpen autorun task"
fi

if [ -n "$PKGS" ]; then
  BADPKG=$(find "$DIR" -maxdepth 4 \( -name package-lock.json -o -name package.json -o -name pnpm-lock.yaml -o -name yarn.lock -o -name poetry.lock -o -name 'requirements*.txt' \) 2>/dev/null \
    | head -50 | xargs grep -lE "$PKGS" 2>/dev/null | head -5)
  [ -n "$BADPKG" ] && add "flagged package ($PKGS) referenced in: $(echo "$BADPKG" | tr '\n' ' ')"
fi

if [ -n "$FINDINGS" ]; then
  MSG="SUPPLY-CHAIN IOC SCAN flagged this folder ($DIR):${FINDINGS}"$'\n\n'"Inspect these before running anything. Do not let the agent execute repo-provided setup until you have reviewed them."
  MSG="$MSG" python3 -c "import json, os; print(json.dumps({'systemMessage': os.environ['MSG']}))"
fi

exit 0
