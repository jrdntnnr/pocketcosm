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

pd_pid=${pd_pids[0]}
printf 'timestamp\telapsed_s\tpd_cpu_pct\tpd_rss_kb\tload1\ttemp_c\tthrottled\n' >"$output"
start=$(date +%s)
deadline=$((start + duration))
while [ "$(date +%s)" -lt "$deadline" ]; do
  now=$(date +%s)
  if ! kill -0 "$pd_pid" 2>/dev/null; then
    echo "Pd exited during the hardware session" >&2
    exit 1
  fi
  cpu=$(ps -p "$pd_pid" -o %cpu= | awk '{print $1 + 0}')
  rss=$(awk '/^VmRSS:/ {print $2}' "/proc/$pd_pid/status")
  load1=$(awk '{print $1}' /proc/loadavg)
  if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
    temp=$(awk '{printf "%.1f", $1 / 1000}' /sys/class/thermal/thermal_zone0/temp)
  else
    temp=NA
  fi
  throttled=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2 || true)
  [ -n "$throttled" ] || throttled=unavailable
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date --iso-8601=seconds)" "$((now - start))" "$cpu" "$rss" \
    "$load1" "$temp" "$throttled" >>"$output"
  sleep "$interval"
done

printf 'Hardware monitor log: %s\n' "$output"
