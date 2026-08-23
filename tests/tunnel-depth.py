#!/usr/bin/env python3
"""Validate TUNNEL's editable cycle, descent, and resonant topology."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402


def require(source, token, meaning):
    if token not in source:
        raise AssertionError(f"TUNNEL lacks {meaning}: {token}")


def main():
    tunnel = schema_for((1, 1))
    hero = {parameter.bridge_key: parameter for parameter in tunnel
            if parameter.group == "HERO"}
    expected = {
        "tunnel_cycle_period", "tunnel_scan_direction",
        "tunnel_descent_interval", "tunnel_resonance",
    }
    if set(hero) != expected:
        raise AssertionError(f"TUNNEL Hero page is incomplete: {set(hero)}")
    defaults = {key: parameter.default for key, parameter in hero.items()}
    if defaults != {
        "tunnel_cycle_period": 12000,
        "tunnel_scan_direction": -1,
        "tunnel_descent_interval": -12,
        "tunnel_resonance": 0.45,
    }:
        raise AssertionError(f"TUNNEL defaults changed unexpectedly: {defaults}")

    state = EffectParameterState()
    state.capture((1, 1), 2, {
        "tunnel_cycle_period": 99,
        "tunnel_scan_direction": 5,
        "tunnel_descent_interval": -99,
        "tunnel_resonance": 9,
    })
    if state.bridge_values((1, 1), 2) != {
        "tunnel_cycle_period": 2000,
        "tunnel_scan_direction": 1,
        "tunnel_descent_interval": -24,
        "tunnel_resonance": 1,
    }:
        raise AssertionError("TUNNEL Hero controls do not clamp/persist independently")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for receiver in (
        "pc-tunnel-cycle-period", "pc-tunnel-scan-direction",
        "pc-tunnel-descent-interval", "pc-tunnel-resonance",
    ):
        require(bridge, f"s {receiver};", f"UI bridge for {receiver}")

    cycle = (ROOT / "pt-tunnel-cycle.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-tunnel-cycle-period;", "clip 2000 30000;",
        "s pc-tunnel-cycle;", r"50/max(2000\,$f2)",
    ):
        require(cycle, token, "editable cycle generator")

    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    for token in (
        "pt-tunnel-cycle;", "r pc-tunnel-cycle;",
        "r pc-tunnel-scan-direction;", r"if($f4==1\,",
        r"if($f10==1\,-abs($f7)", r"if($f6<0.5\,-1\,1)",
        r"$f7*0.04", r"$f7*0.85",
        "connect 64 0 37 9;",
    ):
        require(scheduler, token, "Behaviour-aware cyclic read scan")

    harmonics = (ROOT / "pt-tunnel-harmonics.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-tunnel-descent-interval;", "clip -24 0;",
        "r pc-effect-variation;", "r pc-ambient-profile;",
        r"if($f2==2\,max(-24\,$f1*2)",
    ):
        require(harmonics, token, "Behaviour-aware descent topology")
    shimmer = (ROOT / "pt-ambient-shimmer.pd").read_text(encoding="utf-8")
    require(shimmer, "pt-tunnel-harmonics;", "active shimmer descent path")

    resonator = (ROOT / "pt-tunnel-resonator.pd").read_text(encoding="utf-8")
    for token in (
        "r pc-tunnel-resonance;", "r pc-ambient-profile;", "bp~ 260 2;",
        r"1-(0.28*$f1)", "* 0.28;", r"120+(520*$f1)",
    ):
        require(resonator, token, "bounded moving resonator")
    feedback = (ROOT / "pt-ambient-feedback-topology.pd").read_text(encoding="utf-8")
    require(feedback, "pt-tunnel-resonator;", "feedback-loop resonator insertion")

    print("TUNNEL hero-depth test passed")


if __name__ == "__main__":
    main()
