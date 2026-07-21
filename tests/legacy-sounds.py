#!/usr/bin/env python3
"""Validate intentional, editable, non-destructive legacy sound access."""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_legacy import (  # noqa: E402
    LEGACY_SOUNDS,
    LEGACY_STATE_KEYS,
    legacy_group,
    legacy_schema,
    migrate_legacy_preset,
)
from pocketcosm_midi import midi_destinations_for_legacy  # noqa: E402
from pocketcosm_motion import MotionEngine, MotionPresetStore, PARAM_KEYS  # noqa: E402
from pocketcosm_projects import PROJECT_STATE_KEYS  # noqa: E402
from pocketcosm_ui_shell import (  # noqa: E402
    legacy_sound_controls,
    sound_home_controls,
    validate_touch_geometry,
)


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui_legacy", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ui = load_ui()
    expected = (
        ("CHOP", 1, 2), ("ARP DOWN", 2, 1), ("ARP RANDOM", 2, 2),
        ("TAPE REVERSE", 3, 0), ("REVERSE SWELL", 3, 1),
        ("REVERSE WARP", 3, 2), ("PING", 4, 1),
    )
    actual = tuple((sound.label, sound.mode, sound.variant) for sound in LEGACY_SOUNDS)
    if actual != expected:
        raise SystemExit(f"legacy selector map changed: {actual}")
    if not any(control.key == "sound_legacy" for control in sound_home_controls()):
        raise SystemExit("Sound Home has no intentional Legacy Sounds entry")
    for page in range(2):
        failures = validate_touch_geometry(
            legacy_sound_controls(page, len(LEGACY_SOUNDS))
        )
        if failures:
            raise SystemExit(f"legacy page {page + 1} is not touch-safe: {failures}")

    reverse_required = set(LEGACY_STATE_KEYS)
    for sound in LEGACY_SOUNDS:
        schema = legacy_schema(sound)
        if not schema:
            raise SystemExit(f"{sound.label} has no compatibility editor")
        for group in ("CORE", "RHYTHM", "CHARACTER", "SHARED"):
            if len(legacy_group(sound, group)) > 4:
                raise SystemExit(f"{sound.label} {group} exceeds page capacity")
        if sound.family == "reverse":
            bridges = {parameter.bridge_key for parameter in schema}
            if not reverse_required.issubset(bridges):
                raise SystemExit(f"{sound.label} reverse editor is incomplete")
        midi = {destination[0] for destination in midi_destinations_for_legacy(sound)}
        if not {parameter.bridge_key for parameter in schema}.issubset(midi):
            raise SystemExit(f"{sound.label} controls are missing from MIDI")

    migrated = migrate_legacy_preset(
        LEGACY_SOUNDS[3], {"grain": 875, "delay": 1425}
    )
    if (migrated["reverse_window"], migrated["reverse_read_offset"]) != (875, 1425):
        raise SystemExit("30-value reverse preset window/offset migration is broken")

    class Harness:
        active_effect = ui.PocketcosmUI.active_effect
        active_legacy_sound = ui.PocketcosmUI.active_legacy_sound
        active_variation = ui.PocketcosmUI.active_variation
        remember_current_sound = ui.PocketcosmUI.remember_current_sound
        select_legacy_sound = ui.PocketcosmUI.select_legacy_sound
        set_performance_value = ui.PocketcosmUI.set_performance_value
        advanced_sound_specs = ui.PocketcosmUI.advanced_sound_specs

        def __init__(self):
            self.state = dict(ui.DEFAULTS)
            self.legacy_mem = {}
            self.effect_parameters = ui.EffectParameterState()
            self.effect_mem = {}
            self.variation_mem = {}
            self.effect_variation = [[0 for _ in effects] for effects in ui.BANK_EFFECTS]
            self.sub = [0] * 6
            self.advanced_group_index = 0
            self.actions = []

        def action(self, key):
            self.actions.append(key)

        def set_value(self, key, value):
            self.state[key] = float(value)

    preset_before = (ROOT / "presets.txt").read_bytes()
    harness = Harness()
    for index, sound in enumerate(LEGACY_SOUNDS):
        harness.select_legacy_sound(index)
        if harness.active_legacy_sound() != sound:
            raise SystemExit(f"{sound.label} did not select its exact engine state")
        pages, _index, _specs = harness.advanced_sound_specs()
        if not any(pages):
            raise SystemExit(f"{sound.label} could not open its editor")
    if len(harness.actions) != len(LEGACY_SOUNDS):
        raise SystemExit("legacy selections did not use transition envelopes")
    harness.select_legacy_sound(3)
    harness.set_performance_value("grain", 777)
    harness.set_performance_value("delay", 1333)
    if (harness.state["reverse_window"], harness.state["reverse_read_offset"]) != (777, 1333):
        raise SystemExit("legacy reverse Play XY does not reach window/read controls")
    if (ROOT / "presets.txt").read_bytes() != preset_before:
        raise SystemExit("auditioning legacy sounds rewrote user presets")

    if not reverse_required.issubset(PARAM_KEYS):
        raise SystemExit("reverse controls are missing from Motion scenes")
    if not reverse_required.issubset(PROJECT_STATE_KEYS):
        raise SystemExit("reverse controls are missing from projects/recovery")
    with tempfile.TemporaryDirectory(prefix="pocketcosm-legacy-") as temp:
        store = MotionPresetStore(pathlib.Path(temp) / "motion.json")
        values = dict(ui.DEFAULTS, reverse_window=777, reverse_feedback_send=0.71)
        store.save_slot(3, MotionEngine(), values)
        restored = store.load_legacy_slot(3)
        if restored.get("reverse_window") != 777 or restored.get("reverse_feedback_send") != 0.71:
            raise SystemExit("reverse preset companion did not round-trip")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for key in reverse_required:
        if f"pc-{key.replace('_', '-')}" not in bridge:
            raise SystemExit(f"reverse bridge is missing {key}")
    for connection in ("#X connect 377 15 393 0;", "#X connect 393 8 166 0;"):
        if connection not in bridge:
            raise SystemExit(f"reverse bridge chain is broken: {connection}")

    reverse = (ROOT / "pt-reverse.pd").read_text(encoding="utf-8")
    migration = (ROOT / "pt-reverse-preset-migration.pd").read_text(encoding="utf-8")
    source = (ROOT / "pt-source.pd").read_text(encoding="utf-8")
    output = (ROOT / "pt-output.pd").read_text(encoding="utf-8")
    for token in (
        "pc-reverse-window", "pc-reverse-read-offset", "pc-reverse-speed-ratio",
        "pc-reverse-direction", "pc-reverse-crossfade", "pc-reverse-envelope",
        "pc-reverse-stereo-offset", "pc-reverse-feedback-send",
        "vd~ pc-memory-l", "vd~ pc-memory-r", "pc-reverse-feedback-l",
        "pc-reverse-feedback-r", "clip 0 0.9", "pt-modeswitch 3",
    ):
        if token not in reverse:
            raise SystemExit(f"truthful reverse DSP is missing {token}")
    for token in (
        "pc-preset-recall", "pc-factory-recall", "pc-grain", "pc-delay",
        "pc-reverse-window", "pc-reverse-read-offset", "spigot",
    ):
        if token not in migration:
            raise SystemExit(f"reverse preset migration is missing {token}")
    if "r~ pc-reverse-feedback-l" not in source or "r~ pc-reverse-feedback-r" not in source:
        raise SystemExit("dedicated reverse feedback does not return to memory")
    if "if($f3==3" not in output:
        raise SystemExit("legacy reverse still double-feeds global regeneration")
    compatibility = {
        "CHOP": ("pt-glitch.pd", "e_repeater"),
        "ARP DOWN": ("pt-arp.pd", "e_repeater"),
        "ARP RANDOM": ("pt-arp.pd", "e_repeater"),
        "PING": ("pt-multidelay.pd", "== 1"),
    }
    for label, (filename, token) in compatibility.items():
        if token not in (ROOT / filename).read_text(encoding="utf-8"):
            raise SystemExit(f"{label} exact compatibility DSP is missing")

    print("Intentional editable legacy sound preservation test passed")


if __name__ == "__main__":
    main()
