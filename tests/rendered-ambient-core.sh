#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-ambient.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-ambient-core.wav' EXIT
rm -f /tmp/pocketcosm-ambient-core.wav

timeout -k 1s 72s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-ambient-core.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

test -s /tmp/pocketcosm-ambient-core.wav
python3 "$project_dir/tests/audio_metrics.py" --check --true-peak \
  --max-true-peak -1 --max-abs-correlation 0.99 --max-tail-growth 18 \
  /tmp/pocketcosm-ambient-core.wav
python3 "$project_dir/tests/ambient_evolution.py" /tmp/pocketcosm-ambient-core.wav

printf 'Rendered Ambient Core safety/stereo test passed\n'
