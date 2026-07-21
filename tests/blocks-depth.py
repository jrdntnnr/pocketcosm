#!/usr/bin/env python3
"""Validate authored BLOCKS rhythm, articulation, and repeat topology."""

from __future__ import annotations

import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_midi import midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import PARAM_KEYS, PARAM_SPECS  # noqa: E402
from pocketcosm_steps import MaskPatternState  # noqa: E402


def main():
    required = {
        "blocks_length", "blocks_size_jitter", "blocks_gate_attack",
        "blocks_gate_release", "blocks_stereo_offset", "blocks_reverse_chance",
        "blocks_pitch_chance", "blocks_pitch_range", "blocks_swing",
        "blocks_repeat_count", "blocks_repeat_spacing", "blocks_repeat_decay",
    }
    parameters = schema_for((2, 0))
    bridges = {parameter.bridge_key for parameter in parameters}
    if not required.issubset(bridges):
        raise SystemExit(f"BLOCKS schema is incomplete: {sorted(required - bridges)}")
    if "feedback" in {parameter.bridge_key for parameter in parameters}:
        raise SystemExit("BLOCKS still aliases repeat count/spacing/decay to feedback")
    for group in {parameter.group for parameter in parameters}:
        if len([parameter for parameter in parameters if parameter.group == group]) > 4:
            raise SystemExit(f"BLOCKS {group} exceeds touch page capacity")

    state = EffectParameterState()
    for key, value in {
        "blocks_length": 9.7, "blocks_size_jitter": 0.7,
        "blocks_gate_attack": 14, "blocks_gate_release": 180,
        "blocks_stereo_offset": 0.42, "blocks_reverse_chance": 0.33,
        "blocks_pitch_chance": 0.61, "blocks_pitch_range": 19,
        "blocks_swing": 0.24, "blocks_repeat_count": 6.8,
        "blocks_repeat_spacing": 115, "blocks_repeat_decay": 0.72,
    }.items():
        if not state.set_bridge_value((2, 0), 1, key, value):
            raise SystemExit(f"BLOCKS persistence rejected {key}")
    mask = MaskPatternState()
    mask.transform("even")
    state.set_pattern((2, 0), 1, mask.to_dict())
    restored = EffectParameterState(state.to_dict())
    values = restored.bridge_values((2, 0), 1)
    if values["blocks_length"] != 10 or values["blocks_repeat_count"] != 7:
        raise SystemExit("BLOCKS discrete controls were not bounded")
    if restored.pattern((2, 0), 1) != mask.to_dict():
        raise SystemExit("BLOCKS mask did not survive persistence")
    if not required.issubset(PARAM_KEYS) or not required.issubset(PARAM_SPECS):
        raise SystemExit("BLOCKS controls are missing from Motion")
    midi = {destination[0] for destination in midi_destinations_for_effect((2, 0))}
    if not {parameter.key for parameter in parameters}.issubset(midi):
        raise SystemExit("BLOCKS controls are missing from MIDI learn")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    control = (ROOT / "pt-blocks-control.pd").read_text(encoding="utf-8")
    voice = (ROOT / "pt-blocks-voice.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-glitch.pd").read_text(encoding="utf-8")
    for key in required:
        if f"pc-{key.replace('_', '-')}" not in bridge:
            raise SystemExit(f"BLOCKS bridge is missing {key}")
    for token in (
        "tabread pc-blocks-mask", "pc-blocks-length", "pc-blocks-swing",
        "pc-blocks-size-jitter", "pc-blocks-stereo-offset", "pipe f 0",
    ):
        if token not in control:
            raise SystemExit(f"BLOCKS scheduler is missing {token}")
    for token in (
        "pc-blocks-repeat-count", "pc-blocks-repeat-spacing",
        "pc-blocks-repeat-decay", "pc-blocks-reverse-chance",
        "pc-blocks-pitch-chance", "pc-blocks-pitch-range",
        "pc-blocks-gate-attack", "pc-blocks-gate-release", "vline~",
    ):
        if token not in voice:
            raise SystemExit(f"BLOCKS voice is missing {token}")
    for token in ("pt-blocks-control", "pt-blocks-voice", "pt-blocks-gate"):
        if token not in engine:
            raise SystemExit(f"Glitch engine is missing {token}")

    print("Authored BLOCKS topology/integration test passed")


if __name__ == "__main__":
    main()
