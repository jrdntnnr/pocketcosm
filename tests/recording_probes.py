#!/usr/bin/env python3
"""Validate bounded final-bus recording probes against wall-clock duration."""

from __future__ import annotations

import csv
import json
import pathlib
import sys
import wave


def validate_probe_directory(directory, expected_rate):
    directory = pathlib.Path(directory).resolve()
    with (directory / "manifest.tsv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    if [row.get("probe") for row in rows] != ["start", "middle", "end"]:
        raise ValueError("recording probes are missing or out of order")
    results = []
    for row in rows:
        filename = pathlib.Path(row["file"])
        if filename.name != str(filename) or filename.suffix.lower() != ".wav":
            raise ValueError("recording probe path escaped its evidence directory")
        path = directory / filename
        wall_seconds = (int(row["wall_end_ns"]) - int(row["wall_start_ns"])) / 1e9
        if wall_seconds < 4.0:
            raise ValueError("recording probe wall-clock window is too short")
        with wave.open(str(path), "rb") as stream:
            if stream.getnchannels() != 2 or stream.getsampwidth() != 3:
                raise ValueError(f"{filename} is not 24-bit stereo")
            if stream.getframerate() != int(expected_rate):
                raise ValueError(f"{filename} has the wrong sample rate")
            audio_seconds = stream.getnframes() / stream.getframerate()
        error = audio_seconds - wall_seconds
        if abs(error) > 0.35:
            raise ValueError(
                f"{filename} differs from wall time by {error:+.3f} seconds"
            )
        results.append({
            "probe": row["probe"],
            "offset_s": int(row["offset_s"]),
            "wall_seconds": round(wall_seconds, 6),
            "audio_seconds": round(audio_seconds, 6),
            "error_seconds": round(error, 6),
            "frames": round(audio_seconds * int(expected_rate)),
        })
    errors = [entry["error_seconds"] for entry in results]
    return {
        "sample_rate": int(expected_rate),
        "probe_count": len(results),
        "maximum_absolute_error_seconds": round(max(abs(value) for value in errors), 6),
        "start_to_end_error_change_seconds": round(errors[-1] - errors[0], 6),
        "probes": results,
    }


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: recording_probes.py PROBE_DIRECTORY SAMPLE_RATE")
    try:
        report = validate_probe_directory(sys.argv[1], int(sys.argv[2]))
    except (OSError, ValueError, wave.Error, EOFError) as exc:
        raise SystemExit(f"Recording-probe validation failed: {exc}") from exc
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
