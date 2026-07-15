#!/usr/bin/env python3
"""Validate two-layer state, companion persistence, and touch layout."""

import importlib.util
import json
import pathlib
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_layers", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    import pocketcosm_layers as layers

    unsafe = layers.normalize_layer_state({
        "layer2_source": 99, "layer_crossfade": -3, "layer2_pan": 5,
        "layer2_mute": 0.9, "loop_gain": "bad",
    })
    if unsafe["layer2_source"] != 3 or unsafe["layer_crossfade"] != 0:
        raise SystemExit("layer state did not clamp source/crossfade")
    if unsafe["layer2_pan"] != 1 or unsafe["layer2_mute"] != 1:
        raise SystemExit("layer state did not clamp pan/mute")

    with tempfile.TemporaryDirectory(prefix="pocketcosm-layers-") as temp:
        path = pathlib.Path(temp) / "layer-presets.json"
        store = layers.LayerPresetStore(path)
        saved = dict(layers.LAYER_STATE_DEFAULTS, layer2_source=3, layer_crossfade=0.63,
                     layer2_valid=1)
        saved["layer2_preset_valid"] = 1
        store.save_slot(5, saved)
        restored = store.load_slot(5)
        if restored["layer2_source"] != 3 or restored["layer_crossfade"] != 0.63:
            raise SystemExit("layer companion preset did not round-trip")
        if restored["layer2_preset_valid"] != 1:
            raise SystemExit("layer audio-valid state was not preserved")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload["version"] != 1 or path.with_suffix(".json.tmp").exists():
            raise SystemExit("layer companion file is not versioned/atomic")
        path.write_text("not json", encoding="utf-8")
        if store.load_slot(5) != layers.LAYER_STATE_DEFAULTS:
            raise SystemExit("corrupt layer companion did not fail safely")

    ui = load_ui()

    class Harness:
        loop_layout = ui.PocketcosmUI.loop_layout
        loop_keys = ui.PocketcosmUI.loop_keys
        loop_phase = ui.PocketcosmUI.loop_phase
        start_layer_print = ui.PocketcosmUI.start_layer_print
        set_value = ui.PocketcosmUI.set_value
        action = ui.PocketcosmUI.action
        send = ui.PocketcosmUI.send

        def __init__(self):
            self.state = dict(ui.DEFAULTS)
            self.loop_view = 0
            self.previous = dict(self.state)
            self.motion_base = {}
            self.pending_layer_print = None
            self.messages = []

        def send(self, message):
            self.messages.append(message)

        def flash(self, _key):
            pass

    harness = Harness()
    layout = harness.loop_layout()
    groups = (layout["tabs"] + layout["mods"] + layout["mix_faders"]
              + layout["mix_actions"] + [layout["record"], layout["play"],
                 layout["over"], layout["quant"], layout["bars"], layout["source"]])
    if any(rect.left < 18 or rect.right > 622 or rect.top < 65 or rect.bottom > 417
           for rect in groups):
        raise SystemExit("two-layer UI escaped touchscreen-safe bounds")
    if any(rect.height < 36 for rect in groups):
        raise SystemExit("two-layer UI contains an undersized touch target")
    if any(a.colliderect(b) for index, a in enumerate(layout["tabs"])
           for b in layout["tabs"][index + 1:]):
        raise SystemExit("layer tabs overlap")

    harness.state["loop_ms"] = 4000
    harness.start_layer_print(1)
    expected = {"set layer_crossfade 0", "set loop_route 0", "set layer2_source 1",
                "set layer2_quantize 0", "set layer2_bars 0",
                "action layer2_record_request"}
    if not expected.issubset(set(harness.messages)):
        raise SystemExit(f"resample command sequence incomplete: {harness.messages}")
    if harness.pending_layer_print is None or harness.loop_view != 1:
        raise SystemExit("resample did not arm a bounded Layer B print")

    required = ("pt-layer2", "pt-layer2-input", "pt-layer2-quantize",
                "pt-layer2-persistence", "pt-layer-mixer")
    engine = (ROOT / "pt-engine.pd").read_text(encoding="utf-8")
    if any(name not in engine for name in required):
        raise SystemExit("engine is missing a Phase 12 abstraction")
    layer2 = (ROOT / "pt-layer2.pd").read_text(encoding="utf-8")
    for array in ("pc-layer2-a", "pc-layer2-b", "pc-layer2-a-r", "pc-layer2-b-r"):
        if f"array define {array} 2880000" not in layer2:
            raise SystemExit(f"Layer B lacks 60-second stereo bank {array}")

    print("Two-layer looper state/UI test passed")


if __name__ == "__main__":
    main()
