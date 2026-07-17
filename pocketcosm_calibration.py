"""Repeatable input-level assessment and crash-safe calibration evidence."""

from __future__ import annotations

import datetime
import json
import os
import pathlib
import tempfile


CALIBRATION_VERSION = 1
TARGET_PEAK_DBFS = -12.0
GOOD_MIN_DBFS = -18.0
GOOD_MAX_DBFS = -6.0
NO_SIGNAL_DBFS = -60.0
MIN_INPUT_GAIN = 0.05
MAX_INPUT_GAIN = 8.0


def assess_input_peak(peak_dbfs, input_gain, clipped=False):
    """Classify a representative peak and calculate a bounded gain correction."""
    peak = max(-100.0, min(0.0, float(peak_dbfs)))
    gain = max(0.0, min(MAX_INPUT_GAIN, float(input_gain)))
    if peak < NO_SIGNAL_DBFS and not clipped:
        return {
            "status": "NO SIGNAL",
            "action": "retry",
            "peak_dbfs": peak,
            "input_gain": gain,
            "recommended_gain": gain,
            "clipped": bool(clipped),
        }
    base_gain = max(MIN_INPUT_GAIN, gain)
    # A clip event is authoritative even if a delayed meter packet reports a
    # lower held peak; calculate its correction from full scale conservatively.
    correction_peak = 0.0 if clipped else peak
    correction = 10.0 ** ((TARGET_PEAK_DBFS - correction_peak) / 20.0)
    recommended = max(MIN_INPUT_GAIN, min(MAX_INPUT_GAIN, base_gain * correction))
    if clipped or peak > GOOD_MAX_DBFS:
        status, action = "HOT", "apply"
    elif peak < GOOD_MIN_DBFS:
        status, action = "LOW", "apply"
    else:
        status, action = "GOOD", "keep"
        recommended = gain
    return {
        "status": status,
        "action": action,
        "peak_dbfs": peak,
        "input_gain": gain,
        "recommended_gain": round(recommended, 3),
        "clipped": bool(clipped),
    }


class CalibrationJournal:
    """Keep a small atomic history of measured and applied input calibrations."""

    def __init__(self, path):
        self.path = pathlib.Path(path).expanduser()

    def load(self):
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {"version": CALIBRATION_VERSION, "history": []}
        history = payload.get("history", []) if isinstance(payload, dict) else []
        return {
            "version": CALIBRATION_VERSION,
            "history": history[-32:] if isinstance(history, list) else [],
        }

    def record(self, result, applied=False):
        payload = self.load()
        entry = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(
                timespec="seconds"
            ),
            "status": str(result.get("status", ""))[:16],
            "peak_dbfs": round(float(result.get("peak_dbfs", -100.0)), 2),
            "input_gain": round(float(result.get("input_gain", 0.0)), 3),
            "recommended_gain": round(float(result.get("recommended_gain", 0.0)), 3),
            "clipped": bool(result.get("clipped", False)),
            "applied": bool(applied),
        }
        payload["history"] = (payload["history"] + [entry])[-32:]
        encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent
        )
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
        return entry
