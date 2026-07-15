#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"

rm -f /tmp/pocketcosm-ambient-hold.wav
timeout 660 pd -nogui -noadc -alsa -r 48000 -path . \
  -open tests/render-ambient-hold.pd >/tmp/pocketcosm-ambient-hold.log 2>&1
test -s /tmp/pocketcosm-ambient-hold.wav
python3 tests/audio_metrics.py /tmp/pocketcosm-ambient-hold.wav
python3 tests/ambient_hold.py /tmp/pocketcosm-ambient-hold.wav
echo "Ten-minute Ambient Hold safety/stereo test passed"
