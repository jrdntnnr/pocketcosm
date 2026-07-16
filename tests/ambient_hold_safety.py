#!/usr/bin/env python3
"""Static safety contract for the ten-minute Ambient Hold render."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    script = (ROOT / "tests/rendered-ambient-hold.sh").read_text(encoding="utf-8")
    for guard in ("set -euo pipefail", "pocketcosm-engine.lock", "flock -n",
                  "pgrep -x pd", "MemAvailable", "250000", "120000",
                  "thermal_zone0/temp", "value >= 75", "value >= 80"):
        if guard not in script:
            raise AssertionError(f"Hold render lacks safety guard: {guard}")
    for behavior in ("nice -n 10", "timeout 660", "-noaudio",
                     "test-results/hold", "early_saved", "middle_saved",
                     "sync -d", "partial evidence", "report.txt",
                     "build/mi4pd/release/lib", "third_party/rjlib/rj",
                     "couldn't create"):
        if behavior not in script:
            raise AssertionError(f"Hold render lacks crash-resilient behavior: {behavior}")
    if "POCKETCOSM_TEST_RESULT_DIR" not in script:
        raise AssertionError("Hold result location cannot be controlled")
    if 'ambient_hold.py "$result_dir/early.wav"' not in script:
        raise AssertionError("Hold analyzer does not consume persistent evidence")
    print("Ten-minute Hold render safety test passed")


if __name__ == "__main__":
    main()
