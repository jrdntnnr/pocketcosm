#!/usr/bin/env python3
"""Verify that every canonical effect exposes a truthful, distinct editor."""

from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_effect_editors", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def main():
    ui = load_ui()
    from pocketcosm_ui_shell import (
        advanced_sound_group_controls, validate_touch_geometry,
    )

    identities = {
        (bank, effect)
        for bank, effects in enumerate(ui.BANK_EFFECTS)
        for effect in range(len(effects))
    }
    if set(ui.EDIT_SLIDERS_BY_EFFECT) != identities:
        raise AssertionError("not every canonical effect has an explicit editor")

    label_signatures = set()
    for identity in sorted(identities):
        specs = ui.edit_sliders_for_effect(identity)
        if not 6 <= len(specs) <= 20:
            raise AssertionError(f"{identity} editor has an implausible control count")
        keys = [spec[0] for spec in specs]
        labels = tuple(spec[1] for spec in specs)
        if len(keys) != len(set(keys)):
            raise AssertionError(f"{identity} repeats a parameter: {keys}")
        if not set(keys).issubset(ui.DEFAULTS):
            raise AssertionError(f"{identity} exposes an unpersisted parameter")
        if labels in label_signatures:
            raise AssertionError(f"{identity} reuses another effect's generic editor")
        label_signatures.add(labels)
        for key, label, low, high, _color, _unit, curve in specs:
            if not label or low >= high or curve not in ("lin", "log"):
                raise AssertionError(f"invalid {identity} editor spec for {key}")
        grouped = []
        for group in ui.ADVANCED_GROUPS:
            page = ui.edit_sliders_for_group(identity, group)
            grouped.extend(page)
            if len(page) > 4:
                raise AssertionError(f"{identity} {group} page is too dense")
            if page:
                failures = validate_touch_geometry(
                    advanced_sound_group_controls(
                        len(page), group_count=len(ui.ADVANCED_GROUPS)
                    )
                )
                if failures:
                    raise AssertionError(
                        f"{identity} {group} editor geometry failed: {failures}"
                    )
        if {spec[0] for spec in grouped} != set(keys):
            raise AssertionError(f"{identity} grouped editor lost a control")

    semantic = {"ambient_time", "ambient_evolution", "ambient_regenerate"}
    for effect in range(3):
        if not semantic.issubset({spec[0] for spec in ui.EDIT_SLIDERS_BY_EFFECT[(1, effect)]}):
            raise AssertionError(f"ambient hero {effect} lacks semantic controls")

    expected_identity_labels = {
        (0, 0): "MEMORY / FRAGMENT", (0, 1): "STEP LENGTH", (0, 2): "WINDOW",
        (1, 0): "BLOOM SPACE", (1, 1): "CYCLE DEPTH", (1, 2): "FIELD SIZE",
        (2, 0): "BLOCK SIZE", (2, 1): "STUTTER SIZE", (2, 2): "ROOT PITCH",
        (3, 0): "EVENT RATE", (3, 1): "WARP RATE",
    }
    for identity, required in expected_identity_labels.items():
        labels = {spec[1] for spec in ui.EDIT_SLIDERS_BY_EFFECT[identity]}
        if required not in labels:
            raise AssertionError(f"{identity} editor lost its defining control: {required}")

    if ui.variation_role((1, 0)) != "BEHAVIOR" or ui.variation_role((0, 0)) != "BEHAVIOR":
        raise AssertionError("active Ambient Core topology is still presented as a macro")
    if ui.variation_role((2, 2)) != "BEHAVIOR":
        raise AssertionError("ARP's real pitch-path behaviors were downgraded to macros")

    source = (ROOT / "pocketcosm-ui.py").read_text(encoding="utf-8")
    if source.count("self.advanced_sound_specs()") < 2:
        raise AssertionError("drawing and hit testing do not share the effect editor specs")
    print("Effect-specific editor mapping test passed")


if __name__ == "__main__":
    main()
