"""Persistent state helpers for Pocketcosm's two-layer looper."""

from __future__ import annotations

import json
import os
import pathlib
import tempfile


DEFAULT_LAYER_PRESET_PATH = pathlib.Path(__file__).with_name("layer-presets.json")

LAYER_STATE_DEFAULTS = {
    "loop_gain": 1.0,
    "loop_pan": 0.0,
    "loop_mute": 0.0,
    "layer2_gain": 1.0,
    "layer2_pan": 0.0,
    "layer2_mute": 0.0,
    "layer_crossfade": 0.0,
    "layer2_play": 0.0,
    "layer2_reverse": 0.0,
    "layer2_route": 0.0,
    "layer2_halfspeed": 0.0,
    "layer2_quantize": 0.0,
    "layer2_bars": 0.0,
    "layer2_source": 0.0,
    "layer2_preset_valid": 0.0,
}

_RANGES = {
    "loop_gain": (0.0, 2.0),
    "loop_pan": (-1.0, 1.0),
    "layer2_gain": (0.0, 2.0),
    "layer2_pan": (-1.0, 1.0),
    "layer_crossfade": (0.0, 1.0),
    "layer2_quantize": (0.0, 2.0),
    "layer2_bars": (0.0, 8.0),
    "layer2_source": (0.0, 3.0),
}
_BOOLEANS = {
    "loop_mute", "layer2_mute", "layer2_play", "layer2_reverse",
    "layer2_route", "layer2_halfspeed", "layer2_preset_valid",
}


def normalize_layer_state(values=None):
    """Return a complete, range-safe layer state from untrusted JSON/UI data."""
    result = dict(LAYER_STATE_DEFAULTS)
    if not isinstance(values, dict):
        return result
    for key, default in LAYER_STATE_DEFAULTS.items():
        try:
            value = float(values.get(key, default))
        except (TypeError, ValueError):
            continue
        if key in _BOOLEANS:
            value = 1.0 if value >= 0.5 else 0.0
        elif key in _RANGES:
            low, high = _RANGES[key]
            value = max(low, min(high, value))
        result[key] = value
    return result


def layer_snapshot(ui_state):
    """Extract persistent layer controls from the live UI state."""
    values = {key: ui_state.get(key, default)
              for key, default in LAYER_STATE_DEFAULTS.items()}
    values["layer2_preset_valid"] = (
        1.0 if ui_state.get("layer2_valid", 0.0) >= 0.5 else 0.0
    )
    return normalize_layer_state(values)


class LayerPresetStore:
    """Backward-compatible companion storage keyed by the existing preset slot."""

    VERSION = 1

    def __init__(self, path=DEFAULT_LAYER_PRESET_PATH):
        self.path = pathlib.Path(path)

    def _read(self):
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {"version": self.VERSION, "slots": {}}
        if not isinstance(payload, dict) or not isinstance(payload.get("slots"), dict):
            return {"version": self.VERSION, "slots": {}}
        return payload

    def save_slot(self, slot, state):
        payload = self._read()
        payload["version"] = self.VERSION
        payload["slots"][str(int(slot))] = normalize_layer_state(state)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(
            prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def load_slot(self, slot):
        values = self._read()["slots"].get(str(int(slot)))
        if values is None:
            return dict(LAYER_STATE_DEFAULTS)
        return normalize_layer_state(values)
