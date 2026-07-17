#!/bin/bash
set -euo pipefail

duration=${1:-7200}
interval=${2:-30}
probe_seconds=${3:-15}
case "$duration:$interval:$probe_seconds" in
  *[!0-9:]*|:*|*:) echo "Usage: $0 [DURATION>=3600] [INTERVAL] [PROBE_SECONDS]" >&2; exit 2 ;;
esac
if [ "$duration" -lt 3600 ]; then
  echo "Clock-drift soak requires at least one hour" >&2
  exit 2
fi

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
POCKETCOSM_HARDWARE_RECORD_PROBES=1 \
POCKETCOSM_HARDWARE_PROBE_SECONDS="$probe_seconds" \
  exec "$project_dir/tests/ambient-hardware-session.sh" "$duration" "$interval"
