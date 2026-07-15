#!/usr/bin/env python3
"""Static safety contract for isolated Ambient Core render execution."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    script = (ROOT / "tests/rendered-ambient-heroes.sh").read_text(encoding="utf-8")
    for hero in ("bloom", "tunnel", "mosaic", "constellation", "warp"):
        if hero not in script:
            raise AssertionError(f"isolated render selector lacks {hero}")
    for guard in ("pocketcosm-engine.lock", "flock -n", "pgrep -x pd",
                  "MemAvailable", "250000", "thermal_zone0/temp", "value >= 75"):
        if guard not in script:
            raise AssertionError(f"isolated render lacks safety guard: {guard}")
    for behavior in ("nice -n 10", "timeout 75", "-noaudio", "sleep 5",
                     "test-results/renders", "sync -d", "report.txt"):
        if behavior not in script:
            raise AssertionError(f"isolated render lacks behavior: {behavior}")
    if "if [ \"$requested\" = all ]" not in script:
        raise AssertionError("cross-hero distinction runs on incomplete evidence")
    if "POCKETCOSM_TEST_RESULT_DIR" not in script:
        raise AssertionError("render result location cannot be controlled")
    if "set -euo pipefail" not in script:
        raise AssertionError("an analyzer failure can be hidden by report piping")
    if "requested=${1:-bloom}" not in script:
        raise AssertionError("unsafe five-render batch remains the default")
    print("Isolated ambient-render safety test passed")


if __name__ == "__main__":
    main()
