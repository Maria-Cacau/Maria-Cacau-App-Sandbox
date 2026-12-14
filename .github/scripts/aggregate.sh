#!/usr/bin/env bash
# Fails unless every given "needs" result is success. Usage: aggregate.sh <result>...
set -euo pipefail
for r in "$@"; do echo "need result: $r"; [ "$r" = success ] || { echo "not green"; exit 1; }; done
