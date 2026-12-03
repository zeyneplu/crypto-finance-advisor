#!/usr/bin/env bash
# Stop hook: a Claude Code turn may not end while the test suite is failing.
#
#   exit 0  tests pass (or this is the retry after a block; see below)
#   exit 2  tests fail; the failing output on stderr is handed back to Claude
#   exit 1  the suite could not be run at all (reported, does not block)
#
# Run by hand from anywhere:  .claude/hooks/run-tests.sh < /dev/null
set -u

# Claude Code sends the hook input as JSON on stdin. When stop_hook_active is
# true, Claude is already continuing because this hook blocked once, so let the
# turn end instead of looping forever.
input=""
if [ ! -t 0 ]; then
  input="$(cat)"
fi
if printf '%s' "$input" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except ValueError:
    sys.exit(1)
sys.exit(0 if isinstance(data, dict) and data.get("stop_hook_active") is True else 1)
' 2>/dev/null; then
  exit 0
fi

root="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
cd "$root/backend" || { echo "run-tests: backend/ is missing under $root" >&2; exit 1; }

py="$root/.venv/bin/python"
if [ ! -x "$py" ] || ! "$py" -c 'import pytest, flask' 2>/dev/null; then
  # Fresh checkout: build the virtualenv once (it is git-ignored).
  if ! { python3 -m venv "$root/.venv" \
         && timeout 80 "$py" -m pip install -q -r requirements-dev.txt; } >/dev/null 2>&1; then
    echo "run-tests: could not set up .venv, so the tests were not run" >&2
    exit 1
  fi
fi

output="$(timeout 100 "$py" -m pytest -q -x --no-header -p no:cacheprovider 2>&1)"
status=$?
if [ "$status" -eq 0 ]; then
  exit 0
fi

# A line on stdout keeps Claude Code from mistaking a traceback that mentions
# "No such file" for a missing hook script (which would not block).
echo "run-tests: test suite failed"
{
  if [ "$status" -eq 124 ]; then
    echo "Tests timed out after 100 seconds."
  else
    echo "Tests are failing (pytest exit $status). Fix them before ending the turn:"
  fi
  printf '%s\n' "$output" | tail -n 60
} >&2
exit 2
