#!/usr/bin/env python3
"""Contract tests for Micro Loop SEQ construction and persistence."""

from __future__ import annotations

import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_steps import (  # noqa: E402
    DEFAULT_SEQ_PITCHES,
    SEQ_DIRECTION_NAMES,
    SeqPatternState,
    decode_seq_step,
    encode_seq_step,
    normalize_seq_pattern,
)
from pocketcosm_ui_shell import (  # noqa: E402
    seq_pattern_controls,
    seq_step_controls,
    validate_touch_geometry,
)


def main():
    pattern = SeqPatternState()
    pattern.set_step(3, pitch=-19, enabled=False, probability=0.37,
                     accent=True, ratchet=4)
    decoded = decode_seq_step(encode_seq_step(pattern.steps[3]))
    if decoded != {
        "pitch": -19, "enabled": False, "probability": 0.37,
        "accent": True, "ratchet": 4,
    }:
        raise SystemExit(f"SEQ step transport did not round-trip: {decoded}")

    pattern.set_step(0, pitch=999, probability=float("nan"), ratchet=99)
    pattern.set_seed(999999)
    document = pattern.to_dict()
    if (len(document["steps"]) != 16 or document["steps"][0]["pitch"] != 24
            or document["steps"][0]["probability"] != 1
            or document["steps"][0]["ratchet"] != 4
            or document["seed"] != 65535):
        raise SystemExit("SEQ bounds or construction state failed")
    malformed = normalize_seq_pattern({"version": 1, "steps": "bad", "seed": "bad"})
    if (len(malformed["steps"]) != 16
            or tuple(step["pitch"] for step in malformed["steps"]) != DEFAULT_SEQ_PITCHES):
        raise SystemExit("malformed SEQ pattern was not normalized safely")

    state = EffectParameterState()
    state.set_pattern((0, 1), 2, document)
    restored = EffectParameterState(state.to_dict())
    if restored.pattern((0, 1), 2) != document:
        raise SystemExit("SEQ pattern did not survive effect persistence")
    if restored.pattern((0, 2), 2) is not None:
        raise SystemExit("SEQ pattern leaked into GLIDE")

    bridges = SeqPatternState(document).bridge_values()
    if (len([key for key in bridges if key.startswith("seq_step_")]) != 16
            or bridges["seq_seed"] != 65535):
        raise SystemExit("SEQ pattern bridge is incomplete")
    required = {"pattern_length", "direction", "rotation", "swing"}
    if not required.issubset({parameter.name for parameter in schema_for((0, 1))}):
        raise SystemExit("SEQ scalar construction schema is incomplete")
    if len(SEQ_DIRECTION_NAMES) != 4:
        raise SystemExit("SEQ direction choices are incomplete")

    for controls in (seq_pattern_controls(), seq_step_controls()):
        failures = validate_touch_geometry(controls)
        if failures:
            raise SystemExit(f"SEQ editor has unsafe touch geometry: {failures}")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    sequencer = (ROOT / "pt-seq-sequencer.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-microloop.pd").read_text(encoding="utf-8")
    for receiver in (
        "pc-seq-length", "pc-seq-direction", "pc-seq-rotation",
        "pc-seq-swing", "pc-seq-seed", "pc-seq-step-15", "pc-seq-reset",
    ):
        if receiver not in bridge:
            raise SystemExit(f"UI bridge is missing {receiver}")
    for token in (
        "tabread pc-seq-pattern", "random 100", "pc-seq-selected-step",
        "pc-seq-accent-gain", "pc-seq-ratchet", "pipe f 0",
    ):
        if token not in sequencer:
            raise SystemExit(f"SEQ sequencer is missing {token}")
    for token in ("pt-seq-state", "pt-seq-sequencer", "pt-seq-accent"):
        if token not in engine:
            raise SystemExit(f"Micro Loop is missing authored SEQ consumer {token}")

    print("Reusable SEQ pattern/state/UI contract test passed")


if __name__ == "__main__":
    main()
