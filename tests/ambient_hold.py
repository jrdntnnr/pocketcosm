#!/usr/bin/env python3
import json
import math
import sys
import wave

import numpy as np


def db(value):
    return 20 * math.log10(max(float(value), 1e-12))


def read(path):
    with wave.open(path, "rb") as wav:
        if wav.getnchannels() != 2 or wav.getsampwidth() != 2:
            raise SystemExit(f"unexpected Hold window format: {path}")
        raw = wav.readframes(wav.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768.0


def describe(audio):
    rms = math.sqrt(float(np.mean(audio * audio)))
    peak = float(np.max(np.abs(audio)))
    correlation = float(np.corrcoef(audio[:, 0], audio[:, 1])[0, 1])
    return {"rms_dbfs": round(db(rms), 3), "peak_dbfs": round(db(peak), 3),
            "stereo_correlation": round(correlation, 5)}


stats = [describe(read(path)) for path in sys.argv[1:]]
if len(stats) != 3:
    raise SystemExit("expected early, middle, and late Hold windows")
print(json.dumps({"windows": stats}, sort_keys=True))

if any(item["rms_dbfs"] < -65 for item in stats):
    raise SystemExit("Hold became effectively silent during the ten-minute run")
if any(item["peak_dbfs"] > -0.3 for item in stats):
    raise SystemExit("Hold approached clipping during the ten-minute run")
if any(abs(item["stereo_correlation"]) > 0.98 for item in stats):
    raise SystemExit("Hold collapsed toward mono during the ten-minute run")
if max(item["rms_dbfs"] for item in stats) - min(item["rms_dbfs"] for item in stats) > 24:
    raise SystemExit("Hold level drift exceeded the protected operating range")
