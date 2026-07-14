#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-stability.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-stability-*.wav' EXIT
rm -f /tmp/pocketcosm-stability-*.wav

timeout -k 1s 42s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-stability.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for mode in $(seq 0 5); do
  wav="/tmp/pocketcosm-stability-$mode.wav"
  test -s "$wav"
  python3 "$project_dir/tests/audio_metrics.py" --check \
    --true-peak --max-true-peak -1 --max-tail-growth 18 "$wav"
done

printf 'Long feedback/freeze stability test passed\n'
