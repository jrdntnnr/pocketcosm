"""Reusable, versioned step-pattern data for Pocketcosm sequenced effects.

The model is intentionally independent from pygame and Pure Data. ARP is its
first consumer. SEQ now shares the editor/persistence contract while keeping a
dedicated semitone model; later sequenced effects can do the same without
forcing their musical data into ARP's scale-slot representation.
"""

from __future__ import annotations

from copy import deepcopy
import math


STEP_PATTERN_VERSION = 1
MAX_PATTERN_STEPS = 16
MAX_NOTE_SLOTS = 8

ARP_SCALE_NAMES = (
    "CHROMATIC", "MAJOR", "MINOR", "PENTATONIC", "FIFTHS", "OCTAVES", "USER",
)
ARP_DIRECTION_NAMES = ("UP", "DOWN", "BOUNCE", "RANDOM", "AS PLAYED")
SEQ_DIRECTION_NAMES = ("FORWARD", "REVERSE", "PENDULUM", "RANDOM")
ARP_SCALE_OFFSETS = (
    (0, 1, 2, 3, 4, 5, 6, 7),
    (0, 2, 4, 5, 7, 9, 11, 12),
    (0, 2, 3, 5, 7, 8, 10, 12),
    (0, 2, 4, 7, 9, 12, 14, 16),
    (0, 7, 12, 19, 24, 31, 36, 43),
    (0, 12, 24, 36, 48, 60, 72, 84),
)
DEFAULT_USER_NOTES = (0, 2, 3, 7, 10, 12, 15, 19)
DEFAULT_SEQ_PITCHES = (0, 7, -5, 12, 0, -12, 7, 5,
                       0, 7, -5, 12, 0, -12, 5, -7)


def _finite(value, fallback):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return fallback
    return value if math.isfinite(value) else fallback


def _integer(value, fallback, low, high):
    value = _finite(value, fallback)
    return max(low, min(high, int(round(value))))


def default_step(index=0):
    return {
        "note": int(index) % MAX_NOTE_SLOTS,
        "enabled": True,
        "probability": 1.0,
        "accent": False,
        "ratchet": 1,
    }


def normalize_step(step, index=0):
    if not isinstance(step, dict):
        step = {}
    return {
        "note": _integer(step.get("note", index), index, 0, MAX_NOTE_SLOTS - 1),
        "enabled": bool(step.get("enabled", True)),
        "probability": max(0.0, min(1.0, _finite(step.get("probability", 1.0), 1.0))),
        "accent": bool(step.get("accent", False)),
        "ratchet": _integer(step.get("ratchet", 1), 1, 1, 4),
    }


def default_arp_pattern():
    return {
        "version": STEP_PATTERN_VERSION,
        "steps": [default_step(index) for index in range(MAX_PATTERN_STEPS)],
        "user_notes": list(DEFAULT_USER_NOTES),
        "seed": 1701,
        "onset_reset": False,
    }


def normalize_arp_pattern(pattern):
    """Return a complete, bounded ARP pattern; malformed data cannot leak in."""
    if not isinstance(pattern, dict):
        return default_arp_pattern()
    try:
        version = int(pattern.get("version", 0))
    except (TypeError, ValueError, OverflowError):
        version = 0
    if version != STEP_PATTERN_VERSION:
        return default_arp_pattern()

    raw_steps = pattern.get("steps", [])
    if not isinstance(raw_steps, (list, tuple)):
        raw_steps = []
    steps = [
        normalize_step(raw_steps[index] if index < len(raw_steps) else {}, index)
        for index in range(MAX_PATTERN_STEPS)
    ]

    raw_notes = pattern.get("user_notes", DEFAULT_USER_NOTES)
    if not isinstance(raw_notes, (list, tuple)):
        raw_notes = DEFAULT_USER_NOTES
    notes = [
        _integer(value, DEFAULT_USER_NOTES[index], -24, 48)
        for index, value in enumerate(raw_notes[:MAX_NOTE_SLOTS])
    ]
    minimum = min(4, MAX_NOTE_SLOTS)
    while len(notes) < minimum:
        notes.append(DEFAULT_USER_NOTES[len(notes)])
    return {
        "version": STEP_PATTERN_VERSION,
        "steps": steps,
        "user_notes": notes,
        "seed": _integer(pattern.get("seed", 1701), 1701, 0, 65535),
        "onset_reset": bool(pattern.get("onset_reset", False)),
    }


def encode_step(step):
    """Pack one step into a Pd-safe 14-bit integer transport value."""
    step = normalize_step(step)
    probability = _integer(step["probability"] * 100.0, 100, 0, 100)
    return (
        step["note"]
        + (8 if step["enabled"] else 0)
        + probability * 16
        + (2048 if step["accent"] else 0)
        + (step["ratchet"] - 1) * 4096
    )


def decode_step(value):
    value = _integer(value, 0, 0, 16383)
    return normalize_step({
        "note": value % 8,
        "enabled": (value // 8) % 2,
        "probability": ((value // 16) % 128) / 100.0,
        "accent": (value // 2048) % 2,
        "ratchet": ((value // 4096) % 4) + 1,
    })


def default_seq_step(index=0):
    return {
        "pitch": DEFAULT_SEQ_PITCHES[int(index) % MAX_PATTERN_STEPS],
        "enabled": True,
        "probability": 1.0,
        "accent": False,
        "ratchet": 1,
    }


def normalize_seq_step(step, index=0):
    if not isinstance(step, dict):
        step = {}
    fallback = DEFAULT_SEQ_PITCHES[index % MAX_PATTERN_STEPS]
    return {
        "pitch": _integer(step.get("pitch", fallback), fallback, -24, 24),
        "enabled": bool(step.get("enabled", True)),
        "probability": max(
            0.0, min(1.0, _finite(step.get("probability", 1.0), 1.0))
        ),
        "accent": bool(step.get("accent", False)),
        "ratchet": _integer(step.get("ratchet", 1), 1, 1, 4),
    }


def default_seq_pattern():
    return {
        "version": STEP_PATTERN_VERSION,
        "steps": [default_seq_step(index) for index in range(MAX_PATTERN_STEPS)],
        "seed": 2719,
    }


def normalize_seq_pattern(pattern):
    """Return a complete, bounded 16-step semitone sequence."""
    if not isinstance(pattern, dict):
        return default_seq_pattern()
    try:
        version = int(pattern.get("version", 0))
    except (TypeError, ValueError, OverflowError):
        version = 0
    if version != STEP_PATTERN_VERSION:
        return default_seq_pattern()
    raw_steps = pattern.get("steps", [])
    if not isinstance(raw_steps, (list, tuple)):
        raw_steps = []
    return {
        "version": STEP_PATTERN_VERSION,
        "steps": [
            normalize_seq_step(
                raw_steps[index] if index < len(raw_steps) else {}, index
            )
            for index in range(MAX_PATTERN_STEPS)
        ],
        "seed": _integer(pattern.get("seed", 2719), 2719, 0, 65535),
    }


def encode_seq_step(step):
    """Pack one SEQ step into an exactly representable 17-bit Pd integer."""
    step = normalize_seq_step(step)
    probability = _integer(step["probability"] * 100.0, 100, 0, 100)
    return (
        step["pitch"] + 24
        + (64 if step["enabled"] else 0)
        + probability * 128
        + (16384 if step["accent"] else 0)
        + (step["ratchet"] - 1) * 32768
    )


def decode_seq_step(value):
    value = _integer(value, 0, 0, 131071)
    return normalize_seq_step({
        "pitch": (value % 64) - 24,
        "enabled": (value // 64) % 2,
        "probability": ((value // 128) % 128) / 100.0,
        "accent": (value // 16384) % 2,
        "ratchet": ((value // 32768) % 4) + 1,
    })


class StepPatternState:
    """Small mutable facade shared by touch editors and persistence adapters."""

    def __init__(self, pattern=None):
        self._pattern = normalize_arp_pattern(pattern)

    def to_dict(self):
        return deepcopy(normalize_arp_pattern(self._pattern))

    @property
    def steps(self):
        return self._pattern["steps"]

    @property
    def user_notes(self):
        return self._pattern["user_notes"]

    def set_step(self, index, **changes):
        index = _integer(index, 0, 0, MAX_PATTERN_STEPS - 1)
        updated = dict(self.steps[index])
        updated.update(changes)
        self.steps[index] = normalize_step(updated, index)
        return dict(self.steps[index])

    def set_user_note(self, index, semitones):
        index = _integer(index, 0, 0, MAX_NOTE_SLOTS - 1)
        while len(self.user_notes) <= index:
            self.user_notes.append(DEFAULT_USER_NOTES[len(self.user_notes)])
        self.user_notes[index] = _integer(semitones, 0, -24, 48)
        return self.user_notes[index]

    def set_user_note_count(self, count):
        count = _integer(count, 8, 4, MAX_NOTE_SLOTS)
        del self.user_notes[count:]
        while len(self.user_notes) < count:
            self.user_notes.append(DEFAULT_USER_NOTES[len(self.user_notes)])

    def reset_notes(self):
        self._pattern["user_notes"] = list(DEFAULT_USER_NOTES)

    def reset_steps(self):
        self._pattern["steps"] = [
            default_step(index) for index in range(MAX_PATTERN_STEPS)
        ]

    def set_seed(self, seed):
        self._pattern["seed"] = _integer(seed, 1701, 0, 65535)

    def toggle_onset_reset(self):
        self._pattern["onset_reset"] = not self._pattern["onset_reset"]

    def bridge_values(self):
        values = {
            f"arp_step_{index}": encode_step(step)
            for index, step in enumerate(self.steps)
        }
        values.update({
            f"arp_note_{index}": self.user_notes[
                min(index, len(self.user_notes) - 1)
            ]
            for index in range(MAX_NOTE_SLOTS)
        })
        values["arp_note_count"] = len(self.user_notes)
        values["arp_seed"] = self._pattern["seed"]
        values["arp_onset_reset"] = 1 if self._pattern["onset_reset"] else 0
        return values


class SeqPatternState:
    """Mutable, versioned state for Micro Loop SEQ's authored steps."""

    def __init__(self, pattern=None):
        self._pattern = normalize_seq_pattern(pattern)

    def to_dict(self):
        return deepcopy(normalize_seq_pattern(self._pattern))

    @property
    def steps(self):
        return self._pattern["steps"]

    def set_step(self, index, **changes):
        index = _integer(index, 0, 0, MAX_PATTERN_STEPS - 1)
        updated = dict(self.steps[index])
        updated.update(changes)
        self.steps[index] = normalize_seq_step(updated, index)
        return dict(self.steps[index])

    def reset_steps(self):
        self._pattern["steps"] = [
            default_seq_step(index) for index in range(MAX_PATTERN_STEPS)
        ]

    def set_seed(self, seed):
        self._pattern["seed"] = _integer(seed, 2719, 0, 65535)

    def bridge_values(self):
        values = {
            f"seq_step_{index}": encode_seq_step(step)
            for index, step in enumerate(self.steps)
        }
        values["seq_seed"] = self._pattern["seed"]
        return values


def default_mask_pattern():
    """Default compact event mask used by Glitch and Pattern effects."""
    return {
        "version": STEP_PATTERN_VERSION,
        "steps": [True] * MAX_PATTERN_STEPS,
        "seed": 4093,
        "undo_steps": [],
    }


def normalize_mask_pattern(pattern):
    if not isinstance(pattern, dict):
        return default_mask_pattern()
    try:
        version = int(pattern.get("version", 0))
    except (TypeError, ValueError, OverflowError):
        version = 0
    if version != STEP_PATTERN_VERSION:
        return default_mask_pattern()
    raw_steps = pattern.get("steps", [])
    if not isinstance(raw_steps, (list, tuple)):
        raw_steps = []
    steps = [
        bool(raw_steps[index]) if index < len(raw_steps) else True
        for index in range(MAX_PATTERN_STEPS)
    ]
    raw_undo = pattern.get("undo_steps", [])
    undo_steps = (
        [bool(raw_undo[index]) for index in range(MAX_PATTERN_STEPS)]
        if isinstance(raw_undo, (list, tuple)) and len(raw_undo) >= MAX_PATTERN_STEPS
        else []
    )
    return {
        "version": STEP_PATTERN_VERSION,
        "steps": steps,
        "seed": _integer(pattern.get("seed", 4093), 4093, 0, 65535),
        "undo_steps": undo_steps,
    }


class MaskPatternState:
    """Compact 16-step mask with deterministic regenerate and one-level undo."""

    def __init__(self, pattern=None):
        self._pattern = normalize_mask_pattern(pattern)

    def to_dict(self):
        return deepcopy(normalize_mask_pattern(self._pattern))

    @property
    def steps(self):
        return self._pattern["steps"]

    @property
    def can_undo(self):
        return len(self._pattern["undo_steps"]) == MAX_PATTERN_STEPS

    def set_step(self, index, enabled):
        index = _integer(index, 0, 0, MAX_PATTERN_STEPS - 1)
        self.steps[index] = bool(enabled)
        return self.steps[index]

    def transform(self, operation):
        self._pattern["undo_steps"] = list(self.steps)
        if operation == "all":
            self._pattern["steps"] = [True] * MAX_PATTERN_STEPS
        elif operation == "even":
            self._pattern["steps"] = [index % 2 == 0 for index in range(MAX_PATTERN_STEPS)]
        elif operation == "odd":
            self._pattern["steps"] = [index % 2 == 1 for index in range(MAX_PATTERN_STEPS)]
        elif operation == "invert":
            self._pattern["steps"] = [not enabled for enabled in self.steps]
        else:
            raise ValueError(f"unknown mask transform: {operation}")

    def randomize(self):
        self._pattern["undo_steps"] = list(self.steps)
        seed = (self._pattern["seed"] * 25173 + 13849) % 65536
        value = seed
        steps = []
        for _index in range(MAX_PATTERN_STEPS):
            value = (value * 1103515245 + 12345) & 0x7fffffff
            steps.append((value % 100) < 50)
        if not any(steps):
            steps[seed % MAX_PATTERN_STEPS] = True
        self._pattern["steps"] = steps
        self._pattern["seed"] = seed
        return list(steps)

    def undo(self):
        if not self.can_undo:
            return False
        current = list(self.steps)
        self._pattern["steps"] = list(self._pattern["undo_steps"])
        self._pattern["undo_steps"] = current
        return True

    def bridge_values(self, prefix):
        prefix = str(prefix).strip().replace("-", "_")
        values = {
            f"{prefix}_mask_{index}": 1 if enabled else 0
            for index, enabled in enumerate(self.steps)
        }
        values[f"{prefix}_seed"] = self._pattern["seed"]
        return values
