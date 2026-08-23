#!/usr/bin/env python3
"""Validate shared Micro Loop memory, repeat, pitch, and stereo controls."""

from __future__ import annotations

import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_midi import midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import PARAM_KEYS, PARAM_SPECS  # noqa: E402


def main():
    required = {
        "micro_capture_position", "micro_capture_jitter",
        "micro_reverse_chance", "micro_pitch_set", "micro_repeat_count",
        "micro_repeat_decay", "micro_pan", "micro_spread",
    }
    for identity in ((0, 1), (0, 2)):
        parameters = schema_for(identity)
        bridges = {parameter.bridge_key for parameter in parameters}
        if not required.issubset(bridges):
            raise SystemExit(f"{identity} lacks shared Micro Loop controls")
        if "feedback" in {
                parameter.bridge_key for parameter in parameters if parameter.visible}:
            raise SystemExit(f"{identity} still aliases repeat count/decay to feedback")
        midi = {destination[0] for destination in midi_destinations_for_effect(identity)}
        if not {parameter.key for parameter in parameters}.issubset(midi):
            raise SystemExit(f"{identity} shared controls are missing from MIDI")

    state = EffectParameterState()
    values = {
        "micro_capture_position": 0.82, "micro_capture_jitter": 0.64,
        "micro_reverse_chance": 0.37, "micro_pitch_set": 3.7,
        "micro_repeat_count": 6.6, "micro_repeat_decay": 0.71,
        "micro_pan": -0.48, "micro_spread": 0.22,
    }
    for key, value in values.items():
        if not state.set_bridge_value((0, 1), 2, key, value):
            raise SystemExit(f"shared persistence rejected {key}")
    restored = EffectParameterState(state.to_dict()).bridge_values((0, 1), 2)
    if restored["micro_pitch_set"] != 4 or restored["micro_repeat_count"] != 7:
        raise SystemExit("shared Micro Loop discrete controls were not bounded")
    if not required.issubset(PARAM_KEYS) or not required.issubset(PARAM_SPECS):
        raise SystemExit("shared Micro Loop controls are missing from Motion")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    memory = (ROOT / "pt-micro-memory-voice.pd").read_text(encoding="utf-8")
    repeat = (ROOT / "pt-micro-repeat-control.pd").read_text(encoding="utf-8")
    stereo = (ROOT / "pt-micro-stereo.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-microloop.pd").read_text(encoding="utf-8")
    for key in required:
        if f"pc-{key.replace('_', '-')}" not in bridge:
            raise SystemExit(f"bridge is missing {key}")
    for token in (
        "vd~ pc-memory-l", "vd~ pc-memory-r", "pc-micro-capture-position",
        "pc-micro-capture-jitter", "pc-micro-reverse-chance",
        "pc-micro-pitch-set", "random 2001", "e_pitchshift",
    ):
        if token not in memory:
            raise SystemExit(f"memory voice is missing {token}")
    for token in ("pc-micro-repeat-count", "pc-micro-repeat-decay", "num", "feedback"):
        if token not in repeat:
            raise SystemExit(f"repeat controller is missing {token}")
    for token in ("pc-micro-pan", "pc-micro-spread", "line~"):
        if token not in stereo:
            raise SystemExit(f"stereo matrix is missing {token}")
    for token in (
        "pt-micro-memory-voice", "pt-micro-repeat-control", "pt-micro-stereo",
        "pc-micro-event-duration",
    ):
        if token not in engine:
            raise SystemExit(f"Micro Loop engine is missing {token}")

    print("Shared Micro Loop control/signal-path test passed")


if __name__ == "__main__":
    main()
