#!/bin/sh
# Build exactly the registered submodule revision from the published fork.
set -eu
cd "$(dirname "$0")/.."
expected=$(git ls-files --stage edge/erpnext | awk '{print $2}')
actual=$(git -C edge/erpnext rev-parse HEAD)
if [ -z "$expected" ] || [ "$actual" != "$expected" ]; then
  echo 'Initialize edge/erpnext at its registered gitlink revision first.' >&2
  exit 1
fi
git -C edge/erpnext diff --exit-code >&2
git -C edge/erpnext diff --cached --exit-code >&2
context=$(mktemp -d "${TMPDIR:-/tmp}/invoice-erpnext-build.XXXXXX")
git -C edge/erpnext archive "$actual" | tar -xf - -C "$context"
printf '%s\n' "$context"
