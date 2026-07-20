#!/usr/bin/env python3
"""Contract tests for reusable ARP pattern state, persistence, and Pd wiring."""

from __future__ import annotations

import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_steps import (  # noqa: E402
    ARP_DIRECTION_NAMES,
    ARP_SCALE_NAMES,
    DEFAULT_USER_NOTES,
    StepPatternState,
    decode_step,
    encode_step,
    normalize_arp_pattern,
)
from pocketcosm_ui_shell import (  # noqa: E402
    arp_note_controls,
    arp_pattern_controls,
    arp_step_controls,
    validate_touch_geometry,
)


def main():
    pattern = StepPatternState()
    pattern.set_step(3, note=7, enabled=False, probability=0.37,
                     accent=True, ratchet=4)
    decoded = decode_step(encode_step(pattern.steps[3]))
    if decoded != {
        "note": 7, "enabled": False, "probability": 0.37,
        "accent": True, "ratchet": 4,
    }:
        raise SystemExit(f"step transport did not round-trip: {decoded}")

    pattern.set_user_note_count(4)
    pattern.set_user_note(2, -99)
    pattern.set_seed(999999)
    pattern.toggle_onset_reset()
    document = pattern.to_dict()
    if (len(document["steps"]) != 16 or len(document["user_notes"]) != 4
            or document["user_notes"][2] != -24 or document["seed"] != 65535
            or not document["onset_reset"]):
        raise SystemExit("ARP pattern bounds or global construction state failed")
    malformed = normalize_arp_pattern({
        "version": 1, "steps": [{"probability": float("nan"), "ratchet": 99}],
        "user_notes": "bad", "seed": "bad",
    })
    if (len(malformed["steps"]) != 16 or malformed["steps"][0]["probability"] != 1
            or malformed["steps"][0]["ratchet"] != 4
            or tuple(malformed["user_notes"]) != DEFAULT_USER_NOTES):
        raise SystemExit("malformed ARP pattern was not normalized safely")

    state = EffectParameterState()
    state.set_pattern((2, 2), 1, document)
    state.set_pattern((2, 2), 2, StepPatternState().to_dict())
    restored = EffectParameterState(state.to_dict())
    if restored.pattern((2, 2), 1) != document:
        raise SystemExit("ARP pattern did not survive effect persistence")
    if restored.effect_dict((2, 2), 1)["effects"]["arp"]["patterns"]["1"] != document:
        raise SystemExit("variation-scoped ARP export lost its pattern")
    if restored.pattern((2, 1), 1) is not None:
        raise SystemExit("ARP pattern leaked into another effect")

    bridges = StepPatternState(document).bridge_values()
    if (len([key for key in bridges if key.startswith("arp_step_")]) != 16
            or len([key for key in bridges if key.startswith("arp_note_")
                    and key != "arp_note_count"]) != 8
            or bridges["arp_note_count"] != 4
            or bridges["arp_onset_reset"] != 1):
        raise SystemExit("ARP pattern bridge is incomplete")

    required = {
        "scale", "octave_range", "direction", "pattern_length", "gate",
        "swing", "voice_mix",
    }
    if not required.issubset({parameter.name for parameter in schema_for((2, 2))}):
        raise SystemExit("ARP scalar schema is incomplete")
    scale = next(parameter for parameter in schema_for((2, 2)) if parameter.name == "scale")
    if scale.clamp(2.8) != 3:
        raise SystemExit("discrete ARP choices can persist an invalid fractional state")
    if len(ARP_SCALE_NAMES) != 7 or len(ARP_DIRECTION_NAMES) != 5:
        raise SystemExit("ARP musical choice sets are incomplete")

    for controls in (arp_pattern_controls(), arp_step_controls(), arp_note_controls()):
        failures = validate_touch_geometry(controls)
        if failures:
            raise SystemExit(f"ARP editor has unsafe touch geometry: {failures}")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    sequencer = (ROOT / "pt-arp-sequencer.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-arp.pd").read_text(encoding="utf-8")
    for receiver in (
        "pc-arp-gate", "pc-arp-voice-mix", "pc-arp-length", "pc-arp-swing",
        "pc-arp-octaves", "pc-arp-scale", "pc-arp-direction", "pc-arp-seed",
        "pc-arp-onset-reset", "pc-arp-step-15", "pc-arp-note-7",
    ):
        if receiver not in bridge:
            raise SystemExit(f"UI bridge is missing {receiver}")
    for token in (
        "tabread pc-arp-pattern", "random 100", "pc-arp-gate-envelope",
        "tabread pc-arp-user-notes", "pc-arp-onset-reset", "pipe f 0",
    ):
        if token not in sequencer:
            raise SystemExit(f"ARP sequencer is missing {token}")
    if "pc-arp-voice-mix" not in engine or "vline~" not in engine:
        raise SystemExit("ARP audio path lacks a smoothed dedicated voice/gate stage")

    print("Reusable ARP pattern/state/DSP contract test passed")


if __name__ == "__main__":
    main()
