"""MIDI learn, mapping, pickup, conflict, and persistence support."""

from __future__ import annotations

import json
import math
import os
import pathlib
import tempfile

from pocketcosm_effects import EFFECT_SCHEMAS
from pocketcosm_legacy import LEGACY_STATE_KEYS, legacy_schema


_LEGACY_MIDI_DESTINATIONS = (
    ("ambient_time", "TIME", "continuous", 0.0, 1.0),
    ("ambient_evolution", "EVOLUTION", "continuous", 0.0, 1.0),
    ("ambient_regenerate", "REGENERATE", "continuous", 0.0, 1.0),
    ("mix", "MIX", "continuous", 0.0, 1.0),
    ("space", "SPACE", "continuous", 0.0, 1.0),
    ("tone", "TONE", "continuous", 50.0, 120.0),
    ("feedback", "LEGACY FEEDBACK", "continuous", 0.0, 0.97),
    ("grain", "LEGACY GRAIN", "continuous", 40.0, 1000.0),
    ("density", "ACTIVITY", "continuous", 0.0, 1.0),
    ("onset", "TRIGGER SENSITIVITY", "continuous", 0.0, 1.0),
    ("texture", "SHAPE", "continuous", 0.0, 1.0),
    ("pitch", "PITCH", "continuous", -24.0, 24.0),
    ("pitchmix", "PITCH VOICE", "continuous", 0.0, 1.0),
    ("bpm", "TEMPO", "continuous", 40.0, 200.0),
    ("subdivision", "BEAT DIVISION", "continuous", 0.125, 1.0),
    ("input_gain", "INPUT GAIN", "continuous", 0.0, 8.0),
    ("output_gain", "OUTPUT TRIM", "continuous", 0.0, 2.0),
    ("master_volume", "SYSTEM VOLUME", "continuous", 0.0, 4.0),
    ("layer_crossfade", "LAYER CROSSFADE", "continuous", 0.0, 1.0),
    ("loop_gain", "LAYER A GAIN", "continuous", 0.0, 2.0),
    ("layer2_gain", "LAYER B GAIN", "continuous", 0.0, 2.0),
    ("loop_pan", "LAYER A PAN", "continuous", -1.0, 1.0),
    ("layer2_pan", "LAYER B PAN", "continuous", -1.0, 1.0),
    ("scene_morph", "SCENE MORPH", "continuous", 0.0, 1.0),
    ("freeze", "HOLD", "toggle", 0.0, 1.0),
    ("ambient_capture", "CAPTURE", "toggle", 0.0, 1.0),
    ("ambient_panic", "PANIC CLEAR", "action", 0.0, 1.0),
    ("bypass", "BYPASS", "toggle", 0.0, 1.0),
    ("loop_play", "LAYER A PLAY", "toggle", 0.0, 1.0),
    ("layer2_play", "LAYER B PLAY", "toggle", 0.0, 1.0),
    ("loop_mute", "MUTE LAYER A", "toggle", 0.0, 1.0),
    ("layer2_mute", "MUTE LAYER B", "toggle", 0.0, 1.0),
    ("record_request", "LAYER A RECORD", "action", 0.0, 1.0),
    ("overdub_request", "LAYER A OVERDUB", "action", 0.0, 1.0),
    ("undo", "LAYER A UNDO", "action", 0.0, 1.0),
    ("layer2_record_request", "LAYER B RECORD", "action", 0.0, 1.0),
    ("layer2_overdub_request", "LAYER B OVERDUB", "action", 0.0, 1.0),
    ("layer2_undo", "LAYER B UNDO", "action", 0.0, 1.0),
    ("scene_a", "CAPTURE SCENE A", "ui_action", 0.0, 1.0),
    ("scene_b", "CAPTURE SCENE B", "ui_action", 0.0, 1.0),
    ("output_record", "RECORD OUTPUT", "ui_action", 0.0, 1.0),
    ("project_save", "SAVE PROJECT", "ui_action", 0.0, 1.0),
    ("project_load", "LOAD PROJECT", "ui_action", 0.0, 1.0),
)

EFFECT_MIDI_DESTINATIONS = tuple(
    (parameter.key, f"{parameter.effect.upper()} · {parameter.label}",
     "continuous", parameter.low, parameter.high)
    for identity in sorted(EFFECT_SCHEMAS)
    for parameter in EFFECT_SCHEMAS[identity]
)
_LEGACY_DEEP_MIDI_DESTINATIONS = tuple(
    (parameter.bridge_key, f"LEGACY REVERSE · {parameter.label}",
     "continuous", parameter.low, parameter.high)
    for parameter in legacy_schema("tape_reverse")
    if parameter.bridge_key in LEGACY_STATE_KEYS
)
MIDI_DESTINATIONS = (
    _LEGACY_MIDI_DESTINATIONS + EFFECT_MIDI_DESTINATIONS
    + _LEGACY_DEEP_MIDI_DESTINATIONS
)
DESTINATION_BY_KEY = {item[0]: item for item in MIDI_DESTINATIONS}

_GLOBAL_MIDI_KEYS = {
    "input_gain", "output_gain", "master_volume", "layer_crossfade",
    "loop_gain", "layer2_gain", "loop_pan", "layer2_pan", "scene_morph",
    "freeze", "ambient_capture", "ambient_panic", "bypass", "loop_play",
    "layer2_play", "loop_mute", "layer2_mute", "record_request",
    "overdub_request", "undo", "layer2_record_request",
    "layer2_overdub_request", "layer2_undo", "scene_a", "scene_b",
    "output_record", "project_save", "project_load",
}
_GLOBAL_MIDI_DESTINATIONS = tuple(
    destination for destination in _LEGACY_MIDI_DESTINATIONS
    if destination[0] in _GLOBAL_MIDI_KEYS
)


def midi_destinations_for_effect(identity):
    """Show active-effect parameters plus genuinely global destinations."""
    try:
        parameters = EFFECT_SCHEMAS.get(tuple(int(item) for item in identity), ())
    except (TypeError, ValueError):
        parameters = ()
    effect_destinations = tuple(
        DESTINATION_BY_KEY[parameter.key] for parameter in parameters
    )
    return effect_destinations + _GLOBAL_MIDI_DESTINATIONS


def midi_destinations_for_legacy(sound):
    """Show only controls consumed by the selected retained legacy engine."""
    destinations = []
    seen = set()
    for parameter in legacy_schema(sound):
        destination = (
            parameter.bridge_key,
            f"{sound.label} · {parameter.label}",
            "continuous",
            parameter.low,
            parameter.high,
        )
        if parameter.bridge_key in DESTINATION_BY_KEY and destination[0] not in seen:
            destinations.append(destination)
            seen.add(destination[0])
    destinations.extend(
        destination for destination in _GLOBAL_MIDI_DESTINATIONS
        if destination[0] not in seen
    )
    return tuple(destinations)


def _normalize_mapping(mapping):
    if not isinstance(mapping, dict) or mapping.get("target") not in DESTINATION_BY_KEY:
        return None
    event_type = mapping.get("event_type")
    if event_type not in ("cc", "note"):
        return None
    target_type = DESTINATION_BY_KEY[mapping["target"]][2]
    mode = str(mapping.get("mode", "absolute" if target_type == "continuous" else "toggle"))
    if target_type == "continuous" and mode not in ("absolute", "pickup"):
        mode = "absolute"
    elif target_type != "continuous" and mode not in ("toggle", "momentary"):
        mode = "toggle"
    try:
        number = max(0, min(127, int(mapping.get("number", 0))))
        channel = max(0, min(16, int(mapping.get("channel", 0))))
        low = float(mapping.get("low", 0.0))
        high = float(mapping.get("high", 1.0))
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(low) or not math.isfinite(high):
        return None
    low, high = sorted((max(0.0, min(1.0, low)), max(0.0, min(1.0, high))))
    return {
        "event_type": event_type,
        "number": number,
        "channel": channel,
        "target": mapping["target"],
        "mode": mode,
        "low": low,
        "high": high,
        "invert": bool(mapping.get("invert", False)),
    }


class MidiMappingEngine:
    def __init__(self, mappings=None):
        self.mappings = []
        self.armed_target = None
        self.last_event = None
        self._edge = {}
        self._pickup = {}
        self.load(mappings or [])

    def load(self, mappings):
        self.mappings = []
        if isinstance(mappings, list):
            for mapping in mappings:
                normalized = _normalize_mapping(mapping)
                if normalized:
                    self.mappings = [
                        item for item in self.mappings
                        if item["target"] != normalized["target"]
                    ]
                    self.mappings.append(normalized)
        self._edge = {}
        self._pickup = {}

    def arm(self, target):
        if target not in DESTINATION_BY_KEY:
            raise ValueError("unknown MIDI target")
        self.armed_target = target

    def mapping_for(self, target):
        return next((mapping for mapping in self.mappings if mapping["target"] == target), None)

    def _reset_pickup(self, target):
        self._pickup.pop(target, None)
        self._pickup.pop((target, "last"), None)

    def remove_target(self, target):
        self.mappings = [mapping for mapping in self.mappings if mapping["target"] != target]
        self._reset_pickup(target)

    def conflicts(self):
        events = {}
        for mapping in self.mappings:
            key = (mapping["event_type"], mapping["number"], mapping["channel"])
            events.setdefault(key, []).append(mapping["target"])
        return {key: targets for key, targets in events.items() if len(targets) > 1}

    def resolve_conflicts(self, preferred_target):
        preferred = self.mapping_for(preferred_target)
        if preferred is None:
            return
        event = (preferred["event_type"], preferred["number"], preferred["channel"])
        self.mappings = [
            mapping for mapping in self.mappings
            if mapping["target"] == preferred_target
            or (mapping["event_type"], mapping["number"], mapping["channel"]) != event
        ]

    def cycle_mode(self, target):
        mapping = self.mapping_for(target)
        if mapping is None:
            return
        target_type = DESTINATION_BY_KEY[target][2]
        modes = ("absolute", "pickup") if target_type == "continuous" else ("toggle", "momentary")
        mapping["mode"] = modes[(modes.index(mapping["mode"]) + 1) % len(modes)]
        self._reset_pickup(target)

    def cycle_range(self, target):
        mapping = self.mapping_for(target)
        if mapping is None:
            return
        ranges = ((0.0, 1.0), (0.0, 0.5), (0.5, 1.0))
        current = (mapping["low"], mapping["high"])
        try:
            index = ranges.index(current)
        except ValueError:
            index = 0
        mapping["low"], mapping["high"] = ranges[(index + 1) % len(ranges)]
        self._reset_pickup(target)

    def toggle_invert(self, target):
        mapping = self.mapping_for(target)
        if mapping:
            mapping["invert"] = not mapping["invert"]
            self._reset_pickup(target)

    def _bind(self, event_type, number, channel):
        target = self.armed_target
        self.remove_target(target)
        target_type = DESTINATION_BY_KEY[target][2]
        self.mappings.append({
            "event_type": event_type, "number": int(number), "channel": int(channel),
            "target": target,
            "mode": "absolute" if target_type == "continuous" else "toggle",
            "low": 0.0, "high": 1.0, "invert": False,
        })
        self.armed_target = None

    def handle(self, event_type, number, value, channel, current):
        event_type = str(event_type)
        number, value, channel = int(number), int(value), int(channel)
        self.last_event = (event_type, number, value, channel)
        if self.armed_target is not None and (event_type == "cc" or value > 0):
            self._bind(event_type, number, channel)
            return []
        outputs = []
        for mapping in self.mappings:
            if mapping["event_type"] != event_type or mapping["number"] != number:
                continue
            if mapping["channel"] not in (0, channel):
                continue
            target = mapping["target"]
            destination = DESTINATION_BY_KEY[target]
            normalized = max(0.0, min(1.0, value / 127.0))
            if mapping["invert"]:
                normalized = 1.0 - normalized
            normalized = mapping["low"] + normalized * (mapping["high"] - mapping["low"])
            active = value >= 64 if event_type == "cc" else value > 0
            edge_key = (event_type, number, channel, target)
            previous_active = self._edge.get(edge_key, False)
            self._edge[edge_key] = active
            if destination[2] == "continuous":
                mapped = destination[3] + normalized * (destination[4] - destination[3])
                if mapping["mode"] == "pickup" and not self._pickup.get(target, False):
                    current_value = float(current.get(target, destination[3]))
                    span = max(1e-9, destination[4] - destination[3])
                    current_normalized = (current_value - destination[3]) / span
                    current_normalized = max(
                        mapping["low"], min(mapping["high"], current_normalized)
                    )
                    previous = self._pickup.get((target, "last"))
                    crossed = (previous is not None and
                               (previous - current_normalized) * (normalized - current_normalized) <= 0)
                    self._pickup[(target, "last")] = normalized
                    if abs(normalized - current_normalized) > 0.04 and not crossed:
                        continue
                    self._pickup[target] = True
                outputs.append(("set", target, mapped))
            elif destination[2] == "toggle":
                if mapping["mode"] == "momentary":
                    outputs.append(("set", target, 1.0 if active else 0.0))
                elif active and not previous_active:
                    outputs.append(("set", target, 0.0 if current.get(target, 0) >= 0.5 else 1.0))
            elif active and not previous_active:
                outputs.append((destination[2], target, 1.0))
        return outputs


class MidiMappingStore:
    VERSION = 1

    def __init__(self, path, global_path=None):
        self.path = pathlib.Path(path)
        self.global_path = pathlib.Path(global_path) if global_path else self.path.with_name("midi-mappings.global.json")

    @staticmethod
    def _read_payload(path):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None
        if not isinstance(payload, dict) or payload.get("version") != 1:
            return None
        if not isinstance(payload.get("mappings", []), list):
            return None
        return [mapping for mapping in (
            _normalize_mapping(item) for item in payload.get("mappings", [])
        ) if mapping]

    @classmethod
    def _read(cls, path):
        mappings = cls._read_payload(path)
        return mappings if mappings is not None else []

    def load(self, fallback=True):
        mappings = self._read_payload(self.path)
        if mappings is not None or not fallback:
            return mappings or []
        return self._read(self.global_path)

    def load_for_project(self, project_path):
        """Activate project mappings, or the global set if none was saved."""
        companion = pathlib.Path(project_path) / "companions" / "midi-mappings.json"
        mappings = self._read_payload(companion) if companion.is_file() else None
        if mappings is None:
            mappings = self._read(self.global_path)
        try:
            self._write(self.path, mappings)
        except OSError:
            pass
        return mappings

    def activate(self, mappings):
        """Materialize mappings at the live path consumed by project saves."""
        normalized = [mapping for mapping in (
            _normalize_mapping(item) for item in mappings
        ) if mapping]
        self._write(self.path, normalized)

    @staticmethod
    def _write(path, mappings):
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump({"version": 1, "mappings": mappings}, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def save(self, mappings, project_path=None):
        normalized = [mapping for mapping in (
            _normalize_mapping(item) for item in mappings
        ) if mapping]
        self._write(self.path, normalized)
        if project_path is None:
            self._write(self.global_path, normalized)
        else:
            self._write(pathlib.Path(project_path) / "companions" / "midi-mappings.json", normalized)
