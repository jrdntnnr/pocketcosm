#!/usr/bin/env python3
"""Validate the editable, bounded Ambient Core pitch system."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import (  # noqa: E402
    EffectParameterState,
    default_bridge_values,
    schema_for,
)


EXPECTED_SETS = {(1, 0): 3, (1, 1): 4, (1, 2): 0, (0, 0): 1}
PITCH_KEYS = {
    "ambient_pitch_set", "ambient_pitch_probability",
    "ambient_harmonic_level", "ambient_pitch_range",
}


def require(text, token, label):
    if token not in text:
        raise AssertionError(f"{label} is missing: {token}")


def main():
    for identity, expected_set in EXPECTED_SETS.items():
        pitch_page = [parameter for parameter in schema_for(identity)
                      if parameter.group == "PITCH"]
        if len(pitch_page) != 4:
            raise AssertionError(f"{identity} does not have a four-control Pitch page")
        defaults = default_bridge_values(identity)
        if defaults["ambient_pitch_set"] != expected_set:
            raise AssertionError(f"{identity} lost its established pitch identity")
        if not PITCH_KEYS.issubset(defaults):
            raise AssertionError(f"{identity} lacks deterministic pitch defaults")

    state = EffectParameterState()
    state.capture((1, 1), 3, {
        "ambient_pitch_set": 99,
        "ambient_pitch_probability": -2,
        "ambient_harmonic_level": 0.63,
        "ambient_pitch_range": 1.6,
    })
    values = state.bridge_values((1, 1), 3)
    if values != {
        "ambient_pitch_set": 4,
        "ambient_pitch_probability": 0,
        "ambient_harmonic_level": 0.63,
        "ambient_pitch_range": 2,
    }:
        raise AssertionError(f"pitch state did not clamp/round-trip: {values}")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for key in PITCH_KEYS:
        require(bridge, f"s pc-{key.replace('_', '-')};", "pitch UI bridge")

    voice = (ROOT / "pt-ambient-voice.pd").read_text(encoding="utf-8")
    require(voice, "r pc-ambient-pitch-probability;", "voice probability")
    require(voice, "r pc-ambient-pitch-range;", "voice range")
    require(voice, "floor($f2*17.17)", "deterministic pitch probability")
    require(voice, "log(max($f1\\,0.5))/log(2)", "bounded pitch ratio")

    shimmer = (ROOT / "pt-ambient-shimmer.pd").read_text(encoding="utf-8")
    require(shimmer, "r pc-ambient-harmonic-level;", "harmonic level")
    if shimmer.count("pt-ambient-pitch-interval;") != 2:
        raise AssertionError("both shimmer channels do not obey pitch range")
    interval = (ROOT / "pt-ambient-pitch-interval.pd").read_text(encoding="utf-8")
    require(interval, "r pc-ambient-pitch-range;", "interval range")
    require(interval, "if($f2<1.5\\,7\\,12)", "safe fifth/octave limits")

    print("Ambient editable pitch-system test passed")


if __name__ == "__main__":
    main()
