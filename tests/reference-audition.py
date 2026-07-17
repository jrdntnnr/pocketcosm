#!/usr/bin/env python3
"""Validate non-destructive access to the four listening candidates."""

import importlib.util
import pathlib


ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_reference", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ui = load_ui()
    live_before = (ROOT / "presets.txt").read_bytes()

    class Harness:
        recall_reference = ui.PocketcosmUI.recall_reference
        edit_layout = ui.PocketcosmUI.edit_layout
        pointer_down = ui.PocketcosmUI.pointer_down

        def __init__(self):
            self.state = dict(ui.DEFAULTS)
            self.values = []
            self.actions = []
            self.page = 2
            self.project_name_mode = None
            self.edit_view = 0
            self.reference_mode = False
            self.preset_bank = 0
            self.drag = None
            self.subdiv = 0
            self.revstyle = 0

        def set_value(self, key, value):
            self.state[key] = float(value)
            self.values.append((key, float(value)))

        def action_value(self, key, value):
            self.actions.append((key, float(value)))

        def flash(self, _key):
            pass

    harness = Harness()
    for slot, seed in enumerate(ui.REFERENCE_SEEDS):
        if not harness.recall_reference(slot):
            raise SystemExit(f"reference slot {slot + 1} was rejected")
        if harness.state["ambient_seed"] != seed:
            raise SystemExit(f"reference slot {slot + 1} did not set its deterministic seed")
    if harness.recall_reference(4):
        raise SystemExit("an unapproved fifth reference slot was accepted")
    if harness.actions != [("reference_recall", float(slot)) for slot in range(4)]:
        raise SystemExit(f"reference recall emitted unexpected actions: {harness.actions}")

    layout = harness.edit_layout()
    reference = layout["reference"]
    if reference.left < 18 or reference.right > 622 or reference.top < 65 or reference.bottom > 417:
        raise SystemExit("REFERENCE touch target escaped safe bounds")
    if any(reference.colliderect(rect) for rect in layout["presets"] + layout["params"]):
        raise SystemExit("REFERENCE touch target overlaps another control")

    touch = Harness()
    touch.pointer_down(touch.edit_layout()["reference"].center)
    if not touch.reference_mode or touch.actions != [("reference_recall", 0.0)]:
        raise SystemExit("REFERENCE touchscreen target did not enter and audition slot 1")

    rows = [line.split() for line in (ROOT / "tests" / "factory-presets.txt").read_text().splitlines()]
    if len(rows) != 16 or any(len(row) != 30 for row in rows):
        raise SystemExit("reference source does not preserve the 16x30 preset format")
    expected_profiles = ((0, 0), (0, 1), (5, 0), (0, 2))
    if tuple((int(float(row[0])), int(float(row[1]))) for row in rows[:4]) != expected_profiles:
        raise SystemExit("the four reference slots no longer map to the intended hero processors")
    if float(rows[0][11]) > 100:
        raise SystemExit("Infinite Glass reopens the protected high-frequency noise floor")

    presets_patch = (ROOT / "pt-presets.pd").read_text(encoding="utf-8")
    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    required = ("text define pc-factory-presets", "tests/factory-presets.txt",
                "r pc-factory-recall", "text get pc-factory-presets")
    if any(token not in presets_patch for token in required):
        raise SystemExit("read-only factory bank is not fully wired")
    if "ambient_panic reference_recall" not in bridge or "s pc-factory-recall" not in bridge:
        raise SystemExit("reference recall is missing from the UI action bridge")
    if (ROOT / "presets.txt").read_bytes() != live_before:
        raise SystemExit("reference audition modified live user presets")

    print("Read-only reference audition test passed")


if __name__ == "__main__":
    main()
