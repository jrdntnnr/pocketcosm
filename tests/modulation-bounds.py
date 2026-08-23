#!/usr/bin/env python3
"""Exhaust every Motion/MIDI destination at hostile endpoint values."""

from __future__ import annotations

import math
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EFFECT_SCHEMAS  # noqa: E402
from pocketcosm_midi import MidiMappingEngine, midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import (  # noqa: E402
    PARAM_SPECS,
    ROUTE_TARGETS,
    TARGET_PARAMETER_KEYS,
    MotionEngine,
    motion_parameter_specs_for_effect,
    motion_targets_for_effect,
    parameter_default,
)


XY_SPEC = (
    ("SHAPE", ("grain", 40.0, 1000.0, "log")),
    ("ACTIVITY", ("density", 0.0, 1.0, "lin")),
)


def base_state():
    return {key: parameter_default(key) for key in PARAM_SPECS}


def main():
    for identity, parameters in EFFECT_SCHEMAS.items():
        safe_keys = {p.bridge_key for p in parameters if p.modulation_safe}
        targets = motion_targets_for_effect(identity)
        target_keys = {TARGET_PARAMETER_KEYS[target] for target in targets}
        if target_keys != safe_keys:
            raise SystemExit(
                f"{identity} modulation metadata is not truthful: "
                f"missing={sorted(safe_keys - target_keys)} extra={sorted(target_keys - safe_keys)}"
            )
        specs = motion_parameter_specs_for_effect(identity)
        if set(specs) != safe_keys:
            raise SystemExit(f"{identity} Motion bounds differ from safe schema controls")

        # Every advertised Motion target must remain finite and inside the
        # active effect's own (often narrower) range after repeated smoothing.
        for target in targets:
            key = TARGET_PARAMETER_KEYS[target]
            low, high, _curve = specs[key]
            for depth in (-1000.0, 1000.0):
                engine = MotionEngine()
                engine.routes[0] = {
                    "source": 1,
                    "target": ROUTE_TARGETS.index(target),
                    "depth": depth,
                }
                values = base_state()
                values[key] = low if depth > 0 else high
                for step in range(40):
                    values = engine.tick(
                        step * 0.25, values, 999999, 999999, XY_SPEC, specs
                    )
                    value = values[key]
                    if not math.isfinite(value) or not low <= value <= high:
                        raise SystemExit(
                            f"{identity} {target} escaped {low}..{high}: {value}"
                        )

        # MIDI endpoint values must map exactly to each destination's declared
        # range; schema clamping must also snap selector/count destinations.
        by_key = {parameter.key: parameter for parameter in parameters}
        destinations = {
            item[0]: item for item in midi_destinations_for_effect(identity)
            if item[0] in by_key
        }
        if set(destinations) != set(by_key):
            raise SystemExit(f"{identity} MIDI page does not cover every visible control")
        for number, key in enumerate(destinations):
            parameter = by_key[key]
            engine = MidiMappingEngine([{
                "event_type": "cc", "number": number % 128, "channel": 1,
                "target": key, "mode": "absolute", "low": -999,
                "high": 999, "invert": False,
            }])
            for midi_value, expected in ((0, parameter.low), (127, parameter.high)):
                output = engine.handle(
                    "cc", number % 128, midi_value, 1, {key: parameter.default}
                )
                if len(output) != 1:
                    raise SystemExit(f"{key} MIDI endpoint emitted {output}")
                actual = parameter.clamp(output[0][2])
                expected = parameter.clamp(expected)
                if not math.isfinite(actual) or abs(actual - expected) > 1e-7:
                    raise SystemExit(
                        f"{key} MIDI endpoint escaped {parameter.low}..{parameter.high}: {actual}"
                    )

    # Explicitly guard the historically dangerous global domains too.
    for key in ("feedback", "delay", "pitch", "density"):
        low, high, _curve = PARAM_SPECS[key]
        if not low <= parameter_default(key) <= high:
            raise SystemExit(f"{key} default is outside its hard safety domain")

    print("Bounded Motion and MIDI extreme validation passed")


if __name__ == "__main__":
    main()
