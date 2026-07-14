#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-presets.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-preset-*.wav' EXIT
rm -f /tmp/pocketcosm-preset-*.wav

timeout -k 1s 24s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-presets.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

files=()
for preset in $(seq 0 15); do
  file="/tmp/pocketcosm-preset-$preset.wav"
  test -s "$file"
  files+=("$file")
done
python3 "$project_dir/tests/preset_loudness.py" --max-spread 6 "${files[@]}"

printf 'Rendered preset loudness test passed\n'
