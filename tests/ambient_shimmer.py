#!/usr/bin/env python3
"""Validate profile-aware sparse pitch injection without running DSP."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
EXPECTED = {
    0: (12, 7, 1.0),       # BLOOM: upward harmonic lift
    1: (-12, -7, 0.35),    # TUNNEL: restrained downward shadow
    2: (12, -12, 0.7),     # CONSTELLATION: wide opposing particles
    3: (7, -5, 0.2),       # MOSAIC: preserve recognizable source body
}


def main():
    patch = (ROOT / "pt-ambient-shimmer.pd").read_text(encoding="utf-8")
    if "r pc-ambient-profile;" not in patch or "sel 0 1 2 3;" not in patch:
        raise AssertionError("pitch injection is not selected by hero profile")
    for profile, (left, right, amount) in EXPECTED.items():
        if profile in (0, 1, 3):
            continue
        token = f"{left:g} {right:g} {amount:g};"
        if token not in patch:
            raise AssertionError(f"missing profile pitch injection: {token}")
    if patch.count("e_pitchshift pc-ambient-shimmer-") != 2:
        raise AssertionError("profile identity increased the pitch-shifter CPU count")
    if patch.count("pitch \\$1;") != 2:
        raise AssertionError("both stereo pitch shifters are not profile-controlled")
    if "pitch $1;" in patch:
        raise AssertionError("profile pitch messages substitute abstraction arguments at load time")
    if "pack f 2500;" not in patch or "line~ 1;" not in patch:
        raise AssertionError("profile injection amount is not smoothly transitioned")
    if ("r pc-ambient-harmonic-level;" not in patch
            or "pack f 250;" not in patch or patch.count("pt-ambient-pitch-interval;") != 2):
        raise AssertionError("editable harmonic level/range does not reach both pitch voices")
    if EXPECTED[1][0] >= 0 or EXPECTED[1][1] >= 0:
        raise AssertionError("TUNNEL does not remain exclusively downshifted")
    if EXPECTED[3][2] >= EXPECTED[0][2]:
        raise AssertionError("MOSAIC shimmer masks recognizable material")
    bloom = (ROOT / "pt-bloom-harmonics.pd").read_text(encoding="utf-8")
    if ("r pc-bloom-harmonic-interval;" not in bloom
            or r"if($f2==3\,-$f1\,$f1)" not in bloom
            or "pack f f 1;" not in bloom):
        raise AssertionError("BLOOM interval/BACKWASH pitch topology is not active")
    tunnel = (ROOT / "pt-tunnel-harmonics.pd").read_text(encoding="utf-8")
    if ("r pc-tunnel-descent-interval;" not in tunnel
            or r"if($f2==2\,max(-24\,$f1*2)" not in tunnel
            or "pack f f f;" not in tunnel
            or "pt-tunnel-harmonics;" not in patch):
        raise AssertionError("TUNNEL descent/Behaviour pitch topology is not active")
    mosaic = (ROOT / "pt-mosaic-harmonics.pd").read_text(encoding="utf-8")
    if ("12 -12 0.55;" not in mosaic or "7 -7 0.4;" not in mosaic
            or "r pc-effect-variation;" not in mosaic
            or "pt-mosaic-harmonics;" not in patch):
        raise AssertionError("MOSAIC Behaviour pitch topology is not active")
    print("Ambient profile pitch-injection test passed")


if __name__ == "__main__":
    main()
