#!/usr/bin/env python3
"""Render every Pocketcosm UI v2 route at the production 640×480 size."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import tempfile
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_screens", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    module.socket.socket = lambda *_args, **_kwargs: FakeSocket()
    return module


def main():
    with tempfile.TemporaryDirectory(prefix="pocketcosm-ui-screens-") as temporary:
        temporary = pathlib.Path(temporary)
        output = pathlib.Path(os.environ.get(
            "POCKETCOSM_UI_SCREENSHOT_DIR", temporary / "screens"
        ))
        output.mkdir(parents=True, exist_ok=True)
        os.environ.update({
            "HOME": str(temporary / "home"),
            "POCKETCOSM_RECORDING_DIR": str(temporary / "recordings"),
            "POCKETCOSM_MOTION_PRESETS": str(temporary / "motion.json"),
            "POCKETCOSM_LAYER_PRESETS": str(temporary / "layers.json"),
            "POCKETCOSM_PROJECT_ROOT": str(temporary / "projects"),
            "POCKETCOSM_MIDI_MAPPINGS": str(temporary / "midi.json"),
            "POCKETCOSM_RECOVERY_ROOT": str(temporary / "recovery"),
            "POCKETCOSM_LISTENING_REVIEWS": str(temporary / "listening.json"),
        })
        ui = load_ui()
        controller = ui.PocketcosmUI()
        controller.screen = pygame.Surface((ui.WIDTH, ui.HEIGHT))
        controller.state.update({
            "inmeter": -14.0, "outmeter": -11.0,
            "inmeter_l": -15.0, "inmeter_r": -13.0,
            "outmeter_l": -12.0, "outmeter_r": -10.0,
            "loop_valid": 1.0, "loop_play": 1.0,
            "loop_ms": 24000.0, "loop_phase": 0.42,
            "loop_quantize": 2.0, "loop_bars": 1.0,
            "layer2_valid": 1.0, "layer2_play": 1.0,
            "layer2_ms": 16000.0, "layer2_phase": 0.61,
        })

        routes = [
            ("play", "play", (), {}),
            ("loop", "loop", (), {"loop_layer": "a"}),
            ("loop-tools", "loop", ("loop_tools",), {"loop_layer": "a"}),
            ("motion-routes", "motion", (), {}),
            ("motion-gesture", "motion", ("motion_gesture",), {}),
            ("motion-scenes", "motion", ("motion_scenes",), {}),
            ("mix", "mix", (), {}),
            ("mix-source", "mix", ("source_detail",), {}),
            ("mix-fx", "mix", ("fx_detail",), {}),
            ("mix-layer-a", "mix", ("layer_a_detail",), {}),
            ("mix-layer-b", "mix", ("layer_b_detail",), {}),
            ("mix-master", "mix", ("master_detail",), {}),
            ("sound-home", "play", ("sound_home",), {}),
            ("sound-bank", "play", ("sound_home", "sound_bank"), {}),
            ("sound-effect", "play", ("sound_home", "sound_bank", "sound_effect"), {}),
            ("sound-variation", "play", ("sound_home", "sound_bank", "sound_effect", "sound_variation"), {}),
            ("sound-preset", "play", ("sound_home", "sound_preset"), {}),
            ("advanced-sound", "play", ("sound_home", "sound_preset", "advanced_sound"), {}),
            ("advanced-pitch", "play", ("sound_home", "sound_preset", "advanced_sound"),
             {"advanced_group_index": 4}),
            ("advanced-hero", "play", ("sound_home", "sound_preset", "advanced_sound"),
             {"advanced_group_index": 5}),
            ("advanced-tunnel-hero", "play", ("sound_home", "sound_preset", "advanced_sound"),
             {"advanced_group_index": 5}),
            ("advanced-constellation-hero", "play", ("sound_home", "sound_preset", "advanced_sound"),
             {"advanced_group_index": 5}),
            ("advanced-mosaic-hero", "play", ("sound_home", "sound_preset", "advanced_sound"),
             {"advanced_group_index": 5}),
            ("arp-pattern", "play", ("sound_home", "advanced_sound", "arp_pattern"), {}),
            ("arp-step", "play", ("sound_home", "advanced_sound", "arp_pattern", "arp_step"), {}),
            ("arp-notes", "play", ("sound_home", "advanced_sound", "arp_pattern", "arp_notes"), {}),
            ("menu", "play", ("menu",), {}),
            ("library", "play", ("menu", "library"), {}),
            ("midi", "play", ("menu", "midi_setup"), {}),
            ("audio", "play", ("menu", "audio_setup"), {
                "peak_hold": {"in": -26.4, "out": -11.2},
                "calibration_result": {
                    "status": "LOW", "action": "apply", "peak_dbfs": -26.4,
                    "input_gain": 0.8, "recommended_gain": 4.2,
                    "clipped": False, "applied": False, "evidence_saved": True,
                },
            }),
            ("projects", "play", ("menu", "library", "projects"), {}),
            ("project-actions", "play", ("menu", "library", "projects", "project_actions"), {}),
            ("project-name", "play", ("menu", "library", "projects", "project_name"),
             {"project_name_mode": "rename", "project_name_text": "PROJECT ONE"}),
            ("recordings", "play", ("menu", "library", "recordings"), {}),
            ("recording-name", "play", ("menu", "library", "recordings", "recording_name"),
             {"recording_name_mode": True, "recording_name_text": "AMBIENT TAKE"}),
            ("reference", "play", ("menu", "library", "reference"), {}),
            ("reference-review", "play", ("menu", "library", "reference", "reference_review"),
             {"reference_audition_started": time.monotonic() - 37}),
            ("help", "play", ("menu", "help"), {}),
            ("exit", "play", ("menu", "exit_confirm"), {}),
        ]
        rendered = []
        for name, root, details, state in routes:
            if name == "advanced-tunnel-hero":
                controller.select_effect(1, 1)
            elif name == "advanced-constellation-hero":
                controller.select_effect(1, 2)
            elif name == "advanced-mosaic-hero":
                controller.select_effect(0, 0)
            elif name.startswith("arp-"):
                controller.select_effect(2, 2)
            controller.set_root_route(root)
            for route in details:
                controller.router.push(route)
            for key, value in state.items():
                setattr(controller, key, value)
            # Rebuild the static layers so repeated offscreen flips cannot retain
            # stale pixels on SDL's dummy driver.
            controller.faceplate = controller._build_faceplate()
            controller.overlay = controller._build_overlay()
            controller.draw()
            path = output / f"{name}.png"
            pygame.image.save(controller.screen, path)
            if pygame.image.load(path).get_size() != (640, 480) or path.stat().st_size < 4000:
                raise SystemExit(f"invalid v2 screenshot: {path}")
            rendered.append(path)

        controller.rx.close()
        controller.tx.close()
        pygame.quit()
        print(f"ui-v2-screenshots: rendered {len(rendered)} routes at 640x480")


if __name__ == "__main__":
    main()
