#!/usr/bin/env python3
"""Report and check loudness spread across rendered Pocketcosm presets."""

import argparse
import json
import pathlib

from audio_metrics import analyze, safety_errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=pathlib.Path)
    parser.add_argument("--max-spread", type=float, default=10.0)
    args = parser.parse_args()
    rows = []
    failed = False
    for path in args.files:
        metrics = analyze(str(path))
        errors = safety_errors(metrics)
        if errors:
            failed = True
        rows.append({
            "preset": int(path.stem.rsplit("-", 1)[1]) + 1,
            "lufs_i": metrics["lufs_i"],
            "peak_dbfs": metrics["peak_dbfs"],
            "errors": errors,
        })
    loudness = [row["lufs_i"] for row in rows]
    spread = round(max(loudness) - min(loudness), 3)
    result = {"presets": rows, "spread_lu": spread}
    print(json.dumps(result, sort_keys=True))
    if spread > args.max_spread:
        print(f"preset loudness spread {spread} LU exceeds {args.max_spread}")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
