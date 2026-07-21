#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-micro-shared.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-micro-shared-*.wav' EXIT
rm -f /tmp/pocketcosm-micro-shared-*.wav

timeout -k 1s 14s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-micro-shared.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for topology in 0 1 2 3; do
  test -s "/tmp/pocketcosm-micro-shared-$topology.wav"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check "/tmp/pocketcosm-micro-shared-$topology.wav"
done

python3 - /tmp/pocketcosm-micro-shared-*.wav <<'PY'
import array
import itertools
import math
import sys
import wave

def channels(path):
    with wave.open(path, "rb") as stream:
        data = array.array("h", stream.readframes(stream.getnframes()))
        if sys.byteorder != "little":
            data.byteswap()
        return data[0::2], data[1::2]

fixtures = [channels(path) for path in sorted(sys.argv[1:])]
for (left_index, left), (right_index, right) in itertools.combinations(enumerate(fixtures), 2):
    a = array.array("h", (value for pair in zip(*left) for value in pair))
    b = array.array("h", (value for pair in zip(*right) for value in pair))
    frames = min(len(a), len(b))
    rms_a = math.sqrt(sum(value * value for value in a[:frames]) / frames)
    rms_b = math.sqrt(sum(value * value for value in b[:frames]) / frames)
    difference = math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(frames)) / frames)
    if difference / max(rms_a, rms_b, 1) < 0.12:
        raise SystemExit(f"shared Micro Loop topologies {left_index}/{right_index} sound aliased")

def rms(values):
    return math.sqrt(sum(value * value for value in values) / max(1, len(values)))

if rms(fixtures[0][0]) <= rms(fixtures[0][1]) * 1.8:
    raise SystemExit("left pan did not produce left-channel dominance")
if rms(fixtures[1][1]) <= rms(fixtures[1][0]) * 1.8:
    raise SystemExit("right pan did not produce right-channel dominance")
PY

printf 'Rendered shared Micro Loop memory/repeat/stereo test passed\n'
