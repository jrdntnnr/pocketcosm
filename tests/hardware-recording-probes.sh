#!/bin/bash
set -euo pipefail

duration=${1:-}
output_dir=${2:-}
probe_seconds=${3:-15}
case "$duration:$probe_seconds" in
  *[!0-9:]*|:*|*:) echo "Usage: $0 DURATION OUTPUT_DIR [PROBE_SECONDS]" >&2; exit 2 ;;
esac
if [ "$duration" -lt 180 ] || [ "$probe_seconds" -lt 5 ] || \
   [ "$probe_seconds" -gt 60 ]; then
  echo "Recording probes require >=180 seconds and 5-60 second windows" >&2
  exit 2
fi
if [ -z "$output_dir" ] || [[ "$output_dir" == *[[:space:],\;]* ]]; then
  echo "Recording-probe output path must be non-empty and contain no spaces, commas, or semicolons" >&2
  exit 2
fi

mkdir -p "$output_dir"
manifest="$output_dir/manifest.tsv"
printf 'probe\toffset_s\twall_start_ns\twall_end_ns\tfile\n' >"$manifest"
recording=0
stop_recording() {
  if [ "$recording" -eq 1 ]; then
    printf 'action output_record_stop;\n' | \
      /usr/bin/pdsend 9001 localhost udp >/dev/null 2>&1 || true
    recording=0
  fi
}
trap stop_recording EXIT INT TERM

middle=$((duration / 2))
last=$((duration - probe_seconds - 20))
offsets=(30 "$middle" "$last")
names=(start middle end)
session_start=$(date +%s)

for index in 0 1 2; do
  offset=${offsets[$index]}
  target=$((session_start + offset))
  while [ "$(date +%s)" -lt "$target" ]; do
    if ! pgrep -x pd >/dev/null; then
      echo "Pd exited before recording probe ${names[$index]}" >&2
      exit 1
    fi
    sleep 1
  done
  filename="probe-${names[$index]}.wav"
  path="$output_dir/$filename"
  wall_start_ns=$(date +%s%N)
  printf 'action output_record_start %s;\n' "$path" | \
    /usr/bin/pdsend 9001 localhost udp >/dev/null
  recording=1
  sleep "$probe_seconds"
  stop_recording
  wall_end_ns=$(date +%s%N)
  for _ in $(seq 1 20); do
    [ -s "$path" ] && break
    sleep 0.1
  done
  if [ ! -s "$path" ]; then
    echo "Recording probe ${names[$index]} did not create a WAV" >&2
    exit 1
  fi
  printf '%s\t%s\t%s\t%s\t%s\n' \
    "${names[$index]}" "$offset" "$wall_start_ns" "$wall_end_ns" "$filename" \
    >>"$manifest"
done

: >"$output_dir/complete"
printf 'Hardware recording probes completed: %s\n' "$output_dir"
