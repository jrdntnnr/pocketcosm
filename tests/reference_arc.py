#!/usr/bin/env python3
"""Report objective 10/30/60-second evidence for a factory reference render."""

import json
import math
import sys
import wave

import numpy as np


def db(value):
    return 20 * math.log10(max(float(value), 1e-12))


name, path = sys.argv[1:3]
with wave.open(path, "rb") as wav:
    if wav.getnchannels() != 2 or wav.getframerate() != 48000:
        raise SystemExit("factory reference render must be 48 kHz stereo")
    rate = wav.getframerate()
    frames = wav.getnframes()
    raw = wav.readframes(frames)
if frames < 60 * rate:
    raise SystemExit("factory reference render is shorter than the 60-second arc")

audio = np.frombuffer(raw, dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768.0
windows = []
for start in (10, 30, 50):
    section = audio[start * rate:(start + 10) * rate]
    mono = np.mean(section, axis=1)
    rms = math.sqrt(float(np.mean(section * section)))
    spectrum = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    frequencies = np.fft.rfftfreq(len(mono), 1 / rate)
    total = max(float(np.sum(spectrum)), 1e-20)
    centroid = float(np.sum(frequencies * spectrum) / total)
    envelopes = []
    block = rate // 4
    for offset in range(0, len(section), block):
        piece = section[offset:offset + block]
        envelopes.append(db(math.sqrt(float(np.mean(piece * piece)))))
    correlation = float(np.corrcoef(section[:, 0], section[:, 1])[0, 1])
    windows.append({
        "start": start,
        "rms_dbfs": round(db(rms), 3),
        "centroid_hz": round(centroid, 1),
        "below_400_ratio": round(float(np.sum(spectrum[frequencies < 400]) / total), 5),
        "above_2000_ratio": round(float(np.sum(spectrum[frequencies > 2000]) / total), 5),
        "stereo_correlation": round(correlation, 5),
        "envelope_span_db": round(max(envelopes) - min(envelopes), 3),
    })

print(json.dumps({"reference": name, "windows": windows}, sort_keys=True))

if any(window["rms_dbfs"] < -60 for window in windows):
    raise SystemExit(f"{name} becomes effectively silent during its reference arc")
if name == "infinite-glass":
    if not 1000 <= windows[-1]["centroid_hz"] <= 6000:
        raise SystemExit("Infinite Glass leaves its intended harmonic brightness range")
    if windows[-1]["above_2000_ratio"] >= 0.98:
        raise SystemExit("Infinite Glass collapses into high-frequency residue")
elif name == "dark-cathedral":
    if windows[0]["below_400_ratio"] < 0.75 or windows[-1]["below_400_ratio"] < 0.2:
        raise SystemExit("Dark Cathedral loses its low-register identity")
    if windows[-1]["centroid_hz"] > 1000:
        raise SystemExit("Dark Cathedral becomes too bright")
elif name == "tape-nebula":
    if not 800 <= windows[-1]["centroid_hz"] <= 2200:
        raise SystemExit("Tape Nebula leaves its source-retaining midrange")
    if min(window["envelope_span_db"] for window in windows) < 2:
        raise SystemExit("Tape Nebula loses fragment-level amplitude motion")
elif name == "slow-constellation":
    if min(window["envelope_span_db"] for window in windows) < 10:
        raise SystemExit("Slow Constellation loses its sparse negative space")
    if abs(windows[0]["centroid_hz"] - windows[-1]["centroid_hz"]) < 300:
        raise SystemExit("Slow Constellation does not change spectral position")
else:
    raise SystemExit(f"unknown factory reference: {name}")
