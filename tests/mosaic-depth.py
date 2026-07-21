#!/usr/bin/env python3
"""Validate MOSAIC's fragment construction and four active-core topologies."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402


def require(source, token, meaning):
    if token not in source:
        raise AssertionError(f"MOSAIC lacks {meaning}: {token}")


def main():
    mosaic = schema_for((0, 0))
    hero = {parameter.bridge_key: parameter for parameter in mosaic
            if parameter.group == "HERO"}
    if set(hero) != {
        "mosaic_fragment_size", "mosaic_position_jitter", "mosaic_reverse_chance",
    }:
        raise AssertionError(f"MOSAIC Hero page is incomplete: {set(hero)}")
    if {key: parameter.default for key, parameter in hero.items()} != {
        "mosaic_fragment_size": 1800,
        "mosaic_position_jitter": 1,
        "mosaic_reverse_chance": 0,
    }:
        raise AssertionError("MOSAIC defaults no longer preserve the established field")

    bridges = {parameter.bridge_key for parameter in mosaic}
    for required in (
        "ambient_time", "mosaic_fragment_size", "mosaic_position_jitter",
        "ambient_evolution", "ambient_regenerate", "ambient_pitch_set",
        "ambient_voice_count", "mosaic_reverse_chance", "ambient_width",
    ):
        if required not in bridges:
            raise AssertionError(f"MOSAIC construction is missing {required}")
    if "bpm" in bridges:
        raise AssertionError("MOSAIC still displays inactive Tempo")

    state = EffectParameterState()
    state.capture((0, 0), 3, {
        "mosaic_fragment_size": 99999,
        "mosaic_position_jitter": -2,
        "mosaic_reverse_chance": 3,
    })
    if state.bridge_values((0, 0), 3) != {
        "mosaic_fragment_size": 6000,
        "mosaic_position_jitter": 0.2,
        "mosaic_reverse_chance": 1,
    }:
        raise AssertionError("MOSAIC Hero controls do not clamp/persist")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for receiver in (
        "pc-mosaic-fragment-size", "pc-mosaic-position-jitter",
        "pc-mosaic-reverse-chance",
    ):
        require(bridge, f"s {receiver};", f"UI bridge for {receiver}")

    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-mosaic-position-jitter;", "clip 0.2 1;", "r pc-mosaic-fragment-size;",
        "clip 120 6000;", r"$f5/1800",
        r"$f3*18000*$f9", r"sqrt(1800/max(120\,$f6))",
        "connect 64 0 37 9;", "connect 75 0 31 5;",
    ):
        require(scheduler, token, "fragment size/jitter scheduling")

    direction = (ROOT / "pt-ambient-read-direction.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-mosaic-reverse-chance;", r"if($f4==3\,",
        r"if($f3==0\,0.35", r"if($f3==1\,0.55",
        r"if($f3==2\,0.45",
    ):
        require(direction, token, "Behaviour-weighted reverse topology")

    harmonics = (ROOT / "pt-mosaic-harmonics.pd").read_text(encoding="utf-8")
    for token in (
        "7 -5 0.2;", "12 -12 0.55;", "7 -7 0.4;", "5 -12 0.28;",
        "r pc-effect-variation;", "r pc-ambient-profile;",
    ):
        require(harmonics, token, "SHARDS/OCTAVES/FIFTHS/DRIFT pitch topology")
    shimmer = (ROOT / "pt-ambient-shimmer.pd").read_text(encoding="utf-8")
    require(shimmer, "pt-mosaic-harmonics;", "active shimmer path")

    print("MOSAIC hero-depth test passed")


if __name__ == "__main__":
    main()
