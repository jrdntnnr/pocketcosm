"""Crash-safe, rate-limited session recovery for Pocketcosm."""

from __future__ import annotations

import hashlib
import json
import pathlib
import time

from pocketcosm_projects import _atomic_bytes, _atomic_copy, project_state
from pocketcosm_effects import normalize_effect_document


RECOVERY_VERSION = 1


def _document(payload):
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "version": RECOVERY_VERSION,
        "checksum": hashlib.sha256(canonical).hexdigest(),
        "payload": payload,
    }


def _decode(data):
    try:
        document = json.loads(data)
        payload = document["payload"]
        checksum = document["checksum"]
    except (ValueError, TypeError, KeyError):
        return None
    if document.get("version") != RECOVERY_VERSION or not isinstance(payload, dict):
        return None
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if hashlib.sha256(canonical).hexdigest() != checksum:
        return None
    if payload.get("version") != RECOVERY_VERSION:
        return None
    controls = project_state(payload.get("controls", {}))
    motion = payload.get("motion", {})
    if not isinstance(motion, dict):
        return None
    effects = normalize_effect_document(payload.get("effects"))
    payload = dict(payload, controls=controls, motion=motion, effects=effects)
    return payload


class RecoveryJournal:
    """Two-generation checksummed journal with atomic file replacement."""

    def __init__(self, root):
        self.root = pathlib.Path(root)
        self.current = self.root / "autosave.json"
        self.previous = self.root / "autosave.previous.json"
        self.audio_dir = self.root / "audio"
        self.previous_audio_dir = self.root / "audio.previous"
        self.root.mkdir(parents=True, exist_ok=True)
        self.audio_dir.mkdir(exist_ok=True)
        self.previous_audio_dir.mkdir(exist_ok=True)

    def _read(self, path):
        try:
            return _decode(path.read_text(encoding="utf-8"))
        except OSError:
            return None

    def load(self):
        return self._read(self.current) or self._read(self.previous)

    def unclean_session(self):
        payload = self.load()
        return payload if payload is not None and not payload.get("clean", False) else None

    def checkpoint(self, controls, motion, project_id=None, *, effects=None,
                   clean=False, now=None):
        old = self._read(self.current)
        sequence = int(old.get("sequence", 0)) + 1 if old else 1
        payload = {
            "version": RECOVERY_VERSION,
            "sequence": sequence,
            "saved_at": float(time.time() if now is None else now),
            "clean": bool(clean),
            "project_id": str(project_id) if project_id else None,
            "controls": project_state(controls),
            "motion": motion if isinstance(motion, dict) else {},
            "effects": normalize_effect_document(effects),
            "audio": {"layer_a": "audio/layer-a.wav", "layer_b": "audio/layer-b.wav"},
        }
        encoded = (json.dumps(_document(payload), indent=2, sort_keys=True) + "\n").encode("utf-8")
        if old is not None:
            _atomic_bytes(self.previous, self.current.read_bytes())
        _atomic_bytes(self.current, encoded)
        return payload

    @staticmethod
    def _valid_wave(path):
        try:
            with path.open("rb") as handle:
                header = handle.read(12)
            size = path.stat().st_size
        except OSError:
            return False
        return size > 44 and header[:4] == b"RIFF" and header[8:12] == b"WAVE"

    def prepare_audio_checkpoint(self):
        """Retain valid current WAVs before Pd begins an in-place rewrite."""
        for filename in ("layer-a.wav", "layer-b.wav"):
            source = self.audio_dir / filename
            if self._valid_wave(source):
                _atomic_copy(source, self.previous_audio_dir / filename)

    def recover_audio(self, layer):
        """Select current audio or atomically restore its previous good generation."""
        filename = "layer-a.wav" if layer == "a" else "layer-b.wav"
        current = self.audio_dir / filename
        if self._valid_wave(current):
            return True
        previous = self.previous_audio_dir / filename
        if self._valid_wave(previous):
            _atomic_copy(previous, current)
            return True
        return False

    def audio_available(self, layer):
        return self.recover_audio(layer)


class AutosaveScheduler:
    """Bound journal/audio I/O while preserving quick post-record checkpoints."""

    def __init__(self, control_interval=5.0, idle_delay=1.0, audio_interval=20.0):
        self.control_interval = float(control_interval)
        self.idle_delay = float(idle_delay)
        self.audio_interval = float(audio_interval)
        self.dirty_since = None
        self.audio_dirty = False
        self.audio_urgent = False
        self.last_control_save = float("-inf")
        self.last_audio_save = float("-inf")

    def mark_dirty(self, now):
        if self.dirty_since is None:
            self.dirty_since = float(now)

    def mark_audio_dirty(self, now, urgent=False):
        self.mark_dirty(now)
        self.audio_dirty = True
        self.audio_urgent = self.audio_urgent or bool(urgent)

    def control_due(self, now):
        now = float(now)
        return (self.dirty_since is not None
                and now - self.dirty_since >= self.idle_delay
                and now - self.last_control_save >= self.control_interval)

    def audio_due(self, now):
        now = float(now)
        minimum = 2.0 if self.audio_urgent else self.audio_interval
        return self.audio_dirty and now - self.last_audio_save >= minimum

    def controls_saved(self, now):
        self.last_control_save = float(now)
        self.dirty_since = None

    def audio_saved(self, now):
        self.last_audio_save = float(now)
        self.audio_dirty = False
        self.audio_urgent = False
