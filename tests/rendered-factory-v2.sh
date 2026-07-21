#!/bin/bash
set -euo pipefail

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
temporary="$(mktemp -d -t pocketcosm-factory-v2.XXXXXX)"
trap 'rm -rf "$temporary"' EXIT
before_user="$(sha256sum "$project_dir/presets.txt")"
before_reference="$(sha256sum "$project_dir/tests/factory-presets.txt")"
files=()

for slot in $(seq 0 15); do
  patch="$temporary/factory-$slot.pd"
  wav="$temporary/factory-$slot.wav"
  log="$temporary/factory-$slot.log"
  python3 "$project_dir/tests/factory-v2-render-fixture.py" "$slot" "$wav" "$patch"
  timeout -k 1s 8s pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" -open "$patch" >"$log" 2>&1
  if grep -Ei "couldn't create|error:" "$log"; then
    cat "$log" >&2
    exit 1
  fi
  test -s "$wav"
  python3 "$project_dir/tests/audio_metrics.py" --check \
    --true-peak --max-true-peak -0.1 "$wav" >/dev/null
  files+=("$wav")
done

test "$before_user" = "$(sha256sum "$project_dir/presets.txt")"
test "$before_reference" = "$(sha256sum "$project_dir/tests/factory-presets.txt")"
python3 "$project_dir/tests/preset_loudness.py" --max-spread 12 "${files[@]}"
printf 'Rendered Factory V2 safety, loudness, and immutability test passed\n'
