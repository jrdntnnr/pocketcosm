#!/usr/bin/env python3
"""Validate the staged four-bank/11-effect UI-to-engine compatibility map."""

import importlib.util
import pathlib


ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ui = load_ui()
    expected = (
        ("MICRO LOOP", ("MOSAIC", "SEQ", "GLIDE")),
        ("GRANULES", ("BLOOM", "TUNNEL", "CONSTELLATION")),
        ("GLITCH", ("BLOCKS", "INTERRUPT", "ARP")),
        ("MULTI DELAY", ("PATTERN", "WARP")),
    )
    actual = tuple(
        (bank, tuple(effect[0] for effect in effects))
        for bank, effects in zip(ui.BANK_NAMES, ui.BANK_EFFECTS)
    )
    if actual != expected:
        raise SystemExit(f"unexpected canonical bank map: {actual}")
    if sum(map(len, ui.BANK_EFFECTS)) != 11:
        raise SystemExit("canonical bank map must expose exactly eleven effects")
    expected_micro_variations = (
        ("SHARDS", "OCTAVES", "FIFTHS", "DRIFT"),
        ("GRID", "SKIP", "BURST", "SPARSE"),
        ("RISE", "FALL", "PENDULUM", "SCATTER"),
    )
    if ui.MICRO_VARIATION_NAMES != expected_micro_variations:
        raise SystemExit("unexpected Micro Loop variation map")
    macro_signatures = {
        tuple(sorted(macro.items()))
        for effect in ui.MICRO_VARIATION_MACROS
        for macro in effect
    }
    if len(macro_signatures) != 12:
        raise SystemExit("Micro Loop variation macros are not distinct")
    expected_granule_variations = (
        ("MIST", "BLOOM", "PULSE", "BACKWASH"),
        ("DRONE", "DESCEND", "RESONATE", "INFINITE"),
        ("FORWARD", "REVERSE", "ALTERNATE", "RANDOM"),
    )
    if ui.GRANULE_VARIATION_NAMES != expected_granule_variations:
        raise SystemExit("unexpected Granules variation map")
    granule_signatures = {
        tuple(sorted(macro.items()))
        for effect in ui.GRANULE_VARIATION_MACROS
        for macro in effect
    }
    if len(granule_signatures) != 12:
        raise SystemExit("Granules variation macros are not distinct")
    expected_glitch_variations = (
        ("QUARTERS", "SYNCOPATE", "TUMBLE", "FRACTURE"),
        ("GATE", "STUTTER", "BURST", "CHANCE"),
        ("UPWARD", "DOWNWARD", "BOUNCE", "RANDOM"),
    )
    if ui.GLITCH_VARIATION_NAMES != expected_glitch_variations:
        raise SystemExit("unexpected Glitch variation map")
    glitch_signatures = {
        tuple(sorted(macro.items()))
        for effect in ui.GLITCH_VARIATION_MACROS
        for macro in effect
    }
    if len(glitch_signatures) != 12:
        raise SystemExit("Glitch variation macros are not distinct")
    expected_multidelay_variations = (
        ("STRAIGHT", "PINGPONG", "CASCADE", "POLY"),
        ("CLASSIC", "BEND", "ORBIT", "MELT"),
    )
    if ui.MULTIDELAY_VARIATION_NAMES != expected_multidelay_variations:
        raise SystemExit("unexpected Multi Delay variation map")
    multidelay_signatures = {
        tuple(sorted(macro.items()))
        for effect in ui.MULTIDELAY_VARIATION_MACROS
        for macro in effect
    }
    if len(multidelay_signatures) != 8:
        raise SystemExit("Multi Delay variation macros are not distinct")

    targets = set()
    for bank, effects in enumerate(ui.BANK_EFFECTS):
        for effect in range(len(effects)):
            target = ui.bank_effect_target(bank, effect)
            if target in targets:
                raise SystemExit(f"duplicate canonical engine target: {target}")
            targets.add(target)
            if ui.bank_effect_for_engine(*target) != (bank, effect):
                raise SystemExit(f"target does not round-trip: {(bank, effect, target)}")

    # Legacy states remain recallable and explicitly labelled, but no longer
    # impersonate one of the eleven canonical effect identities.
    legacy = {
        (1, 2): ("CHOP", 2),
        (2, 1): ("ARP DOWN", 2),
        (2, 2): ("ARP RANDOM", 2),
        (3, 0): ("TAPE REVERSE", 3),
        (3, 1): ("REVERSE SWELL", 3),
        (3, 2): ("REVERSE WARP", 3),
        (4, 1): ("PING", 3),
    }
    for engine, label in legacy.items():
        if ui.bank_effect_for_engine(*engine) is not None:
            raise SystemExit(f"legacy engine still impersonates a canonical effect: {engine}")
        if ui.legacy_effect_for_engine(*engine) != label:
            raise SystemExit(f"legacy engine lost its explicit identity: {engine}")

    preset_rows = [
        [float(value.rstrip(";")) for value in line.split()]
        for line in (ROOT / "tests" / "factory-presets.txt").read_text().splitlines()
    ]
    canonical = sum(
        ui.bank_effect_for_engine(row[0], row[1]) is not None
        for row in preset_rows
    )
    legacy_presets = sum(
        ui.legacy_effect_for_engine(row[0], row[1]) is not None
        for row in preset_rows
    )
    if canonical != 12 or legacy_presets != 4:
        raise SystemExit(
            f"expected 12 canonical and 4 explicit legacy presets, got "
            f"{canonical} canonical/{legacy_presets} legacy"
        )

    class Harness:
        active_effect = ui.PocketcosmUI.active_effect
        active_variation = ui.PocketcosmUI.active_variation
        remember_current_sound = ui.PocketcosmUI.remember_current_sound
        select_effect = ui.PocketcosmUI.select_effect
        select_bank = ui.PocketcosmUI.select_bank
        select_variation = ui.PocketcosmUI.select_variation
        perform_layout = ui.PocketcosmUI.perform_layout
        update_xy = ui.PocketcosmUI.update_xy
        performance_xy_spec = ui.PocketcosmUI.performance_xy_spec
        set_performance_value = ui.PocketcosmUI.set_performance_value
        cycle_event_direction = ui.PocketcosmUI.cycle_event_direction
        send_mask_pattern = ui.PocketcosmUI.send_mask_pattern
        denormalized = staticmethod(ui.PocketcosmUI.denormalized)

        def __init__(self):
            self.state = dict(ui.DEFAULTS)
            self.bank = 1
            self.bank_effect = [0, 0, 0, 0]
            self.effect_variation = [[0 for _ in effects] for effects in ui.BANK_EFFECTS]
            self.sub = [0, 0, 0, 0, 0, 0]
            self.effect_mem = {}
            self.variation_mem = {}
            self.effect_parameters = ui.EffectParameterState()
            self.mask_undo = {}
            self.actions = []
            self.messages = []
            self.set_keys = []

        def action(self, key):
            self.actions.append(key)

        def send(self, message):
            self.messages.append(message)

        def set_value(self, key, value):
            self.state[key] = float(value)
            self.set_keys.append(key)

    controller = Harness()
    for bank, effects in enumerate(ui.BANK_EFFECTS):
        controller.select_bank(bank)
        for effect in range(len(effects)):
            controller.select_effect(bank, effect)
            if controller.active_effect() != (bank, effect):
                raise SystemExit(f"selection failed for {(bank, effect)}")
        layout = controller.perform_layout()
        if len(layout["tabs"]) != 4 or len(layout["effects"]) != len(effects):
            raise SystemExit(f"touch layout does not match bank {bank}")
        if len(layout["actions"]) != 4 or any(r.width < 140 or r.height < 50 for r in layout["actions"]):
            raise SystemExit("performance actions are not touch-safe")
        expected_variations = 4 if bank in ui.VARIATION_NAMES_BY_BANK else 0
        if len(layout["variations"]) != expected_variations:
            raise SystemExit(f"variation touch layout does not match bank {bank}")
        controls = layout["tabs"] + layout["effects"] + layout["variations"]
        if any(rect.width < 100 or rect.left < 18 or rect.right > 622 for rect in controls):
            raise SystemExit(f"invalid touch target in bank {bank}")

    for bank in ui.VARIATION_NAMES_BY_BANK:
        for effect in range(len(ui.BANK_EFFECTS[bank])):
            controller.select_effect(bank, effect)
            for variation in range(4):
                controller.select_variation(variation)
                if controller.active_variation() != variation:
                    raise SystemExit(
                        f"variation selection failed for {(bank, effect, variation)}"
                    )
                if controller.state["effect_variation"] != variation:
                    raise SystemExit("variation was not sent to the DSP state")

    controller.select_effect(0, 0)
    controller.select_variation(2)
    controller.state["mix"] = 0.444
    controller.select_variation(3)
    controller.select_variation(2)
    if controller.state["mix"] != 0.444:
        raise SystemExit("per-variation edited parameter memory was not restored")

    controller.select_effect(1, 2)
    controller.select_variation(1)
    controller.state["texture"] = 0.234
    controller.select_variation(3)
    controller.select_variation(1)
    if controller.state["texture"] != 0.234:
        raise SystemExit("Granules variation parameter memory was not restored")

    controller.select_effect(2, 1)
    controller.select_variation(2)
    controller.state["grain"] = 83.0
    controller.select_variation(3)
    controller.select_variation(2)
    if controller.state["grain"] != 83.0:
        raise SystemExit("Glitch variation parameter memory was not restored")

    controller.select_effect(3, 1)
    controller.select_variation(1)
    controller.state["feedback"] = 0.543
    controller.select_variation(3)
    controller.select_variation(1)
    if controller.state["feedback"] != 0.543:
        raise SystemExit("Multi Delay variation parameter memory was not restored")

    controller.select_effect(1, 0)
    controller.state["mix"] = 0.333
    controller.select_effect(0, 0)
    controller.select_effect(1, 0)
    if controller.state["mix"] != 0.333:
        raise SystemExit("per-effect edited parameter memory was not restored")
    if not controller.actions or set(controller.actions) != {"transition"}:
        raise SystemExit("canonical selection did not use transition envelopes")

    for expected in (1, 2, 3, 0):
        controller.cycle_event_direction()
        if controller.state["event_direction"] != expected:
            raise SystemExit("global event direction did not cycle deterministically")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text()
    if "event_direction" not in bridge or "pc-event-direction-mode" not in bridge:
        raise SystemExit("global event direction is missing from the UI bridge")

    # Hero processors use the semantic EVOLUTION x REGENERATE surface and
    # mirror those controls to legacy parameters for WARP compatibility.
    for mode, variant in ((0, 0), (0, 1), (0, 2), (5, 0), (4, 2)):
        controller.state["mode"] = mode
        controller.state["variant"] = variant
        if controller.performance_xy_spec() != ui.AMBIENT_XY_SPEC:
            raise SystemExit(f"hero {(mode, variant)} did not select the ambient XY surface")
        controller.set_keys = []
        pad = controller.perform_layout()["pad"]
        controller.update_xy((pad.x + round(pad.width * 0.8),
                              pad.y + round(pad.height * 0.2)))
        for key in ("ambient_evolution", "ambient_regenerate",
                    "density", "texture", "feedback"):
            if key not in controller.set_keys:
                raise SystemExit(f"ambient XY did not update {key}: {controller.set_keys}")

    # Non-hero legacy processors retain their established multiparameter pad.
    controller.state["mode"] = 1
    controller.state["variant"] = 0
    axes = ui.XY_SPECS[1]
    controller.set_keys = []
    pad = controller.perform_layout()["pad"]
    controller.update_xy((pad.x + round(pad.width * 0.8),
                          pad.y + round(pad.height * 0.2)))
    expected_keys = [target[0] for axis in axes for target in axis[1:]]
    if controller.set_keys != expected_keys:
        raise SystemExit("legacy XY surface lost its advertised macro targets")

    for mode in (0, 1, 2, 4, 5):
        shape = {target[0] for target in ui.XY_SPECS[mode][0][1:]}
        activity = {target[0] for target in ui.XY_SPECS[mode][1][1:]}
        if not {"grain", "texture"}.issubset(shape):
            raise SystemExit(f"mode {mode} Shape does not control shared phrase geometry")
        if not {"density", "onset"}.issubset(activity):
            raise SystemExit(f"mode {mode} Activity does not control shared event scheduling")
    print("Four-bank/11-effect mapping test passed")


if __name__ == "__main__":
    main()
