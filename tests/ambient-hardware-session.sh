#!/bin/bash
set -euo pipefail

duration=${1:-600}
interval=${2:-5}
case "$duration:$interval" in
  *[!0-9:]*|:*|*:) echo "Usage: $0 [duration_seconds] [sample_interval]" >&2; exit 2 ;;
esac
if [ "$duration" -lt 60 ] || [ "$interval" -lt 1 ]; then
  echo "Hardware session requires at least 60 seconds and a positive interval" >&2
  exit 2
fi

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "$project_dir/config.env" ]; then
  # shellcheck disable=SC1091
  source "$project_dir/config.env"
fi
sample_rate=${POCKETCOSM_SAMPLE_RATE:-48000}
stamp=$(date +%Y%m%d-%H%M%S)
result_dir="$project_dir/test-results/hardware/$stamp"
mkdir -p "$result_dir"
mkdir -p "$result_dir/recordings"
start_time=$(date --iso-8601=seconds)
review_path=${POCKETCOSM_LISTENING_REVIEWS:-$HOME/.local/share/pocketcosm/listening-reviews.json}
service_was_active=0
desktop_audio_stopped=0
launcher_pid=
monitor_pid=
probe_pid=
probe_status=0

printf 'session_id=%s\nstarted=%s\nreview_path=%s\n' \
  "$stamp" "$start_time" "$review_path" >"$result_dir/session.txt"

cleanup() {
  trap - EXIT INT TERM
  [ -n "$probe_pid" ] && kill "$probe_pid" 2>/dev/null || true
  [ -n "$monitor_pid" ] && kill "$monitor_pid" 2>/dev/null || true
  [ -n "$launcher_pid" ] && kill "$launcher_pid" 2>/dev/null || true
  [ -n "$probe_pid" ] && wait "$probe_pid" 2>/dev/null || true
  [ -n "$monitor_pid" ] && wait "$monitor_pid" 2>/dev/null || true
  [ -n "$launcher_pid" ] && wait "$launcher_pid" 2>/dev/null || true
  if [ "$service_was_active" -eq 1 ]; then
    systemctl --user start pocketcosm.service 2>/dev/null || true
  elif [ "$desktop_audio_stopped" -eq 1 ]; then
    "$project_dir/restore-desktop-audio.sh" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT INT TERM

if systemctl --user is-active --quiet pocketcosm.service; then
  service_was_active=1
  systemctl --user stop pocketcosm.service
fi

"$project_dir/tests/ambient-hardware-preflight.sh" | tee "$result_dir/preflight.txt"

systemctl --user stop xdg-desktop-portal.service xdg-desktop-portal-wlr.service \
  pipewire-pulse.service pipewire-pulse.socket pipewire.service pipewire.socket \
  wireplumber.service 2>/dev/null || true
desktop_audio_stopped=1
sleep 2

POCKETCOSM_LISTENING_SESSION="$stamp" \
POCKETCOSM_LISTENING_REVIEWS="$review_path" \
POCKETCOSM_RECORDING_DIR="$result_dir/recordings" \
  "$project_dir/launch-pocketcosm.sh" >"$result_dir/application.log" 2>&1 &
launcher_pid=$!

pd_count=0
for _ in $(seq 1 40); do
  # With pipefail enabled, pgrep's normal "no match yet" status must not abort
  # the startup poll. The explicit deadline below still rejects zero or more
  # than one engine.
  pd_count=$({ pgrep -x pd || true; } | wc -l)
  [ "$pd_count" -eq 1 ] && break
  if ! kill -0 "$launcher_pid" 2>/dev/null; then
    echo "Pocketcosm exited during startup; inspect $result_dir/application.log" >&2
    exit 1
  fi
  sleep 0.25
done
if [ "$pd_count" -ne 1 ]; then
  echo "Exactly one Pd engine did not start" >&2
  exit 1
fi
ui_count=0
for _ in $(seq 1 40); do
  ui_count=$({
    pgrep -f '^/usr/bin/python3 /home/pi/pocketcosm/pocketcosm-ui.py$' || true
  } | wc -l)
  [ "$ui_count" -eq 1 ] && break
  if ! kill -0 "$launcher_pid" 2>/dev/null; then
    echo "Pocketcosm exited before its UI started; inspect $result_dir/application.log" >&2
    exit 1
  fi
  sleep 0.25
done
if [ "$ui_count" -ne 1 ]; then
  echo "Exactly one Pocketcosm UI did not start" >&2
  exit 1
fi
if grep -Fq "no USB capture interface" "$result_dir/application.log"; then
  echo "Hardware session launched without a capture interface" >&2
  exit 1
fi

{
  for stream in /proc/asound/card*/stream*; do
    [ -r "$stream" ] || continue
    printf '%s\n' "--- $stream ---"
    cat "$stream"
  done
} >"$result_dir/asound-streams.txt"

if [ "${POCKETCOSM_HARDWARE_RECORD_PROBES:-0}" = 1 ]; then
  probe_seconds=${POCKETCOSM_HARDWARE_PROBE_SECONDS:-15}
  mkdir -p "$result_dir/probes"
  "$project_dir/tests/hardware-recording-probes.sh" \
    "$duration" "$result_dir/probes" "$probe_seconds" \
    >"$result_dir/probes.log" 2>&1 &
  probe_pid=$!
fi

POCKETCOSM_HARDWARE_PROBE_PID="$probe_pid" \
POCKETCOSM_HARDWARE_PROBE_COMPLETE="$result_dir/probes/complete" \
  "$project_dir/tests/hardware-listening-monitor.sh" "$duration" "$interval" \
    "$result_dir/resources.tsv" &
monitor_pid=$!
set +e
wait "$monitor_pid"
monitor_status=$?
set -e
monitor_pid=

if [ -n "$probe_pid" ]; then
  if [ "$monitor_status" -ne 0 ]; then
    kill "$probe_pid" 2>/dev/null || true
  fi
  set +e
  wait "$probe_pid"
  probe_status=$?
  set -e
  probe_pid=
  if [ "$probe_status" -eq 0 ]; then
    set +e
    python3 "$project_dir/tests/recording_probes.py" \
      "$result_dir/probes" "$sample_rate" >"$result_dir/probe-report.json"
    probe_status=$?
    set -e
  fi
fi

{
  for stream in /proc/asound/card*/stream*; do
    [ -r "$stream" ] || continue
    printf '%s\n' "--- $stream ---"
    cat "$stream"
  done
} >"$result_dir/asound-streams-final.txt"

kill "$launcher_pid" 2>/dev/null || true
wait "$launcher_pid" 2>/dev/null || true
launcher_pid=

journalctl -k --since "$start_time" --no-pager >"$result_dir/kernel.log" 2>&1 || true
session_status=passed
if [ "$monitor_status" -ne 0 ]; then
  session_status="failed-monitor-$monitor_status"
fi
if [ "$probe_status" -ne 0 ]; then
  session_status="failed-recording-probes-$probe_status"
fi
if grep -Eiq 'over[- ]?current|under[- ]?voltage|usb [0-9.-]+: USB disconnect' \
    "$result_dir/kernel.log"; then
  session_status=failed-usb-or-power
fi
if grep -Eiq 'audio I/O stuck|audio (input|output) device.*(failed|error)|snd_pcm.*(failed|error)' \
    "$result_dir/application.log"; then
  session_status=failed-audio-device
fi

if [ -f "$review_path" ]; then
  cp "$review_path" "$result_dir/listening-reviews.json"
  printf 'review_snapshot=listening-reviews.json\n' >>"$result_dir/session.txt"
else
  printf 'review_snapshot=missing\n' >>"$result_dir/session.txt"
fi
printf 'status=%s\n' "$session_status" >>"$result_dir/session.txt"
printf 'completed=%s\n' "$(date --iso-8601=seconds)" >>"$result_dir/session.txt"

if [ "$session_status" != passed ]; then
  echo "Hardware session $session_status; evidence is in $result_dir" >&2
  exit 1
fi

printf 'Controlled ambient hardware session completed: %s\n' "$result_dir"
