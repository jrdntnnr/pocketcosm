#!/usr/bin/env python3
"""Validate the Ambient Core regeneration limiter's Pd dB convention."""

from pathlib import Path
import math


ROOT = Path(__file__).resolve().parent.parent


def gain(env_db):
    # Pd env~ uses 100 as 0 dBFS, so 91 represents -9 dBFS.
    return 10 ** ((91 - env_db) / 20) if env_db > 91 else 1.0


def regenerate(amount, hold=False):
    amount = min(max(amount, 0.0), 1.0)
    return 0.999 if hold else 0.05 + 0.945 * amount ** 0.72


def main():
    core = (ROOT / "pt-ambient-core.pd").read_text(encoding="utf-8")
    expected = "if($f1>91\\,pow(10\\,(91-$f1)/20)\\,1)"
    if expected not in core:
        raise AssertionError("regeneration limiter does not use Pd env~'s 0–100 dB scale")
    if "$f1>-9" in core or "(-9-$f1)" in core:
        raise AssertionError("legacy dBFS/env~ mismatch remains")
    memory = (ROOT / "pt-ambient-memory.pd").read_text(encoding="utf-8")
    if core.count("tanh($v1*0.9)/0.9") != 2:
        raise AssertionError("stereo regeneration saturation lacks unity small-signal gain")
    if memory.count("tanh($v1*0.8)/0.8") != 2:
        raise AssertionError("stereo reservoir saturation lacks unity small-signal gain")
    if "tanh($v1*0.9);" in core or "tanh($v1*0.8);" in memory:
        raise AssertionError("lossy unnormalized saturation remains in the ambient loop")
    regeneration_curve = "0.05+(0.945*pow(min(max($f1\\,0)\\,1)\\,0.72))"
    if regeneration_curve not in core:
        raise AssertionError("REGENERATE does not span the expressive curved range")

    if any(gain(value) != 1 for value in (0, 42, 80, 90, 91)):
        raise AssertionError("limiter attenuates ordinary ambient levels")
    if not math.isclose(gain(100), 10 ** (-9 / 20), rel_tol=1e-9):
        raise AssertionError("full-scale limiter gain does not land at -9 dBFS")
    curve = [gain(value) for value in range(91, 101)]
    if any(right > left for left, right in zip(curve, curve[1:])):
        raise AssertionError("limiter gain is not monotonic above threshold")
    if min(curve) <= 0 or max(curve) > 1:
        raise AssertionError("limiter emits invalid gain")

    # Normalized tanh must be effectively unity around zero while bending
    # progressively at high level.
    for drive in (0.8, 0.9):
        near_zero = math.tanh(1e-6 * drive) / drive / 1e-6
        full_scale = math.tanh(drive) / drive
        if not math.isclose(near_zero, 1.0, rel_tol=1e-9):
            raise AssertionError("normalized saturation attenuates the tail floor")
        if not 0 < full_scale < 1:
            raise AssertionError("normalized saturation does not bend full scale")

    values = [regenerate(index / 100) for index in range(101)]
    if not math.isclose(values[0], 0.05) or not math.isclose(values[-1], 0.995):
        raise AssertionError("REGENERATE endpoints are incorrect")
    if values[-1] - values[0] < 0.9:
        raise AssertionError("REGENERATE still has an inaudibly narrow span")
    if any(right <= left for left, right in zip(values, values[1:])):
        raise AssertionError("REGENERATE curve is not strictly monotonic")
    if not math.isclose(regenerate(0, hold=True), 0.999):
        raise AssertionError("Hold no longer overrides the performance macro")

    print("Ambient regeneration energy-control test passed")


if __name__ == "__main__":
    main()
