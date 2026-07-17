#!/bin/bash
set -eu

project_dir=/home/pi/pocketcosm
runtime_dir=${XDG_RUNTIME_DIR:-/tmp}
# shellcheck source=pocketcosm-audio-devices.sh
source "$project_dir/pocketcosm-audio-devices.sh"
exec 9>"$runtime_dir/pocketcosm-engine.lock"
if ! flock -n 9; then
  printf 'Pocketcosm: another engine or hardware test already owns the audio lock\n' >&2
  exit 0
fi

if [ -f "$project_dir/config.env" ]; then
  # shellcheck disable=SC1091
  source "$project_dir/config.env"
fi

clouds_external="$project_dir/build/mi4pd/release/lib/clds~.pd_linux"
if [ ! -f "$clouds_external" ]; then
  printf 'Pocketcosm: Clouds DSP is not built; run %s/build-dsp.sh\n' "$project_dir" >&2
  exit 1
fi

pd_output_device=${POCKETCOSM_OUTPUT_DEVICE:-1}
pd_midi_device=${POCKETCOSM_MIDI_DEVICE:-1}
audio_buffer_ms=${POCKETCOSM_AUDIO_BUFFER_MS:-80}
sample_rate=${POCKETCOSM_SAMPLE_RATE:-48000}
input_gain=${POCKETCOSM_INPUT_GAIN:-0.8}
output_gain=${POCKETCOSM_OUTPUT_GAIN:-1.0}
master_volume=${POCKETCOSM_MASTER_VOLUME:-1.0}
input_args="-noadc"
has_capture=0

if [ -n "${POCKETCOSM_INPUT_DEVICE:-}" ]; then
  pd_input_device=$POCKETCOSM_INPUT_DEVICE
  input_args="-audioindev $pd_input_device -inchannels 2"
  has_capture=1
else
  capture_pair=$(arecord -l 2>/dev/null | pocketcosm_first_capture_pair)
  capture_card=${capture_pair%% *}
  capture_device=${capture_pair#* }

  if [ -n "${capture_card:-}" ]; then
    pd_input_device=$((capture_card * 2 + 1))
    input_args="-audioindev $pd_input_device -inchannels 2"
    has_capture=1
    printf 'Pocketcosm: using USB capture hw:%s,%s (Pd device %s)\n' \
      "$capture_card" "$capture_device" "$pd_input_device" >&2
  fi
fi

if [ "$has_capture" -eq 0 ]; then
  printf 'Pocketcosm: no USB capture interface; demo/input-memory mode only\n' >&2
fi

cleanup() {
  trap - EXIT INT TERM
  if [ -n "${pd_pid:-}" ] && kill -0 "$pd_pid" 2>/dev/null; then
    printf 'action output_record_stop;\n' | \
      /usr/bin/pdsend 9001 localhost udp >/dev/null 2>&1 || true
    sleep 0.15
  fi
  if [ -n "${ui_pid:-}" ]; then
    kill "$ui_pid" 2>/dev/null || true
  fi
  if [ -n "${pd_pid:-}" ]; then
    kill "$pd_pid" 2>/dev/null || true
  fi
  for _ in $(seq 1 20); do
    ui_alive=0
    pd_alive=0
    [ -n "${ui_pid:-}" ] && kill -0 "$ui_pid" 2>/dev/null && ui_alive=1
    [ -n "${pd_pid:-}" ] && kill -0 "$pd_pid" 2>/dev/null && pd_alive=1
    [ "$ui_alive" -eq 0 ] && [ "$pd_alive" -eq 0 ] && break
    sleep 0.1
  done
  if [ -n "${ui_pid:-}" ] && kill -0 "$ui_pid" 2>/dev/null; then
    kill -KILL "$ui_pid" 2>/dev/null || true
  fi
  if [ -n "${pd_pid:-}" ] && kill -0 "$pd_pid" 2>/dev/null; then
    kill -KILL "$pd_pid" 2>/dev/null || true
  fi
  wait "${ui_pid:-}" 2>/dev/null || true
  wait "${pd_pid:-}" 2>/dev/null || true
}
on_term() {
  exit 0
}
trap cleanup EXIT
trap on_term INT TERM

/usr/bin/pd \
  -nogui \
  -stderr \
  -alsa \
  -audiooutdev "$pd_output_device" \
  -outchannels 2 \
  $input_args \
  -alsamidi \
  -mididev "$pd_midi_device" \
  -r "$sample_rate" \
  -audiobuf "$audio_buffer_ms" \
  -blocksize 128 \
  -path "$project_dir/build/mi4pd/release/lib" \
  -path "$project_dir/third_party/rjlib/rj" \
  -path /home/pi/pocketcosm \
  -open /home/pi/pocketcosm/pocketcosm-engine.pd &
pd_pid=$!

sleep 1
if ! kill -0 "$pd_pid" 2>/dev/null; then
  wait "$pd_pid"
  exit $?
fi

if [ "$has_capture" -eq 1 ]; then
  printf 'set demo 0;\n' | /usr/bin/pdsend 9001 localhost udp >/dev/null 2>&1 || true
fi
printf 'set input_gain %s;\n' "$input_gain" | /usr/bin/pdsend 9001 localhost udp >/dev/null 2>&1 || true
printf 'set output_gain %s;\n' "$output_gain" | /usr/bin/pdsend 9001 localhost udp >/dev/null 2>&1 || true
printf 'set master_volume %s;\n' "$master_volume" | /usr/bin/pdsend 9001 localhost udp >/dev/null 2>&1 || true

/usr/bin/python3 /home/pi/pocketcosm/pocketcosm-ui.py &
ui_pid=$!

while kill -0 "$ui_pid" 2>/dev/null; do
  if ! kill -0 "$pd_pid" 2>/dev/null; then
    kill "$ui_pid" 2>/dev/null || true
    set +e
    wait "$pd_pid"
    pd_status=$?
    set -e
    printf 'Pocketcosm: Pd exited unexpectedly with status %s\n' "$pd_status" >&2
    exit "$pd_status"
  fi
  sleep 1
done

set +e
wait "$ui_pid"
ui_status=$?
set -e
printf 'Pocketcosm: UI exited with status %s; stopping engine\n' "$ui_status" >&2
exit "$ui_status"
