#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-layer2-undo.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

pd -nogui -noaudio -stderr -path "$project_dir" \
  -open "$project_dir/tests/layer2-undo.pd" >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
grep -q '^layer2-bank: 1' "$log"
grep -q '^layer2-undo-valid: 0' "$log"
printf 'Layer B bank undo test passed\n'
