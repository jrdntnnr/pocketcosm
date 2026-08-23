#!/usr/bin/env python3
"""Validate touch-safe, reversible deep sound editing operations."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import tempfile

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_editing import parameter_help  # noqa: E402
from pocketcosm_effects import EFFECT_SCHEMAS  # noqa: E402
from pocketcosm_legacy import LEGACY_SOUNDS, legacy_schema  # noqa: E402
from pocketcosm_ui_shell import (  # noqa: E402
    advanced_tool_controls,
    validate_touch_geometry,
)


class FakeSocket:
    def setsockopt(self, *_args): pass
    def bind(self, *_args): pass
    def setblocking(self, *_args): pass
    def sendto(self, *_args): pass
    def close(self): pass


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui_deep_tools", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.socket.socket = lambda *_args, **_kwargs: FakeSocket()
    return module


def main():
    failures = validate_touch_geometry(advanced_tool_controls())
    if failures:
        raise SystemExit(f"deep edit tools are not touch-safe: {failures}")

    parameters = [
        parameter for schema in EFFECT_SCHEMAS.values() for parameter in schema
    ] + [
        parameter for sound in LEGACY_SOUNDS for parameter in legacy_schema(sound)
    ]
    for parameter in parameters:
        help_text = parameter_help(parameter.bridge_key, parameter.label)
        if not help_text or len(help_text) > 96:
            raise SystemExit(
                f"invalid help for {parameter.bridge_key}: {help_text!r}"
            )

    with tempfile.TemporaryDirectory(prefix="pocketcosm-deep-edit-") as temporary:
        temporary = pathlib.Path(temporary)
        os.environ.update({
            "HOME": str(temporary / "home"),
            "POCKETCOSM_RECORDING_DIR": str(temporary / "recordings"),
            "POCKETCOSM_MOTION_PRESETS": str(temporary / "motion.json"),
            "POCKETCOSM_LAYER_PRESETS": str(temporary / "layers.json"),
            "POCKETCOSM_PROJECT_ROOT": str(temporary / "projects"),
            "POCKETCOSM_MIDI_MAPPINGS": str(temporary / "midi.json"),
            "POCKETCOSM_RECOVERY_ROOT": str(temporary / "recovery"),
            "POCKETCOSM_LISTENING_REVIEWS": str(temporary / "listening.json"),
            "POCKETCOSM_CALIBRATION_PATH": str(temporary / "calibration.json"),
        })
        ui = load_ui()
        controller = ui.PocketcosmUI()
        controller.screen = pygame.Surface((640, 480))
        controller.send = lambda _message: None

        controller.select_effect(3, 1)  # WARP
        controller.open_advanced_editor()
        controller.deep_edit_selected_key = "warp_drive"
        controller.set_value("warp_drive", 0.81)
        if not controller.reset_deep_parameter():
            raise SystemExit("selected-parameter reset was unavailable")
        default_drive = next(
            parameter.default for parameter in EFFECT_SCHEMAS[(3, 1)]
            if parameter.bridge_key == "warp_drive"
        )
        if controller.state["warp_drive"] != default_drive:
            raise SystemExit("selected-parameter reset did not use schema default")
        if not controller.undo_deep_edit() or controller.state["warp_drive"] != 0.81:
            raise SystemExit("deep undo did not restore the pre-reset value")
        if not controller.undo_deep_edit() or controller.state["warp_drive"] != default_drive:
            raise SystemExit("deep undo is not a safe undo/redo toggle")

        controller.ensure_deep_edit_session(force=True)
        baseline = controller.state["warp_wow"]
        controller.begin_deep_edit()
        controller.set_value("warp_wow", 0.77)
        controller.toggle_deep_compare()
        if controller.state["warp_wow"] != baseline:
            raise SystemExit("Compare did not restore the editor-entry state")
        controller.toggle_deep_compare()
        if controller.state["warp_wow"] != 0.77:
            raise SystemExit("Compare did not return to the edited state")

        controller.set_value("warp_drive", 0.44)
        controller.copy_deep_effect()
        controller.select_variation(1)
        before_paste = controller.state["warp_drive"]
        controller.ensure_deep_edit_session(force=True)
        if not controller.paste_deep_effect() or controller.state["warp_drive"] != 0.44:
            raise SystemExit("compatible Behaviour paste did not restore copied WARP")
        if not controller.undo_deep_edit() or controller.state["warp_drive"] != before_paste:
            raise SystemExit("pasted effect could not be undone")
        controller.select_effect(3, 0)
        controller.ensure_deep_edit_session(force=True)
        if controller.can_paste_deep_effect() or controller.paste_deep_effect():
            raise SystemExit("incompatible PATTERN/WARP paste was not rejected")

        controller.select_effect(2, 2)  # ARP
        controller.select_variation(0)
        pattern = controller.effect_parameters.pattern((2, 2), 0)
        pattern["steps"][3]["ratchet"] = 4
        controller.effect_parameters.set_pattern((2, 2), 0, pattern)
        controller.ensure_deep_edit_session(force=True)
        controller.copy_deep_effect()
        controller.select_variation(1)
        controller.ensure_deep_edit_session(force=True)
        if not controller.paste_deep_effect():
            raise SystemExit("ARP pattern paste was unavailable across Behaviours")
        pasted = controller.effect_parameters.pattern((2, 2), 1)
        if pasted["steps"][3]["ratchet"] != 4:
            raise SystemExit("copy/paste omitted the effect's authored pattern")

        controller.select_legacy_sound(3)  # TAPE REVERSE
        controller.ensure_deep_edit_session(force=True)
        controller.deep_edit_selected_key = "reverse_window"
        controller.set_value("reverse_window", 1900)
        controller.reset_deep_parameter()
        if controller.state["reverse_window"] != 420:
            raise SystemExit("legacy parameter reset did not use its truthful default")

        controller.router.push("advanced_tools")
        controller.advanced_tools_page_v2()

    print("Deep edit reset/copy/compare/undo test passed")


if __name__ == "__main__":
    main()
