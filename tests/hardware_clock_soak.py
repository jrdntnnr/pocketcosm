#!/usr/bin/env python3
"""Validate the long hardware clock-soak contract and probe analysis."""

import pathlib
import struct
import sys
import tempfile
import wave

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.recording_probes import validate_probe_directory


wrapper = (ROOT / "tests/hardware-clock-soak.sh").read_text(encoding="utf-8")
session = (ROOT / "tests/ambient-hardware-session.sh").read_text(encoding="utf-8")
probes = (ROOT / "tests/hardware-recording-probes.sh").read_text(encoding="utf-8")

for token in ("duration\" -lt 3600", "POCKETCOSM_HARDWARE_RECORD_PROBES=1",
              "ambient-hardware-session.sh"):
    if token not in wrapper:
        raise SystemExit(f"clock-soak wrapper lacks {token}")
for token in ("probe_pid", "probe_status", "asound-streams-final.txt",
              "recording_probes.py", "failed-recording-probes"):
    if token not in session:
        raise SystemExit(f"hardware session does not preserve {token}")
for token in ("output_record_start", "output_record_stop",
              "names=(start middle end)", "filename=\"probe-", "manifest.tsv"):
    if token not in probes:
        raise SystemExit(f"recording probe runner lacks {token}")

with tempfile.TemporaryDirectory(prefix="pocketcosm-probes-") as temporary:
    root = pathlib.Path(temporary)
    rate = 44100
    seconds = 5.0
    rows = ["probe\toffset_s\twall_start_ns\twall_end_ns\tfile"]
    for index, name in enumerate(("start", "middle", "end")):
        filename = f"probe-{name}.wav"
        with wave.open(str(root / filename), "wb") as stream:
            stream.setnchannels(2)
            stream.setsampwidth(3)
            stream.setframerate(rate)
            frame = struct.pack("<i", 0)[:3] * 2
            stream.writeframes(frame * round(rate * seconds))
        start_ns = 1_000_000_000 * (index + 1)
        end_ns = start_ns + round(seconds * 1_000_000_000)
        rows.append(f"{name}\t{30 + index * 100}\t{start_ns}\t{end_ns}\t{filename}")
    (root / "manifest.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    report = validate_probe_directory(root, rate)
    if report["probe_count"] != 3 or report["maximum_absolute_error_seconds"] != 0:
        raise SystemExit("valid clock-soak probes produced the wrong report")
    (root / "probe-end.wav").unlink()
    try:
        validate_probe_directory(root, rate)
    except (OSError, ValueError, wave.Error):
        pass
    else:
        raise SystemExit("missing clock-soak probe was accepted")

print("Hardware clock-drift soak contract test passed")
