#!/usr/bin/env python3
"""Control-rate performance motion for Pocketcosm.

The audio engine keeps ownership of its stable preset values.  This module
layers tempo LFOs, envelope following, random sample-and-hold, recorded XY
gestures, expression control, and A/B scene interpolation over those values.
It deliberately has no pygame or Pure Data dependency so its behavior can be
tested headlessly.
"""

from __future__ import annotations

import json
import math
import os
import pathlib
import random

from pocketcosm_effects import EFFECT_SCHEMAS, normalize_effect_document
from pocketcosm_legacy import legacy_schema, normalize_legacy_values


PARAM_KEYS = (
    "grain", "delay", "bpm", "pitch", "pitchmix", "texture",
    "density", "onset", "tone", "feedback", "space", "mix",
    "ambient_time", "ambient_evolution", "ambient_regenerate",
    "ambient_particle_life", "ambient_attack", "ambient_release",
    "ambient_width", "ambient_diffusion_depth", "ambient_damping",
    "ambient_pitch_probability", "ambient_harmonic_level",
    "bloom_harmonic_interval",
    "tunnel_cycle_period", "tunnel_scan_direction",
    "tunnel_descent_interval", "tunnel_resonance",
    "constellation_particle_rate", "constellation_reverse_chance",
    "mosaic_fragment_size", "mosaic_position_jitter", "mosaic_reverse_chance",
    "seq_length", "seq_direction", "seq_rotation", "seq_swing",
    "glide_start", "glide_end", "glide_direction", "glide_rate",
    "glide_curve", "glide_quantize", "glide_deviation",
    "glide_overlap", "glide_stereo_phase",
    "micro_capture_position", "micro_capture_jitter",
    "micro_reverse_chance", "micro_pitch_set", "micro_repeat_count",
    "micro_repeat_decay", "micro_pan", "micro_spread",
    "blocks_length", "blocks_size_jitter", "blocks_gate_attack",
    "blocks_gate_release", "blocks_stereo_offset", "blocks_reverse_chance",
    "blocks_pitch_chance", "blocks_pitch_range", "blocks_swing",
    "blocks_repeat_count", "blocks_repeat_spacing", "blocks_repeat_decay",
    "interrupt_gate_depth", "interrupt_gate_length",
    "interrupt_burst_count", "interrupt_burst_rate",
    "interrupt_probability", "interrupt_retrigger_policy",
    "interrupt_stereo_alternation", "interrupt_attack",
    "interrupt_release", "interrupt_swing",
    "pattern_left_division", "pattern_right_division", "pattern_tap_count",
    "pattern_tap_1_level", "pattern_tap_1_pan",
    "pattern_tap_2_level", "pattern_tap_2_pan",
    "pattern_tap_3_level", "pattern_tap_3_pan",
    "pattern_tap_4_level", "pattern_tap_4_pan",
    "pattern_length", "pattern_rotation", "pattern_direction",
    "pattern_swing", "pattern_diffusion", "pattern_width", "pattern_damping",
    "warp_pitch_interval", "warp_pitch_depth", "warp_delay_min",
    "warp_delay_max", "warp_mod_rate", "warp_mod_depth",
    "warp_mod_waveform", "warp_resonance", "warp_stereo_phase",
    "warp_width", "warp_damping", "warp_drive", "warp_wow",
    "warp_flutter", "warp_makeup",
    "reverse_window", "reverse_read_offset", "reverse_speed_ratio",
    "reverse_direction", "reverse_crossfade", "reverse_envelope",
    "reverse_stereo_offset", "reverse_feedback_send",
    "arp_gate", "arp_voice_mix", "arp_length", "arp_swing",
)

PARAM_SPECS = {
    "grain": (40.0, 1000.0, "log"),
    "delay": (20.0, 1800.0, "log"),
    "bpm": (40.0, 200.0, "lin"),
    "pitch": (-24.0, 24.0, "lin"),
    "pitchmix": (0.0, 1.0, "lin"),
    "texture": (0.0, 1.0, "lin"),
    "density": (0.0, 1.0, "lin"),
    "onset": (0.0, 1.0, "lin"),
    "tone": (50.0, 120.0, "lin"),
    "feedback": (0.0, 0.97, "lin"),
    "space": (0.0, 1.0, "lin"),
    "mix": (0.0, 1.0, "lin"),
    "ambient_time": (0.0, 1.0, "lin"),
    "ambient_evolution": (0.0, 1.0, "lin"),
    "ambient_regenerate": (0.0, 1.0, "lin"),
    "ambient_particle_life": (0.25, 2.0, "lin"),
    "ambient_attack": (10.0, 2000.0, "log"),
    "ambient_release": (50.0, 6000.0, "log"),
    "ambient_width": (0.0, 1.0, "lin"),
    "ambient_diffusion_depth": (0.0, 1.0, "lin"),
    "ambient_damping": (0.0, 1.0, "lin"),
    "ambient_pitch_probability": (0.0, 1.0, "lin"),
    "ambient_harmonic_level": (0.0, 1.0, "lin"),
    "bloom_harmonic_interval": (-12.0, 12.0, "lin"),
    "tunnel_cycle_period": (2000.0, 30000.0, "log"),
    "tunnel_scan_direction": (-1.0, 1.0, "lin"),
    "tunnel_descent_interval": (-24.0, 0.0, "lin"),
    "tunnel_resonance": (0.0, 1.0, "lin"),
    "constellation_particle_rate": (0.25, 4.0, "log"),
    "constellation_reverse_chance": (0.0, 1.0, "lin"),
    "mosaic_fragment_size": (120.0, 6000.0, "log"),
    "mosaic_position_jitter": (0.2, 1.0, "lin"),
    "mosaic_reverse_chance": (0.0, 1.0, "lin"),
    "seq_length": (1.0, 16.0, "lin"),
    "seq_direction": (0.0, 3.0, "lin"),
    "seq_rotation": (0.0, 15.0, "lin"),
    "seq_swing": (0.0, 0.75, "lin"),
    "glide_start": (-24.0, 24.0, "lin"),
    "glide_end": (-24.0, 24.0, "lin"),
    "glide_direction": (0.0, 3.0, "lin"),
    "glide_rate": (0.125, 4.0, "log"),
    "glide_curve": (-1.0, 1.0, "lin"),
    "glide_quantize": (0.0, 4.0, "lin"),
    "glide_deviation": (0.0, 12.0, "lin"),
    "glide_overlap": (0.0, 1.0, "lin"),
    "glide_stereo_phase": (0.0, 1.0, "lin"),
    "micro_capture_position": (0.0, 1.0, "lin"),
    "micro_capture_jitter": (0.0, 1.0, "lin"),
    "micro_reverse_chance": (0.0, 1.0, "lin"),
    "micro_pitch_set": (0.0, 4.0, "lin"),
    "micro_repeat_count": (1.0, 8.0, "lin"),
    "micro_repeat_decay": (0.0, 0.95, "lin"),
    "micro_pan": (-1.0, 1.0, "lin"),
    "micro_spread": (0.0, 1.0, "lin"),
    "blocks_length": (1.0, 16.0, "lin"),
    "blocks_size_jitter": (0.0, 1.0, "lin"),
    "blocks_gate_attack": (1.0, 100.0, "log"),
    "blocks_gate_release": (5.0, 500.0, "log"),
    "blocks_stereo_offset": (0.0, 1.0, "lin"),
    "blocks_reverse_chance": (0.0, 1.0, "lin"),
    "blocks_pitch_chance": (0.0, 1.0, "lin"),
    "blocks_pitch_range": (0.0, 24.0, "lin"),
    "blocks_swing": (0.0, 0.75, "lin"),
    "blocks_repeat_count": (1.0, 8.0, "lin"),
    "blocks_repeat_spacing": (5.0, 500.0, "log"),
    "blocks_repeat_decay": (0.0, 0.95, "lin"),
    "interrupt_gate_depth": (0.0, 1.0, "lin"),
    "interrupt_gate_length": (0.05, 1.0, "lin"),
    "interrupt_burst_count": (1.0, 12.0, "lin"),
    "interrupt_burst_rate": (10.0, 500.0, "log"),
    "interrupt_probability": (0.0, 1.0, "lin"),
    "interrupt_retrigger_policy": (0.0, 2.0, "lin"),
    "interrupt_stereo_alternation": (0.0, 1.0, "lin"),
    "interrupt_attack": (1.0, 50.0, "log"),
    "interrupt_release": (1.0, 200.0, "log"),
    "interrupt_swing": (0.0, 0.75, "lin"),
    "pattern_left_division": (0.125, 4.0, "log"),
    "pattern_right_division": (0.125, 4.0, "log"),
    "pattern_tap_count": (1.0, 4.0, "lin"),
    "pattern_tap_1_level": (0.0, 1.0, "lin"),
    "pattern_tap_1_pan": (-1.0, 1.0, "lin"),
    "pattern_tap_2_level": (0.0, 1.0, "lin"),
    "pattern_tap_2_pan": (-1.0, 1.0, "lin"),
    "pattern_tap_3_level": (0.0, 1.0, "lin"),
    "pattern_tap_3_pan": (-1.0, 1.0, "lin"),
    "pattern_tap_4_level": (0.0, 1.0, "lin"),
    "pattern_tap_4_pan": (-1.0, 1.0, "lin"),
    "pattern_length": (1.0, 16.0, "lin"),
    "pattern_rotation": (0.0, 15.0, "lin"),
    "pattern_direction": (0.0, 3.0, "lin"),
    "pattern_swing": (0.0, 0.75, "lin"),
    "pattern_diffusion": (0.0, 1.0, "lin"),
    "pattern_width": (0.0, 1.0, "lin"),
    "pattern_damping": (0.0, 1.0, "lin"),
    "warp_pitch_interval": (-24.0, 24.0, "lin"),
    "warp_pitch_depth": (0.0, 1.0, "lin"),
    "warp_delay_min": (8.0, 1200.0, "log"),
    "warp_delay_max": (20.0, 2400.0, "log"),
    "warp_mod_rate": (0.03, 8.0, "log"),
    "warp_mod_depth": (0.0, 1.0, "lin"),
    "warp_mod_waveform": (0.0, 3.0, "lin"),
    "warp_resonance": (0.0, 1.0, "lin"),
    "warp_stereo_phase": (0.0, 1.0, "lin"),
    "warp_width": (0.0, 1.0, "lin"),
    "warp_damping": (0.0, 1.0, "lin"),
    "warp_drive": (0.0, 1.0, "lin"),
    "warp_wow": (0.0, 1.0, "lin"),
    "warp_flutter": (0.0, 1.0, "lin"),
    "warp_makeup": (0.25, 2.0, "log"),
    "reverse_window": (120.0, 2400.0, "log"),
    "reverse_read_offset": (5.0, 3000.0, "log"),
    "reverse_speed_ratio": (0.25, 2.0, "log"),
    "reverse_direction": (0.0, 1.0, "lin"),
    "reverse_crossfade": (10.0, 500.0, "log"),
    "reverse_envelope": (0.0, 1.0, "lin"),
    "reverse_stereo_offset": (0.0, 120.0, "lin"),
    "reverse_feedback_send": (0.0, 0.9, "lin"),
    "arp_gate": (0.05, 1.0, "lin"),
    "arp_voice_mix": (0.0, 1.0, "lin"),
    "arp_length": (1.0, 16.0, "lin"),
    "arp_swing": (0.0, 0.75, "lin"),
}

PARAM_DEFAULTS = {
    "grain": 220.0, "delay": 480.0, "bpm": 100.0, "pitch": 0.0,
    "pitchmix": 0.0, "texture": 0.55, "density": 0.5, "onset": 0.5,
    "tone": 110.0, "feedback": 0.45, "space": 0.3, "mix": 0.82,
    "ambient_time": 0.1875, "ambient_evolution": 0.5,
    "ambient_regenerate": 0.45, "ambient_particle_life": 1.0,
    "ambient_attack": 320.0, "ambient_release": 1800.0,
    "ambient_width": 0.85, "ambient_diffusion_depth": 0.72,
    "ambient_damping": 0.35, "ambient_pitch_probability": 1.0,
    "ambient_harmonic_level": 1.0, "bloom_harmonic_interval": 12.0,
    "tunnel_cycle_period": 12000.0, "tunnel_scan_direction": -1.0,
    "tunnel_descent_interval": -12.0, "tunnel_resonance": 0.45,
    "constellation_particle_rate": 1.0,
    "constellation_reverse_chance": 0.5,
    "mosaic_fragment_size": 1800.0, "mosaic_position_jitter": 1.0,
    "mosaic_reverse_chance": 0.0,
    "seq_length": 16.0, "seq_direction": 0.0,
    "seq_rotation": 0.0, "seq_swing": 0.0,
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
    "arp_gate": 0.72, "arp_voice_mix": 0.82,
    "arp_length": 8.0, "arp_swing": 0.0,
}

ROUTE_SOURCES = ("OFF", "LFO 1", "LFO 2", "ENVELOPE", "RANDOM")
ROUTE_TARGETS = (
    "EVOLUTION", "REGENERATE", "TIME", "PITCH", "FEEDBACK",
    "MIX", "SPACE", "TONE", "GRAIN", "MEMORY",
    "ARP GATE", "ARP VOICE", "ARP LENGTH", "ARP SWING",
    "PARTICLE LIFE", "ATTACK", "RELEASE", "WIDTH", "DIFFUSION",
    "DAMPING", "PITCH CHANCE", "HARMONICS",
    "BLOOM INTERVAL",
    "TUNNEL PERIOD", "TUNNEL DIRECTION", "TUNNEL DESCENT", "TUNNEL RESONANCE",
    "PARTICLE RATE", "REVERSE CHANCE",
    "FRAGMENT SIZE", "POSITION JITTER", "MOSAIC REVERSE",
    "SEQ LENGTH", "SEQ DIRECTION", "SEQ ROTATION", "SEQ SWING",
    "GLIDE START", "GLIDE END", "GLIDE DIRECTION", "GLIDE RATE",
    "GLIDE CURVE", "GLIDE QUANTIZE", "GLIDE DEVIATION",
    "GLIDE OVERLAP", "GLIDE STEREO",
    "MEMORY POSITION", "MEMORY JITTER", "MICRO REVERSE", "MICRO PITCH SET",
    "REPEAT COUNT", "REPEAT DECAY", "MICRO PAN", "MICRO SPREAD",
    "BLOCKS LENGTH", "BLOCKS JITTER", "BLOCKS ATTACK", "BLOCKS RELEASE",
    "BLOCKS OFFSET", "BLOCKS REVERSE", "BLOCKS PITCH CHANCE",
    "BLOCKS PITCH RANGE", "BLOCKS SWING", "BLOCKS REPEATS",
    "BLOCKS SPACING", "BLOCKS DECAY",
    "INTERRUPT DEPTH", "INTERRUPT LENGTH", "INTERRUPT COUNT",
    "INTERRUPT RATE", "INTERRUPT PROBABILITY", "INTERRUPT RETRIGGER",
    "INTERRUPT STEREO", "INTERRUPT ATTACK", "INTERRUPT RELEASE",
    "INTERRUPT SWING",
    "PATTERN LEFT DIV", "PATTERN RIGHT DIV", "PATTERN TAPS",
    "PATTERN TAP 1 LEVEL", "PATTERN TAP 1 PAN",
    "PATTERN TAP 2 LEVEL", "PATTERN TAP 2 PAN",
    "PATTERN TAP 3 LEVEL", "PATTERN TAP 3 PAN",
    "PATTERN TAP 4 LEVEL", "PATTERN TAP 4 PAN",
    "PATTERN LENGTH", "PATTERN ROTATION", "PATTERN DIRECTION",
    "PATTERN SWING", "PATTERN DIFFUSION", "PATTERN WIDTH", "PATTERN DAMPING",
    "WARP PITCH", "WARP PITCH DEPTH", "WARP DELAY MIN", "WARP DELAY MAX",
    "WARP MOD RATE", "WARP MOD DEPTH", "WARP MOD SHAPE", "WARP RESONANCE",
    "WARP STEREO PHASE", "WARP WIDTH", "WARP DAMPING", "WARP DRIVE",
    "WARP WOW", "WARP FLUTTER", "WARP MAKEUP",
    "REVERSE WINDOW", "REVERSE OFFSET", "REVERSE SPEED", "REVERSE DIRECTION",
    "REVERSE CROSSFADE", "REVERSE ENVELOPE", "REVERSE STEREO",
    "REVERSE FEEDBACK",
)
LFO_DIVISIONS = (
    ("4 BAR", 1.0 / 16.0),
    ("2 BAR", 1.0 / 8.0),
    ("1 BAR", 1.0 / 4.0),
    ("1/2", 1.0 / 2.0),
    ("1/4", 1.0),
    ("1/8", 2.0),
    ("1/16", 4.0),
)
RANDOM_DIVISIONS = (
    ("1 BAR", 4.0), ("1/2", 2.0), ("1/4", 1.0),
    ("1/8", 0.5), ("1/16", 0.25),
)
EXPRESSION_TARGETS = ("OFF", "MORPH") + ROUTE_TARGETS

# Motion stores destinations as stable indices for backward-compatible preset
# files.  This mapping lets the UI expose only destinations the current effect
# actually consumes while retaining those on-disk indices.
TARGET_PARAMETER_KEYS = {
    "EVOLUTION": "ambient_evolution", "REGENERATE": "ambient_regenerate",
    "TIME": "ambient_time", "PITCH": "pitch", "FEEDBACK": "feedback",
    "MIX": "mix", "SPACE": "space", "TONE": "tone",
    "GRAIN": "grain", "MEMORY": "delay",
    "ARP GATE": "arp_gate", "ARP VOICE": "arp_voice_mix",
    "ARP LENGTH": "arp_length", "ARP SWING": "arp_swing",
    "PARTICLE LIFE": "ambient_particle_life",
    "ATTACK": "ambient_attack", "RELEASE": "ambient_release",
    "WIDTH": "ambient_width", "DIFFUSION": "ambient_diffusion_depth",
    "DAMPING": "ambient_damping", "PITCH CHANCE": "ambient_pitch_probability",
    "HARMONICS": "ambient_harmonic_level",
    "BLOOM INTERVAL": "bloom_harmonic_interval",
    "TUNNEL PERIOD": "tunnel_cycle_period",
    "TUNNEL DIRECTION": "tunnel_scan_direction",
    "TUNNEL DESCENT": "tunnel_descent_interval",
    "TUNNEL RESONANCE": "tunnel_resonance",
    "PARTICLE RATE": "constellation_particle_rate",
    "REVERSE CHANCE": "constellation_reverse_chance",
    "FRAGMENT SIZE": "mosaic_fragment_size",
    "POSITION JITTER": "mosaic_position_jitter",
    "MOSAIC REVERSE": "mosaic_reverse_chance",
    "SEQ LENGTH": "seq_length", "SEQ DIRECTION": "seq_direction",
    "SEQ ROTATION": "seq_rotation", "SEQ SWING": "seq_swing",
    "GLIDE START": "glide_start", "GLIDE END": "glide_end",
    "GLIDE DIRECTION": "glide_direction", "GLIDE RATE": "glide_rate",
    "GLIDE CURVE": "glide_curve", "GLIDE QUANTIZE": "glide_quantize",
    "GLIDE DEVIATION": "glide_deviation", "GLIDE OVERLAP": "glide_overlap",
    "GLIDE STEREO": "glide_stereo_phase",
    "MEMORY POSITION": "micro_capture_position",
    "MEMORY JITTER": "micro_capture_jitter",
    "MICRO REVERSE": "micro_reverse_chance", "MICRO PITCH SET": "micro_pitch_set",
    "REPEAT COUNT": "micro_repeat_count", "REPEAT DECAY": "micro_repeat_decay",
    "MICRO PAN": "micro_pan", "MICRO SPREAD": "micro_spread",
    "BLOCKS LENGTH": "blocks_length", "BLOCKS JITTER": "blocks_size_jitter",
    "BLOCKS ATTACK": "blocks_gate_attack", "BLOCKS RELEASE": "blocks_gate_release",
    "BLOCKS OFFSET": "blocks_stereo_offset", "BLOCKS REVERSE": "blocks_reverse_chance",
    "BLOCKS PITCH CHANCE": "blocks_pitch_chance",
    "BLOCKS PITCH RANGE": "blocks_pitch_range", "BLOCKS SWING": "blocks_swing",
    "BLOCKS REPEATS": "blocks_repeat_count", "BLOCKS SPACING": "blocks_repeat_spacing",
    "BLOCKS DECAY": "blocks_repeat_decay",
    "INTERRUPT DEPTH": "interrupt_gate_depth",
    "INTERRUPT LENGTH": "interrupt_gate_length", "INTERRUPT COUNT": "interrupt_burst_count",
    "INTERRUPT RATE": "interrupt_burst_rate",
    "INTERRUPT PROBABILITY": "interrupt_probability",
    "INTERRUPT RETRIGGER": "interrupt_retrigger_policy",
    "INTERRUPT STEREO": "interrupt_stereo_alternation",
    "INTERRUPT ATTACK": "interrupt_attack", "INTERRUPT RELEASE": "interrupt_release",
    "INTERRUPT SWING": "interrupt_swing",
    "PATTERN LEFT DIV": "pattern_left_division",
    "PATTERN RIGHT DIV": "pattern_right_division", "PATTERN TAPS": "pattern_tap_count",
    "PATTERN TAP 1 LEVEL": "pattern_tap_1_level", "PATTERN TAP 1 PAN": "pattern_tap_1_pan",
    "PATTERN TAP 2 LEVEL": "pattern_tap_2_level", "PATTERN TAP 2 PAN": "pattern_tap_2_pan",
    "PATTERN TAP 3 LEVEL": "pattern_tap_3_level", "PATTERN TAP 3 PAN": "pattern_tap_3_pan",
    "PATTERN TAP 4 LEVEL": "pattern_tap_4_level", "PATTERN TAP 4 PAN": "pattern_tap_4_pan",
    "PATTERN LENGTH": "pattern_length", "PATTERN ROTATION": "pattern_rotation",
    "PATTERN DIRECTION": "pattern_direction", "PATTERN SWING": "pattern_swing",
    "PATTERN DIFFUSION": "pattern_diffusion", "PATTERN WIDTH": "pattern_width",
    "PATTERN DAMPING": "pattern_damping",
    "WARP PITCH": "warp_pitch_interval", "WARP PITCH DEPTH": "warp_pitch_depth",
    "WARP DELAY MIN": "warp_delay_min", "WARP DELAY MAX": "warp_delay_max",
    "WARP MOD RATE": "warp_mod_rate", "WARP MOD DEPTH": "warp_mod_depth",
    "WARP MOD SHAPE": "warp_mod_waveform", "WARP RESONANCE": "warp_resonance",
    "WARP STEREO PHASE": "warp_stereo_phase", "WARP WIDTH": "warp_width",
    "WARP DAMPING": "warp_damping", "WARP DRIVE": "warp_drive",
    "WARP WOW": "warp_wow", "WARP FLUTTER": "warp_flutter",
    "WARP MAKEUP": "warp_makeup",
    "REVERSE WINDOW": "reverse_window", "REVERSE OFFSET": "reverse_read_offset",
    "REVERSE SPEED": "reverse_speed_ratio", "REVERSE DIRECTION": "reverse_direction",
    "REVERSE CROSSFADE": "reverse_crossfade", "REVERSE ENVELOPE": "reverse_envelope",
    "REVERSE STEREO": "reverse_stereo_offset",
    "REVERSE FEEDBACK": "reverse_feedback_send",
}


def _targets_for_keys(keys):
    keys = set(keys)
    return tuple(target for target in ROUTE_TARGETS
                 if TARGET_PARAMETER_KEYS.get(target) in keys)


def motion_targets_for_effect(identity):
    """Return stable Motion destination names consumed by one canonical effect."""
    try:
        parameters = EFFECT_SCHEMAS.get(tuple(int(item) for item in identity), ())
    except (TypeError, ValueError):
        parameters = ()
    return _targets_for_keys(
        parameter.bridge_key for parameter in parameters if parameter.modulation_safe
    )


def motion_parameter_specs_for_effect(identity):
    """Return active-effect bounds for continuously modulated parameters."""
    try:
        parameters = EFFECT_SCHEMAS.get(tuple(int(item) for item in identity), ())
    except (TypeError, ValueError):
        parameters = ()
    return {
        parameter.bridge_key: (parameter.low, parameter.high, parameter.curve)
        for parameter in parameters if parameter.modulation_safe
    }


def motion_targets_for_legacy(sound):
    """Return stable Motion destination names consumed by one retained engine."""
    return _targets_for_keys(
        parameter.bridge_key for parameter in legacy_schema(sound)
        if parameter.bridge_key != "reverse_direction"
    )


def motion_parameter_specs_for_legacy(sound):
    """Return retained-engine bounds, excluding discrete direction switching."""
    return {
        parameter.bridge_key: (parameter.low, parameter.high, parameter.curve)
        for parameter in legacy_schema(sound)
        if parameter.bridge_key != "reverse_direction"
    }


def clamp(value, low=0.0, high=1.0):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return float(low)
    if not math.isfinite(value):
        return float(low)
    return max(float(low), min(float(high), value))


def normalized(key, value, specs=None):
    low, high, curve = (specs or PARAM_SPECS)[key]
    value = clamp(value, low, high)
    if curve == "log":
        return math.log(value / low) / math.log(high / low)
    return (value - low) / (high - low)


def denormalized(key, amount, specs=None):
    low, high, curve = (specs or PARAM_SPECS)[key]
    amount = clamp(amount)
    if curve == "log":
        return low * ((high / low) ** amount)
    return low + amount * (high - low)


def parameter_default(key):
    return PARAM_DEFAULTS.get(key, denormalized(key, 0.5))


def mirror_ambient(values, key, value):
    """Keep legacy WARP controls moving with semantic ambient modulation."""
    amount = clamp(value)
    if key == "ambient_time":
        values["grain"] = 40.0 + amount * 960.0
        values["delay"] = 20.0 + amount * 1780.0
    elif key == "ambient_evolution":
        values["density"] = amount
        values["texture"] = 0.12 + amount * 0.83
    elif key == "ambient_regenerate":
        values["feedback"] = min(0.97, amount)


def interpolate_values(left, right, amount):
    """Interpolate parameter dictionaries in perceptually useful domains."""
    amount = clamp(amount)
    result = {}
    for key in PARAM_KEYS:
        a = normalized(key, left.get(key, parameter_default(key)))
        b = normalized(key, right.get(key, parameter_default(key)))
        result[key] = denormalized(key, a + (b - a) * amount)
    return result


class MotionEngine:
    """Mutable, serializable performance-motion state."""

    VERSION = 1

    def __init__(self):
        self.routes = [
            {"source": 1, "target": 0, "depth": 0.0},
            {"source": 3, "target": 1, "depth": 0.0},
            {"source": 2, "target": 6, "depth": 0.0},
            {"source": 4, "target": 2, "depth": 0.0},
        ]
        self.lfo_divisions = [2, 3]
        self.random_division = 2
        self.expression_target = 0
        self.expression_value = 0.0
        self.expression_seen = False
        self.scenes = {"A": None, "B": None}
        self.morph = 0.0
        self.gesture = []
        self.gesture_duration = 0.0
        self.gesture_playing = False
        self.gesture_recording = False
        self.gesture_started = 0.0
        self.gesture_armed = False
        self._phase_origin = None
        self._random_step = None
        self._random_value = 0.0
        self._envelope = 0.0
        self._smoothed = {}
        self._last_tick = None
        self._last_discrete_scene = None

    @property
    def active(self):
        routes_active = any(
            route["source"] and abs(route["depth"]) >= 0.005
            for route in self.routes
        )
        scene_active = self.scenes["A"] is not None and self.scenes["B"] is not None
        expression_active = self.expression_seen and self.expression_target != 0
        return routes_active or self.gesture_playing or scene_active or expression_active

    def cycle_route_source(self, index):
        route = self.routes[index]
        route["source"] = (int(route["source"]) + 1) % len(ROUTE_SOURCES)

    def cycle_route_target(self, index, allowed_targets=None):
        route = self.routes[index]
        targets = tuple(allowed_targets or ROUTE_TARGETS)
        if not targets:
            return
        current = ROUTE_TARGETS[int(route["target"]) % len(ROUTE_TARGETS)]
        try:
            position = targets.index(current)
        except ValueError:
            position = -1
        route["target"] = ROUTE_TARGETS.index(targets[(position + 1) % len(targets)])

    def set_route_depth(self, index, depth):
        self.routes[index]["depth"] = clamp(depth, -1.0, 1.0)

    def cycle_lfo_division(self, index):
        self.lfo_divisions[index] = (
            int(self.lfo_divisions[index]) + 1
        ) % len(LFO_DIVISIONS)

    def cycle_random_division(self):
        self.random_division = (
            int(self.random_division) + 1
        ) % len(RANDOM_DIVISIONS)

    def cycle_expression_target(self, allowed_targets=None):
        targets = ("OFF", "MORPH") + tuple(allowed_targets or ROUTE_TARGETS)
        current = EXPRESSION_TARGETS[
            int(self.expression_target) % len(EXPRESSION_TARGETS)
        ]
        try:
            position = targets.index(current)
        except ValueError:
            position = -1
        self.expression_target = EXPRESSION_TARGETS.index(
            targets[(position + 1) % len(targets)]
        )

    def constrain_targets(self, allowed_targets):
        """Retarget stale routes loaded under another effect to valid controls."""
        targets = tuple(allowed_targets)
        if not targets:
            return False
        changed = False
        for route in self.routes:
            current = ROUTE_TARGETS[int(route["target"]) % len(ROUTE_TARGETS)]
            if current not in targets:
                route["target"] = ROUTE_TARGETS.index(targets[0])
                changed = True
        expression = EXPRESSION_TARGETS[
            int(self.expression_target) % len(EXPRESSION_TARGETS)
        ]
        if expression not in ("OFF", "MORPH") and expression not in targets:
            self.expression_target = 0
            changed = True
        return changed

    def set_expression(self, value):
        self.expression_value = clamp(value)
        self.expression_seen = True

    def capture_scene(self, name, state, effects=None):
        name = "B" if name == "B" else "A"
        scene = {
            key: float(state.get(key, parameter_default(key)))
            for key in PARAM_KEYS
        }
        for key in ("mode", "variant", "effect_variation", "subdivision", "reverb_style"):
            if key in state:
                scene[key] = float(state[key])
        scene["effects"] = normalize_effect_document(effects)
        self.scenes[name] = scene

    def scene_base(self, fallback):
        left, right = self.scenes["A"], self.scenes["B"]
        if left is None or right is None:
            return {
                key: float(fallback.get(key, parameter_default(key)))
                for key in PARAM_KEYS
            }
        amount = self.expression_value if (
            self.expression_seen and EXPRESSION_TARGETS[self.expression_target] == "MORPH"
        ) else self.morph
        return interpolate_values(left, right, amount)

    def discrete_scene(self):
        left, right = self.scenes["A"], self.scenes["B"]
        if left is None or right is None:
            return None
        amount = self.expression_value if (
            self.expression_seen and EXPRESSION_TARGETS[self.expression_target] == "MORPH"
        ) else self.morph
        scene = right if amount >= 0.5 else left
        return {
            key: scene[key]
            for key in ("mode", "variant", "effect_variation", "subdivision", "reverb_style")
            if key in scene
        }

    def scene_effects(self):
        """Return the selected A/B endpoint's validated effect document."""
        left, right = self.scenes["A"], self.scenes["B"]
        if left is None or right is None:
            return normalize_effect_document(None)
        amount = self.expression_value if (
            self.expression_seen and EXPRESSION_TARGETS[self.expression_target] == "MORPH"
        ) else self.morph
        scene = right if amount >= 0.5 else left
        return normalize_effect_document(scene.get("effects"))

    def arm_gesture(self):
        self.gesture_armed = True

    def start_gesture(self, now, x, y):
        self.gesture = [(0.0, clamp(x), clamp(y))]
        self.gesture_started = float(now)
        self.gesture_duration = 0.0
        self.gesture_recording = True
        self.gesture_playing = False
        self.gesture_armed = False

    def append_gesture(self, now, x, y):
        if not self.gesture_recording:
            return
        elapsed = clamp(float(now) - self.gesture_started, 0.0, 16.0)
        if not self.gesture or elapsed - self.gesture[-1][0] >= 0.025:
            self.gesture.append((elapsed, clamp(x), clamp(y)))

    def stop_gesture(self, now):
        if not self.gesture_recording:
            return
        self.append_gesture(now, self.gesture[-1][1], self.gesture[-1][2])
        self.gesture_recording = False
        self.gesture_duration = max(0.1, min(16.0, float(now) - self.gesture_started))
        self.gesture_playing = len(self.gesture) >= 2
        self._phase_origin = float(now)

    def clear_gesture(self):
        self.gesture = []
        self.gesture_duration = 0.0
        self.gesture_playing = False
        self.gesture_recording = False
        self.gesture_armed = False

    def gesture_value(self, now):
        if not self.gesture:
            return None
        if self.gesture_recording:
            return self.gesture[-1][1], self.gesture[-1][2]
        if not self.gesture_playing or self.gesture_duration <= 0:
            return None
        origin = self._phase_origin if self._phase_origin is not None else float(now)
        position = (float(now) - origin) % self.gesture_duration
        previous = self.gesture[0]
        for current in self.gesture[1:]:
            if position <= current[0]:
                span = max(1e-6, current[0] - previous[0])
                amount = (position - previous[0]) / span
                return (
                    previous[1] + (current[1] - previous[1]) * amount,
                    previous[2] + (current[2] - previous[2]) * amount,
                )
            previous = current
        first = self.gesture[0]
        span = max(1e-6, self.gesture_duration - previous[0])
        amount = (position - previous[0]) / span
        return (
            previous[1] + (first[1] - previous[1]) * amount,
            previous[2] + (first[2] - previous[2]) * amount,
        )

    def _sources(self, now, bpm, input_db):
        now = float(now)
        bpm = clamp(bpm, 40.0, 200.0)
        origin = self._phase_origin if self._phase_origin is not None else now
        beats = (now - origin) * bpm / 60.0
        lfo1_rate = LFO_DIVISIONS[self.lfo_divisions[0]][1]
        lfo2_rate = LFO_DIVISIONS[self.lfo_divisions[1]][1]
        lfo1 = math.sin(2.0 * math.pi * beats * lfo1_rate)
        phase2 = (beats * lfo2_rate) % 1.0
        lfo2 = 1.0 - 4.0 * abs(phase2 - 0.5)

        target_env = clamp((float(input_db) + 48.0) / 42.0)
        coefficient = 0.42 if target_env > self._envelope else 0.08
        self._envelope += (target_env - self._envelope) * coefficient

        random_beats = RANDOM_DIVISIONS[self.random_division][1]
        random_step = math.floor(beats / max(0.001, random_beats))
        if random_step != self._random_step:
            self._random_step = random_step
            # Stable within a step, independent from global random consumers.
            self._random_value = random.Random(random_step + 113).uniform(-1.0, 1.0)
        return (0.0, lfo1, lfo2, self._envelope, self._random_value)

    @staticmethod
    def _xy_axis(values, axis, amount):
        for key, low, high, curve in axis[1:]:
            amount = clamp(amount)
            if curve == "log":
                value = low * ((high / low) ** amount)
            else:
                value = low + (high - low) * amount
            values[key] = value
            mirror_ambient(values, key, value)

    @staticmethod
    def _axis_amount(values, axis):
        key, low, high, curve = axis[1]
        value = clamp(values.get(key, low), min(low, high), max(low, high))
        if curve == "log":
            return math.log(value / low) / math.log(high / low)
        return (value - low) / (high - low)

    def _apply_target(self, values, target, delta, xy_specs, parameter_specs=None):
        if target in ("SHAPE", "ACTIVITY"):
            axis = xy_specs[0 if target == "SHAPE" else 1]
            amount = self._axis_amount(values, axis) + delta * 0.5
            self._xy_axis(values, axis, clamp(amount))
            return
        key = TARGET_PARAMETER_KEYS[target]
        specs = parameter_specs if parameter_specs and key in parameter_specs else None
        values[key] = denormalized(
            key, normalized(key, values[key], specs) + delta * 0.5, specs
        )
        mirror_ambient(values, key, values[key])

    def tick(self, now, base, bpm, input_db, xy_specs, parameter_specs=None):
        """Return smoothed effective parameters for the current control frame."""
        now = float(now)
        if self._phase_origin is None:
            self._phase_origin = now
        values = self.scene_base(base)
        gesture = self.gesture_value(now)
        if gesture is not None:
            self._xy_axis(values, xy_specs[0], gesture[0])
            self._xy_axis(values, xy_specs[1], gesture[1])

        sources = self._sources(now, bpm, input_db)
        for route in self.routes:
            source = int(route["source"]) % len(ROUTE_SOURCES)
            if source == 0:
                continue
            target = ROUTE_TARGETS[int(route["target"]) % len(ROUTE_TARGETS)]
            self._apply_target(
                values, target, sources[source] * float(route["depth"]),
                xy_specs, parameter_specs,
            )

        expression_name = EXPRESSION_TARGETS[self.expression_target]
        if self.expression_seen and expression_name not in ("OFF", "MORPH"):
            self._apply_target(
                values, expression_name, self.expression_value * 2.0 - 1.0,
                xy_specs, parameter_specs,
            )

        dt = 0.05 if self._last_tick is None else clamp(now - self._last_tick, 0.001, 0.25)
        self._last_tick = now
        alpha = 1.0 - math.exp(-dt / 0.075)
        result = {}
        for key, target in values.items():
            current = self._smoothed.get(key, float(base.get(key, target)))
            current += (float(target) - current) * alpha
            bounds = ((parameter_specs or {}).get(key) or PARAM_SPECS.get(key))
            if bounds is not None:
                low, high, _curve = bounds
                current = clamp(current, low, high)
            if key in ("pitch", "tone"):
                current = round(current, 3)
            self._smoothed[key] = current
            result[key] = current
        return result

    def reset_smoothing(self):
        self._smoothed = {}
        self._last_tick = None

    def to_dict(self):
        return {
            "version": self.VERSION,
            "routes": self.routes,
            "lfo_divisions": self.lfo_divisions,
            "random_division": self.random_division,
            "expression_target": self.expression_target,
            "scenes": self.scenes,
            "morph": self.morph,
            "gesture": self.gesture,
            "gesture_duration": self.gesture_duration,
            "gesture_playing": self.gesture_playing,
        }

    def load_dict(self, data):
        if not isinstance(data, dict) or int(data.get("version", 0)) != self.VERSION:
            return False
        routes = data.get("routes", [])
        if len(routes) == 4:
            clean = []
            for route in routes:
                clean.append({
                    "source": max(0, min(len(ROUTE_SOURCES) - 1, int(route.get("source", 0)))),
                    "target": max(0, min(len(ROUTE_TARGETS) - 1, int(route.get("target", 0)))),
                    "depth": clamp(route.get("depth", 0.0), -1.0, 1.0),
                })
            self.routes = clean
        divisions = data.get("lfo_divisions", self.lfo_divisions)
        if isinstance(divisions, list) and len(divisions) == 2:
            self.lfo_divisions = [
                max(0, min(len(LFO_DIVISIONS) - 1, int(value)))
                for value in divisions
            ]
        self.random_division = max(
            0, min(len(RANDOM_DIVISIONS) - 1, int(data.get("random_division", 2)))
        )
        self.expression_target = max(
            0, min(len(EXPRESSION_TARGETS) - 1, int(data.get("expression_target", 0)))
        )
        scenes = data.get("scenes", {})
        if isinstance(scenes, dict):
            self.scenes = {"A": scenes.get("A"), "B": scenes.get("B")}
            for name in ("A", "B"):
                scene = self.scenes[name]
                if isinstance(scene, dict):
                    scene = dict(scene)
                    scene["effects"] = normalize_effect_document(scene.get("effects"))
                    self.scenes[name] = scene
        self.morph = clamp(data.get("morph", 0.0))
        gesture = data.get("gesture", [])
        self.gesture = [
            (clamp(point[0], 0.0, 16.0), clamp(point[1]), clamp(point[2]))
            for point in gesture
            if isinstance(point, (list, tuple)) and len(point) == 3
        ][:641]
        self.gesture_duration = clamp(data.get("gesture_duration", 0.0), 0.0, 16.0)
        self.gesture_playing = bool(data.get("gesture_playing", False) and len(self.gesture) >= 2)
        self.gesture_recording = False
        self.gesture_armed = False
        self._phase_origin = None
        self.reset_smoothing()
        return True


class MotionPresetStore:
    """Atomic companion storage for the 16 existing Pd preset slots."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.slots = {}
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError, TypeError):
            self.slots = {}
            return
        slots = data.get("slots", {}) if isinstance(data, dict) else {}
        self.slots = slots if isinstance(slots, dict) else {}

    def save_slot(self, slot, engine, ambient=None, effects=None):
        payload = engine.to_dict()
        if isinstance(ambient, dict):
            payload["ambient"] = {
                key: float(ambient[key])
                for key in ("ambient_capture", "ambient_time", "ambient_evolution",
                            "ambient_regenerate", "ambient_seed")
                if key in ambient
            }
        payload["effects"] = normalize_effect_document(effects)
        payload["legacy"] = normalize_legacy_values(ambient)
        self.slots[str(max(0, min(15, int(slot))))] = payload
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps({"version": 1, "slots": self.slots}, indent=2) + "\n")
        os.replace(temporary, self.path)

    def load_slot(self, slot, engine):
        data = self.slots.get(str(max(0, min(15, int(slot)))))
        return engine.load_dict(data) if data is not None else False

    def load_ambient_slot(self, slot):
        data = self.slots.get(str(max(0, min(15, int(slot)))))
        ambient = data.get("ambient", {}) if isinstance(data, dict) else {}
        if not isinstance(ambient, dict):
            return {}
        result = {}
        for key in ("ambient_capture", "ambient_time", "ambient_evolution",
                    "ambient_regenerate", "ambient_seed"):
            try:
                result[key] = float(ambient[key])
            except (KeyError, TypeError, ValueError):
                pass
        return result

    def load_effect_slot(self, slot):
        data = self.slots.get(str(max(0, min(15, int(slot)))))
        effects = data.get("effects") if isinstance(data, dict) else None
        return normalize_effect_document(effects)

    def load_legacy_slot(self, slot):
        data = self.slots.get(str(max(0, min(15, int(slot)))))
        legacy = data.get("legacy") if isinstance(data, dict) else None
        return normalize_legacy_values(legacy)
