#!/usr/bin/env bash
# Fake pipeline step: echoes and, for "validate", fails when the marker file exists.
set -euo pipefail
echo "step: $1 (sha ${GITHUB_SHA:-?})"
if [ "$1" = "validate" ] && [ -f .github/fail-validate ]; then
  echo "validate forced to fail by .github/fail-validate"; exit 1
fi
