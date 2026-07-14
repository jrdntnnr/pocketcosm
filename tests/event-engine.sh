#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-event-engine.XXXXXX.log)"
wav=/tmp/pocketcosm-event-engine.wav
trap 'rm -f "$log" "$wav"' EXIT
rm -f "$wav"

timeout -k 1s 4s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir" -open "$project_dir/tests/event-engine.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:|connection failed|argument number out of range" "$log"; then
  cat "$log" >&2
  exit 1
fi
test "$(grep -c '^event-trigger: bang' "$log")" -eq 4
test "$(grep -c '^event-descriptor:' "$log")" -eq 4
test "$(grep -c '^event-direction: 1' "$log")" -eq 2
test "$(grep -c '^event-direction: -1' "$log")" -eq 2
grep -q '^event-repeats: 3' "$log"
test -s "$wav"
python3 "$project_dir/tests/audio_metrics.py" --check --true-peak "$wav"

python3 - "$wav" <<'PY'
import sys
import wave

with wave.open(sys.argv[1], "rb") as stream:
    if stream.getnchannels() != 2 or stream.getsampwidth() != 3:
        raise SystemExit("event engine did not render 24-bit stereo")
    duration = stream.getnframes() / stream.getframerate()
    if not 1.45 <= duration <= 1.6:
        raise SystemExit(f"unexpected event render duration: {duration:.3f}")
    raw = stream.readframes(stream.getnframes())

samples = []
for offset in range(0, len(raw), 3):
    value = int.from_bytes(raw[offset:offset + 3], "little", signed=False)
    if value & 0x800000:
        value -= 1 << 24
    samples.append(value / float(1 << 23))
for channel in (0, 1):
    lane = samples[channel::2]
    max_step = max(abs(b - a) for a, b in zip(lane, lane[1:]))
    if max_step > 0.12:
        raise SystemExit(f"event boundary discontinuity on channel {channel}: {max_step:.4f}")
PY

printf 'Unified stereo event engine test passed\n'
