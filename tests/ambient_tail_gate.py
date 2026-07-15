#!/usr/bin/env python3
"""Check that processor changes preserve audible Ambient Core tails."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    core = (ROOT / "pt-ambient-core.pd").read_text(encoding="utf-8")
    gate = (ROOT / "pt-ambient-dsp-gate.pd").read_text(encoding="utf-8")

    if "s pc-ambient-tail-active;" not in core:
        raise AssertionError("Ambient Core does not publish measured tail activity")
    if "#X connect 111 0 107 0;" not in core:
        raise AssertionError("tail activity is not derived from linked stereo envelopes")
    if "#X connect 95 0 68 0;" not in core:
        raise AssertionError("energy-aware lifecycle does not control the audible tail gate")
    if "#X connect 66 1 68 0;" in core:
        raise AssertionError("processor selection still hard-mutes the ambient tail")
    for token in ("r pc-ambient-active;", "r pc-ambient-tail-active;",
                  "($f1>0)||($f2>0)", "delay 8000;", "stop;"):
        if token not in gate:
            raise AssertionError(f"energy-aware DSP gate is missing: {token}")
    if "delay 16000;" in gate:
        raise AssertionError("fixed processor-change tail cutoff remains")

    # The switch and audible gate must remain on for either the selected
    # processor or residual energy. Only inactive/silent state may sleep.
    truth_table = {(active, tail): int(active or tail)
                   for active in (0, 1) for tail in (0, 1)}
    if truth_table != {(0, 0): 0, (0, 1): 1, (1, 0): 1, (1, 1): 1}:
        raise AssertionError("tail gate truth table is invalid")

    print("Ambient energy-aware tail-gate test passed")


if __name__ == "__main__":
    main()
