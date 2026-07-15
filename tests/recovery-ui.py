#!/usr/bin/env python3
"""Validate automatic UI restore and throttled journal integration."""

import importlib.util
import os
import pathlib
import tempfile
import time


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    with tempfile.TemporaryDirectory(prefix="pocketcosm-recovery-ui-") as temp:
        root = pathlib.Path(temp)
        os.environ["POCKETCOSM_PROJECT_ROOT"] = str(root / "projects")
        os.environ["POCKETCOSM_MOTION_PRESETS"] = str(root / "motion.json")
        os.environ["POCKETCOSM_LAYER_PRESETS"] = str(root / "layers.json")
        os.environ["POCKETCOSM_MIDI_MAPPINGS"] = str(root / "midi.json")
        os.environ["POCKETCOSM_RECOVERY_ROOT"] = str(root / "recovery")

        import sys
        sys.path.insert(0, str(ROOT))
        from pocketcosm_recovery import RecoveryJournal

        journal = RecoveryJournal(root / "recovery")
        journal.checkpoint(
            {"bpm": 137, "mix": 0.66, "loop_valid": 0, "layer2_valid": 0},
            {"routes": [{"source": 0, "target": 0, "depth": 0}] * 4},
            clean=False,
        )
        spec = importlib.util.spec_from_file_location("pocketcosm_ui_recovery", ROOT / "pocketcosm-ui.py")
        ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ui)
        controller = ui.PocketcosmUI()
        controller.send = lambda _message: None
        ran = False
        try:
            if controller.state["bpm"] != 137 or controller.state["mix"] != 0.66:
                raise SystemExit("UI did not restore the latest recovery controls")
            if "RECOVERED" not in controller.project_message:
                raise SystemExit("UI did not identify interrupted-session recovery")
            if controller.recovery_journal.load().get("clean", True):
                raise SystemExit("running UI did not mark the session unclean")

            controller.set_value("bpm", 149)
            controller.autosave.dirty_since = time.monotonic() - 2
            controller.autosave.last_control_save = time.monotonic() - 10
            controller.update()
            if controller.recovery_journal.load()["controls"]["bpm"] != 149:
                raise SystemExit("UI autosave did not journal a changed control")

            controller.autosave.dirty_since = None
            controller.page = 3
            controller.motion_view = 0
            controller.pointer_down(controller.mod_layout()["sources"][0].center)
            if controller.autosave.dirty_since is None:
                raise SystemExit("motion-only edit did not trigger recovery autosave")

            controller.autosave.mark_audio_dirty(time.monotonic() - 3, urgent=True)
            controller.autosave.last_audio_save = time.monotonic() - 3
            controller.update()
            if controller.pending_project_audio is None:
                raise SystemExit("urgent post-record recovery audio was not queued")
            ui.pygame.event.post(ui.pygame.event.Event(ui.pygame.QUIT))
            controller.run()
            ran = True
            if not controller.recovery_journal.load().get("clean", False):
                raise SystemExit("normal UI exit did not write a clean recovery checkpoint")
        finally:
            if not ran:
                controller.rx.close()
                controller.tx.close()
                ui.pygame.quit()

    print("UI autosave/recovery integration test passed")


if __name__ == "__main__":
    main()
