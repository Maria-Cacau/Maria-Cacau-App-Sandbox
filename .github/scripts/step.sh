#!/usr/bin/env bash
# Stand-in for a pipeline step. Usage: step.sh <name>
set -euo pipefail
echo "step: $1 (sha ${GITHUB_SHA:-?})"
