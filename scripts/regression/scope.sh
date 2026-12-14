#!/usr/bin/env bash
# Decides whether the heavy Regression jobs run: only for release PRs (and manual runs).
# Needs EVENT, HEAD_REF, RELEASE_PREFIX and GITHUB_OUTPUT. Writes release=true|false.
set -euo pipefail
if [ "$EVENT" = workflow_dispatch ] || [[ "$HEAD_REF" == "$RELEASE_PREFIX"* ]]; then release=true; else release=false; fi
echo "event=$EVENT head=$HEAD_REF prefix=$RELEASE_PREFIX -> release=$release"
echo "release=$release" >> "$GITHUB_OUTPUT"
