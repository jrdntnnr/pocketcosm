#!/usr/bin/env python3
"""Validate authored PATTERN taps, mask scheduling, and integration."""

from __future__ import annotations

import importlib.util
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_midi import midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import PARAM_KEYS, PARAM_SPECS  # noqa: E402
from pocketcosm_steps import MaskPatternState  # noqa: E402


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    required = {
        "pattern_left_division", "pattern_right_division", "pattern_tap_count",
        "pattern_tap_1_level", "pattern_tap_1_pan",
        "pattern_tap_2_level", "pattern_tap_2_pan",
        "pattern_tap_3_level", "pattern_tap_3_pan",
        "pattern_tap_4_level", "pattern_tap_4_pan",
        "pattern_length", "pattern_rotation", "pattern_direction",
        "pattern_swing", "pattern_diffusion", "pattern_width", "pattern_damping",
    }
    parameters = schema_for((3, 0))
    bridges = {parameter.bridge_key for parameter in parameters}
    if not required.issubset(bridges):
        raise SystemExit(f"PATTERN schema is incomplete: {sorted(required - bridges)}")
    for group in {parameter.group for parameter in parameters}:
        if len([parameter for parameter in parameters if parameter.group == group]) > 4:
            raise SystemExit(f"PATTERN {group} exceeds touch page capacity")

    state = EffectParameterState()
    for key, value in {
        "pattern_left_division": 0.333, "pattern_right_division": 1.5,
        "pattern_tap_count": 9, "pattern_tap_1_level": 0.9,
        "pattern_tap_1_pan": -0.8, "pattern_tap_2_level": 0.7,
        "pattern_tap_2_pan": 0.8, "pattern_tap_3_level": 0.5,
        "pattern_tap_3_pan": -0.2, "pattern_tap_4_level": 0.3,
        "pattern_tap_4_pan": 0.2, "pattern_length": 6.7,
        "pattern_rotation": 99, "pattern_direction": 2.6,
        "pattern_swing": 0.3, "pattern_diffusion": 0.55,
        "pattern_width": 0.88, "pattern_damping": 0.41,
    }.items():
        if not state.set_bridge_value((3, 0), 2, key, value):
            raise SystemExit(f"PATTERN persistence rejected {key}")
    mask = MaskPatternState()
    mask.transform("even")
    state.set_pattern((3, 0), 2, mask.to_dict())
    restored = EffectParameterState(state.to_dict())
    values = restored.bridge_values((3, 0), 2)
    if values["pattern_tap_count"] != 4 or values["pattern_length"] != 7:
        raise SystemExit("PATTERN discrete controls were not bounded")
    if values["pattern_rotation"] != 15 or values["pattern_direction"] != 3:
        raise SystemExit("PATTERN navigation controls were not bounded")
    if restored.pattern((3, 0), 2) != mask.to_dict():
        raise SystemExit("PATTERN mask did not survive persistence")
    if not required.issubset(PARAM_KEYS) or not required.issubset(PARAM_SPECS):
        raise SystemExit("PATTERN controls are missing from Motion")
    midi = {destination[0] for destination in midi_destinations_for_effect((3, 0))}
    if not {parameter.key for parameter in parameters}.issubset(midi):
        raise SystemExit("PATTERN controls are missing from MIDI learn")

    ui = load_ui()
    macro_signatures = {
        tuple(macro[key] for key in sorted(required))
        for macro in ui.MULTIDELAY_VARIATION_MACROS[0]
    }
    if len(macro_signatures) != 4:
        raise SystemExit("PATTERN factory behaviours do not author distinct tap topologies")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for key in required:
        if f"pc-{key.replace('_', '-')}" not in bridge:
            raise SystemExit(f"PATTERN bridge is missing {key}")
    for connection in (
        "#X connect 313 27 341 0;",
        "#X connect 341 35 377 0;",
        "#X connect 377 15 393 0;",
        "#X connect 393 8 166 0;",
        "#X connect 309 2 312 0;",
    ):
        if connection not in bridge:
            raise SystemExit(f"PATTERN bridge chain is broken: {connection}")

    control = (ROOT / "pt-pattern-control.pd").read_text(encoding="utf-8")
    tap = (ROOT / "pt-pattern-tap.pd").read_text(encoding="utf-8")
    diffusion = (ROOT / "pt-pattern-diffusion.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-pattern-engine.pd").read_text(encoding="utf-8")
    multidelay = (ROOT / "pt-multidelay.pd").read_text(encoding="utf-8")
    for token in (
        "tabread pc-pattern-mask", "pc-pattern-length", "pc-pattern-rotation",
        "pc-pattern-direction", "pc-pattern-swing", "pc-midiclock",
        "pc-pattern-event-step", "pc-pattern-reset",
    ):
        if token not in control:
            raise SystemExit(f"PATTERN scheduler is missing {token}")
    if control.count("pc-transport-start") != 1:
        raise SystemExit("PATTERN topology edits can reset shared clock phase")
    for token in (
        "pc-pattern-left-division", "pc-pattern-right-division",
        "pc-pattern-tap-count", "pc-pattern-tap-$1-level",
        "pc-pattern-tap-$1-pan", "pc-pattern-width", "pc-pattern-damping",
        "vd~ pc-pattern-delay-l", "vd~ pc-pattern-delay-r", "vline~",
    ):
        if token not in tap.replace("\\$1", "$1"):
            raise SystemExit(f"PATTERN tap voice is missing {token}")
    if "pc-pattern-diffusion" not in diffusion or "delread~" not in diffusion:
        raise SystemExit("PATTERN diffusion topology is not editable")
    for token in (
        "pt-pattern-tap 1", "pt-pattern-tap 4", "pc-feedback",
        "pc-pattern-feedback-l", "pt-pattern-diffusion",
    ):
        if token not in engine:
            raise SystemExit(f"PATTERN engine is missing {token}")
    if "pt-pattern-engine" not in multidelay or "== 0" not in multidelay:
        raise SystemExit("PATTERN engine is not isolated from WARP")

    print("Authored PATTERN stereo-tap topology/integration test passed")


if __name__ == "__main__":
    main()
