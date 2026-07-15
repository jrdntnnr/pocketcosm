#!/usr/bin/env python3
"""Static safety contract for the controlled hardware listening workflow."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    preflight = (ROOT / "tests/ambient-hardware-preflight.sh").read_text()
    session = (ROOT / "tests/ambient-hardware-session.sh").read_text()
    monitor = (ROOT / "tests/hardware-listening-monitor.sh").read_text()

    for guard in ("pgrep -x pd", "pocketcosm-engine.lock", "flock -n",
                  "MemAvailable", "thermal_zone0/temp", "get_throttled",
                  "over[- ]?current", "under[- ]?voltage"):
        if guard not in preflight:
            raise AssertionError(f"hardware preflight lacks guard: {guard}")
    if '"$project_dir/launch-pocketcosm.sh"' not in session:
        raise AssertionError("controlled session bypasses the production launcher")
    if '"$project_dir/tests/hardware-listening-monitor.sh"' not in session:
        raise AssertionError("controlled session does not attach the resource monitor")
    if "test-results/hardware" not in session or "kernel.log" not in session:
        raise AssertionError("hardware evidence is not persisted across a reboot")
    for stop in ("CPU reached", "active firmware flags", "120 MB RAM"):
        if stop not in monitor:
            raise AssertionError(f"resource monitor lacks emergency stop: {stop}")
    if "pgrep -x pd | wc -l" not in session or '"$pd_count" -ne 1' not in session:
        raise AssertionError("session does not enforce exactly one Pd engine")
    print("Controlled hardware-session safety test passed")


if __name__ == "__main__":
    main()
