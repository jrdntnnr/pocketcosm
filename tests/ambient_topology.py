#!/usr/bin/env python3
"""Check distinct, bounded, slowly modulated ambient feedback topologies."""

from pathlib import Path

import numpy as np

from ambient_scheduler import arcs


ROOT = Path(__file__).resolve().parent.parent
MATRICES = {
    0: (0.78, 0.14, 0.05, -0.03),
    1: (0.59, 0.07, 0.34, 0.0),
    2: (0.67, 0.27, 0.06, 0.0),
    3: (0.56, 0.16, 0.0, 0.28),
}


def times(profile, a, b, c):
    long_left = ((510 + 140 * a, 690 + 170 * a,
                  360 + 130 * a, 190 + 100 * a)[profile])
    long_right = ((640 + 150 * b, 760 + 120 * b,
                   470 + 150 * b, 270 + 110 * b)[profile])
    short_left = ((90 + 55 * c, 210 + 90 * c,
                   55 + 45 * c, 80 + 55 * c)[profile])
    short_right = ((130 + 70 * a, 260 + 100 * a,
                    90 + 65 * a, 125 + 75 * a)[profile])
    return np.array((long_left, long_right, short_left, short_right))


def main():
    patch = (ROOT / "pt-ambient-feedback-topology.pd").read_text(encoding="utf-8")
    if patch.count("vd~ $0-top-") != 4:
        raise AssertionError("all four regeneration taps must be continuously variable")
    if "delread~ $0-top-" in patch:
        raise AssertionError("fixed, channel-matched topology taps remain")
    for bus in ("pc-ambient-arc-a", "pc-ambient-arc-b", "pc-ambient-arc-c"):
        if f"r {bus};" not in patch:
            raise AssertionError(f"topology does not consume {bus}")
    if patch.count("pack f 2500;") != 4:
        raise AssertionError("topology-time changes are not sufficiently smoothed")
    for values in MATRICES.values():
        token = " ".join(f"{value:g}" for value in values)
        if token not in patch:
            raise AssertionError(f"feedback matrix is not represented in Pd: {token}")

    trajectory = arcs(20 * 60, 1701, 0.88)
    fingerprints = []
    for profile in range(4):
        values = np.array([times(profile, *point) for point in trajectory])
        if np.min(values) < 5 or np.max(values) >= 900:
            raise AssertionError(f"profile {profile} exceeds regeneration memory")
        if np.max(np.abs(np.diff(values, axis=0))) > 4:
            raise AssertionError(f"profile {profile} has abrupt delay-time motion")
        if np.any(np.ptp(values, axis=0) < 18):
            raise AssertionError(f"profile {profile} has a static topology tap")
        fingerprints.append(tuple(np.round(np.mean(values, axis=0), 1)))
    if len(set(fingerprints)) != 4:
        raise AssertionError("hero processors share a regeneration topology")

    # Both channels and both time scales must remain independently placed.
    for profile in range(4):
        midpoint = times(profile, 0.5, 0.5, 0.5)
        if abs(midpoint[0] - midpoint[1]) < 40:
            raise AssertionError(f"profile {profile} long taps collapse toward mono")
        if abs(midpoint[2] - midpoint[3]) < 20:
            raise AssertionError(f"profile {profile} short taps collapse toward mono")

    # Direct, cross, and delayed paths can align coherently. Their absolute
    # coefficient sum must therefore be <= unity before the protected 0.999
    # Hold gain, ensuring quiet material cannot grow toward the limiter.
    for profile, coefficients in MATRICES.items():
        coherent_gain = sum(abs(value) for value in coefficients)
        if coherent_gain > 1.0 + 1e-12:
            raise AssertionError(f"profile {profile} has super-unity coherent feedback")
        if coherent_gain * 0.999 >= 1.0:
            raise AssertionError(f"profile {profile} is not contractive in Hold")

    print("Ambient topology modulation test passed")


if __name__ == "__main__":
    main()
