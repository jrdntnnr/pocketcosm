"""Versioned, namespaced effect parameters for Pocketcosm.

Storage is namespaced by canonical effect and behaviour, so dedicated controls
can evolve without changing the old 30-value preset format or overloading a
legacy parameter.  Schema v2 migrates v1 WARP edits into its authored engine
while retaining the complete legacy control base.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from pocketcosm_steps import (
    normalize_arp_pattern,
    normalize_mask_pattern,
    normalize_seq_pattern,
)


EFFECT_PARAMETER_VERSION = 2
EFFECT_PARAMETER_LEGACY_VERSIONS = (1,)

EFFECT_IDENTITIES = {
    (0, 0): "mosaic",
    (0, 1): "seq",
    (0, 2): "glide",
    (1, 0): "bloom",
    (1, 1): "tunnel",
    (1, 2): "constellation",
    (2, 0): "blocks",
    (2, 1): "interrupt",
    (2, 2): "arp",
    (3, 0): "pattern",
    (3, 1): "warp",
}
IDENTITY_BY_EFFECT = {name: identity for identity, name in EFFECT_IDENTITIES.items()}


@dataclass(frozen=True)
class EffectParameter:
    effect: str
    name: str
    bridge_key: str
    label: str
    low: float
    high: float
    unit: str
    curve: str
    group: str
    receivers: tuple[str, ...]
    default: float
    modulation_safe: bool = True
    visible: bool = True

    @property
    def key(self):
        return f"{self.effect}.{self.name}"

    def clamp(self, value):
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            value = self.low
        if not math.isfinite(value):
            value = self.low
        value = max(self.low, min(self.high, value))
        if self.bridge_key in (
                "arp_length", "arp_octaves", "arp_scale", "arp_direction",
                "seq_length", "seq_direction", "seq_rotation",
                "glide_direction", "glide_quantize",
                "micro_repeat_count", "micro_pitch_set",
                "blocks_length", "blocks_repeat_count",
                "interrupt_burst_count", "interrupt_retrigger_policy",
                "pattern_tap_count", "pattern_length",
                "pattern_rotation", "pattern_direction",
                "warp_mod_waveform",
                "ambient_capture_policy", "ambient_voice_count",
                "ambient_pitch_set", "ambient_pitch_range"):
            value = round(value)
        return value


_BRIDGE_DEFAULTS = {
    "grain": 220, "delay": 480, "bpm": 100, "pitch": 0,
    "pitchmix": 0, "texture": 0.55, "density": 0.5, "onset": 0.5,
    "tone": 110, "feedback": 0.45, "space": 0.3, "mix": 0.82,
    "ambient_time": 0.1875, "ambient_evolution": 0.5,
    "ambient_regenerate": 0.45,
    "arp_gate": 0.72, "arp_voice_mix": 0.82, "arp_length": 8,
    "arp_swing": 0, "arp_octaves": 2, "arp_scale": 1,
    "arp_direction": 0,
    "ambient_capture_policy": 0, "ambient_voice_count": 8,
    "ambient_particle_life": 1, "ambient_attack": 320,
    "ambient_release": 1800, "ambient_width": 0.85,
    "ambient_diffusion_depth": 0.72, "ambient_damping": 0.35,
    "ambient_pitch_set": 3, "ambient_pitch_probability": 1,
    "ambient_harmonic_level": 1, "ambient_pitch_range": 2,
    "bloom_harmonic_interval": 12,
    "tunnel_cycle_period": 12000, "tunnel_scan_direction": -1,
    "tunnel_descent_interval": -12, "tunnel_resonance": 0.45,
    "constellation_particle_rate": 1, "constellation_reverse_chance": 0.5,
    "mosaic_fragment_size": 1800, "mosaic_position_jitter": 1,
    "mosaic_reverse_chance": 0,
    "seq_length": 16, "seq_direction": 0, "seq_rotation": 0,
    "seq_swing": 0,
    "glide_start": -12, "glide_end": 12, "glide_direction": 0,
    "glide_rate": 1, "glide_curve": 0, "glide_quantize": 1,
    "glide_deviation": 0, "glide_overlap": 0.45,
    "glide_stereo_phase": 0.2,
    "micro_capture_position": 0.12, "micro_capture_jitter": 0.1,
    "micro_reverse_chance": 0, "micro_pitch_set": 0,
    "micro_repeat_count": 2, "micro_repeat_decay": 0.45,
    "micro_pan": 0, "micro_spread": 1,
    "blocks_length": 16, "blocks_size_jitter": 0.15,
    "blocks_gate_attack": 5, "blocks_gate_release": 80,
    "blocks_stereo_offset": 0.1, "blocks_reverse_chance": 0,
    "blocks_pitch_chance": 0.25, "blocks_pitch_range": 12,
    "blocks_swing": 0, "blocks_repeat_count": 3,
    "blocks_repeat_spacing": 70, "blocks_repeat_decay": 0.4,
    "interrupt_gate_depth": 0.9, "interrupt_gate_length": 0.72,
    "interrupt_burst_count": 4, "interrupt_burst_rate": 70,
    "interrupt_probability": 0.65, "interrupt_retrigger_policy": 1,
    "interrupt_stereo_alternation": 0.35,
    "interrupt_attack": 3, "interrupt_release": 28,
    "interrupt_swing": 0,
    "pattern_left_division": 0.5, "pattern_right_division": 0.75,
    "pattern_tap_count": 4,
    "pattern_tap_1_level": 1, "pattern_tap_1_pan": -0.75,
    "pattern_tap_2_level": 0.78, "pattern_tap_2_pan": 0.75,
    "pattern_tap_3_level": 0.58, "pattern_tap_3_pan": -0.25,
    "pattern_tap_4_level": 0.42, "pattern_tap_4_pan": 0.25,
    "pattern_length": 16, "pattern_rotation": 0,
    "pattern_direction": 0, "pattern_swing": 0,
    "pattern_diffusion": 0.2, "pattern_width": 0.85,
    "pattern_damping": 0.35,
    "warp_pitch_interval": 0, "warp_pitch_depth": 0,
    "warp_delay_min": 80, "warp_delay_max": 620,
    "warp_mod_rate": 0.22, "warp_mod_depth": 0.18,
    "warp_mod_waveform": 0, "warp_resonance": 0.28,
    "warp_stereo_phase": 0.25, "warp_width": 0.85,
    "warp_damping": 0.32, "warp_drive": 0.18,
    "warp_wow": 0.2, "warp_flutter": 0.08, "warp_makeup": 0.9,
}

_EFFECT_BRIDGE_DEFAULTS = {
    ("bloom", "ambient_pitch_set"): 3,
    ("tunnel", "ambient_pitch_set"): 4,
    ("constellation", "ambient_pitch_set"): 0,
    ("mosaic", "ambient_pitch_set"): 1,
}

# Motion is a continuously smoothed modulation source.  Do not advertise
# selectors, counters, pattern geometry, clock ownership, or event-threshold
# controls as Motion destinations: fractional intermediate values can change
# topology unpredictably even when their numeric range is otherwise valid.
_MOTION_UNSAFE_BRIDGE_KEYS = frozenset({
    "bpm", "texture", "density", "onset",
    "arp_length", "arp_octaves", "arp_scale", "arp_direction",
    "seq_length", "seq_direction", "seq_rotation",
    "glide_direction", "glide_quantize",
    "micro_repeat_count", "micro_pitch_set",
    "blocks_length", "blocks_repeat_count",
    "interrupt_burst_count", "interrupt_retrigger_policy",
    "pattern_tap_count", "pattern_length", "pattern_rotation",
    "pattern_direction", "warp_mod_waveform",
    "ambient_capture_policy", "ambient_voice_count",
    "ambient_pitch_set", "ambient_pitch_range",
})


def pd_receiver_name(bridge_key):
    """Return the production Pd receive symbol for one UI bridge key."""
    if bridge_key == "onset":
        return "pc-onset-sensitivity"
    return f"pc-{str(bridge_key).replace('_', '-')}"


def _p(effect, name, bridge, label, low, high, unit, curve, group, *receivers,
       modulation_safe=True, visible=True, default=None):
    low, high = float(low), float(high)
    default = _EFFECT_BRIDGE_DEFAULTS.get(
        (effect, bridge), _BRIDGE_DEFAULTS.get(bridge, low)
    ) if default is None else float(default)
    return EffectParameter(
        effect=effect, name=name, bridge_key=bridge, label=label,
        low=low, high=high, unit=unit, curve=curve, group=group,
        receivers=tuple(receivers), default=max(low, min(high, default)),
        modulation_safe=modulation_safe, visible=visible,
    )


# Groups are UI semantics, not layout coordinates.  CORE and RHYTHM belong to
# the processor; CHARACTER shapes its event/spectral behavior; SHARED is an
# explicitly common post-processor rather than pretending to be unique DSP.
_DEFINITIONS = {
    "mosaic": (
        ("memory", "ambient_time", "MEMORY", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("evolution", "ambient_evolution", "EVOLUTION / OVERLAP", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("regenerate", "ambient_regenerate", "REGENERATE", 0, 1, "%", "lin", "CORE", "pt-ambient-core.pd"),
        ("voice_count", "ambient_voice_count", "OVERLAP VOICES", 1, 8, "voices", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("particle_life", "ambient_particle_life", "FRAGMENT LIFE", 0.25, 2, "x", "lin", "RHYTHM", "pt-ambient-scheduler.pd"),
        ("attack", "ambient_attack", "FRAGMENT ATTACK", 10, 2000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("release", "ambient_release", "FRAGMENT RELEASE", 50, 6000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("capture_policy", "ambient_capture_policy", "CAPTURE POLICY", 0, 3, "policy", "lin", "RHYTHM", "pt-ambient-capture-policy.pd"),
        ("capture_sensitivity", "onset", "CAPTURE SENS", 0, 1, "%", "lin", "CHARACTER", "pt-onset.pd"),
        ("source_pitch", "pitch", "SOURCE PITCH", -24, 24, "st", "lin", "SHARED", "pt-pitch.pd"),
        ("space", "space", "FIELD SIZE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("width", "ambient_width", "STEREO SPREAD", 0, 1, "%", "lin", "CHARACTER", "pt-ambient-scheduler.pd"),
        ("diffusion", "ambient_diffusion_depth", "DIFFUSION", 0, 1, "%", "lin", "CHARACTER", "pt-ambient-scheduler.pd"),
        ("tone", "tone", "TONE", 50, 120, "midi", "lin", "SHARED", "pt-ambient-core.pd", "pt-output.pd"),
        ("mix", "mix", "WET MIX", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("damping", "ambient_damping", "REGEN DAMPING", 0, 1, "%", "lin", "CHARACTER", "pt-ambient-feedback-topology.pd"),
        ("pitch_set", "ambient_pitch_set", "PITCH SET", 0, 4, "pitchset", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("pitch_probability", "ambient_pitch_probability", "PITCH CHANCE", 0, 1, "%", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("harmonic_level", "ambient_harmonic_level", "HARMONIC LEVEL", 0, 1, "%", "lin", "PITCH", "pt-ambient-shimmer.pd"),
        ("pitch_range", "ambient_pitch_range", "PITCH RANGE", 0, 2, "pitchrange", "lin", "PITCH", "pt-ambient-voice.pd", "pt-ambient-pitch-interval.pd"),
        ("fragment_size", "mosaic_fragment_size", "FRAGMENT SIZE", 120, 6000, "ms", "log", "HERO", "pt-ambient-scheduler.pd"),
        ("position_jitter", "mosaic_position_jitter", "POSITION JITTER", 0.2, 1, "%", "lin", "HERO", "pt-ambient-scheduler.pd"),
        ("reverse_chance", "mosaic_reverse_chance", "REVERSE CHANCE", 0, 1, "%", "lin", "HERO", "pt-ambient-read-direction.pd"),
    ),
    "seq": (
        ("pattern_length", "seq_length", "PATTERN LENGTH", 1, 16, "steps", "lin", "HERO", "pt-seq-sequencer.pd"),
        ("direction", "seq_direction", "DIRECTION", 0, 3, "direction", "lin", "HERO", "pt-seq-sequencer.pd"),
        ("rotation", "seq_rotation", "ROTATION", 0, 15, "steps", "lin", "HERO", "pt-seq-sequencer.pd"),
        ("swing", "seq_swing", "SWING", 0, 0.75, "%", "lin", "HERO", "pt-seq-sequencer.pd"),
        ("step_length", "grain", "STEP LENGTH", 40, 900, "ms", "log", "CORE", "pt-microloop.pd"),
        ("repeat_count", "micro_repeat_count", "REPEAT COUNT", 1, 8, "repeats", "lin", "CORE", "pt-micro-repeat-control.pd"),
        ("repeat_decay", "micro_repeat_decay", "REPEAT DECAY", 0, 0.95, "%", "lin", "CORE", "pt-micro-repeat-control.pd"),
        ("tempo", "bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", "pt-pattern-clock.pd"),
        ("transpose", "pitch", "TRANSPOSE", -24, 24, "st", "lin", "CHARACTER", "pt-microloop.pd"),
        ("capture_position", "micro_capture_position", "MEMORY POSITION", 0, 1, "%", "lin", "CHARACTER", "pt-micro-memory-voice.pd"),
        ("capture_jitter", "micro_capture_jitter", "POSITION JITTER", 0, 1, "%", "lin", "CHARACTER", "pt-micro-memory-voice.pd"),
        ("reverse_chance", "micro_reverse_chance", "REVERSE CHANCE", 0, 1, "%", "lin", "CHARACTER", "pt-micro-memory-voice.pd"),
        ("pitch_set", "micro_pitch_set", "PITCH SET", 0, 4, "pitchset", "lin", "PITCH", "pt-micro-memory-voice.pd"),
        ("activity", "density", "STEP ACTIVITY", 0, 1, "%", "lin", "RHYTHM", "pt-event-input.pd"),
        ("trigger", "onset", "TRIGGER", 0, 1, "%", "lin", "RHYTHM", "pt-onset.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("tone", "tone", "SHARED TONE", 50, 120, "midi", "lin", "SHARED", "pt-output.pd"),
        ("pan", "micro_pan", "OUTPUT PAN", -1, 1, "bipolar", "lin", "SHARED", "pt-micro-stereo.pd"),
        ("spread", "micro_spread", "STEREO SPREAD", 0, 1, "%", "lin", "SHARED", "pt-micro-stereo.pd"),
    ),
    "glide": (
        ("window", "grain", "WINDOW", 40, 900, "ms", "log", "CORE", "pt-microloop.pd"),
        ("overlap", "glide_overlap", "OVERLAP", 0, 1, "%", "lin", "CORE", "pt-glide-control.pd"),
        ("repeat_count", "micro_repeat_count", "REPEAT COUNT", 1, 8, "repeats", "lin", "CORE", "pt-micro-repeat-control.pd"),
        ("repeat_decay", "micro_repeat_decay", "REPEAT DECAY", 0, 0.95, "%", "lin", "CORE", "pt-micro-repeat-control.pd"),
        ("tempo", "bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", "pt-pattern-clock.pd"),
        ("base_pitch", "pitch", "BASE PITCH", -24, 24, "st", "lin", "CHARACTER", "pt-microloop.pd"),
        ("capture_position", "micro_capture_position", "MEMORY POSITION", 0, 1, "%", "lin", "CHARACTER", "pt-micro-memory-voice.pd"),
        ("capture_jitter", "micro_capture_jitter", "POSITION JITTER", 0, 1, "%", "lin", "CHARACTER", "pt-micro-memory-voice.pd"),
        ("reverse_chance", "micro_reverse_chance", "REVERSE CHANCE", 0, 1, "%", "lin", "CHARACTER", "pt-micro-memory-voice.pd"),
        ("glide_start", "glide_start", "GLIDE START", -24, 24, "st", "lin", "PITCH", "pt-glide-control.pd"),
        ("glide_end", "glide_end", "GLIDE END", -24, 24, "st", "lin", "PITCH", "pt-glide-control.pd"),
        ("quantization", "glide_quantize", "QUANTIZATION", 0, 4, "pitchset", "lin", "PITCH", "pt-glide-control.pd"),
        ("deviation", "glide_deviation", "DEVIATION", 0, 12, "st", "lin", "PITCH", "pt-glide-control.pd"),
        ("pitch_set", "micro_pitch_set", "PITCH SET", 0, 4, "pitchset", "lin", "RHYTHM", "pt-micro-memory-voice.pd"),
        ("direction", "glide_direction", "DIRECTION", 0, 3, "direction", "lin", "HERO", "pt-glide-control.pd"),
        ("rate", "glide_rate", "GLIDE RATE", 0.125, 4, "x", "log", "HERO", "pt-glide-control.pd"),
        ("curve", "glide_curve", "GLIDE CURVE", -1, 1, "bipolar", "lin", "HERO", "pt-glide-control.pd"),
        ("stereo_phase", "glide_stereo_phase", "STEREO PHASE", 0, 1, "%", "lin", "HERO", "pt-glide-control.pd"),
        ("motion", "density", "MOTION", 0, 1, "%", "lin", "RHYTHM", "pt-event-input.pd"),
        ("trigger", "onset", "TRIGGER", 0, 1, "%", "lin", "RHYTHM", "pt-onset.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("tone", "tone", "SHARED TONE", 50, 120, "midi", "lin", "SHARED", "pt-output.pd"),
        ("pan", "micro_pan", "OUTPUT PAN", -1, 1, "bipolar", "lin", "SHARED", "pt-micro-stereo.pd"),
        ("spread", "micro_spread", "STEREO SPREAD", 0, 1, "%", "lin", "SHARED", "pt-micro-stereo.pd"),
    ),
    "bloom": (
        ("memory", "ambient_time", "MEMORY", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("evolution", "ambient_evolution", "EVOLUTION", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("regenerate", "ambient_regenerate", "REGENERATE", 0, 1, "%", "lin", "CORE", "pt-ambient-core.pd"),
        ("voice_count", "ambient_voice_count", "BLOOM DENSITY", 1, 8, "voices", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("particle_life", "ambient_particle_life", "SWELL LIFE", 0.25, 2, "x", "lin", "RHYTHM", "pt-ambient-scheduler.pd"),
        ("attack", "ambient_attack", "SWELL ATTACK", 10, 2000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("release", "ambient_release", "SWELL RELEASE", 50, 6000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("capture_policy", "ambient_capture_policy", "CAPTURE POLICY", 0, 3, "policy", "lin", "RHYTHM", "pt-ambient-capture-policy.pd"),
        ("capture_sensitivity", "onset", "CAPTURE SENS", 0, 1, "%", "lin", "CHARACTER", "pt-onset.pd"),
        ("space", "space", "BLOOM SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("brightness", "tone", "BRIGHTNESS", 50, 120, "midi", "lin", "CHARACTER", "pt-ambient-core.pd"),
        ("width", "ambient_width", "BLOOM SPREAD", 0, 1, "%", "lin", "CHARACTER", "pt-ambient-scheduler.pd"),
        ("mix", "mix", "WET MIX", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("diffusion", "ambient_diffusion_depth", "DIFFUSION", 0, 1, "%", "lin", "SHARED", "pt-ambient-scheduler.pd"),
        ("damping", "ambient_damping", "REGEN DAMPING", 0, 1, "%", "lin", "SHARED", "pt-ambient-feedback-topology.pd"),
        ("pitch_set", "ambient_pitch_set", "HARMONIC SET", 0, 4, "pitchset", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("pitch_probability", "ambient_pitch_probability", "LIFT CHANCE", 0, 1, "%", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("harmonic_level", "ambient_harmonic_level", "HARMONIC MIX", 0, 1, "%", "lin", "PITCH", "pt-ambient-shimmer.pd"),
        ("pitch_range", "ambient_pitch_range", "HARMONIC RANGE", 0, 2, "pitchrange", "lin", "PITCH", "pt-ambient-voice.pd", "pt-ambient-pitch-interval.pd"),
        ("harmonic_interval", "bloom_harmonic_interval", "BLOOM INTERVAL", -12, 12, "st", "lin", "HERO", "pt-bloom-harmonics.pd"),
    ),
    "tunnel": (
        ("cycle_depth", "ambient_time", "CYCLE DEPTH", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("drift", "ambient_evolution", "DRIFT", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("sustain", "ambient_regenerate", "SUSTAIN", 0, 1, "%", "lin", "CORE", "pt-ambient-core.pd"),
        ("voice_count", "ambient_voice_count", "CYCLE VOICES", 1, 8, "voices", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("particle_life", "ambient_particle_life", "CYCLE LIFE", 0.25, 2, "x", "lin", "RHYTHM", "pt-ambient-scheduler.pd"),
        ("attack", "ambient_attack", "TUNNEL ATTACK", 10, 2000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("release", "ambient_release", "TUNNEL RELEASE", 50, 6000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("capture_policy", "ambient_capture_policy", "CAPTURE POLICY", 0, 3, "policy", "lin", "RHYTHM", "pt-ambient-capture-policy.pd"),
        ("capture_sensitivity", "onset", "CAPTURE SENS", 0, 1, "%", "lin", "CHARACTER", "pt-onset.pd"),
        ("chamber", "space", "CHAMBER", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("filter", "tone", "FILTER", 50, 120, "midi", "lin", "CHARACTER", "pt-ambient-core.pd"),
        ("width", "ambient_width", "STEREO ORBIT", 0, 1, "%", "lin", "CHARACTER", "pt-ambient-scheduler.pd"),
        ("mix", "mix", "WET MIX", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("diffusion", "ambient_diffusion_depth", "DIFFUSION", 0, 1, "%", "lin", "SHARED", "pt-ambient-scheduler.pd"),
        ("damping", "ambient_damping", "TUNNEL DAMPING", 0, 1, "%", "lin", "SHARED", "pt-ambient-feedback-topology.pd"),
        ("pitch_set", "ambient_pitch_set", "DESCENT SET", 0, 4, "pitchset", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("pitch_probability", "ambient_pitch_probability", "DESCENT CHANCE", 0, 1, "%", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("harmonic_level", "ambient_harmonic_level", "DESCENT MIX", 0, 1, "%", "lin", "PITCH", "pt-ambient-shimmer.pd"),
        ("pitch_range", "ambient_pitch_range", "DESCENT RANGE", 0, 2, "pitchrange", "lin", "PITCH", "pt-ambient-voice.pd", "pt-ambient-pitch-interval.pd"),
        ("cycle_period", "tunnel_cycle_period", "CYCLE PERIOD", 2000, 30000, "ms", "log", "HERO", "pt-tunnel-cycle.pd"),
        ("scan_direction", "tunnel_scan_direction", "SCAN DIRECTION", -1, 1, "bipolar", "lin", "HERO", "pt-ambient-scheduler.pd"),
        ("descent_interval", "tunnel_descent_interval", "DESCENT INTERVAL", -24, 0, "st", "lin", "HERO", "pt-tunnel-harmonics.pd"),
        ("resonance", "tunnel_resonance", "RESONANCE", 0, 1, "%", "lin", "HERO", "pt-tunnel-resonator.pd"),
    ),
    "constellation": (
        ("memory_range", "ambient_time", "MEMORY RANGE", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("movement", "ambient_evolution", "MOVEMENT", 0, 1, "%", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("tail", "ambient_regenerate", "TAIL", 0, 1, "%", "lin", "CORE", "pt-ambient-core.pd"),
        ("voice_count", "ambient_voice_count", "PARTICLE COUNT", 1, 8, "voices", "lin", "CORE", "pt-ambient-scheduler.pd"),
        ("particle_life", "ambient_particle_life", "PARTICLE LIFE", 0.25, 2, "x", "lin", "RHYTHM", "pt-ambient-scheduler.pd"),
        ("attack", "ambient_attack", "PARTICLE ATTACK", 10, 2000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("release", "ambient_release", "PARTICLE RELEASE", 50, 6000, "ms", "log", "RHYTHM", "pt-ambient-voice.pd"),
        ("capture_policy", "ambient_capture_policy", "CAPTURE POLICY", 0, 3, "policy", "lin", "RHYTHM", "pt-ambient-capture-policy.pd"),
        ("attack_sensitivity", "onset", "ATTACK SENS", 0, 1, "%", "lin", "CHARACTER", "pt-onset.pd"),
        ("field_size", "space", "FIELD SIZE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("tone", "tone", "TONE", 50, 120, "midi", "lin", "CHARACTER", "pt-ambient-core.pd"),
        ("width", "ambient_width", "STEREO SPREAD", 0, 1, "%", "lin", "CHARACTER", "pt-ambient-scheduler.pd"),
        ("mix", "mix", "WET MIX", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("diffusion", "ambient_diffusion_depth", "DIFFUSION", 0, 1, "%", "lin", "SHARED", "pt-ambient-scheduler.pd"),
        ("damping", "ambient_damping", "TAIL DAMPING", 0, 1, "%", "lin", "SHARED", "pt-ambient-feedback-topology.pd"),
        ("pitch_set", "ambient_pitch_set", "PARTICLE SET", 0, 4, "pitchset", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("pitch_probability", "ambient_pitch_probability", "PITCH CHANCE", 0, 1, "%", "lin", "PITCH", "pt-ambient-voice.pd"),
        ("harmonic_level", "ambient_harmonic_level", "HARMONIC LEVEL", 0, 1, "%", "lin", "PITCH", "pt-ambient-shimmer.pd"),
        ("pitch_range", "ambient_pitch_range", "PITCH RANGE", 0, 2, "pitchrange", "lin", "PITCH", "pt-ambient-voice.pd", "pt-ambient-pitch-interval.pd"),
        ("particle_rate", "constellation_particle_rate", "PARTICLE RATE", 0.25, 4, "x", "log", "HERO", "pt-ambient-scheduler.pd"),
        ("reverse_chance", "constellation_reverse_chance", "RANDOM REVERSE", 0, 1, "%", "lin", "HERO", "pt-ambient-read-direction.pd"),
    ),
    "blocks": (
        ("block_size", "grain", "BLOCK SIZE", 30, 350, "ms", "log", "CORE", "pt-glitch.pd"),
        ("repeat_count", "blocks_repeat_count", "REPEAT COUNT", 1, 8, "repeats", "lin", "CORE", "pt-glitch-repeat-control.pd"),
        ("repeat_spacing", "blocks_repeat_spacing", "REPEAT SPACING", 5, 500, "ms", "log", "CORE", "pt-blocks-voice.pd"),
        ("feedback_decay", "blocks_repeat_decay", "FEEDBACK DECAY", 0, 0.95, "%", "lin", "CORE", "pt-glitch-repeat-control.pd"),
        ("tempo", "bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", "pt-pattern-clock.pd"),
        ("pattern_length", "blocks_length", "PATTERN LENGTH", 1, 16, "steps", "lin", "RHYTHM", "pt-blocks-control.pd"),
        ("swing", "blocks_swing", "SWING", 0, 0.75, "%", "lin", "RHYTHM", "pt-blocks-control.pd"),
        ("activity", "density", "ACTIVITY", 0, 1, "%", "lin", "RHYTHM", "pt-glitch.pd"),
        ("trigger_sensitivity", "onset", "TRIGGER SENS", 0, 1, "%", "lin", "HERO", "pt-onset.pd"),
        ("size_jitter", "blocks_size_jitter", "SIZE JITTER", 0, 1, "%", "lin", "CHARACTER", "pt-blocks-control.pd"),
        ("reverse_chance", "blocks_reverse_chance", "REVERSE CHANCE", 0, 1, "%", "lin", "CHARACTER", "pt-blocks-voice.pd"),
        ("pitch_chance", "blocks_pitch_chance", "PITCH CHANCE", 0, 1, "%", "lin", "CHARACTER", "pt-blocks-voice.pd"),
        ("pitch_range", "blocks_pitch_range", "PITCH RANGE", 0, 24, "st", "lin", "PITCH", "pt-blocks-voice.pd"),
        ("gate_attack", "blocks_gate_attack", "GATE ATTACK", 1, 100, "ms", "log", "HERO", "pt-blocks-voice.pd"),
        ("gate_release", "blocks_gate_release", "GATE RELEASE", 5, 500, "ms", "log", "HERO", "pt-blocks-voice.pd"),
        ("stereo_offset", "blocks_stereo_offset", "STEREO OFFSET", 0, 1, "%", "lin", "HERO", "pt-blocks-control.pd"),
        ("shape", "texture", "BLOCK SHAPE", 0, 1, "%", "lin", "CHARACTER", "pt-event-engine.pd"),
        ("tone", "tone", "SHARED TONE", 50, 120, "midi", "lin", "SHARED", "pt-output.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
    ),
    "interrupt": (
        ("stutter_size", "grain", "STUTTER SIZE", 30, 350, "ms", "log", "CORE", "pt-glitch.pd"),
        ("gate_depth", "interrupt_gate_depth", "GATE DEPTH", 0, 1, "%", "lin", "CORE", "pt-interrupt-gate.pd"),
        ("gate_length", "interrupt_gate_length", "GATE LENGTH", 0.05, 1, "%", "lin", "CORE", "pt-interrupt-gate.pd"),
        ("burst_count", "interrupt_burst_count", "BURST COUNT", 1, 12, "hits", "lin", "CORE", "pt-interrupt-burst.pd"),
        ("tempo", "bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", "pt-pattern-clock.pd"),
        ("burst_rate", "interrupt_burst_rate", "BURST RATE", 10, 500, "ms", "log", "RHYTHM", "pt-interrupt-burst.pd"),
        ("event_probability", "interrupt_probability", "EVENT PROBABILITY", 0, 1, "%", "lin", "RHYTHM", "pt-interrupt-control.pd"),
        ("swing", "interrupt_swing", "SWING", 0, 0.75, "%", "lin", "RHYTHM", "pt-interrupt-control.pd"),
        ("trigger_sensitivity", "onset", "ONSET SENSITIVITY", 0, 1, "%", "lin", "HERO", "pt-onset.pd"),
        ("retrigger_policy", "interrupt_retrigger_policy", "RETRIGGER POLICY", 0, 2, "policy", "lin", "HERO", "pt-interrupt-control.pd"),
        ("stereo_alternation", "interrupt_stereo_alternation", "STEREO ALTERNATE", 0, 1, "%", "lin", "CHARACTER", "pt-interrupt-gate.pd"),
        ("attack", "interrupt_attack", "GATE ATTACK", 1, 50, "ms", "log", "CHARACTER", "pt-interrupt-gate.pd"),
        ("release", "interrupt_release", "GATE RELEASE", 1, 200, "ms", "log", "CHARACTER", "pt-interrupt-gate.pd"),
        ("variation", "texture", "EVENT SHAPE", 0, 1, "%", "lin", "CHARACTER", "pt-interrupt-repeat-control.pd"),
        ("tone", "tone", "SHARED TONE", 50, 120, "midi", "lin", "SHARED", "pt-output.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
    ),
    "arp": (
        ("note_length", "grain", "NOTE LENGTH", 40, 350, "ms", "log", "CORE", "pt-arp.pd"),
        ("gate", "arp_gate", "GATE LENGTH", 0.05, 1, "%", "lin", "CORE", "pt-arp-sequencer.pd"),
        ("tempo", "bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", "pt-pattern-clock.pd"),
        ("pattern_length", "arp_length", "PATTERN LENGTH", 1, 16, "steps", "lin", "RHYTHM", "pt-arp-sequencer.pd"),
        ("swing", "arp_swing", "SWING", 0, 0.75, "%", "lin", "RHYTHM", "pt-arp-sequencer.pd"),
        ("root_pitch", "pitch", "ROOT PITCH", -24, 24, "st", "lin", "CHARACTER", "pt-arp-sequencer.pd"),
        ("scale", "arp_scale", "SCALE / CHORD", 0, 6, "", "lin", "CHARACTER", "pt-arp-sequencer.pd"),
        ("octave_range", "arp_octaves", "OCTAVE RANGE", 1, 4, "oct", "lin", "CHARACTER", "pt-arp-sequencer.pd"),
        ("direction", "arp_direction", "DIRECTION", 0, 4, "", "lin", "CHARACTER", "pt-arp-sequencer.pd"),
        ("activity", "density", "ACTIVITY", 0, 1, "%", "lin", "RHYTHM", "pt-event-input.pd"),
        ("repeats", "feedback", "REPEATS", 0, 0.97, "%", "lin", "CORE", "pt-arp.pd"),
        ("voice_mix", "arp_voice_mix", "ARP VOICE", 0, 1, "%", "lin", "CORE", "pt-arp.pd"),
        ("tone", "tone", "SHARED TONE", 50, 120, "midi", "lin", "SHARED", "pt-output.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
    ),
    "pattern": (
        ("feedback", "feedback", "FEEDBACK", 0, 0.97, "%", "lin", "CORE", "pt-pattern-engine.pd"),
        ("tap_count", "pattern_tap_count", "TAP COUNT", 1, 4, "taps", "lin", "CORE", "pt-pattern-tap.pd"),
        ("left_division", "pattern_left_division", "LEFT BEAT DIV", 0.125, 4, "beats", "log", "CORE", "pt-pattern-tap.pd"),
        ("right_division", "pattern_right_division", "RIGHT BEAT DIV", 0.125, 4, "beats", "log", "CORE", "pt-pattern-tap.pd"),
        ("tempo", "bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", "pt-pattern-control.pd"),
        ("pattern_length", "pattern_length", "PATTERN LENGTH", 1, 16, "steps", "lin", "RHYTHM", "pt-pattern-control.pd"),
        ("direction", "pattern_direction", "DIRECTION", 0, 3, "direction", "lin", "RHYTHM", "pt-pattern-control.pd"),
        ("swing", "pattern_swing", "SWING", 0, 0.75, "%", "lin", "RHYTHM", "pt-pattern-control.pd"),
        ("rotation", "pattern_rotation", "ROTATION", 0, 15, "steps", "lin", "CHARACTER", "pt-pattern-control.pd"),
        ("diffusion", "pattern_diffusion", "DIFFUSION", 0, 1, "%", "lin", "CHARACTER", "pt-pattern-diffusion.pd"),
        ("stereo_width", "pattern_width", "STEREO WIDTH", 0, 1, "%", "lin", "CHARACTER", "pt-pattern-tap.pd"),
        ("damping", "pattern_damping", "DAMPING", 0, 1, "%", "lin", "CHARACTER", "pt-pattern-tap.pd"),
        ("tap_1_level", "pattern_tap_1_level", "TAP 1 LEVEL", 0, 1, "%", "lin", "HERO", "pt-pattern-tap.pd"),
        ("tap_1_pan", "pattern_tap_1_pan", "TAP 1 PAN", -1, 1, "pan", "lin", "HERO", "pt-pattern-tap.pd"),
        ("tap_2_level", "pattern_tap_2_level", "TAP 2 LEVEL", 0, 1, "%", "lin", "HERO", "pt-pattern-tap.pd"),
        ("tap_2_pan", "pattern_tap_2_pan", "TAP 2 PAN", -1, 1, "pan", "lin", "HERO", "pt-pattern-tap.pd"),
        ("tap_3_level", "pattern_tap_3_level", "TAP 3 LEVEL", 0, 1, "%", "lin", "PITCH", "pt-pattern-tap.pd"),
        ("tap_3_pan", "pattern_tap_3_pan", "TAP 3 PAN", -1, 1, "pan", "lin", "PITCH", "pt-pattern-tap.pd"),
        ("tap_4_level", "pattern_tap_4_level", "TAP 4 LEVEL", 0, 1, "%", "lin", "PITCH", "pt-pattern-tap.pd"),
        ("tap_4_pan", "pattern_tap_4_pan", "TAP 4 PAN", -1, 1, "pan", "lin", "PITCH", "pt-pattern-tap.pd"),
        ("filter", "tone", "FILTER", 50, 120, "midi", "lin", "SHARED", "pt-output.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("mix", "mix", "WET MIX", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
    ),
    "warp": (
        ("regeneration", "feedback", "REGEN", 0, 0.97, "%", "lin", "CORE", "pt-warp-engine.pd"),
        ("pitch_interval", "warp_pitch_interval", "PITCH INTERVAL", -24, 24, "st", "lin", "CORE", "pt-warp-voice.pd"),
        ("pitch_depth", "warp_pitch_depth", "PITCH DEPTH", 0, 1, "%", "lin", "CORE", "pt-warp-voice.pd"),
        ("drive", "warp_drive", "DRIVE", 0, 1, "%", "lin", "CORE", "pt-warp-engine.pd"),
        ("mod_rate", "warp_mod_rate", "MOD RATE", 0.03, 8, "Hz", "log", "RHYTHM", "pt-warp-voice.pd"),
        ("mod_depth", "warp_mod_depth", "MOD DEPTH", 0, 1, "%", "lin", "RHYTHM", "pt-warp-voice.pd"),
        ("mod_waveform", "warp_mod_waveform", "MOD SHAPE", 0, 3, "shape", "lin", "RHYTHM", "pt-warp-voice.pd"),
        ("wow", "warp_wow", "WOW", 0, 1, "%", "lin", "RHYTHM", "pt-warp-voice.pd"),
        ("delay_min", "warp_delay_min", "DELAY MIN", 8, 1200, "ms", "log", "CHARACTER", "pt-warp-voice.pd"),
        ("delay_max", "warp_delay_max", "DELAY MAX", 20, 2400, "ms", "log", "CHARACTER", "pt-warp-voice.pd"),
        ("resonance", "warp_resonance", "RESONANCE", 0, 1, "%", "lin", "CHARACTER", "pt-warp-engine.pd"),
        ("damping", "warp_damping", "DAMPING", 0, 1, "%", "lin", "CHARACTER", "pt-warp-engine.pd"),
        ("stereo_phase", "warp_stereo_phase", "STEREO PHASE", 0, 1, "cycle", "lin", "HERO", "pt-warp-voice.pd"),
        ("stereo_width", "warp_width", "STEREO WIDTH", 0, 1, "%", "lin", "HERO", "pt-warp-engine.pd"),
        ("flutter", "warp_flutter", "FLUTTER", 0, 1, "%", "lin", "HERO", "pt-warp-voice.pd"),
        ("makeup", "warp_makeup", "OUTPUT MAKEUP", 0.25, 2, "x", "log", "HERO", "pt-warp-engine.pd"),
        ("filter", "tone", "FILTER", 50, 120, "midi", "lin", "SHARED", "pt-warp-engine.pd"),
        ("space", "space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
        ("mix", "mix", "WET MIX", 0, 1, "%", "lin", "SHARED", "pt-output.pd"),
    ),
}


EFFECT_SCHEMAS = {
    IDENTITY_BY_EFFECT[effect]: tuple(
        _p(
            effect, name, bridge, label, low, high, unit, curve, group,
            *receivers, modulation_safe=bridge not in _MOTION_UNSAFE_BRIDGE_KEYS,
        )
        for name, bridge, label, low, high, unit, curve, group, *receivers in definitions
    )
    for effect, definitions in _DEFINITIONS.items()
}

# Preserve the complete legacy sound base for every effect/behaviour, not only
# the controls currently shown in its editor.  Hidden compatibility fields are
# never offered as MIDI or UI destinations; they prevent an effect switch,
# project reload, or recovery from inheriting an unrelated effect's old shared
# values while the Pd migration is in progress.
_COMPATIBILITY_RANGES = {
    "grain": (30, 1000, "log"), "delay": (20, 1800, "log"),
    "bpm": (40, 200, "lin"), "pitch": (-24, 24, "lin"),
    "pitchmix": (0, 1, "lin"), "texture": (0, 1, "lin"),
    "density": (0, 1, "lin"), "onset": (0, 1, "lin"),
    "tone": (50, 120, "lin"), "feedback": (0, 0.97, "lin"),
    "space": (0, 1, "lin"), "mix": (0, 1, "lin"),
    "ambient_time": (0, 1, "lin"), "ambient_evolution": (0, 1, "lin"),
    "ambient_regenerate": (0, 1, "lin"),
}

# These are the only effect controls physically stored in the original text
# row.  Semantic Ambient fields were later compatibility additions and must
# not inherit stale values when a 30-value row has no companion document.
_LEGACY_PRESET_BRIDGE_KEYS = frozenset({
    "grain", "delay", "bpm", "pitch", "pitchmix", "texture",
    "density", "onset", "tone", "feedback", "space", "mix",
})


def _storage_schema(identity):
    visible = EFFECT_SCHEMAS[identity]
    effect = EFFECT_IDENTITIES[identity]
    existing = {parameter.bridge_key for parameter in visible}
    hidden = tuple(
        _p(
            effect, f"compat_{bridge}", bridge, f"COMPAT {bridge.upper()}",
            low, high, "", curve, "SHARED", "pt-ui-bridge.pd",
            modulation_safe=False, visible=False,
        )
        for bridge, (low, high, curve) in _COMPATIBILITY_RANGES.items()
        if bridge not in existing
    )
    return visible + hidden


EFFECT_STORAGE_SCHEMAS = {
    identity: _storage_schema(identity) for identity in EFFECT_SCHEMAS
}
PARAMETER_BY_KEY = {
    parameter.key: parameter
    for parameters in EFFECT_SCHEMAS.values()
    for parameter in parameters
}


def schema_for(identity):
    try:
        identity = tuple(int(item) for item in identity)
    except (TypeError, ValueError):
        return ()
    return EFFECT_SCHEMAS.get(identity, ())


def default_bridge_values(identity):
    """Return deterministic visible defaults for a newly selected effect."""
    return {parameter.bridge_key: parameter.default for parameter in schema_for(identity)}


def storage_schema_for(identity):
    try:
        identity = tuple(int(item) for item in identity)
    except (TypeError, ValueError):
        return ()
    return EFFECT_STORAGE_SCHEMAS.get(identity, ())


def migrate_legacy_bridge_values(identity, controls):
    """Combine one old 30-value control base with deterministic deep defaults.

    Only fields present in the legacy preset ABI are inherited from the live
    recall.  Every namespaced field added later starts from its owning effect's
    schema default, independent of whichever processor was active beforehand.
    """
    controls = controls if isinstance(controls, dict) else {}
    values = {}
    for parameter in storage_schema_for(identity):
        value = parameter.default
        if (parameter.bridge_key in _LEGACY_PRESET_BRIDGE_KEYS
                and parameter.bridge_key in controls):
            value = controls[parameter.bridge_key]
        values[parameter.bridge_key] = parameter.clamp(value)
    return values


def effect_name(identity):
    try:
        return EFFECT_IDENTITIES.get(tuple(int(item) for item in identity))
    except (TypeError, ValueError):
        return None


def empty_effect_document():
    return {"version": EFFECT_PARAMETER_VERSION, "effects": {}}


def _migrate_v1_values(name, values):
    """Translate schema-v1 WARP names while retaining its complete old base."""
    if name != "warp" or not isinstance(values, dict):
        return values
    migrated = dict(values)
    aliases = {
        "warp.rate": "warp.compat_bpm",
        "warp.phrase_size": "warp.compat_grain",
        "warp.event_age": "warp.compat_delay",
        "warp.bend_shape": "warp.compat_texture",
    }
    for old, new in aliases.items():
        if old in values:
            migrated.setdefault(new, values[old])
    try:
        bpm = max(40.0, min(200.0, float(values["warp.rate"])))
        migrated.setdefault("warp.mod_rate", bpm / 480.0)
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    try:
        age = max(20.0, min(1800.0, float(values["warp.event_age"])))
        migrated.setdefault("warp.delay_min", max(8.0, age * 0.5))
        migrated.setdefault("warp.delay_max", min(2400.0, age * 1.5))
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    try:
        bend = max(0.0, min(1.0, float(values["warp.bend_shape"])))
        migrated.setdefault("warp.mod_depth", bend)
        migrated.setdefault("warp.pitch_depth", bend * 0.6)
        migrated.setdefault("warp.wow", bend * 0.5)
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    return migrated


def normalize_effect_document(document):
    """Return only known, finite, range-safe namespaced parameters."""
    result = empty_effect_document()
    if not isinstance(document, dict):
        return result
    try:
        source_version = int(document.get("version", 0))
        if source_version not in (
                EFFECT_PARAMETER_VERSION, *EFFECT_PARAMETER_LEGACY_VERSIONS):
            return result
    except (TypeError, ValueError):
        return result
    effects = document.get("effects", {})
    if not isinstance(effects, dict):
        return result
    for name, effect_payload in effects.items():
        identity = IDENTITY_BY_EFFECT.get(str(name))
        if identity is None or not isinstance(effect_payload, dict):
            continue
        variations = effect_payload.get("variations", {})
        if not isinstance(variations, dict):
            continue
        clean_variations = {}
        allowed = {parameter.key: parameter for parameter in storage_schema_for(identity)}
        for variation, values in variations.items():
            try:
                variation_index = max(0, min(3, int(variation)))
            except (TypeError, ValueError):
                continue
            if not isinstance(values, dict):
                continue
            source_values = _migrate_v1_values(name, values) \
                if source_version == 1 else values
            clean = {
                key: allowed[key].clamp(value)
                for key, value in source_values.items()
                if key in allowed
            }
            if clean:
                clean_variations[str(variation_index)] = clean
        clean_patterns = {}
        patterns = effect_payload.get("patterns", {})
        normalizer = {
            "arp": normalize_arp_pattern,
            "seq": normalize_seq_pattern,
            "blocks": normalize_mask_pattern,
            "interrupt": normalize_mask_pattern,
            "pattern": normalize_mask_pattern,
        }.get(name)
        if normalizer is not None and isinstance(patterns, dict):
            for variation, pattern in patterns.items():
                try:
                    variation_index = max(0, min(3, int(variation)))
                except (TypeError, ValueError):
                    continue
                clean_patterns[str(variation_index)] = normalizer(pattern)
        if clean_variations or clean_patterns:
            payload = {"variations": clean_variations}
            if clean_patterns:
                payload["patterns"] = clean_patterns
            result["effects"][name] = payload
    return result


class EffectParameterState:
    """In-memory values keyed by canonical effect, behaviour, and parameter."""

    def __init__(self, document=None):
        self._document = normalize_effect_document(document)

    def to_dict(self):
        # Normalization also gives callers an independent deep structure.
        return normalize_effect_document(self._document)

    def load_dict(self, document, *, merge=False):
        clean = normalize_effect_document(document)
        if not merge:
            self._document = clean
            return
        for name, effect_payload in clean["effects"].items():
            destination = self._document["effects"].setdefault(name, {"variations": {}})
            destination["variations"].update(effect_payload["variations"])
            if effect_payload.get("patterns"):
                destination.setdefault("patterns", {}).update(effect_payload["patterns"])

    def has(self, identity, variation=0):
        name = effect_name(identity)
        key = str(max(0, min(3, int(variation))))
        payload = self._document["effects"].get(name, {}) if name else {}
        return bool(
            payload.get("variations", {}).get(key)
            or payload.get("patterns", {}).get(key)
        )

    def capture(self, identity, variation, controls):
        name = effect_name(identity)
        if name is None or not isinstance(controls, dict):
            return {}
        values = {}
        for parameter in storage_schema_for(identity):
            if parameter.bridge_key in controls:
                values[parameter.key] = parameter.clamp(controls[parameter.bridge_key])
        if values:
            effect_payload = self._document["effects"].setdefault(
                name, {"variations": {}}
            )
            effect_payload["variations"][str(max(0, min(3, int(variation))))] = values
        return dict(values)

    def set_bridge_value(self, identity, variation, bridge_key, value):
        name = effect_name(identity)
        if name is None:
            return False
        matches = [
            parameter for parameter in storage_schema_for(identity)
            if parameter.bridge_key == bridge_key
        ]
        if not matches:
            return False
        effect_payload = self._document["effects"].setdefault(
            name, {"variations": {}}
        )
        values = effect_payload["variations"].setdefault(
            str(max(0, min(3, int(variation)))), {}
        )
        for parameter in matches:
            values[parameter.key] = parameter.clamp(value)
        return True

    def bridge_values(self, identity, variation=0):
        name = effect_name(identity)
        if name is None:
            return {}
        values = self._document["effects"].get(name, {}).get(
            "variations", {}).get(str(max(0, min(3, int(variation)))), {})
        result = {}
        parameters = storage_schema_for(identity)
        # Compatibility adapters watch grain/density/feedback and mirror them
        # into semantic ambient controls.  Send hidden aliases first so an
        # explicit semantic value is authoritative, matching live UI writes.
        for parameter in tuple(p for p in parameters if not p.visible) + tuple(
                p for p in parameters if p.visible):
            if parameter.key in values:
                result[parameter.bridge_key] = parameter.clamp(values[parameter.key])
        return result

    def effect_dict(self, identity, variation=None):
        name = effect_name(identity)
        if name is None or name not in self._document["effects"]:
            return empty_effect_document()
        effect_payload = self._document["effects"][name]
        if variation is None:
            selected = {name: effect_payload}
        else:
            key = str(max(0, min(3, int(variation))))
            values = effect_payload.get("variations", {}).get(key)
            pattern = effect_payload.get("patterns", {}).get(key)
            if values or pattern:
                payload = {"variations": {key: values} if values else {}}
                if pattern:
                    payload["patterns"] = {key: pattern}
                selected = {name: payload}
            else:
                selected = {}
        return normalize_effect_document({
            "version": EFFECT_PARAMETER_VERSION,
            "effects": selected,
        })

    def pattern(self, identity, variation=0):
        """Return the validated structured pattern for a sequenced effect."""
        name = effect_name(identity)
        normalizer = {
            "arp": normalize_arp_pattern,
            "seq": normalize_seq_pattern,
            "blocks": normalize_mask_pattern,
            "interrupt": normalize_mask_pattern,
            "pattern": normalize_mask_pattern,
        }.get(name)
        if normalizer is None:
            return None
        key = str(max(0, min(3, int(variation))))
        pattern = self._document["effects"].get(name, {}).get(
            "patterns", {}).get(key)
        return normalizer(pattern)

    def set_pattern(self, identity, variation, pattern):
        name = effect_name(identity)
        normalizer = {
            "arp": normalize_arp_pattern,
            "seq": normalize_seq_pattern,
            "blocks": normalize_mask_pattern,
            "interrupt": normalize_mask_pattern,
            "pattern": normalize_mask_pattern,
        }.get(name)
        if normalizer is None:
            return False
        payload = self._document["effects"].setdefault(name, {"variations": {}})
        payload.setdefault("patterns", {})[
            str(max(0, min(3, int(variation))))
        ] = normalizer(pattern)
        return True
