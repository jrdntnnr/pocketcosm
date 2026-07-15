#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-layer2-quantize.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

timeout -k 1s 2s pd \
  -nogui -noaudio -stderr \
  -path "$project_dir" \
  -open "$project_dir/tests/layer2-quantize.pd" \
  >"$log" 2>&1

grep -q '^quant-armed: 1' "$log"
grep -q '^quant-armed: 0' "$log"
grep -q '^quant-record: 1' "$log"
test "$(grep -c '^quant-record: 1' "$log")" -eq 1
test "$(grep -c '^quant-record: 0' "$log")" -ge 2

armed_line="$(grep -n '^quant-armed: 1' "$log" | head -n1 | cut -d: -f1)"
record_line="$(grep -n '^quant-record: 1' "$log" | head -n1 | cut -d: -f1)"
test "$armed_line" -lt "$record_line"

printf 'Layer B quantize behavior test passed\n'
