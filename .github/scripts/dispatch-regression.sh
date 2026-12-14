#!/usr/bin/env bash
# Starts the Regression-B workflow on the release branch. Needs GH_TOKEN, GH_REPO, HEAD_REF, PR_NUMBER.
set -euo pipefail
gh workflow run regression-b.yml --ref "$HEAD_REF" -f pr="$PR_NUMBER"
