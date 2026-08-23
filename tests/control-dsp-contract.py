#!/usr/bin/env python3
"""Reject effect-editor controls that do not reach active production DSP."""

from __future__ import annotations

import importlib.util
import pathlib
import re
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EFFECT_SCHEMAS, pd_receiver_name  # noqa: E402
from pocketcosm_legacy import LEGACY_SOUNDS, legacy_schema  # noqa: E402
from pocketcosm_midi import DESTINATION_BY_KEY  # noqa: E402
from pocketcosm_motion import PARAM_SPECS  # noqa: E402


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_control_contract", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def production_graph():
    """Return every Pd abstraction reachable from the top-level patch."""
    files = {path.stem: path for path in ROOT.glob("*.pd")}
    reached = set()
    pending = [files["pocketcosm"]]
    while pending:
        path = pending.pop()
        if path.name in reached:
            continue
        reached.add(path.name)
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("#X obj "):
                continue
            for token in line.rstrip(";").split()[4:]:
                child = files.get(token)
                if child is not None and child.name not in reached:
                    pending.append(child)
    return reached


def has_direct_receive(text, bridge_key):
    receiver = pd_receiver_name(bridge_key)
    if f"r {receiver};" in text or f"receive {receiver};" in text:
        return True
    match = re.fullmatch(r"pattern_tap_[1-4]_(level|pan)", bridge_key)
    if match:
        return f"r pc-pattern-tap-\\$1-{match.group(1)};" in text
    return False


def bridge_has_route(bridge, key):
    return any(
        re.search(rf"(?:^|\s){re.escape(key)}(?:\s|;|$)", line)
        for line in bridge.splitlines()
        if " route " in line
    )


def main():
    ui = load_ui()
    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    reachable = production_graph()

    for identity, parameters in EFFECT_SCHEMAS.items():
        editor = {spec[0]: spec for spec in ui.EDIT_SLIDERS_BY_EFFECT[identity]}
        expected = {parameter.bridge_key for parameter in parameters}
        if set(editor) != expected:
            raise SystemExit(f"{identity} editor/schema contract differs")
        for parameter in parameters:
            key = parameter.bridge_key
            spec = editor[key]
            if spec[1:4] != (parameter.label, parameter.low, parameter.high):
                raise SystemExit(f"{parameter.key} UI metadata differs from schema")
            if key not in ui.DEFAULTS or key not in ui.PARAM_KEYS:
                raise SystemExit(f"{parameter.key} is displayed but not session-persistent")
            if parameter.modulation_safe and key not in PARAM_SPECS:
                raise SystemExit(f"{parameter.key} has no bounded Motion domain")
            if parameter.key not in DESTINATION_BY_KEY:
                raise SystemExit(f"{parameter.key} has no MIDI destination")
            if not bridge_has_route(bridge, key):
                raise SystemExit(f"{parameter.key} is absent from the UI bridge route")
            receiver = pd_receiver_name(key)
            if f"s {receiver};" not in bridge:
                raise SystemExit(f"{parameter.key} is not sent to {receiver}")
            for filename in parameter.receivers:
                if filename not in reachable:
                    raise SystemExit(
                        f"{parameter.key} declares unreachable DSP consumer {filename}"
                    )
                text = (ROOT / filename).read_text(encoding="utf-8")
                if not has_direct_receive(text, key):
                    raise SystemExit(
                        f"{parameter.key} declares {filename}, which does not receive {receiver}"
                    )

    # Retained legacy editors use the same bridge.  Require each displayed
    # control to have at least one direct consumer in the reachable DSP graph.
    production_text = {
        name: (ROOT / name).read_text(encoding="utf-8") for name in reachable
    }
    for sound in LEGACY_SOUNDS:
        editor_keys = {
            spec[0]
            for group in ui.ADVANCED_GROUPS
            for spec in ui.legacy_sliders_for_group(sound, group)
        }
        expected = {parameter.bridge_key for parameter in legacy_schema(sound)}
        if editor_keys != expected:
            raise SystemExit(f"{sound.label} legacy editor/schema contract differs")
        for key in expected:
            if not bridge_has_route(bridge, key):
                raise SystemExit(f"{sound.label} {key} is absent from the UI bridge")
            receiver = pd_receiver_name(key)
            if f"s {receiver};" not in bridge:
                raise SystemExit(f"{sound.label} {key} is not sent to {receiver}")
            if not any(has_direct_receive(text, key) for text in production_text.values()):
                raise SystemExit(f"{sound.label} {key} has no active production consumer")

    print("Visible effect control-to-DSP contract test passed")


if __name__ == "__main__":
    main()
