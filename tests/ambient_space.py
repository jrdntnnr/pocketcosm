#!/usr/bin/env python3
"""Check mono safety, moving stereo energy, and bounded bass in an ambient render."""

import json
import math
import sys
import wave

import numpy as np


def db(value):
    return 20 * math.log10(max(float(value), 1e-12))


with wave.open(sys.argv[1], "rb") as wav:
    rate = wav.getframerate()
    raw = wav.readframes(wav.getnframes())
audio = np.frombuffer(raw, dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768.0
analysis = audio[int(8 * rate):int(60 * rate)]
mono = np.mean(analysis, axis=1)
stereo_rms = math.sqrt(float(np.mean(analysis * analysis)))
mono_rms = math.sqrt(float(np.mean(mono * mono)))
mono_loss = db(stereo_rms) - db(mono_rms)

window = int(5 * rate)
balance = []
for start in range(0, len(analysis) - window + 1, window):
    section = analysis[start:start + window]
    left = math.sqrt(float(np.mean(section[:, 0] ** 2)))
    right = math.sqrt(float(np.mean(section[:, 1] ** 2)))
    balance.append(db(left) - db(right))

segment = mono[-int(10 * rate):]
spectrum = np.abs(np.fft.rfft(segment * np.hanning(len(segment)))) ** 2
frequencies = np.fft.rfftfreq(len(segment), 1.0 / rate)
low_ratio = float(np.sum(spectrum[frequencies < 120]) / max(np.sum(spectrum), 1e-20))
result = {"mono_loss_db": round(mono_loss, 3),
          "stereo_balance_span_db": round(max(balance) - min(balance), 3),
          "late_below_120hz_ratio": round(low_ratio, 5)}
print(json.dumps(result, sort_keys=True))

if mono_loss > 12:
    raise SystemExit("ambient field suffers destructive mono cancellation")
if max(balance) - min(balance) < 0.6:
    raise SystemExit("ambient field has no measurable stereo-energy movement")
if low_ratio > 0.55:
    raise SystemExit("ambient regeneration has excessive low-frequency buildup")
