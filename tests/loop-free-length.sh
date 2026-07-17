#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-loop-free-length.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

timeout -k 1s 4s pd \
  -nogui -noaudio -stderr \
  -path "$project_dir" \
  -open "$project_dir/tests/loop-free-length.pd" \
  >"$log" 2>&1

grep -q '^free-recording: 1' "$log"

printf 'Loop free-length behavior test passed\n'
