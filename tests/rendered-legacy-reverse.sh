#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-legacy-reverse.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-legacy-reverse-*.wav' EXIT
rm -f /tmp/pocketcosm-legacy-reverse-*.wav

timeout -k 1s 28s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-legacy-reverse.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for index in 0 1 2 3 4; do
  file="/tmp/pocketcosm-legacy-reverse-$index.wav"
  test -s "$file"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check --max-tail-growth 12 "$file"
done

python3 - /tmp/pocketcosm-legacy-reverse-*.wav <<'PY'
import array
import itertools
import math
import sys
import wave


def samples(path):
    with wave.open(path, "rb") as stream:
        if stream.getnchannels() != 2 or stream.getsampwidth() != 2:
            raise SystemExit(f"unexpected reverse fixture format: {path}")
        data = array.array("h", stream.readframes(stream.getnframes()))
        if sys.byteorder != "little":
            data.byteswap()
        return data


fixtures = [samples(path) for path in sorted(sys.argv[1:])]
for (left_index, left), (right_index, right) in itertools.combinations(
    enumerate(fixtures[:4]), 2
):
    frames = min(len(left), len(right))
    rms_left = math.sqrt(sum(value * value for value in left[:frames]) / frames)
    rms_right = math.sqrt(sum(value * value for value in right[:frames]) / frames)
    difference = math.sqrt(
        sum((left[index] - right[index]) ** 2 for index in range(frames)) / frames
    )
    if difference / max(rms_left, rms_right, 1) < 0.12:
        raise SystemExit(
            f"legacy reverse constructions {left_index}/{right_index} sound aliased"
        )

for index, fixture in enumerate(fixtures):
    peak_jump = max(abs(fixture[position] - fixture[position - 2])
                    for position in range(2, len(fixture)))
    if peak_jump >= 30000:
        raise SystemExit(f"legacy reverse construction {index} clicked: {peak_jump}")

left = fixtures[4][0::2]
right = fixtures[4][1::2]
left_rms = math.sqrt(sum(value * value for value in left) / len(left))
right_rms = math.sqrt(sum(value * value for value in right) / len(right))
difference = math.sqrt(
    sum((a - b) ** 2 for a, b in zip(left, right)) / min(len(left), len(right))
)
if difference / max(left_rms, right_rms, 1) < 0.08:
    raise SystemExit("maximum stereo offset does not reach the rendered signal path")
PY

printf 'Rendered legacy reverse construction/safety test passed\n'
