#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-legacy-recall.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

timeout -k 1s 4s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/legacy-recall.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for expected in \
  "legacy-window: 220" "legacy-offset: 260" \
  "legacy-window: 900" "legacy-offset: 1450"; do
  if ! grep -Fq "$expected" "$log"; then
    cat "$log" >&2
    printf 'Missing migrated recall value: %s\n' "$expected" >&2
    exit 1
  fi
done

printf 'Legacy 30-value reverse recall migration test passed\n'
