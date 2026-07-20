#!/bin/bash
set -euo pipefail

hero=${1:-mosaic}
case "$hero" in
  bloom) mode=0; variant=0 ;;
  tunnel) mode=0; variant=1 ;;
  constellation) mode=0; variant=2 ;;
  mosaic) mode=5; variant=0 ;;
  *) echo "Usage: $0 [bloom|tunnel|constellation|mosaic]" >&2; exit 2 ;;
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
result_dir=${POCKETCOSM_TEST_RESULT_DIR:-$project_dir/test-results/ambient-behaviours/$commit-$stamp-$hero}
mkdir -p "$result_dir"
report="$result_dir/report.txt"
printf 'commit=%s\nhero=%s\nsample_rate=48000\n' "$commit" "$hero" >"$report"

files=()
for behaviour in 0 1 2 3; do
  available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  if [ "${available:-0}" -lt 250000 ]; then
    echo "Refusing behaviour $behaviour render: less than 250 MB RAM is available" >&2
    exit 1
  fi
  file="$result_dir/behaviour-$behaviour.wav"
  log="$result_dir/behaviour-$behaviour.log"
  files+=("$file")
  nice -n 10 timeout 36 pd -nogui -noaudio -stderr -r 48000 \
    -path "$project_dir/build/mi4pd/release/lib" \
    -path "$project_dir/third_party/rjlib/rj" \
    -path "$project_dir" \
    -send "pc-test-file $file; pc-test-duration 26000; pc-test-mode $mode; pc-test-variant $variant; pc-test-behaviour $behaviour;" \
    -open "$project_dir/tests/render-ambient-hero.pd" >"$log" 2>&1
  if grep -F "couldn't create" "$log"; then
    echo "$hero behaviour $behaviour could not instantiate its DSP graph" >&2
    exit 1
  fi
  test -s "$file"
  python3 tests/audio_metrics.py --check "$file" | tee -a "$report"
done

python3 tests/hero_distinction.py "${files[@]}" | tee -a "$report"
printf 'rendered=0 1 2 3\nresult_dir=%s\n' "$result_dir" | tee -a "$report"
echo "Ambient Behaviour render distinction test passed"
