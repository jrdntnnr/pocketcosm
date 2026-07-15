#!/usr/bin/env python3
import json
import math
import sys
import wave

import numpy as np


def db(value):
    return 20 * math.log10(max(float(value), 1e-12))


def read_window(path, start, duration=10):
    with wave.open(path, "rb") as wav:
        rate = wav.getframerate()
        wav.setpos(int(start * rate))
        raw = wav.readframes(int(duration * rate))
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    return audio.reshape(-1, 2)


def describe(audio):
    rms = math.sqrt(float(np.mean(audio * audio)))
    peak = float(np.max(np.abs(audio)))
    correlation = float(np.corrcoef(audio[:, 0], audio[:, 1])[0, 1])
    return {"rms_dbfs": round(db(rms), 3), "peak_dbfs": round(db(peak), 3),
            "stereo_correlation": round(correlation, 5)}


path = sys.argv[1]
windows = [read_window(path, start) for start in (10, 300, 590)]
stats = [describe(window) for window in windows]
print(json.dumps({"windows": stats}, sort_keys=True))

if any(item["rms_dbfs"] < -65 for item in stats):
    raise SystemExit("Hold became effectively silent during the ten-minute render")
if any(item["peak_dbfs"] > -0.3 for item in stats):
    raise SystemExit("Hold approached clipping during the ten-minute render")
if any(abs(item["stereo_correlation"]) > 0.98 for item in stats):
    raise SystemExit("Hold collapsed toward mono during the ten-minute render")
if max(item["rms_dbfs"] for item in stats) - min(item["rms_dbfs"] for item in stats) > 24:
    raise SystemExit("Hold level drift exceeded the protected operating range")
