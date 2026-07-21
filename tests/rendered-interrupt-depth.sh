#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-interrupt.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-interrupt-depth-*.wav' EXIT
rm -f /tmp/pocketcosm-interrupt-depth-*.wav

timeout -k 1s 16s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-interrupt-depth.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for topology in 0 1 2 3; do
  test -s "/tmp/pocketcosm-interrupt-depth-$topology.wav"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check "/tmp/pocketcosm-interrupt-depth-$topology.wav"
done

python3 - /tmp/pocketcosm-interrupt-depth-*.wav <<'PY'
import array
import itertools
import math
import sys
import wave

def samples(path):
    with wave.open(path, "rb") as stream:
        data = array.array("h", stream.readframes(stream.getnframes()))
        if sys.byteorder != "little":
            data.byteswap()
        return data

fixtures = [samples(path) for path in sorted(sys.argv[1:])]
for (left_index, left), (right_index, right) in itertools.combinations(enumerate(fixtures), 2):
    frames = min(len(left), len(right))
    rms_left = math.sqrt(sum(value * value for value in left[:frames]) / frames)
    rms_right = math.sqrt(sum(value * value for value in right[:frames]) / frames)
    difference = math.sqrt(sum((left[i] - right[i]) ** 2 for i in range(frames)) / frames)
    if difference / max(rms_left, rms_right, 1) < 0.1:
        raise SystemExit(f"INTERRUPT topologies {left_index}/{right_index} sound aliased")
for index, fixture in enumerate(fixtures):
    peak_jump = max(abs(fixture[i] - fixture[i - 2]) for i in range(2, len(fixture)))
    if peak_jump >= 30000:
        raise SystemExit(f"INTERRUPT topology {index} clicked at full scale: {peak_jump}")
PY

printf 'Rendered authored INTERRUPT topology/safety test passed\n'
