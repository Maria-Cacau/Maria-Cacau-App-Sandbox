#!/usr/bin/env bash
# Final verdict. Usage: result.sh <release true|false> <needs result>...
# Not a release PR: green. Release PR: every job must have succeeded (skipped counts as not green).
set -euo pipefail
release=$1; shift
if [ "$release" != true ]; then echo "not a release PR: nothing to regress"; exit 0; fi
bad=0
for r in "$@"; do echo "need result: $r"; [ "$r" = success ] || bad=1; done
[ "$bad" = 0 ] || { echo "Regression is not green"; exit 1; }
