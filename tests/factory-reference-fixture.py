#!/usr/bin/env python3
"""Validate source-specific factory-reference rendering infrastructure."""

import pathlib
import subprocess
import tempfile
import wave

import numpy as np


ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = ("infinite-glass", "dark-cathedral", "tape-nebula", "slow-constellation")


with tempfile.TemporaryDirectory(prefix="pocketcosm-reference-") as directory:
    subprocess.run(
        ["python3", str(ROOT / "tests/reference_sources.py"), directory],
        check=True, capture_output=True, text=True,
    )
    audio = {}
    for name in NAMES:
        path = pathlib.Path(directory) / f"{name}.wav"
        with wave.open(str(path), "rb") as wav:
            if wav.getparams()[:3] != (2, 2, 48000):
                raise SystemExit(f"{name} source is not 16-bit 48 kHz stereo")
            values = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        if not len(values) or np.max(np.abs(values.astype(np.int32))) < 2000:
            raise SystemExit(f"{name} source is effectively silent")
        audio[name] = values
    if any(np.array_equal(audio[left], audio[right]) for index, left in enumerate(NAMES)
           for right in NAMES[index + 1:]):
        raise SystemExit("factory reference sources are not independently constructed")

patch = (ROOT / "tests/render-factory-reference.pd").read_text(encoding="utf-8")
for token in ("r pc-test-reference", "s pc-factory-recall", "r pc-test-source",
              "readsf~ 2", "throw~ pc-layers-pre-l", "throw~ pc-layers-pre-r"):
    if token not in patch:
        raise SystemExit(f"factory render fixture lacks {token}")
if "tests/pt-test-chord" in patch:
    raise SystemExit("factory render fixture still substitutes the generic chord")

path_patch = (ROOT / "tests/render-factory-reference-path.pd").read_text(encoding="utf-8")
for token in ("r~ pc-layers-pre-l", "r~ pc-dry-l", "r~ pc-ambient-final-l",
              "r~ pc-out-l", "writesf~ 8"):
    if token not in path_patch:
        raise SystemExit(f"factory path fixture lacks {token}")

print("Source-specific factory reference fixture test passed")
