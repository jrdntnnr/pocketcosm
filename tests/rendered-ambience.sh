#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-ambience.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-ambience-{plate,room}.wav' EXIT
rm -f /tmp/pocketcosm-ambience-{plate,room}.wav

timeout -k 1s 11s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-ambience.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

for style in plate room; do
  wav="/tmp/pocketcosm-ambience-$style.wav"
  test -s "$wav"
  python3 "$project_dir/tests/audio_metrics.py" --check --true-peak \
    --max-true-peak=-1 --max-abs-correlation 0.995 "$wav"
done

python3 - /tmp/pocketcosm-ambience-plate.wav /tmp/pocketcosm-ambience-room.wav <<'PY'
import math
import struct
import sys
import wave


def load(path):
    with wave.open(path, "rb") as wav:
        if wav.getnchannels() != 2 or wav.getsampwidth() != 2:
            raise SystemExit(f"unexpected ambience fixture format: {path}")
        data = wav.readframes(wav.getnframes())
        return wav.getframerate(), struct.unpack(f"<{len(data) // 2}h", data)


rate, plate = load(sys.argv[1])
room_rate, room = load(sys.argv[2])
if room_rate != rate:
    raise SystemExit("ambience fixture sample rates differ")
count = min(len(plate), len(room))
difference = math.sqrt(sum((plate[i] - room[i]) ** 2 for i in range(count)) / count)
if difference < 20:
    raise SystemExit("plate and room renders are not meaningfully different")
tail_samples = rate * 2 // 2
tail = plate[-tail_samples:]
tail_rms = math.sqrt(sum(sample * sample for sample in tail) / len(tail))
tail_db = 20 * math.log10(max(tail_rms / 32768, 1e-12))
if tail_db < -82:
    raise SystemExit(f"plate tail decays too early: {tail_db:.1f} dBFS")
print(f"Ambience differentiation test passed (plate tail {tail_db:.1f} dBFS)")
PY

printf 'Rendered ambience safety test passed\n'
