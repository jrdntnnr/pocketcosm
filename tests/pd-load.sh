#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-pd-load.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

test -f "$project_dir/build/mi4pd/release/lib/clds~.pd_linux" || {
  printf 'Clouds external is missing; run ./build-dsp.sh first\n' >&2
  exit 1
}

status=0
timeout -k 1s 4s pd \
  -nogui -noaudio -stderr \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/pocketcosm-engine.pd" \
  >"$log" 2>&1 || status=$?

if [ "$status" -ne 0 ] && [ "$status" -ne 124 ]; then
  cat "$log" >&2
  exit "$status"
fi

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

grep -q 'clds~ version:' "$log"
printf 'Pd engine load test passed\n'
