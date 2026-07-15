#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
fixture=/tmp/pocketcosm-project-test
log="$(mktemp -t pocketcosm-project-persistence.XXXXXX.log)"
trap 'rm -f "$log"; rm -rf "$fixture"' EXIT
rm -rf "$fixture"
mkdir -p "$fixture/audio"

pd -nogui -noaudio -stderr -path "$project_dir" \
  -open "$project_dir/tests/project-persistence.pd" >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
test -s "$fixture/audio/layer-a.wav"
test -s "$fixture/audio/layer-b.wav"
grep -q '^project-a-left: 0.25' "$log"
grep -q '^project-a-right: -0.5' "$log"
grep -q '^project-b-left: 0.4' "$log"
grep -q '^project-b-right: -0.2' "$log"
printf 'Active two-layer project audio persistence test passed\n'
