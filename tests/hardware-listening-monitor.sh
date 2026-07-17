#!/bin/bash
set -eu

duration=${1:-600}
interval=${2:-5}
output=${3:-/tmp/pocketcosm-hardware-monitor-$(date +%Y%m%d-%H%M%S).tsv}

mapfile -t pd_pids < <(pgrep -x pd || true)
if [ "${#pd_pids[@]}" -ne 1 ]; then
  echo "Expected exactly one running Pd process, found ${#pd_pids[@]}" >&2
  exit 2
fi
mapfile -t ui_pids < <(pgrep -f '^/usr/bin/python3 /home/pi/pocketcosm/pocketcosm-ui.py$' || true)
if [ "${#ui_pids[@]}" -ne 1 ]; then
  echo "Expected exactly one running Pocketcosm UI, found ${#ui_pids[@]}" >&2
  exit 2
fi

pd_pid=${pd_pids[0]}
ui_pid=${ui_pids[0]}
probe_pid=${POCKETCOSM_HARDWARE_PROBE_PID:-}
probe_complete=${POCKETCOSM_HARDWARE_PROBE_COMPLETE:-}
printf 'timestamp\telapsed_s\tpd_cpu_pct\tpd_rss_kb\tavailable_kb\tload1\ttemp_c\tthrottled\n' >"$output"
start=$(date +%s)
deadline=$((start + duration))
while [ "$(date +%s)" -lt "$deadline" ]; do
  now=$(date +%s)
  if ! kill -0 "$ui_pid" 2>/dev/null; then
    echo "Pocketcosm UI exited during the hardware session" >&2
    exit 3
  fi
  if ! kill -0 "$pd_pid" 2>/dev/null; then
    echo "Pd exited during the hardware session" >&2
    exit 4
  fi
  if [ -n "$probe_pid" ] && ! kill -0 "$probe_pid" 2>/dev/null && \
     { [ -z "$probe_complete" ] || [ ! -f "$probe_complete" ]; }; then
    echo "Recording probes exited before completion" >&2
    exit 5
  fi
  cpu=$(ps -p "$pd_pid" -o %cpu= | awk '{print $1 + 0}')
  rss=$(awk '/^VmRSS:/ {print $2}' "/proc/$pd_pid/status")
  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  load1=$(awk '{print $1}' /proc/loadavg)
  if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
    temp=$(awk '{printf "%.1f", $1 / 1000}' /sys/class/thermal/thermal_zone0/temp)
  else
    temp=NA
  fi
  throttled=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2 || true)
  [ -n "$throttled" ] || throttled=unavailable
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date --iso-8601=seconds)" "$((now - start))" "$cpu" "$rss" \
    "$available" "$load1" "$temp" "$throttled" >>"$output"
  if [ "$temp" != NA ] && awk -v value="$temp" 'BEGIN {exit !(value >= 80)}'; then
    echo "Stopping hardware session: CPU reached ${temp} C" >&2
    exit 1
  fi
  case "$throttled" in
    0x*) throttle_value=$((throttled)) ;;
    *) throttle_value=0 ;;
  esac
  if (( (throttle_value & 0xF) != 0 )); then
    echo "Stopping hardware session: active firmware flags $throttled" >&2
    exit 1
  fi
  if [ "$available" -lt 120000 ]; then
    echo "Stopping hardware session: less than 120 MB RAM remains" >&2
    exit 1
  fi
  sleep "$interval"
done

printf 'Hardware monitor log: %s\n' "$output"
