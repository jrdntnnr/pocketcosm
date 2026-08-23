#!/usr/bin/env python3
"""Validate deterministic, non-destructive migration of every 30-value slot."""

from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import sys
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "factory-presets.txt"
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import (  # noqa: E402
    EffectParameterState,
    default_bridge_values,
    migrate_legacy_bridge_values,
    storage_schema_for,
)
from pocketcosm_legacy import legacy_sound_for_engine, migrate_legacy_preset  # noqa: E402
from pocketcosm_motion import MotionPresetStore  # noqa: E402


COLUMNS = (
    "mode", "variant", "clouds_mode", "grain", "delay", "bpm", "pitch",
    "pitchmix", "texture", "density", "onset", "tone", "feedback", "space",
    "mix", "subdivision", "reverb_style", "mod_depth", "mod_rate",
    "loop_valid", "loop_ms", "loop_route", "loop_play", "loop_reverse",
    "loop_halfspeed", "loop_quantize", "loop_bars", "source_monitor",
    "loop_monitor", "output_gain",
)
LEGACY_EFFECT_FIELDS = frozenset(COLUMNS[3:15])


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_preset_migration", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def read_rows():
    rows = []
    for line in REFERENCE.read_text(encoding="utf-8").splitlines():
        values = [float(token.rstrip(";")) for token in line.split()]
        if len(values) != len(COLUMNS):
            raise SystemExit("immutable reference bank is not 30 values wide")
        rows.append(dict(zip(COLUMNS, values)))
    if len(rows) != 16:
        raise SystemExit("immutable reference bank does not contain 16 slots")
    return rows


def main():
    ui = load_ui()
    before = hashlib.sha256(REFERENCE.read_bytes()).hexdigest()

    for slot, legacy_row in enumerate(read_rows()):
        controls = dict(ui.DEFAULTS)
        controls.update(legacy_row)
        original = dict(controls)
        identity = ui.bank_effect_for_engine(
            legacy_row["mode"], legacy_row["variant"]
        )
        if identity is not None:
            stale_controls = dict(controls)
            for parameter in storage_schema_for(identity):
                if parameter.bridge_key not in LEGACY_EFFECT_FIELDS:
                    stale_controls[parameter.bridge_key] = (
                        parameter.high
                        if parameter.default != parameter.high else parameter.low
                    )
            first = EffectParameterState()
            second = EffectParameterState()
            first.capture(
                identity, 0, migrate_legacy_bridge_values(identity, stale_controls)
            )
            second.capture(
                identity, 0, migrate_legacy_bridge_values(identity, dict(stale_controls))
            )
            restored = {
                **default_bridge_values(identity), **first.bridge_values(identity, 0)
            }
            repeated = {
                **default_bridge_values(identity), **second.bridge_values(identity, 0)
            }
            if restored != repeated:
                raise SystemExit(f"slot {slot + 1} migration is nondeterministic")
            for parameter in storage_schema_for(identity):
                key = parameter.bridge_key
                expected = (
                    legacy_row[key]
                    if key in LEGACY_EFFECT_FIELDS else parameter.default
                )
                if abs(restored[key] - expected) > 1e-9:
                    raise SystemExit(
                        f"slot {slot + 1} changed {key}: {expected} -> {restored[key]}"
                    )
        else:
            sound = legacy_sound_for_engine(
                legacy_row["mode"], legacy_row["variant"]
            )
            if sound is None:
                raise SystemExit(f"slot {slot + 1} has no canonical or retained engine")
            first = migrate_legacy_preset(sound, controls)
            second = migrate_legacy_preset(sound, dict(controls))
            if first != second:
                raise SystemExit(f"slot {slot + 1} legacy migration is nondeterministic")
            if sound.family == "reverse":
                if first["reverse_window"] != legacy_row["grain"]:
                    raise SystemExit(f"slot {slot + 1} lost reverse window compatibility")
                if first["reverse_read_offset"] != legacy_row["delay"]:
                    raise SystemExit(f"slot {slot + 1} lost reverse offset compatibility")
        if controls != original:
            raise SystemExit(f"slot {slot + 1} migration mutated recalled controls")

    # A missing or corrupt companion must fall back to defaults without being
    # rewritten during recall.  This is the crash/power-loss path.
    with tempfile.TemporaryDirectory(prefix="pocketcosm-migration-") as temp:
        path = pathlib.Path(temp) / "motion-presets.json"
        path.write_text("{interrupted", encoding="utf-8")
        corrupt = path.read_bytes()
        store = MotionPresetStore(path)
        if store.load_effect_slot(0).get("effects") or store.load_legacy_slot(0):
            raise SystemExit("corrupt companion did not fall back to empty defaults")
        if path.read_bytes() != corrupt:
            raise SystemExit("corrupt companion was modified during safe recall")

    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest() != before:
        raise SystemExit("30-value reference bank changed during migration")

    # Keep the production Pd text store at exactly the legacy width.  Deep
    # fields belong only in atomic companions.
    presets_patch = (ROOT / "pt-presets.pd").read_text(encoding="utf-8")
    thirty = " ".join(["f"] * 30)
    if f"pack {thirty};" not in presets_patch or f"unpack {thirty};" not in presets_patch:
        raise SystemExit("production preset patch no longer preserves the 30-value ABI")

    print("All 16 crash-safe 30-value preset migrations passed")


if __name__ == "__main__":
    main()
