#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
work_dir="$(mktemp -d -t pocketcosm-factory-path.XXXXXX)"
trap 'rm -rf "$work_dir"' EXIT

python3 "$project_dir/tests/reference_sources.py" "$work_dir" >/dev/null
wav="$work_dir/path.wav"
log="$work_dir/path.log"

timeout -k 1s 10s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -send "pc-test-file $wav; pc-test-source $work_dir/dark-cathedral.wav; pc-test-reference 1;" \
  -open "$project_dir/tests/render-factory-reference-path.pd" >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
test -s "$wav"
python3 "$project_dir/tests/ambient_signal_path.py" "$wav"
echo "Factory-reference startup signal-path test passed"
