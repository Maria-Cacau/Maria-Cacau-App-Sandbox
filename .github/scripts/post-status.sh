#!/usr/bin/env bash
# Posts a commit status. Usage: post-status.sh <sha> <context> <state> <description>. Needs GH_TOKEN, GH_REPO.
set -euo pipefail
gh api "repos/$GH_REPO/statuses/$1" -f context="$2" -f state="$3" -f description="$4" --silent
