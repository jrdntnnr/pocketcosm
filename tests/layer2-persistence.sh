#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
loop_file="$project_dir/loops/slot-999-layer2.wav"
log="$(mktemp -t pocketcosm-layer2-persistence.XXXXXX.log)"
trap 'rm -f "$log" "$loop_file"' EXIT

rm -f "$loop_file"
pd -nogui -noaudio -stderr \
  -path "$project_dir" \
  -open "$project_dir/tests/layer2-persistence.pd" \
  >"$log" 2>&1

test -s "$loop_file"
grep -q '^persist-left: 0.25' "$log"
grep -q '^persist-right: -0.5' "$log"
grep -q '^preserve-empty-left: 0.25' "$log"
grep -q '^preserve-empty-play: 1' "$log"
grep -q '^preserve-empty-valid: 1' "$log"
grep -q '^preserve-missing-left: 0.25' "$log"
grep -q '^preserve-missing-play: 1' "$log"
grep -q '^preserve-missing-valid: 1' "$log"

printf 'Layer B persistence behavior test passed\n'
