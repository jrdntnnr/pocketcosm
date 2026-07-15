#!/usr/bin/env python3
"""Require independently rendered hero processors to differ measurably."""

import itertools
import json
import math
import sys
import wave

import numpy as np


def features(path):
    with wave.open(path, "rb") as wav:
        rate = wav.getframerate()
        raw = wav.readframes(wav.getnframes())
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768.0
    # Compare the established body of each effect; WARP is the retained
    # benchmark and is not required to sustain the ambient one-minute tail.
    audio = audio[int(8 * rate):int(20 * rate)]
    mono = np.mean(audio, axis=1)
    rms = math.sqrt(float(np.mean(mono * mono)))
    sample = mono
    spectrum = np.abs(np.fft.rfft(sample * np.hanning(len(sample)))) ** 2
    frequencies = np.fft.rfftfreq(len(sample), 1.0 / rate)
    centroid = float(np.sum(frequencies * spectrum) / max(np.sum(spectrum), 1e-20))
    low = float(np.sum(spectrum[frequencies < 400]) / max(np.sum(spectrum), 1e-20))
    correlation = float(np.corrcoef(audio[:, 0], audio[:, 1])[0, 1])
    vector = np.array([20 * math.log10(max(rms, 1e-12)), math.log1p(centroid), low, correlation])
    if not np.all(np.isfinite(vector)):
        raise SystemExit(f"hero render does not contain analyzable stereo audio: {path}")
    return vector


paths = sys.argv[1:]
vectors = {path: features(path) for path in paths}
print(json.dumps({path: [round(float(value), 5) for value in vector]
                  for path, vector in vectors.items()}, sort_keys=True))

scales = np.array([12.0, 1.0, 0.35, 0.7])
for left, right in itertools.combinations(paths, 2):
    distance = float(np.linalg.norm((vectors[left] - vectors[right]) / scales))
    if distance < 0.12:
        raise SystemExit(f"hero renders are insufficiently distinct: {left} / {right}")
