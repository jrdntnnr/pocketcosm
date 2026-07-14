#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-preset-loop-isolation.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

pd -nogui -noaudio -stderr \
  -path "$project_dir" \
  -open "$project_dir/tests/preset-loop-isolation.pd" \
  >"$log" 2>&1

grep -q '^preset-loop-ms: 7350' "$log"
grep -q '^preset-loop-play: 1' "$log"
grep -q '^preset-loop-valid: 1' "$log"
grep -q '^preset-loop-route: 1' "$log"
grep -q '^preset-loop-reverse: 1' "$log"
grep -q '^preset-loop-halfspeed: 1' "$log"
grep -q '^preset-loop-quantize: 2' "$log"
grep -q '^preset-loop-bars: 4' "$log"
grep -q '^preset-source-monitor: 0' "$log"
grep -q '^preset-loop-monitor: 0' "$log"

printf 'Preset/live-loop isolation test passed\n'
