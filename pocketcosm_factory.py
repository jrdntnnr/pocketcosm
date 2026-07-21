"""Versioned, read-only Factory V2 sounds for the completed effect engines."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from pocketcosm_effects import EFFECT_SCHEMAS, default_bridge_values
from pocketcosm_steps import (
    default_arp_pattern,
    default_seq_pattern,
    normalize_arp_pattern,
    normalize_mask_pattern,
    normalize_seq_pattern,
)


FACTORY_PRESET_VERSION = 1


@dataclass(frozen=True)
class FactoryPreset:
    name: str
    mode: int
    variant: int
    variation: int
    parameters: dict
    pattern: dict | None = None


def _arp(seed, notes, *, ratchets=(), rests=(), accents=()):
    pattern = default_arp_pattern()
    pattern["seed"] = seed
    for index, note in enumerate(notes):
        pattern["steps"][index]["note"] = note % 8
        pattern["steps"][index]["ratchet"] = 2 if index in ratchets else 1
        pattern["steps"][index]["enabled"] = index not in rests
        pattern["steps"][index]["accent"] = index in accents
    return normalize_arp_pattern(pattern)


def _seq(seed, pitches, *, ratchets=(), rests=(), accents=()):
    pattern = default_seq_pattern()
    pattern["seed"] = seed
    for index, pitch in enumerate(pitches):
        pattern["steps"][index]["pitch"] = pitch
        pattern["steps"][index]["ratchet"] = 2 if index in ratchets else 1
        pattern["steps"][index]["enabled"] = index not in rests
        pattern["steps"][index]["accent"] = index in accents
    return normalize_seq_pattern(pattern)


def _mask(seed, active):
    return normalize_mask_pattern({
        "version": 1,
        "steps": [index in set(active) for index in range(16)],
        "seed": seed,
    })


FACTORY_PRESETS = (
    FactoryPreset("CINEMATIC MOSAIC", 5, 0, 3, {
        "ambient_time": .78, "ambient_evolution": .72, "ambient_regenerate": .64,
        "ambient_voice_count": 8, "ambient_particle_life": 1.45,
        "ambient_attack": 280, "ambient_release": 3600, "ambient_width": 1,
        "ambient_diffusion_depth": .86, "ambient_damping": .48,
        "ambient_pitch_set": 1, "ambient_pitch_probability": .72,
        "ambient_harmonic_level": .58, "ambient_pitch_range": 2,
        "mosaic_fragment_size": 1350, "mosaic_position_jitter": .68,
        "mosaic_reverse_chance": .32, "space": .68, "mix": .96,
    }),
    FactoryPreset("LUMINOUS BLOOM", 0, 0, 1, {
        "ambient_time": .7, "ambient_evolution": .6, "ambient_regenerate": .58,
        "ambient_voice_count": 8, "ambient_particle_life": 1.35,
        "ambient_attack": 620, "ambient_release": 4200, "ambient_width": .94,
        "ambient_diffusion_depth": .82, "ambient_damping": .38,
        "ambient_pitch_set": 3, "ambient_pitch_probability": .66,
        "ambient_harmonic_level": .6, "ambient_pitch_range": 2,
        "bloom_harmonic_interval": 12, "space": .74, "mix": .95,
    }),
    FactoryPreset("SUNKEN TUNNEL", 0, 1, 3, {
        "ambient_time": .88, "ambient_evolution": .42, "ambient_regenerate": .76,
        "ambient_voice_count": 7, "ambient_particle_life": 1.7,
        "ambient_attack": 900, "ambient_release": 5200, "ambient_width": .86,
        "ambient_diffusion_depth": .7, "ambient_damping": .62,
        "ambient_pitch_set": 4, "ambient_pitch_probability": .78,
        "ambient_harmonic_level": .48, "ambient_pitch_range": 1,
        "tunnel_cycle_period": 24000, "tunnel_scan_direction": -.72,
        "tunnel_descent_interval": -12, "tunnel_resonance": .68,
        "space": .72, "mix": .97,
    }),
    FactoryPreset("SLOW STARFIELD", 0, 2, 3, {
        "ambient_time": .82, "ambient_evolution": .54, "ambient_regenerate": .62,
        "ambient_voice_count": 8, "ambient_particle_life": 1.6,
        "ambient_attack": 420, "ambient_release": 4600, "ambient_width": 1,
        "ambient_diffusion_depth": .88, "ambient_damping": .44,
        "ambient_pitch_set": 0, "ambient_pitch_probability": .54,
        "ambient_harmonic_level": .46, "ambient_pitch_range": 2,
        "constellation_particle_rate": .55, "constellation_reverse_chance": .48,
        "space": .78, "mix": .96,
    }),
    FactoryPreset("CLOCKWORK SEQ", 5, 1, 1, {
        "seq_length": 12, "seq_direction": 2, "seq_rotation": 1,
        "seq_swing": .16, "grain": 145, "bpm": 92, "feedback": .54,
        "micro_capture_position": .28, "micro_capture_jitter": .18,
        "micro_reverse_chance": .12, "micro_pitch_set": 2,
        "micro_repeat_count": 4, "micro_repeat_decay": .56,
        "micro_pan": -.12, "micro_spread": .82, "space": .42, "mix": .96,
    }, _seq(3109, (0, 7, 12, -5, 3, 10, -12, 5, 0, 14, 7, -7),
            ratchets=(3, 9), rests=(6,), accents=(0, 4, 8))),
    FactoryPreset("PENDULUM GLIDE", 5, 2, 2, {
        "glide_start": -12, "glide_end": 19, "glide_direction": 2,
        "glide_rate": .7, "glide_curve": .25, "glide_quantize": 2,
        "glide_deviation": 1.5, "glide_overlap": .72, "glide_stereo_phase": .58,
        "micro_capture_position": .4, "micro_capture_jitter": .2,
        "micro_reverse_chance": .18, "micro_pitch_set": 1,
        "micro_repeat_count": 3, "micro_repeat_decay": .62,
        "micro_pan": 0, "micro_spread": 1, "feedback": .66, "space": .58,
        "mix": .97,
    }),
    FactoryPreset("FRACTURED BLOCKS", 1, 0, 3, {
        "blocks_length": 13, "blocks_size_jitter": .62,
        "blocks_gate_attack": 2, "blocks_gate_release": 52,
        "blocks_stereo_offset": .68, "blocks_reverse_chance": .36,
        "blocks_pitch_chance": .48, "blocks_pitch_range": 19,
        "blocks_swing": .22, "blocks_repeat_count": 5,
        "blocks_repeat_spacing": 48, "blocks_repeat_decay": .58,
        "grain": 68, "bpm": 118, "feedback": .54, "space": .34, "mix": .97,
    }, _mask(4111, (0, 1, 3, 4, 7, 8, 10, 12, 15))),
    FactoryPreset("SIGNAL INTERRUPT", 1, 1, 2, {
        "interrupt_gate_depth": .92, "interrupt_gate_length": .58,
        "interrupt_burst_count": 7, "interrupt_burst_rate": 42,
        "interrupt_probability": .72, "interrupt_retrigger_policy": 1,
        "interrupt_stereo_alternation": .84, "interrupt_attack": 2,
        "interrupt_release": 22, "interrupt_swing": .18,
        "grain": 52, "bpm": 126, "feedback": .48, "space": .3, "mix": .98,
    }, _mask(5227, (0, 2, 3, 6, 8, 11, 12, 14))),
    FactoryPreset("CELESTIAL ARP", 2, 0, 2, {
        "arp_gate": .68, "arp_voice_mix": .9, "arp_length": 12,
        "arp_swing": .14, "arp_octaves": 3, "arp_scale": 3,
        "arp_direction": 2, "grain": 170, "bpm": 94,
        "feedback": .62, "space": .62, "tone": 102, "mix": .97,
    }, _arp(6311, (0, 2, 4, 1, 5, 3, 6, 2, 7, 4, 1, 5),
            ratchets=(3, 9), rests=(6,), accents=(0, 4, 8))),
    FactoryPreset("POLYRHYTHM FIELD", 4, 0, 3, {
        "pattern_left_division": .25, "pattern_right_division": .75,
        "pattern_tap_count": 4, "pattern_tap_1_level": .92,
        "pattern_tap_1_pan": -1, "pattern_tap_2_level": .76,
        "pattern_tap_2_pan": 1, "pattern_tap_3_level": .58,
        "pattern_tap_3_pan": -.38, "pattern_tap_4_level": .44,
        "pattern_tap_4_pan": .46, "pattern_length": 11,
        "pattern_rotation": 3, "pattern_direction": 3, "pattern_swing": .21,
        "pattern_diffusion": .52, "pattern_width": 1, "pattern_damping": .48,
        "bpm": 102, "feedback": .64, "space": .52, "mix": .96,
    }, _mask(7411, (0, 2, 5, 7, 8, 10, 14))),
    FactoryPreset("TAPE ORBIT", 4, 2, 1, {
        "warp_pitch_interval": 7, "warp_pitch_depth": .42,
        "warp_delay_min": 90, "warp_delay_max": 680,
        "warp_mod_rate": .13, "warp_mod_depth": .48,
        "warp_mod_waveform": 1, "warp_resonance": .34,
        "warp_stereo_phase": .4, "warp_width": .94, "warp_damping": .46,
        "warp_drive": .24, "warp_wow": .62, "warp_flutter": .18,
        "warp_makeup": 1, "feedback": .62, "space": .56, "mix": .97,
    }),
    FactoryPreset("REVERSE HORIZON", 3, 1, 0, {
        "reverse_window": 1350, "reverse_read_offset": 2100,
        "reverse_speed_ratio": .5, "reverse_direction": 1,
        "reverse_crossfade": 260, "reverse_envelope": .92,
        "reverse_stereo_offset": 48, "reverse_feedback_send": .66,
        "tone": 94, "space": .72, "mix": .98,
    }),
    FactoryPreset("INFINITE BACKWASH", 0, 0, 3, {
        "ambient_time": .92, "ambient_evolution": .36, "ambient_regenerate": .82,
        "ambient_voice_count": 8, "ambient_particle_life": 1.85,
        "ambient_attack": 1100, "ambient_release": 5800, "ambient_width": 1,
        "ambient_diffusion_depth": .92, "ambient_damping": .58,
        "ambient_pitch_set": 3, "ambient_pitch_probability": .8,
        "ambient_harmonic_level": .42, "ambient_pitch_range": 2,
        "bloom_harmonic_interval": -12, "space": .84, "mix": .99,
    }),
    FactoryPreset("MOSAIC DUST", 5, 0, 0, {
        "ambient_time": .52, "ambient_evolution": .86, "ambient_regenerate": .48,
        "ambient_voice_count": 7, "ambient_particle_life": .58,
        "ambient_attack": 35, "ambient_release": 950, "ambient_width": 1,
        "ambient_diffusion_depth": .48, "ambient_damping": .32,
        "ambient_pitch_set": 2, "ambient_pitch_probability": .84,
        "ambient_harmonic_level": .62, "ambient_pitch_range": 2,
        "mosaic_fragment_size": 220, "mosaic_position_jitter": .92,
        "mosaic_reverse_chance": .46, "space": .5, "mix": .98,
    }),
    FactoryPreset("CASCADE TAPS", 4, 0, 2, {
        "pattern_left_division": .333333, "pattern_right_division": .666667,
        "pattern_tap_count": 4, "pattern_tap_1_level": 1,
        "pattern_tap_1_pan": -.82, "pattern_tap_2_level": .8,
        "pattern_tap_2_pan": .82, "pattern_tap_3_level": .64,
        "pattern_tap_3_pan": -.2, "pattern_tap_4_level": .48,
        "pattern_tap_4_pan": .28, "pattern_length": 16,
        "pattern_rotation": 0, "pattern_direction": 2, "pattern_swing": .12,
        "pattern_diffusion": .64, "pattern_width": .9, "pattern_damping": .55,
        "bpm": 88, "feedback": .7, "space": .68, "mix": .98,
    }, _mask(8521, (0, 1, 4, 6, 7, 10, 12, 15))),
    FactoryPreset("MELTING WARP", 4, 2, 3, {
        "warp_pitch_interval": -12, "warp_pitch_depth": .82,
        "warp_delay_min": 42, "warp_delay_max": 1500,
        "warp_mod_rate": .065, "warp_mod_depth": .88,
        "warp_mod_waveform": 3, "warp_resonance": .48,
        "warp_stereo_phase": .33, "warp_width": 1, "warp_damping": .68,
        "warp_drive": .58, "warp_wow": .9, "warp_flutter": .46,
        "warp_makeup": .88, "feedback": .74, "space": .8, "mix": .99,
    }),
)


_IDENTITIES = {
    (5, 0): (0, 0), (5, 1): (0, 1), (5, 2): (0, 2),
    (0, 0): (1, 0), (0, 1): (1, 1), (0, 2): (1, 2),
    (1, 0): (2, 0), (1, 1): (2, 1), (2, 0): (2, 2),
    (4, 0): (3, 0), (4, 2): (3, 1),
}
_BASE_ROW_KEYS = {
    "grain", "delay", "bpm", "pitch", "pitchmix", "texture", "density",
    "onset", "tone", "feedback", "space", "mix", "subdivision",
    "reverb_style",
}


def factory_preset(slot):
    return FACTORY_PRESETS[max(0, min(len(FACTORY_PRESETS) - 1, int(slot)))]


def factory_identity(slot):
    preset = factory_preset(slot)
    return _IDENTITIES.get((preset.mode, preset.variant))


def factory_bridge_values(slot):
    preset = factory_preset(slot)
    identity = factory_identity(slot)
    if identity is None:
        return dict(preset.parameters)
    values = default_bridge_values(identity)
    allowed = {parameter.bridge_key: parameter for parameter in EFFECT_SCHEMAS[identity]}
    for key, value in preset.parameters.items():
        if key not in allowed:
            if key in _BASE_ROW_KEYS:
                continue
            raise ValueError(f"{preset.name}: unknown parameter {key}")
        values[key] = allowed[key].clamp(value)
    return values


def factory_pattern(slot):
    preset = factory_preset(slot)
    pattern = deepcopy(preset.pattern)
    identity = factory_identity(slot)
    normalizer = {
        (2, 2): normalize_arp_pattern,
        (0, 1): normalize_seq_pattern,
        (2, 0): normalize_mask_pattern,
        (2, 1): normalize_mask_pattern,
        (3, 0): normalize_mask_pattern,
    }.get(identity)
    return normalizer(pattern) if normalizer is not None else None
