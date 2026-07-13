#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-cloud-events.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

pd -nogui -noaudio -stderr \
  -path "$project_dir" \
  -open "$project_dir/tests/cloud-events.pd" \
  >"$log" 2>&1

test "$(grep -c '^cloud-granule: bang' "$log")" -ge 9
grep -q '^cloud-chain: 1' "$log"
grep -q '^cloud-chain: 4' "$log"
grep -q '^cloud-chain: 8' "$log"
grep -q '^cloud-chain: 7' "$log"
grep -q '^cloud-event: pitch ' "$log"
grep -q '^cloud-event: pitch -0.1875' "$log"
grep -q '^cloud-event: position ' "$log"

printf 'Cloud event behavior test passed\n'
