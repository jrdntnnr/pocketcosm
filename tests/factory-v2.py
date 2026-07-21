#!/usr/bin/env python3
"""Validate the immutable deep-engine Factory V2 bank and recall path."""

from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_factory import (  # noqa: E402
    FACTORY_PRESETS,
    FACTORY_PRESET_VERSION,
    factory_bridge_values,
    factory_identity,
    factory_pattern,
)
from pocketcosm_ui_shell import (  # noqa: E402
    factory_sound_controls,
    sound_home_controls,
    validate_touch_geometry,
)


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui_factory_v2", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    if FACTORY_PRESET_VERSION != 1 or len(FACTORY_PRESETS) != 16:
        raise SystemExit("Factory V2 bank is not a versioned 16-sound set")
    if len({preset.name for preset in FACTORY_PRESETS}) != 16:
        raise SystemExit("Factory V2 contains duplicate names")
    if not any(control.key == "sound_factory" for control in sound_home_controls()):
        raise SystemExit("Sound Home does not expose Factory V2")
    failures = validate_touch_geometry(sound_home_controls())
    if failures:
        raise SystemExit(f"six-row Sound Home is not touch-safe: {failures}")
    for page in range(2):
        failures = validate_touch_geometry(factory_sound_controls(page, 16))
        if failures:
            raise SystemExit(f"Factory V2 page {page + 1} is not touch-safe: {failures}")

    rows = [line.split() for line in (ROOT / "factory-v2-presets.txt").read_text().splitlines()]
    if len(rows) != 16 or any(len(row) != 30 for row in rows):
        raise SystemExit("Factory V2 base bank is not 16×30 compatibility data")
    for index, (row, preset) in enumerate(zip(rows, FACTORY_PRESETS)):
        if (int(float(row[0])), int(float(row[1]))) != (preset.mode, preset.variant):
            raise SystemExit(f"Factory V2 row {index + 1} targets the wrong engine")
        values = factory_bridge_values(index)
        if factory_identity(index) is not None and len(values) < 10:
            raise SystemExit(f"Factory V2 sound {index + 1} lacks deep topology")

    patterned = {index for index in range(16) if factory_pattern(index) is not None}
    if patterned != {4, 6, 7, 8, 9, 14}:
        raise SystemExit(f"Factory V2 authored-pattern coverage changed: {patterned}")
    canonical = {factory_identity(index) for index in range(16)}
    if not set((
        (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
        (2, 0), (2, 1), (2, 2), (3, 0), (3, 1), None,
    )).issubset(canonical):
        raise SystemExit("Factory V2 does not cover every canonical family plus reverse")

    old_reference = (ROOT / "tests" / "factory-presets.txt").read_bytes()
    user_presets = (ROOT / "presets.txt").read_bytes()
    ui = load_ui()

    class Harness:
        recall_factory_v2 = ui.PocketcosmUI.recall_factory_v2

        def __init__(self):
            self.factory_slot = None
            self.pending_factory_recall = None
            self.actions = []
            self.remembered = 0
            self.flashes = []

        def remember_current_sound(self):
            self.remembered += 1

        def action_value(self, key, value):
            self.actions.append((key, value))

        def flash(self, key):
            self.flashes.append(key)

    harness = Harness()
    for slot in range(16):
        harness.recall_factory_v2(slot)
    if harness.actions != [("factory_v2_recall", slot) for slot in range(16)]:
        raise SystemExit("Factory V2 UI recall does not reach the dedicated action")
    if harness.remembered != 16 or harness.factory_slot != 15:
        raise SystemExit("Factory V2 recall does not preserve the departing sound")

    class ApplyHarness:
        apply_factory_v2 = ui.PocketcosmUI.apply_factory_v2
        set_value = ui.PocketcosmUI.set_value
        active_effect = ui.PocketcosmUI.active_effect
        active_variation = ui.PocketcosmUI.active_variation

        def __init__(self):
            self.state = dict(ui.DEFAULTS)
            self.previous = dict(self.state)
            self.effect_parameters = ui.EffectParameterState()
            self.sub = [0] * len(ui.ENGINE_NAMES)
            self.bank = 0
            self.bank_effect = [0, 0, 0, 0]
            self.effect_variation = [
                [0 for _effect in effects] for effects in ui.BANK_EFFECTS
            ]
            self.motion_base = {key: self.state[key] for key in ui.PARAM_KEYS}
            self.messages = []
            self.pattern_sends = 0
            self.baseline_resets = 0

        def send(self, message):
            self.messages.append(message)

        def _send_deep_pattern(self):
            self.pattern_sends += 1

        def ensure_deep_edit_session(self, *, force=False):
            self.baseline_resets += int(force)

    apply_harness = ApplyHarness()
    expected_pattern_sends = 0
    for slot, preset in enumerate(FACTORY_PRESETS):
        apply_harness.apply_factory_v2(slot)
        if (round(apply_harness.state["mode"]), round(apply_harness.state["variant"])) != (
                preset.mode, preset.variant):
            raise SystemExit(f"Factory V2 sound {slot + 1} did not select its engine")
        identity = factory_identity(slot)
        expected_variation = preset.variation if identity is not None else 0
        if round(apply_harness.state["effect_variation"]) != expected_variation:
            raise SystemExit(f"Factory V2 sound {slot + 1} did not select its behaviour")
        for key, expected in factory_bridge_values(slot).items():
            if abs(float(apply_harness.state[key]) - float(expected)) > 1e-6:
                raise SystemExit(
                    f"Factory V2 sound {slot + 1} failed to apply {key}: "
                    f"{apply_harness.state[key]} != {expected}"
                )
        pattern = factory_pattern(slot)
        if pattern is not None:
            expected_pattern_sends += 1
            if apply_harness.effect_parameters.pattern(
                    identity, preset.variation) != pattern:
                raise SystemExit(f"Factory V2 sound {slot + 1} lost its authored pattern")
        if any(abs(apply_harness.motion_base[key] - apply_harness.state[key]) > 1e-9
               for key in ui.PARAM_KEYS):
            raise SystemExit(f"Factory V2 sound {slot + 1} left stale Motion bases")
    if apply_harness.pattern_sends != expected_pattern_sends:
        raise SystemExit("Factory V2 did not transmit each authored construction")
    if apply_harness.baseline_resets != len(FACTORY_PRESETS):
        raise SystemExit("Factory V2 did not establish clean deep-edit baselines")
    if (ROOT / "tests" / "factory-presets.txt").read_bytes() != old_reference:
        raise SystemExit("Factory V2 modified the read-only legacy references")
    if (ROOT / "presets.txt").read_bytes() != user_presets:
        raise SystemExit("Factory V2 audition modified user presets")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    pd_presets = (ROOT / "pt-presets.pd").read_text(encoding="utf-8")
    for token in (
        "factory_v2_recall", "s pc-factory-v2-recall",
        "#X connect 309 3 402 0;", "#X connect 309 4 167 0;",
    ):
        if token not in bridge:
            raise SystemExit(f"Factory V2 action bridge is missing {token}")
    for token in (
        "text define pc-factory-v2-presets", "factory-v2-presets.txt",
        "r pc-factory-v2-recall", "text get pc-factory-v2-presets",
    ):
        if token not in pd_presets:
            raise SystemExit(f"Factory V2 Pd recall is missing {token}")

    print("Immutable deep-engine Factory V2 test passed")


if __name__ == "__main__":
    main()
