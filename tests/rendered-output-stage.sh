#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
log="$(mktemp -t pocketcosm-rendered-output.XXXXXX.log)"
trap 'rm -f "$log" /tmp/pocketcosm-output-{unity,boost}.wav' EXIT
rm -f /tmp/pocketcosm-output-{unity,boost}.wav

timeout -k 1s 6s pd \
  -nogui -noaudio -stderr -r 48000 \
  -path "$project_dir" \
  -open "$project_dir/tests/render-output-stage.pd" \
  >"$log" 2>&1

if grep -Ei "couldn't create|error:" "$log"; then
  cat "$log" >&2
  exit 1
fi

unity=/tmp/pocketcosm-output-unity.wav
boost=/tmp/pocketcosm-output-boost.wav
for wav in "$unity" "$boost"; do
  test -s "$wav"
  python3 "$project_dir/tests/audio_metrics.py" --check --true-peak \
    --max-true-peak=-0.3 "$wav"
done

python3 - "$unity" "$boost" "$project_dir/tests/audio_metrics.py" <<'PY'
import json
import pathlib
import subprocess
import sys

script = pathlib.Path(sys.argv[3])

def analyze(path):
    result = subprocess.run(
        [sys.executable, str(script), "--true-peak", path],
        check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)

unity = analyze(sys.argv[1])
boost = analyze(sys.argv[2])
rise = boost["lufs_i"] - unity["lufs_i"]
if not 8 <= rise <= 16:
    raise SystemExit(f"unexpected protected boost: {rise:.2f} LU")
if boost["true_peak_dbtp"] > -0.3 or boost["clipping_samples"]:
    raise SystemExit("output ceiling did not contain overload")
print(f"Output-stage protection test passed (audible rise {rise:.2f} LU)")
PY

printf 'Rendered output-stage safety test passed\n'
