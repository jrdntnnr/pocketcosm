#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"

runtime_dir=${XDG_RUNTIME_DIR:-/tmp}
exec 9>"$runtime_dir/pocketcosm-engine.lock"
if ! flock -n 9; then
  echo "Pocketcosm audio lock is already held" >&2
  exit 2
fi

if pgrep -x pd >/dev/null; then
  echo "Refusing to run a second Pd engine; stop pocketcosm.service first" >&2
  exit 2
fi

rm -f /tmp/pocketcosm-hold-early.wav /tmp/pocketcosm-hold-middle.wav \
  /tmp/pocketcosm-hold-late.wav
timeout 660 pd -nogui -noaudio -r 48000 -path . \
  -open tests/render-ambient-hold.pd >/tmp/pocketcosm-ambient-hold.log 2>&1
for window in early middle late; do
  test -s "/tmp/pocketcosm-hold-$window.wav"
  python3 tests/audio_metrics.py "/tmp/pocketcosm-hold-$window.wav"
done
python3 tests/ambient_hold.py /tmp/pocketcosm-hold-early.wav \
  /tmp/pocketcosm-hold-middle.wav /tmp/pocketcosm-hold-late.wav
echo "Ten-minute Ambient Hold safety/stereo test passed"
