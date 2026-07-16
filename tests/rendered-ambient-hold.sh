#!/bin/bash
set -euo pipefail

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

stamp=$(date +%Y%m%d-%H%M%S)
commit=$(git rev-parse --short HEAD)
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/hold/$commit-$stamp}
mkdir -p "$result_dir"
report="$result_dir/report.txt"
printf 'commit=%s\nsample_rate=48000\nduration_seconds=601\n' "$commit" >"$report"

available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
if [ "${available:-0}" -lt 250000 ]; then
  echo "Refusing Hold render: less than 250 MB RAM is available" | tee -a "$report" >&2
  exit 1
fi
if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
  temperature=$(awk '{printf "%.1f", $1 / 1000}' /sys/class/thermal/thermal_zone0/temp)
  if awk -v value="$temperature" 'BEGIN {exit !(value >= 75)}'; then
    echo "Refusing Hold render: CPU temperature is ${temperature} C" | tee -a "$report" >&2
    exit 1
  fi
fi

rm -f /tmp/pocketcosm-hold-early.wav /tmp/pocketcosm-hold-middle.wav \
  /tmp/pocketcosm-hold-late.wav
runner_pid=
cleanup() {
  trap - EXIT INT TERM
  if [ -n "$runner_pid" ] && kill -0 "$runner_pid" 2>/dev/null; then
    kill "$runner_pid" 2>/dev/null || true
  fi
  [ -n "$runner_pid" ] && wait "$runner_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

nice -n 10 timeout 660 pd -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path "$project_dir" \
  -open "$project_dir/tests/render-ambient-hold.pd" >"$result_dir/pd.log" 2>&1 &
runner_pid=$!
start=$(date +%s)
early_saved=0
middle_saved=0
while kill -0 "$runner_pid" 2>/dev/null; do
  elapsed=$(($(date +%s) - start))
  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  temperature=unavailable
  if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
    temperature=$(awk '{printf "%.1f", $1 / 1000}' /sys/class/thermal/thermal_zone0/temp)
    if awk -v value="$temperature" 'BEGIN {exit !(value >= 80)}'; then
      echo "Stopping Hold render: CPU reached ${temperature} C" | tee -a "$report" >&2
      exit 1
    fi
  fi
  if [ "$available" -lt 120000 ]; then
    echo "Stopping Hold render: less than 120 MB RAM remains" | tee -a "$report" >&2
    exit 1
  fi
  printf 'elapsed=%s memory_kb=%s temperature_c=%s\n' \
    "$elapsed" "$available" "$temperature" >>"$report"
  if [ "$elapsed" -ge 25 ] && [ "$early_saved" -eq 0 ] && \
      [ -s /tmp/pocketcosm-hold-early.wav ]; then
    cp /tmp/pocketcosm-hold-early.wav "$result_dir/early.wav"
    sync -d "$result_dir/early.wav" 2>/dev/null || true
    early_saved=1
  fi
  if [ "$elapsed" -ge 315 ] && [ "$middle_saved" -eq 0 ] && \
      [ -s /tmp/pocketcosm-hold-middle.wav ]; then
    cp /tmp/pocketcosm-hold-middle.wav "$result_dir/middle.wav"
    sync -d "$result_dir/middle.wav" 2>/dev/null || true
    middle_saved=1
  fi
  sleep 5
done

set +e
wait "$runner_pid"
status=$?
set -e
runner_pid=
if [ "$status" -ne 0 ]; then
  echo "Hold render exited with status $status; partial evidence is in $result_dir" >&2
  exit "$status"
fi
if grep -F "couldn't create" "$result_dir/pd.log"; then
  echo "Hold render could not instantiate its complete DSP graph" >&2
  exit 1
fi

for window in early middle late; do
  source="/tmp/pocketcosm-hold-$window.wav"
  target="$result_dir/$window.wav"
  test -s "$source"
  cp "$source" "$target"
  sync -d "$target" 2>/dev/null || true
  python3 tests/audio_metrics.py "$target" | tee -a "$report"
done
python3 tests/ambient_hold.py "$result_dir/early.wav" \
  "$result_dir/middle.wav" "$result_dir/late.wav" | tee -a "$report"
printf 'result_dir=%s\n' "$result_dir" | tee -a "$report"
echo "Ten-minute Ambient Hold safety/stereo test passed"
