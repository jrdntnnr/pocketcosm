#!/bin/bash
set -eu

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
stamp=$(date +%Y%m%d-%H%M%S)
result_dir="$project_dir/test-results/hardware/$stamp"
mkdir -p "$result_dir"
start_time=$(date --iso-8601=seconds)

"$project_dir/tests/ambient-hardware-preflight.sh" | tee "$result_dir/preflight.txt"

launcher_pid=
monitor_pid=
cleanup() {
  trap - EXIT INT TERM
  [ -n "$monitor_pid" ] && kill "$monitor_pid" 2>/dev/null || true
  [ -n "$launcher_pid" ] && kill "$launcher_pid" 2>/dev/null || true
  [ -n "$monitor_pid" ] && wait "$monitor_pid" 2>/dev/null || true
  [ -n "$launcher_pid" ] && wait "$launcher_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

"$project_dir/launch-pocketcosm.sh" >"$result_dir/application.log" 2>&1 &
launcher_pid=$!

pd_count=0
for _ in $(seq 1 40); do
  pd_count=$(pgrep -x pd | wc -l)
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

"$project_dir/tests/hardware-listening-monitor.sh" "$duration" "$interval" \
  "$result_dir/resources.tsv" &
monitor_pid=$!
if ! wait "$monitor_pid"; then
  monitor_pid=
  echo "Hardware monitor stopped the session; logs are in $result_dir" >&2
  exit 1
fi
monitor_pid=

kill "$launcher_pid" 2>/dev/null || true
wait "$launcher_pid" 2>/dev/null || true
launcher_pid=

journalctl -k --since "$start_time" --no-pager >"$result_dir/kernel.log" 2>&1 || true
if grep -Eiq 'over[- ]?current|under[- ]?voltage' "$result_dir/kernel.log"; then
  echo "Hardware session detected a USB power event; logs are in $result_dir" >&2
  exit 1
fi

printf 'Controlled ambient hardware session completed: %s\n' "$result_dir"
