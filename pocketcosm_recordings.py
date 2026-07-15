"""Safe recording-library metadata and file operations."""

from __future__ import annotations

import datetime
import os
import pathlib
import re
import shutil
import uuid
import wave


class RecordingError(RuntimeError):
    pass


def _safe_name(name):
    name = "-".join(str(name).strip().split())
    if name.lower().endswith(".wav"):
        name = name[:-4].rstrip()
    name = re.sub(r"[\\/:*?\"<>|;]", "-", name).strip(" .-")
    if not name:
        raise RecordingError("recording name is empty")
    return name[:64] + ".wav"


class RecordingLibrary:
    def __init__(self, directory):
        self.directory = pathlib.Path(directory)
        self.trash = self.directory / ".trash"

    def _inside(self, path):
        path = pathlib.Path(path).resolve()
        try:
            path.relative_to(self.directory.resolve())
        except ValueError as exc:
            raise RecordingError("recording escaped library") from exc
        if path.parent != self.directory.resolve() or path.suffix.lower() != ".wav":
            raise RecordingError("invalid recording path")
        return path

    def metadata(self, path):
        path = self._inside(path)
        try:
            stat = path.stat()
            with wave.open(str(path), "rb") as wav:
                channels = wav.getnchannels()
                rate = wav.getframerate()
                width = wav.getsampwidth()
                frames = wav.getnframes()
        except (OSError, wave.Error, EOFError) as exc:
            raise RecordingError(f"invalid WAV: {path.name}") from exc
        return {
            "path": path,
            "name": path.stem,
            "filename": path.name,
            "duration": frames / rate if rate else 0.0,
            "channels": channels,
            "sample_rate": rate,
            "bit_depth": width * 8,
            "bytes": stat.st_size,
            "modified": stat.st_mtime,
            "date": datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
        }

    def list(self):
        if not self.directory.is_dir():
            return []
        recordings = []
        for path in self.directory.glob("*.wav"):
            try:
                recordings.append(self.metadata(path))
            except RecordingError:
                continue
        return sorted(recordings, key=lambda item: item["modified"], reverse=True)

    def rename(self, path, name):
        source = self._inside(path)
        destination = self.directory / _safe_name(name)
        destination = self._inside(destination)
        if destination.exists() and destination != source:
            raise RecordingError("a recording already has that name")
        if destination != source:
            os.replace(source, destination)
        return self.metadata(destination)

    def delete(self, path):
        source = self._inside(path)
        self.trash.mkdir(parents=True, exist_ok=True)
        destination = self.trash / f"{source.stem}-{uuid.uuid4().hex[:8]}.wav"
        os.replace(source, destination)
        return destination

    def storage(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(self.directory)
        return {"total": usage.total, "used": usage.used, "free": usage.free}
