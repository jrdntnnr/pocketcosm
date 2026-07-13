#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-variants.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-variant-*.wav' EXIT
rm -f /tmp/pocketcosm-variant-*.wav

timeout -k 1s 22s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-variants.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for variant in $(seq 0 17); do
  test -s "/tmp/pocketcosm-variant-$variant.wav"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check "/tmp/pocketcosm-variant-$variant.wav"
done

printf 'Rendered variant safety test passed\n'
