#!/usr/bin/env python3
"""Validate the editable WARP topology, routing, and safety contracts."""

from __future__ import annotations

import importlib.util
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_midi import midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import PARAM_KEYS, PARAM_SPECS  # noqa: E402


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    required = {
        "warp_pitch_interval", "warp_pitch_depth", "warp_delay_min",
        "warp_delay_max", "warp_mod_rate", "warp_mod_depth",
        "warp_mod_waveform", "warp_resonance", "warp_stereo_phase",
        "warp_width", "warp_damping", "warp_drive", "warp_wow",
        "warp_flutter", "warp_makeup",
    }
    parameters = schema_for((3, 1))
    bridges = {parameter.bridge_key for parameter in parameters}
    if not required.issubset(bridges):
        raise SystemExit(f"WARP schema is incomplete: {sorted(required - bridges)}")
    for group in {parameter.group for parameter in parameters}:
        count = len([parameter for parameter in parameters if parameter.group == group])
        if count > 4:
            raise SystemExit(f"WARP {group} exceeds touch page capacity: {count}")

    state = EffectParameterState()
    for key, value in {
        "warp_pitch_interval": -99, "warp_pitch_depth": 2,
        "warp_delay_min": 450, "warp_delay_max": 120,
        "warp_mod_rate": 3.7, "warp_mod_depth": 0.84,
        "warp_mod_waveform": 2.6, "warp_resonance": 0.91,
        "warp_stereo_phase": 0.47, "warp_width": 0.92,
        "warp_damping": 0.73, "warp_drive": 0.64,
        "warp_wow": 0.55, "warp_flutter": 0.42, "warp_makeup": 1.4,
    }.items():
        if not state.set_bridge_value((3, 1), 2, key, value):
            raise SystemExit(f"WARP persistence rejected {key}")
    restored = EffectParameterState(state.to_dict())
    values = restored.bridge_values((3, 1), 2)
    if values["warp_pitch_interval"] != -24 or values["warp_pitch_depth"] != 1:
        raise SystemExit("WARP pitch controls were not bounded")
    if values["warp_mod_waveform"] != 3:
        raise SystemExit("WARP waveform did not persist as a discrete topology")
    if values["warp_delay_min"] != 450 or values["warp_delay_max"] != 120:
        raise SystemExit("WARP delay endpoints did not persist independently")
    if not required.issubset(PARAM_KEYS) or not required.issubset(PARAM_SPECS):
        raise SystemExit("WARP controls are missing from Motion")
    midi = {destination[0] for destination in midi_destinations_for_effect((3, 1))}
    if not {parameter.key for parameter in parameters}.issubset(midi):
        raise SystemExit("WARP controls are missing from effect-aware MIDI learn")

    ui = load_ui()
    signatures = {
        tuple(macro[key] for key in sorted(required))
        for macro in ui.MULTIDELAY_VARIATION_MACROS[1]
    }
    if len(signatures) != 4:
        raise SystemExit("WARP factory behaviours are not four authored topologies")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for key in required:
        receiver = f"pc-{key.replace('_', '-')}"
        if receiver not in bridge:
            raise SystemExit(f"WARP bridge is missing {receiver}")
    for connection in (
        "#X connect 341 35 377 0;",
        "#X connect 377 15 393 0;",
        "#X connect 393 8 166 0;",
    ):
        if connection not in bridge:
            raise SystemExit(f"WARP bridge chain is broken: {connection}")

    voice = (ROOT / "pt-warp-voice.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-warp-engine.pd").read_text(encoding="utf-8")
    multidelay = (ROOT / "pt-multidelay.pd").read_text(encoding="utf-8")
    for token in (
        "pc-warp-delay-min", "pc-warp-delay-max", "pc-warp-mod-rate",
        "pc-warp-mod-depth", "pc-warp-mod-waveform", "pc-warp-stereo-phase",
        "pc-warp-wow", "pc-warp-flutter", "pc-warp-pitch-interval",
        "pc-warp-pitch-depth", "phasor~", "wrap~", "cos~",
        "expr~ if", "vd~ pc-warp-delay-$1",
    ):
        if token not in voice.replace("\\$1", "$1"):
            raise SystemExit(f"WARP voice is missing {token}")
    for token in (
        "pt-warp-voice l 0", "pt-warp-voice r 1", "pc-warp-resonance",
        "pc-warp-damping", "pc-warp-drive", "pc-warp-width",
        "pc-warp-makeup", "clip 0 0.97", "* 0.78",
        "s~ pc-warp-feedback-l", "s~ pc-warp-feedback-r", "expr~ tanh",
    ):
        if token not in engine:
            raise SystemExit(f"WARP engine is missing {token}")
    if engine.index("s~ pc-warp-feedback-l") > engine.index("r pc-warp-makeup"):
        raise SystemExit("WARP output makeup leaked into the regeneration loop")
    for token in ("pt-warp-engine", "== 0", "== 1", "== 2"):
        if token not in multidelay:
            raise SystemExit(f"WARP/PATTERN/legacy topology isolation lost {token}")

    print("Deep editable WARP topology/integration test passed")


if __name__ == "__main__":
    main()
