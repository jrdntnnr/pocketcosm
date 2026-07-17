#!/usr/bin/env python3
"""Validate input calibration classification and atomic evidence history."""

import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pocketcosm_calibration import CalibrationJournal, assess_input_peak


cases = (
    (-100, 4.0, False, "NO SIGNAL", "retry", 4.0),
    (-30, 1.0, False, "LOW", "apply", 7.943),
    (-12, 4.0, False, "GOOD", "keep", 4.0),
    (-4, 4.0, False, "HOT", "apply", 1.592),
    (-12, 4.0, True, "HOT", "apply", 1.005),
)
for peak, gain, clipped, status, action, recommended in cases:
    result = assess_input_peak(peak, gain, clipped)
    if result["status"] != status or result["action"] != action:
        raise SystemExit(f"calibration misclassified {peak} dBFS: {result}")
    if abs(result["recommended_gain"] - recommended) > 0.002:
        raise SystemExit(f"calibration recommended unsafe gain for {peak} dBFS: {result}")

if assess_input_peak(-40, 4.0)["recommended_gain"] != 8.0:
    raise SystemExit("calibration did not clamp low-signal gain to 8x")
if assess_input_peak(-0.1, 0.05)["recommended_gain"] < 0.05:
    raise SystemExit("calibration recommended an unusable sub-minimum gain")

with tempfile.TemporaryDirectory(prefix="pocketcosm-calibration-") as directory:
    path = pathlib.Path(directory) / "calibration.json"
    journal = CalibrationJournal(path)
    result = assess_input_peak(-24, 2.0)
    measured = journal.record(result)
    applied = journal.record(result, applied=True)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload["version"] != 1 or len(payload["history"]) != 2:
        raise SystemExit("calibration evidence is not versioned or persistent")
    if measured["applied"] or not applied["applied"]:
        raise SystemExit("calibration evidence does not distinguish measurement from apply")
    path.write_text("corrupt", encoding="utf-8")
    if journal.load()["history"]:
        raise SystemExit("corrupt calibration evidence was treated as valid")

print("Input calibration assessment and evidence test passed")
