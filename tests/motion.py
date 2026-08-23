#!/usr/bin/env python3
"""Validate Phase 11 routes, gestures, scenes, and companion persistence."""

import importlib.util
import pathlib
import tempfile


ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_ui():
    spec = importlib.util.spec_from_file_location("pocketcosm_ui_motion", ROOT / "pocketcosm-ui.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def base_state():
    return {
        "grain": 220.0, "delay": 480.0, "bpm": 100.0, "pitch": 0.0,
        "pitchmix": 0.0, "texture": 0.55, "density": 0.5, "onset": 0.5,
        "tone": 110.0, "feedback": 0.45, "space": 0.3, "mix": 0.82,
        "ambient_time": 0.2, "ambient_evolution": 0.5,
        "ambient_regenerate": 0.45,
        "ambient_particle_life": 1.0, "ambient_attack": 320.0,
        "ambient_release": 1800.0, "ambient_width": 0.85,
        "ambient_diffusion_depth": 0.72, "ambient_damping": 0.35,
        "ambient_pitch_probability": 1.0, "ambient_harmonic_level": 1.0,
        "bloom_harmonic_interval": 12.0,
        "tunnel_cycle_period": 12000.0, "tunnel_scan_direction": -1.0,
        "tunnel_descent_interval": -12.0, "tunnel_resonance": 0.45,
        "constellation_particle_rate": 1.0,
        "constellation_reverse_chance": 0.5,
        "mosaic_fragment_size": 1800.0, "mosaic_position_jitter": 1.0,
        "mosaic_reverse_chance": 0.0,
        "arp_gate": 0.72, "arp_voice_mix": 0.82,
        "arp_length": 8.0, "arp_swing": 0.0,
    }


def main():
    import sys
    sys.path.insert(0, str(ROOT))
    import pocketcosm_motion as motion
    from pocketcosm_steps import StepPatternState

    engine = motion.MotionEngine()
    if engine.active:
        raise SystemExit("motion must default to an inactive, sound-preserving state")

    # Destination menus are truthful to the currently selected processor.
    warp_targets = motion.motion_targets_for_effect((3, 1))
    if "WARP MOD RATE" not in warp_targets or "ARP GATE" in warp_targets:
        raise SystemExit(f"WARP Motion destinations are not effect-aware: {warp_targets}")
    arp_targets = motion.motion_targets_for_effect((2, 2))
    if "ARP GATE" not in arp_targets or "WARP MOD RATE" in arp_targets:
        raise SystemExit(f"ARP Motion destinations are not effect-aware: {arp_targets}")
    from pocketcosm_legacy import LEGACY_SOUNDS
    reverse_targets = motion.motion_targets_for_legacy(LEGACY_SOUNDS[3])
    if "REVERSE WINDOW" not in reverse_targets or "ARP GATE" in reverse_targets:
        raise SystemExit(f"legacy Motion destinations are not effect-aware: {reverse_targets}")
    engine.routes[0]["target"] = motion.ROUTE_TARGETS.index("ARP GATE")
    engine.expression_target = motion.EXPRESSION_TARGETS.index("ARP SWING")
    if not engine.constrain_targets(warp_targets):
        raise SystemExit("stale Motion destinations were not migrated on effect change")
    if motion.ROUTE_TARGETS[engine.routes[0]["target"]] not in warp_targets:
        raise SystemExit("stale route still presents an unavailable destination")
    if engine.expression_target != 0:
        raise SystemExit("stale expression destination was not disabled")
    visited = set()
    for _ in range(len(warp_targets)):
        engine.cycle_route_target(0, warp_targets)
        visited.add(motion.ROUTE_TARGETS[engine.routes[0]["target"]])
    if visited != set(warp_targets):
        raise SystemExit("effect-aware Motion target cycling skipped a destination")

    # A tempo-synced LFO routed to Evolution must alter the semantic macro while
    # retaining valid parameter ranges.
    engine.routes[0] = {"source": 1, "target": 0, "depth": 0.8}
    values_a = engine.tick(10.0, base_state(), 120, -30, load_ui().AMBIENT_XY_SPEC)
    values_b = engine.tick(10.5, base_state(), 120, -30, load_ui().AMBIENT_XY_SPEC)
    if abs(values_b["ambient_evolution"] - values_a["ambient_evolution"]) < 0.01:
        raise SystemExit("tempo LFO did not move the Evolution macro")
    if abs(values_b["texture"] - values_a["texture"]) < 0.01:
        raise SystemExit("Evolution modulation did not mirror to legacy WARP")
    for key, value in values_b.items():
        low, high, _ = motion.PARAM_SPECS[key]
        if not low <= value <= high:
            raise SystemExit(f"motion pushed {key} outside its safe range: {value}")

    # High-value ARP construction controls are routable without making the
    # authored per-step pattern itself a continuously modulated data blob.
    engine.routes[0] = {
        "source": 1, "target": motion.ROUTE_TARGETS.index("ARP SWING"), "depth": 1.0,
    }
    engine.reset_smoothing()
    arp_base = dict(base_state(), arp_swing=0.3)
    arp_a = engine.tick(11.0, arp_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    arp_b = engine.tick(11.5, arp_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    if abs(arp_b["arp_swing"] - arp_a["arp_swing"]) < 0.01:
        raise SystemExit("Motion cannot reach high-value ARP controls")

    engine.routes[0] = {
        "source": 1, "target": motion.ROUTE_TARGETS.index("HARMONICS"), "depth": 1.0,
    }
    engine.reset_smoothing()
    pitch_base = dict(base_state(), ambient_harmonic_level=0.5)
    pitch_a = engine.tick(12.0, pitch_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    pitch_b = engine.tick(12.5, pitch_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    if abs(pitch_b["ambient_harmonic_level"] - pitch_a["ambient_harmonic_level"]) < 0.01:
        raise SystemExit("Motion cannot reach Ambient pitch depth")
    engine.routes[0] = {
        "source": 1, "target": motion.ROUTE_TARGETS.index("BLOOM INTERVAL"),
        "depth": 1.0,
    }
    engine.reset_smoothing()
    interval_base = dict(base_state(), bloom_harmonic_interval=0.0)
    interval_a = engine.tick(13.0, interval_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    interval_b = engine.tick(13.5, interval_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    if abs(interval_b["bloom_harmonic_interval"] - interval_a["bloom_harmonic_interval"]) < 0.1:
        raise SystemExit("Motion cannot reach BLOOM's harmonic interval")
    engine.routes[0] = {
        "source": 1, "target": motion.ROUTE_TARGETS.index("TUNNEL PERIOD"),
        "depth": 1.0,
    }
    engine.reset_smoothing()
    tunnel_base = dict(base_state(), tunnel_cycle_period=12000.0)
    tunnel_a = engine.tick(14.0, tunnel_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    tunnel_b = engine.tick(14.5, tunnel_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    if abs(tunnel_b["tunnel_cycle_period"] - tunnel_a["tunnel_cycle_period"]) < 10:
        raise SystemExit("Motion cannot reach TUNNEL's cycle construction")
    engine.routes[0] = {
        "source": 1, "target": motion.ROUTE_TARGETS.index("PARTICLE RATE"),
        "depth": 1.0,
    }
    engine.reset_smoothing()
    constellation_base = dict(base_state(), constellation_particle_rate=1.0)
    constellation_a = engine.tick(
        15.0, constellation_base, 120, -30, load_ui().AMBIENT_XY_SPEC
    )
    constellation_b = engine.tick(
        15.5, constellation_base, 120, -30, load_ui().AMBIENT_XY_SPEC
    )
    if abs(constellation_b["constellation_particle_rate"]
           - constellation_a["constellation_particle_rate"]) < 0.01:
        raise SystemExit("Motion cannot reach CONSTELLATION's particle rate")
    engine.routes[0] = {
        "source": 1, "target": motion.ROUTE_TARGETS.index("FRAGMENT SIZE"),
        "depth": 1.0,
    }
    engine.reset_smoothing()
    mosaic_base = dict(base_state(), mosaic_fragment_size=1800.0)
    mosaic_a = engine.tick(16.0, mosaic_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    mosaic_b = engine.tick(16.5, mosaic_base, 120, -30, load_ui().AMBIENT_XY_SPEC)
    if abs(mosaic_b["mosaic_fragment_size"] - mosaic_a["mosaic_fragment_size"]) < 10:
        raise SystemExit("Motion cannot reach MOSAIC's fragment construction")

    # Gesture capture is bounded, automatically loops, and interpolates rather
    # than stepping between sparse touch events.
    engine = motion.MotionEngine()
    engine.start_gesture(20.0, 0.1, 0.2)
    engine.append_gesture(20.5, 0.9, 0.8)
    engine.stop_gesture(21.0)
    if not engine.gesture_playing or not 0.9 <= engine.gesture_duration <= 1.1:
        raise SystemExit("gesture did not enter looping playback")
    midpoint = engine.gesture_value(21.25)
    if midpoint is None or not (0.1 < midpoint[0] < 0.9 and 0.2 < midpoint[1] < 0.8):
        raise SystemExit(f"gesture interpolation failed: {midpoint}")

    # Scene interpolation uses normalized/log domains and changes algorithms at
    # the center without losing the continuously morphed controls.
    left = dict(base_state(), mode=0, variant=0, effect_variation=0,
                subdivision=0.5, reverb_style=0)
    right = dict(base_state(), grain=880, feedback=0.85, mix=0.95,
                 mode=4, variant=2, effect_variation=3,
                 subdivision=0.25, reverb_style=2)
    left_effects = {"version": 1, "effects": {"bloom": {"variations": {"0": {
        "bloom.memory": 0.2, "bloom.pitch_probability": 0.44,
    }}}}}
    right_effects = {"version": 1, "effects": {"warp": {"variations": {"3": {
        "warp.mod_rate": 1.46,
    }}}}}
    engine.capture_scene("A", left, effects=left_effects)
    engine.capture_scene("B", right, effects=right_effects)
    engine.morph = 0.25
    quarter = engine.scene_base(base_state())
    if not left["grain"] < quarter["grain"] < right["grain"]:
        raise SystemExit("scene controls did not interpolate")
    if round(engine.discrete_scene()["mode"]) != 0:
        raise SystemExit("scene algorithm switched before midpoint")
    if engine.scene_effects() != motion.normalize_effect_document(left_effects):
        raise SystemExit("scene A lost its namespaced effect parameters")
    engine.morph = 0.75
    if round(engine.discrete_scene()["mode"]) != 4:
        raise SystemExit("scene algorithm did not switch after midpoint")
    if engine.scene_effects() != motion.normalize_effect_document(right_effects):
        raise SystemExit("scene B did not switch namespaced effect parameters")

    # A/B snapshots from before effect-depth additions acquire musical
    # defaults instead of arbitrary parameter-range midpoints.
    legacy = motion.MotionEngine()
    legacy.scenes = {"A": {"grain": 220.0}, "B": {"grain": 440.0}}
    migrated = legacy.scene_base(base_state())
    for key, expected in (
        ("bloom_harmonic_interval", 12.0),
        ("tunnel_cycle_period", 12000.0),
        ("tunnel_scan_direction", -1.0),
        ("tunnel_descent_interval", -12.0),
        ("tunnel_resonance", 0.45),
        ("constellation_particle_rate", 1.0),
        ("constellation_reverse_chance", 0.5),
        ("mosaic_fragment_size", 1800.0),
        ("mosaic_position_jitter", 1.0),
        ("mosaic_reverse_chance", 0.0),
    ):
        if abs(migrated[key] - expected) > 1e-6:
            raise SystemExit(f"legacy Motion scene migrated {key} incorrectly: {migrated[key]}")
    engine.expression_target = motion.EXPRESSION_TARGETS.index("MORPH")
    engine.set_expression(0.1)
    if round(engine.discrete_scene()["mode"]) != 0:
        raise SystemExit("expression pedal did not take control of scene morph")

    with tempfile.TemporaryDirectory(prefix="pocketcosm-motion-") as temp:
        path = pathlib.Path(temp) / "motion-presets.json"
        store = motion.MotionPresetStore(path)
        arp_pattern = StepPatternState()
        arp_pattern.set_step(9, note=6, probability=0.25, ratchet=4)
        effect_state = {"version": 1, "effects": {"arp": {"variations": {"2": {
            "arp.note_length": 105,
        }}, "patterns": {"2": arp_pattern.to_dict()}}}}
        store.save_slot(
            7, engine, {"ambient_seed": 4242, "ambient_evolution": 0.73},
            effects=effect_state,
        )
        restored = motion.MotionEngine()
        if not store.load_slot(7, restored):
            raise SystemExit("motion companion preset did not reload")
        if restored.expression_target != engine.expression_target:
            raise SystemExit("motion expression assignment was not preserved")
        if len(restored.gesture) != len(engine.gesture):
            raise SystemExit("motion gesture was not preserved")
        ambient = store.load_ambient_slot(7)
        if ambient != {"ambient_evolution": 0.73, "ambient_seed": 4242.0}:
            raise SystemExit(f"ambient preset seed was not preserved: {ambient}")
        if store.load_effect_slot(7) != motion.normalize_effect_document(effect_state):
            raise SystemExit("namespaced effect preset companion was not preserved")
        if not path.exists() or path.with_suffix(".json.tmp").exists():
            raise SystemExit("motion companion preset was not written atomically")

    ui = load_ui()
    class LayoutHarness:
        mod_layout = ui.PocketcosmUI.mod_layout

        def __init__(self):
            self.motion_view = 0

    layout_harness = LayoutHarness()
    for view in range(4):
        layout_harness.motion_view = view
        layout = layout_harness.mod_layout()
        if any(rect.height < 38 for rect in layout["tabs"]):
            raise SystemExit("motion tabs are not touch-safe")
        all_rects = [rect for group in layout.values() for rect in (group if isinstance(group, list) else [group])]
        if any(rect.left < 18 or rect.right > 622 or rect.top < 65 or rect.bottom > 417 for rect in all_rects):
            raise SystemExit(f"motion layout escaped safe bounds in view {view}")

    print("Performance motion test passed")


if __name__ == "__main__":
    main()
