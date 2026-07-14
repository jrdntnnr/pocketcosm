#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-output-recording.XXXXXX.log)"
exit_log="$(mktemp -t pocketcosm-output-recording-exit.XXXXXX.log)"
wav=/tmp/pocketcosm-output-recording.wav
exit_wav=/tmp/pocketcosm-output-recording-exit.wav
long_log="$(mktemp -t pocketcosm-output-recording-long.XXXXXX.log)"
long_wav=/tmp/pocketcosm-output-recording-long.wav
final_log="$(mktemp -t pocketcosm-output-recording-final.XXXXXX.log)"
final_wav=/tmp/pocketcosm-output-recording-final.wav
reference_wav=/tmp/pocketcosm-output-recording-reference.wav
trap 'rm -f "$log" "$exit_log" "$long_log" "$final_log" "$wav" "$exit_wav" "$long_wav" "$final_wav" "$reference_wav"' EXIT
rm -f "$wav" "$exit_wav" "$long_wav" "$final_wav" "$reference_wav"

timeout -k 1s 4s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir" -open "$project_dir/tests/output-recording.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi
grep -q '^recording-state: 1' "$log"
grep -q '^recording-state: 0' "$log"
grep -Eq '^recording-seconds: [1-9]' "$log"
test -s "$wav"
python3 "$project_dir/tests/audio_metrics.py" --check "$wav"

timeout -k 1s 4s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir" -open "$project_dir/tests/output-recording-exit.pd" \
  >"$exit_log" 2>&1
if grep -Ei "couldn't create|error:" "$exit_log"; then
  cat "$exit_log" >&2
  exit 1
fi
test -s "$exit_wav"

timeout -k 1s 10s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir" -open "$project_dir/tests/output-recording-long.pd" \
  >"$long_log" 2>&1
if grep -Ei "couldn't create|error:" "$long_log"; then
  cat "$long_log" >&2
  exit 1
fi
grep -Eq '^long-recording-seconds: [7-9]' "$long_log"
test -s "$long_wav"
python3 "$project_dir/tests/audio_metrics.py" --check --true-peak "$long_wav"

timeout -k 1s 6s pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/output-recording-final-bus.pd" \
  >"$final_log" 2>&1
if grep -Ei "couldn't create|error:" "$final_log"; then
  cat "$final_log" >&2
  exit 1
fi
test -s "$final_wav"
test -s "$reference_wav"
python3 "$project_dir/tests/audio_metrics.py" --check --true-peak "$final_wav"

python3 - "$wav" "$exit_wav" "$long_wav" "$final_wav" "$reference_wav" "$project_dir/tests/audio_metrics.py" <<'PY'
import json
import subprocess
import sys
import wave

for path in sys.argv[1:3]:
    with wave.open(path, "rb") as stream:
        if stream.getnchannels() != 2 or stream.getsampwidth() != 3:
            raise SystemExit(f"not a 24-bit stereo WAV: {path}")
        if stream.getframerate() != 48000:
            raise SystemExit(f"unexpected recording rate: {path}")
        duration = stream.getnframes() / stream.getframerate()
        if not 1.0 <= duration <= 1.35:
            raise SystemExit(f"unexpected recording duration {duration:.3f}: {path}")

with wave.open(sys.argv[3], "rb") as stream:
    long_duration = stream.getnframes() / stream.getframerate()
    if stream.getnchannels() != 2 or stream.getsampwidth() != 3:
        raise SystemExit("long recording was not 24-bit stereo")
    if not 7.9 <= long_duration <= 8.1:
        raise SystemExit(f"unexpected long recording duration {long_duration:.3f}")

metrics = json.loads(subprocess.run(
    [sys.executable, sys.argv[6], sys.argv[1]],
    check=True, capture_output=True, text=True,
).stdout)
if abs(metrics["stereo_correlation"]) > 0.2:
    raise SystemExit("recorded stereo channels were not independent")

with wave.open(sys.argv[4], "rb") as recorded, wave.open(sys.argv[5], "rb") as reference:
    if recorded.getparams()[:3] != reference.getparams()[:3]:
        raise SystemExit("final-bus recorder format differs from direct bus capture")
    frame_delta = abs(recorded.getnframes() - reference.getnframes())
    if frame_delta > 64:
        raise SystemExit(f"final-bus capture length differs by {frame_delta} frames")
    frames = min(recorded.getnframes(), reference.getnframes())
    if recorded.readframes(frames) != reference.readframes(frames):
        raise SystemExit("output recorder does not match the exact final stereo bus")
PY

python3 "$project_dir/tests/output-recording-ui.py"
printf 'Output recording integrity/shutdown test passed\n'
