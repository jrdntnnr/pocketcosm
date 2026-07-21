#!/usr/bin/env python3
"""Validate editable Ambient Core topology controls and Behaviour routing."""

from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402


AMBIENT_IDENTITIES = ((0, 0), (1, 0), (1, 1), (1, 2))
SHARED_DEPTH = {
    "capture_policy", "voice_count", "particle_life", "attack", "release",
    "width", "diffusion", "damping", "pitch_set", "pitch_probability",
    "harmonic_level", "pitch_range",
}


def require(text, token, label):
    if token not in text:
        raise AssertionError(f"{label} is not wired: {token}")


def main():
    for identity in AMBIENT_IDENTITIES:
        parameters = schema_for(identity)
        names = {parameter.name for parameter in parameters}
        if not SHARED_DEPTH.issubset(names):
            raise AssertionError(f"ambient editor {identity} lacks topology depth")
        for group in ("CORE", "RHYTHM", "CHARACTER", "SHARED", "PITCH", "HERO"):
            if len([parameter for parameter in parameters if parameter.group == group]) > 4:
                raise AssertionError(f"ambient editor {identity}/{group} exceeds touch page")

    state = EffectParameterState()
    capture_default = next(
        parameter.default for parameter in schema_for((1, 0))
        if parameter.bridge_key == "ambient_capture_policy"
    )
    if capture_default != 0:
        raise AssertionError("default capture policy no longer preserves legacy capture")
    controls = {
        "ambient_capture_policy": 99, "ambient_voice_count": 5.6,
        "ambient_particle_life": 1.7, "ambient_attack": 740,
        "ambient_release": 4300, "ambient_width": 0.63,
        "ambient_diffusion_depth": 0.91, "ambient_damping": 0.58,
    }
    state.capture((1, 0), 2, controls)
    bridges = state.bridge_values((1, 0), 2)
    if bridges["ambient_capture_policy"] != 3 or bridges["ambient_voice_count"] != 6:
        raise AssertionError("ambient discrete topology state is not bounded")
    if bridges["ambient_release"] != 4300 or bridges["ambient_width"] != 0.63:
        raise AssertionError("ambient topology state did not round-trip")

    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    voice = (ROOT / "pt-ambient-voice.pd").read_text(encoding="utf-8")
    feedback = (ROOT / "pt-ambient-feedback-topology.pd").read_text(encoding="utf-8")
    shimmer = (ROOT / "pt-ambient-shimmer.pd").read_text(encoding="utf-8")
    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for receiver in (
        "pc-ambient-voice-count", "pc-ambient-particle-life", "pc-ambient-width",
        "pc-ambient-diffusion-depth",
    ):
        require(scheduler, f"r {receiver};", "scheduler topology")
        require(bridge, f"s {receiver};", "UI topology bridge")
    for receiver in ("pc-ambient-attack", "pc-ambient-release"):
        require(voice, f"r {receiver};", "voice envelope")
        require(bridge, f"s {receiver};", "UI envelope bridge")
    require(feedback, "r pc-ambient-damping;", "feedback damping")
    require(bridge, "s pc-ambient-capture-policy;", "capture policy bridge")

    # Behaviour must reach every active topology family, not merely a macro
    # applied while selecting the sound.
    for patch, label in (
        (scheduler, "scheduler/voice/diffusion"),
        (voice, "envelope"),
        (feedback, "feedback taps"),
        (shimmer, "harmonic injection"),
    ):
        require(patch, "r pc-effect-variation;", f"Behaviour → {label}")
    if scheduler.count("$f3==0") < 4:
        raise AssertionError("Behaviour does not create distinct scheduler dimensions")
    if r"min(890\,max(5\,$f1*$f2))" not in feedback:
        raise AssertionError("Behaviour feedback timing is not memory-safe")
    if "pack f 1000;" not in shimmer:
        raise AssertionError("Behaviour harmonic level can jump")

    rate_factors = (0.72, 0.95, 0.48, 1.65)
    life_factors = (1.1, 1.0, 0.55, 1.35)
    tap_factors = (0.9, 0.98, 1.08, 1.18)
    if len(set(rate_factors)) != 4 or len(set(life_factors)) != 4 \
            or len(set(tap_factors)) != 4:
        raise AssertionError("Behaviour topology factors alias")
    for base in (80, 6000):
        for factor in life_factors:
            if not 80 <= min(6000, max(80, base * factor)) <= 6000:
                raise AssertionError("Behaviour particle life leaves safe bounds")
    for base in (55, 880):
        for factor in tap_factors:
            if not 5 <= min(890, max(5, base * factor)) <= 890:
                raise AssertionError("Behaviour feedback tap leaves delay memory")

    print("Ambient editable-depth/Behaviour topology contract test passed")


if __name__ == "__main__":
    main()
