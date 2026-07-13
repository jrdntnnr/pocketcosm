#!/usr/bin/env python3
"""Measure safety and stereo metrics for integer PCM WAV fixtures."""

import argparse
import json
import math
import struct
import sys
import wave


def db(value):
    return 20 * math.log10(max(value, 1e-12))


def decode_samples(raw, width):
    if width == 1:
        return [(sample - 128) / 128 for sample in raw]
    if width == 2:
        count = len(raw) // 2
        return [sample / 32768 for sample in struct.unpack(f"<{count}h", raw)]
    if width == 3:
        values = []
        for offset in range(0, len(raw), 3):
            value = int.from_bytes(raw[offset:offset + 3], "little", signed=False)
            if value & 0x800000:
                value -= 1 << 24
            values.append(value / 8388608)
        return values
    if width == 4:
        count = len(raw) // 4
        return [sample / 2147483648 for sample in struct.unpack(f"<{count}i", raw)]
    raise ValueError(f"unsupported PCM sample width: {width}")


def analyze(path):
    with wave.open(path, "rb") as wav:
        channels = wav.getnchannels()
        frames = wav.getnframes()
        rate = wav.getframerate()
        width = wav.getsampwidth()
        samples = decode_samples(wav.readframes(frames), width)

    separated = [samples[channel::channels] for channel in range(channels)]
    channel_metrics = []
    for values in separated:
        count = max(1, len(values))
        peak = max((abs(value) for value in values), default=0)
        rms = math.sqrt(sum(value * value for value in values) / count)
        channel_metrics.append({
            "peak_dbfs": round(db(peak), 3),
            "rms_dbfs": round(db(rms), 3),
            "dc": round(sum(values) / count, 7),
        })

    peak = max((abs(value) for value in samples), default=0)
    rms = math.sqrt(sum(value * value for value in samples) / max(1, len(samples)))
    clipping = sum(abs(value) >= 0.999 for value in samples)
    result = {
        "path": path,
        "channels": channels,
        "sample_rate": rate,
        "frames": frames,
        "duration": round(frames / rate, 4) if rate else 0,
        "peak_dbfs": round(db(peak), 3),
        "rms_dbfs": round(db(rms), 3),
        "clipping_samples": clipping,
        "channel": channel_metrics,
    }

    if channels == 2:
        left, right = separated
        count = min(len(left), len(right))
        lmean = sum(left[:count]) / max(1, count)
        rmean = sum(right[:count]) / max(1, count)
        numerator = sum((l - lmean) * (r - rmean) for l, r in zip(left[:count], right[:count]))
        lpower = sum((l - lmean) ** 2 for l in left[:count])
        rpower = sum((r - rmean) ** 2 for r in right[:count])
        denom = math.sqrt(lpower * rpower)
        result["stereo_correlation"] = round(numerator / denom, 5) if denom else 0
    return result


def safety_errors(metrics, max_abs_correlation=None):
    errors = []
    if metrics["channels"] != 2:
        errors.append("fixture is not stereo")
    if metrics["sample_rate"] != 48000:
        errors.append("fixture is not 48 kHz")
    if metrics["frames"] < 40000:
        errors.append("fixture is shorter than the regression window")
    if metrics["peak_dbfs"] < -50:
        errors.append("fixture is effectively silent")
    if metrics["rms_dbfs"] < -60:
        errors.append("fixture RMS is effectively silent")
    if metrics["peak_dbfs"] > 0:
        errors.append("fixture exceeds digital full scale")
    if metrics["clipping_samples"]:
        errors.append(f"fixture contains {metrics['clipping_samples']} clipped samples")
    for index, channel in enumerate(metrics["channel"]):
        if abs(channel["dc"]) > 0.1:
            errors.append(f"channel {index + 1} DC offset exceeds 0.1")
    if (max_abs_correlation is not None
            and abs(metrics.get("stereo_correlation", 1)) > max_abs_correlation):
        errors.append(
            f"stereo correlation exceeds {max_abs_correlation} absolute"
        )
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("wav")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--max-abs-correlation", type=float)
    args = parser.parse_args()
    metrics = analyze(args.wav)
    print(json.dumps(metrics, sort_keys=True))
    if args.check:
        errors = safety_errors(metrics, args.max_abs_correlation)
        if errors:
            for error in errors:
                print(error, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
