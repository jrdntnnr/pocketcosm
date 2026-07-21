#!/usr/bin/env python3
"""Validate CONSTELLATION's authored rate and real read-direction topology."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402


def require(source, token, meaning):
    if token not in source:
        raise AssertionError(f"CONSTELLATION lacks {meaning}: {token}")


def main():
    constellation = schema_for((1, 2))
    hero = {parameter.bridge_key: parameter for parameter in constellation
            if parameter.group == "HERO"}
    if set(hero) != {
        "constellation_particle_rate", "constellation_reverse_chance",
    }:
        raise AssertionError(f"CONSTELLATION Hero page is incomplete: {set(hero)}")
    if (hero["constellation_particle_rate"].default != 1
            or hero["constellation_reverse_chance"].default != 0.5):
        raise AssertionError("CONSTELLATION defaults no longer preserve the existing field")

    state = EffectParameterState()
    state.capture((1, 2), 3, {
        "constellation_particle_rate": 99,
        "constellation_reverse_chance": -4,
    })
    if state.bridge_values((1, 2), 3) != {
        "constellation_particle_rate": 4,
        "constellation_reverse_chance": 0,
    }:
        raise AssertionError("CONSTELLATION Hero controls do not clamp/persist")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for receiver in (
        "pc-constellation-particle-rate", "pc-constellation-reverse-chance",
    ):
        require(bridge, f"s {receiver};", f"UI bridge for {receiver}")

    direction = (ROOT / "pt-constellation-direction.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-constellation-reverse-chance;", "r pc-effect-variation;",
        "r pc-ambient-profile;", r"if($f3==0\,1",
        r"if($f3==1\,-1", r"fmod($f1\,2)<1",
        r"fmod(abs(($f1*0.618033)+($f5*11.73))\,1)<$f2",
    ):
        require(direction, token, "FORWARD/REVERSE/ALTERNATE/RANDOM direction")

    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    for token in (
        "pt-constellation-direction;", "r pc-constellation-particle-rate;",
        "clip 0.25 4;", r"if($f2==2\,1/max(0.25\,$f4)\,1)",
        r"if(($f3==2)&&($f5==3)\,0.55",
        "connect 12 1 69 0;", "connect 69 0 39 1;",
        "connect 64 0 31 4;",
    ):
        require(scheduler, token, "rate/direction event scheduling")

    voice = (ROOT / "pt-ambient-voice.pd").read_text(encoding="utf-8")
    for token in (
        r"1-($f3*$f4)", "r pc-ambient-history-ms;",
        "connect 1 1 25 3;", "connect 43 0 25 4;",
    ):
        require(voice, token, "bounded signed reservoir playback")

    print("CONSTELLATION hero-depth test passed")


if __name__ == "__main__":
    main()
