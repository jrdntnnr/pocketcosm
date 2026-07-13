#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-audio.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-render-?.wav' EXIT
rm -f /tmp/pocketcosm-render-?.wav

timeout -k 1s 12s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-modes.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for mode in 0 1 2 3 4 5; do
  test -s "/tmp/pocketcosm-render-$mode.wav"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check "/tmp/pocketcosm-render-$mode.wav"
done

printf 'Rendered audio safety test passed\n'
