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
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/tunnel-depth/$commit-$stamp}
mkdir -p "$result_dir"
report="$result_dir/report.txt"
printf 'commit=%s\nsample_rate=48000\n' "$commit" >"$report"

names=(neutral descent resonant)
periods=(12000 12000 3000)
directions=(0 -1 1)
intervals=(0 -12 -24)
resonances=(0 0.55 1)
files=()
for index in 0 1 2; do
  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  if [ "${available:-0}" -lt 250000 ]; then
    echo "Refusing TUNNEL ${names[$index]} render: less than 250 MB RAM is available" >&2
    exit 1
  fi
  file="$result_dir/${names[$index]}.wav"
  log="$result_dir/${names[$index]}.log"
  files+=("$file")
  nice -n 10 timeout 36 pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" \
    -send "pc-test-file $file; pc-test-duration 26000; pc-test-mode 0; pc-test-variant 1; pc-test-behaviour 1; pc-test-tunnel-period ${periods[$index]}; pc-test-tunnel-direction ${directions[$index]}; pc-test-tunnel-interval ${intervals[$index]}; pc-test-tunnel-resonance ${resonances[$index]};" \
    -open "$project_dir/tests/render-ambient-hero.pd" >"$log" 2>&1
  if grep -F "couldn't create" "$log"; then
    echo "TUNNEL ${names[$index]} could not instantiate its DSP graph" >&2
    exit 1
  fi
  test -s "$file"
  python3 tests/audio_metrics.py --check "$file" | tee -a "$report"
done

python3 tests/render_distinction.py "${files[@]}" | tee -a "$report"
printf 'result_dir=%s\n' "$result_dir" | tee -a "$report"
echo "Rendered TUNNEL construction-depth test passed"
