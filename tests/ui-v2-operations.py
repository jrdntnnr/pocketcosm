#!/usr/bin/env python3
"""Touch every migrated UI v2 operation family through its production handler."""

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

from pocketcosm_ui_shell import (
    advanced_sound_controls,
    advanced_sound_group_controls,
    advanced_tool_controls,
    arp_note_controls,
    arp_pattern_controls,
    arp_step_controls,
    seq_pattern_controls,
    seq_step_controls,
    step_mask_controls,
    audio_setup_controls,
    exit_controls,
    loop_controls,
    loop_tool_controls,
    midi_controls,
    mix_controls,
    mix_detail_controls,
    motion_controls,
    play_controls,
    project_action_controls,
    recording_controls,
    reference_controls,
    reference_review_controls,
    sound_browser_controls,
    sound_home_controls,
)


class FakeSocket:
    def setsockopt(self, *_args): pass
    def bind(self, *_args): pass
    def setblocking(self, *_args): pass
    def sendto(self, *_args): pass
    def close(self): pass


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_operations", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    module.socket.socket = lambda *_args, **_kwargs: FakeSocket()
    return module


def center(control):
    return control.left + control.width // 2, control.top + control.height // 2


def by_key(controls, key):
    return next(control for control in controls if control.key == key)


def route(controller, root, *details):
    controller.set_root_route(root)
    for detail in details:
        controller.router.push(detail)


def main():
    with tempfile.TemporaryDirectory(prefix="pocketcosm-ui-operations-") as temporary:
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
        messages = []
        controller.send = messages.append

        # PLAY actions and macro drag entry points.
        route(controller, "play")
        sound_before = controller.active_effect()
        controller.pointer_down(center(by_key(play_controls(), "sound_next")))
        if controller.active_effect() == sound_before:
            raise SystemExit("v2 quick Next Sound did not advance")
        before = controller.state["freeze"]
        controller.pointer_down(center(by_key(play_controls(), "play_action_0")))
        if controller.state["freeze"] == before:
            raise SystemExit("v2 HOLD touch did not toggle")
        for key in ("play_action_1", "play_action_2", "play_action_3"):
            controller.pointer_down(center(by_key(play_controls(), key)))
        controller.pointer_down(center(by_key(play_controls(), "macro_0")))
        if not controller.drag or controller.drag[0] != "fader":
            raise SystemExit("v2 PLAY macro did not begin a drag")
        controller.pointer_up()

        # Presets are complete sounds parallel to effect construction, and the
        # recalled sound can be edited and saved without traversing an effect.
        route(controller, "play", "sound_home")
        controller.pointer_down(center(by_key(sound_home_controls(), "sound_edit")))
        if controller.router.current != "advanced_sound":
            raise SystemExit("v2 Sounds home did not open current-sound editing")
        controller.router.back()
        controller.pointer_down(center(by_key(sound_home_controls(), "sound_presets")))
        if controller.router.current != "sound_preset":
            raise SystemExit("v2 Sounds home did not open global presets")
        presets = sound_browser_controls("sound_preset", ui.BANK_NAMES, preset_bank=0)
        controller.pointer_down(center(by_key(presets, "preset_1")))
        if int(controller.state["preset_slot"]) != 1 or "action preset_recall" not in messages:
            raise SystemExit("v2 preset recall did not reach the existing protocol")
        controller.pointer_down(center(by_key(presets, "preset_save")))
        if "action preset_save" not in messages:
            raise SystemExit("v2 preset save did not reach the existing protocol")
        controller.pointer_down(center(by_key(presets, "preset_advanced")))
        grouped = advanced_sound_group_controls(
            len(controller.advanced_sound_specs()[2]),
            group_count=len(ui.ADVANCED_GROUPS),
        )
        controller.pointer_down(center(by_key(grouped, "advanced_group_2")))
        if controller.advanced_group_index != 2:
            raise SystemExit("v2 advanced editor did not open Character page")
        controller.pointer_down(center(by_key(grouped, "advanced_group_4")))
        if controller.advanced_group_index != 4 or {
                spec[0] for spec in controller.advanced_sound_specs()[2]
        } != {
            "ambient_pitch_set", "ambient_pitch_probability",
            "ambient_harmonic_level", "ambient_pitch_range",
        }:
            raise SystemExit("v2 advanced editor did not expose the Ambient Pitch page")
        controller.select_effect(1, 0)
        controller.pointer_down(center(by_key(grouped, "advanced_group_5")))
        if (controller.advanced_group_index != 5
                or controller.advanced_sound_specs()[2][0][0] != "bloom_harmonic_interval"):
            raise SystemExit("v2 advanced editor did not expose BLOOM's Hero page")
        controller.select_effect(1, 1)
        if {spec[0] for spec in controller.advanced_sound_specs()[2]} != {
                "tunnel_cycle_period", "tunnel_scan_direction",
                "tunnel_descent_interval", "tunnel_resonance",
        }:
            raise SystemExit("v2 advanced editor did not expose TUNNEL's Hero page")
        controller.select_effect(1, 2)
        if {spec[0] for spec in controller.advanced_sound_specs()[2]} != {
                "constellation_particle_rate", "constellation_reverse_chance",
        }:
            raise SystemExit("v2 advanced editor did not expose CONSTELLATION's Hero page")
        controller.select_effect(0, 0)
        if {spec[0] for spec in controller.advanced_sound_specs()[2]} != {
                "mosaic_fragment_size", "mosaic_position_jitter",
                "mosaic_reverse_chance",
        }:
            raise SystemExit("v2 advanced editor did not expose MOSAIC's Hero page")
        identity = controller.active_effect()
        if identity not in ((1, 0), (1, 1), (1, 2), (0, 0)):
            controller.select_effect(1, 0)
            identity = (1, 0)
        controller.autosave.dirty_since = None
        controller.set_value("ambient_harmonic_level", 0.37)
        if controller.autosave.dirty_since is None:
            raise SystemExit("deep effect edit did not request crash-safe autosave")
        controller.select_effect(1, (identity[1] + 1) % 3)
        controller.select_effect(*identity)
        if abs(controller.state["ambient_harmonic_level"] - 0.37) > 1e-6:
            raise SystemExit("effect switching discarded a deep Ambient parameter")
        advanced = advanced_sound_group_controls(
            len(controller.advanced_sound_specs()[2]),
            group_count=len(ui.ADVANCED_GROUPS),
        )
        for key in ("advanced_demo", "advanced_sync", "advanced_verb"):
            controller.pointer_down(center(by_key(advanced, key)))
        controller.pointer_down(center(by_key(advanced, "advanced_tools")))
        if controller.router.current != "advanced_tools":
            raise SystemExit("v2 advanced editor did not open edit tools")
        tools = advanced_tool_controls()
        controller.pointer_down(center(by_key(tools, "tool_clock")))
        controller.pointer_down(center(by_key(tools, "browser_back")))
        save_count = messages.count("action preset_save")
        controller.pointer_down(center(by_key(advanced, "advanced_save")))
        if messages.count("action preset_save") != save_count + 1:
            raise SystemExit("v2 current-sound editor did not save its active preset slot")

        # ARP has a dedicated construction flow rather than forcing discrete
        # musical choices and 16 steps through generic horizontal faders.
        controller.select_effect(2, 2)
        route(controller, "play", "sound_home", "advanced_sound")
        arp_advanced = advanced_sound_group_controls(
            len(controller.advanced_sound_specs()[2]), include_builder=True,
            group_count=len(ui.ADVANCED_GROUPS),
        )
        controller.pointer_down(center(by_key(arp_advanced, "advanced_builder")))
        if controller.router.current != "arp_pattern":
            raise SystemExit("ARP editor did not open its pattern builder")
        overview = arp_pattern_controls()
        old_scale = controller.state["arp_scale"]
        controller.pointer_down(center(by_key(overview, "arp_scale")))
        if controller.state["arp_scale"] == old_scale:
            raise SystemExit("ARP scale selection did not change")
        controller.pointer_down(center(by_key(overview, "arp_step_3")))
        step_controls = arp_step_controls()
        controller.pointer_down(center(by_key(step_controls, "arp_step_note_7")))
        controller.pointer_down(center(by_key(step_controls, "arp_step_accent")))
        controller.pointer_down(center(by_key(step_controls, "arp_step_probability")))
        controller.pointer_down(center(by_key(step_controls, "arp_step_ratchet")))
        step = controller.arp_pattern_state().steps[3]
        if (step["note"], step["accent"], step["probability"], step["ratchet"]) \
                != (7, True, 0.75, 2):
            raise SystemExit(f"ARP per-step touch editing failed: {step}")
        controller.pointer_down(center(by_key(step_controls, "browser_back")))
        controller.pointer_down(center(by_key(overview, "arp_notes")))
        note_controls = arp_note_controls()
        controller.pointer_down(center(by_key(note_controls, "arp_user_note_2")))
        before_note = controller.arp_pattern_state().user_notes[2]
        controller.pointer_down(center(by_key(note_controls, "arp_note_up")))
        if controller.arp_pattern_state().user_notes[2] != before_note + 1:
            raise SystemExit("ARP custom note touch editing failed")
        arp_payload = controller.effect_snapshot()["effects"]["arp"]
        if "patterns" not in arp_payload:
            raise SystemExit("ARP touch edits were not included in persistence snapshot")

        # SEQ uses the same large-target construction flow with its own true
        # semitone data rather than ARP note-slot aliases.
        controller.select_effect(0, 1)
        route(controller, "play", "sound_home", "advanced_sound")
        seq_advanced = advanced_sound_group_controls(
            len(controller.advanced_sound_specs()[2]), include_builder=True,
            group_count=len(ui.ADVANCED_GROUPS), builder_label="BUILD SEQ",
        )
        controller.pointer_down(center(by_key(seq_advanced, "advanced_builder")))
        if controller.router.current != "seq_pattern":
            raise SystemExit("SEQ editor did not open its pattern builder")
        seq_overview = seq_pattern_controls()
        old_direction = controller.state["seq_direction"]
        controller.pointer_down(center(by_key(seq_overview, "seq_direction")))
        if controller.state["seq_direction"] == old_direction:
            raise SystemExit("SEQ direction selection did not change")
        controller.pointer_down(center(by_key(seq_overview, "seq_step_2")))
        seq_step = seq_step_controls()
        controller.pointer_down(center(by_key(seq_step, "seq_step_pitch_7")))
        controller.pointer_down(center(by_key(seq_step, "seq_step_accent")))
        controller.pointer_down(center(by_key(seq_step, "seq_step_probability")))
        controller.pointer_down(center(by_key(seq_step, "seq_step_ratchet")))
        edited = controller.seq_pattern_state().steps[2]
        if (edited["pitch"], edited["accent"], edited["probability"],
                edited["ratchet"]) != (24, True, 0.75, 2):
            raise SystemExit(f"SEQ per-step touch editing failed: {edited}")
        seq_payload = controller.effect_snapshot()["effects"]["seq"]
        if "patterns" not in seq_payload:
            raise SystemExit("SEQ touch edits were not included in persistence snapshot")

        controller.select_effect(2, 0)
        route(controller, "play", "sound_home", "advanced_sound")
        mask_advanced = advanced_sound_group_controls(
            len(controller.advanced_sound_specs()[2]), include_builder=True,
            group_count=len(ui.ADVANCED_GROUPS), builder_label="EDIT MASK",
        )
        controller.pointer_down(center(by_key(mask_advanced, "advanced_builder")))
        if controller.router.current != "step_mask":
            raise SystemExit("BLOCKS did not open the shared mask editor")
        mask_controls = step_mask_controls()
        original_mask = list(controller.mask_pattern_state().steps)
        controller.pointer_down(center(by_key(mask_controls, "mask_randomize")))
        if controller.mask_pattern_state().steps == original_mask:
            raise SystemExit("shared mask regenerate did not alter BLOCKS")
        controller.pointer_down(center(by_key(mask_controls, "mask_undo")))
        if controller.mask_pattern_state().steps != original_mask:
            raise SystemExit("shared mask undo did not restore BLOCKS")
        controller.pointer_down(center(by_key(mask_controls, "mask_step_0")))
        if controller.mask_pattern_state().steps[0] == original_mask[0]:
            raise SystemExit("one-tap shared mask editing failed")
        if "patterns" not in controller.effect_snapshot()["effects"]["blocks"]:
            raise SystemExit("BLOCKS mask was not included in persistence snapshot")

        # Layer transport, modifiers, and contextual tools.
        route(controller, "loop")
        controller.state["undo_valid"] = 1.0
        controller.state.update({
            "source_monitor": 0.0,
            "loop_monitor": 1.0,
            "bypass": 0.0,
        })
        source_only = center(by_key(loop_controls(0), "loop_source_only"))
        controller.pointer_down(source_only)
        if (controller.state["source_monitor"], controller.state["loop_monitor"],
                controller.state["bypass"]) != (1.0, 0.0, 1.0):
            raise SystemExit("v2 Loop SOURCE ONLY did not solo dry monitoring")
        snapshot = controller.session_snapshot()
        if (snapshot["source_monitor"], snapshot["loop_monitor"], snapshot["bypass"]) \
                != (0.0, 1.0, 0.0):
            raise SystemExit("v2 Loop SOURCE ONLY leaked into saved session state")
        controller.pointer_down(source_only)
        if (controller.state["source_monitor"], controller.state["loop_monitor"],
                controller.state["bypass"]) != (0.0, 1.0, 0.0):
            raise SystemExit("v2 Loop SOURCE ONLY did not restore the monitor mix")
        for key in ("loop_record", "loop_play", "loop_overdub",
                    "loop_quick_0", "loop_quick_1", "loop_quick_2", "loop_quick_3"):
            controller.pointer_down(center(by_key(loop_controls(0), key)))
        controller.pointer_down(center(by_key(loop_controls(0), "loop_quick_4")))
        output_calls = []
        controller.toggle_output_recording = lambda: output_calls.append("output")
        tools = loop_tool_controls()
        for key in ("loop_tool_quantize", "loop_tool_bars", "loop_tool_fade",
                    "loop_tool_clear", "loop_tool_output"):
            controller.pointer_down(center(by_key(tools, key)))
        if controller.press_target != "clear" or output_calls != ["output"]:
            raise SystemExit("v2 Loop contextual tools did not dispatch")
        controller.pointer_up()

        # Mix details retain every monitor, print, recording, and gain family.
        print_calls = []
        controller.start_layer_print = lambda source: print_calls.append(source)
        route(controller, "mix")
        loop_mute_before = controller.state["loop_mute"]
        controller.pointer_down(center(by_key(mix_controls(), "mix_quick_2")))
        if controller.state["loop_mute"] == loop_mute_before:
            raise SystemExit("v2 one-tap Layer A mute did not toggle")
        for card_key, detail, action_key in (
            ("mix_source", "source_detail", "source_monitor"),
            ("mix_fx", "fx_detail", "fx_wet_only"),
            ("mix_layer_a", "layer_a_detail", "layer_a_resample"),
            ("mix_layer_b", "layer_b_detail", "layer_b_bounce"),
            ("mix_master", "master_detail", "master_record"),
        ):
            route(controller, "mix")
            controller.pointer_down(center(by_key(mix_controls(), card_key)))
            if controller.router.current != detail:
                raise SystemExit(f"v2 Mix card did not open {detail}")
            controller.pointer_down(center(by_key(mix_detail_controls(detail), action_key)))
        if print_calls != [1, 2] or output_calls != ["output", "output"]:
            raise SystemExit("v2 resample/bounce/output-record actions did not dispatch")
        route(controller, "mix", "master_detail")
        controller.pointer_down(center(by_key(mix_detail_controls("master_detail"), "master_trim")))
        if not controller.drag or controller.drag[0] != "fader":
            raise SystemExit("v2 Mix gain did not begin a drag")
        controller.pointer_up()

        # Motion routes, gesture arming, and scenes.
        route(controller, "motion")
        source_before = controller.motion.routes[0]["source"]
        controller.pointer_down(center(by_key(motion_controls(0), "motion_source_0")))
        if controller.motion.routes[0]["source"] == source_before:
            raise SystemExit("v2 Motion route source did not cycle")
        controller.pointer_down(center(by_key(motion_controls(0), "motion_tab_1")))
        controller.pointer_down(center(by_key(motion_controls(1), "gesture_action_0")))
        if not controller.motion.gesture_armed:
            raise SystemExit("v2 gesture did not arm")
        scene_calls = []
        controller.capture_motion_scene = lambda scene: scene_calls.append(scene)
        controller.pointer_down(center(by_key(motion_controls(1), "motion_tab_2")))
        controller.pointer_down(center(by_key(motion_controls(2), "scene_capture_a")))
        controller.pointer_down(center(by_key(motion_controls(2), "scene_capture_b")))
        if scene_calls != ["A", "B"]:
            raise SystemExit("v2 scene captures did not dispatch")

        # MIDI and Audio setup use their own v2 handlers.
        route(controller, "play", "menu", "midi_setup")
        controller.pointer_down(center(by_key(midi_controls(), "midi_action_0")))
        if controller.midi.armed_target != controller.selected_midi_target():
            raise SystemExit("v2 MIDI Learn did not arm")
        route(controller, "play", "menu", "audio_setup")
        old_source = controller.state["source_monitor"]
        controller.pointer_down(center(by_key(audio_setup_controls(), "audio_action_0")))
        controller.pointer_down(center(by_key(audio_setup_controls(), "audio_meters")))
        if (controller.state["source_monitor"] == old_source
                or controller.peak_hold["in"] != -100
                or controller.calibration_started is None):
            raise SystemExit("v2 Audio monitor/reset actions did not dispatch")
        controller.peak_hold["in"] = -30.0
        result = controller.finish_input_calibration()
        recommended = result["recommended_gain"]
        controller.pointer_down(center(by_key(audio_setup_controls(), "audio_meters")))
        if (not result["applied"]
                or abs(controller.state["input_gain"] - recommended) > 1e-6):
            raise SystemExit("v2 Audio calibration recommendation did not apply")

        # Every project action is reachable from its action sheet.
        controller.projects = [{"id": "project-1", "name": "PROJECT ONE", "updated": "2026-07-16"}]
        controller.project_index = 0
        project_calls = []
        for method in ("load_project", "save_project", "duplicate_project",
                       "export_project", "import_project", "delete_project"):
            setattr(controller, method, lambda method=method: project_calls.append(method))
        action_map = {
            "project_load": "load_project",
            "project_save": "save_project",
            "project_duplicate": "duplicate_project",
            "project_export": "export_project",
            "project_import": "import_project",
        }
        for key in action_map:
            route(controller, "play", "menu", "library", "projects", "project_actions")
            controller.pointer_down(center(by_key(project_action_controls(), key)))
        route(controller, "play", "menu", "library", "projects", "project_actions")
        controller.pointer_down(center(by_key(project_action_controls(), "project_rename")))
        if (controller.project_name_mode != "rename"
                or controller.router.current != "project_name"):
            raise SystemExit("v2 project Rename did not open naming mode")
        controller.pointer_down(center(controller.project_keyboard_layout()["cancel"]))
        route(controller, "play", "menu", "library", "projects", "project_actions")
        delete = by_key(project_action_controls(), "project_delete")
        controller.pointer_down(center(delete))
        controller.pointer_down(center(delete))
        expected = list(action_map.values()) + ["delete_project"]
        if project_calls != expected:
            raise SystemExit(f"v2 project action dispatch mismatch: {project_calls}")

        # Recording preview, rename, delete, and refresh all remain routed.
        controller.recordings = [{
            "path": temporary / "recordings" / "one.wav", "name": "ONE",
            "duration": 1.0, "bit_depth": 24, "channels": 2, "date": "2026-07-16",
        }]
        controller.recording_index = 0
        recording_calls = []
        controller.start_recording_preview = lambda: recording_calls.append("preview")
        controller.delete_recording = lambda: recording_calls.append("delete")
        controller.refresh_recordings = lambda *_args: recording_calls.append("refresh")
        route(controller, "play", "menu", "library", "recordings")
        controls = recording_controls()
        controller.pointer_down(center(by_key(controls, "recording_action_0")))
        controller.pointer_down(center(by_key(controls, "recording_action_1")))
        if (not controller.recording_name_mode
                or controller.router.current != "recording_name"):
            raise SystemExit("v2 recording Rename did not open naming mode")
        controller.pointer_down(center(controller.project_keyboard_layout()["cancel"]))
        controller.pointer_down(center(by_key(controls, "recording_action_2")))
        controller.pointer_down(center(by_key(controls, "recording_action_2")))
        controller.pointer_down(center(by_key(controls, "recording_action_3")))
        if recording_calls != ["preview", "delete", "refresh"]:
            raise SystemExit(f"v2 recording action dispatch mismatch: {recording_calls}")

        # Reference selection and deliberate Exit confirmation.
        references = []
        original_recall_reference = controller.recall_reference
        def recall_reference(slot):
            references.append(slot)
            return original_recall_reference(slot)
        controller.recall_reference = recall_reference
        controller.state["preset_slot"] = 7.0
        controller.set_root_route("play")
        controller.enter_reference_mode()
        if references != [0] or controller.reference_return_slot != 7:
            raise SystemExit("v2 Reference entry did not preserve the user slot")
        controller.pointer_down(center(by_key(reference_controls(), "reference_2")))
        if references != [0, 2]:
            raise SystemExit("v2 Reference selection did not dispatch")
        controller.reference_audition_started = time.monotonic() - 42
        controller.pointer_down(center(by_key(reference_controls(), "reference_2")))
        if controller.reference_elapsed() > 1:
            raise SystemExit("v2 Reference recall did not restart its listening arc")
        controller.pointer_down(center(by_key(reference_controls(), "reference_review")))
        if controller.router.current != "reference_review":
            raise SystemExit("v2 Reference review did not open")
        controller.pointer_down(center(by_key(reference_review_controls(), "review_pass")))
        review = controller.current_reference_review()
        first_criterion = review["prompts"][0][0]
        if controller.listening_store.result(review["slug"], first_criterion) != "pass":
            raise SystemExit("v2 Reference review did not persist an explicit pass")
        if controller.listening_store.session(review["slug"], first_criterion):
            raise SystemExit("v2 demo review invented hardware-session provenance")
        second_criterion = review["prompts"][1][0]
        controller.listening_session_id = "hardware-test-session"
        controller.pointer_down(center(by_key(reference_review_controls(), "review_pass")))
        if controller.listening_store.session(review["slug"], second_criterion) != "hardware-test-session":
            raise SystemExit("v2 hardware review did not persist session provenance")
        controller.pointer_down(center(by_key(reference_review_controls(), "review_done")))
        if controller.router.current != "reference":
            raise SystemExit("v2 Reference review Done did not return to the list")
        controller.pointer_down(center(by_key(reference_controls(), "reference_current")))
        if int(controller.state["preset_slot"]) != 7 or "action preset_recall" not in messages:
            raise SystemExit("v2 Reference return did not restore the pre-audition user slot")
        route(controller, "play", "menu", "exit_confirm")
        controller.pointer_down(center(by_key(exit_controls(), "exit_cancel")))
        if not controller.running:
            raise SystemExit("v2 Exit Cancel stopped the app")
        route(controller, "play", "menu", "exit_confirm")
        controller.pointer_down(center(by_key(exit_controls(), "exit_confirm")))
        if controller.running:
            raise SystemExit("v2 confirmed Exit did not stop the app")

        controller.rx.close()
        controller.tx.close()
        pygame.quit()
        print("ui-v2-operations: all migrated operation families dispatched")


if __name__ == "__main__":
    main()
