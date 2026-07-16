#!/usr/bin/env python3
"""Validate deterministic long-form ambient control trajectories."""

from pathlib import Path
import math

import numpy as np


ROOT = Path(__file__).resolve().parent.parent
STEP = 1.379


def arcs(seconds, seed, evolution):
    time = np.arange(0.0, seconds, STEP)
    evolution = min(max(evolution, 0.0), 1.0)
    specifications = (
        ((0.52, 0.023, 0.0063), (0.31, 0.0143, 0.0101),
         (0.17, 0.009, 0.0179)),
        ((0.47, 0.0191, 0.0117), (0.34, 0.0113, 0.0071),
         (0.19, 0.0067, 0.0211)),
        ((0.43, 0.0173, 0.0151), (0.37, 0.0101, 0.0083),
         (0.20, 0.0059, 0.0193)),
    )
    result = []
    for specification in specifications:
        value = sum(weight * np.sin(time * frequency + seed * phase)
                    for weight, frequency, phase in specification)
        result.append(np.clip(0.5 + 0.5 * evolution * value, 0.0, 1.0))
    return np.column_stack(result)


def duration(profile, walk, time, evolution, arc):
    if profile == 0:
        return 1500 + time * 2000 + walk * evolution * 1500 + arc * 900
    if profile == 1:
        return 2200 + time * 1600 + walk * evolution * 1000 + arc * 1200
    if profile == 2:
        return 80 + time * 800 + walk * evolution * 900 + arc * 220
    return 160 + time * 1500 + walk * evolution * 1500 + arc * 500


def age(profile, walk, time, evolution, arc):
    if profile == 0:
        return 120 + time * 1200 + walk ** 2.2 * evolution * 12000 + arc * 7000
    if profile == 1:
        return 800 + time * 2200 + walk ** 1.6 * evolution * 28000 + arc * 18000
    if profile == 2:
        return 100 + time * 700 + walk ** 3 * evolution * 7000 + arc * 3000
    return 160 + time * 1200 + walk ** 1.8 * evolution * 18000 + arc * 9000


def require_static_wiring():
    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    arc = (ROOT / "pt-ambient-arc.pd").read_text(encoding="utf-8")
    walk = (ROOT / "pt-random-walk.pd").read_text(encoding="utf-8")
    core = (ROOT / "pt-ambient-core.pd").read_text(encoding="utf-8")
    history = (ROOT / "pt-ambient-history.pd").read_text(encoding="utf-8")
    for bus in ("pc-ambient-arc-a", "pc-ambient-arc-b", "pc-ambient-arc-c"):
        if f"s {bus};" not in arc or f"r {bus};" not in scheduler:
            raise AssertionError(f"long-form bus is not connected: {bus}")
    if "pt-ambient-arc;" not in core:
        raise AssertionError("ambient core does not instantiate the long-form arc")
    if "pt-ambient-history;" not in core:
        raise AssertionError("ambient core does not track available reservoir history")
    if "r pc-ambient-history-ms;" not in scheduler or "expr min($f1\\,max(80\\,$f2));" not in scheduler:
        raise AssertionError("voice age is not clamped to available reservoir history")
    if "r pc-ambient-write-active;" not in history or "s pc-ambient-history-ms;" not in history:
        raise AssertionError("available reservoir history does not follow actual writing")
    if "metro 100;" not in history or "min 60000;" not in history:
        raise AssertionError("available reservoir history is not accumulated within bounds")
    if "r pc-ambient-clear;" not in history:
        raise AssertionError("clearing ambient memory does not reset available history")
    if "r pc-ambient-evolution;" not in scheduler or "r pc-density;" in scheduler:
        raise AssertionError("scheduler cadence bypasses the semantic Evolution control")
    if "t b f;" not in walk or "#X connect 14 0 13 0;" not in walk:
        raise AssertionError("seed changes do not reset random-walk state")
    if "2-($f1+$f2)" not in walk:
        raise AssertionError("random walks still stick at clipped boundaries")


def main():
    require_static_wiring()
    trajectory = arcs(20 * 60, 1701, 0.88)
    repeat = arcs(20 * 60, 1701, 0.88)
    alternate = arcs(20 * 60, 2718, 0.88)
    if not np.array_equal(trajectory, repeat):
        raise AssertionError("identical seeds do not reproduce the control arc")
    if np.mean(np.abs(trajectory - alternate)) < 0.12:
        raise AssertionError("different seeds produce nearly the same arc")
    if np.any(trajectory < 0) or np.any(trajectory > 1):
        raise AssertionError("long-form controls leave normalized bounds")
    if np.any(np.ptp(trajectory, axis=0) < 0.45):
        raise AssertionError("a long-form control has insufficient movement")
    if not np.allclose(arcs(120, 1701, 0), 0.5):
        raise AssertionError("zero Evolution does not neutralize the slow arc")
    if np.max(np.abs(np.diff(trajectory, axis=0))) > 0.06:
        raise AssertionError("long-form controls jump instead of drifting")

    centered = trajectory - np.mean(trajectory, axis=0)
    for lag_seconds in (30, 60, 90, 120, 180):
        lag = round(lag_seconds / STEP)
        correlations = [np.corrcoef(centered[:-lag, channel],
                                    centered[lag:, channel])[0, 1]
                        for channel in range(3)]
        if all(abs(value) > 0.985 for value in correlations):
            raise AssertionError(f"all slow controls repeat at {lag_seconds}s")

    extrema = (0.0, 1.0)
    fingerprints = []
    for profile in range(4):
        durations = [duration(profile, walk, time, evolution, arc)
                     for walk in extrema for time in extrema
                     for evolution in extrema for arc in extrema]
        ages = [age(profile, walk, time, evolution, arc)
                for walk in extrema for time in extrema
                for evolution in extrema for arc in extrema]
        if min(durations) < 80 or max(durations) > 6000:
            raise AssertionError(f"profile {profile} leaves 80ms–6s voice bounds")
        if min(ages) < 5 or max(ages) >= 60000:
            raise AssertionError(f"profile {profile} reads outside the reservoir")
        fingerprints.append((round(min(durations)), round(max(durations)),
                             round(min(ages)), round(max(ages))))
    if len(set(fingerprints)) != 4:
        raise AssertionError("hero profiles share the same scheduling envelope")

    print("Ambient long-form scheduler test passed")


if __name__ == "__main__":
    main()
