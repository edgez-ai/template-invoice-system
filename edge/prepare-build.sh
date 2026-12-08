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
node --input-type=module - "$actual" <<'JS'
import { readFileSync } from 'node:fs';
const revision = process.argv[2];
const image = JSON.parse(readFileSync('edge/image.json', 'utf8'));
const { workload } = JSON.parse(readFileSync('infra/edge.json', 'utf8'));
if (image.revision !== revision || workload.sourceRevision !== revision ||
    workload.sourcePath !== 'edge/erpnext' || workload.image !== image.image ||
    !image.image.includes(`:sha-${revision}@sha256:`)) {
  throw new Error('Build/pin the selected ERPNext submodule image and update its metadata first.');
}
JS
context=$(mktemp -d "${TMPDIR:-/tmp}/invoice-erpnext-build.XXXXXX")
git -C edge/erpnext archive "$actual" | tar -xf - -C "$context"
# Generated browser assets are built from the same fixed fork commit; never
# silently use a developer's ignored local bundle or a floating web UI source.
(
  cd "$context/edgez/finance-widget"
  npm ci --ignore-scripts >&2
  npm run build >&2
)
printf '%s\n' "$context"
