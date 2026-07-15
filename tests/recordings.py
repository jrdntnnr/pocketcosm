#!/usr/bin/env python3
"""Validate recording-library metadata and safe file operations."""

import os
import pathlib
import tempfile
import time
import wave


ROOT = pathlib.Path(__file__).resolve().parent.parent


def write_wav(path, frames=4800, channels=2, width=3, rate=48000):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(b"\x00" * frames * channels * width)


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    from pocketcosm_recordings import RecordingError, RecordingLibrary

    with tempfile.TemporaryDirectory(prefix="pocketcosm-recordings-") as temp:
        directory = pathlib.Path(temp)
        older = directory / "older.wav"
        newer = directory / "newer.wav"
        write_wav(older, frames=4800)
        write_wav(newer, frames=9600)
        os.utime(older, (time.time() - 100, time.time() - 100))
        (directory / "broken.wav").write_bytes(b"not a wave")
        library = RecordingLibrary(directory)
        entries = library.list()
        if [entry["filename"] for entry in entries] != ["newer.wav", "older.wav"]:
            raise SystemExit("recording list was not newest-first or excluded corrupt WAV")
        if entries[0]["duration"] != 0.2 or entries[0]["bit_depth"] != 24:
            raise SystemExit("recording duration/format metadata is incorrect")
        if entries[0]["channels"] != 2 or entries[0]["sample_rate"] != 48000:
            raise SystemExit("recording channel/rate metadata is incorrect")

        renamed = library.rename(newer, "My Take")
        if renamed["filename"] != "My-Take.wav" or not renamed["path"].exists():
            raise SystemExit("recording rename failed")
        try:
            library.rename(renamed["path"], "older")
        except RecordingError:
            pass
        else:
            raise SystemExit("recording rename overwrote an existing file")
        try:
            library.metadata(directory.parent / "escape.wav")
        except RecordingError:
            pass
        else:
            raise SystemExit("recording path traversal was accepted")

        trashed = library.delete(renamed["path"])
        if renamed["path"].exists() or not trashed.exists() or trashed.parent.name != ".trash":
            raise SystemExit("recording delete did not move the file to trash")
        storage = library.storage()
        if storage["free"] <= 0 or storage["total"] < storage["used"]:
            raise SystemExit("recording storage information is invalid")

    print("Recording library metadata/file-operation test passed")


if __name__ == "__main__":
    main()
