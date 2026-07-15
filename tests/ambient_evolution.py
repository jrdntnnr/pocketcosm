#!/usr/bin/env python3
"""Assert that the wet-only Ambient Core remains active and non-repeating."""

import json
import math
import pathlib
import statistics
import sys
import wave

from audio_metrics import db, decode_samples


def correlation(left, right):
    count = min(len(left), len(right))
    if count < 2:
        return 0.0
    left = left[:count]
    right = right[:count]
    lm = sum(left) / count
    rm = sum(right) / count
    numerator = sum((l - lm) * (r - rm) for l, r in zip(left, right))
    lp = sum((l - lm) ** 2 for l in left)
    rp = sum((r - rm) ** 2 for r in right)
    return numerator / math.sqrt(lp * rp) if lp and rp else 0.0


def rms(values):
    return math.sqrt(sum(value * value for value in values) / max(1, len(values)))


def main():
    path = pathlib.Path(sys.argv[1])
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 2 or wav.getframerate() != 48000:
            raise SystemExit("ambient reference must be 48 kHz stereo")
        rate = wav.getframerate()
        samples = decode_samples(wav.readframes(wav.getnframes()), wav.getsampwidth())
    left, right = samples[0::2], samples[1::2]
    windows = []
    for start in (10, 30, 50):
        lo, hi = start * rate, (start + 10) * rate
        lseg, rseg = left[lo:hi:24], right[lo:hi:24]
        windows.append({
            "start": start,
            "rms_dbfs": round(db(rms(lseg + rseg)), 3),
            "stereo_correlation": round(correlation(lseg, rseg), 5),
            "mono": [(l + r) * 0.5 for l, r in zip(lseg, rseg)],
        })
    errors = []
    if any(item["rms_dbfs"] < -60 for item in windows):
        errors.append("the autonomous tail became effectively silent")
    if any(abs(item["stereo_correlation"]) > 0.98 for item in windows):
        errors.append("the autonomous tail collapsed toward mono")
    change = windows[-1]["rms_dbfs"] - windows[0]["rms_dbfs"]
    if change < -24:
        errors.append("the one-minute tail decayed too far")
    if change > 12:
        errors.append("the one-minute tail grew toward runaway")
    late_similarity = abs(correlation(windows[1]["mono"], windows[2]["mono"]))
    if late_similarity > 0.95:
        errors.append("separated late windows are nearly identical")
    block = rate // 2
    envelopes = []
    for start in range(10 * rate, min(len(left), 60 * rate), block):
        envelopes.append(db(rms(left[start:start + block] + right[start:start + block])))
    envelope_motion = statistics.pstdev(envelopes) if envelopes else 0.0
    if envelope_motion < 0.35:
        errors.append("the autonomous tail has insufficient amplitude movement")
    report = {
        "windows": [{key: value for key, value in item.items() if key != "mono"}
                    for item in windows],
        "late_similarity": round(late_similarity, 5),
        "envelope_motion_db": round(envelope_motion, 3),
    }
    print(json.dumps(report, sort_keys=True))
    if errors:
        raise SystemExit("; ".join(errors))


if __name__ == "__main__":
    main()
