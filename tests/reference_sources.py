#!/usr/bin/env python3
"""Generate deterministic musical sources for the four ambient references."""

import argparse
import json
import math
import pathlib
import wave

import numpy as np


RATE = 48000
DURATION = 7.0
REFERENCE_NAMES = (
    "infinite-glass",
    "dark-cathedral",
    "tape-nebula",
    "slow-constellation",
)


def raised_envelope(length, attack, release):
    envelope = np.ones(length, dtype=np.float64)
    attack_samples = min(length, max(1, round(attack * RATE)))
    release_samples = min(length, max(1, round(release * RATE)))
    envelope[:attack_samples] = np.sin(
        np.linspace(0, math.pi / 2, attack_samples, endpoint=True)
    ) ** 2
    envelope[-release_samples:] *= np.cos(
        np.linspace(0, math.pi / 2, release_samples, endpoint=True)
    ) ** 2
    return envelope


def place_tone(audio, frequency, start, duration, level, pan, attack=0.015,
               release=0.18, harmonics=(1.0, 0.18, 0.06)):
    begin = round(start * RATE)
    length = min(round(duration * RATE), len(audio) - begin)
    if length <= 0:
        return
    time = np.arange(length, dtype=np.float64) / RATE
    tone = np.zeros(length, dtype=np.float64)
    for index, amount in enumerate(harmonics, 1):
        tone += amount * np.sin(2 * math.pi * frequency * index * time)
    tone *= raised_envelope(length, attack, min(release, duration * 0.45))
    tone *= level / max(sum(abs(value) for value in harmonics), 1e-9)
    angle = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi / 4
    audio[begin:begin + length, 0] += tone * math.cos(angle)
    audio[begin:begin + length, 1] += tone * math.sin(angle)


def infinite_glass():
    audio = np.zeros((round(DURATION * RATE), 2), dtype=np.float64)
    for frequency, level, pan in (
        (220.0, 0.23, -0.7),
        (277.1826, 0.19, 0.45),
        (329.6276, 0.18, -0.15),
        (493.8833, 0.13, 0.78),
    ):
        place_tone(audio, frequency, 0.18, 3.0, level, pan, 0.035, 0.65,
                   (1.0, 0.24, 0.09, 0.04))
    return audio


def dark_cathedral():
    audio = np.zeros((round(DURATION * RATE), 2), dtype=np.float64)
    place_tone(audio, 55.0, 0.20, 2.7, 0.29, -0.25, 0.06, 0.75,
               (1.0, 0.22, 0.11))
    place_tone(audio, 82.4069, 0.28, 2.5, 0.22, 0.30, 0.08, 0.72,
               (1.0, 0.18, 0.08))
    place_tone(audio, 110.0, 1.25, 1.55, 0.12, 0.72, 0.04, 0.55,
               (1.0, 0.12))
    return audio


def tape_nebula():
    audio = np.zeros((round(DURATION * RATE), 2), dtype=np.float64)
    phrase = (
        (0.15, 220.0, -0.65),
        (0.72, 261.6256, -0.18),
        (1.27, 329.6276, 0.42),
        (1.86, 246.9417, 0.72),
        (2.43, 293.6648, 0.12),
        (3.08, 220.0, -0.48),
    )
    for start, frequency, pan in phrase:
        place_tone(audio, frequency, start, 0.74, 0.24, pan, 0.008, 0.30,
                   (1.0, 0.34, 0.16, 0.07))
    return audio


def slow_constellation():
    audio = np.zeros((round(DURATION * RATE), 2), dtype=np.float64)
    attacks = (
        (0.18, 261.6256, -0.82),
        (1.62, 329.6276, 0.58),
        (3.45, 391.9954, -0.22),
        (5.25, 493.8833, 0.86),
    )
    for start, frequency, pan in attacks:
        place_tone(audio, frequency, start, 0.68, 0.27, pan, 0.002, 0.48,
                   (1.0, 0.42, 0.18, 0.08))
    return audio


BUILDERS = {
    "infinite-glass": infinite_glass,
    "dark-cathedral": dark_cathedral,
    "tape-nebula": tape_nebula,
    "slow-constellation": slow_constellation,
}


def write_pcm(path, audio):
    peak = float(np.max(np.abs(audio)))
    if peak > 0.48:
        audio = audio * (0.48 / peak)
    pcm = np.round(np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pcm.tobytes())
    return {
        "path": str(path),
        "duration": DURATION,
        "peak_dbfs": round(20 * math.log10(max(float(np.max(np.abs(audio))), 1e-12)), 3),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=pathlib.Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, builder in BUILDERS.items():
        report[name] = write_pcm(args.output_dir / f"{name}.wav", builder())
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
