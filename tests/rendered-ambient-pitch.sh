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
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/ambient-pitch/$commit-$stamp}
mkdir -p "$result_dir"
report="$result_dir/report.txt"
printf 'commit=%s\nsample_rate=48000\n' "$commit" >"$report"

files=()
names=(neutral pitched-up pitched-down)
pitch_profiles=(0 1 1)
intervals=(12 12 -12)
for profile in 0 1 2; do
  file="$result_dir/${names[$profile]}.wav"
  log="$result_dir/${names[$profile]}.log"
  files+=("$file")
  nice -n 10 timeout 36 pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" \
    -send "pc-test-file $file; pc-test-duration 26000; pc-test-pitch-profile ${pitch_profiles[$profile]}; pc-test-bloom-interval ${intervals[$profile]};" \
    -open "$project_dir/tests/render-ambient-pitch.pd" >"$log" 2>&1
  if grep -F "couldn't create" "$log"; then
    echo "Ambient pitch profile ${names[$profile]} could not instantiate" >&2
    exit 1
  fi
  test -s "$file"
  python3 tests/audio_metrics.py --check "$file" | tee -a "$report"
done

python3 tests/render_distinction.py "${files[@]}" | tee -a "$report"
printf 'result_dir=%s\n' "$result_dir" | tee -a "$report"
echo "Rendered Ambient pitch-control distinction test passed"
