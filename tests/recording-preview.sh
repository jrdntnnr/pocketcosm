#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
input=/tmp/pocketcosm-preview-input.wav
output=/tmp/pocketcosm-preview-output.wav
log="$(mktemp -t pocketcosm-recording-preview.XXXXXX.log)"
trap 'rm -f "$log" "$input" "$output"' EXIT

python3 - "$input" <<'PY'
import math
import struct
import sys
import wave

with wave.open(sys.argv[1], "wb") as wav:
    wav.setnchannels(2)
    wav.setsampwidth(2)
    wav.setframerate(48000)
    frames = []
    for index in range(24000):
        left = round(9000 * math.sin(2 * math.pi * 440 * index / 48000))
        right = round(6000 * math.sin(2 * math.pi * 660 * index / 48000))
        frames.extend((left, right))
    wav.writeframes(struct.pack(f"<{len(frames)}h", *frames))
PY

pd -nogui -noaudio -stderr -r 48000 -path "$project_dir" \
  -open "$project_dir/tests/recording-preview.pd" >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
test -s "$output"
if ! grep -q '^previewing-state: 1' "$log"; then
  cat "$log" >&2
  exit 1
fi
python3 "$project_dir/tests/audio_metrics.py" --check --max-abs-correlation 0.2 "$output"
printf 'Protected stereo recording preview test passed\n'
