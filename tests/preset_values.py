#!/usr/bin/env python3
"""Validate factory preset control values and performance differentiation."""

import pathlib


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    rows = []
    for line in (ROOT / "tests" / "factory-presets.txt").read_text().splitlines():
        rows.append([float(value.rstrip(";")) for value in line.split()])
    if len(rows) != 16 or any(len(row) != 30 for row in rows):
        raise SystemExit("expected sixteen 30-value presets")

    ranges = {
        0: (0, 5), 1: (0, 2), 2: (0, 2), 3: (40, 1000),
        4: (20, 1800), 5: (40, 200), 6: (-24, 24), 7: (0, 1),
        8: (0, 1), 9: (0, 1), 10: (0, 1), 11: (50, 120),
        12: (0, 0.97), 13: (0, 1), 14: (0, 1), 15: (0.25, 1),
        16: (0, 3), 17: (0, 12), 18: (0.05, 8), 19: (0, 1),
        20: (100, 60000), 21: (0, 1), 22: (0, 1), 23: (0, 1),
        24: (0, 1), 25: (0, 2), 26: (0, 8), 27: (0, 1),
        28: (0, 1), 29: (0.5, 2),
    }
    for slot, row in enumerate(rows, 1):
        for index, (low, high) in ranges.items():
            if not low <= row[index] <= high:
                raise SystemExit(
                    f"preset {slot} value {index}={row[index]} outside {low}..{high}"
                )

    if {round(row[0]) for row in rows} != set(range(6)):
        raise SystemExit("factory presets do not cover every engine")
    signatures = {tuple(row[:19]) for row in rows}
    if len(signatures) != len(rows):
        raise SystemExit("factory presets contain duplicate performance states")
    if sum(row[17] > 0 for row in rows) < 8:
        raise SystemExit("too few presets exercise pitch modulation")
    if max(row[29] for row in rows) - min(row[29] for row in rows) < 1:
        raise SystemExit("preset output compensation is not differentiated")
    print("Factory preset value test passed")


if __name__ == "__main__":
    main()
