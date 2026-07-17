#!/bin/bash
set -euo pipefail

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../pocketcosm-audio-devices.sh
source "$project_dir/pocketcosm-audio-devices.sh"
runtime_dir=${XDG_RUNTIME_DIR:-/tmp}
sample_rate=48000
audio_buffer_ms=80
if [ -f "$project_dir/config.env" ]; then
  # shellcheck disable=SC1091
  source "$project_dir/config.env"
  sample_rate=${POCKETCOSM_SAMPLE_RATE:-$sample_rate}
  audio_buffer_ms=${POCKETCOSM_AUDIO_BUFFER_MS:-$audio_buffer_ms}
fi

if pgrep -x pd >/dev/null; then
  echo "Preflight failed: a Pd engine is already running" >&2
  exit 2
fi

exec 9>"$runtime_dir/pocketcosm-engine.lock"
if ! flock -n 9; then
  echo "Preflight failed: the Pocketcosm audio lock is already held" >&2
  exit 2
fi

# Listening approval must identify the exact engine and harness revision. The
# user's tracked preset bank is intentionally mutable and is the sole exception.
if ! git -C "$project_dir" diff --quiet -- . ':(exclude)presets.txt' || \
   ! git -C "$project_dir" diff --cached --quiet -- . ':(exclude)presets.txt'; then
  echo "Preflight failed: uncommitted Pocketcosm code cannot produce listening provenance" >&2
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

capture_devices=$(arecord -l 2>&1 || true)
playback_devices=$(aplay -l 2>&1 || true)
capture_pair=$(printf '%s\n' "$capture_devices" | pocketcosm_first_capture_pair)
capture_card=${capture_pair%% *}
capture_device=${capture_pair#* }
if [ -z "${capture_card:-}" ] || [ -z "${capture_device:-}" ]; then
  echo "Preflight failed: no stereo capture interface is connected" >&2
  exit 1
fi
if ! printf '%s\n' "$playback_devices" | grep -Eq '^card [0-9]+:'; then
  echo "Preflight failed: no playback interface is available" >&2
  exit 1
fi
capture_hw="hw:$capture_card,$capture_device"
if ! timeout 4 arecord -q -D "$capture_hw" -t raw -f S16_LE -c 2 \
    -r "$sample_rate" -d 1 /dev/null 2>/dev/null; then
  echo "Preflight failed: $capture_hw cannot capture stereo S16_LE at $sample_rate Hz" >&2
  exit 1
fi

echo "Pocketcosm ambient hardware preflight passed"
printf 'commit=%s\n' "$(git -C "$project_dir" rev-parse --short HEAD)"
printf 'worktree=%s\n' "clean-except-user-presets"
printf 'available_memory_kb=%s\n' "$available_kb"
printf 'temperature_c=%s\n' "$temperature"
printf 'firmware_throttled=%s\n' "$throttled"
printf 'sample_rate=%s\n' "$sample_rate"
printf 'audio_buffer_ms=%s\n' "$audio_buffer_ms"
printf 'validated_capture=%s\n' "$capture_hw"
printf '%s\n' '--- capture devices ---'
printf '%s\n' "$capture_devices"
printf '%s\n' '--- playback devices ---'
printf '%s\n' "$playback_devices"
printf '%s\n' '--- USB topology ---'
lsusb -t 2>&1 || true
