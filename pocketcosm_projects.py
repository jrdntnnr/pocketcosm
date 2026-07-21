"""Portable, atomic project/session storage for Pocketcosm."""

from __future__ import annotations

import datetime as _datetime
import json
import os
import pathlib
import re
import shutil
import tempfile
import uuid
import zipfile

from pocketcosm_effects import normalize_effect_document


PROJECT_VERSION = 1
PROJECT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
PROJECT_STATE_KEYS = (
    "demo", "freeze", "bypass", "mode", "variant", "effect_variation",
    "event_direction", "clouds_mode", "subdivision", "reverb_style",
    "midiclock", "input_gain", "output_gain", "master_volume",
    "source_monitor", "loop_monitor", "mod_depth", "mod_rate", "grain",
    "delay", "bpm", "pitch", "pitchmix", "texture", "density", "onset",
    "tone", "feedback", "space", "mix", "preset_slot", "loop_play",
    "reverse_window", "reverse_read_offset", "reverse_speed_ratio",
    "reverse_direction", "reverse_crossfade", "reverse_envelope",
    "reverse_stereo_offset", "reverse_feedback_send",
    "ambient_capture", "ambient_time", "ambient_evolution",
    "ambient_regenerate", "ambient_seed",
    "loop_reverse", "loop_route", "loop_halfspeed", "loop_quantize",
    "loop_bars", "loop_valid", "loop_gain", "loop_pan", "loop_mute",
    "layer2_play", "layer2_reverse", "layer2_route", "layer2_halfspeed",
    "layer2_quantize", "layer2_bars", "layer2_source", "layer2_valid",
    "layer2_gain", "layer2_pan", "layer2_mute", "layer_crossfade",
)


class ProjectError(RuntimeError):
    pass


def _now():
    return _datetime.datetime.now(_datetime.timezone.utc).isoformat(timespec="seconds")


def _name(value):
    cleaned = " ".join(str(value).strip().split())
    if not cleaned:
        raise ProjectError("project name is empty")
    return cleaned[:48]


def _slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:48]
    return slug or "project"


def project_state(values):
    result = {}
    if not isinstance(values, dict):
        return result
    for key in PROJECT_STATE_KEYS:
        try:
            result[key] = float(values[key])
        except (KeyError, TypeError, ValueError):
            pass
    return result


def _atomic_bytes(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _atomic_json(path, payload):
    _atomic_bytes(path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def _atomic_copy(source, destination):
    source = pathlib.Path(source)
    destination = pathlib.Path(destination)
    if not source.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    try:
        with source.open("rb") as reader, os.fdopen(fd, "wb") as writer:
            shutil.copyfileobj(reader, writer, length=1024 * 1024)
            writer.flush()
            os.fsync(writer.fileno())
        os.replace(temporary, destination)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


class ProjectManager:
    """Manage named projects without modifying the legacy presets.txt file."""

    def __init__(self, root, *, motion_path=None, layer_path=None,
                 midi_path=None, live_loops=None):
        self.root = pathlib.Path(root)
        self.motion_path = pathlib.Path(motion_path) if motion_path else None
        self.layer_path = pathlib.Path(layer_path) if layer_path else None
        self.midi_path = pathlib.Path(midi_path) if midi_path else None
        self.live_loops = pathlib.Path(live_loops) if live_loops else None
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / ".trash").mkdir(exist_ok=True)

    def _path(self, project_id):
        project_id = str(project_id)
        if not PROJECT_ID.fullmatch(project_id):
            raise ProjectError("invalid project identifier")
        path = self.root / project_id
        if path.parent != self.root:
            raise ProjectError("project escaped storage root")
        return path

    def _manifest(self, project_id):
        path = self._path(project_id) / "project.json"
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as exc:
            raise ProjectError(f"project manifest is unavailable: {project_id}") from exc
        if (not isinstance(payload, dict) or payload.get("id") != project_id
                or payload.get("version") != PROJECT_VERSION):
            raise ProjectError(f"project manifest is invalid: {project_id}")
        payload["name"] = _name(payload.get("name", ""))
        return payload

    def list_projects(self):
        projects = []
        for path in self.root.iterdir():
            if not path.is_dir() or path.name.startswith("."):
                continue
            try:
                projects.append(self._manifest(path.name))
            except ProjectError:
                continue
        return sorted(projects, key=lambda item: item.get("updated", ""), reverse=True)

    def create(self, name, state=None, motion=None, effects=None):
        name = _name(name)
        project_id = f"{_slug(name)}-{uuid.uuid4().hex[:8]}"
        path = self._path(project_id)
        path.mkdir(parents=False)
        (path / "audio").mkdir()
        now = _now()
        _atomic_json(path / "project.json", {
            "version": PROJECT_VERSION, "id": project_id, "name": name,
            "created": now, "updated": now,
            "assets": {"layer_a": "audio/layer-a.wav", "layer_b": "audio/layer-b.wav"},
        })
        self.save(project_id, state or {}, motion=motion, effects=effects)
        return self._manifest(project_id)

    def save(self, project_id, state, *, motion=None, effects=None):
        path = self._path(project_id)
        manifest = self._manifest(project_id)
        _atomic_json(path / "state.json", {
            "version": PROJECT_VERSION,
            "controls": project_state(state),
            "motion": motion if isinstance(motion, dict) else {},
            "effects": normalize_effect_document(effects),
        })
        companions = path / "companions"
        if self.motion_path:
            _atomic_copy(self.motion_path, companions / "motion-presets.json")
        if self.layer_path:
            _atomic_copy(self.layer_path, companions / "layer-presets.json")
        if self.midi_path:
            _atomic_copy(self.midi_path, companions / "midi-mappings.json")
        if self.live_loops and self.live_loops.is_dir():
            destination = path / "preset-loops"
            destination.mkdir(parents=True, exist_ok=True)
            for old in destination.glob("slot-*.wav"):
                old.unlink()
            for source in self.live_loops.glob("slot-*.wav"):
                _atomic_copy(source, destination / source.name)
        manifest["updated"] = _now()
        _atomic_json(path / "project.json", manifest)
        return manifest

    def load(self, project_id, *, restore_companions=True):
        path = self._path(project_id)
        manifest = self._manifest(project_id)
        try:
            payload = json.loads((path / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as exc:
            raise ProjectError("project state is unavailable") from exc
        if not isinstance(payload, dict) or payload.get("version") != PROJECT_VERSION:
            raise ProjectError("project state is invalid")
        controls = project_state(payload.get("controls", {}))
        for key, relative in (("loop_valid", "audio/layer-a.wav"),
                              ("layer2_valid", "audio/layer-b.wav")):
            audio = path / relative
            if controls.get(key, 0.0) >= 0.5 and (
                    not audio.is_file() or audio.stat().st_size <= 44):
                controls[key] = 0.0
        motion = payload.get("motion", {})
        if not isinstance(motion, dict):
            motion = {}
        effects = normalize_effect_document(payload.get("effects"))
        if restore_companions:
            companions = path / "companions"
            if self.motion_path:
                _atomic_copy(companions / "motion-presets.json", self.motion_path)
            if self.layer_path:
                _atomic_copy(companions / "layer-presets.json", self.layer_path)
            if self.midi_path:
                _atomic_copy(companions / "midi-mappings.json", self.midi_path)
            if self.live_loops:
                self.live_loops.mkdir(parents=True, exist_ok=True)
                for old in self.live_loops.glob("slot-*.wav"):
                    old.unlink()
                for source in (path / "preset-loops").glob("slot-*.wav"):
                    _atomic_copy(source, self.live_loops / source.name)
        return {"manifest": manifest, "controls": controls, "motion": motion,
                "effects": effects, "path": path}

    def rename(self, project_id, name):
        path = self._path(project_id)
        manifest = self._manifest(project_id)
        manifest["name"] = _name(name)
        manifest["updated"] = _now()
        _atomic_json(path / "project.json", manifest)
        return manifest

    def duplicate(self, project_id, name=None):
        source = self._path(project_id)
        original = self._manifest(project_id)
        duplicate_name = _name(name or f"{original['name']} Copy")
        duplicate_id = f"{_slug(duplicate_name)}-{uuid.uuid4().hex[:8]}"
        destination = self._path(duplicate_id)
        shutil.copytree(source, destination)
        now = _now()
        manifest = dict(original, id=duplicate_id, name=duplicate_name,
                        created=now, updated=now)
        _atomic_json(destination / "project.json", manifest)
        return manifest

    def delete(self, project_id):
        source = self._path(project_id)
        manifest = self._manifest(project_id)
        destination = self.root / ".trash" / f"{project_id}-{uuid.uuid4().hex[:8]}"
        os.replace(source, destination)
        return manifest

    def export_project(self, project_id, destination):
        source = self._path(project_id)
        self._manifest(project_id)
        destination = pathlib.Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp",
                                         dir=destination.parent)
        os.close(fd)
        try:
            with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in sorted(source.rglob("*")):
                    if path.is_file():
                        archive.write(path, pathlib.PurePosixPath("project", path.relative_to(source)))
            os.replace(temporary, destination)
        except BaseException:
            pathlib.Path(temporary).unlink(missing_ok=True)
            raise
        return destination

    def import_project(self, archive_path):
        archive_path = pathlib.Path(archive_path)
        temporary = pathlib.Path(tempfile.mkdtemp(prefix=".import-", dir=self.root))
        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                members = archive.infolist()
                if not members:
                    raise ProjectError("project archive is empty")
                for member in members:
                    parts = pathlib.PurePosixPath(member.filename).parts
                    if (not parts or parts[0] != "project" or ".." in parts
                            or pathlib.PurePosixPath(member.filename).is_absolute()):
                        raise ProjectError("project archive contains an unsafe path")
                archive.extractall(temporary)
            source = temporary / "project"
            payload = json.loads((source / "project.json").read_text(encoding="utf-8"))
            name = _name(payload.get("name", "Imported Project"))
            project_id = f"{_slug(name)}-{uuid.uuid4().hex[:8]}"
            destination = self._path(project_id)
            os.replace(source, destination)
            now = _now()
            payload.update(version=PROJECT_VERSION, id=project_id, created=now, updated=now)
            _atomic_json(destination / "project.json", payload)
            self._manifest(project_id)
            self.load(project_id, restore_companions=False)
            return payload
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            raise ProjectError("project archive is invalid") from exc
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
