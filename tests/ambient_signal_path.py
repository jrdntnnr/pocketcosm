#!/usr/bin/env python3
"""Verify that musical PRE-FX input traverses Ambient Core to final output."""

import json
import math
import pathlib
import sys
import wave

from audio_metrics import db, decode_samples


def rms(values):
    return math.sqrt(sum(value * value for value in values) / max(1, len(values)))


def main():
    path = pathlib.Path(sys.argv[1])
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 8 or wav.getframerate() != 48000:
            raise SystemExit("ambient signal-path fixture must be 48 kHz / 8-channel")
        samples = decode_samples(wav.readframes(wav.getnframes()), wav.getsampwidth())
    channels = [samples[index::8] for index in range(8)]
    labels = ("pre_l", "pre_r", "dry_l", "dry_r",
              "ambient_l", "ambient_r", "output_l", "output_r")
    levels = {label: db(rms(channel)) for label, channel in zip(labels, channels)}

    errors = []
    for stage in ("pre", "dry", "ambient", "output"):
        for side in ("l", "r"):
            if levels[f"{stage}_{side}"] < -60:
                errors.append(f"{stage} {side.upper()} is silent")
    for side in ("l", "r"):
        difference = levels[f"dry_{side}"] - levels[f"pre_{side}"]
        if abs(difference) > 1:
            errors.append(f"pre-FX input does not reach dry {side.upper()} at unity")
    if max(levels["output_l"], levels["output_r"]) > -0.5:
        errors.append("signal-path fixture approaches the protected output ceiling")

    print(json.dumps({key: round(value, 3) for key, value in levels.items()}, sort_keys=True))
    if errors:
        raise SystemExit("; ".join(errors))


if __name__ == "__main__":
    main()
