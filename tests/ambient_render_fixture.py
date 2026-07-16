#!/usr/bin/env python3
"""Validate the deterministic musical stimulus used by ambient renders."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    chord = (ROOT / "tests/pt-test-chord.pd").read_text(encoding="utf-8")
    for frequency in ("osc~ 110;", "osc~ 164.8138;", "osc~ 220;", "osc~ 246.9417;"):
        if frequency not in chord:
            raise AssertionError(f"reference add9 chord lacks {frequency}")
    for bus in ("throw~ pc-layers-pre-l;", "throw~ pc-layers-pre-r;"):
        if bus not in chord:
            raise AssertionError(f"reference chord is not summed into the true-stereo input bus: {bus}")
    if "s~ pc-layers-pre-" in chord:
        raise AssertionError("reference chord conflicts with the layer mixer's owned signal bus")
    if "0 0 \\, 1 40 200 \\, 0 500 2500;" not in chord:
        raise AssertionError("reference chord does not end with a bounded three-second decay")
    if chord.count("*~ 0.32;") != 2:
        raise AssertionError("reference chord lacks bounded stereo output gain")

    for name in ("render-ambient-core.pd", "render-ambient-hero.pd",
                 "render-ambient-hold.pd"):
        patch = (ROOT / "tests" / name).read_text(encoding="utf-8")
        if "tests/pt-test-chord;" not in patch:
            raise AssertionError(f"{name} does not use the musical reference source")
        if "pc-demo 1" in patch:
            raise AssertionError(f"{name} still enables the noise/sine demo source")
        if "pc-demo 0" not in patch:
            raise AssertionError(f"{name} does not explicitly silence demo input")

    hero = (ROOT / "tests/render-ambient-hero.pd").read_text(encoding="utf-8")
    for token in ("r pc-test-mode;", "r pc-test-variant;", "delay 120;",
                  "s pc-mode;", "s pc-variant;"):
        if token not in hero:
            raise AssertionError(f"hero fixture cannot select processors after init: {token}")

    print("Ambient musical render-fixture test passed")


if __name__ == "__main__":
    main()
