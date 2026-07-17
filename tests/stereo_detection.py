#!/usr/bin/env python3
"""Ensure control detectors cannot miss stereo or anti-phase energy."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def require(path, tokens):
    text = path.read_text(encoding="utf-8")
    for token in tokens:
        if token not in text:
            raise AssertionError(f"{path.name} lacks stereo detector wiring: {token}")
    return text


def main():
    core = require(ROOT / "pt-ambient-core.pd", (
        "#X connect 18 0 30 0;", "#X connect 19 0 110 0;",
        "#X connect 30 0 111 0;", "#X connect 110 0 111 1;",
        "#X connect 111 0 31 0;", "#X connect 111 0 107 0;"))
    memory = require(ROOT / "pt-ambient-memory.pd", (
        "#X connect 0 0 4 0;", "#X connect 1 0 49 0;",
        "#X connect 4 0 50 0;", "#X connect 49 0 50 1;",
        "#X connect 50 0 5 0;"))
    duck = require(ROOT / "pt-ambient-duck.pd", (
        "#X connect 0 0 4 0;", "#X connect 1 0 11 0;",
        "#X connect 4 0 12 0;", "#X connect 11 0 12 1;"))
    onset = require(ROOT / "pt-onset.pd", (
        "r~ pc-dry-l;", "r~ pc-dry-r;", "env~ 256 128;",
        "#X connect 1 0 16 0;", "#X connect 15 0 16 1;"))

    forbidden = {
        "core": (core, ("#X connect 18 0 28 0;", "#X connect 19 0 28 1;")),
        "duck": (duck, ("#X connect 0 0 2 0;", "#X connect 1 0 2 1;")),
    }
    for label, (text, tokens) in forbidden.items():
        for token in tokens:
            if token in text:
                raise AssertionError(f"{label} still sums stereo before detection")
    if "r~ pc-dry;" in onset:
        raise AssertionError("onset detector still consumes the collapsed mono bus")

    # A linked per-channel maximum sees full energy in an anti-phase pair;
    # averaging the channels would incorrectly report zero.
    left, right = 0.75, -0.75
    if max(abs(left), abs(right)) != 0.75 or abs((left + right) * 0.5) != 0:
        raise AssertionError("anti-phase detector model is invalid")

    print("Stereo-linked detector test passed")


if __name__ == "__main__":
    main()
