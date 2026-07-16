#!/bin/bash
set -euo pipefail

requested=${1:-infinite-glass}
case "$requested" in
  all|infinite-glass|dark-cathedral|tape-nebula|slow-constellation) ;;
  *) echo "Usage: $0 [all|infinite-glass|dark-cathedral|tape-nebula|slow-constellation]" >&2; exit 2 ;;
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
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/factory-renders/$commit-$stamp}
source_dir="$result_dir/sources"
mkdir -p "$source_dir"
python3 tests/reference_sources.py "$source_dir" >"$result_dir/sources.json"
report="$result_dir/report.txt"
printf 'commit=%s\nrequested=%s\nsample_rate=48000\n' "$commit" "$requested" >"$report"

names=(infinite-glass dark-cathedral tape-nebula slow-constellation)
slots=(0 1 2 3)
files=()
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
  file="$result_dir/$name.wav"
  source="$source_dir/$name.wav"
  log="$result_dir/$name.log"
  files+=("$file")
  nice -n 10 timeout 75 pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" \
    -send "pc-test-file $file; pc-test-source $source; pc-test-duration 65000; pc-test-reference ${slots[$index]};" \
    -open "$project_dir/tests/render-factory-reference.pd" >"$log" 2>&1
  if grep -F "couldn't create" "$log"; then
    echo "$name render could not instantiate its complete DSP graph" >&2
    exit 1
  fi
  test -s "$file"
  python3 tests/audio_metrics.py --check "$file" | tee -a "$report"
  python3 tests/ambient_evolution.py "$file" | tee -a "$report"
  python3 tests/ambient_space.py "$file" | tee -a "$report"
  python3 tests/reference_arc.py "$name" "$file" | tee -a "$report"
done

if [ "$requested" = all ]; then
  python3 tests/hero_distinction.py "${files[@]}" | tee -a "$report"
fi
printf 'rendered=%s\nresult_dir=%s\n' "$requested" "$result_dir" | tee -a "$report"
echo "Factory reference render passed (objective evidence only)"
