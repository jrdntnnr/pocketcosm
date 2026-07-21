#!/usr/bin/env python3
"""Validate MIDI learn, safe mapping modes, conflicts, and persistence."""

import pathlib
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    from pocketcosm_midi import (
        MidiMappingEngine, MidiMappingStore, midi_destinations_for_effect,
    )

    arp_destinations = midi_destinations_for_effect((2, 2))
    arp_targets = {destination[0] for destination in arp_destinations}
    if "arp.note_length" not in arp_targets or "bloom.memory" in arp_targets:
        raise SystemExit("MIDI page is not scoped to the active effect")
    if not {"arp.gate", "arp.swing", "arp.pattern_length", "arp.voice_mix"}.issubset(
            arp_targets):
        raise SystemExit("MIDI learn lacks high-value ARP construction controls")
    if not {"master_volume", "record_request", "scene_morph"}.issubset(arp_targets):
        raise SystemExit("effect-aware MIDI page lost global performance controls")

    bloom_targets = {item[0] for item in midi_destinations_for_effect((1, 0))}
    if not {
        "bloom.pitch_set", "bloom.pitch_probability",
        "bloom.harmonic_level", "bloom.pitch_range", "bloom.harmonic_interval",
    }.issubset(bloom_targets):
        raise SystemExit("MIDI learn lacks the Ambient Pitch page")
    tunnel_targets = {item[0] for item in midi_destinations_for_effect((1, 1))}
    if not {
        "tunnel.cycle_period", "tunnel.scan_direction",
        "tunnel.descent_interval", "tunnel.resonance",
    }.issubset(tunnel_targets):
        raise SystemExit("MIDI learn lacks TUNNEL's Hero construction controls")
    constellation_targets = {
        item[0] for item in midi_destinations_for_effect((1, 2))
    }
    if not {
        "constellation.particle_rate", "constellation.reverse_chance",
    }.issubset(constellation_targets):
        raise SystemExit("MIDI learn lacks CONSTELLATION's Hero controls")
    mosaic_targets = {item[0] for item in midi_destinations_for_effect((0, 0))}
    if not {
        "mosaic.fragment_size", "mosaic.position_jitter", "mosaic.reverse_chance",
    }.issubset(mosaic_targets):
        raise SystemExit("MIDI learn lacks MOSAIC's Hero controls")

    arp_midi = MidiMappingEngine()
    arp_midi.arm("arp.note_length")
    arp_midi.handle("cc", 71, 0, 1, {"arp.note_length": 120})
    arp_output = arp_midi.handle("cc", 71, 127, 1, {"arp.note_length": 120})
    if arp_output != [("set", "arp.note_length", 350.0)]:
        raise SystemExit(f"namespaced ARP MIDI destination has wrong range: {arp_output}")

    engine = MidiMappingEngine()
    engine.arm("mix")
    if engine.handle("cc", 74, 100, 2, {"mix": 0.2}):
        raise SystemExit("learn event unexpectedly changed a parameter")
    mapping = engine.mapping_for("mix")
    if not mapping or mapping["number"] != 74 or mapping["channel"] != 2:
        raise SystemExit("CC learn did not bind number and channel")
    output = engine.handle("cc", 74, 127, 2, {"mix": 0.2})
    if not output or abs(output[0][2] - 1.0) > 1e-6:
        raise SystemExit("absolute CC mapping did not reach its full range")

    engine.cycle_range("mix")
    engine.toggle_invert("mix")
    output = engine.handle("cc", 74, 127, 2, {"mix": 0.2})
    if not output or abs(output[0][2]) > 1e-6:
        raise SystemExit("range/invert transform was not applied")

    pickup = MidiMappingEngine([dict(mapping, mode="pickup", low=0.0, high=1.0,
                                     invert=False)])
    if pickup.handle("cc", 74, 10, 2, {"mix": 0.8}):
        raise SystemExit("pickup mode caused a parameter jump")
    if not pickup.handle("cc", 74, 110, 2, {"mix": 0.8}):
        raise SystemExit("pickup mode did not engage after crossing the current value")

    notes = MidiMappingEngine()
    notes.arm("freeze")
    notes.handle("note", 60, 100, 1, {"freeze": 0})
    notes.handle("note", 60, 0, 1, {"freeze": 0})
    toggled = notes.handle("note", 60, 100, 1, {"freeze": 0})
    if toggled != [("set", "freeze", 1.0)]:
        raise SystemExit(f"note toggle emitted the wrong event: {toggled}")
    notes.cycle_mode("freeze")
    released = notes.handle("note", 60, 0, 1, {"freeze": 1})
    if released != [("set", "freeze", 0.0)]:
        raise SystemExit("momentary mapping did not follow note release")

    actions = MidiMappingEngine()
    actions.arm("record_request")
    actions.handle("note", 61, 100, 1, {})
    actions.handle("note", 61, 0, 1, {})
    first = actions.handle("note", 61, 100, 1, {})
    held = actions.handle("note", 61, 100, 1, {})
    if first != [("action", "record_request", 1.0)] or held:
        raise SystemExit("transport action was not rising-edge triggered")

    conflicts = MidiMappingEngine()
    for target in ("mix", "feedback"):
        conflicts.arm(target)
        conflicts.handle("cc", 20, 64, 3, {})
    if not conflicts.conflicts():
        raise SystemExit("shared MIDI assignment was not detected")
    conflicts.resolve_conflicts("feedback")
    if conflicts.mapping_for("mix") or not conflicts.mapping_for("feedback"):
        raise SystemExit("MIDI conflict resolution kept the wrong assignment")

    with tempfile.TemporaryDirectory(prefix="pocketcosm-midi-") as temp:
        root = pathlib.Path(temp)
        store = MidiMappingStore(root / "active.json", root / "global.json")
        store.save(engine.mappings)
        if not store.load() or not store.global_path.is_file():
            raise SystemExit("global MIDI mappings were not persisted")
        project = root / "project"
        store.save(notes.mappings, project)
        if not (project / "companions" / "midi-mappings.json").is_file():
            raise SystemExit("project MIDI companion was not persisted")
        restored = store.load_for_project(project)
        if not restored or restored[0]["target"] != "freeze":
            raise SystemExit("project MIDI companion did not activate")
        fallback = store.load_for_project(root / "project-without-companion")
        if not fallback or fallback[0]["target"] != "mix":
            raise SystemExit("project without mappings did not use global fallback")
        store.path.write_text("{broken", encoding="utf-8")
        if not store.load() or store.load()[0]["target"] != "mix":
            raise SystemExit("corrupt live mapping did not fall back safely")
        store._write(store.path, [])
        if store.load() != []:
            raise SystemExit("an intentionally empty mapping set did not stay empty")

    midi_patch = (ROOT / "pt-midi.pd").read_text(encoding="utf-8")
    expression_patch = (ROOT / "pt-expression.pd").read_text(encoding="utf-8")
    bridge = (ROOT / "pt-ui-bridge.pd").read_text(encoding="utf-8")
    if "ctlin " in midi_patch or " pgmin;" in midi_patch or " notein;" in midi_patch:
        raise SystemExit("fixed MIDI readers bypass custom-map gating")
    if "pt-midi-legacy-cc 11" not in expression_patch:
        raise SystemExit("expression CC bypasses custom-map gating")
    if ("event_direction midi_custom ambient_capture" not in bridge
            or "connect 2 38 170" not in bridge
            or "connect 341 35 377" not in bridge
            or "connect 377 15 393" not in bridge
            or "connect 393 8 166" not in bridge):
        raise SystemExit("midi_custom UI routing is not connected to its own outlet")

    print("MIDI learn test passed")


if __name__ == "__main__":
    main()
