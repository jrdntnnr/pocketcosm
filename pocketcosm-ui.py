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
)
from pocketcosm_layers import (
    DEFAULT_LAYER_PRESET_PATH,
    LAYER_STATE_DEFAULTS,
    LayerPresetStore,
    layer_snapshot,
)
from pocketcosm_projects import PROJECT_STATE_KEYS, ProjectError, ProjectManager
from pocketcosm_recovery import AutosaveScheduler, RecoveryJournal
from pocketcosm_recordings import RecordingError, RecordingLibrary
from pocketcosm_midi import MIDI_DESTINATIONS, MidiMappingEngine, MidiMappingStore


WIDTH, HEIGHT = 640, 480
PD_HOST, PD_PORT = "127.0.0.1", 9001
UI_PORT = 9002
FONT_DIR = os.path.join(PROJECT_DIR, "fonts")
DEFAULT_RECORDING_DIR = pathlib.Path.home() / "Music" / "Pocketcosm"
DEFAULT_MOTION_PRESET_PATH = pathlib.Path(__file__).with_name("motion-presets.json")
DEFAULT_PROJECT_ROOT = pathlib.Path(__file__).with_name("projects")
DEFAULT_MIDI_MAPPING_PATH = pathlib.Path(__file__).with_name("midi-mappings.json")
DEFAULT_RECOVERY_ROOT = pathlib.Path(__file__).with_name("recovery")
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
        {"grain": 460, "subdivision": 0.75, "feedback": 0.62, "space": 0.58, "mix": 0.91, "tone": 90},
        {"grain": 460, "subdivision": 0.75, "feedback": 0.62, "space": 0.52, "mix": 0.91, "tone": 94},
        {"grain": 260, "subdivision": 0.5, "feedback": 0.54, "space": 0.42, "mix": 0.93, "tone": 102},
        {"grain": 95, "subdivision": 0.333333, "feedback": 0.68, "space": 0.48, "mix": 0.95, "tone": 96},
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
        {"grain": 95, "bpm": 112, "subdivision": 0.5, "density": 0.46, "onset": 0.72, "feedback": 0.38, "space": 0.20, "tone": 110, "mix": 0.91},
        {"grain": 55, "bpm": 124, "subdivision": 0.25, "density": 0.70, "onset": 0.76, "feedback": 0.52, "space": 0.28, "tone": 104, "mix": 0.94},
        {"grain": 42, "bpm": 136, "subdivision": 0.25, "density": 0.86, "onset": 0.82, "feedback": 0.62, "space": 0.38, "tone": 96, "mix": 0.96},
        {"grain": 135, "bpm": 108, "subdivision": 0.333333, "density": 0.58, "onset": 0.66, "feedback": 0.72, "space": 0.52, "tone": 88, "mix": 0.95},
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
        {"bpm": 104, "subdivision": 0.5, "feedback": 0.38, "space": 0.22, "mix": 0.84, "tone": 110},
        {"bpm": 112, "subdivision": 0.5, "feedback": 0.48, "space": 0.30, "mix": 0.88, "tone": 106},
        {"bpm": 120, "subdivision": 0.333333, "feedback": 0.58, "space": 0.38, "mix": 0.92, "tone": 100},
        {"bpm": 126, "subdivision": 0.25, "feedback": 0.68, "space": 0.48, "mix": 0.95, "tone": 94},
    ),
    (
        {"bpm": 146, "subdivision": 0.25, "feedback": 0.84, "space": 0.72, "mix": 0.96, "tone": 86},
        {"bpm": 118, "subdivision": 0.333333, "feedback": 0.72, "space": 0.58, "mix": 0.94, "tone": 92},
        {"bpm": 96, "subdivision": 0.5, "feedback": 0.78, "space": 0.68, "mix": 0.96, "tone": 82},
        {"bpm": 72, "subdivision": 0.75, "feedback": 0.88, "space": 0.82, "mix": 0.98, "tone": 76},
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
# Sound params remembered per engine (Phase 16 per-effect memory).
PARAM_KEYS = ("grain", "delay", "bpm", "pitch", "pitchmix", "texture",
              "density", "onset", "tone", "feedback", "space", "mix",
              "ambient_time", "ambient_evolution", "ambient_regenerate")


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
        self.page = 0
        self.loop_view = 0
        self.bank = 1
        self.bank_effect = [0, 0, 0, 0]
        self.effect_variation = [[0 for _ in effects] for effects in BANK_EFFECTS]
        self.preset_bank = 0
        self.reference_mode = False
        self.edit_view = 0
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
            self.state, self.motion.to_dict(), self.current_project_id, clean=False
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
        self.send(f"set {key} {value:.6g}")
        self.previous[key] = value
        if hasattr(self, "autosave") and key in PROJECT_STATE_KEYS:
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

    def selected_midi_target(self):
        return MIDI_DESTINATIONS[
            max(0, min(self.midi_target_index, len(MIDI_DESTINATIONS) - 1))
        ][0]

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
                    if target.startswith("ambient_") and target != "ambient_capture":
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
        snapshot.update(self.motion_base)
        return snapshot

    def save_motion_preset(self):
        try:
            self.motion_store.save_slot(
                int(self.state["preset_slot"]), self.motion, self.session_snapshot()
            )
        except OSError:
            self.flash("motion_error")

    def recall_reference(self, slot):
        slot = int(slot)
        if not 0 <= slot < REFERENCE_PRESET_COUNT:
            return False
        self.set_value("preset_slot", slot)
        self.set_value("ambient_seed", REFERENCE_SEEDS[slot])
        self.action_value("reference_recall", slot)
        self.flash("reference_recall")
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
                name, self.session_snapshot(), motion=self.motion.to_dict()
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
                project["id"], self.session_snapshot(), motion=self.motion.to_dict()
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
        self.motion = replacement
        self.motion_sent = {}
        self.motion_discrete = None
        self.motion_was_active = False
        self.motion_base = {key: self.state[key] for key in PARAM_KEYS}

    def capture_motion_scene(self, name):
        self.motion.capture_scene(name, self.motion_snapshot())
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
        signature = tuple(sorted(discrete.items())) if discrete else None
        if signature != self.motion_discrete:
            if discrete:
                self.action("transition")
                for key in ("mode", "variant", "effect_variation", "subdivision", "reverb_style"):
                    if key in discrete:
                        self.set_value(key, discrete[key])
            self.motion_discrete = signature

        mode = int(self.state["mode"]) % len(XY_SPECS)
        xy_spec = self.performance_xy_spec()
        effective = self.motion.tick(
            now,
            self.motion_base,
            self.motion_base.get("bpm", self.state["bpm"]),
            max(self.state.get("inmeter_l", -100), self.state.get("inmeter_r", -100)),
            xy_spec,
        )
        for key, value in effective.items():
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
                    if key in PARAM_KEYS:
                        sent = self.motion_sent.get(key)
                        is_motion_echo = (
                            self.motion.active and sent is not None
                            and abs(value - sent) <= max(1e-5, abs(sent) * 1e-5)
                        )
                        if not is_motion_echo:
                            self.motion_base[key] = value
                    self.state[key] = value
                    self.previous[key] = value
                    if (key in PROJECT_STATE_KEYS and not is_motion_echo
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

    def active_variation(self, identity=None):
        identity = self.active_effect() if identity is None else identity
        if identity is None or identity[0] not in VARIATION_NAMES_BY_BANK:
            return 0
        bank, effect = identity
        return self.effect_variation[bank][effect]

    def remember_current_sound(self):
        identity = self.active_effect()
        if identity is None:
            return
        values = {key: self.state[key] for key in PARAM_KEYS}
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
        current = self.active_effect()
        if current is not None:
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
            values = self.variation_mem.get(
                (bank, effect, variation),
                VARIATION_MACROS_BY_BANK[bank][effect][variation],
            )
        else:
            self.set_value("effect_variation", 0)
            values = self.effect_mem.get(target, VARIANTS[mode][variant])
        for key, value in values.items():
            self.set_value(key, value)
        self.sub[mode] = variant
        self.bank = bank
        self.bank_effect[bank] = effect

    def select_bank(self, bank):
        """Change bank and recall its most recently selected canonical effect."""
        self.select_effect(bank, self.bank_effect[bank])

    def select_variation(self, variation):
        """Select and restore one of four bank-specific DSP behaviors."""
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
        values = self.variation_mem.get(
            (bank, effect, variation),
            VARIATION_MACROS_BY_BANK[bank][effect][variation],
        )
        for key, value in values.items():
            self.set_value(key, value)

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
        L = {"field": pygame.Rect(18, 66, 604, 42)}
        key_width = (604 - 8 * 9) // 10
        L["keys"] = [
            pygame.Rect(18 + col * (key_width + 8), 121 + row * 58, key_width, 48)
            for row in range(3) for col in range(10)
        ]
        L["space"] = pygame.Rect(18, 302, 284, 52)
        L["back"] = pygame.Rect(314, 302, 92, 52)
        L["cancel"] = pygame.Rect(418, 302, 92, 52)
        L["ok"] = pygame.Rect(522, 302, 100, 52)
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

    def loop_keys(self):
        if self.loop_view == 1:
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
        self.text("RENAME RECORDING", (18, 60), "bold", 11, MUTED)
        self.led((self.recording_name_text or "_")[-38:], L["field"].center, 15, "center")
        characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
        for rect, character in zip(L["keys"], characters):
            self.lamp(rect, TEAL if character.isalpha() else BLUE, "off", character,
                      15, radius=6)
        self.lamp(L["space"], PURPLE, "off", "HYPHEN", 13, radius=7)
        self.lamp(L["back"], ORANGE, "off", "⌫", 20, radius=7)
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
        self.text("NEW PROJECT NAME" if self.project_name_mode == "new" else "RENAME PROJECT",
                  (18, 60), "bold", 11, MUTED)
        self.led((self.project_name_text or "_")[-38:], L["field"].center, 15, "center")
        characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234"
        for rect, character in zip(L["keys"], characters):
            self.lamp(rect, TEAL if character.isalpha() else BLUE, "off", character,
                      15, radius=6)
        self.lamp(L["space"], PURPLE, "off", "SPACE", 14, radius=7)
        self.lamp(L["back"], ORANGE, "off", "⌫", 20, radius=7)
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
            page_count = max(1, math.ceil(len(MIDI_DESTINATIONS) / page_size))
            self.midi_page_index %= page_count
            start = self.midi_page_index * page_size
            visible = MIDI_DESTINATIONS[start:start + page_size]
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

    # ============ INPUT ======================================================
    def _fader_value(self, rect, spec, x):
        k, label, lo, hi, c, unit, curve = spec
        amount = max(0.0, min(1.0, (x - rect.x) / rect.width))
        value = self.denormalized(lo, hi, amount, curve)
        if k in ("bpm", "pitch", "tone"):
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
                        self.motion.cycle_route_target(index)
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
                    self.motion.cycle_expression_target()
                    self.mark_motion_dirty()
                elif L["clear_scenes"].collidepoint(pos):
                    self.motion.scenes = {"A": None, "B": None}
                    self.motion.morph = 0.0
                    self.motion_discrete = None
                    self.mark_motion_dirty()
            else:
                page_size = 4
                start = self.midi_page_index * page_size
                for offset, rect in enumerate(L["midi_rows"]):
                    index = start + offset
                    if rect.collidepoint(pos) and index < len(MIDI_DESTINATIONS):
                        self.midi_target_index = index
                        return
                if L["midi_page"].collidepoint(pos):
                    page_count = max(1, math.ceil(len(MIDI_DESTINATIONS) / page_size))
                    self.midi_page_index = (self.midi_page_index + 1) % page_count
                    self.midi_target_index = min(
                        self.midi_page_index * page_size, len(MIDI_DESTINATIONS) - 1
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
                        self.midi_message = f"MOVE A CONTROL FOR {MIDI_DESTINATIONS[self.midi_target_index][1]}"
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
        elif self.drag and self.drag[0] == "xy" and self.motion.gesture_recording:
            self.motion.stop_gesture(time.monotonic())
            self.mark_motion_dirty()
        self.drag = None
        self.press_target = None
        self.clear_progress = 0.0

    def keydown(self, key):
        if self.recording_name_mode:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.finish_recording_name()
            elif key == pygame.K_ESCAPE:
                self.recording_name_mode = False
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
            elif key == pygame.K_ESCAPE:
                self.project_name_mode = None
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
            self.page = 0
        elif key == pygame.K_TAB:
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
                    self.current_project_id, clean=False,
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
                    self.current_project_id, clean=True,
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
