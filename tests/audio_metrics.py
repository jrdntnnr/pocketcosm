#!/usr/bin/env python3
"""Measure safety and stereo metrics for integer PCM WAV fixtures."""

import argparse
import json
import math
import struct
import sys
import wave


K_SHELF_B = (1.53512485958697, -2.69169618940638, 1.19839281085285)
K_SHELF_A = (-1.69065929318241, 0.73248077421585)
K_HIGHPASS_B = (1.0, -2.0, 1.0)
K_HIGHPASS_A = (-1.99004745483398, 0.99007225036621)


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


def biquad(values, b, a):
    output = []
    x1 = x2 = y1 = y2 = 0.0
    b0, b1, b2 = b
    a1, a2 = a
    for value in values:
        filtered = b0 * value + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        output.append(filtered)
        x2, x1 = x1, value
        y2, y1 = y1, filtered
    return output


def integrated_lufs(channels, rate):
    """Approximate ITU-R BS.1770-4 integrated loudness for mono/stereo PCM."""
    block = round(rate * 0.4)
    hop = round(block * 0.25)
    if not channels or min(map(len, channels)) < block:
        return None
    weighted = []
    for values in channels:
        shelf = biquad(values, K_SHELF_B, K_SHELF_A)
        weighted.append(biquad(shelf, K_HIGHPASS_B, K_HIGHPASS_A))
    energies = []
    for start in range(0, min(map(len, weighted)) - block + 1, hop):
        energy = sum(
            sum(value * value for value in channel[start:start + block]) / block
            for channel in weighted
        )
        if energy > 0:
            energies.append(energy)
    absolute = [energy for energy in energies
                if -0.691 + 10 * math.log10(energy) >= -70]
    if not absolute:
        return -240.0
    ungated = sum(absolute) / len(absolute)
    relative_gate = -0.691 + 10 * math.log10(ungated) - 10
    gated = [energy for energy in absolute
             if -0.691 + 10 * math.log10(energy) >= relative_gate]
    integrated = sum(gated) / len(gated)
    return round(-0.691 + 10 * math.log10(integrated), 3)


def cubic_true_peak(channels):
    """Estimate inter-sample peak using 4x Catmull-Rom interpolation."""
    peak = max((abs(value) for channel in channels for value in channel), default=0)
    for values in channels:
        for index in range(1, len(values) - 2):
            p0, p1, p2, p3 = values[index - 1:index + 3]
            for t in (0.25, 0.5, 0.75):
                t2 = t * t
                t3 = t2 * t
                value = 0.5 * (
                    2 * p1 + (-p0 + p2) * t
                    + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                    + (-p0 + 3 * p1 - 3 * p2 + p3) * t3
                )
                peak = max(peak, abs(value))
    return round(db(peak), 3)


def analyze(path, true_peak=False):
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
    window = max(channels, len(samples) // 5)
    head = samples[:window]
    tail = samples[-window:]
    head_rms = math.sqrt(sum(value * value for value in head) / max(1, len(head)))
    tail_rms = math.sqrt(sum(value * value for value in tail) / max(1, len(tail)))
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
        "lufs_i": integrated_lufs(separated, rate),
        "tail_growth_db": round(db(tail_rms) - db(head_rms), 3),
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
    if true_peak:
        result["true_peak_dbtp"] = cubic_true_peak(separated)
    return result


def safety_errors(metrics, max_abs_correlation=None, min_lufs=None, max_lufs=None,
                  max_tail_growth=None, max_true_peak=None):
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
    if min_lufs is not None and metrics.get("lufs_i", -240) < min_lufs:
        errors.append(f"integrated loudness is below {min_lufs} LUFS")
    if max_lufs is not None and metrics.get("lufs_i", 240) > max_lufs:
        errors.append(f"integrated loudness exceeds {max_lufs} LUFS")
    if (max_tail_growth is not None
            and metrics.get("tail_growth_db", 240) > max_tail_growth):
        errors.append(f"tail growth exceeds {max_tail_growth} dB")
    if (max_true_peak is not None
            and metrics.get("true_peak_dbtp", 240) > max_true_peak):
        errors.append(f"estimated true peak exceeds {max_true_peak} dBTP")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("wav")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--max-abs-correlation", type=float)
    parser.add_argument("--min-lufs", type=float)
    parser.add_argument("--max-lufs", type=float)
    parser.add_argument("--max-tail-growth", type=float)
    parser.add_argument("--true-peak", action="store_true")
    parser.add_argument("--max-true-peak", type=float)
    args = parser.parse_args()
    metrics = analyze(args.wav, args.true_peak)
    print(json.dumps(metrics, sort_keys=True))
    if args.check:
        errors = safety_errors(
            metrics, args.max_abs_correlation, args.min_lufs, args.max_lufs,
            args.max_tail_growth, args.max_true_peak
        )
        if errors:
            for error in errors:
                print(error, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
