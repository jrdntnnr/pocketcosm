#!/usr/bin/env python3
"""Static safety contract for the controlled hardware listening workflow."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    preflight = (ROOT / "tests/ambient-hardware-preflight.sh").read_text()
    session = (ROOT / "tests/ambient-hardware-session.sh").read_text()
    monitor = (ROOT / "tests/hardware-listening-monitor.sh").read_text()
    launcher = (ROOT / "launch-pocketcosm.sh").read_text()

    if "set -euo pipefail" not in preflight or "set -euo pipefail" not in session:
        raise AssertionError("hardware workflow does not fail closed across pipelines")
    for script in (preflight, launcher):
        if "pocketcosm_first_capture_pair" not in script:
            raise AssertionError("hardware workflow bypasses shared ALSA enumeration")

    for guard in ("pgrep -x pd", "pocketcosm-engine.lock", "flock -n",
                  "MemAvailable", "thermal_zone0/temp", "get_throttled",
                  "over[- ]?current", "under[- ]?voltage",
                  "no stereo capture interface", "-c 2", "S16_LE",
                  "validated_capture", "diff --quiet", "diff --cached --quiet",
                  "clean-except-user-presets"):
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
    if ("pgrep -x pd || true" not in session or "wc -l" not in session
            or '"$pd_count" -ne 1' not in session):
        raise AssertionError("session does not enforce exactly one Pd engine")
    if "ui_count" not in session or '"$ui_count" -ne 1' not in session:
        raise AssertionError("session does not enforce one Pocketcosm UI")
    for evidence_behavior in ("monitor_status", "session_status", "failed-monitor-",
                              "status=%s", "kernel.log"):
        if evidence_behavior not in session:
            raise AssertionError("failed hardware sessions do not retain evidence")
    if "Pocketcosm UI exited during" not in monitor or "exit 3" not in monitor:
        raise AssertionError("monitor cannot distinguish a UI exit from a Pd failure")
    for diagnostic in ("Pd exited unexpectedly with status",
                       "UI exited with status"):
        if diagnostic not in launcher:
            raise AssertionError("production launcher does not report process exit cause")
    for behavior in ("systemctl --user stop pocketcosm.service",
                     "systemctl --user start pocketcosm.service",
                     "POCKETCOSM_LISTENING_SESSION",
                     "POCKETCOSM_LISTENING_REVIEWS",
                     "POCKETCOSM_RECORDING_DIR",
                     "listening-reviews.json", "asound-streams.txt",
                     "no USB capture interface", "USB disconnect",
                     "audio I/O stuck"):
        if behavior not in session:
            raise AssertionError(f"hardware session lacks evidence binding: {behavior}")
    if "trap cleanup EXIT INT TERM" not in session:
        raise AssertionError("hardware session cannot restore prior service state on failure")
    if session.index("trap cleanup EXIT INT TERM") > session.index("ambient-hardware-preflight.sh"):
        raise AssertionError("hardware preflight can fail before service restoration is armed")
    if session.index("systemctl --user stop pocketcosm.service") > session.index("ambient-hardware-preflight.sh"):
        raise AssertionError("hardware preflight runs while the normal engine may still be active")
    print("Controlled hardware-session safety test passed")


if __name__ == "__main__":
    main()
