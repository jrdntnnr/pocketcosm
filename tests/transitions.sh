#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-transitions.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

pd -nogui -noaudio -stderr -path "$project_dir" \
  -open "$project_dir/tests/transitions.pd" >"$log" 2>&1

grep -q '^transition-initial: 1' "$log"
grep -q '^transition-dip: 0' "$log"
grep -q '^transition-recovered: 1' "$log"
grep -q '^motion-initial: 1' "$log"
awk '/^motion-dip:/ { if ($2 >= 0.5) exit 1; found=1 } END { exit !found }' "$log"
grep -q '^motion-recovered: 1' "$log"

printf 'Transition envelope test passed\n'
