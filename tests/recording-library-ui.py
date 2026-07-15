#!/usr/bin/env python3
"""Exercise the touchscreen recording browser, preview, rename, and delete."""

import importlib.util
import os
import pathlib
import tempfile
import wave


ROOT = pathlib.Path(__file__).resolve().parent.parent


def write_wav(path):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(3)
        wav.setframerate(48000)
        wav.writeframes(b"\x00" * 4800 * 6)


def main():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    with tempfile.TemporaryDirectory(prefix="pocketcosm-record-library-ui-") as temp:
        root = pathlib.Path(temp)
        recordings = root / "recordings"
        recordings.mkdir()
        write_wav(recordings / "take.wav")
        os.environ["POCKETCOSM_RECORDING_DIR"] = str(recordings)
        os.environ["POCKETCOSM_PROJECT_ROOT"] = str(root / "projects")
        os.environ["POCKETCOSM_RECOVERY_ROOT"] = str(root / "recovery")
        os.environ["POCKETCOSM_MOTION_PRESETS"] = str(root / "motion.json")
        os.environ["POCKETCOSM_LAYER_PRESETS"] = str(root / "layers.json")
        os.environ["POCKETCOSM_MIDI_MAPPINGS"] = str(root / "midi.json")
        spec = importlib.util.spec_from_file_location("pocketcosm_ui_record_library", ROOT / "pocketcosm-ui.py")
        ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ui)
        controller = ui.PocketcosmUI()
        messages = []
        controller.send = messages.append
        try:
            controller.page = 1
            controller.loop_view = 3
            controller.draw()
            layout = controller.recording_layout()
            all_rects = layout["tabs"] + layout["rows"] + layout["actions"]
            if any(rect.left < 18 or rect.right > 622 or rect.top < 65 or rect.bottom > 417
                   for rect in all_rects):
                raise SystemExit("recording browser escaped touchscreen-safe bounds")
            if any(rect.height < 36 for rect in all_rects):
                raise SystemExit("recording browser contains an undersized touch target")

            controller.state["loop_monitor"] = 0
            controller.pointer_down(layout["actions"][0].center)
            if not any(message.startswith("action recording_preview symbol ") for message in messages):
                raise SystemExit("PREVIEW did not send the selected WAV to Pd")
            if controller.state["previewing"] != 1 or controller.state["loop_monitor"] != 1:
                raise SystemExit("preview did not enable its protected monitor path")
            controller.pointer_down(layout["actions"][0].center)
            if controller.state["previewing"] != 0 or controller.state["loop_monitor"] != 0:
                raise SystemExit("preview STOP did not restore monitor state")

            controller.pointer_down(layout["actions"][1].center)
            if not controller.recording_name_mode:
                raise SystemExit("recording RENAME did not open the touch keyboard")
            keyboard = controller.project_keyboard_layout()
            controller.recording_name_text = ""
            controller.pointer_down(keyboard["keys"][0].center)
            controller.pointer_down(keyboard["space"].center)
            controller.pointer_down(keyboard["keys"][1].center)
            controller.pointer_down(keyboard["ok"].center)
            if not (recordings / "A-B.wav").exists():
                raise SystemExit("touchscreen recording rename failed")

            controller.pointer_down(layout["actions"][2].center)
            if controller.recording_delete_confirm_until <= 0:
                raise SystemExit("recording delete lacked confirmation")
            controller.pointer_down(layout["actions"][2].center)
            if controller.recordings or not any((recordings / ".trash").iterdir()):
                raise SystemExit("confirmed recording delete did not move WAV to trash")

            write_wav(recordings / "locked.wav")
            controller.refresh_recordings()
            controller.state["output_recording"] = 1
            before = controller.selected_recording()["path"]
            controller.rename_recording("should-not-change")
            controller.delete_recording()
            if not before.exists():
                raise SystemExit("active output recording did not lock library file operations")
        finally:
            controller.rx.close()
            controller.tx.close()
            ui.pygame.quit()

    print("Touchscreen recording library test passed")


if __name__ == "__main__":
    main()
