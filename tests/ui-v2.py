#!/usr/bin/env python3
"""Exercise the Phase 24 route stack, touch geometry, and migrated Play flow."""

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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_v2_test", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    class FakeSocket:
        def setsockopt(self, *_args):
            pass

        def bind(self, *_args):
            pass

        def setblocking(self, *_args):
            pass

        def sendto(self, *_args):
            pass

        def close(self):
            pass

    module.socket.socket = lambda *_args, **_kwargs: FakeSocket()
    return module


def center(control):
    return control.left + control.width // 2, control.top + control.height // 2


def main():
    from pocketcosm_ui_shell import (
        ROOT_ROUTES,
        RouteStack,
        advanced_sound_controls,
        advanced_sound_group_controls,
        audio_setup_controls,
        exit_controls,
        library_controls,
        loop_controls,
        loop_tool_controls,
        menu_controls,
        midi_controls,
        mix_controls,
        mix_detail_controls,
        motion_controls,
        project_action_controls,
        project_controls,
        recording_controls,
        reference_controls,
        reference_review_controls,
        play_controls,
        shell_controls,
        sound_browser_controls,
        sound_home_controls,
        validate_touch_geometry,
    )

    geometry_sets = {
        "shell": shell_controls(),
        "play": play_controls(),
        "menu": menu_controls(),
        "library": library_controls(),
        "exit": exit_controls(),
        "advanced": advanced_sound_controls(),
        "advanced_group": advanced_sound_group_controls(),
        "loop": loop_controls(),
        "loop_tools": loop_tool_controls(),
        "mix": mix_controls(),
        "motion_routes": motion_controls(0),
        "motion_gesture": motion_controls(1),
        "motion_scenes": motion_controls(2),
        "midi": midi_controls(),
        "audio": audio_setup_controls(),
        "projects": project_controls(),
        "project_actions": project_action_controls(),
        "recordings": recording_controls(),
        "reference": reference_controls(),
        "reference_review": reference_review_controls(),
        "sound_home": sound_home_controls(),
        "banks": sound_browser_controls("sound_bank", ("A", "B", "C", "D")),
        "effects": sound_browser_controls(
            "sound_effect", ("A", "B", "C", "D"), ("E1", "E2", "E3")
        ),
        "variations": sound_browser_controls(
            "sound_variation", ("A", "B", "C", "D"),
            ("E1", "E2", "E3"), ("V1", "V2", "V3", "V4"),
        ),
        "presets": sound_browser_controls(
            "sound_preset", ("A", "B", "C", "D"), preset_bank=0
        ),
    }
    for route in ("source_detail", "fx_detail", "layer_a_detail",
                  "layer_b_detail", "master_detail"):
        geometry_sets[f"mix_{route}"] = mix_detail_controls(route)
    failures = {
        name: validate_touch_geometry(controls)
        for name, controls in geometry_sets.items()
        if validate_touch_geometry(controls)
    }
    if failures:
        raise SystemExit(f"v2 touch geometry failed: {failures}")

    router = RouteStack()
    router.push("menu")
    router.push("library")
    if router.routes != ("play", "menu", "library"):
        raise SystemExit("route stack did not preserve navigation ancestry")
    router.back()
    router.return_to_root()
    for route in ROOT_ROUTES:
        router.replace_root(route)
        if router.current != route or router.routes != (route,):
            raise SystemExit(f"root replacement failed for {route}")

    with tempfile.TemporaryDirectory(prefix="pocketcosm-ui-v2-") as temporary:
        temporary = pathlib.Path(temporary)
        os.environ.update({
            "HOME": str(temporary / "home"),
            "POCKETCOSM_RECORDING_DIR": str(temporary / "recordings"),
            "POCKETCOSM_MOTION_PRESETS": str(temporary / "motion.json"),
            "POCKETCOSM_LAYER_PRESETS": str(temporary / "layers.json"),
            "POCKETCOSM_PROJECT_ROOT": str(temporary / "projects"),
            "POCKETCOSM_MIDI_MAPPINGS": str(temporary / "midi.json"),
            "POCKETCOSM_RECOVERY_ROOT": str(temporary / "recovery"),
        })
        ui = load_ui()
        controller = ui.PocketcosmUI()
        controller.screen = pygame.Surface((ui.WIDTH, ui.HEIGHT))
        keyboard = controller.project_keyboard_layout()
        keyboard_targets = keyboard["keys"] + [keyboard["space"], keyboard["back"],
                                                keyboard["cancel"], keyboard["ok"]]
        if any(rect.height < 52 or rect.left < 18 or rect.right > 622
               for rect in keyboard_targets):
            raise SystemExit("v2 shared touch keyboard violates the 52px target minimum")

        # Root navigation is direct and always returns to a one-route stack.
        for control, route in zip(shell_controls()[1:], ROOT_ROUTES):
            controller.pointer_down(center(control))
            if controller.router.routes != (route,):
                raise SystemExit(f"touch root navigation failed for {route}")
            controller.draw()

        controller.set_root_route("play")
        controller.pointer_down(center(next(c for c in play_controls() if c.key == "sound")))
        if controller.router.current != "sound_home":
            raise SystemExit("current sound did not open Sounds home")
        controller.pointer_down(center(next(c for c in sound_home_controls()
                                            if c.key == "sound_effects")))
        if controller.router.current != "sound_bank":
            raise SystemExit("Sounds home did not open effect banks")

        banks = sound_browser_controls("sound_bank", ui.BANK_NAMES)
        controller.pointer_down(center(next(c for c in banks if c.key == "bank_1")))
        if controller.bank != 1 or controller.router.current != "sound_effect":
            raise SystemExit("bank selection did not advance the browser")

        effects = sound_browser_controls(
            "sound_effect", ui.BANK_NAMES,
            [entry[0] for entry in ui.BANK_EFFECTS[controller.bank]],
            ui.VARIATION_NAMES_BY_BANK[controller.bank][controller.bank_effect[controller.bank]],
        )
        controller.pointer_down(center(next(c for c in effects if c.key == "effect_0")))
        if controller.router.current != "sound_variation":
            raise SystemExit("effect selection did not advance the browser")

        effect = controller.bank_effect[controller.bank]
        variations = sound_browser_controls(
            "sound_variation", ui.BANK_NAMES,
            [entry[0] for entry in ui.BANK_EFFECTS[controller.bank]],
            ui.VARIATION_NAMES_BY_BANK[controller.bank][effect],
        )
        controller.pointer_down(center(next(c for c in variations if c.key == "variation_2")))
        if controller.active_variation() != 2 or controller.router.current != "advanced_sound":
            raise SystemExit("variation selection did not open current-sound editing")

        controller.set_root_route("play")
        controller.router.push("sound_home")
        controller.pointer_down(center(next(c for c in sound_home_controls()
                                            if c.key == "sound_presets")))
        if controller.router.current != "sound_preset":
            raise SystemExit("Sounds home did not open global presets")
        presets = sound_browser_controls(
            "sound_preset", ui.BANK_NAMES, preset_bank=controller.sound_browser_preset_bank
        )
        controller.pointer_down(center(next(c for c in presets if c.key == "preset_bank")))
        if controller.sound_browser_preset_bank != 1:
            raise SystemExit("preset A/B bank did not change")
        controller.draw()

        controller.set_root_route("loop")
        controller.pointer_down(center(next(c for c in loop_controls() if c.key == "loop_layer_b")))
        if controller.loop_layer != "b":
            raise SystemExit("Layer B selection failed in the v2 Loop workspace")
        controller.pointer_down(center(next(c for c in loop_controls(1) if c.key == "loop_quick_4")))
        if controller.router.current != "loop_tools":
            raise SystemExit("Loop More did not open contextual layer tools")
        controller.draw()
        controller.pointer_down(center(next(c for c in loop_tool_controls() if c.key == "browser_done")))

        controller.set_root_route("mix")
        master = next(c for c in mix_controls() if c.key == "mix_master")
        controller.pointer_down(center(master))
        if controller.router.current != "master_detail":
            raise SystemExit("Master channel did not open its Mix detail")
        controller.draw()
        controller.pointer_down(center(next(c for c in mix_detail_controls("master_detail")
                                            if c.key == "browser_back")))
        if controller.router.current != "mix":
            raise SystemExit("Mix detail Back did not return to Mix")

        controller.set_root_route("motion")
        controller.pointer_down(center(next(c for c in motion_controls(0)
                                            if c.key == "motion_tab_1")))
        if controller.router.current != "motion_gesture":
            raise SystemExit("Motion Gesture tab did not activate")
        controller.pointer_down(center(next(c for c in motion_controls(1)
                                            if c.key == "motion_tab_2")))
        if controller.router.current != "motion_scenes":
            raise SystemExit("Motion Scenes tab did not activate")
        controller.draw()

        controller.router.return_to_root()
        controller.set_root_route("play")
        controller.pointer_down(center(shell_controls()[0]))
        if controller.router.current != "menu":
            raise SystemExit("MENU did not open")
        controller.pointer_down(center(next(c for c in menu_controls() if c.payload == "library")))
        if controller.router.current != "library":
            raise SystemExit("Library route did not open")
        controller.draw()
        controller.pointer_down(center(next(c for c in library_controls()
                                            if c.payload == "projects")))
        if controller.router.current != "projects":
            raise SystemExit("Projects did not open from Library")
        controller.draw()
        controller.pointer_down(center(next(c for c in project_controls()
                                            if c.key == "projects_back")))
        controller.pointer_down(center(next(c for c in library_controls()
                                            if c.key == "library_back")))
        controller.pointer_down(center(next(c for c in menu_controls()
                                            if c.payload == "midi_setup")))
        if controller.router.current != "midi_setup":
            raise SystemExit("MIDI Setup did not open from Menu")
        controller.draw()
        controller.pointer_down(center(next(c for c in midi_controls()
                                            if c.key == "midi_back")))
        controller.pointer_down(center(next(c for c in menu_controls()
                                            if c.payload == "audio_setup")))
        if controller.router.current != "audio_setup":
            raise SystemExit("Audio Setup did not open from Menu")
        controller.draw()

        controller.rx.close()
        controller.tx.close()
        pygame.quit()

    print("ui-v2: route, render, browser, and 52px touch checks passed")


if __name__ == "__main__":
    main()
