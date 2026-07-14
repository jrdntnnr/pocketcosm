#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-granule-variations.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-granule-variation-*.wav' EXIT
rm -f /tmp/pocketcosm-granule-variation-*.wav

timeout -k 1s 20s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-granule-variations.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for variation in $(seq 0 11); do
  test -s "/tmp/pocketcosm-granule-variation-$variation.wav"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check "/tmp/pocketcosm-granule-variation-$variation.wav"
done

unique="$(sha256sum /tmp/pocketcosm-granule-variation-*.wav | awk '{print $1}' | sort -u | wc -l)"
test "$unique" -eq 12

printf 'Rendered Granules variation safety/distinction test passed\n'
