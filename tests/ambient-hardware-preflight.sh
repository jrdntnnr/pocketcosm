#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
runtime_dir=${XDG_RUNTIME_DIR:-/tmp}

if pgrep -x pd >/dev/null; then
  echo "Preflight failed: a Pd engine is already running" >&2
  exit 2
fi

exec 9>"$runtime_dir/pocketcosm-engine.lock"
if ! flock -n 9; then
  echo "Preflight failed: the Pocketcosm audio lock is already held" >&2
  exit 2
fi

if [ ! -f "$project_dir/build/mi4pd/release/lib/clds~.pd_linux" ]; then
  echo "Preflight failed: Clouds DSP is not built" >&2
  exit 1
fi

available_kb=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
if [ "${available_kb:-0}" -lt 180000 ]; then
  echo "Preflight failed: less than 180 MB RAM is available" >&2
  exit 1
fi

temperature=unavailable
if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
  temperature=$(awk '{printf "%.1f", $1 / 1000}' /sys/class/thermal/thermal_zone0/temp)
  if awk -v value="$temperature" 'BEGIN {exit !(value >= 75)}'; then
    echo "Preflight failed: CPU temperature is ${temperature} C" >&2
    exit 1
  fi
fi

throttled=unavailable
if command -v vcgencmd >/dev/null 2>&1; then
  throttled=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2 || true)
  case "$throttled" in
    0x*) throttle_value=$((throttled)) ;;
    *) throttle_value=0 ;;
  esac
  if (( (throttle_value & 0xF) != 0 )); then
    echo "Preflight failed: active firmware power/thermal flags $throttled" >&2
    exit 1
  fi
fi

if journalctl -k -b --no-pager 2>/dev/null | \
    grep -Eiq 'over[- ]?current|under[- ]?voltage'; then
  echo "Preflight failed: current boot contains USB power or undervoltage events" >&2
  exit 1
fi

sample_rate=48000
audio_buffer_ms=80
if [ -f "$project_dir/config.env" ]; then
  # shellcheck disable=SC1091
  source "$project_dir/config.env"
  sample_rate=${POCKETCOSM_SAMPLE_RATE:-$sample_rate}
  audio_buffer_ms=${POCKETCOSM_AUDIO_BUFFER_MS:-$audio_buffer_ms}
fi

echo "Pocketcosm ambient hardware preflight passed"
printf 'commit=%s\n' "$(git -C "$project_dir" rev-parse --short HEAD)"
printf 'available_memory_kb=%s\n' "$available_kb"
printf 'temperature_c=%s\n' "$temperature"
printf 'firmware_throttled=%s\n' "$throttled"
printf 'sample_rate=%s\n' "$sample_rate"
printf 'audio_buffer_ms=%s\n' "$audio_buffer_ms"
printf '%s\n' '--- capture devices ---'
arecord -l 2>&1 || true
printf '%s\n' '--- playback devices ---'
aplay -l 2>&1 || true
printf '%s\n' '--- USB topology ---'
lsusb -t 2>&1 || true
