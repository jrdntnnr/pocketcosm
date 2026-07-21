#!/usr/bin/env python3
"""Validate the versioned namespaced effect parameter foundation."""

import math
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import (  # noqa: E402
    EFFECT_IDENTITIES,
    EFFECT_PARAMETER_VERSION,
    EFFECT_SCHEMAS,
    EFFECT_STORAGE_SCHEMAS,
    EffectParameterState,
    normalize_effect_document,
    schema_for,
)


def main():
    if set(EFFECT_SCHEMAS) != set(EFFECT_IDENTITIES):
        raise SystemExit("schema does not cover all eleven canonical effects")

    all_keys = []
    for identity, parameters in EFFECT_SCHEMAS.items():
        if not parameters:
            raise SystemExit(f"effect {identity} has no parameters")
        for parameter in parameters:
            all_keys.append(parameter.key)
            if (not parameter.key.startswith(f"{parameter.effect}.")
                    or parameter.low >= parameter.high
                    or parameter.curve not in ("lin", "log")
                    or parameter.group not in (
                        "CORE", "RHYTHM", "CHARACTER", "SHARED", "PITCH", "HERO"
                    )
                    or not parameter.low <= parameter.default <= parameter.high
                    or not parameter.receivers):
                raise SystemExit(f"invalid schema parameter: {parameter}")
            for receiver in parameter.receivers:
                if not (ROOT / receiver).is_file():
                    raise SystemExit(
                        f"{parameter.key} declares missing DSP consumer {receiver}"
                    )
    if len(all_keys) != len(set(all_keys)):
        raise SystemExit("effect parameter keys are not globally namespaced")
    expected_legacy = {
        "grain", "delay", "bpm", "pitch", "pitchmix", "texture",
        "density", "onset", "tone", "feedback", "space", "mix",
        "ambient_time", "ambient_evolution", "ambient_regenerate",
    }
    for identity, parameters in EFFECT_STORAGE_SCHEMAS.items():
        if not expected_legacy.issubset(
                {parameter.bridge_key for parameter in parameters}):
            raise SystemExit(f"effect {identity} does not preserve its complete sound base")
        if any(not parameter.visible and parameter.key in all_keys for parameter in parameters):
            raise SystemExit("hidden compatibility state leaked into the editor schema")

    arp = (2, 2)
    state = EffectParameterState()
    captured = state.capture(arp, 2, {
        "grain": 120,
        "bpm": 126,
        "pitch": -5,
        "pitchmix": 0.4,
        "delay": 480,
        "texture": 0.55,
        "density": 0.7,
        "onset": 0.5,
        "feedback": 0.6,
        "tone": 98,
        "space": 0.5,
        "mix": 0.9,
        "ambient_time": 0.2,
        "ambient_evolution": 0.4,
        "ambient_regenerate": 0.6,
        "unknown": 999,
    })
    if "arp.note_length" not in captured or "unknown" in captured:
        raise SystemExit("legacy controls did not migrate into namespaced ARP values")
    if state.bridge_values(arp, 2)["grain"] != 120:
        raise SystemExit("namespaced ARP value did not map back to its Pd bridge")
    if set(state.bridge_values(arp, 2)) != expected_legacy:
        raise SystemExit("effect capture did not retain hidden compatibility controls")
    if state.has(arp, 1) or not state.has(arp, 2):
        raise SystemExit("effect behaviours did not retain independent state")

    state.set_bridge_value(arp, 2, "grain", 9999)
    if state.bridge_values(arp, 2)["grain"] != 350:
        raise SystemExit("effect parameter was not range-clamped")

    document = state.to_dict()
    if document["version"] != EFFECT_PARAMETER_VERSION:
        raise SystemExit("effect parameter document lacks a version")
    document["effects"]["arp"]["variations"]["2"]["arp.note_length"] = math.nan
    document["effects"]["unknown"] = {"variations": {"0": {"bad": 1}}}
    document["effects"]["arp"]["variations"]["2"]["bad"] = 1
    clean = normalize_effect_document(document)
    arp_values = clean["effects"]["arp"]["variations"]["2"]
    if arp_values["arp.note_length"] != 40 or "bad" in arp_values:
        raise SystemExit("invalid or non-finite effect data was not normalized")
    if "unknown" in clean["effects"]:
        raise SystemExit("unknown effect escaped normalization")

    old = normalize_effect_document({"version": 0, "effects": document["effects"]})
    if old != {"version": EFFECT_PARAMETER_VERSION, "effects": {}}:
        raise SystemExit("unsupported effect schema version was partially loaded")

    migrated = normalize_effect_document({
        "version": 1,
        "effects": {"warp": {"variations": {"2": {
            "warp.rate": 120,
            "warp.phrase_size": 320,
            "warp.event_age": 600,
            "warp.bend_shape": 0.8,
            "warp.regeneration": 0.72,
        }}}},
    })
    warp_values = migrated["effects"]["warp"]["variations"]["2"]
    for key in (
        "warp.compat_bpm", "warp.compat_grain", "warp.compat_delay",
        "warp.compat_texture", "warp.mod_rate", "warp.delay_min",
        "warp.delay_max", "warp.mod_depth", "warp.pitch_depth", "warp.wow",
        "warp.regeneration",
    ):
        if key not in warp_values:
            raise SystemExit(f"schema-v1 WARP migration lost {key}")
    if migrated["version"] != EFFECT_PARAMETER_VERSION:
        raise SystemExit("schema-v1 WARP migration did not advance the version")

    mosaic_bridges = {parameter.bridge_key for parameter in schema_for((0, 0))}
    if "bpm" in mosaic_bridges:
        raise SystemExit("MOSAIC still exposes an inactive ambient tempo control")
    arp_labels = {parameter.label for parameter in schema_for(arp)}
    if "PITCH VOICE" in arp_labels or "SOURCE PITCH LAYER" in arp_labels \
            or "ARP VOICE" not in arp_labels:
        raise SystemExit("ARP still presents the old shared source pitch path")

    print("Effect parameter schema/state test passed")


if __name__ == "__main__":
    main()
