#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-ambient-path.XXXXXX.log)"
wav=/tmp/pocketcosm-ambient-signal-path.wav
trap 'rm -f "$log" "$wav"' EXIT

timeout -k 1s 8s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-ambient-signal-path.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
test -s "$wav"
python3 "$project_dir/tests/ambient_signal_path.py" "$wav"
printf 'Ambient source-to-output signal-path test passed\n'
