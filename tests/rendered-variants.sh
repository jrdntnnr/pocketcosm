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

python3 - /tmp/pocketcosm-variant-*.wav <<'PY'
import array
import math
import sys
import wave

paths = sorted(
    sys.argv[1:],
    key=lambda path: int(path.rsplit("-", 1)[1].split(".", 1)[0]),
)

def samples(path):
    with wave.open(path, "rb") as stream:
        if stream.getsampwidth() != 2:
            raise SystemExit(f"unexpected engine fixture format: {path}")
        data = array.array("h", stream.readframes(stream.getnframes()))
        if sys.byteorder != "little":
            data.byteswap()
        return data

fixtures = [samples(path) for path in paths]
comparisons = {
    "BLOCKS/CHOP": (3, 5),
    "INTERRUPT/CHOP": (4, 5),
    "ARP UP/DOWN": (6, 7),
    "ARP UP/RANDOM": (6, 8),
    "ARP DOWN/RANDOM": (7, 8),
    "PATTERN/PING": (12, 13),
    "PING/WARP": (13, 14),
}
for label, (left, right) in comparisons.items():
    a, b = fixtures[left], fixtures[right]
    frames = min(len(a), len(b))
    rms_a = math.sqrt(sum(value * value for value in a[:frames]) / frames)
    rms_b = math.sqrt(sum(value * value for value in b[:frames]) / frames)
    diff = math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(frames)) / frames)
    ratio = diff / max(rms_a, rms_b, 1)
    if ratio < 0.08:
        raise SystemExit(f"legacy DSP behavior aliases {label}: difference {ratio:.4f}")
PY

printf 'Rendered engine/legacy distinction test passed\n'
