#!/usr/bin/env python3
"""Validate atomic crash recovery, fallback, and I/O throttling."""

import json
import pathlib
import wave
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    from pocketcosm_recovery import AutosaveScheduler, RecoveryJournal
    from pocketcosm_effects import normalize_effect_document
    from pocketcosm_steps import StepPatternState

    with tempfile.TemporaryDirectory(prefix="pocketcosm-recovery-") as temp:
        journal = RecoveryJournal(temp)
        with wave.open(str(journal.audio_dir / "layer-a.wav"), "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(48000)
            wav.writeframes(b"\x01\x00\xff\xff" * 64)
        journal.prepare_audio_checkpoint()
        journal.audio_dir.joinpath("layer-a.wav").write_bytes(b"RIFF interrupted")
        if not journal.recover_audio("a"):
            raise SystemExit("interrupted audio checkpoint lacked previous-generation fallback")
        if journal.audio_dir.joinpath("layer-a.wav").stat().st_size <= 44:
            raise SystemExit("previous good loop audio was not restored atomically")
        arp_pattern = StepPatternState()
        arp_pattern.set_step(2, enabled=False, accent=True)
        effect_state = {"version": 1, "effects": {"arp": {"variations": {"0": {
            "arp.note_length": 140,
        }}, "patterns": {"0": arp_pattern.to_dict()}}, "tunnel": {"variations": {"3": {
            "tunnel.pitch_range": 1, "tunnel.harmonic_level": 0.61,
            "tunnel.cycle_period": 17600, "tunnel.scan_direction": 0.4,
            "tunnel.descent_interval": -19, "tunnel.resonance": 0.81,
        }}}, "constellation": {"variations": {"2": {
            "constellation.particle_rate": 3.1,
            "constellation.reverse_chance": 0.27,
        }}}, "mosaic": {"variations": {"1": {
            "mosaic.fragment_size": 3600,
            "mosaic.position_jitter": 0.72,
            "mosaic.reverse_chance": 0.18,
        }}}}}
        first = journal.checkpoint(
            {"bpm": 100, "mix": 0.8}, {"routes": []}, "alpha",
            effects=effect_state, now=10,
        )
        if first["clean"] or journal.unclean_session()["controls"]["bpm"] != 100:
            raise SystemExit("unclean recovery checkpoint did not load")
        if journal.unclean_session()["effects"] != normalize_effect_document(effect_state):
            raise SystemExit("namespaced effect state did not enter recovery journal")
        second = journal.checkpoint({"bpm": 120, "mix": 0.9}, {"routes": [1]}, "alpha", now=20)
        if second["sequence"] != 2 or not journal.previous.exists():
            raise SystemExit("recovery journal did not retain last-known-good generation")

        # A torn/corrupt current generation must fall back to the checksummed
        # previous checkpoint; stray temporary files must be ignored.
        journal.current.write_text('{"truncated":', encoding="utf-8")
        journal.root.joinpath(".autosave.json.interrupted.tmp").write_text("partial", encoding="utf-8")
        fallback = journal.load()
        if fallback is None or fallback["controls"]["bpm"] != 100:
            raise SystemExit("recovery did not fall back to last-known-good state")

        journal.checkpoint({"bpm": 130}, {}, clean=True, now=30)
        if journal.unclean_session() is not None:
            raise SystemExit("clean shutdown checkpoint incorrectly requested recovery")
        journal.checkpoint({"bpm": 140}, {}, clean=False, now=40)
        document = json.loads(journal.current.read_text(encoding="utf-8"))
        document["payload"]["controls"]["bpm"] = 999
        journal.current.write_text(json.dumps(document), encoding="utf-8")
        if journal.load()["controls"]["bpm"] != 130:
            raise SystemExit("checksum tampering did not select last-known-good state")

        scheduler = AutosaveScheduler(control_interval=5, idle_delay=1, audio_interval=20)
        scheduler.mark_dirty(0)
        if scheduler.control_due(0.9) or not scheduler.control_due(1.0):
            raise SystemExit("autosave idle delay is incorrect")
        scheduler.controls_saved(1.0)
        scheduler.mark_dirty(2.0)
        if scheduler.control_due(5.9) or not scheduler.control_due(6.0):
            raise SystemExit("autosave minimum write interval is not enforced")
        scheduler.mark_audio_dirty(6.0)
        if not scheduler.audio_due(20.0):
            raise SystemExit("initial audio checkpoint was unnecessarily delayed")
        scheduler.audio_saved(20.0)
        scheduler.mark_audio_dirty(21.0)
        if scheduler.audio_due(39.9) or not scheduler.audio_due(40.0):
            raise SystemExit("routine audio checkpoints are not rate-limited")
        scheduler.audio_saved(40.0)
        scheduler.mark_audio_dirty(41.0, urgent=True)
        if scheduler.audio_due(41.9) or not scheduler.audio_due(42.0):
            raise SystemExit("post-record urgent checkpoint bounds are incorrect")

    print("Crash recovery journal/throttle test passed")


if __name__ == "__main__":
    main()
