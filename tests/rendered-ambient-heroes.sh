#!/bin/bash
set -euo pipefail

requested=${1:-bloom}
case "$requested" in
  all|bloom|tunnel|mosaic|constellation|warp) ;;
  *) echo "Usage: $0 [all|bloom|tunnel|mosaic|constellation|warp]" >&2; exit 2 ;;
esac

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"
runtime_dir=${XDG_RUNTIME_DIR:-/tmp}
exec 9>"$runtime_dir/pocketcosm-engine.lock"
if ! flock -n 9; then
  echo "Pocketcosm audio lock is already held" >&2
  exit 2
fi
if pgrep -x pd >/dev/null; then
  echo "Refusing to run a second Pd engine" >&2
  exit 2
fi

stamp=$(date +%Y%m%d-%H%M%S)
commit=$(git rev-parse --short HEAD)
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/renders/$commit-$stamp}
mkdir -p "$result_dir"
report="$result_dir/report.txt"
printf 'commit=%s\nrequested=%s\nsample_rate=48000\n' "$commit" "$requested" >"$report"

names=(bloom tunnel mosaic constellation warp)
modes=(0 0 5 0 4)
variants=(0 1 0 2 2)
behaviours=(0 0 0 0 0)
behaviour_override=${POCKETCOSM_TEST_BEHAVIOUR:-}
files=()
rendered_names=()
for index in "${!names[@]}"; do
  name=${names[$index]}
  if [ "$requested" != all ] && [ "$requested" != "$name" ]; then
    continue
  fi

  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  if [ "${available:-0}" -lt 250000 ]; then
    echo "Refusing $name render: less than 250 MB RAM is available" | tee -a "$report" >&2
    exit 1
  fi
  temperature=unavailable
  if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
    temperature=$(awk '{printf "%.1f", $1 / 1000}' /sys/class/thermal/thermal_zone0/temp)
    if awk -v value="$temperature" 'BEGIN {exit !(value >= 75)}'; then
      echo "Refusing $name render: CPU temperature is ${temperature} C" | tee -a "$report" >&2
      exit 1
    fi
  fi
  printf '%s_start memory_kb=%s temperature_c=%s\n' \
    "$name" "$available" "$temperature" | tee -a "$report"

  file="$result_dir/$name.wav"
  log="$result_dir/$name.log"
  files+=("$file")
  rendered_names+=("$name")
  rm -f "$file"
  behaviour=${behaviour_override:-${behaviours[$index]}}
  nice -n 10 timeout 75 pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" \
    -send "pc-test-file $file; pc-test-duration 65000; pc-test-mode ${modes[$index]}; pc-test-variant ${variants[$index]}; pc-test-behaviour $behaviour;" \
    -open "$project_dir/tests/render-ambient-hero.pd" >"$log" 2>&1
  if grep -F "couldn't create" "$log"; then
    echo "$name render could not instantiate its complete DSP graph" >&2
    exit 1
  fi
  test -s "$file"
  sync -d "$file" 2>/dev/null || true
  python3 tests/audio_metrics.py --check "$file" | tee -a "$report"
  if [ "$index" -lt 4 ]; then
    python3 tests/ambient_evolution.py "$file" | tee -a "$report"
    python3 tests/ambient_space.py "$file" | tee -a "$report"
  fi
  sleep 5
done

if [ "$requested" = all ]; then
  python3 tests/hero_distinction.py "${files[@]}" | tee -a "$report"
fi
printf 'rendered=%s\nresult_dir=%s\n' "${rendered_names[*]}" "$result_dir" | tee -a "$report"
echo "Isolated ambient hero render test passed (safety evidence only)"
