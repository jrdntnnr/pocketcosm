#!/usr/bin/env python3
"""Validate output-recording paths, state flow, and touch target."""

import importlib.util
import pathlib
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui_recording", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    ui = load_ui()
    with tempfile.TemporaryDirectory(prefix="pocketcosm-record-ui-") as temp:
        directory = pathlib.Path(temp)
        first = ui.next_recording_path(directory, "20260714-120000")
        first.touch()
        second = ui.next_recording_path(directory, "20260714-120000")
        if second.name != "pocketcosm-20260714-120000-2.wav":
            raise SystemExit(f"recording collision suffix failed: {second}")

        class Harness:
            _recording_error = ui.PocketcosmUI._recording_error
            start_output_recording = ui.PocketcosmUI.start_output_recording
            stop_output_recording = ui.PocketcosmUI.stop_output_recording
            toggle_output_recording = ui.PocketcosmUI.toggle_output_recording
            output_record_time = ui.PocketcosmUI.output_record_time
            loop_layout = ui.PocketcosmUI.loop_layout
            action = ui.PocketcosmUI.action

            def __init__(self):
                self.state = dict(ui.DEFAULTS)
                self.recording_dir = directory
                self.output_record_path = None
                self.output_record_started = None
                self.record_error_text = ""
                self.last_record_storage_check = 0.0
                self.messages = []

            def send(self, message):
                self.messages.append(message)

        controller = Harness()
        controller.start_output_recording()
        if controller.state["output_recording"] != 1:
            raise SystemExit("UI did not enter output-recording state")
        if not controller.messages[-1].startswith("action output_record_start "):
            raise SystemExit("UI did not send the recorder start path")
        if controller.output_record_path.parent != directory:
            raise SystemExit("recording escaped the configured directory")
        controller.state["output_record_seconds"] = 65
        if controller.output_record_time() != "01:05":
            raise SystemExit("output recording timer formatting failed")
        controller.stop_output_recording()
        if controller.state["output_recording"] != 0:
            raise SystemExit("UI did not leave output-recording state")
        if controller.messages[-1] != "action output_record_stop":
            raise SystemExit("UI did not send output recorder stop")

        layout = controller.loop_layout()
        record = layout["output_record"]
        if record.width < 180 or record.height < 50:
            raise SystemExit("output recorder touch target is too small")
        if (record.colliderect(layout["quant"]) or record.colliderect(layout["bars"])
                or record.colliderect(layout["source"])):
            raise SystemExit("output recorder touch target overlaps loop controls")

        controller.recording_dir = directory / "path with spaces"
        controller.start_output_recording()
        if not controller.record_error_text or controller.state["output_recording"]:
            raise SystemExit("unsafe recording path was not rejected")

    print("Output recording UI/path test passed")


if __name__ == "__main__":
    main()
