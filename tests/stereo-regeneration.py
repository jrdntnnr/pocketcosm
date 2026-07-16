#!/usr/bin/env python3
"""Static and numerical checks for the protected legacy stereo return."""

from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent.parent


def require(text, fragment, label):
    if fragment not in text:
        raise AssertionError(f"missing {label}: {fragment}")


def main():
    output = (ROOT / "pt-output.pd").read_text(encoding="utf-8")
    source = (ROOT / "pt-source.pd").read_text(encoding="utf-8")
    regen = (ROOT / "pt-stereo-regeneration.pd").read_text(encoding="utf-8")

    require(output, "pt-stereo-regeneration;", "stereo return abstraction")
    require(output, "s~ pc-feedback-audio-l;", "left return send")
    require(output, "s~ pc-feedback-audio-r;", "right return send")
    require(output, "expr if(($f1==4)&&(round($f2)==2)\\,4\\,1);",
            "WARP-only audible makeup")
    for connection in ("#X connect 14 0 123 0;", "#X connect 15 0 123 1;",
                       "#X connect 14 0 133 0;", "#X connect 15 0 134 0;",
                       "#X connect 133 0 121 0;", "#X connect 134 0 122 0;"):
        require(output, connection, "post-regeneration WARP makeup routing")
    if "#X connect 133 0 123 0;" in output or "#X connect 134 0 123 1;" in output:
        raise AssertionError("WARP audible makeup increases legacy regeneration loop gain")
    require(source, "r~ pc-feedback-audio-l;", "left return receive")
    require(source, "r~ pc-feedback-audio-r;", "right return receive")
    if "r~ pc-feedback-audio;" in source:
        raise AssertionError("source still consumes the collapsed mono return")

    for fragment in ("*~ 0.88;", "*~ 0.12;", "*~ -0.12;", "hip~ 60;",
                     "lop~ 7000;", "tanh($v1*0.9)/0.9"):
        require(regen, fragment, "protected cross-coupled return stage")

    matrix = np.array([[0.88, 0.12], [-0.12, 0.88]])
    left_impulse = matrix @ np.array([1.0, 0.0])
    right_impulse = matrix @ np.array([0.0, 1.0])
    if np.allclose(left_impulse[0], left_impulse[1]):
        raise AssertionError("left-only energy collapses to identical channels")
    if np.allclose(right_impulse[0], right_impulse[1]):
        raise AssertionError("right-only energy collapses to identical channels")
    if np.linalg.norm(matrix, 2) > 0.9:
        raise AssertionError("cross-coupling matrix adds loop gain")
    if abs(np.linalg.det(matrix)) < 0.5:
        raise AssertionError("cross-coupling matrix destroys stereo independence")

    print("Protected stereo regeneration test passed")


if __name__ == "__main__":
    main()
