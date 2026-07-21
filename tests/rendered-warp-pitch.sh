#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-warp-pitch.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-warp-pitch-*.wav' EXIT
rm -f /tmp/pocketcosm-warp-pitch-*.wav

timeout -k 1s 8s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-warp-pitch.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for pitch in 0 1; do
  test -s "/tmp/pocketcosm-warp-pitch-$pitch.wav"
  python3 "$project_dir/tests/audio_metrics.py" \
    --check "/tmp/pocketcosm-warp-pitch-$pitch.wav"
done

python3 - /tmp/pocketcosm-warp-pitch-0.wav /tmp/pocketcosm-warp-pitch-1.wav <<'PY'
import struct
import sys
import wave

def frequency(path):
    with wave.open(path, "rb") as stream:
        rate = stream.getframerate()
        channels = stream.getnchannels()
        values = struct.unpack(
            f"<{stream.getnframes() * channels}h",
            stream.readframes(stream.getnframes()),
        )[::channels]
    values = values[round(rate * 0.4):round(rate * 1.5)]
    crossings = sum(a <= 0 < b for a, b in zip(values, values[1:]))
    return crossings / (len(values) / rate)

unison, octave = map(frequency, sys.argv[1:])
if not 210 <= unison <= 230:
    raise SystemExit(f"WARP unison frequency is incorrect: {unison:.2f} Hz")
if not 420 <= octave <= 460:
    raise SystemExit(f"WARP +12 interval is incorrect: {octave:.2f} Hz")
if octave / unison < 1.9:
    raise SystemExit(f"WARP pitch depth did not reach an octave: {unison:.2f}/{octave:.2f}")
PY

printf 'Rendered WARP pitch interval/depth test passed\n'
