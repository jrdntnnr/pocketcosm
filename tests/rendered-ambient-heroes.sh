#!/bin/bash
set -eu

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

names=(bloom tunnel mosaic constellation warp)
modes=(0 0 5 0 4)
variants=(0 1 0 2 2)
files=()
for index in "${!names[@]}"; do
  file="/tmp/pocketcosm-hero-${names[$index]}.wav"
  files+=("$file")
  rm -f "$file"
  timeout 75 pd -nogui -noaudio -r 48000 -path . \
    -send "pc-test-file $file; pc-test-duration 65000; pc-mode ${modes[$index]}; pc-variant ${variants[$index]};" \
    -open tests/render-ambient-hero.pd \
    >"/tmp/pocketcosm-hero-${names[$index]}.log" 2>&1
  test -s "$file"
  python3 tests/audio_metrics.py --check "$file"
  if [ "$index" -lt 4 ]; then
    python3 tests/ambient_evolution.py "$file"
    python3 tests/ambient_space.py "$file"
  fi
done

python3 tests/hero_distinction.py "${files[@]}"
echo "Isolated ambient hero render tests passed (safety evidence only)"
