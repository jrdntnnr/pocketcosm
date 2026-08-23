#!/usr/bin/env python3
"""Exercise the touchscreen MIDI learn workflow headlessly."""

import importlib.util
import os
import pathlib
import socket
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    with tempfile.TemporaryDirectory(prefix="pocketcosm-midi-ui-") as temp:
        root = pathlib.Path(temp)
        os.environ["POCKETCOSM_PROJECT_ROOT"] = str(root / "projects")
        os.environ["POCKETCOSM_MOTION_PRESETS"] = str(root / "motion.json")
        os.environ["POCKETCOSM_LAYER_PRESETS"] = str(root / "layers.json")
        os.environ["POCKETCOSM_MIDI_MAPPINGS"] = str(root / "midi.json")
        os.environ["POCKETCOSM_RECOVERY_ROOT"] = str(root / "recovery")
        os.environ["POCKETCOSM_RECORDING_DIR"] = str(root / "recordings")
        spec = importlib.util.spec_from_file_location("pocketcosm_ui_midi", ROOT / "pocketcosm-ui.py")
        ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ui)
        controller = ui.PocketcosmUI()
        messages = []
        controller.send = messages.append
        peer = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            controller.page = 3
            controller.motion_view = 3
            controller.draw()
            layout = controller.mod_layout()
            controls = layout["tabs"] + layout["midi_rows"] + [layout["midi_page"]] + layout["midi_actions"]
            if any(rect.left < 18 or rect.right > 622 or rect.top < 65 or rect.bottom > 417
                   for rect in controls):
                raise SystemExit("MIDI page escaped touchscreen-safe bounds")
            if any(rect.height < 38 for rect in controls):
                raise SystemExit("MIDI page contains an undersized touch target")

            controller.pointer_down(layout["midi_rows"][0].center)
            controller.pointer_down(layout["midi_actions"][0].center)
            destinations = controller.available_midi_destinations()
            first_target = destinations[0][0]
            if controller.midi.armed_target != first_target:
                raise SystemExit("LEARN did not arm the selected destination")
            controller.handle_midi_event("cc", 74, 100, 1)
            if not controller.midi.mapping_for(first_target) or not (root / "midi.json").is_file():
                raise SystemExit("learned touchscreen mapping was not saved")
            if "set midi_custom 1" not in messages:
                raise SystemExit("custom mapping did not disable legacy fixed controls")

            controller.pointer_down(layout["midi_actions"][1].center)
            controller.pointer_down(layout["midi_actions"][2].center)
            controller.pointer_down(layout["midi_actions"][3].center)
            mapping = controller.midi.mapping_for(first_target)
            if mapping["mode"] != "pickup" or mapping["high"] != 0.5 or not mapping["invert"]:
                raise SystemExit("touchscreen mapping options did not update")

            controller.midi_target_index = 1
            second_target = destinations[1][0]
            controller.midi.arm(second_target)
            controller.handle_midi_event("cc", 74, 64, 1)
            if not controller.midi.conflicts():
                raise SystemExit("touchscreen conflict was not detected")
            controller.pointer_down(layout["midi_actions"][4].center)
            if controller.midi.conflicts() or controller.midi.mapping_for(first_target):
                raise SystemExit("touchscreen RESOLVE did not keep the selected destination")

            controller.midi_target_index = 1
            peer.sendto(b"midi_cc 127 74 1;\n", ("127.0.0.1", ui.UI_PORT))
            controller.receive()
            if controller.midi.last_event != ("cc", 74, 127, 1):
                raise SystemExit("Pd raw MIDI UDP packet was not parsed")

            controller.create_project("MIDI PROJECT")
            controller.save_midi_mappings()
            companion = (controller.project_manager._path(controller.current_project_id)
                         / "companions" / "midi-mappings.json")
            if not companion.is_file():
                raise SystemExit("touchscreen mapping was not stored with the project")
        finally:
            peer.close()
            controller.rx.close()
            controller.tx.close()
            ui.pygame.quit()

    print("Touchscreen MIDI learn test passed")


if __name__ == "__main__":
    main()
