#!/usr/bin/env python3
"""Validate BLOOM's dedicated harmonic construction and Behaviour path."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402


def main():
    bloom = schema_for((1, 0))
    hero = [parameter for parameter in bloom if parameter.group == "HERO"]
    if len(hero) != 1 or hero[0].bridge_key != "bloom_harmonic_interval":
        raise AssertionError("BLOOM lacks its dedicated harmonic interval page")
    if hero[0].default != 12 or (hero[0].low, hero[0].high) != (-12, 12):
        raise AssertionError("BLOOM interval does not preserve the established octave lift")

    state = EffectParameterState()
    state.capture((1, 0), 3, {"bloom_harmonic_interval": -99})
    if state.bridge_values((1, 0), 3) != {"bloom_harmonic_interval": -12}:
        raise AssertionError("BLOOM interval does not clamp/persist independently")

    patch = (ROOT / "pt-bloom-harmonics.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-bloom-harmonic-interval;", "clip -12 12;",
        "r pc-effect-variation;", "r pc-ambient-profile;", "spigot 0;",
        r"if($f2==3\,-$f1\,$f1)",
    ):
        if token not in patch:
            raise AssertionError(f"BLOOM harmonic topology is missing: {token}")
    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    if "s pc-bloom-harmonic-interval;" not in bridge:
        raise AssertionError("BLOOM interval has no UI bridge")
    shimmer = (ROOT / "pt-ambient-shimmer.pd").read_text(encoding="utf-8")
    if "msg 20 360 0.38;" not in shimmer or "msg 80 360 1;" not in shimmer:
        raise AssertionError("MIST and BLOOM do not have distinct harmonic emphasis")
    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    if r"if($f3==0\,0.2+($f1*0.16)+($f2*0.05)" not in scheduler:
        raise AssertionError("MIST does not have a dedicated low-density voice topology")

    print("BLOOM hero-depth test passed")


if __name__ == "__main__":
    main()
