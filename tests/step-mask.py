#!/usr/bin/env python3
"""Contract test for the shared deterministic 16-step mask editor model."""

from __future__ import annotations

import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState  # noqa: E402
from pocketcosm_steps import MaskPatternState, normalize_mask_pattern  # noqa: E402
from pocketcosm_ui_shell import step_mask_controls, validate_touch_geometry  # noqa: E402


def main():
    first = MaskPatternState()
    second = MaskPatternState()
    original = first.to_dict()["steps"]
    if first.randomize() != second.randomize():
        raise SystemExit("mask regeneration is not deterministic for a saved seed")
    regenerated = list(first.steps)
    if regenerated == original or not any(regenerated):
        raise SystemExit("mask regeneration did not create a useful new pattern")
    if not first.can_undo or not first.undo() or first.steps != original:
        raise SystemExit("mask regenerate undo did not restore the previous pattern")
    if not first.undo() or first.steps != regenerated:
        raise SystemExit("mask undo is not a safe one-level toggle")
    first.transform("even")
    if first.steps != [index % 2 == 0 for index in range(16)]:
        raise SystemExit("mask transform failed")

    malformed = normalize_mask_pattern({
        "version": 1, "steps": "bad", "seed": float("nan"),
        "undo_steps": [1, 0],
    })
    if len(malformed["steps"]) != 16 or not all(malformed["steps"]):
        raise SystemExit("malformed mask did not normalize safely")

    state = EffectParameterState()
    document = first.to_dict()
    for identity in ((2, 0), (2, 1), (3, 0)):
        if not state.set_pattern(identity, 2, document):
            raise SystemExit(f"effect {identity} rejected shared mask persistence")
    restored = EffectParameterState(state.to_dict())
    for identity in ((2, 0), (2, 1), (3, 0)):
        if restored.pattern(identity, 2) != document:
            raise SystemExit(f"effect {identity} lost its shared mask")
    if restored.pattern((1, 0), 2) is not None:
        raise SystemExit("mask persistence leaked into an unclocked effect")

    failures = validate_touch_geometry(step_mask_controls())
    if failures:
        raise SystemExit(f"shared mask editor has unsafe targets: {failures}")

    print("Shared deterministic step-mask contract test passed")


if __name__ == "__main__":
    main()
