#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-loop-motion.XXXXXX.log)"
trap 'rm -f "$log"' EXIT

pd -nogui -noaudio -stderr -path "$project_dir" \
  -open "$project_dir/tests/loop-motion.pd" >"$log" 2>&1

python3 - "$log" <<'PY'
import pathlib
import sys

values = {}
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
    if line.startswith("motion-"):
        key, value = line.split(":", 1)
        values[key] = float(value)
required = ("motion-before-reverse", "motion-after-reverse", "motion-after-half")
if any(key not in values for key in required):
    raise SystemExit("missing loop-motion phase measurement")
phases = [values[key] for key in required]
if any(not 0.08 < phase < 0.92 for phase in phases):
    raise SystemExit(f"loop phase reset during motion change: {phases}")
if abs(phases[1] - phases[0]) > 0.2 or abs(phases[2] - phases[1]) > 0.2:
    raise SystemExit(f"loop phase discontinuity during motion change: {phases}")
PY

printf 'Loop motion continuity test passed\n'
