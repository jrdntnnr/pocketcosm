#!/usr/bin/env python3
"""Validate authored INTERRUPT triggering, burst, gate, and bridge topology."""

from __future__ import annotations

import importlib.util
import pathlib
import re
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import EffectParameterState, schema_for  # noqa: E402
from pocketcosm_midi import midi_destinations_for_effect  # noqa: E402
from pocketcosm_motion import PARAM_KEYS, PARAM_SPECS  # noqa: E402
from pocketcosm_steps import MaskPatternState  # noqa: E402


def load_ui():
    spec = importlib.util.spec_from_file_location(
        "pocketcosm_ui", ROOT / "pocketcosm-ui.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bridge_objects(document):
    objects = []
    for line in document.splitlines():
        if re.match(r"#X (?:obj|msg|floatatom|symbolatom|listbox) ", line):
            objects.append(line)
    return objects


def main():
    required = {
        "interrupt_gate_depth", "interrupt_gate_length",
        "interrupt_burst_count", "interrupt_burst_rate",
        "interrupt_probability", "interrupt_retrigger_policy",
        "interrupt_stereo_alternation", "interrupt_attack",
        "interrupt_release", "interrupt_swing",
    }
    parameters = schema_for((2, 1))
    bridges = {parameter.bridge_key for parameter in parameters}
    if not required.issubset(bridges):
        raise SystemExit(f"INTERRUPT schema is incomplete: {sorted(required - bridges)}")
    if {"density", "feedback"} & bridges:
        raise SystemExit("INTERRUPT still aliases probability or burst length to legacy macros")
    for group in {parameter.group for parameter in parameters}:
        if len([parameter for parameter in parameters if parameter.group == group]) > 4:
            raise SystemExit(f"INTERRUPT {group} exceeds touch page capacity")

    state = EffectParameterState()
    for key, value in {
        "interrupt_gate_depth": 0.77, "interrupt_gate_length": 0.61,
        "interrupt_burst_count": 8.8, "interrupt_burst_rate": 43,
        "interrupt_probability": 0.37, "interrupt_retrigger_policy": 9,
        "interrupt_stereo_alternation": 0.82, "interrupt_attack": 7,
        "interrupt_release": 66, "interrupt_swing": 0.31,
    }.items():
        if not state.set_bridge_value((2, 1), 3, key, value):
            raise SystemExit(f"INTERRUPT persistence rejected {key}")
    mask = MaskPatternState()
    mask.transform("odd")
    state.set_pattern((2, 1), 3, mask.to_dict())
    restored = EffectParameterState(state.to_dict())
    values = restored.bridge_values((2, 1), 3)
    if values["interrupt_burst_count"] != 9:
        raise SystemExit("INTERRUPT burst count was not discretized")
    if values["interrupt_retrigger_policy"] != 2:
        raise SystemExit("INTERRUPT retrigger policy was not bounded")
    if restored.pattern((2, 1), 3) != mask.to_dict():
        raise SystemExit("INTERRUPT mask did not survive persistence")
    if not required.issubset(PARAM_KEYS) or not required.issubset(PARAM_SPECS):
        raise SystemExit("INTERRUPT controls are missing from Motion")
    midi = {destination[0] for destination in midi_destinations_for_effect((2, 1))}
    if not {parameter.key for parameter in parameters}.issubset(midi):
        raise SystemExit("INTERRUPT controls are missing from MIDI learn")

    ui = load_ui()
    macro_signatures = {
        tuple(macro[key] for key in sorted(required))
        for macro in ui.GLITCH_VARIATION_MACROS[1]
    }
    if len(macro_signatures) != 4:
        raise SystemExit("INTERRUPT factory behaviours do not author distinct topologies")

    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    for key in required:
        if f"pc-{key.replace('_', '-')}" not in bridge:
            raise SystemExit(f"INTERRUPT bridge is missing {key}")
    for connection in (
        "#X connect 2 138 279 0;",
        "#X connect 279 29 313 0;",
        "#X connect 313 27 341 0;",
        "#X connect 341 35 377 0;",
        "#X connect 377 15 393 0;",
        "#X connect 393 8 166 0;",
        "#X connect 66 15 309 0;",
        "#X connect 309 3 402 0;",
        "#X connect 309 4 167 0;",
    ):
        if connection not in bridge:
            raise SystemExit(f"effect/action bridge chain is broken: {connection}")
    if "#X connect 2 139 279 0;" in bridge or "#X connect 66 16 309 0;" in bridge:
        raise SystemExit("out-of-range legacy bridge outlets returned")

    objects = bridge_objects(bridge)
    tail_routes = {
        44: "s pc-arp-gate;",
        100: "s pc-seq-length;",
        120: "s pc-seq-seed;",
        121: "s pc-glide-start;",
        137: "s pc-micro-spread;",
    }
    connections = {
        int(match.group(1)): int(match.group(2))
        for match in re.finditer(r"#X connect 2 (\d+) (\d+) 0;", bridge)
    }
    for outlet, suffix in tail_routes.items():
        target = connections.get(outlet)
        if target is None or not objects[target].endswith(suffix):
            raise SystemExit(f"primary bridge outlet {outlet} is shifted")

    control = (ROOT / "pt-interrupt-control.pd").read_text(encoding="utf-8")
    burst = (ROOT / "pt-interrupt-burst.pd").read_text(encoding="utf-8")
    repeat = (ROOT / "pt-interrupt-repeat-control.pd").read_text(encoding="utf-8")
    gate = (ROOT / "pt-interrupt-gate.pd").read_text(encoding="utf-8")
    engine = (ROOT / "pt-glitch.pd").read_text(encoding="utf-8")
    for token in (
        "tabread pc-interrupt-mask", "pc-interrupt-probability",
        "pc-onset", "pc-interrupt-retrigger-policy", "pc-interrupt-queue",
        "pc-interrupt-swing", "pc-interrupt-reset",
    ):
        if token not in control:
            raise SystemExit(f"INTERRUPT trigger control is missing {token}")
    for token in (
        "pc-interrupt-burst-count", "pc-interrupt-burst-rate",
        "pc-interrupt-pulse", "pc-interrupt-queued-state",
    ):
        if token not in burst:
            raise SystemExit(f"INTERRUPT burst scheduler is missing {token}")
    for token in ("pc-grain", "pc-texture", "num 1", "feedback 0"):
        if token not in repeat:
            raise SystemExit(f"INTERRUPT repeater control is missing {token}")
    for token in (
        "pc-interrupt-gate-depth", "pc-interrupt-gate-length",
        "pc-interrupt-stereo-alternation", "pc-interrupt-attack",
        "pc-interrupt-release", "vline~",
    ):
        if token not in gate:
            raise SystemExit(f"INTERRUPT articulation is missing {token}")
    for token in (
        "pt-interrupt-state", "pt-interrupt-control", "pt-interrupt-burst",
        "pt-interrupt-repeat-control", "pt-interrupt-gate",
    ):
        if token not in engine:
            raise SystemExit(f"Glitch engine is missing {token}")

    print("Authored INTERRUPT topology/integration test passed")


if __name__ == "__main__":
    main()
