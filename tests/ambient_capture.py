#!/usr/bin/env python3
"""Validate onset- and energy-aware protected reservoir capture."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    memory = (ROOT / "pt-ambient-memory.pd").read_text(encoding="utf-8")
    for token in ("env~ 1024;", "r pc-onset;", "delay 1200;", "max~;",
                  "r pc-freeze;", "r pc-ambient-capture;"):
        if token not in memory:
            raise AssertionError(f"protected capture path is missing: {token}")
    for connection in ("#X connect 7 0 48 0;", "#X connect 47 0 48 1;",
                       "#X connect 48 0 16 1;", "#X connect 48 0 17 1;",
                       "#X connect 11 0 18 1;", "#X connect 15 0 20 1;"):
        if connection not in memory:
            raise AssertionError(f"capture authority/order is broken: {connection}")
    if "#X connect 7 0 16 1;" in memory or "#X connect 7 0 17 1;" in memory:
        raise AssertionError("source capture still bypasses the onset window combiner")
    if "msg 700 180 stop;" not in memory:
        raise AssertionError("repeated onsets cannot retrigger the capture window safely")
    print("Ambient onset-aware capture test passed")


if __name__ == "__main__":
    main()
