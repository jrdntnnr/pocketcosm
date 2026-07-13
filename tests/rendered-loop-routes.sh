#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-loop-routes.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-loop-pre.wav /tmp/pocketcosm-loop-post.wav' EXIT
rm -f /tmp/pocketcosm-loop-pre.wav /tmp/pocketcosm-loop-post.wav

timeout -k 1s 6s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-loop-routes.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for route in pre post; do
  wav="/tmp/pocketcosm-loop-$route.wav"
  test -s "$wav"
  python3 "$project_dir/tests/audio_metrics.py" --check \
    --max-abs-correlation 0.98 "$wav"
done

printf 'Rendered looper route safety test passed\n'
