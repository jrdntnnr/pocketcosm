#!/usr/bin/env python3
"""Exercise the touchscreen project browser and naming workflow headlessly."""

import importlib.util
import os
import pathlib
import shutil
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    with tempfile.TemporaryDirectory(prefix="pocketcosm-project-ui-") as temp:
        root = pathlib.Path(temp)
        os.environ["POCKETCOSM_PROJECT_ROOT"] = str(root / "projects")
        os.environ["POCKETCOSM_MOTION_PRESETS"] = str(root / "motion.json")
        os.environ["POCKETCOSM_LAYER_PRESETS"] = str(root / "layers.json")
        os.environ["POCKETCOSM_MIDI_MAPPINGS"] = str(root / "midi.json")
        os.environ["POCKETCOSM_RECOVERY_ROOT"] = str(root / "recovery")
        spec = importlib.util.spec_from_file_location("pocketcosm_ui_projects", ROOT / "pocketcosm-ui.py")
        ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ui)
        controller = ui.PocketcosmUI()
        messages = []
        controller.send = messages.append
        try:
            controller.page = 2
            controller.edit_view = 1
            controller.draw()
            layout = controller.project_layout()
            all_rects = layout["tabs"] + layout["rows"] + layout["actions"]
            if any(rect.left < 18 or rect.right > 622 or rect.top < 61 or rect.bottom > 417
                   for rect in all_rects):
                raise SystemExit("project browser escaped touchscreen-safe bounds")
            if any(rect.height < 34 for rect in all_rects):
                raise SystemExit("project browser contains an undersized touch target")

            controller.pointer_down(layout["actions"][0].center)
            if controller.project_name_mode != "new":
                raise SystemExit("NEW did not open the touchscreen naming keyboard")
            controller.project_name_text = ""
            keyboard = controller.project_keyboard_layout()
            controller.pointer_down(keyboard["keys"][0].center)
            controller.pointer_down(keyboard["space"].center)
            controller.pointer_down(keyboard["keys"][1].center)
            if controller.project_name_text != "A B":
                raise SystemExit("touchscreen project keyboard did not enter a name")
            controller.pointer_down(keyboard["ok"].center)
            if len(controller.projects) != 1 or controller.current_project_id is None:
                raise SystemExit("touchscreen NEW did not create/select a project")
            if controller.pending_project_audio is None:
                raise SystemExit("new project did not queue active two-layer audio capture")

            controller.draw()
            layout = controller.project_layout()
            controller.pointer_down(layout["actions"][3].center)
            if controller.project_name_mode != "rename":
                raise SystemExit("RENAME did not open the touchscreen keyboard")
            controller.project_name_text = "RENAMED"
            controller.finish_project_name()
            if controller.selected_project()["name"] != "RENAMED":
                raise SystemExit("touchscreen project rename failed")

            controller.pointer_down(layout["actions"][4].center)
            if len(controller.projects) != 2:
                raise SystemExit("touchscreen project duplicate failed")
            controller.pointer_down(layout["actions"][7].center)
            if controller.project_delete_confirm_until <= 0:
                raise SystemExit("project delete lacked confirmation")
            controller.pointer_down(layout["actions"][7].center)
            if len(controller.projects) != 1:
                raise SystemExit("confirmed project delete failed")

            controller.pending_project_audio = (0, "project_save", root / "projects" / "safe")
            controller.update()
            if not any(message.startswith("action project_save symbol ") for message in messages):
                raise SystemExit("queued project audio action did not reach Pd protocol")
        finally:
            controller.rx.close()
            controller.tx.close()
            ui.pygame.quit()

    print("Touchscreen project workflow test passed")


if __name__ == "__main__":
    main()
