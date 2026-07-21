#!/usr/bin/env python3
"""Validate portable named project/session storage."""

import json
import pathlib
import tempfile
import zipfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    from pocketcosm_projects import ProjectError, ProjectManager
    from pocketcosm_steps import StepPatternState

    with tempfile.TemporaryDirectory(prefix="pocketcosm-projects-") as temp:
        root = pathlib.Path(temp)
        live = root / "live"
        loops = live / "loops"
        loops.mkdir(parents=True)
        motion = live / "motion-presets.json"
        layers = live / "layer-presets.json"
        midi = live / "midi-mappings.json"
        legacy = live / "presets.txt"
        motion.write_text('{"motion": 1}\n', encoding="utf-8")
        layers.write_text('{"layers": 1}\n', encoding="utf-8")
        midi.write_text('{"midi": 1}\n', encoding="utf-8")
        legacy.write_text("factory data must not change\n", encoding="utf-8")
        (loops / "slot-2.wav").write_bytes(b"RIFF-project-loop")

        manager = ProjectManager(
            root / "projects", motion_path=motion, layer_path=layers,
            midi_path=midi, live_loops=loops,
        )
        arp_pattern = StepPatternState()
        arp_pattern.set_step(5, note=7, probability=0.5, ratchet=3)
        arp_pattern = arp_pattern.to_dict()
        created = manager.create(
            "First Session", {"bpm": 123, "mix": 0.91, "loop_valid": 1, "unknown": 99},
            motion={"gesture": [[0, 0.1, 0.2]]},
            effects={"version": 1, "effects": {"arp": {"variations": {"0": {
                "arp.note_length": 144, "arp.root_pitch": -5,
            }}, "patterns": {"0": arp_pattern}}, "bloom": {"variations": {"2": {
                "bloom.pitch_probability": 0.42, "bloom.harmonic_level": 0.73,
                "bloom.harmonic_interval": 5,
            }}}, "tunnel": {"variations": {"1": {
                "tunnel.cycle_period": 8400, "tunnel.scan_direction": -0.6,
                "tunnel.descent_interval": -17, "tunnel.resonance": 0.72,
            }}}, "constellation": {"variations": {"3": {
                "constellation.particle_rate": 2.4,
                "constellation.reverse_chance": 0.68,
            }}}, "mosaic": {"variations": {"2": {
                "mosaic.fragment_size": 920,
                "mosaic.position_jitter": 0.44,
                "mosaic.reverse_chance": 0.31,
            }}}}},
        )
        project_id = created["id"]
        project_path = manager._path(project_id)
        if not (project_path / "project.json").exists():
            raise SystemExit("project manifest was not created")
        if (project_path / "state.json").with_suffix(".json.tmp").exists():
            raise SystemExit("project state write was not atomic")
        if legacy.read_text(encoding="utf-8") != "factory data must not change\n":
            raise SystemExit("project save modified legacy presets.txt")

        motion.write_text("changed", encoding="utf-8")
        layers.write_text("changed", encoding="utf-8")
        midi.write_text("changed", encoding="utf-8")
        (loops / "slot-2.wav").unlink()
        loaded = manager.load(project_id)
        if loaded["controls"] != {"bpm": 123.0, "mix": 0.91, "loop_valid": 0.0}:
            raise SystemExit(f"project controls did not round-trip: {loaded['controls']}")
        if loaded["motion"].get("gesture") != [[0, 0.1, 0.2]]:
            raise SystemExit("active motion state did not round-trip")
        arp = loaded["effects"]["effects"]["arp"]["variations"]["0"]
        if arp != {"arp.note_length": 144.0, "arp.root_pitch": -5.0}:
            raise SystemExit(f"namespaced effect state did not round-trip: {arp}")
        if loaded["effects"]["effects"]["arp"]["patterns"]["0"] != arp_pattern:
            raise SystemExit("authored ARP pattern did not round-trip with project")
        bloom = loaded["effects"]["effects"]["bloom"]["variations"]["2"]
        if bloom != {"bloom.pitch_probability": 0.42,
                     "bloom.harmonic_level": 0.73,
                     "bloom.harmonic_interval": 5.0}:
            raise SystemExit(f"Ambient pitch state did not round-trip: {bloom}")
        tunnel = loaded["effects"]["effects"]["tunnel"]["variations"]["1"]
        if tunnel != {
            "tunnel.cycle_period": 8400.0,
            "tunnel.scan_direction": -0.6,
            "tunnel.descent_interval": -17.0,
            "tunnel.resonance": 0.72,
        }:
            raise SystemExit(f"TUNNEL Hero state did not round-trip: {tunnel}")
        constellation = loaded["effects"]["effects"]["constellation"]["variations"]["3"]
        if constellation != {
            "constellation.particle_rate": 2.4,
            "constellation.reverse_chance": 0.68,
        }:
            raise SystemExit(
                f"CONSTELLATION Hero state did not round-trip: {constellation}"
            )
        mosaic = loaded["effects"]["effects"]["mosaic"]["variations"]["2"]
        if mosaic != {
            "mosaic.fragment_size": 920.0,
            "mosaic.position_jitter": 0.44,
            "mosaic.reverse_chance": 0.31,
        }:
            raise SystemExit(f"MOSAIC Hero state did not round-trip: {mosaic}")
        if json.loads(motion.read_text(encoding="utf-8"))["motion"] != 1:
            raise SystemExit("motion preset companion was not restored")
        if not (loops / "slot-2.wav").exists():
            raise SystemExit("preset loop assets were not restored")

        renamed = manager.rename(project_id, "Renamed Session")
        if renamed["name"] != "Renamed Session":
            raise SystemExit("project rename failed")
        copied = manager.duplicate(project_id)
        if copied["id"] == project_id or "Copy" not in copied["name"]:
            raise SystemExit("project duplicate failed")
        if len(manager.list_projects()) != 2:
            raise SystemExit("project list omitted a valid project")

        exported = manager.export_project(project_id, root / "Renamed Session.pcosm")
        imported = manager.import_project(exported)
        if manager.load(imported["id"], restore_companions=False)["controls"]["bpm"] != 123:
            raise SystemExit("portable project export/import failed")

        unsafe = root / "unsafe.pcosm"
        with zipfile.ZipFile(unsafe, "w") as archive:
            archive.writestr("project/../../escape", "bad")
        try:
            manager.import_project(unsafe)
        except ProjectError:
            pass
        else:
            raise SystemExit("unsafe project archive path was accepted")

        manager.delete(copied["id"])
        if manager._path(copied["id"]).exists():
            raise SystemExit("deleted project was not moved out of the live list")
        if not any((manager.root / ".trash").iterdir()):
            raise SystemExit("project deletion did not retain a recoverable trash copy")

        corrupt = manager.root / "corrupt-project"
        corrupt.mkdir()
        (corrupt / "project.json").write_text("not json", encoding="utf-8")
        if any(item["id"] == "corrupt-project" for item in manager.list_projects()):
            raise SystemExit("corrupt project appeared in the valid project list")

    print("Named project/session storage test passed")


if __name__ == "__main__":
    main()
