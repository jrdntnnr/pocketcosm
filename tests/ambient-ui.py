#!/usr/bin/env python3
"""Validate the ambient-first 640x480 performance surface without opening SDL."""

import importlib.util
import pathlib


ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_ambient", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ui = load_ui()

    class Motion:
        gesture_armed = False

    class Harness:
        perform_layout = ui.PocketcosmUI.perform_layout
        pointer_down = ui.PocketcosmUI.pointer_down
        toggle = ui.PocketcosmUI.toggle
        toggle_ambient_capture = ui.PocketcosmUI.toggle_ambient_capture
        toggle_wet_only = ui.PocketcosmUI.toggle_wet_only
        performance_xy_spec = ui.PocketcosmUI.performance_xy_spec
        set_performance_value = ui.PocketcosmUI.set_performance_value
        _fader_value = ui.PocketcosmUI._fader_value
        denormalized = staticmethod(ui.PocketcosmUI.denormalized)

        def __init__(self):
            self.state = dict(ui.DEFAULTS, mode=0, variant=0)
            self.page = 0
            self.bank = 1
            self.bank_effect = [0, 0, 0, 0]
            self.effect_variation = [[0 for _ in effects] for effects in ui.BANK_EFFECTS]
            self.motion = Motion()
            self.drag = None
            self.actions = []
            self.sent = []

        def active_effect(self):
            return ui.bank_effect_for_engine(self.state["mode"], self.state["variant"])

        def select_bank(self, _bank):
            raise AssertionError("action touch overlapped a bank target")

        def select_effect(self, _bank, _effect):
            raise AssertionError("action touch overlapped an effect target")

        def select_variation(self, _variation):
            raise AssertionError("action touch overlapped a variation target")

        def set_value(self, key, value):
            self.state[key] = float(value)
            self.sent.append((key, float(value)))

        def action(self, key):
            self.actions.append(key)

        def flash(self, _key):
            pass

    controller = Harness()
    layout = controller.perform_layout()
    primary = layout["faders"] + layout["actions"] + [layout["pad"]]
    if any(rect.left < 18 or rect.right > 622 or rect.top < 65 or rect.bottom > 417
           for rect in primary):
        raise SystemExit("ambient primary control escaped the touchscreen safe bounds")
    if any(rect.height < 37 or rect.width < 140 for rect in primary):
        raise SystemExit("ambient primary control is too small for the established touch targets")
    if controller.performance_xy_spec() != ui.AMBIENT_XY_SPEC:
        raise SystemExit("BLOOM did not expose EVOLUTION x REGENERATE")
    if tuple(item[1] for item in ui.PERFORM_SLIDERS) != ("TIME", "SPACE", "TONE", "MIX"):
        raise SystemExit("performance faders are not the ambient semantic set")

    controller.pointer_down(layout["actions"][0].center)
    controller.pointer_down(layout["actions"][1].center)
    controller.pointer_down(layout["actions"][2].center)
    controller.pointer_down(layout["actions"][3].center)
    if controller.state["freeze"] != 1:
        raise SystemExit("HOLD touch did not latch")
    if controller.state["ambient_capture"] != 0:
        raise SystemExit("CAPTURE touch did not lock the reservoir")
    if controller.state["source_monitor"] != 0 or controller.state["loop_monitor"] != 0:
        raise SystemExit("WET ONLY did not mute both direct paths")
    if controller.actions != ["ambient_panic"]:
        raise SystemExit(f"PANIC touch emitted the wrong action: {controller.actions}")

    controller.sent = []
    controller._fader_value(layout["faders"][0], ui.PERFORM_SLIDERS[0], layout["faders"][0].right)
    sent = {key for key, _value in controller.sent}
    if not {"ambient_time", "grain", "delay"}.issubset(sent):
        raise SystemExit(f"TIME did not mirror to the legacy WARP controls: {sent}")
    controller.sent = []
    controller.set_performance_value("ambient_regenerate", 1.0)
    if controller.sent[-1] != ("ambient_regenerate", 1.0):
        raise SystemExit("legacy WARP mirroring capped ambient regeneration")
    if ("feedback", 0.97) not in controller.sent:
        raise SystemExit("full ambient regeneration did not preserve WARP's safe limit")

    print("Ambient performance UI test passed")


if __name__ == "__main__":
    main()
