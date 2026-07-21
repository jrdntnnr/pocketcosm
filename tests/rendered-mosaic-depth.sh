#!/bin/bash
set -euo pipefail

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
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/mosaic-depth/$commit-$stamp}
mkdir -p "$result_dir"
report="$result_dir/report.txt"
printf 'commit=%s\nsample_rate=48000\n' "$commit" >"$report"

names=(stable-fragments scattered-shards reverse-drift)
sizes=(1800 300 3600)
jitters=(0 1 1)
reverses=(0 0 1)
files=()
for index in 0 1 2; do
  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  if [ "${available:-0}" -lt 250000 ]; then
    echo "Refusing MOSAIC ${names[$index]} render: less than 250 MB RAM is available" >&2
    exit 1
  fi
  file="$result_dir/${names[$index]}.wav"
  log="$result_dir/${names[$index]}.log"
  files+=("$file")
  nice -n 10 timeout 36 pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" \
    -send "pc-test-file $file; pc-test-duration 26000; pc-test-mode 5; pc-test-variant 0; pc-test-behaviour 3; pc-test-mosaic-size ${sizes[$index]}; pc-test-mosaic-jitter ${jitters[$index]}; pc-test-mosaic-reverse ${reverses[$index]};" \
    -open "$project_dir/tests/render-ambient-hero.pd" >"$log" 2>&1
  if grep -F "couldn't create" "$log"; then
    echo "MOSAIC ${names[$index]} could not instantiate its DSP graph" >&2
    exit 1
  fi
  test -s "$file"
  python3 tests/audio_metrics.py --check --max-tail-growth 12 "$file" | tee -a "$report"
done

python3 tests/render_distinction.py "${files[@]}" | tee -a "$report"
printf 'result_dir=%s\n' "$result_dir" | tee -a "$report"
echo "Rendered MOSAIC construction-depth test passed"
