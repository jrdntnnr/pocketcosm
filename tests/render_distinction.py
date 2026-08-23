#!/usr/bin/env python3
"""Require deterministic renders of one processor to differ in waveform."""

import itertools
import json
import math
import sys
import wave

import numpy as np


def body(path):
    with wave.open(path, "rb") as wav:
        rate = wav.getframerate()
        raw = wav.readframes(wav.getnframes())
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768
    return audio[int(8 * rate):int(20 * rate)]


reports = {}
for left_path, right_path in itertools.combinations(sys.argv[1:], 2):
    left, right = body(left_path), body(right_path)
    count = min(len(left), len(right))
    left, right = left[:count], right[:count]
    correlation = float(np.corrcoef(left.reshape(-1), right.reshape(-1))[0, 1])
    difference = math.sqrt(float(np.mean((left - right) ** 2)))
    reference = max(
        math.sqrt(float(np.mean(left ** 2))),
        math.sqrt(float(np.mean(right ** 2))),
        1e-12,
    )
    difference_db = 20 * math.log10(max(difference / reference, 1e-12))
    key = f"{left_path} / {right_path}"
    reports[key] = {
        "correlation": round(correlation, 6),
        "relative_difference_db": round(difference_db, 3),
    }
    if not math.isfinite(correlation) or correlation > 0.995 or difference_db < -30:
        raise SystemExit(f"renders are not measurably distinct: {key}")

print(json.dumps(reports, sort_keys=True))
