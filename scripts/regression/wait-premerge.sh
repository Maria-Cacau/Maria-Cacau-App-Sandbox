#!/usr/bin/env bash
# Waits for the "Pre-merge Result" check run on a SHA. Needs GH_TOKEN, GH_REPO. Usage: wait-premerge.sh <sha>
set -euo pipefail
for _ in $(seq 1 120); do
  c=$(gh api "repos/$GH_REPO/commits/$1/check-runs" --jq '[.check_runs[]|select(.name=="Pre-merge Result")][0].conclusion // "pending"')
  echo "Pre-merge Result: $c"
  case "$c" in success) exit 0;; pending|null) sleep 5;; *) exit 1;; esac
done
exit 1
