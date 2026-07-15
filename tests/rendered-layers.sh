#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
sources=/tmp/pocketcosm-layer-sources.wav
mix=/tmp/pocketcosm-layer-mix.wav
log="$(mktemp -t pocketcosm-rendered-layers.XXXXXX.log)"
trap 'rm -f "$log" "$sources" "$mix"' EXIT
rm -f "$sources" "$mix"

timeout -k 1s 4s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir" -open "$project_dir/tests/render-layers.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
test -s "$sources"
test -s "$mix"

python3 - "$sources" "$mix" <<'PY'
import math
import struct
import sys
import wave


def read(path):
    with wave.open(path, "rb") as wav:
        if wav.getnchannels() != 2 or wav.getframerate() != 48000:
            raise SystemExit(f"invalid layer fixture format: {path}")
        raw = wav.readframes(wav.getnframes())
        width = wav.getsampwidth()
    if width == 3:
        values = []
        for offset in range(0, len(raw), 3):
            value = int.from_bytes(raw[offset:offset + 3], "little")
            if value & 0x800000:
                value -= 1 << 24
            values.append(value / 8388608)
    elif width == 2:
        values = [v / 32768 for v in struct.unpack(f"<{len(raw)//2}h", raw)]
    else:
        raise SystemExit(f"unsupported fixture width: {width}")
    return values[0::2], values[1::2]


def mean_segment(channel, start, end):
    values = channel[round(start * 48000):round(end * 48000)]
    return sum(values) / len(values)


source_l, source_r = read(sys.argv[1])
expected = ((0.16, 0.36, 0.1), (0.56, 0.76, 0.2),
            (0.96, 1.16, 0.3), (1.36, 1.56, 0.4))
for start, end, value in expected:
    left = mean_segment(source_l, start, end)
    right = mean_segment(source_r, start, end)
    if abs(left - value) > 0.01 or abs(right + value) > 0.01:
        raise SystemExit(f"Layer B source selection failed: {left:.3f}, {right:.3f}, expected {value}")

mix_l, mix_r = read(sys.argv[2])
for start, end, value in ((0.16, 0.55, 0.25), (1.02, 1.55, 0.5)):
    left = mean_segment(mix_l, start, end)
    right = mean_segment(mix_r, start, end)
    if abs(left - value) > 0.015 or abs(right + value) > 0.015:
        raise SystemExit(f"Layer crossfade/isolation failed: {left:.3f}, {right:.3f}, expected {value}")

quiet_l = mean_segment(mix_l, 0.68, 0.75)
quiet_r = mean_segment(mix_r, 0.68, 0.75)
if abs(quiet_l) > 0.005 or abs(quiet_r) > 0.005:
    raise SystemExit(f"Layer A PRE route leaked into direct monitor: {quiet_l:.3f}, {quiet_r:.3f}")

if min(len(source_l), len(mix_l)) < 70000:
    raise SystemExit("layer render was truncated")
print("Rendered layer source/crossfade test passed")
PY
