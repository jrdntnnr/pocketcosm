#!/usr/bin/env python3
"""Native 640x480 performance interface for the Pocketcosm Pd engine.

Visual design: 1970s Cold-War / missile-control instrument panel on the
Hologram Electronics palette (cream bakelite faceplate, backlit annunciator
lamp buttons, phosphor radar scope, amber LED readouts). See
design_handoff_pocketcosm for the full spec. The networking/state protocol to
the Pd engine (UDP set/action/sync) is unchanged.
"""

from __future__ import annotations

import math
import copy
import os
import pathlib
import shutil
import socket
import sys
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_MOUSE_TOUCH_EVENTS", "0")
os.environ.setdefault("SDL_TOUCH_MOUSE_EVENTS", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "x11")

import pygame

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from pocketcosm_motion import (
    EXPRESSION_TARGETS,
    LFO_DIVISIONS,
    RANDOM_DIVISIONS,
    ROUTE_SOURCES,
    ROUTE_TARGETS,
    MotionEngine,
    MotionPresetStore,
    motion_parameter_specs_for_effect,
    motion_parameter_specs_for_legacy,
    motion_targets_for_effect,
    motion_targets_for_legacy,
)
from pocketcosm_layers import (
    DEFAULT_LAYER_PRESET_PATH,
    LAYER_STATE_DEFAULTS,
    LayerPresetStore,
    layer_snapshot,
)
from pocketcosm_projects import PROJECT_STATE_KEYS, ProjectError, ProjectManager
from pocketcosm_recovery import AutosaveScheduler, RecoveryJournal
from pocketcosm_effects import (
    PARAMETER_BY_KEY,
    EffectParameterState,
    default_bridge_values,
    effect_name,
    migrate_legacy_bridge_values,
    schema_for,
)
from pocketcosm_legacy import (
    LEGACY_SOUNDS,
    LEGACY_STATE_KEYS,
    legacy_defaults,
    legacy_group,
    legacy_schema,
    legacy_sound_for_engine,
    migrate_legacy_preset,
)
from pocketcosm_editing import parameter_help
from pocketcosm_factory import (
    FACTORY_PRESETS,
    factory_bridge_values,
    factory_identity,
    factory_pattern,
    factory_preset,
)
from pocketcosm_steps import (
    ARP_DIRECTION_NAMES,
    ARP_SCALE_OFFSETS,
    ARP_SCALE_NAMES,
    SEQ_DIRECTION_NAMES,
    MaskPatternState,
    SeqPatternState,
    StepPatternState,
)
from pocketcosm_recordings import RecordingError, RecordingLibrary
from pocketcosm_midi import (
    MIDI_DESTINATIONS,
    MidiMappingEngine,
    MidiMappingStore,
    midi_destinations_for_effect,
    midi_destinations_for_legacy,
)
from pocketcosm_calibration import CalibrationJournal, assess_input_peak
from pocketcosm_listening import (
    ListeningReviewStore,
    REFERENCE_REVIEWS,
    listening_arc_stage,
)
from pocketcosm_ui_shell import (
    MOTION_ROUTES,
    ROOT_ROUTES,
    SOUND_ROUTES,
    RouteStack,
    TouchControl,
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
    browser_header_controls,
    controls_at,
    exit_controls,
    factory_sound_controls,
    library_controls,
    legacy_sound_controls,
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
)


WIDTH, HEIGHT = 640, 480
PD_HOST, PD_PORT = "127.0.0.1", 9001
UI_PORT = 9002
FONT_DIR = os.path.join(PROJECT_DIR, "fonts")
DEFAULT_RECORDING_DIR = pathlib.Path.home() / "Music" / "Pocketcosm"
DEFAULT_MOTION_PRESET_PATH = pathlib.Path(__file__).with_name("motion-presets.json")
DEFAULT_PROJECT_ROOT = pathlib.Path(__file__).with_name("projects")
DEFAULT_MIDI_MAPPING_PATH = pathlib.Path(__file__).with_name("midi-mappings.json")
DEFAULT_RECOVERY_ROOT = pathlib.Path(__file__).with_name("recovery")
DEFAULT_LISTENING_REVIEW_PATH = pathlib.Path.home() / ".local/share/pocketcosm/listening-reviews.json"
DEFAULT_CALIBRATION_PATH = pathlib.Path.home() / ".local/share/pocketcosm/calibration.json"
INPUT_CALIBRATION_SECONDS = 10.0
MIN_RECORD_START_FREE = 64 * 1024 * 1024
MIN_RECORD_CONTINUE_FREE = 32 * 1024 * 1024


def next_recording_path(directory, stamp=None):
    """Return a collision-free timestamped WAV path in directory."""
    directory = pathlib.Path(directory)
    stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
    base = directory / f"pocketcosm-{stamp}.wav"
    if not base.exists():
        return base
    for suffix in range(2, 1000):
        candidate = directory / f"pocketcosm-{stamp}-{suffix}.wav"
        if not candidate.exists():
            return candidate
    raise OSError("too many recordings share the same timestamp")

# ----- Palette (vivid, per design tokens) -------------------------------------
RED = (232, 76, 43)
ORANGE = (245, 154, 46)
GOLD = (242, 199, 62)
GREEN = (95, 184, 90)
TEAL = (43, 179, 164)
BLUE = (62, 134, 200)
PURPLE = (140, 99, 192)

INK = (42, 37, 32)
FACE = (241, 230, 198)
HEADER_TOP = (243, 231, 194)
HEADER_BOT = (236, 221, 180)
BAR_BORDER = (207, 186, 138)
LED_AMBER = (242, 176, 67)
LED_BG = (34, 26, 17)
MUTED = (138, 124, 90)
SECONDARY = (94, 82, 56)
PHOSPHOR = (150, 205, 120)
TRACK_TOP = (214, 199, 164)
TRACK_BOT = (230, 219, 191)

ENGINE_NAMES = ("CLOUD", "GLITCH", "ARP", "REVERSE", "MULTI", "MICRO")
ENGINE_FULL = ("CLOUD", "GLITCH", "ARP", "LEGACY REVERSE", "MULTI DELAY", "MICRO LOOP")
ENGINE_COLOR = (TEAL, PURPLE, ORANGE, RED, BLUE, GREEN)

# Canonical Microcosm-style bank/effect presentation. Engine and variant IDs
# remain unchanged so old presets and Pd patches keep loading during the staged
# 11-effect rebuild. Tuple entries are (label, engine_id, engine_variant).
BANK_NAMES = ("MICRO LOOP", "GRANULES", "GLITCH", "MULTI DELAY")
BANK_COLORS = (GREEN, TEAL, PURPLE, BLUE)
BANK_EFFECTS = (
    (("MOSAIC", 5, 0), ("SEQ", 5, 1), ("GLIDE", 5, 2)),
    (("BLOOM", 0, 0), ("TUNNEL", 0, 1), ("CONSTELLATION", 0, 2)),
    (("BLOCKS", 1, 0), ("INTERRUPT", 1, 1), ("ARP", 2, 0)),
    (("PATTERN", 4, 0), ("WARP", 4, 2)),
)

# Phase 8.2 begins with a complete four-variation Micro Loop bank. These names
# describe actual trigger/pitch/repeat topologies implemented in pt-microloop.
MICRO_VARIATION_NAMES = (
    ("SHARDS", "OCTAVES", "FIFTHS", "DRIFT"),
    ("GRID", "SKIP", "BURST", "SPARSE"),
    ("RISE", "FALL", "PENDULUM", "SCATTER"),
)
MICRO_VARIATION_MACROS = (
    (
        {"grain": 185, "subdivision": 0.5, "feedback": 0.42, "space": 0.28, "mix": 0.88, "tone": 106},
        {"grain": 280, "subdivision": 0.75, "feedback": 0.52, "space": 0.34, "mix": 0.90, "tone": 100},
        {"grain": 110, "subdivision": 0.333333, "feedback": 0.35, "space": 0.18, "mix": 0.91, "tone": 112},
        {"grain": 420, "subdivision": 0.5, "feedback": 0.68, "space": 0.58, "mix": 0.94, "tone": 88},
    ),
    (
        {"grain": 62, "subdivision": 0.25, "feedback": 0.28, "space": 0.16, "mix": 0.94, "tone": 112},
        {"grain": 120, "subdivision": 0.333333, "feedback": 0.38, "space": 0.24, "mix": 0.92, "tone": 104},
        {"grain": 48, "subdivision": 0.25, "feedback": 0.65, "space": 0.20, "mix": 0.96, "tone": 110},
        {"grain": 380, "subdivision": 1.0, "feedback": 0.72, "space": 0.52, "mix": 0.93, "tone": 90},
    ),
    (
        {"grain": 460, "subdivision": 0.75, "feedback": 0.62, "space": 0.58, "mix": 0.91, "tone": 90, "glide_start": -12, "glide_end": 12, "glide_direction": 0, "glide_rate": 1, "glide_curve": 0.25, "glide_quantize": 1, "glide_deviation": 0, "glide_overlap": 0.45, "glide_stereo_phase": 0.2},
        {"grain": 460, "subdivision": 0.75, "feedback": 0.62, "space": 0.52, "mix": 0.91, "tone": 94, "glide_start": -12, "glide_end": 12, "glide_direction": 1, "glide_rate": 1, "glide_curve": -0.25, "glide_quantize": 1, "glide_deviation": 0, "glide_overlap": 0.45, "glide_stereo_phase": 0.2},
        {"grain": 260, "subdivision": 0.5, "feedback": 0.54, "space": 0.42, "mix": 0.93, "tone": 102, "glide_start": -7, "glide_end": 12, "glide_direction": 2, "glide_rate": 0.75, "glide_curve": 0, "glide_quantize": 2, "glide_deviation": 1, "glide_overlap": 0.65, "glide_stereo_phase": 0.45},
        {"grain": 95, "subdivision": 0.333333, "feedback": 0.68, "space": 0.48, "mix": 0.95, "tone": 96, "glide_start": -19, "glide_end": 19, "glide_direction": 3, "glide_rate": 2, "glide_curve": -0.45, "glide_quantize": 1, "glide_deviation": 7, "glide_overlap": 0.8, "glide_stereo_phase": 0.75},
    ),
)

# Granules uses the same four-way performance architecture, backed by distinct
# event topologies in the three pt-cloud-* controllers.
GRANULE_VARIATION_NAMES = (
    ("MIST", "BLOOM", "PULSE", "BACKWASH"),
    ("DRONE", "DESCEND", "RESONATE", "INFINITE"),
    ("FORWARD", "REVERSE", "ALTERNATE", "RANDOM"),
)
GRANULE_VARIATION_MACROS = (
    (
        {"grain": 240, "delay": 520, "bpm": 96, "subdivision": 0.5, "texture": 0.55, "density": 0.40, "onset": 0.62, "feedback": 0.38, "space": 0.45, "tone": 108, "pitch": 0, "mix": 0.88},
        {"grain": 360, "delay": 780, "bpm": 82, "subdivision": 0.75, "texture": 0.70, "density": 0.62, "onset": 0.52, "feedback": 0.58, "space": 0.68, "tone": 102, "pitch": 0, "mix": 0.92},
        {"grain": 95, "delay": 420, "bpm": 112, "subdivision": 0.25, "texture": 0.42, "density": 0.82, "onset": 0.68, "feedback": 0.44, "space": 0.34, "tone": 112, "pitch": 0, "mix": 0.94},
        {"grain": 620, "delay": 1100, "bpm": 72, "subdivision": 0.5, "texture": 0.85, "density": 0.50, "onset": 0.45, "feedback": 0.72, "space": 0.78, "tone": 92, "pitch": -12, "mix": 0.95},
    ),
    (
        {"grain": 720, "delay": 900, "bpm": 72, "subdivision": 0.5, "texture": 0.76, "density": 0.64, "onset": 0.52, "feedback": 0.70, "space": 0.72, "tone": 96, "pitch": -12, "mix": 0.91},
        {"grain": 520, "delay": 980, "bpm": 84, "subdivision": 0.5, "texture": 0.68, "density": 0.72, "onset": 0.50, "feedback": 0.65, "space": 0.65, "tone": 94, "pitch": 0, "mix": 0.93},
        {"grain": 260, "delay": 680, "bpm": 92, "subdivision": 0.333333, "texture": 0.48, "density": 0.60, "onset": 0.56, "feedback": 0.80, "space": 0.52, "tone": 98, "pitch": 0, "mix": 0.94},
        {"grain": 850, "delay": 1400, "bpm": 60, "subdivision": 0.75, "texture": 0.90, "density": 0.75, "onset": 0.42, "feedback": 0.90, "space": 0.85, "tone": 86, "pitch": -12, "mix": 0.97},
    ),
    (
        {"grain": 105, "delay": 420, "bpm": 110, "subdivision": 0.5, "texture": 0.46, "density": 0.72, "onset": 0.72, "feedback": 0.42, "space": 0.38, "tone": 110, "pitch": 0, "mix": 0.88},
        {"grain": 120, "delay": 520, "bpm": 104, "subdivision": 0.5, "texture": 0.56, "density": 0.70, "onset": 0.68, "feedback": 0.48, "space": 0.44, "tone": 106, "pitch": 0, "mix": 0.90},
        {"grain": 90, "delay": 460, "bpm": 118, "subdivision": 0.333333, "texture": 0.58, "density": 0.82, "onset": 0.70, "feedback": 0.52, "space": 0.50, "tone": 104, "pitch": 0, "mix": 0.92},
        {"grain": 65, "delay": 700, "bpm": 126, "subdivision": 0.25, "texture": 0.82, "density": 0.95, "onset": 0.76, "feedback": 0.62, "space": 0.62, "tone": 96, "pitch": -5, "mix": 0.95},
    ),
)

# Glitch variations are rhythmic repeat topologies implemented by pt-glitch
# (BLOCKS and INTERRUPT) and pt-arp (ARP).
GLITCH_VARIATION_NAMES = (
    ("QUARTERS", "SYNCOPATE", "TUMBLE", "FRACTURE"),
    ("GATE", "STUTTER", "BURST", "CHANCE"),
    ("UPWARD", "DOWNWARD", "BOUNCE", "RANDOM"),
)
GLITCH_VARIATION_MACROS = (
    (
        {"grain": 150, "bpm": 104, "subdivision": 0.5, "density": 0.48, "onset": 0.62, "feedback": 0.40, "space": 0.24, "tone": 108, "mix": 0.90},
        {"grain": 105, "bpm": 116, "subdivision": 0.333333, "density": 0.64, "onset": 0.68, "feedback": 0.48, "space": 0.30, "tone": 104, "mix": 0.92},
        {"grain": 72, "bpm": 128, "subdivision": 0.25, "density": 0.78, "onset": 0.72, "feedback": 0.58, "space": 0.36, "tone": 98, "mix": 0.94},
        {"grain": 48, "bpm": 138, "subdivision": 0.25, "density": 0.88, "onset": 0.78, "feedback": 0.66, "space": 0.46, "tone": 90, "mix": 0.96},
    ),
    (
        {"grain": 95, "bpm": 112, "subdivision": 0.5, "density": 0.46, "onset": 0.72, "feedback": 0.38, "space": 0.20, "tone": 110, "mix": 0.91, "interrupt_gate_depth": 0.92, "interrupt_gate_length": 0.82, "interrupt_burst_count": 2, "interrupt_burst_rate": 115, "interrupt_probability": 0.48, "interrupt_retrigger_policy": 0, "interrupt_stereo_alternation": 0.08, "interrupt_attack": 5, "interrupt_release": 38, "interrupt_swing": 0},
        {"grain": 55, "bpm": 124, "subdivision": 0.25, "density": 0.70, "onset": 0.76, "feedback": 0.52, "space": 0.28, "tone": 104, "mix": 0.94, "interrupt_gate_depth": 1.0, "interrupt_gate_length": 0.58, "interrupt_burst_count": 5, "interrupt_burst_rate": 58, "interrupt_probability": 0.72, "interrupt_retrigger_policy": 1, "interrupt_stereo_alternation": 0.3, "interrupt_attack": 2, "interrupt_release": 18, "interrupt_swing": 0.08},
        {"grain": 42, "bpm": 136, "subdivision": 0.25, "density": 0.86, "onset": 0.82, "feedback": 0.62, "space": 0.38, "tone": 96, "mix": 0.96, "interrupt_gate_depth": 0.96, "interrupt_gate_length": 0.68, "interrupt_burst_count": 9, "interrupt_burst_rate": 34, "interrupt_probability": 0.88, "interrupt_retrigger_policy": 1, "interrupt_stereo_alternation": 0.72, "interrupt_attack": 1, "interrupt_release": 12, "interrupt_swing": 0.16},
        {"grain": 135, "bpm": 108, "subdivision": 0.333333, "density": 0.58, "onset": 0.66, "feedback": 0.72, "space": 0.52, "tone": 88, "mix": 0.95, "interrupt_gate_depth": 0.78, "interrupt_gate_length": 0.9, "interrupt_burst_count": 4, "interrupt_burst_rate": 145, "interrupt_probability": 0.34, "interrupt_retrigger_policy": 2, "interrupt_stereo_alternation": 1.0, "interrupt_attack": 8, "interrupt_release": 65, "interrupt_swing": 0.28},
    ),
    (
        {"grain": 145, "bpm": 112, "subdivision": 0.5, "density": 0.50, "pitch": 0, "pitchmix": 0.35, "feedback": 0.40, "space": 0.28, "tone": 108, "mix": 0.92},
        {"grain": 130, "bpm": 118, "subdivision": 0.5, "density": 0.58, "pitch": 0, "pitchmix": 0.42, "feedback": 0.48, "space": 0.34, "tone": 104, "mix": 0.93},
        {"grain": 105, "bpm": 126, "subdivision": 0.333333, "density": 0.68, "pitch": -5, "pitchmix": 0.50, "feedback": 0.58, "space": 0.44, "tone": 98, "mix": 0.95},
        {"grain": 78, "bpm": 142, "subdivision": 0.25, "density": 0.82, "pitch": -12, "pitchmix": 0.62, "feedback": 0.68, "space": 0.56, "tone": 90, "mix": 0.97},
    ),
)

# Multi Delay variations combine distinct stereo tap layouts with clocked
# divisor rotation (PATTERN) and delay-time/filter motion (WARP).
MULTIDELAY_VARIATION_NAMES = (
    ("STRAIGHT", "PINGPONG", "CASCADE", "POLY"),
    ("CLASSIC", "BEND", "ORBIT", "MELT"),
)
MULTIDELAY_VARIATION_MACROS = (
    (
        {"bpm": 104, "subdivision": 0.5, "feedback": 0.38, "space": 0.22, "mix": 0.84, "tone": 110, "pattern_left_division": 0.5, "pattern_right_division": 0.5, "pattern_tap_count": 2, "pattern_tap_1_level": 1, "pattern_tap_1_pan": -0.35, "pattern_tap_2_level": 0.72, "pattern_tap_2_pan": 0.35, "pattern_tap_3_level": 0, "pattern_tap_3_pan": 0, "pattern_tap_4_level": 0, "pattern_tap_4_pan": 0, "pattern_length": 8, "pattern_rotation": 0, "pattern_direction": 0, "pattern_swing": 0, "pattern_diffusion": 0.08, "pattern_width": 0.55, "pattern_damping": 0.22},
        {"bpm": 112, "subdivision": 0.5, "feedback": 0.48, "space": 0.30, "mix": 0.88, "tone": 106, "pattern_left_division": 0.5, "pattern_right_division": 0.75, "pattern_tap_count": 3, "pattern_tap_1_level": 1, "pattern_tap_1_pan": -1, "pattern_tap_2_level": 0.78, "pattern_tap_2_pan": 1, "pattern_tap_3_level": 0.52, "pattern_tap_3_pan": -0.55, "pattern_tap_4_level": 0, "pattern_tap_4_pan": 0, "pattern_length": 12, "pattern_rotation": 2, "pattern_direction": 0, "pattern_swing": 0.12, "pattern_diffusion": 0.18, "pattern_width": 1, "pattern_damping": 0.32},
        {"bpm": 120, "subdivision": 0.333333, "feedback": 0.58, "space": 0.38, "mix": 0.92, "tone": 100, "pattern_left_division": 0.333333, "pattern_right_division": 0.666667, "pattern_tap_count": 4, "pattern_tap_1_level": 1, "pattern_tap_1_pan": -0.8, "pattern_tap_2_level": 0.8, "pattern_tap_2_pan": 0.8, "pattern_tap_3_level": 0.62, "pattern_tap_3_pan": -0.25, "pattern_tap_4_level": 0.46, "pattern_tap_4_pan": 0.25, "pattern_length": 16, "pattern_rotation": 0, "pattern_direction": 2, "pattern_swing": 0.2, "pattern_diffusion": 0.42, "pattern_width": 0.86, "pattern_damping": 0.46},
        {"bpm": 126, "subdivision": 0.25, "feedback": 0.68, "space": 0.48, "mix": 0.95, "tone": 94, "pattern_left_division": 0.25, "pattern_right_division": 1, "pattern_tap_count": 4, "pattern_tap_1_level": 0.88, "pattern_tap_1_pan": -1, "pattern_tap_2_level": 0.72, "pattern_tap_2_pan": 1, "pattern_tap_3_level": 0.68, "pattern_tap_3_pan": -0.65, "pattern_tap_4_level": 0.58, "pattern_tap_4_pan": 0.65, "pattern_length": 7, "pattern_rotation": 3, "pattern_direction": 3, "pattern_swing": 0.33, "pattern_diffusion": 0.66, "pattern_width": 1, "pattern_damping": 0.58},
    ),
    (
        {"feedback": 0.56, "space": 0.32, "mix": 0.9, "tone": 108, "warp_pitch_interval": 0, "warp_pitch_depth": 0, "warp_delay_min": 180, "warp_delay_max": 420, "warp_mod_rate": 0.12, "warp_mod_depth": 0.06, "warp_mod_waveform": 0, "warp_resonance": 0.55, "warp_stereo_phase": 0.08, "warp_width": 0.65, "warp_damping": 0.25, "warp_drive": 0.12, "warp_wow": 0.05, "warp_flutter": 0.02, "warp_makeup": 1},
        {"feedback": 0.62, "space": 0.48, "mix": 0.94, "tone": 101, "warp_pitch_interval": 7, "warp_pitch_depth": 0.72, "warp_delay_min": 65, "warp_delay_max": 480, "warp_mod_rate": 0.18, "warp_mod_depth": 0.38, "warp_mod_waveform": 1, "warp_resonance": 0.35, "warp_stereo_phase": 0.25, "warp_width": 0.85, "warp_damping": 0.35, "warp_drive": 0.2, "warp_wow": 0.28, "warp_flutter": 0.1, "warp_makeup": 1},
        {"feedback": 0.68, "space": 0.62, "mix": 0.96, "tone": 94, "warp_pitch_interval": 12, "warp_pitch_depth": 0.5, "warp_delay_min": 140, "warp_delay_max": 900, "warp_mod_rate": 0.11, "warp_mod_depth": 0.72, "warp_mod_waveform": 0, "warp_resonance": 0.65, "warp_stereo_phase": 0.5, "warp_width": 1, "warp_damping": 0.48, "warp_drive": 0.28, "warp_wow": 0.35, "warp_flutter": 0.16, "warp_makeup": 1.05},
        {"feedback": 0.72, "space": 0.78, "mix": 0.98, "tone": 84, "warp_pitch_interval": -12, "warp_pitch_depth": 0.9, "warp_delay_min": 35, "warp_delay_max": 1200, "warp_mod_rate": 0.07, "warp_mod_depth": 0.9, "warp_mod_waveform": 3, "warp_resonance": 0.42, "warp_stereo_phase": 0.33, "warp_width": 1, "warp_damping": 0.62, "warp_drive": 0.62, "warp_wow": 0.85, "warp_flutter": 0.55, "warp_makeup": 0.95},
    ),
)

VARIATION_NAMES_BY_BANK = {
    0: MICRO_VARIATION_NAMES,
    1: GRANULE_VARIATION_NAMES,
    2: GLITCH_VARIATION_NAMES,
    3: MULTIDELAY_VARIATION_NAMES,
}
VARIATION_MACROS_BY_BANK = {
    0: MICRO_VARIATION_MACROS,
    1: GRANULE_VARIATION_MACROS,
    2: GLITCH_VARIATION_MACROS,
    3: MULTIDELAY_VARIATION_MACROS,
}

# Phase 2 routes every canonical four-way selection into active DSP. Keep this
# set as the explicit compatibility hook for any future macro-only sound.
MACRO_ONLY_VARIATION_EFFECTS = set()


def variation_role(identity):
    return "STARTING VARIATION" if identity in MACRO_ONLY_VARIATION_EFFECTS else "BEHAVIOR"


def bank_effect_for_engine(mode, variant):
    """Return an exact canonical (bank, effect), never a compatibility alias."""
    mode = int(mode) % len(ENGINE_NAMES)
    variant = max(0, min(2, round(variant)))
    if mode == 5:
        return 0, variant
    if mode == 0:
        return 1, variant
    if mode == 1:
        return (2, variant) if variant < 2 else None
    if mode == 2:
        return (2, 2) if variant == 0 else None
    if mode == 4:
        if variant == 0:
            return 3, 0
        if variant == 2:
            return 3, 1
    return None


LEGACY_EFFECTS = {
    (1, 2): ("CHOP", 2),
    (2, 1): ("ARP DOWN", 2),
    (2, 2): ("ARP RANDOM", 2),
    (3, 0): ("TAPE REVERSE", 3),
    (3, 1): ("REVERSE SWELL", 3),
    (3, 2): ("REVERSE WARP", 3),
    (4, 1): ("PING", 3),
}


def legacy_effect_for_engine(mode, variant):
    """Return the explicit legacy label/bank for an old preset engine state."""
    key = (int(mode) % len(ENGINE_NAMES), max(0, min(2, round(variant))))
    return LEGACY_EFFECTS.get(key)


def bank_effect_target(bank, effect):
    """Return an existing (engine, variant) target for a canonical effect."""
    _, mode, variant = BANK_EFFECTS[bank][effect]
    return mode, variant


PRESET_NAMES = (
    "INFINITE GLASS", "DARK CATHEDRAL", "TAPE NEBULA", "SLOW CONSTELLATION",
    "HARD BLOCKS", "INTERRUPT", "CHOP SHOP", "ARP RISE",
    "ARP SCATTER", "TAPE RETURN", "REVERSE WARP", "DELAY FIELD",
    "RESONANT WARP", "MOSAIC", "MICRO SEQ", "GLIDE DOWN",
)
REFERENCE_PRESET_COUNT = 4
REFERENCE_SEEDS = (1701, 2713, 3911, 4903)

# Per-engine variants (sub-modes). Selecting a variant applies a parameter
# macro for that engine. Names match the design handoff.
VARIANT_NAMES = (
    ("BLOOM", "TUNNEL", "CONSTELLATION"),
    ("BLOCKS", "INTERRUPT", "CHOP"),
    ("UP", "DOWN", "RANDOM"),
    ("TAPE", "SWELL", "WARP"),
    ("PATTERN", "PING", "WARP"),
    ("MOSAIC", "SEQ", "GLIDE"),
)
VARIANTS = (
    (
        {"grain": 240, "delay": 520, "texture": 0.68, "density": 0.52, "onset": 0.62, "feedback": 0.48, "space": 0.55, "tone": 106, "pitch": 0, "pitchmix": 0.0, "mix": 0.84},
        {"grain": 720, "delay": 900, "texture": 0.76, "density": 0.64, "onset": 0.52, "feedback": 0.70, "space": 0.72, "tone": 96, "pitch": -12, "pitchmix": 0.0, "mix": 0.91},
        {"grain": 105, "delay": 420, "texture": 0.46, "density": 0.72, "onset": 0.72, "feedback": 0.42, "space": 0.38, "tone": 110, "pitch": 0, "pitchmix": 0.0, "mix": 0.88},
    ),
    (
        {"grain": 115, "density": 0.38, "bpm": 92, "subdivision": 0.5, "texture": 0.28, "feedback": 0.38, "space": 0.22, "tone": 108, "mix": 0.88},
        {"grain": 48, "density": 0.92, "bpm": 142, "subdivision": 0.25, "texture": 0.88, "feedback": 0.68, "space": 0.48, "tone": 94, "mix": 0.94},
        {"grain": 210, "density": 0.70, "bpm": 108, "subdivision": 0.333333, "texture": 0.52, "feedback": 0.52, "space": 0.30, "tone": 88, "mix": 0.91},
    ),
    (
        {"grain": 150, "bpm": 116, "subdivision": 0.5, "density": 0.48, "tone": 108, "pitch": 0, "feedback": 0.42, "space": 0.34, "mix": 0.90},
        {"grain": 125, "bpm": 132, "subdivision": 0.25, "density": 0.72, "tone": 100, "pitch": -12, "feedback": 0.58, "space": 0.48, "mix": 0.93},
        {"grain": 260, "bpm": 88, "subdivision": 0.75, "density": 0.88, "tone": 92, "pitch": -5, "feedback": 0.74, "space": 0.68, "mix": 0.95},
    ),
    (
        {"grain": 260, "delay": 420, "texture": 0.38, "feedback": 0.46, "space": 0.30, "tone": 108, "mix": 0.88},
        {"grain": 820, "delay": 1500, "texture": 0.82, "feedback": 0.82, "space": 0.74, "tone": 90, "mix": 0.96},
        {"grain": 360, "delay": 760, "texture": 0.62, "feedback": 0.74, "space": 0.52, "tone": 98, "pitch": -12, "pitchmix": 0.45, "mix": 0.93},
    ),
    (  # MULTI DELAY
        {"bpm": 104, "subdivision": 0.5, "feedback": 0.38, "space": 0.22, "mix": 0.82, "tone": 110},
        {"bpm": 122, "subdivision": 0.333333, "feedback": 0.66, "space": 0.46, "mix": 0.90, "tone": 98},
        {"bpm": 146, "subdivision": 0.25, "feedback": 0.84, "space": 0.72, "mix": 0.96, "tone": 86},
    ),
    (  # MICRO LOOP
        {"grain": 185, "subdivision": 0.5, "feedback": 0.42, "space": 0.28, "mix": 0.88, "tone": 106},
        {"grain": 62, "subdivision": 0.25, "feedback": 0.28, "space": 0.16, "mix": 0.94, "tone": 112},
        {"grain": 460, "subdivision": 0.75, "feedback": 0.62, "space": 0.58, "mix": 0.91, "tone": 90},
    ),
)

# XY pad macros per engine. Each axis is a label followed by two or more
# (param_key, low, high, curve) targets. The first target also positions the
# dot when a preset or fader changes externally.
XY_SPECS = (
    (  # Granules: grain character / event activity
        ("SHAPE →", ("texture", 0.05, 0.95, "lin"), ("grain", 55, 850, "log"),
         ("tone", 116, 84, "lin")),
        ("ACTIVITY", ("density", 0.08, 1, "lin"), ("onset", 0.25, 0.92, "lin"),
         ("bpm", 65, 165, "lin")),
    ),
    (  # Glitch: fragment shape / trigger activity
        ("SHAPE →", ("grain", 350, 40, "log"), ("texture", 0.12, 0.95, "lin"),
         ("tone", 114, 86, "lin")),
        ("ACTIVITY", ("density", 0.08, 1, "lin"), ("bpm", 65, 185, "lin"),
         ("onset", 0.28, 0.9, "lin")),
    ),
    (  # Arp: repeat articulation / clock and ambience
        ("SHAPE →", ("grain", 320, 45, "log"), ("texture", 0.12, 0.95, "lin"),
         ("tone", 114, 84, "lin"),
         ("pitchmix", 0, 0.55, "lin")),
        ("ACTIVITY", ("density", 0.08, 1, "lin"), ("onset", 0.28, 0.9, "lin"),
         ("bpm", 55, 190, "lin"), ("feedback", 0.08, 0.88, "lin"), ("space", 0.08, 0.72, "lin"),
         ("mix", 0.76, 0.98, "lin")),
    ),
    (  # Legacy Reverse: memory shape / depth
        ("SHAPE →", ("grain", 120, 1000, "log"), ("texture", 0.08, 0.92, "lin"),
         ("tone", 115, 84, "lin")),
        ("ACTIVITY", ("delay", 20, 1000, "log"), ("space", 0.08, 0.78, "lin"),
         ("mix", 0.76, 0.98, "lin")),
    ),
    (  # Multi Delay: timing/filter shape / repeat intensity
        ("SHAPE →", ("texture", 0.08, 0.95, "lin"), ("grain", 500, 55, "log"),
         ("bpm", 50, 190, "lin"), ("tone", 116, 82, "lin")),
        ("ACTIVITY", ("density", 0.08, 1, "lin"), ("onset", 0.28, 0.9, "lin"),
         ("feedback", 0.08, 0.9, "lin"), ("space", 0.05, 0.76, "lin"),
         ("mix", 0.72, 0.98, "lin")),
    ),
    (  # Micro Loop: slice/pitch shape / clocked repeat intensity
        ("SHAPE →", ("grain", 500, 40, "log"), ("texture", 0.12, 0.95, "lin"),
         ("tone", 115, 84, "lin"),
         ("pitchmix", 0, 0.6, "lin")),
        ("ACTIVITY", ("density", 0.08, 1, "lin"), ("onset", 0.28, 0.9, "lin"),
         ("bpm", 55, 190, "lin"), ("feedback", 0.08, 0.88, "lin"),
         ("space", 0.05, 0.74, "lin")),
    ),
)

AMBIENT_XY_SPEC = (
    ("EVOLUTION →", ("ambient_evolution", 0, 1, "lin")),
    ("REGENERATE", ("ambient_regenerate", 0, 1, "lin")),
)

# Fader specs: (key, label, low, high, color, unit, curve)
PERFORM_SLIDERS = (
    ("ambient_time", "TIME", 0, 1, BLUE, "%", "lin"),
    ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
    ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
    ("mix", "MIX", 0, 1, TEAL, "%", "lin"),
)
EDIT_SLIDERS = (
    ("grain", "GRAIN", 40, 1000, TEAL, "ms", "log"),
    ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
    ("pitch", "PITCH", -24, 24, BLUE, "st", "lin"),
    ("pitchmix", "PITCH MIX", 0, 1, BLUE, "%", "lin"),
    ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
    ("onset", "ONSET", 0, 1, RED, "%", "lin"),
    ("texture", "TEXTURE", 0, 1, ORANGE, "%", "lin"),
    ("density", "DENSITY", 0, 1, PURPLE, "%", "lin"),
)

# Every canonical processor gets an editor made from the controls that shape
# its actual signal/event path.  The underlying state keys remain shared for
# preset compatibility, while labels describe what the control means in this
# processor.  Unsupported/no-op parameters are deliberately omitted.
EDIT_SLIDERS_BY_EFFECT = {
    (0, 0): (  # MOSAIC
        ("grain", "FRAGMENT", 40, 900, TEAL, "ms", "log"),
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("pitch", "PITCH", -24, 24, BLUE, "st", "lin"),
        ("density", "OVERLAP", 0, 1, PURPLE, "%", "lin"),
        ("feedback", "REPEATS", 0, 0.97, ORANGE, "%", "lin"),
        ("onset", "TRIGGER", 0, 1, RED, "%", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
    ),
    (0, 1): (  # SEQ
        ("grain", "STEP LENGTH", 40, 900, TEAL, "ms", "log"),
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("pitch", "TRANSPOSE", -24, 24, BLUE, "st", "lin"),
        ("density", "STEP ACTIVITY", 0, 1, PURPLE, "%", "lin"),
        ("feedback", "REPEATS", 0, 0.97, ORANGE, "%", "lin"),
        ("onset", "TRIGGER", 0, 1, RED, "%", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
    ),
    (0, 2): (  # GLIDE
        ("grain", "WINDOW", 40, 900, TEAL, "ms", "log"),
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("pitch", "BASE PITCH", -24, 24, BLUE, "st", "lin"),
        ("density", "MOTION", 0, 1, PURPLE, "%", "lin"),
        ("feedback", "TRAILS", 0, 0.97, ORANGE, "%", "lin"),
        ("onset", "TRIGGER", 0, 1, RED, "%", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
    ),
    (1, 0): (  # BLOOM
        ("ambient_time", "MEMORY", 0, 1, BLUE, "%", "lin"),
        ("ambient_evolution", "EVOLUTION", 0, 1, TEAL, "%", "lin"),
        ("ambient_regenerate", "REGENERATE", 0, 1, ORANGE, "%", "lin"),
        ("onset", "CAPTURE SENS", 0, 1, RED, "%", "lin"),
        ("space", "BLOOM SPACE", 0, 1, PURPLE, "%", "lin"),
        ("tone", "BRIGHTNESS", 50, 120, GREEN, "midi", "lin"),
        ("mix", "WET MIX", 0, 1, TEAL, "%", "lin"),
    ),
    (1, 1): (  # TUNNEL
        ("ambient_time", "CYCLE DEPTH", 0, 1, BLUE, "%", "lin"),
        ("ambient_evolution", "DRIFT", 0, 1, TEAL, "%", "lin"),
        ("ambient_regenerate", "SUSTAIN", 0, 1, ORANGE, "%", "lin"),
        ("onset", "CAPTURE SENS", 0, 1, RED, "%", "lin"),
        ("space", "CHAMBER", 0, 1, PURPLE, "%", "lin"),
        ("tone", "FILTER", 50, 120, GREEN, "midi", "lin"),
        ("mix", "WET MIX", 0, 1, TEAL, "%", "lin"),
    ),
    (1, 2): (  # CONSTELLATION
        ("ambient_time", "MEMORY RANGE", 0, 1, BLUE, "%", "lin"),
        ("ambient_evolution", "MOVEMENT", 0, 1, TEAL, "%", "lin"),
        ("ambient_regenerate", "TAIL", 0, 1, ORANGE, "%", "lin"),
        ("onset", "ATTACK SENS", 0, 1, RED, "%", "lin"),
        ("space", "FIELD SIZE", 0, 1, PURPLE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
        ("mix", "WET MIX", 0, 1, TEAL, "%", "lin"),
    ),
    (2, 0): (  # BLOCKS
        ("grain", "BLOCK SIZE", 30, 350, TEAL, "ms", "log"),
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("density", "ACTIVITY", 0, 1, PURPLE, "%", "lin"),
        ("onset", "TRIGGER SENS", 0, 1, RED, "%", "lin"),
        ("feedback", "REPEATS", 0, 0.97, ORANGE, "%", "lin"),
        ("texture", "BLOCK SHAPE", 0, 1, ORANGE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
    ),
    (2, 1): (  # INTERRUPT
        ("grain", "STUTTER SIZE", 30, 350, TEAL, "ms", "log"),
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("density", "PROBABILITY", 0, 1, PURPLE, "%", "lin"),
        ("onset", "TRIGGER SENS", 0, 1, RED, "%", "lin"),
        ("feedback", "BURST LENGTH", 0, 0.97, ORANGE, "%", "lin"),
        ("texture", "VARIATION", 0, 1, ORANGE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
    ),
    (2, 2): (  # ARP
        ("grain", "NOTE LENGTH", 40, 350, TEAL, "ms", "log"),
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("pitch", "ROOT PITCH", -24, 24, BLUE, "st", "lin"),
        ("pitchmix", "PITCH VOICE", 0, 1, BLUE, "%", "lin"),
        ("density", "ACTIVITY", 0, 1, PURPLE, "%", "lin"),
        ("feedback", "REPEATS", 0, 0.97, ORANGE, "%", "lin"),
        ("tone", "TONE", 50, 120, GREEN, "midi", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
    ),
    (3, 0): (  # PATTERN
        ("bpm", "TEMPO", 40, 200, GOLD, "bpm", "lin"),
        ("feedback", "FEEDBACK", 0, 0.97, ORANGE, "%", "lin"),
        ("tone", "FILTER", 50, 120, GREEN, "midi", "lin"),
        ("grain", "EVENT SIZE", 40, 1000, TEAL, "ms", "log"),
        ("density", "EVENT RATE", 0, 1, PURPLE, "%", "lin"),
        ("onset", "TRIGGER SENS", 0, 1, RED, "%", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
        ("mix", "WET MIX", 0, 1, TEAL, "%", "lin"),
    ),
    (3, 1): (  # WARP
        ("bpm", "WARP RATE", 40, 200, GOLD, "bpm", "lin"),
        ("feedback", "REGEN", 0, 0.97, ORANGE, "%", "lin"),
        ("tone", "FILTER", 50, 120, GREEN, "midi", "lin"),
        ("grain", "PHRASE SIZE", 40, 1000, TEAL, "ms", "log"),
        ("delay", "EVENT AGE", 20, 1800, BLUE, "ms", "log"),
        ("texture", "BEND SHAPE", 0, 1, ORANGE, "%", "lin"),
        ("space", "SPACE", 0, 1, PURPLE, "%", "lin"),
        ("mix", "WET MIX", 0, 1, TEAL, "%", "lin"),
    ),
}

ADVANCED_GROUPS = ("CORE", "RHYTHM", "CHARACTER", "SHARED", "PITCH", "HERO")
ADVANCED_GROUP_COLORS = (TEAL, GOLD, ORANGE, PURPLE, GREEN, RED)


def edit_sliders_for_group(identity, group):
    """Return only one purpose-based page from the active effect schema."""
    return tuple(
        (parameter.bridge_key, parameter.label, parameter.low, parameter.high,
         _EFFECT_PARAMETER_COLORS.get(parameter.bridge_key, TEAL),
         parameter.unit, parameter.curve)
        for parameter in schema_for(identity)
        if parameter.group == group
    )

# Phase 0 namespaced schema is the runtime authority.  The legacy literal
# above remains temporarily as a readable migration reference while presets
# still use the old Pd keys; editor labels/ranges now come from the validated
# schema and can no longer drift independently from persistence metadata.
_EFFECT_PARAMETER_COLORS = {
    "grain": TEAL, "ambient_time": BLUE,
    "bpm": GOLD, "subdivision": GOLD,
    "pitch": BLUE, "pitchmix": BLUE,
    "density": PURPLE, "onset": RED,
    "feedback": ORANGE, "ambient_regenerate": ORANGE,
    "texture": ORANGE, "ambient_evolution": TEAL,
    "tone": GREEN, "space": PURPLE, "mix": TEAL,
    "arp_gate": TEAL, "arp_voice_mix": BLUE, "arp_length": GOLD,
    "arp_swing": ORANGE, "arp_octaves": BLUE, "arp_scale": GREEN,
    "arp_direction": PURPLE,
    "ambient_capture_policy": RED, "ambient_voice_count": GOLD,
    "ambient_particle_life": TEAL, "ambient_attack": BLUE,
    "ambient_release": PURPLE, "ambient_width": BLUE,
    "ambient_diffusion_depth": TEAL, "ambient_damping": ORANGE,
    "ambient_pitch_set": GREEN, "ambient_pitch_probability": GOLD,
    "ambient_harmonic_level": BLUE, "ambient_pitch_range": PURPLE,
    "bloom_harmonic_interval": RED,
    "tunnel_cycle_period": GOLD, "tunnel_scan_direction": TEAL,
    "tunnel_descent_interval": BLUE, "tunnel_resonance": ORANGE,
    "constellation_particle_rate": GOLD,
    "constellation_reverse_chance": PURPLE,
    "mosaic_fragment_size": TEAL, "mosaic_position_jitter": GOLD,
    "mosaic_reverse_chance": PURPLE,
    "seq_length": GOLD, "seq_direction": PURPLE,
    "seq_rotation": BLUE, "seq_swing": ORANGE,
    "glide_start": BLUE, "glide_end": GREEN,
    "glide_direction": PURPLE, "glide_rate": GOLD,
    "glide_curve": ORANGE, "glide_quantize": GREEN,
    "glide_deviation": RED, "glide_overlap": TEAL,
    "glide_stereo_phase": BLUE,
    "micro_capture_position": BLUE, "micro_capture_jitter": GOLD,
    "micro_reverse_chance": PURPLE, "micro_pitch_set": GREEN,
    "micro_repeat_count": GOLD, "micro_repeat_decay": ORANGE,
    "micro_pan": BLUE, "micro_spread": TEAL,
    "blocks_length": GOLD, "blocks_size_jitter": ORANGE,
    "blocks_gate_attack": BLUE, "blocks_gate_release": PURPLE,
    "blocks_stereo_offset": TEAL, "blocks_reverse_chance": PURPLE,
    "blocks_pitch_chance": GREEN, "blocks_pitch_range": BLUE,
    "blocks_swing": ORANGE, "blocks_repeat_count": GOLD,
    "blocks_repeat_spacing": TEAL, "blocks_repeat_decay": ORANGE,
    "interrupt_gate_depth": RED, "interrupt_gate_length": TEAL,
    "interrupt_burst_count": GOLD, "interrupt_burst_rate": BLUE,
    "interrupt_probability": PURPLE, "interrupt_retrigger_policy": ORANGE,
    "interrupt_stereo_alternation": TEAL,
    "interrupt_attack": BLUE, "interrupt_release": PURPLE,
    "interrupt_swing": ORANGE,
    "pattern_left_division": BLUE, "pattern_right_division": TEAL,
    "pattern_tap_count": GOLD,
    "pattern_tap_1_level": GREEN, "pattern_tap_1_pan": PURPLE,
    "pattern_tap_2_level": GREEN, "pattern_tap_2_pan": PURPLE,
    "pattern_tap_3_level": GREEN, "pattern_tap_3_pan": PURPLE,
    "pattern_tap_4_level": GREEN, "pattern_tap_4_pan": PURPLE,
    "pattern_length": GOLD, "pattern_rotation": BLUE,
    "pattern_direction": PURPLE, "pattern_swing": ORANGE,
    "pattern_diffusion": TEAL, "pattern_width": BLUE,
    "pattern_damping": ORANGE,
    "warp_pitch_interval": GREEN, "warp_pitch_depth": PURPLE,
    "warp_delay_min": BLUE, "warp_delay_max": TEAL,
    "warp_mod_rate": GOLD, "warp_mod_depth": PURPLE,
    "warp_mod_waveform": ORANGE, "warp_resonance": RED,
    "warp_stereo_phase": BLUE, "warp_width": TEAL,
    "warp_damping": ORANGE, "warp_drive": RED,
    "warp_wow": GOLD, "warp_flutter": PURPLE, "warp_makeup": GREEN,
    "reverse_window": TEAL, "reverse_read_offset": BLUE,
    "reverse_speed_ratio": GOLD, "reverse_direction": PURPLE,
    "reverse_crossfade": ORANGE, "reverse_envelope": GREEN,
    "reverse_stereo_offset": BLUE, "reverse_feedback_send": RED,
}
EDIT_SLIDERS_BY_EFFECT = {
    identity: tuple(
        (parameter.bridge_key, parameter.label, parameter.low, parameter.high,
         _EFFECT_PARAMETER_COLORS.get(parameter.bridge_key, TEAL),
         parameter.unit, parameter.curve)
        for parameter in schema_for(identity)
    )
    for identity in (
        (0, 0), (0, 1), (0, 2),
        (1, 0), (1, 1), (1, 2),
        (2, 0), (2, 1), (2, 2),
        (3, 0), (3, 1),
    )
}


def edit_sliders_for_effect(identity):
    """Return the truthful continuous editor for a canonical effect."""
    return EDIT_SLIDERS_BY_EFFECT.get(identity, EDIT_SLIDERS)


def legacy_sliders_for_group(sound, group):
    """Return one truthful page for an explicitly selected legacy engine."""
    return tuple(
        (parameter.bridge_key, parameter.label, parameter.low, parameter.high,
         _EFFECT_PARAMETER_COLORS.get(parameter.bridge_key, TEAL),
         parameter.unit, parameter.curve)
        for parameter in legacy_group(sound, group)
    )

LEVEL_SLIDERS = (
    ("input_gain", "INPUT GAIN", 0, 8, TEAL, "x", "lin"),
    ("output_gain", "OUTPUT TRIM", 0, 2, ORANGE, "x", "lin"),
    ("master_volume", "SYSTEM VOLUME", 0, 4, GREEN, "x", "lin"),
)

MOD_SLIDERS = (
    ("pitch", "BASE PITCH", -24, 24, BLUE, "st", "lin"),
    ("pitchmix", "PITCH VOICE", 0, 1, TEAL, "%", "lin"),
    ("mod_depth", "MOD DEPTH", 0, 12, PURPLE, "depth", "lin"),
    ("mod_rate", "MOD RATE", 0.05, 8, GOLD, "Hz", "log"),
)


# Tempo subdivisions for synced engines (label, beat fraction).
SUBDIVISIONS = (("1/4", 1.0), ("1/8", 0.5), ("1/8T", 1.0 / 3.0), ("1/16", 0.25), ("1/8D", 0.75))
REVERB_STYLES = (("ROOM", 0), ("HALL", 1), ("PLATE", 2), ("SPACE", 3))
LOOP_QUANTIZE = (("FREE", 0), ("BEAT", 1), ("BAR", 2))
LOOP_BARS = (("FREE", 0), ("1 BAR", 1), ("2 BARS", 2), ("4 BARS", 4), ("8 BARS", 8))
LAYER_SOURCES = ("INPUT", "FX RETURN", "FINAL BUS", "LAYER A")
EVENT_DIRECTIONS = ("FORWARD", "REVERSE", "ALTERNATE", "RANDOM")
CAPTURE_POLICIES = ("ALWAYS", "ONSET", "MANUAL", "HOLD EXISTING")
AMBIENT_PITCH_SETS = ("OCTAVES", "FIFTH FIELD", "FOURTHS", "UPWARD", "DOWNWARD")
AMBIENT_PITCH_RANGES = ("UNISON", "FIFTH", "OCTAVE")
# Sound params remembered per engine (Phase 16 per-effect memory).
PARAM_KEYS = ("grain", "delay", "bpm", "pitch", "pitchmix", "texture",
              "density", "onset", "tone", "feedback", "space", "mix",
              "ambient_time", "ambient_evolution", "ambient_regenerate",
              "ambient_capture_policy", "ambient_voice_count",
              "ambient_particle_life", "ambient_attack", "ambient_release",
              "ambient_width", "ambient_diffusion_depth", "ambient_damping",
              "ambient_pitch_set", "ambient_pitch_probability",
              "ambient_harmonic_level", "ambient_pitch_range",
              "bloom_harmonic_interval",
              "tunnel_cycle_period", "tunnel_scan_direction",
              "tunnel_descent_interval", "tunnel_resonance",
              "constellation_particle_rate", "constellation_reverse_chance",
              "mosaic_fragment_size", "mosaic_position_jitter",
              "mosaic_reverse_chance",
              "seq_length", "seq_direction", "seq_rotation", "seq_swing",
              "glide_start", "glide_end", "glide_direction", "glide_rate",
              "glide_curve", "glide_quantize", "glide_deviation",
              "glide_overlap", "glide_stereo_phase",
              "micro_capture_position", "micro_capture_jitter",
              "micro_reverse_chance", "micro_pitch_set",
              "micro_repeat_count", "micro_repeat_decay",
              "micro_pan", "micro_spread",
              "blocks_length", "blocks_size_jitter", "blocks_gate_attack",
              "blocks_gate_release", "blocks_stereo_offset",
              "blocks_reverse_chance", "blocks_pitch_chance",
              "blocks_pitch_range", "blocks_swing", "blocks_repeat_count",
              "blocks_repeat_spacing", "blocks_repeat_decay",
              "interrupt_gate_depth", "interrupt_gate_length",
              "interrupt_burst_count", "interrupt_burst_rate",
              "interrupt_probability", "interrupt_retrigger_policy",
              "interrupt_stereo_alternation", "interrupt_attack",
              "interrupt_release", "interrupt_swing",
              "pattern_left_division", "pattern_right_division",
              "pattern_tap_count", "pattern_tap_1_level", "pattern_tap_1_pan",
              "pattern_tap_2_level", "pattern_tap_2_pan",
              "pattern_tap_3_level", "pattern_tap_3_pan",
              "pattern_tap_4_level", "pattern_tap_4_pan",
              "pattern_length", "pattern_rotation", "pattern_direction",
              "pattern_swing", "pattern_diffusion", "pattern_width",
              "pattern_damping",
              "warp_pitch_interval", "warp_pitch_depth",
              "warp_delay_min", "warp_delay_max", "warp_mod_rate",
              "warp_mod_depth", "warp_mod_waveform", "warp_resonance",
              "warp_stereo_phase", "warp_width", "warp_damping",
              "warp_drive", "warp_wow", "warp_flutter", "warp_makeup",
              "reverse_window", "reverse_read_offset", "reverse_speed_ratio",
              "reverse_direction", "reverse_crossfade", "reverse_envelope",
              "reverse_stereo_offset", "reverse_feedback_send",
              "arp_gate", "arp_voice_mix", "arp_length", "arp_swing",
              "arp_octaves", "arp_scale", "arp_direction")


DEFAULTS = {
    "demo": 1.0, "freeze": 0.0, "bypass": 0.0, "mode": 0.0,
    "variant": 0.0, "effect_variation": 0.0, "event_direction": 0.0,
    "clouds_mode": 0.0, "subdivision": 0.5,
    "reverb_style": 0.0, "midiclock": 0.0,
    "input_gain": 0.8, "output_gain": 1.0, "master_volume": 1.0,
    "source_monitor": 1.0, "loop_monitor": 1.0,
    "mod_depth": 0.0, "mod_rate": 0.3,
    "grain": 220.0, "delay": 480.0, "bpm": 100.0, "pitch": 0.0, "pitchmix": 0.0,
    "texture": 0.55, "density": 0.5, "onset": 0.5, "tone": 110.0,
    "feedback": 0.45, "space": 0.3, "mix": 0.82,
    "arp_gate": 0.72, "arp_voice_mix": 0.82, "arp_length": 8.0,
    "arp_swing": 0.0, "arp_octaves": 2.0, "arp_scale": 1.0,
    "arp_direction": 0.0,
    "ambient_capture_policy": 0.0, "ambient_voice_count": 8.0,
    "ambient_particle_life": 1.0, "ambient_attack": 320.0,
    "ambient_release": 1800.0, "ambient_width": 0.85,
    "ambient_diffusion_depth": 0.72, "ambient_damping": 0.35,
    "ambient_pitch_set": 3.0, "ambient_pitch_probability": 1.0,
    "ambient_harmonic_level": 1.0, "ambient_pitch_range": 2.0,
    "bloom_harmonic_interval": 12.0,
    "tunnel_cycle_period": 12000.0, "tunnel_scan_direction": -1.0,
    "tunnel_descent_interval": -12.0, "tunnel_resonance": 0.45,
    "constellation_particle_rate": 1.0,
    "constellation_reverse_chance": 0.5,
    "mosaic_fragment_size": 1800.0, "mosaic_position_jitter": 1.0,
    "mosaic_reverse_chance": 0.0,
    "seq_length": 16.0, "seq_direction": 0.0, "seq_rotation": 0.0,
    "seq_swing": 0.0,
    "glide_start": -12.0, "glide_end": 12.0, "glide_direction": 0.0,
    "glide_rate": 1.0, "glide_curve": 0.0, "glide_quantize": 1.0,
    "glide_deviation": 0.0, "glide_overlap": 0.45,
    "glide_stereo_phase": 0.2,
    "micro_capture_position": 0.12, "micro_capture_jitter": 0.1,
    "micro_reverse_chance": 0.0, "micro_pitch_set": 0.0,
    "micro_repeat_count": 2.0, "micro_repeat_decay": 0.45,
    "micro_pan": 0.0, "micro_spread": 1.0,
    "blocks_length": 16.0, "blocks_size_jitter": 0.15,
    "blocks_gate_attack": 5.0, "blocks_gate_release": 80.0,
    "blocks_stereo_offset": 0.1, "blocks_reverse_chance": 0.0,
    "blocks_pitch_chance": 0.25, "blocks_pitch_range": 12.0,
    "blocks_swing": 0.0, "blocks_repeat_count": 3.0,
    "blocks_repeat_spacing": 70.0, "blocks_repeat_decay": 0.4,
    "interrupt_gate_depth": 0.9, "interrupt_gate_length": 0.72,
    "interrupt_burst_count": 4.0, "interrupt_burst_rate": 70.0,
    "interrupt_probability": 0.65, "interrupt_retrigger_policy": 1.0,
    "interrupt_stereo_alternation": 0.35,
    "interrupt_attack": 3.0, "interrupt_release": 28.0,
    "interrupt_swing": 0.0,
    "pattern_left_division": 0.5, "pattern_right_division": 0.75,
    "pattern_tap_count": 4.0,
    "pattern_tap_1_level": 1.0, "pattern_tap_1_pan": -0.75,
    "pattern_tap_2_level": 0.78, "pattern_tap_2_pan": 0.75,
    "pattern_tap_3_level": 0.58, "pattern_tap_3_pan": -0.25,
    "pattern_tap_4_level": 0.42, "pattern_tap_4_pan": 0.25,
    "pattern_length": 16.0, "pattern_rotation": 0.0,
    "pattern_direction": 0.0, "pattern_swing": 0.0,
    "pattern_diffusion": 0.2, "pattern_width": 0.85,
    "pattern_damping": 0.35,
    "warp_pitch_interval": 0.0, "warp_pitch_depth": 0.0,
    "warp_delay_min": 80.0, "warp_delay_max": 620.0,
    "warp_mod_rate": 0.22, "warp_mod_depth": 0.18,
    "warp_mod_waveform": 0.0, "warp_resonance": 0.28,
    "warp_stereo_phase": 0.25, "warp_width": 0.85,
    "warp_damping": 0.32, "warp_drive": 0.18,
    "warp_wow": 0.2, "warp_flutter": 0.08, "warp_makeup": 0.9,
    "reverse_window": 420.0, "reverse_read_offset": 480.0,
    "reverse_speed_ratio": 1.0, "reverse_direction": 1.0,
    "reverse_crossfade": 90.0, "reverse_envelope": 0.15,
    "reverse_stereo_offset": 18.0, "reverse_feedback_send": 0.35,
    "ambient_capture": 0.82, "ambient_time": 0.1875,
    "ambient_evolution": 0.5, "ambient_regenerate": 0.45,
    "ambient_seed": 1701.0,
    "loop_record": 0.0, "loop_play": 0.0, "loop_reverse": 0.0, "loop_route": 0.0,
    "loop_halfspeed": 0.0, "loop_ms": 1000.0, "loop_phase": 0.0,
    "loop_quantize": 0.0, "loop_bars": 0.0, "loop_armed": 0.0,
    "loop_valid": 0.0, "persistence_busy": 0.0,
    "undo_valid": 0.0, "overdub_active": 0.0, "preset_slot": 0.0,
    "layer2_record": 0.0, "layer2_play": 0.0, "layer2_reverse": 0.0,
    "layer2_route": 0.0, "layer2_halfspeed": 0.0, "layer2_ms": 1000.0,
    "layer2_phase": 0.0, "layer2_quantize": 0.0, "layer2_bars": 0.0,
    "layer2_armed": 0.0, "layer2_valid": 0.0, "layer2_undo_valid": 0.0,
    "layer2_overdub_active": 0.0, "layer2_source": 0.0,
    "loop_gain": 1.0, "loop_pan": 0.0, "loop_mute": 0.0,
    "layer2_gain": 1.0, "layer2_pan": 0.0, "layer2_mute": 0.0,
    "layer_crossfade": 0.0, "layer2_preset_valid": 0.0,
    "pattern_step": 0.0, "beat_step": 0.0, "granule_chain": 0.0,
    "inmeter": -100.0, "outmeter": -100.0,
    "inmeter_l": -100.0, "inmeter_r": -100.0,
    "outmeter_l": -100.0, "outmeter_r": -100.0, "clip": 0.0,
    "output_recording": 0.0, "output_record_seconds": 0.0,
    "output_record_error": 0.0, "expression": 0.0,
    "project_busy": 0.0, "project_error": 0.0, "midi_custom": 0.0,
    "previewing": 0.0,
}


def shade(c, amt):
    """Blend color c toward white (amt>0) or black (amt<0) by |amt|."""
    f = 255 if amt > 0 else 0
    p = abs(amt)
    return tuple(round(ch + (f - ch) * p) for ch in c)


def _interp(stops, t):
    t = max(0.0, min(1.0, t))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if t <= p1:
            span = (p1 - p0) or 1e-9
            k = (t - p0) / span
            return tuple(round(c0[j] + (c1[j] - c0[j]) * k) for j in range(3))
    return stops[-1][1]


class PocketcosmUI:
    @property
    def page(self):
        """Legacy five-page adapter retained for compatibility tests only."""
        return getattr(self, "_page", 0)

    @page.setter
    def page(self, value):
        self._page = int(value)
        if hasattr(self, "router"):
            self._legacy_page_override = True

    def __init__(self) -> None:
        pygame.init()
        pygame.event.set_allowed([
            pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION,
        ])
        flags = pygame.FULLSCREEN | pygame.NOFRAME
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
        pygame.display.set_caption("Pocketcosm")
        print(f"Pocketcosm UI: SDL driver={pygame.display.get_driver()} "
              f"size={self.screen.get_size()}", flush=True)
        pygame.mouse.set_visible(False)
        self.clock = pygame.time.Clock()

        self._fonts: dict = {}
        self._grad: dict = {}
        self._lens: dict = {}

        self.state = dict(DEFAULTS)
        self.effect_parameters = EffectParameterState()
        self._legacy_page_override = False
        self.page = 0
        self.router = RouteStack("play")
        self._legacy_page_override = False
        self.sound_browser_preset_bank = 0
        self.legacy_page_index = 0
        self.legacy_mem = {}
        self.factory_page_index = 0
        self.factory_slot = None
        self.loop_view = 0
        self.loop_layer = "a"
        self.loop_source_only_restore = None
        self.bank = 1
        self.bank_effect = [0, 0, 0, 0]
        self.effect_variation = [[0 for _ in effects] for effects in BANK_EFFECTS]
        self.effect_parameters.capture((1, 0), 0, self.state)
        self.preset_bank = 0
        self.reference_mode = False
        self.reference_return_slot = int(self.state["preset_slot"])
        self.reference_review_index = 0
        self.reference_criterion_index = 0
        self.reference_reset_confirm_until = 0.0
        self.reference_review_message = ""
        self.reference_audition_started = None
        self.listening_session_id = os.environ.get(
            "POCKETCOSM_LISTENING_SESSION", ""
        ).strip()[:64]
        self.listening_store = ListeningReviewStore(
            os.environ.get("POCKETCOSM_LISTENING_REVIEWS", DEFAULT_LISTENING_REVIEW_PATH)
        )
        self.edit_view = 0
        self.advanced_group_index = 0
        self.deep_edit_selected_key = None
        self.deep_edit_baseline = None
        self.deep_edit_undo = None
        self.deep_edit_clipboard = None
        self.deep_edit_compare_snapshot = None
        self.deep_edit_compare_active = False
        self.arp_selected_step = 0
        self.arp_selected_note = 0
        self.seq_selected_step = 0
        self.mask_undo = {}
        self.sub = [0, 0, 0, 0, 0, 0]  # remembered variant per engine
        self.subdiv = 1  # tempo subdivision index
        self.revstyle = 0  # reverb style index
        self.engine_mem = {}  # per-engine remembered sound params
        self.effect_mem = {}  # per-canonical-effect remembered sound params
        self.variation_mem = {}  # per-effect/variation edited sound params
        self.running = True
        self.drag = None
        self.press_target = None
        self.press_started = 0.0
        self.clear_progress = 0.0
        self.last_rx = 0.0
        self.last_sync = 0.0
        self.flash_until = {}
        self.tap_times: list[float] = []
        self.unmuted_master = self.state["master_volume"]
        self.previous = dict(self.state)
        self.peak_hold = {"in": -100.0, "out": -100.0}
        self.calibration_started = None
        self.calibration_clipped = False
        self.calibration_result = None
        self.calibration_journal = CalibrationJournal(
            os.environ.get("POCKETCOSM_CALIBRATION_PATH", DEFAULT_CALIBRATION_PATH)
        )
        self.recording_dir = pathlib.Path(
            os.environ.get("POCKETCOSM_RECORDING_DIR", DEFAULT_RECORDING_DIR)
        ).expanduser()
        self.recording_library = RecordingLibrary(self.recording_dir)
        self.recordings = self.recording_library.list()
        self.recording_index = 0
        self.recording_page_index = 0
        self.recording_name_mode = False
        self.recording_name_text = ""
        self.recording_message = ""
        self.recording_delete_confirm_until = 0.0
        self.preview_path = None
        self.preview_loop_monitor = None
        self.pending_recording_refresh = None
        self.output_record_path = None
        self.output_record_started = None
        self.record_error_text = ""
        self.last_record_storage_check = 0.0
        self.motion = MotionEngine()
        self.motion_view = 0
        self.motion_base = {key: self.state[key] for key in PARAM_KEYS}
        self.motion_sent = {}
        self.motion_was_active = False
        self.motion_discrete = None
        self.pending_motion_recall = None
        self.pending_factory_recall = None
        self.pending_layer_recall = None
        self.pending_layer_print = None
        self.pending_project_audio = None
        self.current_project_id = None
        self.project_index = 0
        self.project_page_index = 0
        self.project_name_mode = None
        self.project_name_text = ""
        self.project_delete_confirm_until = 0.0
        self.project_message = ""
        self.motion_store = MotionPresetStore(
            os.environ.get("POCKETCOSM_MOTION_PRESETS", DEFAULT_MOTION_PRESET_PATH)
        )
        self.layer_store = LayerPresetStore(
            os.environ.get("POCKETCOSM_LAYER_PRESETS", DEFAULT_LAYER_PRESET_PATH)
        )
        self.project_manager = ProjectManager(
            os.environ.get("POCKETCOSM_PROJECT_ROOT", DEFAULT_PROJECT_ROOT),
            motion_path=self.motion_store.path,
            layer_path=self.layer_store.path,
            midi_path=os.environ.get("POCKETCOSM_MIDI_MAPPINGS", DEFAULT_MIDI_MAPPING_PATH),
            live_loops=pathlib.Path(PROJECT_DIR) / "loops",
        )
        self.midi_store = MidiMappingStore(
            os.environ.get("POCKETCOSM_MIDI_MAPPINGS", DEFAULT_MIDI_MAPPING_PATH)
        )
        self.midi = MidiMappingEngine(self.midi_store.load())
        self.midi_storage_available = True
        try:
            self.midi_store.activate(self.midi.mappings)
        except OSError:
            self.midi_storage_available = False
        self.midi_target_index = 0
        self.midi_page_index = 0
        self.midi_last_activity = 0.0
        self.midi_message = (
            "MOVE A CONTROL TO SEE MIDI ACTIVITY"
            if self.midi_storage_available else "MIDI STORAGE UNAVAILABLE"
        )
        self.projects = self.project_manager.list_projects()
        self.recovery_journal = RecoveryJournal(
            os.environ.get("POCKETCOSM_RECOVERY_ROOT", DEFAULT_RECOVERY_ROOT)
        )
        self.autosave = AutosaveScheduler()
        self.pending_recovery = self.recovery_journal.load()

        self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.rx.bind(("127.0.0.1", UI_PORT))
        self.rx.setblocking(False)

        self.set_value("midi_custom", 1 if self.midi.mappings else 0)

        if self.pending_recovery is not None:
            self.restore_recovery(self.pending_recovery)
        self.recovery_journal.checkpoint(
            self.state, self.motion.to_dict(), self.current_project_id,
            effects=self.effect_snapshot(), clean=False,
        )

        self.faceplate = self._build_faceplate()
        self.overlay = self._build_overlay()

    # ----- fonts --------------------------------------------------------------
    def f(self, kind: str, size: int) -> pygame.font.Font:
        key = (kind, size)
        font = self._fonts.get(key)
        if font is None:
            names = {
                "display": "PaytoneOne-Regular.ttf",
                "body": "SairaSemiCondensed-SemiBold.ttf",
                "bold": "SairaSemiCondensed-Bold.ttf",
                "mono": "ShareTechMono-Regular.ttf",
            }
            try:
                font = pygame.font.Font(os.path.join(FONT_DIR, names[kind]), size)
            except Exception:
                font = pygame.font.Font(None, size)
            self._fonts[key] = font
        return font

    def text(self, value, pos, kind, size, color, anchor="topleft", shadow=None):
        if shadow:
            s = self.f(kind, size).render(value, True, shadow)
            r = s.get_rect(); setattr(r, anchor, (pos[0], pos[1] + 1))
            self.screen.blit(s, r)
        surf = self.f(kind, size).render(value, True, color)
        rect = surf.get_rect(); setattr(rect, anchor, pos)
        self.screen.blit(surf, rect)
        return rect

    # ----- gradient + surface caches -----------------------------------------
    def vgrad(self, w, h, stops):
        key = (w, h, tuple(stops))
        surf = self._grad.get(key)
        if surf is None:
            surf = pygame.Surface((w, h))
            for y in range(h):
                t = y / (h - 1) if h > 1 else 0.0
                pygame.draw.line(surf, _interp(stops, t), (0, y), (w, y))
            self._grad[key] = surf
        return surf

    def hgrad(self, w, h, stops):
        key = ("h", w, h, tuple(stops))
        surf = self._grad.get(key)
        if surf is None:
            surf = pygame.Surface((w, h))
            for x in range(w):
                t = x / (w - 1) if w > 1 else 0.0
                pygame.draw.line(surf, _interp(stops, t), (x, 0), (x, h))
            self._grad[key] = surf
        return surf

    def rounded_grad(self, w, h, stops, radius):
        """A rounded-rect-masked vertical gradient surface (cached)."""
        key = ("rg", w, h, tuple(stops), radius)
        surf = self._lens.get(key)
        if surf is None:
            base = self.vgrad(w, h, stops).convert_alpha()
            mask = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=radius)
            base.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            surf = base
            self._lens[key] = surf
        return surf

    # ----- static layers ------------------------------------------------------
    def _build_faceplate(self):
        surf = pygame.Surface((WIDTH, HEIGHT))
        surf.fill(FACE)
        scan = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for y in range(0, HEIGHT, 4):
            pygame.draw.rect(scan, (120, 95, 55, 9), (0, y, WIDTH, 2))
        surf.blit(scan, (0, 0))
        return surf

    def _build_overlay(self):
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        # subtle halftone dots
        dots = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for y in range(0, HEIGHT, 5):
            for x in range(0, WIDTH, 5):
                dots.set_at((x, y), (0, 0, 0, 8))
        ov.blit(dots, (0, 0))
        # bezel rings
        pygame.draw.rect(ov, (230, 210, 154), (0, 0, WIDTH, HEIGHT), 3, border_radius=2)
        pygame.draw.rect(ov, (213, 189, 137), (3, 3, WIDTH - 6, HEIGHT - 6), 2, border_radius=2)
        # corner screws
        for (cx, cy) in ((15, 15), (WIDTH - 15, 15), (15, HEIGHT - 15), (WIDTH - 15, HEIGHT - 15)):
            for i, col in enumerate(((142, 124, 84), (183, 161, 118), (240, 230, 207))):
                pygame.draw.circle(ov, col, (cx, cy), 6 - i * 2)
            pygame.draw.line(ov, (55, 40, 22), (cx - 4, cy - 4), (cx + 4, cy + 4), 2)
        return ov

    # ----- networking ---------------------------------------------------------
    def send(self, message):
        try:
            self.tx.sendto((message + ";\n").encode("ascii"), (PD_HOST, PD_PORT))
        except OSError:
            pass

    def set_value(self, key, value):
        value = float(value)
        if key in PARAM_KEYS:
            self.motion_base[key] = value
        self.state[key] = value
        effect_parameter_changed = False
        if hasattr(self, "effect_parameters"):
            identity = self.active_effect()
            if identity is not None:
                variation = max(0, min(3, round(self.state.get("effect_variation", 0))))
                effect_parameter_changed = self.effect_parameters.set_bridge_value(
                    identity, variation, key, value
                )
        self.send(f"set {key} {value:.6g}")
        self.previous[key] = value
        if (hasattr(self, "autosave")
                and (key in PROJECT_STATE_KEYS or effect_parameter_changed)):
            self.autosave.mark_dirty(time.monotonic())

    def action(self, key):
        self.send(f"action {key}")
        if hasattr(self, "autosave"):
            if key in ("record_request", "overdub_request", "layer2_record_request",
                       "layer2_overdub_request", "clear", "layer2_clear"):
                self.autosave.mark_audio_dirty(time.monotonic())
            else:
                self.autosave.mark_dirty(time.monotonic())

    def action_value(self, key, value):
        self.send(f"action {key} {float(value):.6g}")
        if hasattr(self, "autosave"):
            self.autosave.mark_dirty(time.monotonic())

    def mark_motion_dirty(self):
        if hasattr(self, "autosave"):
            self.autosave.mark_dirty(time.monotonic())

    def available_midi_destinations(self):
        legacy_getter = getattr(self, "active_legacy_sound", None)
        legacy = legacy_getter() if legacy_getter is not None else None
        return (
            midi_destinations_for_legacy(legacy)
            if legacy is not None else midi_destinations_for_effect(self.active_effect())
        )

    def available_motion_targets(self):
        """Return only modulation destinations owned by the active processor."""
        legacy_getter = getattr(self, "active_legacy_sound", None)
        legacy = legacy_getter() if legacy_getter is not None else None
        targets = (
            motion_targets_for_legacy(legacy)
            if legacy is not None else motion_targets_for_effect(self.active_effect())
        )
        return targets or ("MIX",)

    def available_motion_parameter_specs(self):
        """Use the selected processor's narrower, schema-owned safe bounds."""
        legacy_getter = getattr(self, "active_legacy_sound", None)
        legacy = legacy_getter() if legacy_getter is not None else None
        return (
            motion_parameter_specs_for_legacy(legacy)
            if legacy is not None
            else motion_parameter_specs_for_effect(self.active_effect())
        )

    def selected_midi_target(self):
        destinations = self.available_midi_destinations()
        return destinations[
            max(0, min(self.midi_target_index, len(destinations) - 1))
        ][0]

    def set_effect_parameter(self, key, value):
        parameter = PARAMETER_BY_KEY.get(key)
        identity = self.active_effect()
        if parameter is None or identity is None or parameter.effect != effect_name(identity):
            return False
        self.set_value(parameter.bridge_key, parameter.clamp(value))
        return True

    def arp_pattern_state(self):
        """Return the active ARP behaviour's reusable structured pattern."""
        variation = self.active_variation((2, 2))
        return StepPatternState(self.effect_parameters.pattern((2, 2), variation))

    def store_arp_pattern(self, pattern, bridge_keys=None):
        """Persist a pattern edit and send exactly the affected Pd controls."""
        pattern = pattern if isinstance(pattern, StepPatternState) else StepPatternState(pattern)
        variation = self.active_variation((2, 2))
        self.effect_parameters.set_pattern((2, 2), variation, pattern.to_dict())
        values = pattern.bridge_values()
        selected = values if bridge_keys is None else {
            key: values[key] for key in bridge_keys if key in values
        }
        for key, value in selected.items():
            self.send(f"set {key} {float(value):.6g}")
        if hasattr(self, "autosave"):
            self.autosave.mark_dirty(time.monotonic())

    def send_arp_pattern(self):
        self.store_arp_pattern(self.arp_pattern_state())

    def cycle_arp_parameter(self, key, count):
        parameter = PARAMETER_BY_KEY[f"arp.{key}"]
        current = round(self.state.get(parameter.bridge_key, parameter.default))
        value = int(parameter.low) + (
            current - int(parameter.low) + 1
        ) % int(count)
        self.set_effect_parameter(parameter.key, value)

    def seq_pattern_state(self):
        """Return the active SEQ behaviour's authored semitone pattern."""
        variation = self.active_variation((0, 1))
        return SeqPatternState(self.effect_parameters.pattern((0, 1), variation))

    def store_seq_pattern(self, pattern, bridge_keys=None):
        pattern = pattern if isinstance(pattern, SeqPatternState) else SeqPatternState(pattern)
        variation = self.active_variation((0, 1))
        self.effect_parameters.set_pattern((0, 1), variation, pattern.to_dict())
        values = pattern.bridge_values()
        selected = values if bridge_keys is None else {
            key: values[key] for key in bridge_keys if key in values
        }
        for key, value in selected.items():
            self.send(f"set {key} {float(value):.6g}")
        if hasattr(self, "autosave"):
            self.autosave.mark_dirty(time.monotonic())

    def send_seq_pattern(self):
        self.store_seq_pattern(self.seq_pattern_state())

    def cycle_seq_parameter(self, name, choices):
        parameter = PARAMETER_BY_KEY[f"seq.{name}"]
        current = self.state.get(parameter.bridge_key, parameter.default)
        index = min(range(len(choices)), key=lambda item: abs(choices[item] - current))
        self.set_effect_parameter(parameter.key, choices[(index + 1) % len(choices)])

    def mask_pattern_state(self):
        """Project the active clocked effect into the shared enable-mask model."""
        identity = self.active_effect()
        variation = self.active_variation(identity)
        undo_key = (*identity, variation) if identity is not None else ()
        if identity == (2, 2):
            native = self.arp_pattern_state()
            document = native.to_dict()
            return MaskPatternState({
                "version": 1,
                "steps": [step["enabled"] for step in native.steps],
                "seed": document["seed"],
                "undo_steps": self.mask_undo.get(undo_key, []),
            })
        if identity == (0, 1):
            native = self.seq_pattern_state()
            document = native.to_dict()
            return MaskPatternState({
                "version": 1,
                "steps": [step["enabled"] for step in native.steps],
                "seed": document["seed"],
                "undo_steps": self.mask_undo.get(undo_key, []),
            })
        if identity in ((2, 0), (2, 1), (3, 0)):
            return MaskPatternState(self.effect_parameters.pattern(identity, variation))
        return None

    def store_mask_pattern(self, mask):
        """Write a shared mask back through its effect's authoritative format."""
        identity = self.active_effect()
        if identity not in ((0, 1), (2, 0), (2, 1), (2, 2), (3, 0)):
            return False
        mask = mask if isinstance(mask, MaskPatternState) else MaskPatternState(mask)
        variation = self.active_variation(identity)
        document = mask.to_dict()
        self.mask_undo[(*identity, variation)] = document["undo_steps"]
        if identity == (2, 2):
            native = self.arp_pattern_state()
            for index, enabled in enumerate(document["steps"]):
                native.set_step(index, enabled=enabled)
            native.set_seed(document["seed"])
            self.store_arp_pattern(native)
        elif identity == (0, 1):
            native = self.seq_pattern_state()
            for index, enabled in enumerate(document["steps"]):
                native.set_step(index, enabled=enabled)
            native.set_seed(document["seed"])
            self.store_seq_pattern(native)
        else:
            name = effect_name(identity)
            self.effect_parameters.set_pattern(identity, variation, document)
            for key, value in mask.bridge_values(name).items():
                self.send(f"set {key} {float(value):.6g}")
            if hasattr(self, "autosave"):
                self.autosave.mark_dirty(time.monotonic())
        return True

    def send_mask_pattern(self, identity=None):
        identity = self.active_effect() if identity is None else identity
        if identity not in ((2, 0), (2, 1), (3, 0)):
            return
        variation = self.active_variation(identity)
        mask = MaskPatternState(self.effect_parameters.pattern(identity, variation))
        for key, value in mask.bridge_values(effect_name(identity)).items():
            self.send(f"set {key} {float(value):.6g}")

    def save_midi_mappings(self):
        project_path = None
        if self.current_project_id is not None:
            project_path = self.project_manager._path(self.current_project_id)
        try:
            self.midi_store.save(self.midi.mappings, project_path)
        except OSError:
            self.midi_storage_available = False
            self.midi_message = "MAPPING ACTIVE · STORAGE UNAVAILABLE"
            saved = False
        else:
            self.midi_storage_available = True
            saved = True
        self.set_value("midi_custom", 1 if self.midi.mappings else 0)
        if hasattr(self, "autosave"):
            self.autosave.mark_dirty(time.monotonic())
        return saved

    def reload_project_midi(self, project_path):
        self.midi.load(self.midi_store.load_for_project(project_path))
        self.set_value("midi_custom", 1 if self.midi.mappings else 0)
        self.midi_message = (
            f"{len(self.midi.mappings)} PROJECT MAPPINGS LOADED"
            if self.midi.mappings else "LEGACY MIDI CONTROLS ACTIVE"
        )

    def handle_midi_event(self, event_type, number, value, channel):
        """Learn or apply one raw Pd MIDI event."""
        event_type = str(event_type)
        number, value, channel = int(number), int(value), int(channel)
        self.midi_last_activity = time.monotonic()
        event_name = f"CC {number}" if event_type == "cc" else f"NOTE {number}"
        self.midi_message = f"{event_name} · CH {channel} · {value}"
        was_armed = self.midi.armed_target is not None
        current = dict(self.state)
        current["scene_morph"] = self.motion.morph
        identity = self.active_effect()
        if identity is not None:
            document = self.effect_parameters.effect_dict(
                identity, self.active_variation(identity)
            )
            payload = document["effects"].get(effect_name(identity), {})
            current.update(payload.get("variations", {}).get(
                str(self.active_variation(identity)), {}
            ))
        outputs = self.midi.handle(event_type, number, value, channel, current)
        if was_armed and self.midi.armed_target is None:
            learned = self.midi.mapping_for(self.selected_midi_target())
            saved = self.save_midi_mappings()
            self.midi_message = (
                f"LEARNED {event_name} · CH {channel}{'' if saved else ' · NOT SAVED'}"
                if learned else "MIDI LEARN CANCELLED"
            )
        for output_type, target, mapped in outputs:
            if output_type == "set":
                if target == "scene_morph":
                    self.motion.morph = max(0.0, min(1.0, float(mapped)))
                    self.motion.reset_smoothing()
                    self.autosave.mark_dirty(time.monotonic())
                else:
                    if target in PARAMETER_BY_KEY:
                        self.set_effect_parameter(target, mapped)
                    elif target.startswith("ambient_") and target != "ambient_capture":
                        self.set_performance_value(target, mapped)
                    else:
                        self.set_value(target, mapped)
            elif output_type == "action":
                self.action(target)
            elif output_type == "ui_action":
                if target == "scene_a":
                    self.capture_motion_scene("A")
                elif target == "scene_b":
                    self.capture_motion_scene("B")
                elif target == "output_record":
                    self.toggle_output_recording()
                elif target == "project_save":
                    self.save_project()
                elif target == "project_load":
                    self.load_project()
        conflicts = self.midi.conflicts()
        if conflicts:
            self.midi_message = f"MIDI CONFLICT · {len(conflicts)} SHARED CONTROL"

    def _recording_error(self, message):
        self.record_error_text = message
        self.state["output_record_error"] = 1.0

    def start_output_recording(self):
        if self.state.get("previewing", 0.0) >= 0.5:
            self.stop_recording_preview()
        try:
            self.recording_dir.mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(self.recording_dir).free
            if free < MIN_RECORD_START_FREE:
                raise OSError("LOW DISK SPACE")
            path = next_recording_path(self.recording_dir)
            path_text = str(path)
            if (not path_text.isascii() or any(ch.isspace() for ch in path_text)
                    or ";" in path_text or "," in path_text):
                raise OSError("RECORD PATH MUST NOT CONTAIN SPACES")
        except OSError as exc:
            self._recording_error(str(exc).upper())
            return
        self.output_record_path = path
        self.output_record_started = time.monotonic()
        self.last_record_storage_check = self.output_record_started
        self.record_error_text = ""
        self.state["output_record_error"] = 0.0
        self.state["output_record_seconds"] = 0.0
        self.state["output_recording"] = 1.0
        self.send(f"action output_record_start {path_text}")

    def stop_output_recording(self, error=None):
        if self.state.get("output_recording", 0) >= 0.5 or self.output_record_started is not None:
            self.action("output_record_stop")
        self.state["output_recording"] = 0.0
        self.output_record_started = None
        self.pending_recording_refresh = time.monotonic() + 0.25
        if error:
            self._recording_error(error)

    def toggle_output_recording(self):
        if self.state.get("output_recording", 0) >= 0.5:
            self.stop_output_recording()
        else:
            self.start_output_recording()

    def output_record_time(self):
        seconds = max(0, round(self.state.get("output_record_seconds", 0)))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def start_input_calibration(self):
        self.peak_hold["in"] = -100.0
        self.calibration_started = time.monotonic()
        self.calibration_clipped = False
        self.calibration_result = None

    def finish_input_calibration(self):
        if self.calibration_started is None:
            return None
        result = assess_input_peak(
            self.peak_hold["in"], self.state["input_gain"], self.calibration_clipped
        )
        result["applied"] = False
        result["evidence_saved"] = True
        try:
            self.calibration_journal.record(result)
        except OSError:
            result["evidence_saved"] = False
        self.calibration_started = None
        self.calibration_result = result
        return result

    def activate_input_calibration(self):
        if self.calibration_started is not None:
            return
        result = self.calibration_result
        if (result is not None and result.get("action") == "apply"
                and not result.get("applied")):
            gain = float(result["recommended_gain"])
            self.set_value("input_gain", gain)
            result["applied"] = True
            result["evidence_saved"] = True
            try:
                self.calibration_journal.record(result, applied=True)
            except OSError:
                result["evidence_saved"] = False
            return
        self.start_input_calibration()

    def input_calibration_guide(self, now=None):
        now = time.monotonic() if now is None else float(now)
        if self.calibration_started is not None:
            remaining = max(0, math.ceil(
                INPUT_CALIBRATION_SECONDS - (now - self.calibration_started)
            ))
            return ORANGE, f"CALIBRATING {remaining} SEC  ·  PLAY LOUDEST SOURCE"
        result = self.calibration_result
        if result is None:
            return TEAL, "TAP TO CALIBRATE  ·  PLAY LOUDEST SOURCE FOR 10 SEC"
        status = result["status"]
        peak = result["peak_dbfs"]
        saved = "" if result.get("evidence_saved", True) else "  ·  NOT SAVED"
        if result.get("applied"):
            return BLUE, f"APPLIED {result['recommended_gain']:.2f}x  ·  TAP TO VERIFY{saved}"
        if result["action"] == "apply":
            return (RED if status == "HOT" else ORANGE,
                    f"{status}  PK {peak:.1f}  ·  TAP APPLY {result['recommended_gain']:.2f}x{saved}")
        if result["action"] == "retry":
            return RED, f"NO SIGNAL  ·  CHECK SOURCE AND TAP TO RETRY{saved}"
        return GREEN, f"GOOD  PK {peak:.1f}  ·  KEEP {result['input_gain']:.2f}x  ·  TAP RETEST{saved}"

    def refresh_recordings(self, preferred=None):
        self.recordings = self.recording_library.list()
        if preferred is not None:
            preferred = pathlib.Path(preferred)
            for index, recording in enumerate(self.recordings):
                if recording["path"] == preferred:
                    self.recording_index = index
                    break
        self.recording_index = max(
            0, min(self.recording_index, max(0, len(self.recordings) - 1))
        )
        self.recording_page_index = self.recording_index // 4

    def selected_recording(self):
        if not self.recordings:
            return None
        return self.recordings[
            max(0, min(self.recording_index, len(self.recordings) - 1))
        ]

    @staticmethod
    def recording_duration(seconds):
        seconds = max(0, round(seconds))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    @staticmethod
    def recording_size(byte_count):
        if byte_count >= 1024 ** 3:
            return f"{byte_count / 1024 ** 3:.1f} GB"
        return f"{byte_count / 1024 ** 2:.1f} MB"

    def start_recording_preview(self):
        recording = self.selected_recording()
        if recording is None or self.state.get("output_recording", 0.0) >= 0.5:
            return
        path_text = str(recording["path"])
        if (not path_text.isascii() or any(ch.isspace() for ch in path_text)
                or ";" in path_text or "," in path_text):
            self.recording_message = "PREVIEW PATH CANNOT CONTAIN SPACES"
            return
        if self.state.get("previewing", 0.0) >= 0.5:
            self.stop_recording_preview()
        self.preview_loop_monitor = self.state.get("loop_monitor", 1.0)
        if self.preview_loop_monitor < 0.5:
            self.set_value("loop_monitor", 1.0)
        self.send(f"action recording_preview symbol {path_text}")
        self.state["previewing"] = 1.0
        self.preview_path = recording["path"]
        self.recording_message = "PREVIEWING THROUGH FINAL OUTPUT"

    def finish_recording_preview(self):
        self.state["previewing"] = 0.0
        self.preview_path = None
        if self.preview_loop_monitor is not None:
            self.set_value("loop_monitor", self.preview_loop_monitor)
            self.preview_loop_monitor = None

    def stop_recording_preview(self):
        if self.state.get("previewing", 0.0) >= 0.5 or self.preview_path is not None:
            self.action("recording_preview_stop")
        self.finish_recording_preview()

    def rename_recording(self, name):
        recording = self.selected_recording()
        if recording is None or self.state.get("output_recording", 0.0) >= 0.5:
            return
        if self.preview_path == recording["path"]:
            self.stop_recording_preview()
        try:
            renamed = self.recording_library.rename(recording["path"], name)
            self.refresh_recordings(renamed["path"])
            self.recording_message = "RECORDING RENAMED"
        except (OSError, RecordingError) as exc:
            self.recording_message = str(exc).upper()[:44]

    def delete_recording(self):
        recording = self.selected_recording()
        if recording is None or self.state.get("output_recording", 0.0) >= 0.5:
            return
        if self.preview_path == recording["path"]:
            self.stop_recording_preview()
        try:
            self.recording_library.delete(recording["path"])
            self.refresh_recordings()
            self.recording_message = "RECORDING MOVED TO TRASH"
        except (OSError, RecordingError) as exc:
            self.recording_message = str(exc).upper()[:44]

    def finish_recording_name(self):
        name = self.recording_name_text.strip()
        self.recording_name_mode = False
        if name:
            self.rename_recording(name)
        else:
            self.recording_message = "NAME CANNOT BE EMPTY"

    def toggle(self, key):
        self.set_value(key, 0 if self.state.get(key, 0) >= 0.5 else 1)

    def toggle_ambient_capture(self):
        enabled = self.state.get("ambient_capture", 0.82) >= 0.01
        self.set_performance_value("ambient_capture", 0.0 if enabled else 1.0)

    def toggle_wet_only(self):
        wet_only = (self.state.get("source_monitor", 1) < 0.5
                    and self.state.get("loop_monitor", 1) < 0.5)
        value = 1.0 if wet_only else 0.0
        self.set_value("source_monitor", value)
        self.set_value("loop_monitor", value)

    def toggle_loop_source_only(self):
        """Solo the dry source while preserving the user's monitor mix."""
        if self.loop_source_only_restore is None:
            self.loop_source_only_restore = {
                "source_monitor": self.state.get("source_monitor", 1.0),
                "loop_monitor": self.state.get("loop_monitor", 1.0),
                "bypass": self.state.get("bypass", 0.0),
            }
            self.set_value("source_monitor", 1.0)
            self.set_value("loop_monitor", 0.0)
            self.set_value("bypass", 1.0)
            return
        restore = self.loop_source_only_restore
        self.loop_source_only_restore = None
        for key, value in restore.items():
            self.set_value(key, value)

    def performance_xy_spec(self):
        mode = int(self.state["mode"]) % len(XY_SPECS)
        variant = round(self.state.get("variant", 0))
        if mode == 0 or (mode == 5 and variant == 0) or (mode == 4 and variant == 2):
            return AMBIENT_XY_SPEC
        return XY_SPECS[mode]

    def set_performance_value(self, key, value):
        """Send semantic ambient controls and mirror them to legacy processors."""
        value = float(value)
        amount = max(0.0, min(1.0, value))
        if key == "ambient_time":
            self.set_value("grain", 40.0 + amount * 960.0)
            self.set_value("delay", 20.0 + amount * 1780.0)
        elif key == "ambient_evolution":
            self.set_value("density", amount)
            self.set_value("texture", 0.12 + amount * 0.83)
        elif key == "ambient_regenerate":
            self.set_value("feedback", min(0.97, amount))
        legacy_getter = getattr(self, "active_legacy_sound", None)
        legacy = legacy_getter() if legacy_getter is not None else None
        if legacy is not None and legacy.family == "reverse":
            if key == "grain":
                self.set_value("reverse_window", max(120.0, min(2400.0, value)))
            elif key == "delay":
                self.set_value("reverse_read_offset", max(5.0, min(3000.0, value)))
        # Send the semantic value last: the legacy compatibility adapter also
        # watches grain/density/feedback, and must not cap the ambient control.
        self.set_value(key, value)

    def cycle_event_direction(self):
        direction = (round(self.state.get("event_direction", 0)) + 1) % len(EVENT_DIRECTIONS)
        self.set_value("event_direction", direction)

    def motion_snapshot(self):
        snapshot = dict(self.state)
        snapshot.update(self.motion_base)
        return snapshot

    def session_snapshot(self):
        """Persist user-set bases rather than instantaneous modulation output."""
        snapshot = dict(self.state)
        # SOURCE ONLY is a temporary recording monitor solo. Recovery and
        # project saves retain the user's underlying mix, not the solo state.
        if self.loop_source_only_restore is not None:
            snapshot.update(self.loop_source_only_restore)
        snapshot.update(self.motion_base)
        return snapshot

    def effect_snapshot(self):
        """Return validated namespaced effect/behaviour state for persistence."""
        identity = self.active_effect()
        if identity is not None:
            self.effect_parameters.capture(identity, self.active_variation(identity),
                                           self.session_snapshot())
        return self.effect_parameters.to_dict()

    def save_motion_preset(self):
        try:
            self.motion_store.save_slot(
                int(self.state["preset_slot"]), self.motion, self.session_snapshot(),
                effects=self.effect_snapshot(),
            )
        except OSError:
            self.flash("motion_error")

    def recall_factory_v2(self, slot):
        """Audition one immutable Factory V2 sound without touching user slots."""
        slot = max(0, min(len(FACTORY_PRESETS) - 1, int(slot)))
        self.remember_current_sound()
        self.factory_slot = slot
        self.action_value("factory_v2_recall", slot)
        self.pending_factory_recall = (slot, time.monotonic() + 0.12)
        self.flash("factory_v2_recall")
        return True

    def apply_factory_v2(self, slot):
        """Apply deep topology after the compatible 30-value row has loaded."""
        preset = factory_preset(slot)
        identity = factory_identity(slot)
        self.set_value("mode", preset.mode)
        self.set_value("variant", preset.variant)
        self.set_value("effect_variation", preset.variation if identity else 0)
        self.sub[preset.mode] = preset.variant
        if identity is not None:
            bank, effect = identity
            self.bank = bank
            self.bank_effect[bank] = effect
            self.effect_variation[bank][effect] = preset.variation
            for key, value in factory_bridge_values(slot).items():
                self.set_value(key, value)
            self.effect_parameters.capture(
                identity, preset.variation, self.state
            )
            pattern = factory_pattern(slot)
            if pattern is not None:
                self.effect_parameters.set_pattern(identity, preset.variation, pattern)
                self._send_deep_pattern()
        else:
            for key, value in preset.parameters.items():
                if key in self.state:
                    self.set_value(key, value)
        self.motion = MotionEngine()
        self.motion_sent = {}
        self.motion_discrete = None
        self.motion_was_active = False
        self.motion_base = {key: self.state[key] for key in PARAM_KEYS}
        self.ensure_deep_edit_session(force=True)

    def recall_reference(self, slot):
        slot = int(slot)
        if not 0 <= slot < REFERENCE_PRESET_COUNT:
            return False
        self.reference_review_index = slot
        self.reference_audition_started = time.monotonic()
        self.set_value("preset_slot", slot)
        self.set_value("ambient_seed", REFERENCE_SEEDS[slot])
        self.action_value("reference_recall", slot)
        self.flash("reference_recall")
        return True

    def enter_reference_mode(self):
        self.reference_return_slot = int(self.state["preset_slot"])
        self.reference_mode = True
        self.reference_review_index = 0
        self.reference_criterion_index = 0
        self.router.push("reference")
        self.recall_reference(0)

    def return_from_reference(self):
        slot = int(self.reference_return_slot) % len(PRESET_NAMES)
        self.set_value("preset_slot", slot)
        self.recall_layer_preset(slot)
        self.action("preset_recall")
        self.flash("preset_recall")
        self.pending_motion_recall = (slot, time.monotonic() + 0.12)
        self.reference_mode = False
        self.reference_audition_started = None

    def reference_elapsed(self):
        if self.reference_audition_started is None:
            return 0
        return max(0, int(time.monotonic() - self.reference_audition_started))

    def reference_arc(self):
        return listening_arc_stage(self.current_reference_review(), self.reference_elapsed())

    def current_reference_review(self):
        return REFERENCE_REVIEWS[self.reference_review_index % len(REFERENCE_REVIEWS)]

    def set_reference_review_result(self, result):
        review = self.current_reference_review()
        prompts = review["prompts"]
        self.reference_criterion_index %= len(prompts)
        criterion = prompts[self.reference_criterion_index][0]
        try:
            self.listening_store.set_result(
                review["slug"], criterion, result, self.listening_session_id
            )
            self.reference_review_message = "LISTENING RESULT SAVED"
        except OSError:
            self.reference_review_message = "COULD NOT SAVE LISTENING RESULT"
            return False
        if self.reference_criterion_index < len(prompts) - 1:
            self.reference_criterion_index += 1
        return True

    def save_layer_preset(self):
        try:
            state = layer_snapshot(self.state)
            self.layer_store.save_slot(int(self.state["preset_slot"]), state)
            self.set_value("layer2_preset_valid", state["layer2_preset_valid"])
        except OSError:
            self.flash("layer_error")

    def recall_layer_preset(self, slot):
        state = self.layer_store.load_slot(slot)
        for key, value in state.items():
            self.set_value(key, value)

    def start_layer_print(self, source):
        """Print one loop cycle into Layer B from FX return or final output."""
        if self.state.get("layer2_record", 0.0) >= 0.5:
            return
        duration_ms = max(100.0, self.state.get("loop_ms", 1000.0))
        if source == 2:
            duration_ms = max(duration_ms, self.state.get("layer2_ms", 1000.0))
            self.set_value("layer_crossfade", 0.5)
        else:
            self.set_value("layer_crossfade", 0.0)
            self.set_value("loop_route", 0.0)
        self.set_value("layer2_source", source)
        self.set_value("layer2_quantize", 0.0)
        self.set_value("layer2_bars", 0.0)
        self.action("layer2_record_request")
        self.state["layer2_record"] = 1.0
        self.pending_layer_print = (time.monotonic() + duration_ms / 1000.0, source)
        self.loop_view = 1
        self.flash("layer_print")

    def refresh_projects(self, preferred=None):
        self.projects = self.project_manager.list_projects()
        if preferred:
            for index, project in enumerate(self.projects):
                if project["id"] == preferred:
                    self.project_index = index
                    break
        self.project_index = max(0, min(self.project_index, max(0, len(self.projects) - 1)))
        self.project_page_index = self.project_index // 4

    def selected_project(self):
        if not self.projects:
            return None
        return self.projects[max(0, min(self.project_index, len(self.projects) - 1))]

    def queue_project_audio(self, operation, path):
        self.action("transition")
        self.pending_project_audio = (time.monotonic() + 0.07, operation, pathlib.Path(path))

    def create_project(self, name):
        try:
            project = self.project_manager.create(
                name, self.session_snapshot(), motion=self.motion.to_dict(),
                effects=self.effect_snapshot(),
            )
            self.current_project_id = project["id"]
            self.refresh_projects(project["id"])
            self.queue_project_audio("project_save", self.project_manager._path(project["id"]))
            self.project_message = "PROJECT CREATED"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]
            self.flash("project_error")

    def save_project(self):
        project = self.selected_project()
        if project is None:
            self.create_project(time.strftime("Project %Y-%m-%d %H%M"))
            return
        try:
            self.project_manager.save(
                project["id"], self.session_snapshot(), motion=self.motion.to_dict(),
                effects=self.effect_snapshot(),
            )
            self.current_project_id = project["id"]
            self.queue_project_audio("project_save", self.project_manager._path(project["id"]))
            self.refresh_projects(project["id"])
            self.project_message = "PROJECT SAVED"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]
            self.flash("project_error")

    def load_project(self):
        project = self.selected_project()
        if project is None:
            return
        try:
            loaded = self.project_manager.load(project["id"])
            self.action("transition")
            for key, value in loaded["controls"].items():
                if key not in ("loop_valid", "layer2_valid"):
                    self.set_value(key, value)
                else:
                    self.state[key] = value
            self.effect_parameters.load_dict(loaded.get("effects"))
            identity = self.active_effect()
            if identity is not None:
                variation = self.active_variation(identity)
                if not self.effect_parameters.has(identity, variation):
                    self.effect_parameters.capture(
                        identity, variation,
                        migrate_legacy_bridge_values(identity, self.state),
                    )
                restored_values = {
                    **default_bridge_values(identity),
                    **self.effect_parameters.bridge_values(identity, variation),
                }
                for key, value in restored_values.items():
                    self.set_value(key, value)
                if identity == (2, 2):
                    self.send_arp_pattern()
                elif identity == (0, 1):
                    self.send_seq_pattern()
                elif identity in ((2, 0), (2, 1), (3, 0)):
                    self.send_mask_pattern(identity)
            if self.state.get("loop_valid", 0.0) < 0.5:
                self.action("clear")
            if self.state.get("layer2_valid", 0.0) < 0.5:
                self.action("layer2_clear")
            replacement = MotionEngine()
            replacement.load_dict(loaded["motion"])
            self.motion = replacement
            self.motion_sent = {}
            self.motion_discrete = None
            self.motion_was_active = False
            self.motion_base = {key: self.state[key] for key in PARAM_KEYS}
            self.current_project_id = project["id"]
            self.reload_project_midi(loaded["path"])
            self.pending_project_audio = (
                time.monotonic() + 0.07, "project_load", loaded["path"]
            )
            self.project_message = "PROJECT LOADED"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]
            self.flash("project_error")

    def rename_project(self, name):
        project = self.selected_project()
        if project is None:
            return
        try:
            renamed = self.project_manager.rename(project["id"], name)
            self.refresh_projects(renamed["id"])
            self.project_message = "PROJECT RENAMED"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]

    def duplicate_project(self):
        project = self.selected_project()
        if project is None:
            return
        try:
            duplicate = self.project_manager.duplicate(project["id"])
            self.refresh_projects(duplicate["id"])
            self.project_message = "PROJECT DUPLICATED"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]

    def export_project(self):
        project = self.selected_project()
        if project is None:
            return
        try:
            directory = pathlib.Path.home() / "Music" / "Pocketcosm" / "Projects"
            filename = "-".join(project["name"].lower().split()) + ".pcosm"
            self.project_manager.export_project(project["id"], directory / filename)
            self.project_message = f"EXPORTED · {filename}"[:42]
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]

    def import_project(self):
        directory = pathlib.Path.home() / "Music" / "Pocketcosm" / "Projects"
        archives = sorted(directory.glob("*.pcosm"), key=lambda path: path.stat().st_mtime,
                          reverse=True) if directory.is_dir() else []
        if not archives:
            self.project_message = "NO .PCOSM FILES TO IMPORT"
            return
        try:
            imported = self.project_manager.import_project(archives[0])
            self.refresh_projects(imported["id"])
            self.project_message = "LATEST PROJECT IMPORTED"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]

    def delete_project(self):
        project = self.selected_project()
        if project is None:
            return
        try:
            self.project_manager.delete(project["id"])
            if self.current_project_id == project["id"]:
                self.current_project_id = None
            self.refresh_projects()
            self.project_message = "PROJECT MOVED TO TRASH"
        except (OSError, ProjectError) as exc:
            self.project_message = str(exc).upper()[:42]

    def finish_project_name(self):
        mode = self.project_name_mode
        name = self.project_name_text.strip()
        self.project_name_mode = None
        if not name:
            self.project_message = "NAME CANNOT BE EMPTY"
        elif mode == "new":
            self.create_project(name)
        elif mode == "rename":
            self.rename_project(name)

    def restore_recovery(self, payload):
        """Restore the newest checksummed journal before normal interaction."""
        for key, value in payload.get("controls", {}).items():
            if key in ("loop_valid", "layer2_valid"):
                self.state[key] = value
            else:
                self.set_value(key, value)
        self.effect_parameters.load_dict(payload.get("effects"))
        identity = self.active_effect()
        if identity is not None:
            variation = self.active_variation(identity)
            if not self.effect_parameters.has(identity, variation):
                self.effect_parameters.capture(
                    identity, variation,
                    migrate_legacy_bridge_values(identity, self.state),
                )
            restored_values = {
                **default_bridge_values(identity),
                **self.effect_parameters.bridge_values(identity, variation),
            }
            for key, value in restored_values.items():
                self.set_value(key, value)
            if identity == (2, 2):
                self.send_arp_pattern()
            elif identity == (0, 1):
                self.send_seq_pattern()
            elif identity in ((2, 0), (2, 1), (3, 0)):
                self.send_mask_pattern(identity)
        replacement = MotionEngine()
        replacement.load_dict(payload.get("motion", {}))
        self.motion = replacement
        self.motion_sent = {}
        self.motion_discrete = None
        self.motion_was_active = False
        self.motion_base = {key: self.state[key] for key in PARAM_KEYS}
        project_id = payload.get("project_id")
        if project_id and any(project["id"] == project_id for project in self.projects):
            self.current_project_id = project_id
            self.refresh_projects(project_id)
        a_valid = (self.state.get("loop_valid", 0.0) >= 0.5
                   and self.recovery_journal.audio_available("a"))
        b_valid = (self.state.get("layer2_valid", 0.0) >= 0.5
                   and self.recovery_journal.audio_available("b"))
        if not a_valid:
            self.state["loop_valid"] = 0.0
            self.action("clear")
        if not b_valid:
            self.state["layer2_valid"] = 0.0
            self.action("layer2_clear")
        if a_valid or b_valid:
            self.pending_project_audio = (
                time.monotonic() + 0.15, "project_load", self.recovery_journal.root
            )
        self.project_message = (
            "RECOVERED AFTER INTERRUPTED SESSION"
            if not payload.get("clean", False) else "RESUMED LAST SESSION"
        )
        self.pending_recovery = None

    def recall_motion_preset(self, slot):
        replacement = MotionEngine()
        self.motion_store.load_slot(slot, replacement)
        for key, value in self.motion_store.load_ambient_slot(slot).items():
            if key in ("ambient_time", "ambient_evolution", "ambient_regenerate"):
                self.set_performance_value(key, value)
            else:
                self.set_value(key, value)
        effect_document = self.motion_store.load_effect_slot(slot)
        if effect_document.get("effects"):
            self.effect_parameters.load_dict(effect_document, merge=True)
        identity = self.active_effect()
        if identity is not None:
            variation = self.active_variation(identity)
            if not self.effect_parameters.has(identity, variation):
                self.effect_parameters.capture(
                    identity, variation,
                    migrate_legacy_bridge_values(identity, self.state),
                )
            restored_values = {
                **default_bridge_values(identity),
                **self.effect_parameters.bridge_values(identity, variation),
            }
            for key, value in restored_values.items():
                self.set_value(key, value)
            if identity == (2, 2):
                self.send_arp_pattern()
            elif identity == (0, 1):
                self.send_seq_pattern()
            elif identity in ((2, 0), (2, 1), (3, 0)):
                self.send_mask_pattern(identity)
        else:
            legacy = self.active_legacy_sound()
            restored = self.motion_store.load_legacy_slot(slot)
            if not restored and legacy is not None:
                restored = {
                    key: value for key, value in
                    migrate_legacy_preset(legacy, self.state).items()
                    if key in LEGACY_STATE_KEYS
                }
            for key, value in restored.items():
                self.set_value(key, value)
        self.motion = replacement
        self.motion_sent = {}
        self.motion_discrete = None
        self.motion_was_active = False
        self.motion_base = {key: self.state[key] for key in PARAM_KEYS}

    def capture_motion_scene(self, name):
        self.motion.capture_scene(
            name, self.motion_snapshot(), effects=self.effect_snapshot()
        )
        self.mark_motion_dirty()
        self.flash(f"scene_{name.lower()}")

    def apply_xy_amounts(self, xa, ya):
        xs, ys = self.performance_xy_spec()
        for axis, amount in ((xs, xa), (ys, ya)):
            for key, low, high, curve in axis[1:]:
                value = self.denormalized(low, high, amount, curve)
                if key in ("bpm", "pitch", "tone"):
                    value = round(value)
                self.set_performance_value(key, value)

    def update_motion(self, now):
        self.motion.constrain_targets(self.available_motion_targets())
        if self.pending_factory_recall is not None:
            slot, deadline = self.pending_factory_recall
            if now >= deadline:
                self.pending_factory_recall = None
                self.apply_factory_v2(slot)
        if self.pending_motion_recall is not None:
            slot, deadline = self.pending_motion_recall
            if now >= deadline:
                self.pending_motion_recall = None
                self.recall_motion_preset(slot)
        if self.pending_layer_recall is not None:
            slot, deadline = self.pending_layer_recall
            if now >= deadline:
                self.pending_layer_recall = None
                self.recall_layer_preset(slot)

        active = self.motion.active
        if not active:
            if self.motion_was_active:
                for key, value in self.motion_base.items():
                    self.state[key] = value
                    self.send(f"set {key} {value:.6g}")
                self.motion.reset_smoothing()
                self.motion_sent = {}
            self.motion_was_active = False
            return

        discrete = self.motion.discrete_scene()
        scene_effects = self.motion.scene_effects()
        signature = (
            tuple(sorted(discrete.items())), repr(scene_effects)
        ) if discrete else None
        if signature != self.motion_discrete:
            if discrete:
                self.action("transition")
                for key in ("mode", "variant", "effect_variation", "subdivision", "reverb_style"):
                    if key in discrete:
                        self.set_value(key, discrete[key])
                if scene_effects.get("effects"):
                    self.effect_parameters.load_dict(scene_effects, merge=True)
                    identity = self.active_effect()
                    if identity is not None:
                        restored_values = {
                            **default_bridge_values(identity),
                            **self.effect_parameters.bridge_values(
                                identity, self.active_variation(identity)
                            ),
                        }
                        for key, value in restored_values.items():
                            self.set_value(key, value)
                        if identity == (2, 2):
                            self.send_arp_pattern()
                        elif identity == (0, 1):
                            self.send_seq_pattern()
                        elif identity in ((2, 0), (2, 1), (3, 0)):
                            self.send_mask_pattern(identity)
            self.motion_discrete = signature

        mode = int(self.state["mode"]) % len(XY_SPECS)
        xy_spec = self.performance_xy_spec()
        effective = self.motion.tick(
            now,
            self.motion_base,
            self.motion_base.get("bpm", self.state["bpm"]),
            max(self.state.get("inmeter_l", -100), self.state.get("inmeter_r", -100)),
            xy_spec,
            self.available_motion_parameter_specs(),
        )
        for key, value in effective.items():
            if key == "arp_length":
                value = round(value)
            previous = self.motion_sent.get(key)
            tolerance = 0.02 if key in ("grain", "delay", "bpm", "tone") else 0.0005
            self.state[key] = value
            if previous is None or abs(value - previous) >= tolerance:
                self.send(f"set {key} {value:.6g}")
                self.motion_sent[key] = value
        self.motion_was_active = True

    def flash(self, key):
        self.flash_until[key] = time.monotonic() + 0.35

    def is_flash(self, key):
        return time.monotonic() < self.flash_until.get(key, 0.0)

    def sync(self):
        self.send("sync")
        self.last_sync = time.monotonic()

    def receive(self):
        while True:
            try:
                packet = self.rx.recv(4096).decode("utf-8", "ignore")
            except (BlockingIOError, OSError):
                break
            self.last_rx = time.monotonic()
            for raw in packet.replace("\n", ";").split(";"):
                parts = raw.strip().split()
                if len(parts) < 2:
                    continue
                key = parts[0]
                if key in ("midi_cc", "midi_note", "midi_program"):
                    try:
                        if key == "midi_cc" and len(parts) >= 4:
                            self.handle_midi_event("cc", parts[2], parts[1], parts[3])
                        elif key == "midi_note" and len(parts) >= 4:
                            self.handle_midi_event("note", parts[1], parts[2], parts[3])
                        elif key == "midi_program":
                            self.midi_last_activity = time.monotonic()
                            channel = parts[2] if len(parts) >= 3 else "?"
                            self.midi_message = f"PROGRAM {parts[1]} · CH {channel}"
                    except (TypeError, ValueError):
                        pass
                    continue
                try:
                    value = float(parts[1])
                except ValueError:
                    continue
                if key == "expression":
                    self.motion.set_expression(value)
                    self.state[key] = value
                    continue
                if key in ("hit", "granule_hit"):
                    self.flash(key)
                else:
                    old_value = self.state.get(key)
                    is_motion_echo = False
                    is_effect_parameter = False
                    if key in PARAM_KEYS:
                        sent = self.motion_sent.get(key)
                        is_motion_echo = (
                            self.motion.active and sent is not None
                            and abs(value - sent) <= max(1e-5, abs(sent) * 1e-5)
                        )
                        if not is_motion_echo:
                            self.motion_base[key] = value
                            identity = self.active_effect()
                            if identity is not None:
                                variation = max(0, min(
                                    3, round(self.state.get("effect_variation", 0))
                                ))
                                is_effect_parameter = self.effect_parameters.set_bridge_value(
                                    identity, variation, key, value
                                )
                    self.state[key] = value
                    self.previous[key] = value
                    if ((key in PROJECT_STATE_KEYS or is_effect_parameter)
                            and not is_motion_echo
                            and (old_value is None or abs(float(old_value) - value) > 1e-7)):
                        self.autosave.mark_dirty(time.monotonic())
                    if (key in ("loop_record", "layer2_record", "overdub_active",
                                "layer2_overdub_active") and old_value is not None
                            and float(old_value) >= 0.5 and value < 0.5):
                        self.autosave.mark_audio_dirty(time.monotonic(), urgent=True)
                    if (key == "previewing" and old_value is not None
                            and float(old_value) >= 0.5 and value < 0.5):
                        self.finish_recording_preview()
                    if key in ("inmeter_l", "inmeter_r"):
                        self.peak_hold["in"] = max(self.peak_hold["in"], value)
                    elif key in ("outmeter_l", "outmeter_r"):
                        self.peak_hold["out"] = max(self.peak_hold["out"], value)
                    elif (key == "clip" and value >= 0.5
                          and self.calibration_started is not None):
                        self.calibration_clipped = True
                    if key in ("mode", "variant"):
                        mode = int(self.state["mode"]) % len(ENGINE_NAMES)
                        self.sub[mode] = max(0, min(2, round(self.state["variant"])))
                        identity = bank_effect_for_engine(mode, self.sub[mode])
                        if identity is not None:
                            self.bank, effect = identity
                            self.bank_effect[self.bank] = effect
                        else:
                            legacy = legacy_effect_for_engine(mode, self.sub[mode])
                            if legacy is not None:
                                self.bank = legacy[1]
                    elif key == "effect_variation":
                        identity = self.active_effect()
                        if identity is not None and identity[0] in VARIATION_NAMES_BY_BANK:
                            bank, effect = identity
                            self.effect_variation[bank][effect] = max(0, min(3, round(value)))
                    elif key == "subdivision":
                        self.subdiv = min(
                            range(len(SUBDIVISIONS)),
                            key=lambda i: abs(SUBDIVISIONS[i][1] - value),
                        )
                    elif key == "reverb_style":
                        self.revstyle = max(0, min(len(REVERB_STYLES) - 1, round(value)))
                    elif key == "master_volume" and value > 0.001:
                        self.unmuted_master = value
                    elif key == "preset_slot":
                        self.pending_motion_recall = (int(value), time.monotonic() + 0.12)
                        self.recall_layer_preset(int(value))

    def apply_variant(self, mode, variant):
        self.action("transition")
        self.set_value("mode", mode)
        self.set_value("variant", variant)
        if mode == 0:
            self.set_value("clouds_mode", 0)
        for key, value in VARIANTS[mode][variant].items():
            self.set_value(key, value)
        self.sub[mode] = variant

    def active_effect(self):
        mode = int(self.state["mode"]) % len(ENGINE_NAMES)
        return bank_effect_for_engine(mode, self.state["variant"])

    def active_legacy_sound(self):
        """Return the selected compatibility engine, if this is not canonical."""
        return legacy_sound_for_engine(self.state["mode"], self.state["variant"])

    def active_variation(self, identity=None):
        identity = self.active_effect() if identity is None else identity
        if identity is None or identity[0] not in VARIATION_NAMES_BY_BANK:
            return 0
        bank, effect = identity
        return self.effect_variation[bank][effect]

    def remember_current_sound(self):
        identity = self.active_effect()
        if identity is None:
            legacy = self.active_legacy_sound()
            if legacy is not None:
                if not hasattr(self, "legacy_mem"):
                    self.legacy_mem = {}
                self.legacy_mem[legacy.key] = {
                    key: self.state[key] for key in PARAM_KEYS if key in self.state
                }
            return
        values = {key: self.state[key] for key in PARAM_KEYS}
        if not hasattr(self, "effect_parameters"):
            self.effect_parameters = EffectParameterState()
        self.effect_parameters.capture(identity, self.active_variation(identity), values)
        self.effect_mem[identity] = values
        if identity[0] in VARIATION_NAMES_BY_BANK:
            self.variation_mem[(*identity, self.active_variation(identity))] = values

    def select_effect(self, bank, effect):
        """Select one of the 11 canonical effects without invalidating presets."""
        target = (bank, effect)
        if self.active_effect() == target:
            self.bank = bank
            self.bank_effect[bank] = effect
            return
        self.remember_current_sound()
        mode, variant = bank_effect_target(bank, effect)
        self.action("transition")
        self.set_value("mode", mode)
        self.set_value("variant", variant)
        if mode == 0:
            self.set_value("clouds_mode", 0)
        if bank in VARIATION_NAMES_BY_BANK:
            variation = self.effect_variation[bank][effect]
            self.set_value("effect_variation", variation)
            stored_values = self.effect_parameters.bridge_values(target, variation)
            if stored_values:
                values = {**default_bridge_values(target), **stored_values}
            else:
                macro = self.variation_mem.get(
                    (bank, effect, variation),
                    VARIATION_MACROS_BY_BANK[bank][effect][variation],
                )
                values = {**default_bridge_values(target), **macro}
        else:
            self.set_value("effect_variation", 0)
            values = self.effect_mem.get(target, VARIANTS[mode][variant])
        for key, value in values.items():
            self.set_value(key, value)
        if target == (2, 2) and hasattr(self, "send_arp_pattern"):
            self.send_arp_pattern()
        elif target == (0, 1) and hasattr(self, "send_seq_pattern"):
            self.send_seq_pattern()
        elif target in ((2, 0), (2, 1), (3, 0)):
            self.send_mask_pattern(target)
        self.sub[mode] = variant
        self.bank = bank
        self.bank_effect[bank] = effect

    def select_legacy_sound(self, index):
        """Select one retained old DSP state without touching the preset file."""
        index = max(0, min(len(LEGACY_SOUNDS) - 1, int(index)))
        sound = LEGACY_SOUNDS[index]
        if self.active_legacy_sound() == sound:
            return
        if not hasattr(self, "legacy_mem"):
            self.legacy_mem = {}
        self.remember_current_sound()
        self.action("transition")
        self.set_value("mode", sound.mode)
        self.set_value("variant", sound.variant)
        self.set_value("effect_variation", 0)
        values = self.legacy_mem.get(sound.key)
        if values is None:
            values = {**legacy_defaults(sound), **VARIANTS[sound.mode][sound.variant]}
        for key, value in values.items():
            self.set_value(key, value)
        self.sub[sound.mode] = sound.variant

    def select_bank(self, bank):
        """Change bank and recall its most recently selected canonical effect."""
        self.select_effect(bank, self.bank_effect[bank])

    def select_variation(self, variation):
        """Restore a four-way DSP behavior or an honestly labelled macro."""
        identity = self.active_effect()
        if identity is None or identity[0] not in VARIATION_NAMES_BY_BANK:
            return
        variation = max(0, min(3, int(variation)))
        old = self.active_variation(identity)
        if variation == old:
            return
        self.remember_current_sound()
        bank, effect = identity
        self.effect_variation[bank][effect] = variation
        self.action("transition")
        self.set_value("effect_variation", variation)
        if not hasattr(self, "effect_parameters"):
            self.effect_parameters = EffectParameterState()
        stored_values = self.effect_parameters.bridge_values(identity, variation)
        if stored_values:
            values = {**default_bridge_values(identity), **stored_values}
        else:
            macro = self.variation_mem.get(
                (bank, effect, variation),
                VARIATION_MACROS_BY_BANK[bank][effect][variation],
            )
            values = {**default_bridge_values(identity), **macro}
        for key, value in values.items():
            self.set_value(key, value)
        if identity == (2, 2) and hasattr(self, "send_arp_pattern"):
            self.send_arp_pattern()
        elif identity == (0, 1) and hasattr(self, "send_seq_pattern"):
            self.send_seq_pattern()
        elif identity in ((2, 0), (2, 1), (3, 0)):
            self.send_mask_pattern(identity)

    def switch_engine(self, new):
        """Switch effect engine, remembering each engine's own sound."""
        cur = int(self.state["mode"]) % 6
        if new == cur:
            return
        self.action("transition")
        self.engine_mem[cur] = {k: self.state[k] for k in PARAM_KEYS}
        self.set_value("mode", new)
        self.set_value("variant", self.sub[new])
        saved = self.engine_mem.get(new)
        if saved:
            for k, v in saved.items():
                self.set_value(k, v)

    # ----- value helpers ------------------------------------------------------
    @staticmethod
    def normalized(low, high, value, curve):
        value = max(min(low, high), min(max(low, high), value))
        if curve == "log":
            return math.log(value / low) / math.log(high / low)
        return (value - low) / (high - low)

    @staticmethod
    def denormalized(low, high, amount, curve):
        amount = max(0.0, min(1.0, amount))
        if curve == "log":
            return low * ((high / low) ** amount)
        return low + amount * (high - low)

    def fmt(self, value, low, high, unit, curve):
        if unit == "%":
            return f"{round(self.normalized(low, high, value, curve) * 100)}%"
        if unit in ("ms", "bpm", "midi"):
            return f"{round(value)} {unit}"
        if unit == "st":
            return f"{value:+.0f} st"
        if unit == "x":
            return f"{value:.2f}x"
        if unit == "voices":
            return f"{round(value)} voices"
        if unit == "policy":
            return CAPTURE_POLICIES[max(0, min(3, round(value)))]
        if unit == "pitchset":
            return AMBIENT_PITCH_SETS[max(0, min(4, round(value)))]
        if unit == "pitchrange":
            return AMBIENT_PITCH_RANGES[max(0, min(2, round(value)))]
        if unit == "bipolar":
            if abs(value) < 0.04:
                return "STILL"
            return f"{'FORWARD' if value > 0 else 'REVERSE'} {abs(value) * 100:.0f}%"
        if unit == "depth":
            return f"{value:.1f} st"
        if unit == "Hz":
            return f"{value:.2f} Hz"
        return f"{value:.2f}"

    # ============ DRAWING PRIMITIVES =========================================
    def collar(self, rect, radius):
        pygame.draw.rect(self.screen, (43, 41, 36), rect.inflate(9, 9), border_radius=radius + 4)
        pygame.draw.rect(self.screen, (135, 127, 106), rect.inflate(6, 6), border_radius=radius + 3)
        pygame.draw.rect(self.screen, (29, 27, 22), rect.inflate(3, 3), border_radius=radius + 1)

    def glow(self, rect, color, radius, intensity=1.0):
        for spread, alpha in ((20, 38), (10, 70)):
            g = pygame.Surface((rect.width + spread * 2, rect.height + spread * 2), pygame.SRCALPHA)
            pygame.draw.rect(g, (*color, int(alpha * intensity)), g.get_rect(), border_radius=radius + spread)
            self.screen.blit(g, (rect.x - spread, rect.y - spread))

    def lamp(self, rect, color, state, label, size, radius=6, sublabel=None, pulse=False):
        """state: 'on' | 'off' | 'dead'."""
        w, h = rect.size
        if state == "on":
            pf = (0.7 + 0.3 * (0.5 + 0.5 * math.sin(time.monotonic() * 5.7))) if pulse else 1.0
            self.glow(rect, color, radius, pf)
        self.collar(rect, radius)
        if state == "on":
            stops = [(0.0, shade(color, 0.60)), (0.5, color), (1.0, shade(color, -0.32))]
            legend = (255, 250, 240)
            lshadow = None
        elif state == "dead":
            stops = [(0.0, (59, 57, 51)), (0.68, (33, 31, 27)), (1.0, (21, 19, 15))]
            legend = (111, 106, 94)
            lshadow = (0, 0, 0)
        else:
            stops = [(0.0, shade(color, -0.44)), (0.66, shade(color, -0.62)), (1.0, shade(color, -0.78))]
            legend = shade(color, 0.42)
            lshadow = (0, 0, 0)
        self.screen.blit(self.rounded_grad(w, h, stops, radius), rect.topleft)
        pygame.draw.rect(self.screen, (22, 20, 15), rect, 2, border_radius=radius)
        cx, cy = rect.center
        if sublabel:
            self.text(label, (cx, cy - 6), "bold", size, legend, "center", lshadow)
            self.text(sublabel, (cx, cy + 9), "mono", 9, legend, "center")
        else:
            self.text(label, (cx, cy), "bold", size, legend, "center", lshadow)

    def fader(self, rect, color, value, low, high, label, unit, curve):
        w, h = rect.size
        # track
        self.screen.blit(self.rounded_grad(w, h, [(0.0, TRACK_TOP), (1.0, TRACK_BOT)], 6), rect.topleft)
        pygame.draw.rect(self.screen, (43, 41, 36), rect.inflate(3, 3), 2, border_radius=8)
        pygame.draw.rect(self.screen, (191, 173, 131), rect, 1, border_radius=6)
        amount = self.normalized(low, high, value, curve)
        fillw = max(3, round(w * amount))
        fill_full = self.rounded_grad(w, h, [(0.0, shade(color, 0.30)), (0.58, color), (1.0, shade(color, -0.16))], 5)
        self.screen.blit(fill_full, rect.topleft, area=pygame.Rect(0, 0, fillw, h))
        # handle
        hx = rect.x + fillw
        hr = pygame.Rect(0, 0, 13, h - 6); hr.center = (hx, rect.centery)
        self.screen.blit(self.hgrad(13, hr.height, [(0.0, (154, 147, 132)), (0.45, (207, 201, 187)), (1.0, (125, 118, 106))]), hr.topleft)
        pygame.draw.rect(self.screen, (29, 27, 22), hr, 1, border_radius=2)
        # label chip + value LED
        chip = self.f("bold", 12 if h < 44 else 13).render(label, True, INK)
        cr = chip.get_rect(midleft=(rect.x + 9, rect.centery))
        bg = cr.inflate(12, 6)
        s = pygame.Surface(bg.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (250, 243, 225, 225), s.get_rect(), border_radius=4)
        self.screen.blit(s, bg.topleft)
        self.screen.blit(chip, cr)
        self.led(self.fmt(value, low, high, unit, curve), (rect.right - 8, rect.centery), 13, "midright")

    def led(self, value, pos, size, anchor="midright"):
        surf = self.f("mono", size).render(value, True, LED_AMBER)
        r = surf.get_rect(); setattr(r, anchor, pos)
        bg = r.inflate(14, 6)
        pygame.draw.rect(self.screen, LED_BG, bg, border_radius=3)
        glow = self.f("mono", size).render(value, True, (120, 88, 33))
        gr = glow.get_rect(center=r.center)
        self.screen.blit(glow, gr.move(0, 1))
        self.screen.blit(surf, r)
        return bg

    def scope(self, rect, color, fx, fy, xlabel, ylabel):
        self.collar(rect, 8)
        scr = pygame.Surface(rect.size)
        scr.blit(self.vgrad(rect.width, rect.height, [(0.0, (45, 55, 39)), (0.8, (22, 27, 18)), (1.0, (16, 20, 13))]), (0, 0))
        for i in range(1, 4):
            x = rect.width * i // 4
            y = rect.height * i // 4
            pygame.draw.line(scr, (126, 196, 108), (x, 0), (x, rect.height), 1)
            pygame.draw.line(scr, (126, 196, 108), (0, y), (rect.width, y), 1)
        self.screen.blit(scr, rect.topleft)
        pygame.draw.rect(self.screen, (22, 20, 15), rect, 2, border_radius=8)
        self.text(ylabel, (rect.x + 11, rect.y + 9), "bold", 11, PHOSPHOR)
        self.text(xlabel, (rect.x + 11, rect.bottom - 9), "bold", 11, PHOSPHOR, "bottomleft")
        px = rect.x + int(fx * rect.width)
        py = rect.y + int((1 - fy) * rect.height)
        gl = pygame.Surface((48, 48), pygame.SRCALPHA)
        pygame.draw.circle(gl, (*color, 90), (24, 24), 18)
        pygame.draw.circle(gl, (*color, 60), (24, 24), 24)
        self.screen.blit(gl, (px - 24, py - 24))
        for i in range(8, 0, -1):
            t = i / 8
            col = _interp([(0.0, shade(color, 0.62)), (0.55, color), (1.0, shade(color, -0.30))], 1 - t)
            pygame.draw.circle(self.screen, col, (px - int(15 * 0.1), py - int(15 * 0.15)), int(15 * t))
        pygame.draw.circle(self.screen, (255, 255, 255), (px, py), 15, 2)

    # ============ UI V2 SHELL / COMPONENTS ==================================
    @staticmethod
    def control_rect(control):
        return pygame.Rect(*control.bounds)

    def sound_labels(self):
        identity = self.active_effect()
        mode = int(self.state["mode"]) % len(ENGINE_NAMES)
        if identity is None:
            legacy = legacy_effect_for_engine(mode, self.state["variant"])
            return ("LEGACY", legacy[0] if legacy else ENGINE_FULL[mode], "COMPATIBILITY")
        bank, effect = identity
        variation = self.active_variation(identity)
        variation_name = VARIATION_NAMES_BY_BANK[bank][effect][variation]
        return BANK_NAMES[bank], BANK_EFFECTS[bank][effect][0], variation_name

    def cycle_canonical_sound(self, direction):
        sounds = [
            (bank, effect)
            for bank, effects in enumerate(BANK_EFFECTS)
            for effect in range(len(effects))
        ]
        identity = self.active_effect()
        current = identity if identity in sounds else (self.bank, self.bank_effect[self.bank])
        index = sounds.index(current)
        bank, effect = sounds[(index + (1 if direction >= 0 else -1)) % len(sounds)]
        self.select_effect(bank, effect)

    def panel_control(self, control, *, active=False, color=TEAL,
                      label=None, sublabel=None, dead=False):
        """Draw one quiet v2 component using its exact TouchControl bounds."""
        rect = self.control_rect(control)
        role = control.role
        if role == "destructive":
            base, border = (99, 39, 31), RED
            foreground = (255, 225, 216)
        elif role == "action":
            base = shade(color, -0.48 if active else -0.67)
            border = color if active else shade(color, -0.30)
            foreground = (255, 250, 239) if active else shade(color, 0.42)
        elif role == "navigation":
            base = (53, 52, 47) if active else (224, 211, 177)
            border = color if active else (151, 133, 94)
            foreground = (255, 249, 231) if active else INK
        else:  # selection and informational cards
            base = shade(color, -0.57) if active else (232, 221, 190)
            border = color if active else (171, 151, 108)
            foreground = (255, 250, 239) if active else INK
        if dead:
            base, border, foreground = (204, 195, 171), (170, 157, 124), MUTED
        pygame.draw.rect(self.screen, (46, 42, 34), rect.move(0, 2), border_radius=8)
        pygame.draw.rect(self.screen, base, rect, border_radius=8)
        pygame.draw.rect(self.screen, border, rect, 2, border_radius=8)
        if active and role in ("navigation", "selection"):
            pygame.draw.rect(self.screen, color, (rect.x, rect.y, 7, rect.height),
                             border_radius=7)
        text_label = control.label if label is None else label
        text_sub = control.sublabel if sublabel is None else sublabel
        if text_sub:
            self.text(text_label, (rect.x + 18, rect.centery - 8), "bold", 15,
                      foreground, "midleft")
            self.text(text_sub, (rect.x + 18, rect.centery + 12), "body", 11,
                      foreground, "midleft")
        else:
            self.text(text_label, rect.center, "bold", 15, foreground, "center")

    def header_v2(self, title=None):
        self.screen.blit(self.vgrad(WIDTH, 56, [(0.0, HEADER_TOP), (1.0, HEADER_BOT)]), (0, 0))
        pygame.draw.line(self.screen, BAR_BORDER, (0, 55), (WIDTH, 55), 2)
        route = self.router.current
        if title is not None:
            size = 18
            while size > 12 and self.f("display", size).size(title)[0] > 430:
                size -= 1
            self.text(title, (320, 28), "display", size, INK, "center")
            return
        menu = shell_controls()[0]
        self.panel_control(menu, color=TEAL, label="MENU")
        bank, effect, variation = self.sound_labels()
        self.text(f"{bank} / {effect}", (68, 18), "display", 14,
                  BANK_COLORS[self.bank], "midleft")
        project_name = "SESSION"
        if self.current_project_id is not None:
            project_name = next(
                (project["name"] for project in self.projects
                 if project["id"] == self.current_project_id),
                "SESSION",
            )
        self.text(f"{variation}  ·  {project_name}"[:40], (68, 39), "body", 11,
                  SECONDARY, "midleft")
        self.led(f"{round(self.state['bpm'])} BPM", (405, 18), 11, "midright")
        self.meter(pygame.Rect(432, 12, 72, 9), self.state["inmeter"],
                   (124, 192, 120), (79, 135, 72))
        self.meter(pygame.Rect(432, 32, 72, 9), self.state["outmeter"],
                   (82, 192, 180), (39, 137, 127))
        self.text("IN", (426, 16), "bold", 9, SECONDARY, "midright")
        self.text("OUT", (426, 36), "bold", 9, SECONDARY, "midright")
        recording = self.state.get("output_recording", 0) >= 0.5
        clip = self.state.get("clip", 0) >= 0.5
        held = self.state.get("freeze", 0) >= 0.5
        capture_locked = self.state.get("ambient_capture", 0.82) < 0.01
        if recording:
            status, status_color = "REC " + self.output_record_time(), RED
        elif clip:
            status, status_color = "CLIP", RED
        elif held:
            status, status_color = "HOLD", TEAL
        elif capture_locked:
            status, status_color = "LOCKED", ORANGE
        else:
            status, status_color = "READY", GREEN
        pygame.draw.rect(self.screen, shade(status_color, -0.62), (520, 11, 104, 34),
                         border_radius=7)
        pygame.draw.rect(self.screen, status_color, (520, 11, 104, 34), 2,
                         border_radius=7)
        self.text(status, (572, 28), "bold", 12, shade(status_color, 0.48), "center")

    def footer_v2(self):
        y = HEIGHT - 56
        self.screen.blit(self.vgrad(WIDTH, 56, [(0.0, HEADER_BOT), (1.0, HEADER_TOP)]), (0, y))
        pygame.draw.line(self.screen, BAR_BORDER, (0, y), (WIDTH, y), 2)
        active = self.router.root
        for control in shell_controls()[1:]:
            selected = control.payload == active
            if selected:
                pygame.draw.rect(self.screen, TEAL,
                                 (control.left + 18, y + 3, control.width - 36, 4),
                                 border_radius=2)
            self.text(control.label, (control.left + control.width // 2, y + 30),
                      "display", 16, INK if selected else MUTED, "center")

    def play_page_v2(self):
        controls = {control.key: control for control in play_controls()}
        bank, effect, variation = self.sound_labels()
        sound = controls["sound"]
        color = BANK_COLORS[self.bank]
        self.panel_control(controls["sound_previous"], color=color, label="<")
        self.panel_control(sound, active=True, color=color,
                           label=f"{bank}  /  {effect}  /  {variation}",
                           sublabel="TAP TO EDIT, RECALL A PRESET, OR CHOOSE AN EFFECT")
        self.panel_control(controls["sound_next"], color=color, label=">")
        mode = int(self.state["mode"]) % len(ENGINE_NAMES)
        identity = self.active_effect()
        pad_color = BANK_COLORS[self.bank] if identity is not None else ENGINE_COLOR[mode]
        xs, ys = self.performance_xy_spec()
        xprimary, yprimary = xs[1], ys[1]
        fx = self.normalized(xprimary[1], xprimary[2], self.state[xprimary[0]], xprimary[3])
        fy = self.normalized(yprimary[1], yprimary[2], self.state[yprimary[0]], yprimary[3])
        self.scope(self.control_rect(controls["xy"]), pad_color, fx, fy, xs[0], ys[0])
        for index, spec in enumerate(PERFORM_SLIDERS):
            self.fader(self.control_rect(controls[f"macro_{index}"]), spec[4],
                       self.state[spec[0]], spec[2], spec[3], spec[1], spec[5], spec[6])
        capture = self.state.get("ambient_capture", 0.82) >= 0.01
        wet_only = (self.state.get("source_monitor", 1) < 0.5
                    and self.state.get("loop_monitor", 1) < 0.5)
        action_state = (
            (self.state["freeze"] >= 0.5, TEAL, "SUSTAINING" if self.state["freeze"] >= 0.5 else "MOMENTARY"),
            (capture, RED, "LISTENING" if capture else "MEMORY LOCKED"),
            (wet_only, BLUE, "AMBIENT BUS"),
            (self.is_flash("ambient_panic"), RED, "CLEAR REGEN"),
        )
        for index, (active, action_color, sublabel) in enumerate(action_state):
            control = controls[f"play_action_{index}"]
            self.panel_control(control, active=active, color=action_color,
                               sublabel=sublabel)

    def loop_page_v2(self):
        layer = 1 if self.loop_layer == "b" else 0
        controls = {control.key: control for control in loop_controls(layer)}
        colors = (TEAL, ORANGE)
        for index, key in enumerate(("loop_layer_a", "loop_layer_b")):
            self.panel_control(controls[key], active=layer == index, color=colors[index])
        keys = self.loop_keys(layer)
        rec = self.state[keys["record"]] >= 0.5
        armed = self.state[keys["armed"]] >= 0.5
        playing = self.state[keys["play"]] >= 0.5 and not rec
        qidx = min(range(len(LOOP_QUANTIZE)),
                   key=lambda i: abs(LOOP_QUANTIZE[i][1] - self.state[keys["quantize"]]))
        bidx = min(range(len(LOOP_BARS)),
                   key=lambda i: abs(LOOP_BARS[i][1] - self.state[keys["bars"]]))
        if bidx:
            record_length = f"AUTO {LOOP_BARS[bidx][0]}"
            record_hint = f"{record_length} · {LOOP_QUANTIZE[qidx][0]} BOUNDARY"
        else:
            record_length = "FREE LENGTH"
            record_hint = "FREE LENGTH · MAX 60 SECONDS"
        progress = self.control_rect(controls["loop_progress"])
        pygame.draw.rect(self.screen, (194, 181, 148), progress, border_radius=6)
        fraction = self.loop_phase(keys)
        if fraction > 0:
            fill = progress.copy()
            fill.width = max(4, round(progress.width * fraction))
            pygame.draw.rect(self.screen, RED if rec else GREEN, fill, border_radius=6)
        self.panel_control(
            controls["loop_record"], active=rec or armed, color=RED,
            label="STOP" if rec else ("ARMED" if armed else "RECORD"),
            sublabel=record_hint,
        )
        self.panel_control(controls["loop_play"], active=playing, color=GREEN)
        self.panel_control(
            controls["loop_overdub"], active=self.state[keys["overdub"]] >= 0.5,
            color=ORANGE,
        )
        quick = (
            (self.state[keys["undo"]] >= 0.5, BLUE, "UNDO"),
            (self.state[keys["reverse"]] >= 0.5, PURPLE, "REVERSE"),
            (self.state[keys["route"]] >= 0.5, TEAL,
             "POST FX" if self.state[keys["route"]] >= 0.5 else "PRE FX"),
            (self.state[keys["halfspeed"]] >= 0.5, BLUE, "1/2 SPEED"),
            (False, GOLD, "MORE"),
        )
        for index, (active, color, label) in enumerate(quick):
            self.panel_control(controls[f"loop_quick_{index}"], active=active,
                               color=color, label=label)
        seconds = self.state[keys["ms"]] / 1000.0
        route = "POST FX" if self.state[keys["route"]] >= 0.5 else "PRE FX"
        speed = "HALF SPEED" if self.state[keys["halfspeed"]] >= 0.5 else "NORMAL SPEED"
        self.panel_control(
            controls["loop_status"], color=colors[layer],
            label=f"LAYER {'B' if layer else 'A'}  ·  {seconds:04.1f} SEC",
            sublabel=f"{route}  ·  {speed}  ·  {record_length}",
        )
        self.panel_control(
            controls["loop_source_only"],
            active=self.loop_source_only_restore is not None,
            color=TEAL,
            label="SOURCE ONLY",
            sublabel="MONITOR SOLO",
        )

    def loop_tools_page_v2(self):
        layer = 1 if self.loop_layer == "b" else 0
        self.header_v2(f"LAYER {'B' if layer else 'A'} TOOLS")
        keys = self.loop_keys(layer)
        controls = {control.key: control for control in loop_tool_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        qidx = min(range(len(LOOP_QUANTIZE)),
                   key=lambda i: abs(LOOP_QUANTIZE[i][1] - self.state[keys["quantize"]]))
        bidx = min(range(len(LOOP_BARS)),
                   key=lambda i: abs(LOOP_BARS[i][1] - self.state[keys["bars"]]))
        self.panel_control(controls["loop_tool_quantize"], active=qidx > 0, color=TEAL,
                           label=LOOP_QUANTIZE[qidx][0], sublabel="START / STOP QUANTIZE")
        self.panel_control(controls["loop_tool_bars"], active=bidx > 0, color=PURPLE,
                           label=LOOP_BARS[bidx][0], sublabel="AUTOMATIC RECORD LENGTH")
        if layer == 1:
            source = round(self.state["layer2_source"]) % len(LAYER_SOURCES)
            self.panel_control(controls["loop_tool_source"], active=True, color=PURPLE,
                               label=LAYER_SOURCES[source], sublabel="LAYER B RECORD SOURCE")
        else:
            self.panel_control(controls["loop_tool_source"], color=PURPLE,
                               label="INPUT / FX ROUTE", sublabel="USE PRE / POST FX ON LOOP SCREEN")
        self.panel_control(controls["loop_tool_fade"], color=ORANGE,
                           active=self.is_flash("fade"))
        self.panel_control(controls["loop_tool_clear"], color=RED)
        if self.clear_progress > 0:
            rect = self.control_rect(controls["loop_tool_clear"])
            bar = pygame.Rect(rect.x + 12, rect.bottom - 10,
                              round((rect.width - 24) * self.clear_progress), 5)
            pygame.draw.rect(self.screen, RED, bar, border_radius=2)
        recording = self.state.get("output_recording", 0) >= 0.5
        self.panel_control(controls["loop_tool_output"], active=recording, color=RED,
                           label="STOP OUTPUT" if recording else "RECORD OUTPUT",
                           sublabel=self.output_record_time() if recording else "FINAL 24-BIT STEREO WAV")

    def mix_page_v2(self):
        controls = {control.key: control for control in mix_controls()}
        wet_only = self.state["source_monitor"] < 0.5 and self.state["loop_monitor"] < 0.5
        summaries = {
            "mix_source": (
                self.state["source_monitor"] >= 0.5, TEAL,
                f"{'MONITORING' if self.state['source_monitor'] >= 0.5 else 'MUTED'}  ·  INPUT {self.state['input_gain']:.2f}x",
            ),
            "mix_fx": (self.state["mix"] > 0.001, PURPLE,
                       f"MIX {round(self.state['mix'] * 100)}%  ·  {'WET ONLY' if wet_only else 'DRY + WET'}"),
            "mix_layer_a": (self.state["loop_mute"] < 0.5, TEAL,
                            f"{self.state['loop_gain']:.2f}x  ·  PAN {self.state['loop_pan']:+.2f}  ·  {'MUTED' if self.state['loop_mute'] >= 0.5 else 'OPEN'}"),
            "mix_layer_b": (self.state["layer2_mute"] < 0.5, ORANGE,
                            f"{self.state['layer2_gain']:.2f}x  ·  PAN {self.state['layer2_pan']:+.2f}  ·  {'MUTED' if self.state['layer2_mute'] >= 0.5 else 'OPEN'}"),
            "mix_master": (self.state["master_volume"] > 0.001, GREEN,
                           f"TRIM {self.state['output_gain']:.2f}x  ·  VOLUME {self.state['master_volume']:.2f}x  ·  {'BYPASS' if self.state['bypass'] >= 0.5 else 'PROCESSED'}"),
        }
        for key, (active, color, sublabel) in summaries.items():
            self.panel_control(controls[key], active=active, color=color, sublabel=sublabel)
        quick = (
            (self.state["source_monitor"] < 0.5, RED, "MUTED" if self.state["source_monitor"] < 0.5 else "INPUT"),
            (wet_only, BLUE, "WET"),
            (self.state["loop_mute"] >= 0.5, RED, "MUTE A"),
            (self.state["layer2_mute"] >= 0.5, RED, "MUTE B"),
            (self.state["master_volume"] <= 0.001, RED, "MUTE"),
        )
        for index, (active, color, label) in enumerate(quick):
            self.panel_control(controls[f"mix_quick_{index}"], active=active,
                               color=color, label=label)

    def mix_detail_page_v2(self):
        route = self.router.current
        titles = {
            "source_detail": "DRY INPUT",
            "fx_detail": "FX RETURN",
            "layer_a_detail": "LAYER A MIX",
            "layer_b_detail": "LAYER B MIX",
            "master_detail": "MASTER OUTPUT",
        }
        self.header_v2(titles[route])
        controls = {control.key: control for control in mix_detail_controls(route)}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)

        fader_specs = {
            "source_input_gain": LEVEL_SLIDERS[0],
            "fx_mix": PERFORM_SLIDERS[3],
            "fx_space": PERFORM_SLIDERS[1],
            "layer_a_gain": ("loop_gain", "LAYER A GAIN", 0, 2, TEAL, "x", "lin"),
            "layer_a_pan": ("loop_pan", "LAYER A PAN", -1, 1, TEAL, "", "lin"),
            "layer_b_gain": ("layer2_gain", "LAYER B GAIN", 0, 2, ORANGE, "x", "lin"),
            "layer_b_pan": ("layer2_pan", "LAYER B PAN", -1, 1, ORANGE, "", "lin"),
            "master_trim": LEVEL_SLIDERS[1],
            "master_volume": LEVEL_SLIDERS[2],
        }
        for key, spec in fader_specs.items():
            if key in controls:
                self.fader(self.control_rect(controls[key]), spec[4], self.state[spec[0]],
                           spec[2], spec[3], spec[1], spec[5], spec[6])

        action_states = {
            "source_monitor": (self.state["source_monitor"] < 0.5, RED,
                               "MUTED" if self.state["source_monitor"] < 0.5 else "MONITORING"),
            "source_demo": (self.state["demo"] >= 0.5, GREEN, "INTERNAL TEST SOURCE"),
            "source_meter_reset": (False, BLUE, "CLEAR INPUT / OUTPUT PEAK MEMORY"),
            "fx_wet_only": (self.state["source_monitor"] < 0.5 and self.state["loop_monitor"] < 0.5,
                            BLUE, "MUTE DRY INPUT AND DIRECT LOOPS"),
            "fx_bypass": (self.state["bypass"] >= 0.5, GOLD, "BUFFERED TAIL"),
            "layer_a_mute": (self.state["loop_mute"] >= 0.5, RED, "LAYER A"),
            "layer_a_monitor": (self.state["loop_monitor"] < 0.5, RED,
                                "MUTED" if self.state["loop_monitor"] < 0.5 else "MONITORING"),
            "layer_a_resample": (self.pending_layer_print is not None, PURPLE, "A THROUGH FX → B"),
            "layer_b_mute": (self.state["layer2_mute"] >= 0.5, RED, "LAYER B"),
            "layer_b_source": (True, PURPLE,
                               LAYER_SOURCES[round(self.state["layer2_source"]) % len(LAYER_SOURCES)]),
            "layer_b_bounce": (self.pending_layer_print is not None, RED, "A + B → B"),
            "master_record": (self.state.get("output_recording", 0) >= 0.5, RED,
                              self.output_record_time() if self.state.get("output_recording", 0) >= 0.5 else "FINAL 24-BIT STEREO WAV"),
            "master_bypass": (self.state["bypass"] >= 0.5, GOLD, "BUFFERED TAIL"),
            "master_mute": (self.state["master_volume"] <= 0.001, RED,
                            "UNMUTE" if self.state["master_volume"] <= 0.001 else "OUTPUT ACTIVE"),
        }
        for key, (active, color, sublabel) in action_states.items():
            if key in controls:
                label = controls[key].label
                if key == "master_record" and active:
                    label = "STOP RECORDING"
                self.panel_control(controls[key], active=active, color=color,
                                   label=label, sublabel=sublabel)

    def motion_page_v2(self):
        view = MOTION_ROUTES.index(self.router.current)
        self.motion.constrain_targets(self.available_motion_targets())
        controls = {control.key: control for control in motion_controls(view)}
        tab_colors = (TEAL, PURPLE, ORANGE)
        for index in range(3):
            self.panel_control(controls[f"motion_tab_{index}"],
                               active=index == view,
                               color=tab_colors[index])

        if view == 0:
            for index, route in enumerate(self.motion.routes):
                source = ROUTE_SOURCES[route["source"]]
                target = ROUTE_TARGETS[route["target"]]
                enabled = route["source"] != 0 and abs(route["depth"]) >= 0.005
                self.panel_control(controls[f"motion_source_{index}"], active=enabled,
                                   color=TEAL, label=source,
                                   sublabel=f"ROUTE {index + 1} SOURCE")
                self.panel_control(controls[f"motion_target_{index}"], active=enabled,
                                   color=PURPLE, label=target,
                                   sublabel="DESTINATION")
                rect = self.control_rect(controls[f"motion_depth_{index}"])
                self.fader(rect, ORANGE, route["depth"], -1, 1,
                           "DEPTH", "", "lin")
            clocks = (
                (f"LFO 1  ·  {LFO_DIVISIONS[self.motion.lfo_divisions[0]][0]}", "SINE"),
                (f"LFO 2  ·  {LFO_DIVISIONS[self.motion.lfo_divisions[1]][0]}", "TRIANGLE"),
                (f"RANDOM  ·  {RANDOM_DIVISIONS[self.motion.random_division][0]}", "SAMPLE + HOLD"),
            )
            for index, (label, sublabel) in enumerate(clocks):
                self.panel_control(controls[f"motion_clock_{index}"], color=GOLD,
                                   label=label, sublabel=sublabel)

        elif view == 1:
            pad = self.control_rect(controls["gesture_pad"])
            pygame.draw.rect(self.screen, (24, 39, 29), pad, border_radius=9)
            for fraction in (0.25, 0.5, 0.75):
                x = pad.x + round(pad.width * fraction)
                y = pad.y + round(pad.height * fraction)
                pygame.draw.line(self.screen, (54, 82, 59), (x, pad.y), (x, pad.bottom), 1)
                pygame.draw.line(self.screen, (54, 82, 59), (pad.x, y), (pad.right, y), 1)
            pygame.draw.rect(self.screen, (22, 20, 15), pad, 2, border_radius=9)
            self.text("ACTIVITY", (pad.x + 10, pad.y + 9), "bold", 11, PHOSPHOR)
            self.text("SHAPE →", (pad.x + 10, pad.bottom - 9), "bold", 11,
                      PHOSPHOR, "bottomleft")
            points = self.motion.gesture
            if len(points) >= 2:
                path = [
                    (pad.x + round(point[1] * pad.width),
                     pad.bottom - round(point[2] * pad.height))
                    for point in points
                ]
                pygame.draw.lines(self.screen, PURPLE, False, path, 3)
            current = self.motion.gesture_value(time.monotonic())
            if current is not None:
                position = (pad.x + round(current[0] * pad.width),
                            pad.bottom - round(current[1] * pad.height))
                pygame.draw.circle(self.screen, (255, 255, 255), position, 10, 2)
                pygame.draw.circle(self.screen, TEAL, position, 6)
            armed = self.motion.gesture_armed or self.motion.gesture_recording
            gesture_actions = (
                (RED, armed, "RECORDING" if self.motion.gesture_recording else
                 ("DRAW NOW" if self.motion.gesture_armed else "ARM RECORD")),
                (GREEN, self.motion.gesture_playing,
                 "PAUSE" if self.motion.gesture_playing else "PLAY"),
                (RED, False, "CLEAR"),
                (BLUE, False, "RESTART"),
            )
            for index, (color, active, label) in enumerate(gesture_actions):
                self.panel_control(controls[f"gesture_action_{index}"],
                                   active=active, color=color, label=label)
            status = (f"{self.motion.gesture_duration:04.1f} SEC  ·  {len(points)} POINTS  ·  "
                      f"{'LOOPING' if self.motion.gesture_playing else 'STOPPED'}")
            self.panel_control(controls["gesture_status"], color=PURPLE,
                               label=status, sublabel="DRAW ON THE PAD AFTER ARMING")

        else:
            has_a = self.motion.scenes["A"] is not None
            has_b = self.motion.scenes["B"] is not None
            self.panel_control(controls["scene_capture_a"], active=has_a, color=TEAL,
                               sublabel="FULL EFFECT STATE")
            self.panel_control(controls["scene_capture_b"], active=has_b, color=ORANGE,
                               sublabel="FULL EFFECT STATE")
            self.panel_control(controls["scene_endpoint_a"],
                               active=self.motion.morph <= 0.001, color=TEAL)
            self.panel_control(controls["scene_endpoint_b"],
                               active=self.motion.morph >= 0.999, color=ORANGE)
            self.fader(self.control_rect(controls["scene_morph"]), PURPLE,
                       self.motion.morph, 0, 1, "SCENE MORPH", "%", "lin")
            expression = EXPRESSION_TARGETS[self.motion.expression_target]
            self.panel_control(controls["scene_expression"],
                               active=self.motion.expression_target > 0, color=BLUE,
                               label=f"EXPRESSION  ·  {expression}",
                               sublabel=f"CC11  {round(self.motion.expression_value * 100)}%")
            self.panel_control(controls["scene_clear"], color=RED,
                               sublabel="KEEP ROUTES + GESTURE")
            ready = has_a and has_b
            self.panel_control(controls["scene_status"], active=ready, color=GREEN,
                               label="MORPH READY" if ready else "CAPTURE A AND B",
                               sublabel="ALGORITHM SWITCHES AT CENTER" if ready else "")

    def midi_page_v2(self):
        self.header_v2("MIDI SETUP")
        controls = {control.key: control for control in midi_controls()}
        self.panel_control(controls["midi_back"], color=BLUE)
        page_size = 4
        destinations = self.available_midi_destinations()
        page_count = max(1, math.ceil(len(destinations) / page_size))
        self.midi_page_index %= page_count
        start = self.midi_page_index * page_size
        visible = destinations[start:start + page_size]
        type_colors = {"continuous": TEAL, "toggle": ORANGE,
                       "action": RED, "ui_action": PURPLE}
        for offset, destination in enumerate(visible):
            index = start + offset
            key, label, target_type, _low, _high = destination
            mapping = self.midi.mapping_for(key)
            selected = index == self.midi_target_index
            if mapping:
                source = (f"CC {mapping['number']}" if mapping["event_type"] == "cc"
                          else f"NOTE {mapping['number']}")
                channel = "OMNI" if mapping["channel"] == 0 else f"CH {mapping['channel']}"
                detail = f"{source}  ·  {channel}  ·  {mapping['mode'].upper()}"
            else:
                detail = f"{target_type.upper()}  ·  SELECT THEN TAP LEARN"
            self.panel_control(controls[f"midi_row_{offset}"], active=selected,
                               color=type_colors[target_type], label=label,
                               sublabel=detail)
        self.panel_control(
            controls["midi_page"], color=GOLD,
            label=f"TARGET PAGE {self.midi_page_index + 1} / {page_count}",
            sublabel=self.midi_message[:52],
        )
        target = self.selected_midi_target()
        mapping = self.midi.mapping_for(target)
        conflict = any(target in targets for targets in self.midi.conflicts().values())
        labels = (
            ("LISTENING" if self.midi.armed_target == target else "LEARN", RED,
             self.midi.armed_target == target),
            ("MODE", BLUE, False),
            ("RANGE", TEAL, False),
            ("INVERT", ORANGE, bool(mapping and mapping["invert"])),
            ("RESOLVE" if conflict else "CLEAR", PURPLE, conflict),
        )
        for index, (label, color, active) in enumerate(labels):
            self.panel_control(controls[f"midi_action_{index}"], active=active,
                               color=color, label=label)

    def audio_setup_page_v2(self):
        self.header_v2("AUDIO & SYSTEM")
        controls = {control.key: control for control in audio_setup_controls()}
        self.panel_control(controls["audio_back"], color=BLUE)
        meter_control = controls["audio_meters"]
        rect = self.control_rect(meter_control)
        guide_color, guide = self.input_calibration_guide()
        self.panel_control(meter_control, color=guide_color, label="",
                           active=self.calibration_started is not None,
                           sublabel=guide)
        self.text("IN", (rect.x + 18, rect.y + 19), "bold", 11, SECONDARY, "midleft")
        self.meter(pygame.Rect(rect.x + 48, rect.y + 12, 220, 10),
                   max(self.state["inmeter_l"], self.state["inmeter_r"]), TEAL, shade(TEAL, -0.2))
        self.led(f"PK {self.peak_hold['in']:05.1f}", (rect.x + 290, rect.y + 17), 10, "midright")
        self.text("OUT", (rect.x + 326, rect.y + 19), "bold", 11, SECONDARY, "midleft")
        self.meter(pygame.Rect(rect.x + 366, rect.y + 12, 150, 10),
                   max(self.state["outmeter_l"], self.state["outmeter_r"]), GREEN, shade(GREEN, -0.2))
        self.led(f"PK {self.peak_hold['out']:05.1f}", (rect.right - 12, rect.y + 17), 10, "midright")
        for control_key, spec in zip(
                ("audio_input", "audio_output", "audio_volume"), LEVEL_SLIDERS):
            self.fader(self.control_rect(controls[control_key]), spec[4],
                       self.state[spec[0]], spec[2], spec[3], spec[1], spec[5], spec[6])
        source_muted = self.state["source_monitor"] < 0.5
        loop_muted = self.state["loop_monitor"] < 0.5
        actions = (
            (True, RED if source_muted else GREEN,
             "MUTED" if source_muted else "MONITORING"),
            (True, RED if loop_muted else GREEN,
             "MUTED" if loop_muted else "MONITORING"),
            (self.state["bypass"] >= 0.5, GOLD, "BUFFERED TAIL"),
            (True, RED if self.state["master_volume"] <= 0.001 else GREEN,
             "UNMUTE" if self.state["master_volume"] <= 0.001 else "OUTPUT ACTIVE"),
        )
        for index, (active, color, sublabel) in enumerate(actions):
            self.panel_control(controls[f"audio_action_{index}"], active=active,
                               color=color, sublabel=sublabel)

    def projects_page_v2(self):
        self.header_v2("PROJECTS")
        controls = {control.key: control for control in project_controls()}
        self.panel_control(controls["projects_back"], color=BLUE)
        page_count = max(1, math.ceil(len(self.projects) / 4))
        self.project_page_index %= page_count
        visible = self.projects[self.project_page_index * 4:self.project_page_index * 4 + 4]
        selected = self.selected_project()
        for index in range(4):
            control = controls[f"project_row_{index}"]
            if index >= len(visible):
                self.panel_control(control, dead=True, label="EMPTY",
                                   sublabel="NO PROJECT IN THIS SLOT")
                continue
            project = visible[index]
            active = project["id"] == self.current_project_id
            chosen = selected is not None and project["id"] == selected["id"]
            sublabel = ("ACTIVE  ·  " if active else "") + project.get("updated", "")[:16]
            self.panel_control(control, active=chosen, color=TEAL,
                               label=project["name"], sublabel=sublabel)
        self.panel_control(controls["project_page"], color=BLUE,
                           label=f"PAGE {self.project_page_index + 1} / {page_count}",
                           sublabel=f"{len(self.projects)} PROJECTS  ·  TAP FOR NEXT PAGE")
        self.panel_control(controls["project_actions"], active=True, color=PURPLE,
                           sublabel=self.project_message or "NEW, LOAD, SAVE, RENAME, ARCHIVE, OR DELETE")

    def project_actions_page_v2(self):
        self.header_v2("PROJECT ACTIONS")
        controls = project_action_controls()
        confirm = time.monotonic() < self.project_delete_confirm_until
        for control in controls:
            if control.key == "browser_back":
                self.panel_control(control, color=BLUE)
            elif control.key == "browser_done":
                self.panel_control(control, active=True, color=TEAL)
            elif control.key == "project_delete":
                self.panel_control(control, active=confirm, color=RED,
                                   label="CONFIRM DELETE" if confirm else "DELETE")
            else:
                self.panel_control(control, color=ORANGE if control.key == "project_save" else TEAL)

    def project_name_page_v2(self):
        title = "NEW PROJECT" if self.project_name_mode == "new" else "RENAME PROJECT"
        self.header_v2(title)
        self.panel_control(browser_header_controls()[0], color=BLUE)
        self.project_keyboard_page()

    def recordings_page_v2(self):
        self.header_v2("RECORDINGS")
        controls = {control.key: control for control in recording_controls()}
        self.panel_control(controls["recordings_back"], color=BLUE)
        page_count = max(1, math.ceil(len(self.recordings) / 4))
        self.recording_page_index %= page_count
        visible = self.recordings[self.recording_page_index * 4:self.recording_page_index * 4 + 4]
        selected = self.selected_recording()
        for index in range(4):
            control = controls[f"recording_row_{index}"]
            if index >= len(visible):
                self.panel_control(control, dead=True, label="EMPTY",
                                   sublabel="NO RECORDING IN THIS SLOT")
                continue
            recording = visible[index]
            chosen = selected is not None and recording["path"] == selected["path"]
            playing = self.preview_path == recording["path"]
            detail = (f"{self.recording_duration(recording['duration'])}  ·  "
                      f"{recording['bit_depth']}-BIT {recording['channels']}CH  ·  {recording['date']}")
            self.panel_control(control, active=chosen or playing,
                               color=ORANGE if playing else TEAL,
                               label=recording["name"], sublabel=detail)
        self.panel_control(controls["recording_page"], color=BLUE,
                           label=f"PAGE {self.recording_page_index + 1} / {page_count}",
                           sublabel=f"{len(self.recordings)} RECORDINGS  ·  TAP FOR NEXT PAGE")
        previewing = self.state.get("previewing", 0.0) >= 0.5
        confirm = time.monotonic() < self.recording_delete_confirm_until
        labels = (
            ("STOP" if previewing else "PREVIEW", GREEN, previewing),
            ("RENAME", PURPLE, False),
            ("CONFIRM" if confirm else "DELETE", RED, confirm),
            ("REFRESH", BLUE, False),
        )
        for index, (label, color, active) in enumerate(labels):
            self.panel_control(controls[f"recording_action_{index}"], active=active,
                               color=color, label=label)

    def recording_name_page_v2(self):
        self.header_v2("RENAME RECORDING")
        self.panel_control(browser_header_controls()[0], color=BLUE)
        self.recording_keyboard_page()

    def reference_page_v2(self):
        self.header_v2("REFERENCE SOUNDS")
        controls = {control.key: control for control in reference_controls()}
        self.panel_control(controls["reference_back"], color=BLUE, label="BACK")
        selected = self.reference_review_index % REFERENCE_PRESET_COUNT
        for index in range(REFERENCE_PRESET_COUNT):
            review = REFERENCE_REVIEWS[index]
            summary = self.listening_store.summary(review["slug"])
            if summary["approved"]:
                detail = "HARDWARE APPROVED  ·  READ ONLY"
            elif summary["all_pass"]:
                detail = "ALL PASS  ·  HARDWARE REVIEW REQUIRED"
            elif summary["revise"]:
                detail = (f"{summary['passed']}/{summary['total']} PASS  ·  "
                          f"{summary['revise']} NEEDS WORK")
            else:
                detail = f"{summary['passed']}/{summary['total']} CHECKS PASSED  ·  READ ONLY"
            self.panel_control(controls[f"reference_{index}"], active=selected == index,
                               color=GREEN, label=PRESET_NAMES[index],
                               sublabel=detail)
        review = REFERENCE_REVIEWS[selected]
        summary = self.listening_store.summary(review["slug"])
        elapsed = self.reference_elapsed()
        arc = listening_arc_stage(review, elapsed)
        clock = f"{elapsed // 60:02d}:{elapsed % 60:02d}"
        self.panel_control(controls["reference_review"], color=ORANGE,
                           label=f"REVIEW {review['name']}",
                           sublabel=(f"LISTEN {clock}  ·  {arc['window']} {arc['label']}  ·  "
                                     f"{summary['passed']}/{summary['total']} PASS"))
        self.panel_control(controls["reference_current"], color=PURPLE,
                           label=f"RETURN TO USER SLOT {self.reference_return_slot + 1}",
                           sublabel="RESTORE THE PRE-AUDITION PRESET")

    def reference_review_page_v2(self):
        self.header_v2("LISTENING REVIEW")
        controls = {control.key: control for control in reference_review_controls()}
        review = self.current_reference_review()
        prompts = review["prompts"]
        self.reference_criterion_index %= len(prompts)
        criterion, prompt = prompts[self.reference_criterion_index]
        result = self.listening_store.result(review["slug"], criterion)
        summary = self.listening_store.summary(review["slug"])
        elapsed = self.reference_elapsed()
        arc = listening_arc_stage(review, elapsed)
        clock = f"{elapsed // 60:02d}:{elapsed % 60:02d}"

        self.panel_control(controls["review_back"], color=BLUE)
        self.panel_control(controls["review_previous"], color=BLUE,
                           label="<", sublabel="PREVIOUS CHECK")
        self.panel_control(controls["review_next"], color=BLUE,
                           label=">", sublabel="NEXT CHECK")
        self.text(review["name"], (320, 74), "display", 19, INK, "center")
        self.text(f"SOURCE · {review['source']}", (320, 97), "body", 11,
                  SECONDARY, "center")
        self.text(f"ROLE · {review['role']}", (320, 116), "body", 11,
                  SECONDARY, "center")
        session_label = (f"HARDWARE SESSION · {self.listening_session_id}"
                         if self.listening_session_id else
                         "DEMO REVIEW · RESULTS CANNOT APPROVE")
        self.text(session_label, (320, 135), "bold", 10,
                  GREEN if self.listening_session_id else RED, "center")
        self.led(f"LISTEN {clock}  ·  {arc['window']}  ·  {arc['label']}",
                 (320, 157), 12, "center")
        self.text(arc["prompt"], (320, 178), "bold", 11, SECONDARY, "center")
        self.text(f"CHECK {self.reference_criterion_index + 1}/{len(prompts)}  ·  {criterion}",
                  (320, 204), "display", 17, INK, "center")
        self.text(prompt, (320, 228), "bold", 13, SECONDARY, "center")
        status = "PASS" if result == "pass" else "NEEDS WORK" if result == "revise" else "PENDING"
        self.led(status, (320, 253), 14, "center")
        summary_text = ("HARDWARE APPROVED" if summary["approved"] else
                        "ALL PASS · HARDWARE SESSION REQUIRED" if summary["all_pass"] else
                        f"{summary['passed']} PASS  ·  {summary['revise']} NEEDS WORK")
        self.text(self.reference_review_message or summary_text, (320, 278),
                  "body", 11, SECONDARY, "center")

        self.panel_control(controls["review_revise"], active=result == "revise",
                           color=RED, label="NEEDS WORK", sublabel="SAVE THIS DECISION")
        self.panel_control(controls["review_pass"], active=result == "pass",
                           color=GREEN, label="PASS", sublabel="SAVE THIS DECISION")
        confirm = time.monotonic() < self.reference_reset_confirm_until
        self.panel_control(controls["review_reset"], color=RED,
                           label="CONFIRM RESET" if confirm else "RESET",
                           sublabel="TAP TWICE" if not confirm else "CLEAR THIS REVIEW")
        recording = self.state.get("output_recording", 0.0) >= 0.5
        self.panel_control(controls["review_record"], active=recording, color=RED,
                           label="STOP REC" if recording else "REC OUTPUT",
                           sublabel=self.output_record_time() if recording else "SAVE LISTENING EVIDENCE")
        self.panel_control(controls["review_done"], color=BLUE,
                           sublabel="BACK TO REFERENCES")

    def sound_home_page_v2(self):
        self.header_v2("SOUNDS")
        bank, effect, variation = self.sound_labels()
        slot = int(self.state["preset_slot"]) + 1
        colors = (TEAL, PURPLE, BANK_COLORS[self.bank], GREEN, ORANGE, RED)
        sublabels = (
            f"{bank} / {effect} / {variation} · SLOT {slot}",
            "RECALL COMPLETE SOUNDS · EACH HAS ITS OWN EFFECT AND SETTINGS",
            "BANK → EFFECT → BEHAVIOR → EDIT",
            "16 NEW DEEP-ENGINE SOUNDS · READ ONLY · COPY OR SAVE AFTER EDITING",
            "SEVEN RETAINED ORIGINAL ENGINES · SELECT AND EDIT",
            "READ-ONLY LISTENING CANDIDATES",
        )
        for control, color, sublabel in zip(sound_home_controls()[2:], colors, sublabels):
            self.panel_control(control, color=color, sublabel=sublabel)
        self.panel_control(sound_home_controls()[0], color=BLUE)
        self.panel_control(sound_home_controls()[1], active=True, color=TEAL)

    def factory_sounds_page_v2(self):
        page_count = max(1, math.ceil(len(FACTORY_PRESETS) / 8))
        self.factory_page_index = max(0, min(page_count - 1, self.factory_page_index))
        controls = {
            control.key: control for control in factory_sound_controls(
                self.factory_page_index, len(FACTORY_PRESETS)
            )
        }
        self.header_v2(
            f"FACTORY V2 · PAGE {self.factory_page_index + 1}/{page_count} · READ ONLY"
        )
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        for index, preset in enumerate(FACTORY_PRESETS):
            control = controls.get(f"factory_{index}")
            if control is None:
                continue
            identity = factory_identity(index)
            if identity is None:
                detail = "LEGACY REVERSE · DEEP COMPATIBILITY"
                color = RED
            else:
                bank, effect = identity
                behavior = VARIATION_NAMES_BY_BANK[bank][effect][preset.variation]
                detail = f"{BANK_EFFECTS[bank][effect][0]} · {behavior}"
                color = BANK_COLORS[bank]
            self.panel_control(
                control, active=self.factory_slot == index, color=color,
                label=preset.name, sublabel=detail,
            )
        self.panel_control(
            controls["factory_previous"], color=BLUE,
            dead=self.factory_page_index == 0,
        )
        self.panel_control(
            controls["factory_next"], color=BLUE,
            dead=self.factory_page_index >= page_count - 1,
        )

    def legacy_sounds_page_v2(self):
        page_count = (len(LEGACY_SOUNDS) + 3) // 4
        self.legacy_page_index = max(0, min(page_count - 1, self.legacy_page_index))
        controls = {
            control.key: control for control in legacy_sound_controls(
                self.legacy_page_index, len(LEGACY_SOUNDS)
            )
        }
        self.header_v2(f"LEGACY SOUNDS · PAGE {self.legacy_page_index + 1}/{page_count}")
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        active = self.active_legacy_sound()
        for index, sound in enumerate(LEGACY_SOUNDS):
            control = controls.get(f"legacy_{index}")
            if control is None:
                continue
            self.panel_control(
                control, active=active == sound,
                color=RED if sound.family == "reverse" else
                      PURPLE if sound.family in ("glitch", "arp") else BLUE,
                label=sound.label,
                sublabel=f"{sound.description.upper()} · TAP TO SELECT AND EDIT",
            )
        self.panel_control(
            controls["legacy_previous"], color=BLUE,
            dead=self.legacy_page_index == 0,
        )
        self.panel_control(
            controls["legacy_next"], color=BLUE,
            dead=self.legacy_page_index >= page_count - 1,
        )

    def sound_browser_page_v2(self):
        route = self.router.current
        bank = self.bank
        effect = self.bank_effect[bank]
        variation = self.effect_variation[bank][effect]
        effects = [entry[0] for entry in BANK_EFFECTS[bank]]
        variations = VARIATION_NAMES_BY_BANK[bank][effect]
        controls = sound_browser_controls(
            route, BANK_NAMES, effects, variations, self.sound_browser_preset_bank,
        )
        headings = {
            "sound_bank": "CHOOSE EFFECT · BANK",
            "sound_effect": f"CHOOSE EFFECT · {BANK_NAMES[bank]}",
            "sound_variation": (
                f"CHOOSE {variation_role((bank, effect))} · {effects[effect]}"
            ),
            "sound_preset": f"PRESETS · CURRENT SLOT {int(self.state['preset_slot']) + 1}",
        }
        self.header_v2(headings[route])
        for control in controls:
            if control.key == "browser_back":
                self.panel_control(control, color=BLUE)
                continue
            if control.key == "browser_done":
                self.panel_control(control, active=True, color=TEAL)
                continue
            active = False
            item_color = BANK_COLORS[bank]
            sublabel = control.sublabel
            if control.key.startswith("bank_"):
                active = control.payload == bank
                item_color = BANK_COLORS[control.payload]
                sublabel = f"{len(BANK_EFFECTS[control.payload])} EFFECTS"
            elif control.key.startswith("effect_"):
                active = control.payload == effect
                sublabel = "SELECT EFFECT"
            elif control.key.startswith("variation_"):
                active = control.payload == variation
                sublabel = f"SELECT {variation_role((bank, effect))}"
            elif control.key.startswith("preset_") and control.key not in (
                    "preset_save", "preset_advanced", "preset_bank"):
                slot = int(control.payload)
                active = slot == int(self.state["preset_slot"])
                sublabel = PRESET_NAMES[slot]
            elif control.key == "preset_bank":
                active = True
                item_color = PURPLE
                labels = self.sound_labels()
                sublabel = (f"TAP FOR OTHER SLOTS · CURRENT: "
                            f"{labels[0]} / {labels[1]} / {labels[2]}")
            elif control.key == "preset_save":
                active = self.state["persistence_busy"] >= 0.5
                item_color = ORANGE
                sublabel = f"OVERWRITE CURRENT SLOT {int(self.state['preset_slot']) + 1}"
            elif control.key == "preset_advanced":
                item_color = BLUE
                sublabel = (f"EDIT EFFECT AND PARAMETERS FOR SLOT "
                            f"{int(self.state['preset_slot']) + 1}")
            self.panel_control(control, active=active, color=item_color,
                               sublabel=sublabel)

    def advanced_sound_specs(self):
        identity = self.active_effect()
        legacy = self.active_legacy_sound() if identity is None else None
        pages = tuple(
            legacy_sliders_for_group(legacy, group) if legacy is not None
            else edit_sliders_for_group(identity, group)
            for group in ADVANCED_GROUPS
        )
        index = max(0, min(
            len(ADVANCED_GROUPS) - 1, getattr(self, "advanced_group_index", 0)
        ))
        if not pages[index]:
            index = next((candidate for candidate, specs in enumerate(pages) if specs), 0)
            self.advanced_group_index = index
        return pages, index, pages[index]

    def deep_edit_context(self):
        """Return the exact edit target and its copy/paste compatibility key."""
        identity = self.active_effect()
        if identity is not None:
            variation = self.active_variation(identity)
            return ("effect", identity, variation), ("effect", identity)
        legacy = self.active_legacy_sound()
        if legacy is not None:
            return ("legacy", legacy.key), ("legacy", legacy.family)
        return ("none",), ("none",)

    def deep_edit_snapshot(self):
        """Capture only the current sound's editable state and construction."""
        pages, _index, _specs = self.advanced_sound_specs()
        keys = tuple(dict.fromkeys(spec[0] for page in pages for spec in page))
        values = {key: self.state[key] for key in keys if key in self.state}
        values["subdivision"] = self.state.get("subdivision", 0.5)
        values["reverb_style"] = self.state.get("reverb_style", 0.0)
        target, compatibility = self.deep_edit_context()
        pattern = None
        identity = self.active_effect()
        if identity is not None:
            pattern = self.effect_parameters.pattern(
                identity, self.active_variation(identity)
            )
        return {
            "target": target,
            "compatibility": compatibility,
            "values": copy.deepcopy(values),
            "pattern": copy.deepcopy(pattern),
        }

    def ensure_deep_edit_session(self, *, force=False):
        """Start a compare baseline whenever a new sound/behaviour is edited."""
        if not hasattr(self, "deep_edit_baseline"):
            self.deep_edit_baseline = None
            self.deep_edit_undo = None
            self.deep_edit_clipboard = None
            self.deep_edit_compare_snapshot = None
            self.deep_edit_compare_active = False
            self.deep_edit_selected_key = None
        target, _compatibility = self.deep_edit_context()
        if (force or self.deep_edit_baseline is None
                or self.deep_edit_baseline.get("target") != target):
            self.deep_edit_baseline = self.deep_edit_snapshot()
            self.deep_edit_undo = None
            self.deep_edit_compare_snapshot = None
            self.deep_edit_compare_active = False
            pages, _index, specs = self.advanced_sound_specs()
            if specs:
                self.deep_edit_selected_key = specs[0][0]

    def open_advanced_editor(self):
        self.advanced_group_index = 0
        self.ensure_deep_edit_session(force=True)
        self.router.push("advanced_sound")

    def deep_edit_spec(self):
        pages, _index, specs = self.advanced_sound_specs()
        all_specs = [spec for page in pages for spec in page]
        selected = getattr(self, "deep_edit_selected_key", None)
        spec = next((item for item in all_specs if item[0] == selected), None)
        if spec is None and specs:
            spec = specs[0]
        if spec is None and all_specs:
            spec = all_specs[0]
        if spec is not None:
            self.deep_edit_selected_key = spec[0]
        return spec

    def _send_deep_pattern(self):
        identity = self.active_effect()
        if identity == (2, 2):
            self.send_arp_pattern()
        elif identity == (0, 1):
            self.send_seq_pattern()
        elif identity in ((2, 0), (2, 1), (3, 0)):
            self.send_mask_pattern(identity)

    def apply_deep_edit_snapshot(self, snapshot):
        """Apply a compatible snapshot without changing effect selection."""
        if not isinstance(snapshot, dict):
            return False
        _target, compatibility = self.deep_edit_context()
        if snapshot.get("compatibility") != compatibility:
            return False
        pages, _index, _specs = self.advanced_sound_specs()
        supported = {spec[0] for page in pages for spec in page}
        supported.update(("subdivision", "reverb_style"))
        for key, value in snapshot.get("values", {}).items():
            if key not in supported:
                continue
            self.set_value(key, value)
            if key == "subdivision":
                self.subdiv = min(
                    range(len(SUBDIVISIONS)),
                    key=lambda index: abs(SUBDIVISIONS[index][1] - value),
                )
            elif key == "reverb_style":
                self.revstyle = max(0, min(len(REVERB_STYLES) - 1, round(value)))
        identity = self.active_effect()
        if identity is not None and snapshot.get("pattern") is not None:
            self.effect_parameters.set_pattern(
                identity, self.active_variation(identity), snapshot["pattern"]
            )
            self._send_deep_pattern()
        return True

    def begin_deep_edit(self):
        self.ensure_deep_edit_session()
        if self.deep_edit_compare_active:
            self.toggle_deep_compare()
        self.deep_edit_undo = self.deep_edit_snapshot()

    def reset_deep_parameter(self):
        spec = self.deep_edit_spec()
        if spec is None:
            return False
        key = spec[0]
        identity = self.active_effect()
        if identity is not None:
            parameter = next(
                (item for item in schema_for(identity) if item.bridge_key == key), None
            )
        else:
            parameter = next(
                (item for item in legacy_schema(self.active_legacy_sound())
                 if item.bridge_key == key), None
            )
        if parameter is None:
            return False
        self.begin_deep_edit()
        self.set_value(key, parameter.default)
        return True

    def reset_deep_effect(self):
        self.begin_deep_edit()
        identity = self.active_effect()
        if identity is not None:
            values = default_bridge_values(identity)
        else:
            legacy = self.active_legacy_sound()
            if legacy is None:
                return False
            values = {
                **legacy_defaults(legacy),
                **VARIANTS[legacy.mode][legacy.variant],
            }
        pages, _index, _specs = self.advanced_sound_specs()
        supported = {spec[0] for page in pages for spec in page}
        for key, value in values.items():
            if key in supported:
                self.set_value(key, value)
        if identity is not None and self.effect_parameters.pattern(
                identity, self.active_variation(identity)) is not None:
            self.effect_parameters.set_pattern(
                identity, self.active_variation(identity), None
            )
            self._send_deep_pattern()
        return True

    def undo_deep_edit(self):
        self.ensure_deep_edit_session()
        if self.deep_edit_undo is None:
            return False
        current = self.deep_edit_snapshot()
        if not self.apply_deep_edit_snapshot(self.deep_edit_undo):
            return False
        self.deep_edit_undo = current
        self.deep_edit_compare_active = False
        return True

    def copy_deep_effect(self):
        self.ensure_deep_edit_session()
        self.deep_edit_clipboard = self.deep_edit_snapshot()
        return True

    def can_paste_deep_effect(self):
        _target, compatibility = self.deep_edit_context()
        clipboard = getattr(self, "deep_edit_clipboard", None)
        return bool(clipboard and clipboard.get("compatibility") == compatibility)

    def paste_deep_effect(self):
        if not self.can_paste_deep_effect():
            return False
        self.begin_deep_edit()
        return self.apply_deep_edit_snapshot(self.deep_edit_clipboard)

    def toggle_deep_compare(self):
        self.ensure_deep_edit_session()
        if not self.deep_edit_compare_active:
            self.deep_edit_compare_snapshot = self.deep_edit_snapshot()
            if not self.apply_deep_edit_snapshot(self.deep_edit_baseline):
                return False
            self.deep_edit_compare_active = True
        else:
            if not self.apply_deep_edit_snapshot(self.deep_edit_compare_snapshot):
                return False
            self.deep_edit_compare_active = False
        return True

    def advanced_sound_page_v2(self):
        self.ensure_deep_edit_session()
        labels = self.sound_labels()
        pages, group_index, specs = self.advanced_sound_specs()
        self.header_v2(
            f"EDIT · {labels[1]} / {labels[2]} · {ADVANCED_GROUPS[group_index]}"
        )
        is_arp = self.active_effect() == (2, 2)
        is_seq = self.active_effect() == (0, 1)
        is_mask = self.active_effect() in ((2, 0), (2, 1), (3, 0))
        has_builder = is_arp or is_seq or is_mask
        controls = {
            control.key: control for control in advanced_sound_group_controls(
                len(specs), include_builder=has_builder,
                group_count=len(ADVANCED_GROUPS),
                builder_label=("BUILD ARP" if is_arp else
                               "BUILD SEQ" if is_seq else "EDIT MASK"),
            )
        }
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        for index, group in enumerate(ADVANCED_GROUPS):
            count = len(pages[index])
            self.panel_control(
                controls[f"advanced_group_{index}"],
                active=index == group_index,
                color=ADVANCED_GROUP_COLORS[index] if count else MUTED,
                label="OUTPUT" if group == "SHARED" else group,
                sublabel=("1 CONTROL" if count == 1 else
                          f"{count} CONTROLS" if count else "NOT USED"),
            )
        for index, spec in enumerate(specs):
            self.fader(self.control_rect(controls[f"advanced_{index}"]), spec[4],
                       self.state[spec[0]], spec[2], spec[3], spec[1], spec[5], spec[6])
        self.panel_control(controls["advanced_demo"], active=self.state["demo"] >= 0.5,
                           color=GREEN)
        if has_builder:
            self.panel_control(controls["advanced_builder"], active=True, color=ORANGE,
                               sublabel="16-STEP CONSTRUCTION")
        self.panel_control(controls["advanced_sync"], active=True, color=GOLD,
                           label=SUBDIVISIONS[self.subdiv][0], sublabel="SYNC")
        self.panel_control(controls["advanced_verb"], active=True, color=PURPLE,
                           label=REVERB_STYLES[self.revstyle][0], sublabel="REVERB")
        self.panel_control(
            controls["advanced_tools"], color=BLUE,
            sublabel="RESET · UNDO · COPY · COMPARE",
        )
        self.panel_control(controls["advanced_save"], color=ORANGE,
                           sublabel=f"SLOT {int(self.state['preset_slot']) + 1}")

    def advanced_tools_page_v2(self):
        self.ensure_deep_edit_session()
        labels = self.sound_labels()
        self.header_v2(f"EDIT TOOLS · {labels[1]} / {labels[2]}")
        controls = {control.key: control for control in advanced_tool_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        spec = self.deep_edit_spec()
        if spec is None:
            parameter_label, value_text, help_text = "NO PARAMETER", "—", ""
        else:
            key, parameter_label, low, high, _color, unit, curve = spec
            value_text = self.fmt(self.state[key], low, high, unit, curve)
            help_text = parameter_help(key, parameter_label)
        self.panel_control(
            controls["tool_parameter"], active=True, color=TEAL,
            label=f"{parameter_label}  ·  {value_text}",
            sublabel=help_text[:88],
        )
        self.panel_control(controls["tool_reset_parameter"], color=ORANGE,
                           dead=spec is None, sublabel="SELECTED CONTROL")
        self.panel_control(controls["tool_reset_effect"], color=RED,
                           sublabel="ALL EDITS · UNDO AVAILABLE")
        self.panel_control(
            controls["tool_undo"], color=BLUE,
            dead=self.deep_edit_undo is None,
            sublabel="TOGGLE LAST EDIT / REDO",
        )
        self.panel_control(
            controls["tool_copy"], color=PURPLE,
            active=self.deep_edit_clipboard is not None,
            sublabel="CURRENT BEHAVIOUR + PATTERN",
        )
        self.panel_control(
            controls["tool_paste"], color=PURPLE,
            dead=not self.can_paste_deep_effect(),
            sublabel="MATCHING EFFECT OR LEGACY FAMILY",
        )
        self.panel_control(
            controls["tool_compare"], color=GREEN,
            active=self.deep_edit_compare_active,
            label="EDITED" if self.deep_edit_compare_active else "COMPARE",
            sublabel=("TAP TO RETURN TO EDIT" if self.deep_edit_compare_active
                      else "TOGGLE ENTRY STATE / CURRENT EDIT"),
        )
        self.panel_control(
            controls["tool_clock"], color=GOLD,
            active=self.state["midiclock"] >= 0.5,
            label="MIDI CLOCK ON" if self.state["midiclock"] >= 0.5 else "MIDI CLOCK OFF",
            sublabel="EXTERNAL CLOCK OVERRIDES INTERNAL SWING",
        )

    def arp_note_offsets(self, pattern=None):
        pattern = pattern or self.arp_pattern_state()
        scale = max(0, min(len(ARP_SCALE_NAMES) - 1, round(self.state["arp_scale"])))
        return tuple(pattern.user_notes) if scale == len(ARP_SCALE_NAMES) - 1 \
            else ARP_SCALE_OFFSETS[scale]

    def arp_pattern_page_v2(self):
        self.header_v2("ARP BUILDER · PATTERN")
        controls = {control.key: control for control in arp_pattern_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        pattern = self.arp_pattern_state()
        scale = max(0, min(len(ARP_SCALE_NAMES) - 1, round(self.state["arp_scale"])))
        direction = max(0, min(
            len(ARP_DIRECTION_NAMES) - 1, round(self.state["arp_direction"])
        ))
        settings = (
            ("arp_scale", ARP_SCALE_NAMES[scale], "SCALE / CHORD", GREEN),
            ("arp_direction", ARP_DIRECTION_NAMES[direction], "DIRECTION", PURPLE),
            ("arp_length", str(round(self.state["arp_length"])), "STEPS", GOLD),
            ("arp_octaves", f"{round(self.state['arp_octaves'])} OCT", "RANGE", BLUE),
        )
        for key, label, sublabel, color in settings:
            self.panel_control(controls[key], active=True, color=color,
                               label=label, sublabel=sublabel)
        offsets = self.arp_note_offsets(pattern)
        length = max(1, min(16, round(self.state["arp_length"])))
        for index, step in enumerate(pattern.steps):
            active = index < length and step["enabled"]
            note = offsets[step["note"] % len(offsets)]
            detail = f"{note:+d}st · {round(step['probability'] * 100)}%"
            if step["ratchet"] > 1:
                detail += f" · ×{step['ratchet']}"
            self.panel_control(
                controls[f"arp_step_{index}"], active=active,
                color=ORANGE if step["accent"] else (TEAL if active else MUTED),
                label=str(index + 1), sublabel=detail,
            )
        gate_spec = ("arp_gate", "GATE", 0.05, 1, TEAL, "%", "lin")
        voice_spec = ("arp_voice_mix", "ARP VOICE", 0, 1, BLUE, "%", "lin")
        self.fader(self.control_rect(controls["arp_gate"]), gate_spec[4],
                   self.state["arp_gate"], gate_spec[2], gate_spec[3],
                   gate_spec[1], gate_spec[5], gate_spec[6])
        self.fader(self.control_rect(controls["arp_voice"]), voice_spec[4],
                   self.state["arp_voice_mix"], voice_spec[2], voice_spec[3],
                   voice_spec[1], voice_spec[5], voice_spec[6])
        self.panel_control(controls["arp_swing"], color=GOLD,
                           label=f"{round(self.state['arp_swing'] * 100)}%",
                           sublabel="SWING")
        self.panel_control(controls["arp_notes"], color=GREEN)
        self.panel_control(controls["arp_onset_reset"], color=PURPLE,
                           active=pattern.to_dict()["onset_reset"],
                           sublabel="RESET ON ATTACK")
        self.panel_control(controls["arp_reset"], color=BLUE)
        self.panel_control(controls["arp_seed"], color=ORANGE,
                           sublabel=str(pattern.to_dict()["seed"]))
        self.panel_control(controls["arp_mask"], color=PURPLE,
                           sublabel="QUICK ENABLES")

    def arp_step_page_v2(self):
        self.header_v2("ARP BUILDER · STEP")
        controls = {control.key: control for control in arp_step_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        pattern = self.arp_pattern_state()
        index = max(0, min(15, self.arp_selected_step))
        step = pattern.steps[index]
        self.panel_control(controls["arp_step_previous"], color=BLUE)
        self.panel_control(controls["arp_step_status"], active=step["enabled"], color=TEAL,
                           label=f"STEP {index + 1}",
                           sublabel="ACTIVE" if step["enabled"] else "MUTED")
        self.panel_control(controls["arp_step_next"], color=BLUE)
        offsets = self.arp_note_offsets(pattern)
        for note_index in range(8):
            offset = offsets[note_index % len(offsets)]
            self.panel_control(
                controls[f"arp_step_note_{note_index}"],
                active=step["note"] == note_index, color=GREEN,
                label=f"{offset:+d} st", sublabel=f"NOTE {note_index + 1}",
            )
        self.panel_control(controls["arp_step_enabled"], active=step["enabled"], color=TEAL,
                           label="STEP ON" if step["enabled"] else "STEP OFF")
        self.panel_control(controls["arp_step_accent"], active=step["accent"], color=ORANGE)
        self.panel_control(controls["arp_step_probability"], color=PURPLE,
                           label=f"{round(step['probability'] * 100)}%",
                           sublabel="PROBABILITY · TAP TO CYCLE")
        self.panel_control(controls["arp_step_ratchet"], color=GOLD,
                           label=f"×{step['ratchet']}",
                           sublabel="RATCHET · TAP TO CYCLE")

    def seq_pattern_page_v2(self):
        self.header_v2("MICRO LOOP · SEQ BUILDER")
        controls = {control.key: control for control in seq_pattern_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        pattern = self.seq_pattern_state()
        length = max(1, min(16, round(self.state["seq_length"])))
        direction = max(0, min(
            len(SEQ_DIRECTION_NAMES) - 1, round(self.state["seq_direction"])
        ))
        settings = (
            ("seq_length", str(length), "STEPS", GOLD),
            ("seq_direction", SEQ_DIRECTION_NAMES[direction], "DIRECTION", PURPLE),
            ("seq_rotation", f"{round(self.state['seq_rotation']):+d}", "ROTATE", BLUE),
            ("seq_swing", f"{round(self.state['seq_swing'] * 100)}%", "SWING", ORANGE),
        )
        for key, label, sublabel, color in settings:
            self.panel_control(controls[key], active=True, color=color,
                               label=label, sublabel=sublabel)
        for index, step in enumerate(pattern.steps):
            active = index < length and step["enabled"]
            detail = f"{step['pitch']:+d}st · {round(step['probability'] * 100)}%"
            if step["ratchet"] > 1:
                detail += f" · ×{step['ratchet']}"
            self.panel_control(
                controls[f"seq_step_{index}"], active=active,
                color=ORANGE if step["accent"] else (TEAL if active else MUTED),
                label=str(index + 1), sublabel=detail,
            )
        size_spec = ("grain", "STEP SIZE", 40, 900, TEAL, "ms", "log")
        pitch_spec = ("pitch", "TRANSPOSE", -24, 24, BLUE, "st", "lin")
        for key, spec in (("seq_step_length", size_spec),
                          ("seq_transpose", pitch_spec)):
            self.fader(self.control_rect(controls[key]), spec[4], self.state[spec[0]],
                       spec[2], spec[3], spec[1], spec[5], spec[6])
        self.panel_control(controls["seq_reset"], color=ORANGE,
                           sublabel="FACTORY PATTERN")
        self.panel_control(controls["seq_transport_reset"], color=BLUE,
                           sublabel="STEP ONE")
        self.panel_control(controls["seq_seed"], color=PURPLE,
                           sublabel=str(pattern.to_dict()["seed"]))
        self.panel_control(controls["seq_mask"], color=PURPLE,
                           sublabel="QUICK ENABLES")

    def seq_step_page_v2(self):
        self.header_v2("MICRO LOOP · EDIT SEQ STEP")
        controls = {control.key: control for control in seq_step_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        pattern = self.seq_pattern_state()
        index = max(0, min(15, self.seq_selected_step))
        step = pattern.steps[index]
        self.panel_control(controls["seq_step_previous"], color=BLUE)
        self.panel_control(controls["seq_step_status"], active=step["enabled"], color=TEAL,
                           label=f"STEP {index + 1} · {step['pitch']:+d} st",
                           sublabel="ACTIVE" if step["enabled"] else "MUTED")
        self.panel_control(controls["seq_step_next"], color=BLUE)
        for note_index, pitch in enumerate((-12, -7, -5, 0, 5, 7, 12, 24)):
            self.panel_control(
                controls[f"seq_step_pitch_{note_index}"],
                active=step["pitch"] == pitch, color=GREEN,
                label=f"{pitch:+d} st", sublabel="PITCH",
            )
        self.panel_control(controls["seq_step_pitch_down"], color=BLUE,
                           sublabel="SEMITONE")
        self.panel_control(controls["seq_step_pitch_up"], color=BLUE,
                           sublabel="SEMITONE")
        self.panel_control(controls["seq_step_enabled"], active=step["enabled"], color=TEAL,
                           label="STEP ON" if step["enabled"] else "STEP OFF")
        self.panel_control(controls["seq_step_accent"], active=step["accent"], color=ORANGE)
        self.panel_control(controls["seq_step_probability"], color=PURPLE,
                           label=f"{round(step['probability'] * 100)}%",
                           sublabel="PROBABILITY · TAP TO CYCLE")
        self.panel_control(controls["seq_step_ratchet"], color=GOLD,
                           label=f"×{step['ratchet']}",
                           sublabel="RATCHET · TAP TO CYCLE")

    def step_mask_page_v2(self):
        labels = self.sound_labels()
        self.header_v2(f"STEP MASK · {labels[1]}")
        controls = {control.key: control for control in step_mask_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        mask = self.mask_pattern_state()
        if mask is None:
            return
        document = mask.to_dict()
        self.panel_control(controls["mask_randomize"], color=ORANGE,
                           sublabel=f"SEED {document['seed']}")
        self.panel_control(controls["mask_undo"], active=mask.can_undo,
                           color=BLUE, sublabel="LAST REGENERATE")
        self.panel_control(controls["mask_reset"], color=GREEN,
                           sublabel="ENABLE 16")
        self.panel_control(controls["mask_playhead"], color=PURPLE,
                           sublabel="STEP ONE")
        playhead = round(self.state.get("pattern_step", 0)) % 16
        for index, enabled in enumerate(mask.steps):
            self.panel_control(
                controls[f"mask_step_{index}"], active=enabled,
                color=ORANGE if index == playhead else (TEAL if enabled else MUTED),
                label=str(index + 1),
                sublabel="ON" if enabled else "OFF",
            )
        for key, label, color in (
            ("mask_all", "ALL ON", GREEN), ("mask_even", "EVEN", GOLD),
            ("mask_odd", "ODD", BLUE), ("mask_invert", "INVERT", PURPLE),
        ):
            self.panel_control(controls[key], color=color, label=label)

    def arp_notes_page_v2(self):
        self.header_v2("ARP BUILDER · USER NOTES")
        controls = {control.key: control for control in arp_note_controls()}
        self.panel_control(controls["browser_back"], color=BLUE)
        self.panel_control(controls["browser_done"], active=True, color=TEAL)
        pattern = self.arp_pattern_state()
        for index in range(8):
            enabled = index < len(pattern.user_notes)
            value = pattern.user_notes[index] if enabled else 0
            self.panel_control(
                controls[f"arp_user_note_{index}"],
                active=enabled and index == self.arp_selected_note,
                color=GREEN if enabled else MUTED,
                label=f"{value:+d} st" if enabled else "OFF",
                sublabel=f"NOTE {index + 1}",
            )
        self.panel_control(controls["arp_note_down"], color=BLUE)
        self.panel_control(controls["arp_note_up"], color=BLUE)
        self.panel_control(controls["arp_note_count"], color=GOLD,
                           label=str(len(pattern.user_notes)), sublabel="NOTE COUNT")
        self.panel_control(controls["arp_note_reset"], color=ORANGE,
                           sublabel="DEFAULT CHORD")
        chord = "  ".join(f"{note:+d}" for note in pattern.user_notes)
        self.panel_control(controls["arp_note_preview"], active=True, color=GREEN,
                           label=chord, sublabel="SEMITONE OFFSETS FROM ROOT")

    def menu_page_v2(self):
        self.header_v2("MENU")
        for control in menu_controls():
            self.panel_control(control, color=RED if control.role == "destructive" else TEAL)

    def library_page_v2(self):
        self.header_v2("LIBRARY")
        for control in library_controls():
            self.panel_control(control, color=PURPLE)

    def detail_back_header_v2(self, title):
        self.header_v2(title)
        self.panel_control(browser_header_controls()[0], color=BLUE)

    def help_page_v2(self):
        self.detail_back_header_v2("HELP")
        lines = (
            ("PLAY", "Shape the live ambient processor and choose sounds."),
            ("LOOP", "Record and transform two independent phrase layers."),
            ("MOTION", "Build routes, gestures, and morphing scenes."),
            ("MIX", "Control input, loops, monitoring, and final output."),
            ("HOLD", "Sustain the current memory. PANIC clears regeneration."),
        )
        for index, (label, detail) in enumerate(lines):
            y = 92 + index * 62
            self.text(label, (24, y), "display", 17, TEAL, "midleft")
            self.text(detail, (150, y), "body", 14, INK, "midleft")

    def exit_page_v2(self):
        self.header_v2("EXIT POCKETCOSM?")
        self.text("Audio tails and recording files will be closed safely.",
                  (320, 160), "body", 17, INK, "center")
        self.text("Choose CANCEL to return without interrupting sound.",
                  (320, 200), "body", 14, SECONDARY, "center")
        controls = exit_controls()
        self.panel_control(controls[0], color=BLUE)
        self.panel_control(controls[1], color=RED)

    # ============ HEADER / FOOTER ============================================
    def header(self):
        pygame.draw.rect(self.screen, HEADER_TOP, (0, 0, WIDTH, 56))
        self.screen.blit(self.vgrad(WIDTH, 56, [(0.0, HEADER_TOP), (1.0, HEADER_BOT)]), (0, 0))
        pygame.draw.line(self.screen, BAR_BORDER, (0, 55), (WIDTH, 55), 2)
        # logo: nested half-rings
        lx, ly = 40, 40
        for rad, col, th in ((15, (201, 72, 47), 3), (11, (219, 133, 55), 3), (7, (92, 147, 82), 3)):
            pygame.draw.arc(self.screen, col, pygame.Rect(lx - rad, ly - rad, rad * 2, rad * 2), 0.05, math.pi - 0.05, th)
        pygame.draw.rect(self.screen, (61, 110, 158), (lx - 3, ly - 4, 6, 4), border_radius=2)
        self.text("POCKETCOSM", (66, 28), "display", 18, (42, 34, 24), "midleft", (255, 255, 255))
        # right cluster (laid out right-to-left, non-overlapping)
        mode = int(self.state["mode"]) % len(ENGINE_NAMES)
        identity = bank_effect_for_engine(mode, self.state["variant"])
        if identity is None:
            legacy = legacy_effect_for_engine(mode, self.state["variant"])
            title = f"LEGACY · {legacy[0]}" if legacy else ENGINE_FULL[mode]
            color = ENGINE_COLOR[mode]
        else:
            bank, effect = identity
            title = f"{BANK_NAMES[bank]} · {BANK_EFFECTS[bank][effect][0]}"
            color = BANK_COLORS[bank]
        self.text(title, (410, 18), "display", 13, color, "midright")
        self.led(f"{round(self.state['bpm'])} BPM", (410, 39), 11, "midright")
        # meters
        self.meter(pygame.Rect(440, 17, 58, 8), self.state["inmeter"], (124, 192, 120), (79, 135, 72))
        self.meter(pygame.Rect(440, 31, 58, 8), self.state["outmeter"], (82, 192, 180), (39, 137, 127))
        self.text("IN", (436, 21), "bold", 9, (125, 111, 79), "midright")
        self.text("OUT", (436, 35), "bold", 9, (125, 111, 79), "midright")
        # CLIP
        clip = self.state["clip"] >= 0.5
        self.text("CLIP", (528, 28), "bold", 9, (125, 111, 79), "midright")
        cc = RED if clip else (194, 174, 130)
        pygame.draw.circle(self.screen, cc, (539, 28), 5)
        if self.state.get("output_recording", 0) >= 0.5:
            self.text(f"REC {self.output_record_time()}", (550, 10), "mono", 9,
                      RED, "topright")
        # EXIT lamp (red, unlit guard)
        ex = pygame.Rect(560, 13, 50, 30)
        self.exit_rect = ex
        self.collar(ex, 6)
        self.screen.blit(self.rounded_grad(ex.width, ex.height,
            [(0.0, (126, 38, 26)), (0.68, (81, 24, 16)), (1.0, (53, 13, 6))], 6), ex.topleft)
        pygame.draw.rect(self.screen, (22, 20, 15), ex, 2, border_radius=6)
        self.text("EXIT", ex.center, "bold", 14, (240, 183, 168), "center", (0, 0, 0))

    def meter(self, rect, db, top, bot):
        pygame.draw.rect(self.screen, (182, 162, 118), rect, border_radius=4)
        amount = max(0.0, min(1.0, (db + 60.0) / 60.0))
        if amount > 0:
            fw = max(2, round(rect.width * amount))
            self.screen.blit(self.rounded_grad(fw, rect.height, [(0.0, top), (1.0, bot)], 4), rect.topleft)

    def footer(self):
        y = HEIGHT - 50
        self.screen.blit(self.vgrad(WIDTH, 50, [(0.0, HEADER_BOT), (1.0, HEADER_TOP)]), (0, y))
        pygame.draw.line(self.screen, BAR_BORDER, (0, y), (WIDTH, y), 2)
        labels = ("PERFORM", "LOOP", "EDIT", "MOTION", "LEVELS")
        for i, label in enumerate(labels):
            cx = WIDTH * (2 * i + 1) // 10
            active = i == self.page
            led_x = cx - self.f("display", 16).size(label)[0] // 2 - 14
            if active:
                gl = pygame.Surface((22, 22), pygame.SRCALPHA)
                pygame.draw.circle(gl, (*TEAL, 110), (11, 11), 9)
                self.screen.blit(gl, (led_x - 11, y + 25 - 11))
                pygame.draw.circle(self.screen, TEAL, (led_x, y + 25), 4)
                self.text(label, (cx + 6, y + 25), "display", 16, (42, 37, 32), "center")
            else:
                pygame.draw.circle(self.screen, (154, 138, 100), (led_x, y + 25), 4)
                self.text(label, (cx + 6, y + 25), "display", 16, MUTED, "center")

    # ============ LAYOUTS ====================================================
    def perform_layout(self):
        L = {}
        gap = 8
        bw = (604 - gap * 3) // 4
        L["tabs"] = [pygame.Rect(18 + i * (bw + gap), 69, bw, 38) for i in range(4)]
        count = len(BANK_EFFECTS[self.bank])
        effect_gap = 13
        ew = (604 - effect_gap * (count - 1)) // count
        L["effects"] = [
            pygame.Rect(18 + i * (ew + effect_gap), 119, ew, 28)
            for i in range(count)
        ]
        L["variations"] = []
        if self.bank in VARIATION_NAMES_BY_BANK:
            variation_gap = 8
            vw = (604 - variation_gap * 3) // 4
            L["variations"] = [
                pygame.Rect(18 + i * (vw + variation_gap), 153, vw, 27)
                for i in range(4)
            ]
            pad_y, pad_h = 191, 164
            fader_y, fader_step, fader_h = 190, 42, 37
        else:
            pad_y, pad_h = 159, 196
            fader_y, fader_step, fader_h = 161, 51, 39
        L["pad"] = pygame.Rect(18, pad_y, 326, pad_h)
        fx = 360
        L["faders"] = [
            pygame.Rect(fx, fader_y + i * fader_step, 622 - fx, fader_h)
            for i in range(4)
        ]
        aw = (604 - 12 * 3) // 4
        L["actions"] = [pygame.Rect(18 + i * (aw + 12), 367, aw, 50) for i in range(4)]
        return L

    def loop_layout(self):
        L = {}
        gap = 10
        tw = (604 - gap * 3) // 4
        L["tabs"] = [pygame.Rect(18 + i * (tw + gap), 65, tw, 36) for i in range(4)]
        L["progress"] = pygame.Rect(18, 111, 604, 11)
        L["record"] = pygame.Rect(18, 134, 287, 144)
        L["play"] = pygame.Rect(320, 134, 143, 144)
        L["over"] = pygame.Rect(478, 134, 144, 144)
        mw = (604 - 13 * 5) // 6
        L["mods"] = [pygame.Rect(18 + i * (mw + 13), 292, mw, 58) for i in range(6)]
        L["output_record"] = pygame.Rect(18, 365, 188, 52)
        L["quant"] = pygame.Rect(218, 365, 105, 52)
        L["bars"] = pygame.Rect(335, 365, 105, 52)
        L["source"] = pygame.Rect(452, 365, 170, 52)
        L["mix_faders"] = [pygame.Rect(18, 116 + i * 48, 604, 40) for i in range(5)]
        aw = (604 - 12 * 3) // 4
        L["mix_actions"] = [pygame.Rect(18 + i * (aw + 12), 365, aw, 52)
                            for i in range(4)]
        return L

    def recording_layout(self):
        L = {"tabs": self.loop_layout()["tabs"]}
        L["rows"] = [pygame.Rect(18, 108 + i * 45, 604, 38) for i in range(5)]
        aw = (604 - 12 * 3) // 4
        L["actions"] = [pygame.Rect(18 + i * (aw + 12), 343, aw, 48)
                        for i in range(4)]
        L["status"] = pygame.Rect(18, 400, 604, 17)
        return L

    def edit_layout(self):
        L = {}
        L["tabs"] = [pygame.Rect(18, 61, 294, 34), pygame.Rect(328, 61, 294, 34)]
        flexes = [1.15] + [1.0] * 8 + [1.8, 1.8]
        total = sum(flexes)
        avail = 604 - 9 * (len(flexes) - 1)
        x = 18
        L["presets"] = []
        for fl in flexes:
            w = round(avail * fl / total)
            L["presets"].append(pygame.Rect(x, 101, w, 34))
            x += w + 9
        colw = (604 - 18) // 2
        L["params"] = []
        for i in range(8):
            col, row = i % 2, i // 2
            L["params"].append(pygame.Rect(18 + col * (colw + 18), 145 + row * 59, colw, 46))
        L["demo"] = pygame.Rect(18, 381, 150, 36)
        L["subdiv"] = pygame.Rect(196, 381, 104, 36)
        L["revstyle"] = pygame.Rect(308, 381, 104, 36)
        L["clk"] = pygame.Rect(420, 381, 100, 36)
        L["reference"] = pygame.Rect(530, 381, 92, 36)
        return L

    def project_layout(self):
        L = {"tabs": [pygame.Rect(18, 61, 294, 34), pygame.Rect(328, 61, 294, 34)]}
        L["rows"] = [pygame.Rect(18, 102 + i * 41, 604, 35) for i in range(5)]
        aw = (604 - 12 * 3) // 4
        L["actions"] = [
            pygame.Rect(18 + col * (aw + 12), 315 + row * 54, aw, 45)
            for row in range(2) for col in range(4)
        ]
        return L

    def project_keyboard_layout(self):
        L = {"field": pygame.Rect(18, 62, 604, 52)}
        key_width = (604 - 8 * 9) // 10
        L["keys"] = [
            pygame.Rect(18 + col * (key_width + 8), 121 + row * 58, key_width, 52)
            for row in range(3) for col in range(10)
        ]
        L["space"] = pygame.Rect(18, 302, 284, 60)
        L["back"] = pygame.Rect(314, 302, 92, 60)
        L["cancel"] = pygame.Rect(418, 302, 92, 60)
        L["ok"] = pygame.Rect(522, 302, 100, 60)
        return L

    def levels_layout(self):
        L = {}
        L["meters"] = pygame.Rect(18, 89, 604, 40)
        L["faders"] = [pygame.Rect(18, 137 + i * 72, 604, 50) for i in range(3)]
        bw, gap = 143, 10
        L["source"] = pygame.Rect(18, 375, bw, 42)
        L["loop"] = pygame.Rect(18 + bw + gap, 375, bw, 42)
        L["unity"] = pygame.Rect(18 + 2 * (bw + gap), 375, bw, 42)
        L["mute"] = pygame.Rect(18 + 3 * (bw + gap), 375, bw, 42)
        return L

    def mod_layout(self):
        L = {}
        gap = 8
        tw = (604 - gap * 3) // 4
        L["tabs"] = [pygame.Rect(18 + i * (tw + gap), 65, tw, 42) for i in range(4)]
        if self.motion_view == 0:
            L["sources"] = [pygame.Rect(18, 119 + i * 59, 124, 48) for i in range(4)]
            L["targets"] = [pygame.Rect(150, 119 + i * 59, 145, 48) for i in range(4)]
            L["depths"] = [pygame.Rect(305, 119 + i * 59, 317, 48) for i in range(4)]
            bw = (604 - gap * 2) // 3
            L["clocks"] = [pygame.Rect(18 + i * (bw + gap), 367, bw, 50) for i in range(3)]
        elif self.motion_view == 1:
            L["gesture_pad"] = pygame.Rect(18, 119, 430, 248)
            L["gesture_buttons"] = [pygame.Rect(462, 119 + i * 62, 160, 52) for i in range(4)]
            L["gesture_status"] = pygame.Rect(18, 379, 604, 38)
        elif self.motion_view == 2:
            L["capture_a"] = pygame.Rect(18, 123, 188, 62)
            L["capture_b"] = pygame.Rect(434, 123, 188, 62)
            L["endpoint_a"] = pygame.Rect(218, 123, 96, 62)
            L["endpoint_b"] = pygame.Rect(326, 123, 96, 62)
            L["morph"] = pygame.Rect(18, 213, 604, 62)
            L["expression"] = pygame.Rect(18, 300, 294, 54)
            L["clear_scenes"] = pygame.Rect(328, 300, 294, 54)
            L["scene_status"] = pygame.Rect(18, 374, 604, 43)
        else:
            L["midi_rows"] = [pygame.Rect(18, 115 + i * 51, 604, 44) for i in range(4)]
            L["midi_page"] = pygame.Rect(18, 325, 604, 39)
            action_gap = 8
            action_width = (604 - action_gap * 4) // 5
            L["midi_actions"] = [
                pygame.Rect(18 + i * (action_width + action_gap), 374, action_width, 43)
                for i in range(5)
            ]
        return L

    # ============ PAGES ======================================================
    def perform_page(self):
        L = self.perform_layout()
        mode = int(self.state["mode"]) % len(ENGINE_NAMES)
        identity = self.active_effect()
        color = BANK_COLORS[self.bank] if identity is not None else ENGINE_COLOR[mode]
        for i, r in enumerate(L["tabs"]):
            self.lamp(r, BANK_COLORS[i], "on" if self.bank == i else "off",
                      BANK_NAMES[i], 11 if i in (0, 3) else 13)
        for i, r in enumerate(L["effects"]):
            on = identity == (self.bank, i)
            self.lamp(r, BANK_COLORS[self.bank], "on" if on else "off",
                      BANK_EFFECTS[self.bank][i][0], 12, radius=5)
        if identity is not None and self.bank in VARIATION_NAMES_BY_BANK:
            effect = self.bank_effect[self.bank]
            selected = self.effect_variation[self.bank][effect]
            for i, r in enumerate(L["variations"]):
                self.lamp(r, BANK_COLORS[self.bank], "on" if selected == i else "off",
                          VARIATION_NAMES_BY_BANK[self.bank][effect][i], 10, radius=4)
        if mode == 0:
            chain = max(0, min(8, int(self.state["granule_chain"])))
            firing = self.is_flash("granule_hit")
            indicator_y = 185 if self.bank in VARIATION_NAMES_BY_BANK else 153
            for i in range(8):
                x = 28 + round(i * 306 / 7)
                active = i < chain
                pygame.draw.circle(self.screen, color if (active or firing) else (173, 158, 122),
                                   (x, indicator_y), 4 if (firing and i == chain % 8) else 2)
        elif mode in (1, 2, 4, 5):
            step = int(self.state["pattern_step"]) % 16
            indicator_y = 185 if self.bank in VARIATION_NAMES_BY_BANK else 153
            for i in range(16):
                x = 20 + round(i * 322 / 15)
                pygame.draw.circle(self.screen, color if i == step else (173, 158, 122),
                                   (x, indicator_y), 3 if i == step else 2)
        # XY pad
        xs, ys = self.performance_xy_spec()
        xprimary, yprimary = xs[1], ys[1]
        fx = self.normalized(xprimary[1], xprimary[2],
                             self.state[xprimary[0]], xprimary[3])
        fy = self.normalized(yprimary[1], yprimary[2],
                             self.state[yprimary[0]], yprimary[3])
        self.scope(L["pad"], color, fx, fy, xs[0], ys[0])
        for r, (k, label, lo, hi, c, unit, curve) in zip(L["faders"], PERFORM_SLIDERS):
            self.fader(r, c, self.state[k], lo, hi, label, unit, curve)
        # actions
        self.lamp(L["actions"][0], TEAL, "on" if self.state["freeze"] >= 0.5 else "off", "HOLD", 16, radius=7)
        capture = self.state.get("ambient_capture", 0.82) >= 0.01
        self.lamp(L["actions"][1], RED, "on" if capture else "off", "CAPTURE", 15,
                  radius=7, sublabel="LISTENING" if capture else "MEMORY LOCKED")
        wet_only = (self.state.get("source_monitor", 1) < 0.5
                    and self.state.get("loop_monitor", 1) < 0.5)
        self.lamp(L["actions"][2], BLUE, "on" if wet_only else "off", "WET ONLY", 13,
                  radius=7, sublabel="AMBIENT BUS")
        self.lamp(L["actions"][3], ORANGE,
                  "on" if self.is_flash("ambient_panic") else "off", "PANIC", 15,
                  radius=7, sublabel="CLEAR REGEN")

    def loop_keys(self, layer=None):
        if layer is None:
            layer = 1 if self.loop_view == 1 else 0
        if layer == 1:
            return {
                "name": "LAYER B", "stem": "layer2", "record": "layer2_record",
                "play": "layer2_play", "reverse": "layer2_reverse",
                "route": "layer2_route", "halfspeed": "layer2_halfspeed",
                "ms": "layer2_ms", "phase": "layer2_phase",
                "quantize": "layer2_quantize", "bars": "layer2_bars",
                "armed": "layer2_armed", "undo": "layer2_undo_valid",
                "overdub": "layer2_overdub_active",
            }
        return {
            "name": "LAYER A", "stem": "loop", "record": "loop_record",
            "play": "loop_play", "reverse": "loop_reverse", "route": "loop_route",
            "halfspeed": "loop_halfspeed", "ms": "loop_ms", "phase": "loop_phase",
            "quantize": "loop_quantize", "bars": "loop_bars", "armed": "loop_armed",
            "undo": "undo_valid", "overdub": "overdub_active",
        }

    def loop_phase(self, keys=None):
        keys = keys or self.loop_keys()
        if self.state[keys["record"]] >= 0.5:
            return max(0.0, min(1.0, self.state[keys["ms"]] / 60000.0))
        if self.state[keys["play"]] < 0.5:
            return 0.0
        return max(0.0, min(1.0, self.state[keys["phase"]]))

    def loop_mix_page(self, layout):
        specs = (
            ("layer_crossfade", "A  ·  LAYER CROSSFADE  ·  B", 0, 1, PURPLE, "%", "lin"),
            ("loop_gain", "LAYER A GAIN", 0, 2, TEAL, "x", "lin"),
            ("loop_pan", "LAYER A PAN", -1, 1, TEAL, "", "lin"),
            ("layer2_gain", "LAYER B GAIN", 0, 2, ORANGE, "x", "lin"),
            ("layer2_pan", "LAYER B PAN", -1, 1, ORANGE, "", "lin"),
        )
        for rect, spec in zip(layout["mix_faders"], specs):
            self.fader(rect, spec[4], self.state[spec[0]], spec[2], spec[3],
                       spec[1], spec[5], spec[6])
        printing = self.pending_layer_print is not None
        actions = (
            (TEAL, "on" if self.state["loop_mute"] >= 0.5 else "off", "MUTE A", "LAYER A"),
            (ORANGE, "on" if self.state["layer2_mute"] >= 0.5 else "off", "MUTE B", "LAYER B"),
            (PURPLE, "on" if printing else "off", "RESAMPLE", "A THROUGH FX → B"),
            (RED, "on" if printing else "off", "BOUNCE", "A + B → B"),
        )
        for rect, (color, state, label, sublabel) in zip(layout["mix_actions"], actions):
            self.lamp(rect, color, state, label, 12, radius=7, sublabel=sublabel,
                      pulse=printing and label in ("RESAMPLE", "BOUNCE"))

    def recording_library_page(self):
        if self.recording_name_mode:
            self.recording_keyboard_page()
            return
        L = self.recording_layout()
        page_count = max(1, math.ceil(len(self.recordings) / 4))
        self.recording_page_index %= page_count
        visible = self.recordings[
            self.recording_page_index * 4:self.recording_page_index * 4 + 4
        ]
        selected = self.selected_recording()
        for index, rect in enumerate(L["rows"][:4]):
            if index >= len(visible):
                self.lamp(rect, GREEN, "dead", "EMPTY", 12, radius=5)
                continue
            recording = visible[index]
            chosen = selected is not None and recording["path"] == selected["path"]
            playing = self.preview_path == recording["path"]
            sublabel = (f"{self.recording_duration(recording['duration'])} · "
                        f"{recording['bit_depth']}-BIT {recording['channels']}CH · "
                        f"{recording['date']}")
            self.lamp(rect, ORANGE if playing else TEAL,
                      "on" if (chosen or playing) else "off", recording["name"],
                      12, radius=5, sublabel=sublabel)
        self.lamp(L["rows"][4], BLUE, "on" if page_count > 1 else "dead",
                  f"PAGE {self.recording_page_index + 1} / {page_count}", 12,
                  radius=5, sublabel=f"{len(self.recordings)} RECORDINGS · TAP TO ADVANCE")
        previewing = self.state.get("previewing", 0.0) >= 0.5
        confirm = time.monotonic() < self.recording_delete_confirm_until
        locked = self.state.get("output_recording", 0.0) >= 0.5
        actions = (
            (GREEN, "STOP" if previewing else "PREVIEW", "FINAL OUTPUT"),
            (PURPLE, "RENAME", "TOUCH KEYBOARD"),
            (RED, "CONFIRM" if confirm else "DELETE", "MOVE TO TRASH"),
            (BLUE, "REFRESH", "RESCAN FILES"),
        )
        for rect, (color, label, sublabel) in zip(L["actions"], actions):
            state = "dead" if locked and label not in ("STOP", "REFRESH") else (
                "on" if (label == "STOP" or label == "CONFIRM") else "off"
            )
            self.lamp(rect, color, state, label, 11, radius=6, sublabel=sublabel)
        try:
            storage = self.recording_library.storage()
            storage_text = f"FREE {self.recording_size(storage['free'])}"
        except OSError:
            storage_text = "STORAGE UNAVAILABLE"
        message = self.recording_message or storage_text
        self.text(message[:52], L["status"].center, "mono", 10,
                  RED if "FAILED" in message or "UNAVAILABLE" in message else SECONDARY,
                  "center")

    def recording_keyboard_page(self):
        L = self.project_keyboard_layout()
        self.text("RECORDING NAME", (18, 60), "bold", 11, MUTED)
        self.led((self.recording_name_text or "_")[-38:], L["field"].center, 15, "center")
        characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
        for rect, character in zip(L["keys"], characters):
            self.lamp(rect, TEAL if character.isalpha() else BLUE, "off", character,
                      15, radius=6)
        self.lamp(L["space"], PURPLE, "off", "HYPHEN", 13, radius=7)
        self.lamp(L["back"], ORANGE, "off", "DEL", 14, radius=7)
        self.lamp(L["cancel"], RED, "off", "CANCEL", 12, radius=7)
        self.lamp(L["ok"], GREEN, "on", "OK", 15, radius=7)

    def loop_page(self):
        L = self.loop_layout()
        if self.recording_name_mode:
            self.recording_keyboard_page()
            return
        for index, rect in enumerate(L["tabs"]):
            colors = (TEAL, ORANGE, PURPLE, RED)
            self.lamp(rect, colors[index], "on" if self.loop_view == index else "off",
                      ("LAYER A", "LAYER B", "MIX / PRINT", "RECORDINGS")[index],
                      11 if index >= 2 else 13, radius=6)
        if self.loop_view == 3:
            self.recording_library_page()
            return
        if self.loop_view == 2:
            self.loop_mix_page(L)
            return
        keys = self.loop_keys()
        rec = self.state[keys["record"]] >= 0.5
        armed = self.state[keys["armed"]] >= 0.5
        playing = self.state[keys["play"]] >= 0.5 and not rec
        secs = self.state[keys["ms"]] / 1000.0
        self.text(f"{secs:05.1f} SEC", (614, 116), "mono", 10,
                  ORANGE if self.loop_view else TEAL, "midright")
        # progress
        pr = L["progress"]
        pygame.draw.rect(self.screen, (199, 180, 136), pr, border_radius=4)
        pygame.draw.rect(self.screen, (43, 41, 36), pr.inflate(3, 3), 2, border_radius=5)
        frac = self.loop_phase(keys)
        if frac > 0:
            c = RED if rec else GREEN
            fw = max(4, round(pr.width * frac))
            self.screen.blit(self.rounded_grad(fw, pr.height, [(0.0, shade(c, 0.30)), (0.58, c), (1.0, shade(c, -0.16))], 4), pr.topleft)
        # transport
        record_label = "STOP" if rec else ("ARMED" if armed else "RECORD")
        self.lamp(L["record"], RED, "on" if (rec or armed) else "off", record_label,
                  24, radius=9, sublabel="MAX 60 SECONDS", pulse=(rec or armed))
        self.lamp(L["play"], GREEN, "on" if playing else "off", "PLAY", 21, radius=9)
        self.lamp(L["over"], ORANGE, "on" if self.state[keys["overdub"]] >= 0.5 else "off", "OVERDUB", 17, radius=9)
        # mods
        undo_dead = self.state[keys["undo"]] < 0.5
        route = self.state[keys["route"]] >= 0.5
        defs = [
            (BLUE, "dead" if undo_dead else "off", "UNDO"),
            (PURPLE, "on" if self.state[keys["reverse"]] >= 0.5 else "off", "REVERSE"),
            (TEAL, "on" if route else "off", "POST FX" if route else "PRE FX"),
            (GOLD, "off", "CLEAR"),
            (BLUE, "on" if self.state[keys["halfspeed"]] >= 0.5 else "off", "1/2 SPEED"),
            (ORANGE, "on" if self.is_flash("fade") else "off", "FADE"),
        ]
        for r, (c, st, label) in zip(L["mods"], defs):
            self.lamp(r, c, st, label, 13, radius=6)
            if label == "CLEAR" and self.clear_progress > 0:
                bar = pygame.Rect(r.x + 8, r.bottom - 10, r.width - 16, 4)
                pygame.draw.rect(self.screen, (60, 50, 30), bar)
                bar.width = round(bar.width * self.clear_progress)
                pygame.draw.rect(self.screen, GOLD, bar)
        qidx = min(range(len(LOOP_QUANTIZE)),
                   key=lambda i: abs(LOOP_QUANTIZE[i][1] - self.state[keys["quantize"]]))
        bidx = min(range(len(LOOP_BARS)),
                   key=lambda i: abs(LOOP_BARS[i][1] - self.state[keys["bars"]]))
        self.lamp(L["quant"], TEAL, "on" if qidx else "off", LOOP_QUANTIZE[qidx][0],
                  14, radius=7, sublabel="START / STOP")
        self.lamp(L["bars"], PURPLE, "on" if bidx else "off", LOOP_BARS[bidx][0],
                  14, radius=7, sublabel="AUTO LENGTH")
        output_recording = self.state.get("output_recording", 0) >= 0.5
        if output_recording:
            output_label = "STOP OUTPUT"
            output_sub = f"{self.output_record_time()} · WRITING WAV"
            output_state = "on"
        elif self.record_error_text:
            output_label = "REC FAILED"
            output_sub = self.record_error_text[:32]
            output_state = "on"
        else:
            output_label = "REC OUTPUT"
            output_sub = "FINAL 24-BIT STEREO WAV"
            output_state = "off"
        self.lamp(L["output_record"], RED, output_state, output_label, 14,
                  radius=7, sublabel=output_sub, pulse=output_recording)
        source = round(self.state["layer2_source"]) % len(LAYER_SOURCES)
        source_label = LAYER_SOURCES[source] if self.loop_view else "A ROUTING"
        self.lamp(L["source"], PURPLE, "on" if self.loop_view else "off", source_label,
                  11, radius=7, sublabel="RECORD SOURCE" if self.loop_view else "PRE / POST ABOVE")

    def edit_page(self):
        L = self.edit_layout()
        if self.project_name_mode is not None:
            self.project_keyboard_page()
            return
        for index, rect in enumerate(L["tabs"]):
            self.lamp(rect, (PURPLE, TEAL)[index], "on" if self.edit_view == index else "off",
                      ("EFFECT PRESETS", "PROJECTS")[index], 13, radius=6)
        if self.edit_view == 1:
            self.project_page()
            return
        bank = self.preset_bank
        slot = int(self.state["preset_slot"])
        prefix = "REF" if self.reference_mode else f"#{slot + 1}"
        self.text(f"{prefix}  {PRESET_NAMES[slot % len(PRESET_NAMES)]}",
                  (622, 64), "mono", 11, PURPLE, "midright")
        for i, r in enumerate(L["presets"]):
            if i == 0:
                if self.reference_mode:
                    self.lamp(r, PURPLE, "on", "REF", 13, sublabel="1-4")
                else:
                    self.lamp(r, PURPLE, "off", "A/B", 15, sublabel="9-16" if bank else "1-8")
            elif 1 <= i <= 8:
                s = bank * 8 + (i - 1)
                if self.reference_mode:
                    self.lamp(r, GREEN, "on" if slot == i - 1 else
                              ("off" if i <= REFERENCE_PRESET_COUNT else "dead"), str(i), 15)
                else:
                    self.lamp(r, GREEN, "on" if slot == s else "off", str(s + 1), 15)
            elif i == 9:
                flash = "reference_recall" if self.reference_mode else "preset_recall"
                self.lamp(r, GREEN, "on" if self.is_flash(flash) else "off",
                          "AUDITION" if self.reference_mode else "LOAD", 12 if self.reference_mode else 15)
            else:
                busy = self.state["persistence_busy"] >= 0.5
                if self.reference_mode:
                    self.lamp(r, ORANGE, "dead", "LOCKED", 12, sublabel="READ ONLY")
                else:
                    self.lamp(r, ORANGE, "on" if (busy or self.is_flash("preset_save")) else "off",
                              "WRITING" if busy else "SAVE", 12 if busy else 15)
        for r, (k, label, lo, hi, c, unit, curve) in zip(L["params"], EDIT_SLIDERS):
            self.fader(r, c, self.state[k], lo, hi, label, unit, curve)
        self.lamp(L["demo"], GREEN, "on" if self.state["demo"] >= 0.5 else "off", "DEMO INPUT", 14, radius=8)
        self.lamp(L["subdiv"], GOLD, "on", SUBDIVISIONS[self.subdiv][0], 15, radius=8, sublabel="SYNC")
        self.lamp(L["revstyle"], PURPLE, "on", REVERB_STYLES[self.revstyle][0], 14, radius=8, sublabel="VERB")
        self.lamp(L["clk"], BLUE, "on" if self.state["midiclock"] >= 0.5 else "off", "MIDI CLK", 13, radius=8)
        self.lamp(L["reference"], RED, "on" if self.reference_mode else "off",
                  "REFERENCE", 10, radius=8, sublabel="READ ONLY")

    def project_page(self):
        L = self.project_layout()
        for index, rect in enumerate(L["tabs"]):
            self.lamp(rect, (PURPLE, TEAL)[index], "on" if self.edit_view == index else "off",
                      ("EFFECT PRESETS", "PROJECTS")[index], 13, radius=6)
        page_count = max(1, math.ceil(len(self.projects) / 4))
        self.project_page_index %= page_count
        visible = self.projects[self.project_page_index * 4:self.project_page_index * 4 + 4]
        selected = self.selected_project()
        for index, rect in enumerate(L["rows"][:4]):
            if index >= len(visible):
                self.lamp(rect, GREEN, "dead", "EMPTY", 12, radius=5)
                continue
            project = visible[index]
            active = project["id"] == self.current_project_id
            chosen = selected is not None and project["id"] == selected["id"]
            sublabel = ("ACTIVE · " if active else "") + project.get("updated", "")[:10]
            self.lamp(rect, TEAL, "on" if chosen else "off", project["name"], 13,
                      radius=5, sublabel=sublabel)
        self.lamp(L["rows"][4], BLUE, "on" if page_count > 1 else "dead",
                  f"PAGE {self.project_page_index + 1} / {page_count}", 12, radius=5,
                  sublabel=f"{len(self.projects)} PROJECTS · TAP TO ADVANCE")
        confirm = time.monotonic() < self.project_delete_confirm_until
        actions = (
            (GREEN, "NEW", "NAME + CAPTURE"),
            (TEAL, "LOAD", "RESTORE SESSION"),
            (ORANGE, "SAVE", "UPDATE ACTIVE"),
            (PURPLE, "RENAME", "TOUCH KEYBOARD"),
            (BLUE, "DUPLICATE", "SAFE COPY"),
            (GREEN, "EXPORT", ".PCOSM ARCHIVE"),
            (TEAL, "IMPORT", "LATEST ARCHIVE"),
            (RED, "CONFIRM" if confirm else "DELETE", "MOVE TO TRASH"),
        )
        for rect, (color, label, sublabel) in zip(L["actions"], actions):
            self.lamp(rect, color, "on" if (confirm and label == "CONFIRM") else "off",
                      label, 11, radius=6, sublabel=sublabel)
        message = self.project_message or (
            selected["name"] if selected is not None else "CREATE A PROJECT TO CAPTURE THIS SESSION"
        )
        self.text(message[:46], (320, 306), "mono", 10,
                  RED if self.is_flash("project_error") else SECONDARY, "center")

    def project_keyboard_page(self):
        L = self.project_keyboard_layout()
        self.text("PROJECT NAME", (18, 60), "bold", 11, MUTED)
        self.led((self.project_name_text or "_")[-38:], L["field"].center, 15, "center")
        characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
        for rect, character in zip(L["keys"], characters):
            self.lamp(rect, TEAL if character.isalpha() else BLUE, "off", character,
                      15, radius=6)
        self.lamp(L["space"], PURPLE, "off", "SPACE", 14, radius=7)
        self.lamp(L["back"], ORANGE, "off", "DEL", 14, radius=7)
        self.lamp(L["cancel"], RED, "off", "CANCEL", 12, radius=7)
        self.lamp(L["ok"], GREEN, "on", "OK", 15, radius=7)

    def levels_page(self):
        L = self.levels_layout()
        self.text("LEVELS", (18, 75), "display", 21, (42, 34, 24),
                  "midleft", (255, 255, 255))
        peak = self.peak_hold["in"]
        if peak > -3:
            guide, guide_color = "HOT — LOWER INPUT", RED
        elif peak >= -18:
            guide, guide_color = "CALIBRATION GOOD", GREEN
        else:
            guide, guide_color = "LOW — RAISE INPUT", ORANGE
        self.text(guide, (622, 75), "mono", 11, guide_color, "midright")
        groups = (
            ("IN", self.state["inmeter_l"], self.state["inmeter_r"],
             self.peak_hold["in"], 18, TEAL),
            ("OUT", self.state["outmeter_l"], self.state["outmeter_r"],
             self.peak_hold["out"], 326, GREEN),
        )
        for label, left, right, held, x, color in groups:
            self.text(label, (x, 108), "bold", 10, SECONDARY, "midleft")
            self.meter(pygame.Rect(x + 31, 94, 174, 9), left, shade(color, 0.2), color)
            self.meter(pygame.Rect(x + 31, 111, 174, 9), right, shade(color, 0.2), color)
            self.text("L", (x + 25, 98), "mono", 8, MUTED, "midright")
            self.text("R", (x + 25, 115), "mono", 8, MUTED, "midright")
            self.led(f"PK {held:05.1f}", (x + 292, 107), 10, "midright")
        for r, spec in zip(L["faders"], LEVEL_SLIDERS):
            self.fader(r, spec[4], self.state[spec[0]], spec[2], spec[3],
                       spec[1], spec[5], spec[6])
        source_muted = self.state["source_monitor"] < 0.5
        loop_muted = self.state["loop_monitor"] < 0.5
        self.lamp(L["source"], RED, "on" if source_muted else "off", "DRY INPUT", 12,
                  radius=7, sublabel="MUTED" if source_muted else "MONITOR")
        self.lamp(L["loop"], RED, "on" if loop_muted else "off", "DIRECT LOOP", 11,
                  radius=7, sublabel="MUTED" if loop_muted else "MONITOR")
        self.lamp(L["unity"], GOLD, "on" if self.state["bypass"] >= 0.5 else "off",
                  "BYPASS", 14, radius=7, sublabel="BUFFERED TAIL")
        muted = self.state["master_volume"] <= 0.001
        self.lamp(L["mute"], RED, "on" if muted else "off",
                  "UNMUTE" if muted else "MASTER MUTE", 13, radius=7)

    def mod_page(self):
        L = self.mod_layout()
        self.motion.constrain_targets(self.available_motion_targets())
        for index, (rect, label) in enumerate(zip(
                L["tabs"], ("ROUTES", "GESTURE", "SCENES", "MIDI"))):
            self.lamp(rect, (TEAL, PURPLE, ORANGE, BLUE)[index],
                      "on" if self.motion_view == index else "off", label, 14, radius=7)

        if self.motion_view == 0:
            for index, route in enumerate(self.motion.routes):
                source = ROUTE_SOURCES[route["source"]]
                target = ROUTE_TARGETS[route["target"]]
                enabled = route["source"] != 0 and abs(route["depth"]) >= 0.005
                self.lamp(L["sources"][index], TEAL, "on" if enabled else "off",
                          source, 11, radius=6, sublabel=f"SOURCE {index + 1}")
                self.lamp(L["targets"][index], PURPLE, "on" if enabled else "off",
                          target, 11, radius=6, sublabel="DESTINATION")
                self.fader(L["depths"][index], ORANGE, route["depth"], -1, 1,
                           "DEPTH", "", "lin")
            clocks = (
                (f"LFO 1 · {LFO_DIVISIONS[self.motion.lfo_divisions[0]][0]}", "SINE"),
                (f"LFO 2 · {LFO_DIVISIONS[self.motion.lfo_divisions[1]][0]}", "TRIANGLE"),
                (f"RANDOM · {RANDOM_DIVISIONS[self.motion.random_division][0]}", "SAMPLE + HOLD"),
            )
            for rect, (label, sublabel) in zip(L["clocks"], clocks):
                self.lamp(rect, GOLD, "off", label, 11, radius=7, sublabel=sublabel)

        elif self.motion_view == 1:
            pad = L["gesture_pad"]
            pygame.draw.rect(self.screen, (24, 39, 29), pad, border_radius=9)
            for fraction in (0.25, 0.5, 0.75):
                x = pad.x + round(pad.width * fraction)
                y = pad.y + round(pad.height * fraction)
                pygame.draw.line(self.screen, (54, 82, 59), (x, pad.y), (x, pad.bottom), 1)
                pygame.draw.line(self.screen, (54, 82, 59), (pad.x, y), (pad.right, y), 1)
            pygame.draw.rect(self.screen, (22, 20, 15), pad, 2, border_radius=9)
            self.text("ACTIVITY", (pad.x + 10, pad.y + 9), "bold", 10, PHOSPHOR)
            self.text("SHAPE →", (pad.x + 10, pad.bottom - 9), "bold", 10,
                      PHOSPHOR, "bottomleft")
            points = self.motion.gesture
            if len(points) >= 2:
                path = [
                    (pad.x + round(point[1] * pad.width),
                     pad.bottom - round(point[2] * pad.height))
                    for point in points
                ]
                pygame.draw.lines(self.screen, PURPLE, False, path, 3)
            current = self.motion.gesture_value(time.monotonic())
            if current is not None:
                position = (pad.x + round(current[0] * pad.width),
                            pad.bottom - round(current[1] * pad.height))
                pygame.draw.circle(self.screen, (255, 255, 255), position, 10, 2)
                pygame.draw.circle(self.screen, TEAL, position, 6)
            armed = self.motion.gesture_armed or self.motion.gesture_recording
            labels = (
                ("RECORDING" if self.motion.gesture_recording else
                 ("DRAW NOW" if self.motion.gesture_armed else "ARM RECORD"), RED, armed),
                ("PAUSE" if self.motion.gesture_playing else "PLAY", GREEN,
                 self.motion.gesture_playing),
                ("CLEAR", GOLD, False),
                ("RESTART", BLUE, False),
            )
            for rect, (label, color, on) in zip(L["gesture_buttons"], labels):
                self.lamp(rect, color, "on" if on else "off", label, 12, radius=7)
            status = (f"{self.motion.gesture_duration:04.1f} SEC · {len(points)} POINTS · "
                      f"{'LOOPING' if self.motion.gesture_playing else 'STOPPED'}")
            self.led(status, L["gesture_status"].center, 12, "center")

        elif self.motion_view == 2:
            has_a = self.motion.scenes["A"] is not None
            has_b = self.motion.scenes["B"] is not None
            self.lamp(L["capture_a"], TEAL, "on" if has_a else "off", "CAPTURE A", 15,
                      radius=8, sublabel="FULL EFFECT STATE")
            self.lamp(L["capture_b"], ORANGE, "on" if has_b else "off", "CAPTURE B", 15,
                      radius=8, sublabel="FULL EFFECT STATE")
            self.lamp(L["endpoint_a"], TEAL, "on" if self.motion.morph <= 0.001 else "off",
                      "A", 22, radius=8)
            self.lamp(L["endpoint_b"], ORANGE, "on" if self.motion.morph >= 0.999 else "off",
                      "B", 22, radius=8)
            self.fader(L["morph"], PURPLE, self.motion.morph, 0, 1,
                       "SCENE MORPH", "%", "lin")
            expression = EXPRESSION_TARGETS[self.motion.expression_target]
            self.lamp(L["expression"], BLUE,
                      "on" if self.motion.expression_target else "off",
                      f"EXPRESSION · {expression}", 12, radius=8,
                      sublabel=f"CC11 {round(self.motion.expression_value * 100)}%")
            self.lamp(L["clear_scenes"], RED, "off", "CLEAR SCENES", 13,
                      radius=8, sublabel="KEEP ROUTES + GESTURE")
            ready = has_a and has_b
            status = "MORPH READY · ALGORITHM SWITCH AT CENTER" if ready else "CAPTURE A AND B"
            self.led(status, L["scene_status"].center, 12, "center")

        else:
            page_size = 4
            destinations = self.available_midi_destinations()
            page_count = max(1, math.ceil(len(destinations) / page_size))
            self.midi_page_index %= page_count
            start = self.midi_page_index * page_size
            visible = destinations[start:start + page_size]
            type_colors = {"continuous": TEAL, "toggle": ORANGE,
                           "action": RED, "ui_action": PURPLE}
            for offset, (rect, destination) in enumerate(zip(L["midi_rows"], visible)):
                index = start + offset
                key, label, target_type, _low, _high = destination
                mapping = self.midi.mapping_for(key)
                selected = index == self.midi_target_index
                if mapping:
                    source = (f"CC {mapping['number']}" if mapping["event_type"] == "cc"
                              else f"NOTE {mapping['number']}")
                    channel = "OMNI" if mapping["channel"] == 0 else f"CH {mapping['channel']}"
                    low = round(mapping["low"] * 100)
                    high = round(mapping["high"] * 100)
                    flags = " · INV" if mapping["invert"] else ""
                    detail = (f"{source} · {channel} · {mapping['mode'].upper()} · "
                              f"{low}–{high}%{flags}")
                else:
                    detail = f"{target_type.upper()} · TAP LEARN THEN MOVE CONTROL"
                self.lamp(rect, type_colors[target_type], "on" if selected else "off",
                          label, 11, radius=6, sublabel=detail)

            armed = self.midi.armed_target == self.selected_midi_target()
            selected_mapping = self.midi.mapping_for(self.selected_midi_target())
            selected_conflict = any(
                self.selected_midi_target() in targets
                for targets in self.midi.conflicts().values()
            )
            activity = time.monotonic() - self.midi_last_activity < 1.2
            page_label = (f"PAGE {self.midi_page_index + 1}/{page_count} · "
                          f"{self.midi_message}")
            self.lamp(L["midi_page"], GREEN if activity else GOLD,
                      "on" if activity else "off", page_label[:58], 10, radius=6,
                      sublabel="TAP FOR NEXT TARGET PAGE")
            labels = (
                ("LISTENING" if armed else "LEARN", RED, armed),
                ("MODE", BLUE, False),
                ("RANGE", TEAL, False),
                ("INVERT", ORANGE, bool(selected_mapping and selected_mapping["invert"])),
                ("RESOLVE" if selected_conflict else "CLEAR", PURPLE, selected_conflict),
            )
            for rect, (label, color, on) in zip(L["midi_actions"], labels):
                self.lamp(rect, color, "on" if on else "off", label, 10, radius=6)

    def draw(self):
        self.screen.blit(self.faceplate, (0, 0))
        route = self.router.current
        # Compatibility harnesses and older integrations still assign ``page``
        # directly.  Honour that explicit legacy state until they migrate.
        if self._legacy_page_override:
            self.header()
            if self.page == 0:
                self.perform_page()
            elif self.page == 1:
                self.loop_page()
            elif self.page == 2:
                self.edit_page()
            elif self.page == 3:
                self.mod_page()
            else:
                self.levels_page()
            self.footer()
            self.screen.blit(self.overlay, (0, 0))
            pygame.display.flip()
            return
        if route in ROOT_ROUTES or route in MOTION_ROUTES[1:]:
            self.header_v2()
            if route == "play":
                self.play_page_v2()
            elif route == "loop":
                self.loop_page_v2()
            elif route in MOTION_ROUTES:
                self.motion_page_v2()
            else:
                self.mix_page_v2()
            self.footer_v2()
        elif route == "sound_home":
            self.sound_home_page_v2()
        elif route in SOUND_ROUTES[1:]:
            self.sound_browser_page_v2()
        elif route == "factory_sounds":
            self.factory_sounds_page_v2()
        elif route == "legacy_sounds":
            self.legacy_sounds_page_v2()
        elif route == "advanced_sound":
            self.advanced_sound_page_v2()
        elif route == "advanced_tools":
            self.advanced_tools_page_v2()
        elif route == "arp_pattern":
            self.arp_pattern_page_v2()
        elif route == "arp_step":
            self.arp_step_page_v2()
        elif route == "arp_notes":
            self.arp_notes_page_v2()
        elif route == "seq_pattern":
            self.seq_pattern_page_v2()
        elif route == "seq_step":
            self.seq_step_page_v2()
        elif route == "step_mask":
            self.step_mask_page_v2()
        elif route == "loop_tools":
            self.loop_tools_page_v2()
        elif route in ("source_detail", "fx_detail", "layer_a_detail",
                       "layer_b_detail", "master_detail"):
            self.mix_detail_page_v2()
        elif route == "menu":
            self.menu_page_v2()
        elif route == "library":
            self.library_page_v2()
        elif route == "projects":
            self.projects_page_v2()
        elif route == "project_actions":
            self.project_actions_page_v2()
        elif route == "project_name":
            self.project_name_page_v2()
        elif route == "recordings":
            self.recordings_page_v2()
        elif route == "recording_name":
            self.recording_name_page_v2()
        elif route == "reference":
            self.reference_page_v2()
        elif route == "reference_review":
            self.reference_review_page_v2()
        elif route == "midi_setup":
            self.midi_page_v2()
        elif route == "audio_setup":
            self.audio_setup_page_v2()
        elif route == "help":
            self.help_page_v2()
        elif route == "exit_confirm":
            self.exit_page_v2()
        self.screen.blit(self.overlay, (0, 0))
        pygame.display.flip()

    # ============ INPUT ======================================================
    def _fader_value(self, rect, spec, x):
        k, label, lo, hi, c, unit, curve = spec
        amount = max(0.0, min(1.0, (x - rect.x) / rect.width))
        value = self.denormalized(lo, hi, amount, curve)
        if k in ("bpm", "pitch", "tone", "arp_length", "arp_octaves",
                 "arp_scale", "arp_direction", "ambient_capture_policy",
                 "ambient_voice_count", "ambient_pitch_set",
                 "ambient_pitch_range"):
            value = round(value)
        if k.startswith("ambient_"):
            self.set_performance_value(k, value)
        else:
            self.set_value(k, value)

    def update_xy(self, pos):
        L = self.perform_layout()
        pad = L["pad"]
        xa = max(0.0, min(1.0, (pos[0] - pad.x) / pad.width))
        ya = max(0.0, min(1.0, 1 - (pos[1] - pad.y) / pad.height))
        motion = getattr(self, "motion", None)
        if motion is not None and motion.gesture_recording:
            motion.append_gesture(time.monotonic(), xa, ya)
        PocketcosmUI.apply_xy_amounts(self, xa, ya)

    def update_xy_v2(self, pad, pos):
        xa = max(0.0, min(1.0, (pos[0] - pad.x) / pad.width))
        ya = max(0.0, min(1.0, 1 - (pos[1] - pad.y) / pad.height))
        if self.motion.gesture_recording:
            self.motion.append_gesture(time.monotonic(), xa, ya)
        self.apply_xy_amounts(xa, ya)

    def set_root_route(self, route):
        self.router.replace_root(route)
        self._page = {"play": 0, "loop": 1, "motion": 3, "mix": 4}[route]
        self._legacy_page_override = False

    def name_keyboard_pointer_v2(self, pos, recording=False):
        """Handle the shared naming keyboard without falling through to legacy pages."""
        if browser_header_controls()[0].contains(pos):
            if recording:
                self.recording_name_mode = False
            else:
                self.project_name_mode = None
            self.router.back()
            return True

        layout = self.project_keyboard_layout()
        characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
        text_attr = "recording_name_text" if recording else "project_name_text"
        limit = 64 if recording else 48
        value = getattr(self, text_attr)
        for rect, character in zip(layout["keys"], characters):
            if rect.collidepoint(pos):
                if len(value) < limit:
                    setattr(self, text_attr, value + character)
                return True
        if layout["space"].collidepoint(pos):
            separator = "-" if recording else " "
            if value and len(value) < limit and not value.endswith(separator):
                setattr(self, text_attr, value + separator)
            return True
        if layout["back"].collidepoint(pos):
            setattr(self, text_attr, value[:-1])
            return True
        if layout["cancel"].collidepoint(pos):
            if recording:
                self.recording_name_mode = False
            else:
                self.project_name_mode = None
            self.router.back()
            return True
        if layout["ok"].collidepoint(pos):
            if recording:
                self.finish_recording_name()
            else:
                self.finish_project_name()
            self.router.back()
            return True
        return False

    def pointer_down_v2(self, pos):
        """Handle the new shell and migrated routes; return True when consumed."""
        route = self.router.current
        now = time.monotonic()

        if route in ROOT_ROUTES or route in MOTION_ROUTES[1:]:
            shell = controls_at(shell_controls(), pos)
            if shell is not None:
                if shell.key == "menu":
                    self.router.push("menu")
                elif shell.payload in ROOT_ROUTES:
                    self.set_root_route(shell.payload)
                return True

        if route == "play":
            control = controls_at(play_controls(), pos)
            if control is None:
                return False
            if control.key == "sound_previous":
                self.cycle_canonical_sound(-1)
            elif control.key == "sound_next":
                self.cycle_canonical_sound(1)
            elif control.key == "sound":
                self.router.push("sound_home")
            elif control.key == "xy":
                pad = self.control_rect(control)
                if self.motion.gesture_armed:
                    xa = max(0.0, min(1.0, (pos[0] - pad.x) / pad.width))
                    ya = max(0.0, min(1.0, 1 - (pos[1] - pad.y) / pad.height))
                    self.motion.start_gesture(now, xa, ya)
                self.drag = ("xy_v2", pad, None)
                self.update_xy_v2(pad, pos)
            elif control.key.startswith("macro_"):
                spec = PERFORM_SLIDERS[int(control.payload)]
                rect = self.control_rect(control)
                self.drag = ("fader", rect, spec)
                self._fader_value(rect, spec, pos[0])
            elif control.key == "play_action_0":
                self.toggle("freeze")
            elif control.key == "play_action_1":
                self.toggle_ambient_capture()
            elif control.key == "play_action_2":
                self.toggle_wet_only()
            elif control.key == "play_action_3":
                self.action("ambient_panic")
                self.flash("ambient_panic")
            return True

        if route == "loop":
            layer = 1 if self.loop_layer == "b" else 0
            control = controls_at(loop_controls(layer), pos)
            if control is None:
                return False
            if control.key == "loop_layer_a":
                self.loop_layer = "a"
            elif control.key == "loop_layer_b":
                self.loop_layer = "b"
            else:
                keys = self.loop_keys(layer)
                prefix = "layer2_" if layer == 1 else ""
                if control.key == "loop_record":
                    self.action(f"{prefix}record_request")
                elif control.key == "loop_play":
                    self.toggle(keys["play"])
                elif control.key == "loop_overdub":
                    self.action(f"{prefix}overdub_request")
                elif control.key == "loop_quick_0" and self.state[keys["undo"]] >= 0.5:
                    self.action(f"{prefix}undo")
                elif control.key == "loop_quick_1":
                    self.toggle(keys["reverse"])
                elif control.key == "loop_quick_2":
                    self.toggle(keys["route"])
                elif control.key == "loop_quick_3":
                    self.toggle(keys["halfspeed"])
                elif control.key == "loop_quick_4":
                    self.router.push("loop_tools")
                elif control.key == "loop_source_only":
                    self.toggle_loop_source_only()
            return True

        if route in MOTION_ROUTES:
            view = MOTION_ROUTES.index(route)
            controls = {control.key: control for control in motion_controls(view)}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key.startswith("motion_tab_"):
                target = MOTION_ROUTES[int(control.payload)]
                self.router.return_to_root()
                if target != "motion":
                    self.router.push(target)
                return True
            if view == 0:
                if control.key.startswith("motion_source_"):
                    self.motion.cycle_route_source(int(control.payload))
                elif control.key.startswith("motion_target_"):
                    self.motion.cycle_route_target(
                        int(control.payload), self.available_motion_targets()
                    )
                elif control.key.startswith("motion_depth_"):
                    rect = self.control_rect(control)
                    self.drag = ("motion_depth", rect, int(control.payload))
                    self.update_motion_depth(rect, int(control.payload), pos[0])
                elif control.key.startswith("motion_clock_"):
                    index = int(control.payload)
                    if index < 2:
                        self.motion.cycle_lfo_division(index)
                    else:
                        self.motion.cycle_random_division()
                self.mark_motion_dirty()
            elif view == 1:
                if control.key == "gesture_pad":
                    pad = self.control_rect(control)
                    xa = max(0.0, min(1.0, (pos[0] - pad.x) / pad.width))
                    ya = max(0.0, min(1.0, 1 - (pos[1] - pad.y) / pad.height))
                    if self.motion.gesture_armed:
                        self.motion.start_gesture(now, xa, ya)
                    self.drag = ("gesture", pad, None)
                    self.update_gesture_pad(pad, pos)
                elif control.key == "gesture_action_0":
                    self.motion.arm_gesture()
                elif control.key == "gesture_action_1" and self.motion.gesture:
                    self.motion.gesture_playing = not self.motion.gesture_playing
                    self.motion._phase_origin = now
                    self.mark_motion_dirty()
                elif control.key == "gesture_action_2":
                    self.motion.clear_gesture()
                    self.mark_motion_dirty()
                elif control.key == "gesture_action_3":
                    self.motion._phase_origin = now
            else:
                if control.key == "scene_capture_a":
                    self.capture_motion_scene("A")
                elif control.key == "scene_capture_b":
                    self.capture_motion_scene("B")
                elif control.key == "scene_endpoint_a":
                    self.motion.morph = 0.0
                    self.mark_motion_dirty()
                elif control.key == "scene_endpoint_b":
                    self.motion.morph = 1.0
                    self.mark_motion_dirty()
                elif control.key == "scene_morph":
                    rect = self.control_rect(control)
                    self.drag = ("scene_morph", rect, None)
                    self.update_scene_morph(rect, pos[0])
                elif control.key == "scene_expression":
                    self.motion.cycle_expression_target(self.available_motion_targets())
                    self.mark_motion_dirty()
                elif control.key == "scene_clear":
                    self.motion.scenes = {"A": None, "B": None}
                    self.motion.morph = 0.0
                    self.motion_discrete = None
                    self.mark_motion_dirty()
            return True

        if route == "loop_tools":
            layer = 1 if self.loop_layer == "b" else 0
            controls = {control.key: control for control in loop_tool_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            keys = self.loop_keys(layer)
            prefix = "layer2_" if layer == 1 else ""
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "loop_tool_quantize":
                index = min(range(len(LOOP_QUANTIZE)),
                            key=lambda i: abs(LOOP_QUANTIZE[i][1] - self.state[keys["quantize"]]))
                self.set_value(keys["quantize"], LOOP_QUANTIZE[(index + 1) % len(LOOP_QUANTIZE)][1])
            elif control.key == "loop_tool_bars":
                index = min(range(len(LOOP_BARS)),
                            key=lambda i: abs(LOOP_BARS[i][1] - self.state[keys["bars"]]))
                self.set_value(keys["bars"], LOOP_BARS[(index + 1) % len(LOOP_BARS)][1])
            elif control.key == "loop_tool_source" and layer == 1:
                source = (round(self.state["layer2_source"]) + 1) % len(LAYER_SOURCES)
                self.set_value("layer2_source", source)
            elif control.key == "loop_tool_fade":
                self.action(f"{prefix}fade")
                self.flash("fade")
            elif control.key == "loop_tool_clear":
                self.press_target = f"{prefix}clear"
                self.press_started = now
            elif control.key == "loop_tool_output":
                self.toggle_output_recording()
            return True

        if route == "mix":
            control = controls_at(mix_controls(), pos)
            if control is None:
                return False
            if control.key.startswith("mix_quick_"):
                index = int(control.payload)
                if index == 0:
                    self.toggle("source_monitor")
                elif index == 1:
                    self.toggle_wet_only()
                elif index == 2:
                    self.toggle("loop_mute")
                elif index == 3:
                    self.toggle("layer2_mute")
                elif self.state["master_volume"] <= 0.001:
                    self.set_value("master_volume", max(0.05, self.unmuted_master))
                else:
                    self.unmuted_master = self.state["master_volume"]
                    self.set_value("master_volume", 0)
            else:
                self.router.push(control.payload)
            return True

        if route in ("source_detail", "fx_detail", "layer_a_detail",
                     "layer_b_detail", "master_detail"):
            controls = {control.key: control for control in mix_detail_controls(route)}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
                return True
            if control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
                return True
            fader_specs = {
                "source_input_gain": LEVEL_SLIDERS[0],
                "fx_mix": PERFORM_SLIDERS[3],
                "fx_space": PERFORM_SLIDERS[1],
                "layer_a_gain": ("loop_gain", "LAYER A GAIN", 0, 2, TEAL, "x", "lin"),
                "layer_a_pan": ("loop_pan", "LAYER A PAN", -1, 1, TEAL, "", "lin"),
                "layer_b_gain": ("layer2_gain", "LAYER B GAIN", 0, 2, ORANGE, "x", "lin"),
                "layer_b_pan": ("layer2_pan", "LAYER B PAN", -1, 1, ORANGE, "", "lin"),
                "master_trim": LEVEL_SLIDERS[1],
                "master_volume": LEVEL_SLIDERS[2],
            }
            if control.key in fader_specs:
                spec = fader_specs[control.key]
                rect = self.control_rect(control)
                self.drag = ("fader", rect, spec)
                self._fader_value(rect, spec, pos[0])
            elif control.key == "source_monitor":
                self.toggle("source_monitor")
            elif control.key == "source_demo":
                self.toggle("demo")
            elif control.key == "source_meter_reset":
                self.peak_hold = {"in": -100.0, "out": -100.0}
            elif control.key == "fx_wet_only":
                self.toggle_wet_only()
            elif control.key in ("fx_bypass", "master_bypass"):
                self.toggle("bypass")
            elif control.key == "layer_a_mute":
                self.toggle("loop_mute")
            elif control.key == "layer_a_monitor":
                self.toggle("loop_monitor")
            elif control.key == "layer_a_resample":
                self.start_layer_print(1)
            elif control.key == "layer_b_mute":
                self.toggle("layer2_mute")
            elif control.key == "layer_b_source":
                source = (round(self.state["layer2_source"]) + 1) % len(LAYER_SOURCES)
                self.set_value("layer2_source", source)
            elif control.key == "layer_b_bounce":
                self.start_layer_print(2)
            elif control.key == "master_record":
                self.toggle_output_recording()
            elif control.key == "master_mute":
                if self.state["master_volume"] <= 0.001:
                    self.set_value("master_volume", max(0.05, self.unmuted_master))
                else:
                    self.unmuted_master = self.state["master_volume"]
                    self.set_value("master_volume", 0)
            return True

        if route == "sound_home":
            control = controls_at(sound_home_controls(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "sound_references":
                self.enter_reference_mode()
            elif control.payload == "advanced_sound":
                self.open_advanced_editor()
            else:
                self.router.push(control.payload)
            return True

        if route == "legacy_sounds":
            controls = {
                control.key: control for control in legacy_sound_controls(
                    self.legacy_page_index, len(LEGACY_SOUNDS)
                )
            }
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            page_count = (len(LEGACY_SOUNDS) + 3) // 4
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "legacy_previous":
                self.legacy_page_index = max(0, self.legacy_page_index - 1)
            elif control.key == "legacy_next":
                self.legacy_page_index = min(page_count - 1, self.legacy_page_index + 1)
            elif control.key.startswith("legacy_"):
                self.select_legacy_sound(int(control.payload))
                self.open_advanced_editor()
            return True

        if route == "factory_sounds":
            controls = {
                control.key: control for control in factory_sound_controls(
                    self.factory_page_index, len(FACTORY_PRESETS)
                )
            }
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            page_count = max(1, math.ceil(len(FACTORY_PRESETS) / 8))
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "factory_previous":
                self.factory_page_index = max(0, self.factory_page_index - 1)
            elif control.key == "factory_next":
                self.factory_page_index = min(
                    page_count - 1, self.factory_page_index + 1
                )
            elif control.key.startswith("factory_"):
                self.recall_factory_v2(int(control.payload))
            return True

        if route in SOUND_ROUTES[1:]:
            bank = self.bank
            effect = self.bank_effect[bank]
            controls = sound_browser_controls(
                route,
                BANK_NAMES,
                [entry[0] for entry in BANK_EFFECTS[bank]],
                VARIATION_NAMES_BY_BANK[bank][effect],
                self.sound_browser_preset_bank,
            )
            control = controls_at(controls, pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key.startswith("bank_"):
                self.select_bank(int(control.payload))
                self.router.push("sound_effect")
            elif control.key.startswith("effect_"):
                self.select_effect(self.bank, int(control.payload))
                self.router.push("sound_variation")
            elif control.key.startswith("variation_"):
                self.select_variation(int(control.payload))
                self.open_advanced_editor()
            elif control.key == "preset_bank":
                self.sound_browser_preset_bank ^= 1
            elif control.key.startswith("preset_") and control.key not in (
                    "preset_save", "preset_advanced"):
                slot = int(control.payload)
                self.set_value("preset_slot", slot)
                self.recall_layer_preset(slot)
                self.action("preset_recall")
                self.flash("preset_recall")
                self.pending_motion_recall = (slot, now + 0.12)
            elif control.key == "preset_save":
                self.action("preset_save")
                self.flash("preset_save")
                self.save_motion_preset()
                self.save_layer_preset()
            elif control.key == "preset_advanced":
                self.open_advanced_editor()
            return True

        if route == "advanced_sound":
            pages, _group_index, specs = self.advanced_sound_specs()
            is_arp = self.active_effect() == (2, 2)
            is_seq = self.active_effect() == (0, 1)
            is_mask = self.active_effect() in ((2, 0), (2, 1), (3, 0))
            has_builder = is_arp or is_seq or is_mask
            controls = {
                control.key: control for control in advanced_sound_group_controls(
                    len(specs), include_builder=has_builder,
                    group_count=len(ADVANCED_GROUPS),
                    builder_label=("BUILD ARP" if is_arp else
                                   "BUILD SEQ" if is_seq else "EDIT MASK"),
                )
            }
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                if self.deep_edit_compare_active:
                    self.toggle_deep_compare()
                self.router.back()
            elif control.key == "browser_done":
                if self.deep_edit_compare_active:
                    self.toggle_deep_compare()
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key.startswith("advanced_group_"):
                index = int(control.payload)
                if pages[index]:
                    self.advanced_group_index = index
                    self.deep_edit_selected_key = pages[index][0][0]
            elif control.key.startswith("advanced_") and control.key[9:].isdigit():
                index = int(control.key[9:])
                spec = specs[index]
                self.begin_deep_edit()
                self.deep_edit_selected_key = spec[0]
                rect = self.control_rect(control)
                self.drag = ("fader", rect, spec)
                self._fader_value(rect, spec, pos[0])
            elif control.key == "advanced_builder":
                self.begin_deep_edit()
                if is_arp:
                    self.send_arp_pattern()
                    self.router.push("arp_pattern")
                elif is_seq:
                    self.send_seq_pattern()
                    self.router.push("seq_pattern")
                elif is_mask:
                    self.send_mask_pattern()
                    self.router.push("step_mask")
            elif control.key == "advanced_demo":
                self.toggle("demo")
            elif control.key == "advanced_sync":
                self.begin_deep_edit()
                self.subdiv = (self.subdiv + 1) % len(SUBDIVISIONS)
                self.set_value("subdivision", SUBDIVISIONS[self.subdiv][1])
            elif control.key == "advanced_verb":
                self.begin_deep_edit()
                self.revstyle = (self.revstyle + 1) % len(REVERB_STYLES)
                self.set_value("reverb_style", REVERB_STYLES[self.revstyle][1])
            elif control.key == "advanced_tools":
                self.router.push("advanced_tools")
            elif control.key == "advanced_save":
                if self.deep_edit_compare_active:
                    self.toggle_deep_compare()
                self.action("preset_save")
                self.flash("preset_save")
                self.save_motion_preset()
                self.save_layer_preset()
            return True

        if route == "advanced_tools":
            controls = {control.key: control for control in advanced_tool_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                if self.deep_edit_compare_active:
                    self.toggle_deep_compare()
                self.router.back()
            elif control.key == "browser_done":
                if self.deep_edit_compare_active:
                    self.toggle_deep_compare()
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "tool_reset_parameter":
                self.reset_deep_parameter()
            elif control.key == "tool_reset_effect":
                self.reset_deep_effect()
            elif control.key == "tool_undo":
                self.undo_deep_edit()
            elif control.key == "tool_copy":
                self.copy_deep_effect()
            elif control.key == "tool_paste":
                self.paste_deep_effect()
            elif control.key == "tool_compare":
                self.toggle_deep_compare()
            elif control.key == "tool_clock":
                self.begin_deep_edit()
                self.toggle("midiclock")
            return True

        if route == "arp_pattern":
            controls = {control.key: control for control in arp_pattern_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "arp_scale":
                self.cycle_arp_parameter("scale", len(ARP_SCALE_NAMES))
            elif control.key == "arp_direction":
                self.cycle_arp_parameter("direction", len(ARP_DIRECTION_NAMES))
            elif control.key == "arp_length":
                self.cycle_arp_parameter("pattern_length", 16)
            elif control.key == "arp_octaves":
                self.cycle_arp_parameter("octave_range", 4)
            elif control.key.startswith("arp_step_") and control.key[9:].isdigit():
                self.arp_selected_step = int(control.payload)
                self.router.push("arp_step")
            elif control.key in ("arp_gate", "arp_voice"):
                spec = (
                    ("arp_gate", "GATE", 0.05, 1, TEAL, "%", "lin")
                    if control.key == "arp_gate" else
                    ("arp_voice_mix", "ARP VOICE", 0, 1, BLUE, "%", "lin")
                )
                rect = self.control_rect(control)
                self.drag = ("fader", rect, spec)
                self._fader_value(rect, spec, pos[0])
            elif control.key == "arp_swing":
                choices = (0.0, 0.08, 0.16, 0.25, 0.33, 0.5, 0.67, 0.75)
                current = min(range(len(choices)), key=lambda i: abs(
                    choices[i] - self.state["arp_swing"]
                ))
                self.set_effect_parameter("arp.swing", choices[(current + 1) % len(choices)])
            elif control.key == "arp_notes":
                self.router.push("arp_notes")
            elif control.key == "arp_mask":
                self.router.push("step_mask")
            elif control.key == "arp_onset_reset":
                pattern = self.arp_pattern_state()
                pattern.toggle_onset_reset()
                self.store_arp_pattern(pattern, ("arp_onset_reset",))
            elif control.key == "arp_reset":
                self.action("arp_reset")
                self.flash("arp_reset")
            elif control.key == "arp_seed":
                pattern = self.arp_pattern_state()
                seed = pattern.to_dict()["seed"]
                pattern.set_seed((seed * 25173 + 13849) % 65536)
                self.store_arp_pattern(pattern, ("arp_seed",))
                self.action("arp_reset")
            return True

        if route == "arp_step":
            controls = {control.key: control for control in arp_step_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
                return True
            if control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
                return True
            if control.key == "arp_step_previous":
                self.arp_selected_step = (self.arp_selected_step - 1) % 16
                return True
            if control.key == "arp_step_next":
                self.arp_selected_step = (self.arp_selected_step + 1) % 16
                return True
            pattern = self.arp_pattern_state()
            index = self.arp_selected_step
            step = pattern.steps[index]
            if control.key.startswith("arp_step_note_"):
                pattern.set_step(index, note=int(control.payload))
            elif control.key == "arp_step_enabled":
                pattern.set_step(index, enabled=not step["enabled"])
            elif control.key == "arp_step_accent":
                pattern.set_step(index, accent=not step["accent"])
            elif control.key == "arp_step_probability":
                choices = (1.0, 0.75, 0.5, 0.25, 0.0)
                current = min(range(len(choices)), key=lambda i: abs(
                    choices[i] - step["probability"]
                ))
                pattern.set_step(index, probability=choices[(current + 1) % len(choices)])
            elif control.key == "arp_step_ratchet":
                pattern.set_step(index, ratchet=step["ratchet"] % 4 + 1)
            else:
                return True
            self.store_arp_pattern(pattern, (f"arp_step_{index}",))
            return True

        if route == "arp_notes":
            controls = {control.key: control for control in arp_note_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            else:
                pattern = self.arp_pattern_state()
                if control.key.startswith("arp_user_note_"):
                    index = int(control.payload)
                    if index < len(pattern.user_notes):
                        self.arp_selected_note = index
                elif control.key == "arp_note_down":
                    index = min(self.arp_selected_note, len(pattern.user_notes) - 1)
                    pattern.set_user_note(index, pattern.user_notes[index] - 1)
                    self.store_arp_pattern(pattern, (f"arp_note_{index}",))
                elif control.key == "arp_note_up":
                    index = min(self.arp_selected_note, len(pattern.user_notes) - 1)
                    pattern.set_user_note(index, pattern.user_notes[index] + 1)
                    self.store_arp_pattern(pattern, (f"arp_note_{index}",))
                elif control.key == "arp_note_count":
                    count = 4 + (len(pattern.user_notes) - 3) % 5
                    pattern.set_user_note_count(count)
                    self.arp_selected_note = min(self.arp_selected_note, count - 1)
                    self.store_arp_pattern(pattern)
                elif control.key == "arp_note_reset":
                    pattern.reset_notes()
                    self.arp_selected_note = 0
                    self.store_arp_pattern(pattern)
            return True

        if route == "seq_pattern":
            controls = {control.key: control for control in seq_pattern_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
            elif control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
            elif control.key == "seq_length":
                self.cycle_seq_parameter("pattern_length", tuple(range(1, 17)))
            elif control.key == "seq_direction":
                self.cycle_seq_parameter("direction", tuple(range(4)))
            elif control.key == "seq_rotation":
                self.cycle_seq_parameter("rotation", tuple(range(16)))
            elif control.key == "seq_swing":
                self.cycle_seq_parameter(
                    "swing", (0.0, 0.08, 0.16, 0.25, 0.33, 0.5, 0.67, 0.75)
                )
            elif control.key.startswith("seq_step_") and control.key[9:].isdigit():
                self.seq_selected_step = int(control.payload)
                self.router.push("seq_step")
            elif control.key in ("seq_step_length", "seq_transpose"):
                spec = (
                    ("grain", "STEP SIZE", 40, 900, TEAL, "ms", "log")
                    if control.key == "seq_step_length" else
                    ("pitch", "TRANSPOSE", -24, 24, BLUE, "st", "lin")
                )
                rect = self.control_rect(control)
                self.drag = ("fader", rect, spec)
                self._fader_value(rect, spec, pos[0])
            elif control.key == "seq_reset":
                pattern = self.seq_pattern_state()
                pattern.reset_steps()
                self.store_seq_pattern(pattern)
                self.action("seq_reset")
            elif control.key == "seq_transport_reset":
                self.action("seq_reset")
                self.flash("seq_reset")
            elif control.key == "seq_seed":
                pattern = self.seq_pattern_state()
                seed = pattern.to_dict()["seed"]
                pattern.set_seed((seed * 25173 + 13849) % 65536)
                self.store_seq_pattern(pattern, ("seq_seed",))
                self.action("seq_reset")
            elif control.key == "seq_mask":
                self.router.push("step_mask")
            return True

        if route == "seq_step":
            controls = {control.key: control for control in seq_step_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
                return True
            if control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
                return True
            if control.key == "seq_step_previous":
                self.seq_selected_step = (self.seq_selected_step - 1) % 16
                return True
            if control.key == "seq_step_next":
                self.seq_selected_step = (self.seq_selected_step + 1) % 16
                return True
            pattern = self.seq_pattern_state()
            index = self.seq_selected_step
            step = pattern.steps[index]
            if control.key.startswith("seq_step_pitch_") and control.payload is not None:
                pattern.set_step(index, pitch=int(control.payload))
            elif control.key == "seq_step_pitch_down":
                pattern.set_step(index, pitch=step["pitch"] - 1)
            elif control.key == "seq_step_pitch_up":
                pattern.set_step(index, pitch=step["pitch"] + 1)
            elif control.key == "seq_step_enabled":
                pattern.set_step(index, enabled=not step["enabled"])
            elif control.key == "seq_step_accent":
                pattern.set_step(index, accent=not step["accent"])
            elif control.key == "seq_step_probability":
                choices = (1.0, 0.75, 0.5, 0.25, 0.0)
                current = min(range(len(choices)), key=lambda item: abs(
                    choices[item] - step["probability"]
                ))
                pattern.set_step(index, probability=choices[(current + 1) % len(choices)])
            elif control.key == "seq_step_ratchet":
                pattern.set_step(index, ratchet=step["ratchet"] % 4 + 1)
            else:
                return True
            self.store_seq_pattern(pattern, (f"seq_step_{index}",))
            return True

        if route == "step_mask":
            controls = {control.key: control for control in step_mask_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "browser_back":
                self.router.back()
                return True
            if control.key == "browser_done":
                self.router.return_to_root()
                self.set_root_route(self.router.root)
                return True
            mask = self.mask_pattern_state()
            if mask is None:
                return True
            if control.key.startswith("mask_step_"):
                index = int(control.payload)
                mask.set_step(index, not mask.steps[index])
            elif control.key == "mask_randomize":
                mask.randomize()
            elif control.key == "mask_undo":
                mask.undo()
            elif control.key in ("mask_reset", "mask_all"):
                mask.transform("all")
            elif control.key == "mask_even":
                mask.transform("even")
            elif control.key == "mask_odd":
                mask.transform("odd")
            elif control.key == "mask_invert":
                mask.transform("invert")
            elif control.key == "mask_playhead":
                action = {
                    (0, 1): "seq_reset", (2, 0): "blocks_reset",
                    (2, 1): "interrupt_reset", (2, 2): "arp_reset",
                    (3, 0): "pattern_reset",
                }.get(self.active_effect())
                if action:
                    self.action(action)
                return True
            else:
                return True
            self.store_mask_pattern(mask)
            action = {
                (0, 1): "seq_reset", (2, 0): "blocks_reset",
                (2, 1): "interrupt_reset", (2, 2): "arp_reset",
                (3, 0): "pattern_reset",
            }.get(self.active_effect())
            if action:
                self.action(action)
            return True

        if route == "menu":
            control = controls_at(menu_controls(), pos)
            if control is None:
                return False
            if control.key == "menu_close":
                self.router.back()
                if self.router.current in ROOT_ROUTES:
                    self.set_root_route(self.router.current)
            elif control.payload == "library":
                self.router.push("library")
            elif control.payload == "midi_setup":
                self.router.push("midi_setup")
            elif control.payload == "audio_setup":
                self.router.push("audio_setup")
            else:
                self.router.push(control.payload)
            return True

        if route == "library":
            control = controls_at(library_controls(), pos)
            if control is None:
                return False
            if control.key == "library_back":
                self.router.back()
            elif control.payload == "sound_home":
                self.router.push("sound_home")
            elif control.payload == "projects":
                self.router.push("projects")
            elif control.payload == "recordings":
                self.router.push("recordings")
            elif control.payload == "reference":
                self.enter_reference_mode()
            return True

        if route == "midi_setup":
            controls = {control.key: control for control in midi_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "midi_back":
                self.router.back()
                return True
            page_size = 4
            destinations = self.available_midi_destinations()
            if control.key.startswith("midi_row_"):
                index = self.midi_page_index * page_size + int(control.payload)
                if index < len(destinations):
                    self.midi_target_index = index
            elif control.key == "midi_page":
                page_count = max(1, math.ceil(len(destinations) / page_size))
                self.midi_page_index = (self.midi_page_index + 1) % page_count
                self.midi_target_index = min(
                    self.midi_page_index * page_size, len(destinations) - 1)
            else:
                target = self.selected_midi_target()
                index = int(control.payload)
                if index == 0:
                    if self.midi.armed_target == target:
                        self.midi.armed_target = None
                        self.midi_message = "MIDI LEARN CANCELLED"
                    else:
                        self.midi.arm(target)
                        self.midi_message = "MOVE AN EXTERNAL CONTROL"
                elif index == 1:
                    self.midi.cycle_mode(target)
                    self.save_midi_mappings()
                elif index == 2:
                    self.midi.cycle_range(target)
                    self.save_midi_mappings()
                elif index == 3:
                    self.midi.toggle_invert(target)
                    self.save_midi_mappings()
                else:
                    conflict = any(target in targets for targets in self.midi.conflicts().values())
                    if conflict:
                        self.midi.resolve_conflicts(target)
                        self.midi_message = "CONFLICT RESOLVED"
                    else:
                        self.midi.remove_target(target)
                        self.midi_message = "MAPPING CLEARED"
                    self.save_midi_mappings()
            return True

        if route == "audio_setup":
            controls = {control.key: control for control in audio_setup_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "audio_back":
                self.router.back()
            elif control.key == "audio_meters":
                self.activate_input_calibration()
            elif control.key in ("audio_input", "audio_output", "audio_volume"):
                spec = {
                    "audio_input": LEVEL_SLIDERS[0],
                    "audio_output": LEVEL_SLIDERS[1],
                    "audio_volume": LEVEL_SLIDERS[2],
                }[control.key]
                rect = self.control_rect(control)
                self.drag = ("fader", rect, spec)
                self._fader_value(rect, spec, pos[0])
            elif control.key == "audio_action_0":
                self.toggle("source_monitor")
            elif control.key == "audio_action_1":
                self.toggle("loop_monitor")
            elif control.key == "audio_action_2":
                self.toggle("bypass")
            elif control.key == "audio_action_3":
                if self.state["master_volume"] <= 0.001:
                    self.set_value("master_volume", max(0.05, self.unmuted_master))
                else:
                    self.unmuted_master = self.state["master_volume"]
                    self.set_value("master_volume", 0)
            return True

        if route == "projects":
            controls = {control.key: control for control in project_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "projects_back":
                self.router.back()
            elif control.key.startswith("project_row_"):
                visible = self.projects[self.project_page_index * 4:self.project_page_index * 4 + 4]
                index = int(control.payload)
                if index < len(visible):
                    project_id = visible[index]["id"]
                    self.project_index = next(i for i, project in enumerate(self.projects)
                                              if project["id"] == project_id)
                    self.project_message = ""
            elif control.key == "project_page":
                page_count = max(1, math.ceil(len(self.projects) / 4))
                self.project_page_index = (self.project_page_index + 1) % page_count
            elif control.key == "project_actions":
                self.router.push("project_actions")
            return True

        if route == "project_actions":
            controls = {control.key: control for control in project_action_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key in ("browser_back", "browser_done"):
                self.router.back()
            elif control.key == "project_new":
                self.project_name_mode = "new"
                self.project_name_text = time.strftime("PROJECT %Y%m%d %H%M")
                self.router.back()
                self.router.push("project_name")
            elif control.key == "project_load":
                self.load_project()
            elif control.key == "project_save":
                self.save_project()
            elif control.key == "project_rename" and self.selected_project() is not None:
                self.project_name_mode = "rename"
                self.project_name_text = self.selected_project()["name"]
                self.router.back()
                self.router.push("project_name")
            elif control.key == "project_duplicate":
                self.duplicate_project()
            elif control.key == "project_export":
                self.export_project()
            elif control.key == "project_import":
                self.import_project()
            elif control.key == "project_delete":
                if time.monotonic() < self.project_delete_confirm_until:
                    self.delete_project()
                    self.project_delete_confirm_until = 0.0
                else:
                    self.project_delete_confirm_until = time.monotonic() + 3.0
                    self.project_message = "TAP DELETE AGAIN TO CONFIRM"
            return True

        if route == "project_name":
            return self.name_keyboard_pointer_v2(pos)

        if route == "recordings":
            controls = {control.key: control for control in recording_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            visible = self.recordings[
                self.recording_page_index * 4:self.recording_page_index * 4 + 4]
            if control.key == "recordings_back":
                self.router.back()
            elif control.key.startswith("recording_row_"):
                index = int(control.payload)
                if index < len(visible):
                    path = visible[index]["path"]
                    self.recording_index = next(
                        i for i, recording in enumerate(self.recordings)
                        if recording["path"] == path)
                    self.recording_message = ""
            elif control.key == "recording_page":
                page_count = max(1, math.ceil(len(self.recordings) / 4))
                self.recording_page_index = (self.recording_page_index + 1) % page_count
            elif control.key == "recording_action_0":
                if self.state.get("previewing", 0.0) >= 0.5:
                    self.stop_recording_preview()
                else:
                    self.start_recording_preview()
            elif control.key == "recording_action_1" and self.selected_recording() is not None:
                if self.state.get("output_recording", 0.0) < 0.5:
                    self.recording_name_mode = True
                    self.recording_name_text = self.selected_recording()["name"]
                    self.router.push("recording_name")
            elif control.key == "recording_action_2":
                if time.monotonic() < self.recording_delete_confirm_until:
                    self.delete_recording()
                    self.recording_delete_confirm_until = 0.0
                else:
                    self.recording_delete_confirm_until = time.monotonic() + 3.0
                    self.recording_message = "TAP DELETE AGAIN TO CONFIRM"
            elif control.key == "recording_action_3":
                self.refresh_recordings()
                self.recording_message = "LIBRARY REFRESHED"
            return True

        if route == "recording_name":
            return self.name_keyboard_pointer_v2(pos, recording=True)

        if route == "reference":
            controls = {control.key: control for control in reference_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            if control.key == "reference_back":
                self.reference_mode = False
                self.router.back()
            elif control.key.startswith("reference_") and control.key not in (
                    "reference_current", "reference_review"):
                self.recall_reference(int(control.payload))
            elif control.key == "reference_review":
                self.reference_criterion_index = 0
                self.reference_review_message = ""
                self.router.push("reference_review")
            elif control.key == "reference_current":
                self.return_from_reference()
            return True

        if route == "reference_review":
            controls = {control.key: control for control in reference_review_controls()}
            control = controls_at(controls.values(), pos)
            if control is None:
                return False
            review = self.current_reference_review()
            prompts = review["prompts"]
            if control.key in ("review_back", "review_done"):
                self.reference_review_message = ""
                self.router.back()
            elif control.key == "review_previous":
                self.reference_criterion_index = (
                    self.reference_criterion_index - 1
                ) % len(prompts)
                self.reference_review_message = ""
            elif control.key == "review_next":
                self.reference_criterion_index = (
                    self.reference_criterion_index + 1
                ) % len(prompts)
                self.reference_review_message = ""
            elif control.key == "review_revise":
                self.set_reference_review_result("revise")
            elif control.key == "review_pass":
                self.set_reference_review_result("pass")
            elif control.key == "review_reset":
                if time.monotonic() < self.reference_reset_confirm_until:
                    try:
                        self.listening_store.reset(review["slug"])
                        self.reference_review_message = "REVIEW CLEARED"
                    except OSError:
                        self.reference_review_message = "COULD NOT RESET REVIEW"
                    self.reference_reset_confirm_until = 0.0
                else:
                    self.reference_reset_confirm_until = time.monotonic() + 3.0
                    self.reference_review_message = "TAP RESET AGAIN TO CONFIRM"
            elif control.key == "review_record":
                self.toggle_output_recording()
            return True

        if route == "exit_confirm":
            control = controls_at(exit_controls(), pos)
            if control is None:
                return False
            if control.key == "exit_cancel":
                self.router.back()
            else:
                self.running = False
            return True

        if route == "help":
            if browser_header_controls()[0].contains(pos):
                self.router.back()
                return True
            return False

        return False

    def update_motion_depth(self, rect, index, x):
        amount = max(0.0, min(1.0, (x - rect.x) / rect.width))
        self.motion.set_route_depth(index, amount * 2.0 - 1.0)
        self.mark_motion_dirty()

    def update_scene_morph(self, rect, x):
        self.motion.morph = max(0.0, min(1.0, (x - rect.x) / rect.width))
        self.mark_motion_dirty()

    def update_gesture_pad(self, rect, pos):
        xa = max(0.0, min(1.0, (pos[0] - rect.x) / rect.width))
        ya = max(0.0, min(1.0, 1.0 - (pos[1] - rect.y) / rect.height))
        if self.motion.gesture_recording:
            self.motion.append_gesture(time.monotonic(), xa, ya)
            self.mark_motion_dirty()
        self.apply_xy_amounts(xa, ya)

    def pointer_down(self, pos):
        v2_active = hasattr(self, "router") and not self._legacy_page_override
        if v2_active:
            self.pointer_down_v2(pos)
            return
        now = time.monotonic()
        if hasattr(self, "exit_rect") and self.exit_rect.collidepoint(pos):
            self.running = False
            return
        if pos[1] >= HEIGHT - 50:
            self.page = min(4, pos[0] * 5 // WIDTH)
            return

        if self.page == 0:
            L = self.perform_layout()
            for i, r in enumerate(L["tabs"]):
                if r.collidepoint(pos):
                    self.select_bank(i)
                    return
            for i, r in enumerate(L["effects"]):
                if r.collidepoint(pos):
                    self.select_effect(self.bank, i)
                    return
            for i, r in enumerate(L["variations"]):
                if r.collidepoint(pos):
                    self.select_variation(i)
                    return
            if L["pad"].collidepoint(pos):
                if self.motion.gesture_armed:
                    xa = max(0.0, min(1.0, (pos[0] - L["pad"].x) / L["pad"].width))
                    ya = max(0.0, min(1.0, 1 - (pos[1] - L["pad"].y) / L["pad"].height))
                    self.motion.start_gesture(now, xa, ya)
                self.drag = ("xy", None, None)
                self.update_xy(pos)
                return
            for r, spec in zip(L["faders"], PERFORM_SLIDERS):
                if r.collidepoint(pos):
                    self.drag = ("fader", r, spec)
                    self._fader_value(r, spec, pos[0])
                    return
            if L["actions"][0].collidepoint(pos):
                self.toggle("freeze")
            elif L["actions"][1].collidepoint(pos):
                self.toggle_ambient_capture()
            elif L["actions"][2].collidepoint(pos):
                self.toggle_wet_only()
            elif L["actions"][3].collidepoint(pos):
                self.action("ambient_panic"); self.flash("ambient_panic")

        elif self.page == 1:
            if self.recording_name_mode:
                L = self.project_keyboard_layout()
                characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
                for rect, character in zip(L["keys"], characters):
                    if rect.collidepoint(pos) and len(self.recording_name_text) < 64:
                        self.recording_name_text += character
                        return
                if L["space"].collidepoint(pos) and self.recording_name_text:
                    if len(self.recording_name_text) < 64 and not self.recording_name_text.endswith("-"):
                        self.recording_name_text += "-"
                elif L["back"].collidepoint(pos):
                    self.recording_name_text = self.recording_name_text[:-1]
                elif L["cancel"].collidepoint(pos):
                    self.recording_name_mode = False
                elif L["ok"].collidepoint(pos):
                    self.finish_recording_name()
                return
            L = self.loop_layout()
            for index, rect in enumerate(L["tabs"]):
                if rect.collidepoint(pos):
                    self.loop_view = index
                    return
            if self.loop_view == 3:
                recording_layout = self.recording_layout()
                visible = self.recordings[
                    self.recording_page_index * 4:self.recording_page_index * 4 + 4
                ]
                for index, rect in enumerate(recording_layout["rows"][:4]):
                    if rect.collidepoint(pos) and index < len(visible):
                        path = visible[index]["path"]
                        self.recording_index = next(
                            i for i, recording in enumerate(self.recordings)
                            if recording["path"] == path
                        )
                        self.recording_message = ""
                        return
                if recording_layout["rows"][4].collidepoint(pos):
                    page_count = max(1, math.ceil(len(self.recordings) / 4))
                    self.recording_page_index = (
                        self.recording_page_index + 1
                    ) % page_count
                    return
                for index, rect in enumerate(recording_layout["actions"]):
                    if not rect.collidepoint(pos):
                        continue
                    if index == 0:
                        if self.state.get("previewing", 0.0) >= 0.5:
                            self.stop_recording_preview()
                        else:
                            self.start_recording_preview()
                    elif index == 1 and self.selected_recording() is not None:
                        if self.state.get("output_recording", 0.0) < 0.5:
                            self.recording_name_mode = True
                            self.recording_name_text = self.selected_recording()["name"]
                    elif index == 2:
                        if time.monotonic() < self.recording_delete_confirm_until:
                            self.delete_recording()
                            self.recording_delete_confirm_until = 0.0
                        else:
                            self.recording_delete_confirm_until = time.monotonic() + 3.0
                            self.recording_message = "TAP DELETE AGAIN TO CONFIRM"
                    else:
                        self.refresh_recordings()
                        self.recording_message = "LIBRARY REFRESHED"
                    return
                return
            if self.loop_view == 2:
                specs = (
                    ("layer_crossfade", "", 0, 1, PURPLE, "%", "lin"),
                    ("loop_gain", "", 0, 2, TEAL, "x", "lin"),
                    ("loop_pan", "", -1, 1, TEAL, "", "lin"),
                    ("layer2_gain", "", 0, 2, ORANGE, "x", "lin"),
                    ("layer2_pan", "", -1, 1, ORANGE, "", "lin"),
                )
                for rect, spec in zip(L["mix_faders"], specs):
                    if rect.collidepoint(pos):
                        self.drag = ("fader", rect, spec)
                        self._fader_value(rect, spec, pos[0])
                        return
                if L["mix_actions"][0].collidepoint(pos):
                    self.toggle("loop_mute")
                elif L["mix_actions"][1].collidepoint(pos):
                    self.toggle("layer2_mute")
                elif L["mix_actions"][2].collidepoint(pos):
                    self.start_layer_print(1)
                elif L["mix_actions"][3].collidepoint(pos):
                    self.start_layer_print(2)
                return
            keys = self.loop_keys()
            action_prefix = "layer2_" if self.loop_view == 1 else ""
            if L["record"].collidepoint(pos):
                self.action(f"{action_prefix}record_request")
            elif L["play"].collidepoint(pos):
                self.toggle(keys["play"])
            elif L["over"].collidepoint(pos):
                self.action(f"{action_prefix}overdub_request")
            elif L["output_record"].collidepoint(pos):
                self.toggle_output_recording()
            elif L["quant"].collidepoint(pos):
                qidx = min(range(len(LOOP_QUANTIZE)),
                           key=lambda i: abs(LOOP_QUANTIZE[i][1] - self.state[keys["quantize"]]))
                self.set_value(keys["quantize"], LOOP_QUANTIZE[(qidx + 1) % len(LOOP_QUANTIZE)][1])
            elif L["bars"].collidepoint(pos):
                bidx = min(range(len(LOOP_BARS)),
                           key=lambda i: abs(LOOP_BARS[i][1] - self.state[keys["bars"]]))
                self.set_value(keys["bars"], LOOP_BARS[(bidx + 1) % len(LOOP_BARS)][1])
            elif L["source"].collidepoint(pos) and self.loop_view == 1:
                source = (round(self.state["layer2_source"]) + 1) % len(LAYER_SOURCES)
                self.set_value("layer2_source", source)
            else:
                for i, r in enumerate(L["mods"]):
                    if not r.collidepoint(pos):
                        continue
                    if i == 0 and self.state[keys["undo"]] >= 0.5:
                        self.action(f"{action_prefix}undo")
                    elif i == 1:
                        self.toggle(keys["reverse"])
                    elif i == 2:
                        self.toggle(keys["route"])
                    elif i == 3:
                        self.press_target = f"{action_prefix}clear"; self.press_started = now
                    elif i == 4:
                        self.toggle(keys["halfspeed"])
                    elif i == 5:
                        self.action(f"{action_prefix}fade"); self.flash("fade")
                    return

        elif self.page == 2:
            if self.project_name_mode is not None:
                L = self.project_keyboard_layout()
                characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
                for rect, character in zip(L["keys"], characters):
                    if rect.collidepoint(pos) and len(self.project_name_text) < 48:
                        self.project_name_text += character
                        return
                if L["space"].collidepoint(pos) and self.project_name_text:
                    if len(self.project_name_text) < 48 and not self.project_name_text.endswith(" "):
                        self.project_name_text += " "
                elif L["back"].collidepoint(pos):
                    self.project_name_text = self.project_name_text[:-1]
                elif L["cancel"].collidepoint(pos):
                    self.project_name_mode = None
                elif L["ok"].collidepoint(pos):
                    self.finish_project_name()
                return
            L = self.edit_layout()
            for index, rect in enumerate(L["tabs"]):
                if rect.collidepoint(pos):
                    self.edit_view = index
                    return
            if self.edit_view == 1:
                project_layout = self.project_layout()
                visible = self.projects[self.project_page_index * 4:self.project_page_index * 4 + 4]
                for index, rect in enumerate(project_layout["rows"][:4]):
                    if rect.collidepoint(pos) and index < len(visible):
                        project_id = visible[index]["id"]
                        self.project_index = next(
                            i for i, project in enumerate(self.projects)
                            if project["id"] == project_id
                        )
                        self.project_message = ""
                        return
                if project_layout["rows"][4].collidepoint(pos):
                    page_count = max(1, math.ceil(len(self.projects) / 4))
                    self.project_page_index = (self.project_page_index + 1) % page_count
                    return
                for index, rect in enumerate(project_layout["actions"]):
                    if not rect.collidepoint(pos):
                        continue
                    if index == 0:
                        self.project_name_mode = "new"
                        self.project_name_text = time.strftime("PROJECT %Y%m%d %H%M")
                    elif index == 1:
                        self.load_project()
                    elif index == 2:
                        self.save_project()
                    elif index == 3 and self.selected_project() is not None:
                        self.project_name_mode = "rename"
                        self.project_name_text = self.selected_project()["name"]
                    elif index == 4:
                        self.duplicate_project()
                    elif index == 5:
                        self.export_project()
                    elif index == 6:
                        self.import_project()
                    elif index == 7:
                        if time.monotonic() < self.project_delete_confirm_until:
                            self.delete_project()
                            self.project_delete_confirm_until = 0.0
                        else:
                            self.project_delete_confirm_until = time.monotonic() + 3.0
                            self.project_message = "TAP DELETE AGAIN TO CONFIRM"
                    return
                return
            for i, r in enumerate(L["presets"]):
                if not r.collidepoint(pos):
                    continue
                if self.reference_mode:
                    if 1 <= i <= REFERENCE_PRESET_COUNT:
                        self.recall_reference(i - 1)
                    elif i == 9:
                        self.recall_reference(int(self.state["preset_slot"]))
                    return
                if i == 0:
                    self.preset_bank ^= 1
                elif 1 <= i <= 8:
                    self.set_value("preset_slot", self.preset_bank * 8 + (i - 1))
                    self.recall_layer_preset(int(self.state["preset_slot"]))
                    self.action("preset_recall"); self.flash("preset_recall")
                    self.pending_motion_recall = (int(self.state["preset_slot"]), now + 0.12)
                elif i == 9:
                    self.recall_layer_preset(int(self.state["preset_slot"]))
                    self.action("preset_recall"); self.flash("preset_recall")
                    self.pending_motion_recall = (int(self.state["preset_slot"]), now + 0.12)
                else:
                    self.action("preset_save"); self.flash("preset_save")
                    self.save_motion_preset()
                    self.save_layer_preset()
                return
            for r, spec in zip(L["params"], EDIT_SLIDERS):
                if r.collidepoint(pos):
                    self.drag = ("fader", r, spec)
                    self._fader_value(r, spec, pos[0])
                    return
            if L["demo"].collidepoint(pos):
                self.toggle("demo")
            elif L["subdiv"].collidepoint(pos):
                self.subdiv = (self.subdiv + 1) % len(SUBDIVISIONS)
                self.set_value("subdivision", SUBDIVISIONS[self.subdiv][1])
                self.set_value("bpm", self.state["bpm"])  # re-send to apply now
            elif L["revstyle"].collidepoint(pos):
                self.revstyle = (self.revstyle + 1) % len(REVERB_STYLES)
                self.set_value("reverb_style", REVERB_STYLES[self.revstyle][1])
            elif L["clk"].collidepoint(pos):
                self.toggle("midiclock")
            elif L["reference"].collidepoint(pos):
                self.reference_mode = not self.reference_mode
                if self.reference_mode:
                    self.recall_reference(0)

        elif self.page == 3:
            L = self.mod_layout()
            for index, rect in enumerate(L["tabs"]):
                if rect.collidepoint(pos):
                    self.motion_view = index
                    return
            if self.motion_view == 0:
                for index, rect in enumerate(L["sources"]):
                    if rect.collidepoint(pos):
                        self.motion.cycle_route_source(index)
                        self.mark_motion_dirty()
                        return
                for index, rect in enumerate(L["targets"]):
                    if rect.collidepoint(pos):
                        self.motion.cycle_route_target(
                            index, self.available_motion_targets()
                        )
                        self.mark_motion_dirty()
                        return
                for index, rect in enumerate(L["depths"]):
                    if rect.collidepoint(pos):
                        self.drag = ("motion_depth", rect, index)
                        self.update_motion_depth(rect, index, pos[0])
                        return
                for index, rect in enumerate(L["clocks"]):
                    if rect.collidepoint(pos):
                        if index < 2:
                            self.motion.cycle_lfo_division(index)
                        else:
                            self.motion.cycle_random_division()
                        self.mark_motion_dirty()
                        return
            elif self.motion_view == 1:
                if L["gesture_pad"].collidepoint(pos):
                    pad = L["gesture_pad"]
                    xa = max(0.0, min(1.0, (pos[0] - pad.x) / pad.width))
                    ya = max(0.0, min(1.0, 1 - (pos[1] - pad.y) / pad.height))
                    if self.motion.gesture_armed:
                        self.motion.start_gesture(now, xa, ya)
                    self.drag = ("gesture", pad, None)
                    self.update_gesture_pad(pad, pos)
                    return
                buttons = L["gesture_buttons"]
                if buttons[0].collidepoint(pos):
                    self.motion.arm_gesture()
                elif buttons[1].collidepoint(pos) and self.motion.gesture:
                    self.motion.gesture_playing = not self.motion.gesture_playing
                    self.motion._phase_origin = now
                    self.mark_motion_dirty()
                elif buttons[2].collidepoint(pos):
                    self.motion.clear_gesture()
                    self.mark_motion_dirty()
                elif buttons[3].collidepoint(pos):
                    self.motion._phase_origin = now
            elif self.motion_view == 2:
                if L["capture_a"].collidepoint(pos):
                    self.capture_motion_scene("A")
                elif L["capture_b"].collidepoint(pos):
                    self.capture_motion_scene("B")
                elif L["endpoint_a"].collidepoint(pos):
                    self.motion.morph = 0.0
                    self.mark_motion_dirty()
                elif L["endpoint_b"].collidepoint(pos):
                    self.motion.morph = 1.0
                    self.mark_motion_dirty()
                elif L["morph"].collidepoint(pos):
                    self.drag = ("scene_morph", L["morph"], None)
                    self.update_scene_morph(L["morph"], pos[0])
                elif L["expression"].collidepoint(pos):
                    self.motion.cycle_expression_target(self.available_motion_targets())
                    self.mark_motion_dirty()
                elif L["clear_scenes"].collidepoint(pos):
                    self.motion.scenes = {"A": None, "B": None}
                    self.motion.morph = 0.0
                    self.motion_discrete = None
                    self.mark_motion_dirty()
            else:
                page_size = 4
                destinations = self.available_midi_destinations()
                start = self.midi_page_index * page_size
                for offset, rect in enumerate(L["midi_rows"]):
                    index = start + offset
                    if rect.collidepoint(pos) and index < len(destinations):
                        self.midi_target_index = index
                        return
                if L["midi_page"].collidepoint(pos):
                    page_count = max(1, math.ceil(len(destinations) / page_size))
                    self.midi_page_index = (self.midi_page_index + 1) % page_count
                    self.midi_target_index = min(
                        self.midi_page_index * page_size, len(destinations) - 1
                    )
                    return
                target = self.selected_midi_target()
                actions = L["midi_actions"]
                if actions[0].collidepoint(pos):
                    if self.midi.armed_target == target:
                        self.midi.armed_target = None
                        self.midi_message = "MIDI LEARN CANCELLED"
                    else:
                        self.midi.arm(target)
                        self.midi_message = (
                            f"MOVE A CONTROL FOR {destinations[self.midi_target_index][1]}"
                        )
                elif actions[1].collidepoint(pos):
                    self.midi.cycle_mode(target)
                    self.save_midi_mappings()
                elif actions[2].collidepoint(pos):
                    self.midi.cycle_range(target)
                    self.save_midi_mappings()
                elif actions[3].collidepoint(pos):
                    self.midi.toggle_invert(target)
                    self.save_midi_mappings()
                elif actions[4].collidepoint(pos):
                    has_conflict = any(target in targets for targets in self.midi.conflicts().values())
                    if has_conflict:
                        self.midi.resolve_conflicts(target)
                        self.midi_message = "CONFLICT RESOLVED"
                    else:
                        self.midi.remove_target(target)
                        self.midi_message = "MAPPING CLEARED"
                    self.save_midi_mappings()

        else:
            L = self.levels_layout()
            if L["meters"].collidepoint(pos):
                self.peak_hold = {"in": -100.0, "out": -100.0}
                return
            for r, spec in zip(L["faders"], LEVEL_SLIDERS):
                if r.collidepoint(pos):
                    self.drag = ("fader", r, spec)
                    self._fader_value(r, spec, pos[0])
                    return
            if L["source"].collidepoint(pos):
                self.toggle("source_monitor")
            elif L["loop"].collidepoint(pos):
                self.toggle("loop_monitor")
            elif L["unity"].collidepoint(pos):
                self.toggle("bypass")
            elif L["mute"].collidepoint(pos):
                if self.state["master_volume"] <= 0.001:
                    self.set_value("master_volume", max(0.05, self.unmuted_master))
                else:
                    self.unmuted_master = self.state["master_volume"]
                    self.set_value("master_volume", 0)

    def pointer_move(self, pos):
        if not self.drag:
            return
        kind, rect, spec = self.drag
        if kind == "xy":
            self.update_xy(pos)
        elif kind == "xy_v2":
            self.update_xy_v2(rect, pos)
        elif kind == "fader":
            self._fader_value(rect, spec, pos[0])
        elif kind == "motion_depth":
            self.update_motion_depth(rect, spec, pos[0])
        elif kind == "scene_morph":
            self.update_scene_morph(rect, pos[0])
        elif kind == "gesture":
            self.update_gesture_pad(rect, pos)

    def pointer_up(self):
        if self.drag and self.drag[0] == "gesture" and self.motion.gesture_recording:
            self.motion.stop_gesture(time.monotonic())
            self.mark_motion_dirty()
        elif self.drag and self.drag[0] in ("xy", "xy_v2") and self.motion.gesture_recording:
            self.motion.stop_gesture(time.monotonic())
            self.mark_motion_dirty()
        self.drag = None
        self.press_target = None
        self.clear_progress = 0.0

    def keydown(self, key):
        if self.recording_name_mode:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.finish_recording_name()
                if (not self._legacy_page_override
                        and self.router.current == "recording_name"):
                    self.router.back()
            elif key == pygame.K_ESCAPE:
                self.recording_name_mode = False
                if (not self._legacy_page_override
                        and self.router.current == "recording_name"):
                    self.router.back()
            elif key == pygame.K_BACKSPACE:
                self.recording_name_text = self.recording_name_text[:-1]
            elif key in (pygame.K_SPACE, pygame.K_MINUS):
                if len(self.recording_name_text) < 64 and self.recording_name_text:
                    self.recording_name_text += "-"
            else:
                character = pygame.key.name(key).upper()
                if len(character) == 1 and character.isalnum() and len(self.recording_name_text) < 64:
                    self.recording_name_text += character
            return
        if self.project_name_mode is not None:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.finish_project_name()
                if (not self._legacy_page_override
                        and self.router.current == "project_name"):
                    self.router.back()
            elif key == pygame.K_ESCAPE:
                self.project_name_mode = None
                if (not self._legacy_page_override
                        and self.router.current == "project_name"):
                    self.router.back()
            elif key == pygame.K_BACKSPACE:
                self.project_name_text = self.project_name_text[:-1]
            elif key == pygame.K_SPACE and self.project_name_text:
                if len(self.project_name_text) < 48 and not self.project_name_text.endswith(" "):
                    self.project_name_text += " "
            else:
                character = pygame.key.name(key).upper()
                if len(character) == 1 and character.isalnum() and len(self.project_name_text) < 48:
                    self.project_name_text += character
            return
        if key == pygame.K_F10:
            self.running = False
        elif key == pygame.K_ESCAPE:
            if hasattr(self, "router") and self.router.back():
                if self.router.current in ROOT_ROUTES:
                    self.set_root_route(self.router.current)
            elif hasattr(self, "router"):
                self.set_root_route("play")
            else:
                self.page = 0
        elif key == pygame.K_TAB:
            if hasattr(self, "router"):
                current = self.router.root
                self.set_root_route(ROOT_ROUTES[(ROOT_ROUTES.index(current) + 1) % len(ROOT_ROUTES)])
            else:
                self.page = (self.page + 1) % 5
        elif key == pygame.K_SPACE:
            self.toggle("freeze")
        elif key == pygame.K_1:
            self.toggle("demo")
        elif key in (pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5):
            self.select_bank(key - pygame.K_2)
        elif key == pygame.K_r:
            self.action("record_request")
        elif key == pygame.K_F9:
            self.toggle_output_recording()
        elif key == pygame.K_F8:
            self.cycle_event_direction()
        elif key == pygame.K_o:
            self.action("overdub_request")
        elif key == pygame.K_p:
            self.toggle("loop_play")
        elif key == pygame.K_u:
            self.action("undo")
        elif key == pygame.K_y:
            self.toggle("loop_reverse")
        elif key == pygame.K_l:
            self.toggle("loop_route")
        elif key == pygame.K_BACKSPACE:
            self.action("clear")
        elif key in (pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9):
            self.set_value("preset_slot", key - pygame.K_6)
            self.recall_layer_preset(int(self.state["preset_slot"]))
            self.action("preset_recall")
            self.pending_motion_recall = (int(self.state["preset_slot"]), time.monotonic() + 0.12)
        elif key == pygame.K_0:
            self.action("preset_save")
            self.save_motion_preset()
            self.save_layer_preset()
        elif key in (pygame.K_q, pygame.K_w):
            self.set_value("grain", 100 if key == pygame.K_q else 420)
        elif key in (pygame.K_a, pygame.K_s):
            self.set_value("mix", 0.35 if key == pygame.K_a else 0.85)
        elif key in (pygame.K_z, pygame.K_x):
            self.set_value("feedback", 0.55 if key == pygame.K_z else 0.9)
        elif key in (pygame.K_c, pygame.K_v):
            self.set_value("space", 0.2 if key == pygame.K_c else 0.75)
        elif key in (pygame.K_f, pygame.K_g):
            self.set_value("tone", 80 if key == pygame.K_f else 110)
        elif key in (pygame.K_b, pygame.K_n):
            self.set_value("pitch", -12 if key == pygame.K_b else 12)
            self.set_value("pitchmix", 0.35)
        elif key in (pygame.K_d, pygame.K_e):
            self.set_value("density", 0.3 if key == pygame.K_d else 0.9)
        elif key in (pygame.K_i, pygame.K_k):
            self.set_value("onset", 0.3 if key == pygame.K_i else 0.85)
        elif key == pygame.K_t:
            now = time.monotonic()
            self.tap_times = [s for s in self.tap_times if now - s < 3.0]
            self.tap_times.append(now)
            if len(self.tap_times) >= 2:
                intervals = [b - a for a, b in zip(self.tap_times[:-1], self.tap_times[1:])]
                bpm = max(40, min(200, 60 / (sum(intervals) / len(intervals))))
                self.set_value("bpm", round(bpm))

    def process_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.keydown(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pygame.mouse.set_visible(True)
                self.pointer_down(event.pos)
            elif event.type == pygame.MOUSEMOTION and self.drag:
                self.pointer_move(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.pointer_up()

    def update(self):
        now = time.monotonic()
        self.update_motion(now)
        if (self.calibration_started is not None
                and now - self.calibration_started >= INPUT_CALIBRATION_SECONDS):
            self.finish_input_calibration()
        if self.press_target in ("clear", "layer2_clear"):
            self.clear_progress = min(1.0, (now - self.press_started) / 1.2)
            if self.clear_progress >= 1.0:
                layer2 = self.press_target == "layer2_clear"
                self.action(self.press_target)
                prefix = "layer2_" if layer2 else "loop_"
                suffixes = ("record", "play", "armed", "phase")
                for k in (prefix + suffix for suffix in suffixes):
                    self.state[k] = 0.0
                self.state["layer2_overdub_active" if layer2 else "overdub_active"] = 0.0
                self.state["layer2_undo_valid" if layer2 else "undo_valid"] = 0.0
                self.state[prefix + "ms"] = 1000.0
                self.press_target = None
                self.clear_progress = 0.0
        if self.pending_layer_print is not None:
            deadline, source = self.pending_layer_print
            if now >= deadline:
                self.action("layer2_record_request")
                self.state["layer2_record"] = 0.0
                self.state["layer2_play"] = 1.0
                self.set_value("layer_crossfade", 1.0)
                if source == 2:
                    self.set_value("loop_mute", 1.0)
                self.pending_layer_print = None
        if self.pending_project_audio is not None:
            deadline, operation, path = self.pending_project_audio
            if now >= deadline:
                self.pending_project_audio = None
                path_text = str(path)
                if (path_text.isascii() and not any(ch.isspace() for ch in path_text)
                        and ";" not in path_text and "," not in path_text):
                    self.send(f"action {operation} symbol {path_text}")
                else:
                    self.project_message = "PROJECT PATH CANNOT CONTAIN SPACES"
        if (self.pending_recording_refresh is not None
                and now >= self.pending_recording_refresh):
            self.pending_recording_refresh = None
            self.refresh_recordings(self.output_record_path)
        if now - self.last_sync > 2.0:
            self.sync()
        if self.autosave.control_due(now):
            try:
                self.recovery_journal.checkpoint(
                    self.session_snapshot(), self.motion.to_dict(),
                    self.current_project_id, effects=self.effect_snapshot(), clean=False,
                )
            except OSError:
                self.flash("recovery_error")
            else:
                self.autosave.controls_saved(now)
        if self.autosave.audio_due(now) and self.pending_project_audio is None:
            self.recovery_journal.prepare_audio_checkpoint()
            self.send("action transition")
            self.pending_project_audio = (
                now + 0.07, "project_save", self.recovery_journal.root
            )
            self.autosave.audio_saved(now)
        if self.state.get("output_recording", 0) >= 0.5:
            if self.output_record_started is not None:
                elapsed = int(now - self.output_record_started)
                self.state["output_record_seconds"] = max(
                    self.state.get("output_record_seconds", 0), elapsed
                )
            if now - self.last_record_storage_check >= 2.0:
                self.last_record_storage_check = now
                if (self.output_record_started is not None
                        and now - self.output_record_started >= 2.0
                        and self.output_record_path is not None
                        and not self.output_record_path.exists()):
                    self.stop_output_recording("RECORD FILE WAS NOT CREATED")
                    return
                try:
                    free = shutil.disk_usage(self.recording_dir).free
                except OSError:
                    self.stop_output_recording("STORAGE UNAVAILABLE")
                else:
                    if free < MIN_RECORD_CONTINUE_FREE:
                        self.stop_output_recording("DISK FULL — RECORDING STOPPED")

    def run(self):
        self.sync()
        try:
            while self.running:
                self.receive()
                self.process_events()
                self.update()
                self.draw()
                self.clock.tick(20)
        finally:
            if self.state.get("previewing", 0.0) >= 0.5:
                self.stop_recording_preview()
                time.sleep(0.04)
            if self.state.get("output_recording", 0) >= 0.5:
                self.stop_output_recording()
                time.sleep(0.12)
            recovery_path = str(self.recovery_journal.root)
            if (recovery_path.isascii() and not any(ch.isspace() for ch in recovery_path)
                    and ";" not in recovery_path and "," not in recovery_path):
                self.recovery_journal.prepare_audio_checkpoint()
                self.send("action transition")
                self.send(f"action project_save symbol {recovery_path}")
                time.sleep(0.16)
            try:
                self.recovery_journal.checkpoint(
                    self.session_snapshot(), self.motion.to_dict(),
                    self.current_project_id, effects=self.effect_snapshot(), clean=True,
                )
            except OSError:
                pass
            self.rx.close()
            self.tx.close()
            pygame.quit()
        return 0


if __name__ == "__main__":
    try:
        raise SystemExit(PocketcosmUI().run())
    except KeyboardInterrupt:
        raise SystemExit(0)
