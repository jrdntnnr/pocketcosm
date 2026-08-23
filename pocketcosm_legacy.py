"""Intentional access and truthful controls for Pocketcosm's legacy sounds."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LegacySound:
    key: str
    label: str
    mode: int
    variant: int
    family: str
    description: str


@dataclass(frozen=True)
class LegacyParameter:
    bridge_key: str
    label: str
    low: float
    high: float
    unit: str
    curve: str
    group: str
    default: float


LEGACY_SOUNDS = (
    LegacySound("chop", "CHOP", 1, 2, "glitch", "Original chopped repeater"),
    LegacySound("arp_down", "ARP DOWN", 2, 1, "arp", "Original descending repeat arp"),
    LegacySound("arp_random", "ARP RANDOM", 2, 2, "arp", "Original random repeat arp"),
    LegacySound("tape_reverse", "TAPE REVERSE", 3, 0, "reverse", "Reverse memory at tape speed"),
    LegacySound("reverse_swell", "REVERSE SWELL", 3, 1, "reverse", "Half-speed enveloped reverse"),
    LegacySound("reverse_warp", "REVERSE WARP", 3, 2, "reverse", "Fast offset reverse field"),
    LegacySound("ping", "PING", 4, 1, "delay", "Original clocked ping-pong delay"),
)
LEGACY_BY_ENGINE = {(sound.mode, sound.variant): sound for sound in LEGACY_SOUNDS}


def _p(key, label, low, high, unit, curve, group, default):
    return LegacyParameter(
        key, label, float(low), float(high), unit, curve, group, float(default)
    )


_GLITCH = (
    _p("grain", "CHOP SIZE", 30, 350, "ms", "log", "CORE", 210),
    _p("feedback", "REPEATS", 0, 0.97, "%", "lin", "CORE", 0.52),
    _p("mix", "WET MIX", 0, 1, "%", "lin", "CORE", 0.91),
    _p("bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", 108),
    _p("density", "ACTIVITY", 0, 1, "%", "lin", "RHYTHM", 0.7),
    _p("onset", "TRIGGER SENS", 0, 1, "%", "lin", "RHYTHM", 0.5),
    _p("texture", "CHOP SHAPE", 0, 1, "%", "lin", "CHARACTER", 0.52),
    _p("tone", "FILTER", 50, 120, "midi", "lin", "SHARED", 88),
    _p("space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", 0.3),
)

_ARP = (
    _p("grain", "NOTE LENGTH", 40, 350, "ms", "log", "CORE", 150),
    _p("feedback", "REPEATS", 0, 0.97, "%", "lin", "CORE", 0.58),
    _p("mix", "WET MIX", 0, 1, "%", "lin", "CORE", 0.93),
    _p("bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", 132),
    _p("density", "ACTIVITY", 0, 1, "%", "lin", "RHYTHM", 0.72),
    _p("onset", "TRIGGER", 0, 1, "%", "lin", "RHYTHM", 0.5),
    _p("pitch", "ROOT PITCH", -24, 24, "st", "lin", "CHARACTER", -12),
    _p("tone", "FILTER", 50, 120, "midi", "lin", "SHARED", 100),
    _p("space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", 0.48),
)

_DELAY = (
    _p("feedback", "FEEDBACK", 0, 0.97, "%", "lin", "CORE", 0.66),
    _p("mix", "WET MIX", 0, 1, "%", "lin", "CORE", 0.9),
    _p("bpm", "TEMPO", 40, 200, "bpm", "lin", "RHYTHM", 122),
    _p("subdivision", "BEAT DIVISION", 0.125, 1, "beats", "log", "RHYTHM", 0.333333),
    _p("tone", "FILTER", 50, 120, "midi", "lin", "CHARACTER", 98),
    _p("space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", 0.46),
)

_REVERSE = (
    _p("reverse_window", "WINDOW", 120, 2400, "ms", "log", "CORE", 420),
    _p("reverse_read_offset", "READ OFFSET", 5, 3000, "ms", "log", "CORE", 480),
    _p("reverse_feedback_send", "FEEDBACK SEND", 0, 0.9, "%", "lin", "CORE", 0.35),
    _p("mix", "WET MIX", 0, 1, "%", "lin", "CORE", 0.9),
    _p("reverse_speed_ratio", "SPEED RATIO", 0.25, 2, "x", "log", "RHYTHM", 1),
    _p("reverse_direction", "DIRECTION", 0, 1, "direction", "lin", "RHYTHM", 1),
    _p("reverse_crossfade", "CROSSFADE", 10, 500, "ms", "log", "RHYTHM", 90),
    _p("reverse_envelope", "SWELL ENVELOPE", 0, 1, "%", "lin", "RHYTHM", 0.15),
    _p("reverse_stereo_offset", "STEREO OFFSET", 0, 120, "ms", "lin", "CHARACTER", 18),
    _p("tone", "FILTER", 50, 120, "midi", "lin", "SHARED", 108),
    _p("space", "SHARED SPACE", 0, 1, "%", "lin", "SHARED", 0.3),
)

LEGACY_SCHEMAS = {
    "chop": _GLITCH,
    "arp_down": _ARP,
    "arp_random": _ARP,
    "ping": _DELAY,
    "tape_reverse": _REVERSE,
    "reverse_swell": _REVERSE,
    "reverse_warp": _REVERSE,
}

_REVERSE_DEFAULTS = {
    "tape_reverse": {
        "reverse_window": 420, "reverse_read_offset": 480,
        "reverse_speed_ratio": 1, "reverse_direction": 1,
        "reverse_crossfade": 90, "reverse_envelope": 0.15,
        "reverse_stereo_offset": 18, "reverse_feedback_send": 0.35,
    },
    "reverse_swell": {
        "reverse_window": 980, "reverse_read_offset": 1500,
        "reverse_speed_ratio": 0.5, "reverse_direction": 1,
        "reverse_crossfade": 220, "reverse_envelope": 1,
        "reverse_stereo_offset": 32, "reverse_feedback_send": 0.55,
    },
    "reverse_warp": {
        "reverse_window": 360, "reverse_read_offset": 760,
        "reverse_speed_ratio": 1.5, "reverse_direction": 1,
        "reverse_crossfade": 55, "reverse_envelope": 0.45,
        "reverse_stereo_offset": 65, "reverse_feedback_send": 0.62,
    },
}

LEGACY_STATE_KEYS = (
    "reverse_window", "reverse_read_offset", "reverse_speed_ratio",
    "reverse_direction", "reverse_crossfade", "reverse_envelope",
    "reverse_stereo_offset", "reverse_feedback_send",
)


def legacy_sound_for_engine(mode, variant):
    try:
        return LEGACY_BY_ENGINE.get((int(mode), max(0, min(2, round(variant)))))
    except (TypeError, ValueError, OverflowError):
        return None


def legacy_schema(sound):
    key = sound.key if isinstance(sound, LegacySound) else str(sound)
    return LEGACY_SCHEMAS.get(key, ())


def legacy_defaults(sound):
    key = sound.key if isinstance(sound, LegacySound) else str(sound)
    values = {parameter.bridge_key: parameter.default for parameter in legacy_schema(key)}
    values.update(_REVERSE_DEFAULTS.get(key, {}))
    return values


def migrate_legacy_preset(sound, values):
    """Derive dedicated controls from one recalled 30-value legacy preset.

    Reverse historically stored its window and read offset in the generic
    ``grain`` and ``delay`` columns.  Keep those values when no companion with
    dedicated controls exists; the old text row itself remains untouched.
    """
    migrated = legacy_defaults(sound)
    if not isinstance(sound, LegacySound) or sound.family != "reverse":
        return migrated
    values = values if isinstance(values, dict) else {}
    for source, target, low, high in (
        ("grain", "reverse_window", 120.0, 2400.0),
        ("delay", "reverse_read_offset", 5.0, 3000.0),
    ):
        try:
            value = float(values[source])
            if value == value and value not in (float("inf"), float("-inf")):
                migrated[target] = max(low, min(high, value))
        except (KeyError, TypeError, ValueError, OverflowError):
            pass
    return migrated


def legacy_group(sound, group):
    return tuple(parameter for parameter in legacy_schema(sound) if parameter.group == group)


def normalize_legacy_values(values):
    """Return finite, range-safe dedicated legacy controls for persistence."""
    if not isinstance(values, dict):
        return {}
    ranges = {
        parameter.bridge_key: (parameter.low, parameter.high)
        for schema in LEGACY_SCHEMAS.values()
        for parameter in schema
        if parameter.bridge_key in LEGACY_STATE_KEYS
    }
    result = {}
    for key in LEGACY_STATE_KEYS:
        try:
            low, high = ranges[key]
            value = float(values[key])
            if value == value and value not in (float("inf"), float("-inf")):
                result[key] = max(low, min(high, value))
        except (KeyError, TypeError, ValueError, OverflowError):
            pass
    return result
