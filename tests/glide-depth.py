#!/usr/bin/env python3
"""Validate editable GLIDE topology, routing, and integration contracts."""

from __future__ import annotations

import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_midi import midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import PARAM_KEYS, PARAM_SPECS, ROUTE_TARGETS  # noqa: E402


def main():
    required = {
        "glide_start", "glide_end", "glide_direction", "glide_rate",
        "glide_curve", "glide_quantize", "glide_deviation",
        "glide_overlap", "glide_stereo_phase",
    }
    parameters = schema_for((0, 2))
    bridges = {parameter.bridge_key for parameter in parameters}
    if not required.issubset(bridges):
        raise SystemExit(f"GLIDE schema is incomplete: {sorted(required - bridges)}")
    for group in {parameter.group for parameter in parameters}:
        if len([parameter for parameter in parameters if parameter.group == group]) > 4:
            raise SystemExit(f"GLIDE {group} page exceeds touch editor capacity")

    state = EffectParameterState()
    for key, value in {
        "glide_start": -19, "glide_end": 17, "glide_direction": 2.8,
        "glide_rate": 99, "glide_curve": -0.7, "glide_quantize": 3.4,
        "glide_deviation": 5, "glide_overlap": 0.72,
        "glide_stereo_phase": 0.63,
    }.items():
        if not state.set_bridge_value((0, 2), 3, key, value):
            raise SystemExit(f"GLIDE persistence rejected {key}")
    values = state.bridge_values((0, 2), 3)
    if (values["glide_direction"] != 3 or values["glide_quantize"] != 3
            or values["glide_rate"] != 4):
        raise SystemExit(f"GLIDE discrete/rate bounds failed: {values}")
    restored = EffectParameterState(state.to_dict()).bridge_values((0, 2), 3)
    if restored != values:
        raise SystemExit("GLIDE topology did not survive namespaced persistence")

    if not required.issubset(PARAM_KEYS) or not required.issubset(PARAM_SPECS):
        raise SystemExit("GLIDE controls are missing from Motion state")
    motion_labels = {
        "GLIDE START", "GLIDE END", "GLIDE DIRECTION", "GLIDE RATE",
        "GLIDE CURVE", "GLIDE QUANTIZE", "GLIDE DEVIATION",
        "GLIDE OVERLAP", "GLIDE STEREO",
    }
    if not motion_labels.issubset(ROUTE_TARGETS):
        raise SystemExit("GLIDE controls are not available to Motion routing")
    midi_keys = {destination[0] for destination in midi_destinations_for_effect((0, 2))}
    if not {parameter.key for parameter in parameters}.issubset(midi_keys):
        raise SystemExit("GLIDE controls are not exposed to MIDI learn")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    control = (ROOT / "pt-glide-control.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-microloop.pd").read_text(encoding="utf-8")
    for key in required:
        if f"pc-{key.replace('_', '-')}" not in bridge:
            raise SystemExit(f"Pd UI bridge is missing {key}")
    for token in (
        "line 0 10", "pc-glide-pitch-message-l", "pc-glide-pitch-message-r",
        "pc-glide-repeat-message", "max(40", "min(4000", "pc-glide-curve",
        "pc-glide-quantize", "pc-glide-deviation", "pc-glide-stereo-phase",
    ):
        if token not in control:
            raise SystemExit(f"GLIDE control topology is missing {token}")
    if "pt-glide-control" not in engine:
        raise SystemExit("Micro Loop does not instantiate editable GLIDE")

    print("Editable GLIDE topology/integration test passed")


if __name__ == "__main__":
    main()
