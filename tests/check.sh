#!/bin/bash
set -eu

if pgrep -x pd >/dev/null; then
  echo "Refusing to run tests while a Pd engine is active" >&2
  exit 2
fi

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"

bash -n build-dsp.sh launch-pocketcosm.sh pocketcosm-audio-devices.sh restore-desktop-audio.sh \
  toggle-pocketcosm.sh tests/pd-load.sh tests/loop-quantize.sh tests/layer2-quantize.sh \
  tests/loop-free-length.sh \
  tests/loop-persistence.sh tests/layer2-persistence.sh tests/preset-loop-isolation.sh \
  tests/cloud-events.sh tests/rendered-audio.sh \
  tests/rendered-variants.sh tests/rendered-loop-routes.sh tests/transitions.sh \
  tests/rendered-presets.sh tests/rendered-stability.sh tests/loop-motion.sh \
  tests/rendered-ambience.sh tests/rendered-output-stage.sh \
  tests/rendered-micro-variations.sh tests/rendered-granule-variations.sh \
  tests/rendered-glitch-variations.sh tests/rendered-multidelay-variations.sh \
  tests/rendered-arp-patterns.sh \
  tests/rendered-seq-patterns.sh \
  tests/rendered-glide-depth.sh \
  tests/rendered-micro-shared.sh \
  tests/rendered-blocks-depth.sh \
  tests/rendered-interrupt-depth.sh \
  tests/rendered-pattern-depth.sh \
  tests/rendered-warp-depth.sh \
  tests/rendered-warp-pitch.sh \
  tests/legacy-recall.sh \
  tests/rendered-legacy-reverse.sh \
  tests/rendered-ambient-core.sh \
  tests/rendered-ambient-behaviours.sh \
  tests/rendered-ambient-pitch.sh \
  tests/rendered-tunnel-depth.sh \
  tests/rendered-constellation-depth.sh \
  tests/rendered-mosaic-depth.sh \
  tests/ambient-signal-path.sh \
  tests/factory-reference-path.sh \
  tests/ambient-hardware-preflight.sh tests/ambient-hardware-session.sh \
  tests/hardware-listening-monitor.sh tests/hardware-device-parser.sh \
  tests/hardware-clock-soak.sh tests/hardware-recording-probes.sh \
  tests/rendered-ambient-heroes.sh \
  tests/rendered-factory-references.sh \
  tests/rendered-factory-v2.sh \
  tests/rendered-ambient-hold.sh \
  tests/output-recording.sh tests/event-engine.sh tests/rendered-layers.sh \
  tests/layer2-undo.sh tests/project-persistence.sh tests/recording-preview.sh
python3 -m py_compile pocketcosm-ui.py
python3 -m py_compile pocketcosm_ui_shell.py
python3 -m py_compile pocketcosm_calibration.py
python3 -m py_compile pocketcosm_effects.py
python3 -m py_compile pocketcosm_steps.py
python3 -m py_compile tests/ui-v2.py
python3 -m py_compile tests/ui-v2-screenshots.py
python3 -m py_compile tests/ui-v2-operations.py
python3 -m py_compile tests/docs-ui-v2.py
python3 -m py_compile tests/effect-editors.py
python3 -m py_compile tests/effect-parameters.py
python3 -m py_compile tests/control-dsp-contract.py
python3 -m py_compile tests/preset-migration.py
python3 -m py_compile tests/modulation-bounds.py
python3 -m py_compile tests/arp-pattern.py
python3 -m py_compile tests/seq-pattern.py
python3 -m py_compile tests/glide-depth.py
python3 -m py_compile tests/micro-shared.py
python3 -m py_compile tests/step-mask.py
python3 -m py_compile tests/blocks-depth.py
python3 -m py_compile tests/interrupt-depth.py
python3 -m py_compile tests/pattern-depth.py
python3 -m py_compile tests/warp-depth.py
python3 -m py_compile tests/legacy-sounds.py
python3 -m py_compile tests/deep-edit-tools.py
python3 -m py_compile tests/factory-v2.py
python3 -m py_compile tests/factory-v2-render-fixture.py
python3 -m py_compile tests/audio_metrics.py
python3 -m py_compile tests/ambient_evolution.py
python3 -m py_compile tests/preset_loudness.py
python3 -m py_compile tests/preset_values.py
python3 -m py_compile tests/bank_mapping.py
python3 -m py_compile tests/ambient-ui.py
python3 -m py_compile tests/pd_structure.py
python3 -m py_compile tests/reference-audition.py
python3 -m py_compile tests/reference_sources.py
python3 -m py_compile tests/reference_arc.py
python3 -m py_compile tests/factory-reference-fixture.py
python3 -m py_compile tests/listening_reviews.py
python3 -m py_compile tests/ambient_space.py
python3 -m py_compile tests/hero_distinction.py
python3 -m py_compile tests/stereo-regeneration.py
python3 -m py_compile tests/ambient_scheduler.py
python3 -m py_compile tests/ambient_topology.py
python3 -m py_compile tests/ambient_shimmer.py
python3 -m py_compile tests/ambient_controls.py
python3 -m py_compile tests/ambient-depth.py
python3 -m py_compile tests/ambient-pitch.py
python3 -m py_compile tests/bloom-depth.py
python3 -m py_compile tests/tunnel-depth.py
python3 -m py_compile tests/constellation-depth.py
python3 -m py_compile tests/mosaic-depth.py
python3 -m py_compile tests/render_distinction.py
python3 -m py_compile tests/hardware_session.py
python3 -m py_compile tests/hardware_clock_soak.py
python3 -m py_compile tests/recording_probes.py
python3 -m py_compile tests/calibration.py
python3 -m py_compile tests/ambient_tail_gate.py
python3 -m py_compile tests/ambient_capture.py
python3 -m py_compile tests/ambient_energy.py
python3 -m py_compile tests/stereo_detection.py
python3 -m py_compile tests/ambient_render_fixture.py
python3 -m py_compile tests/ambient_render_safety.py
python3 -m py_compile tests/ambient_signal_path.py
python3 -m py_compile tests/ambient_hold_safety.py
python3 -m py_compile tests/output-recording-ui.py
python3 -m py_compile pocketcosm_motion.py
python3 -m py_compile tests/motion.py
python3 -m py_compile pocketcosm_layers.py
python3 -m py_compile tests/layers.py
python3 -m py_compile pocketcosm_projects.py
python3 -m py_compile tests/projects.py
python3 -m py_compile tests/project-ui.py
python3 -m py_compile pocketcosm_recovery.py
python3 -m py_compile tests/recovery.py
python3 -m py_compile tests/recovery-ui.py
python3 -m py_compile pocketcosm_recordings.py
python3 -m py_compile tests/recordings.py
python3 -m py_compile tests/recording-library-ui.py
python3 -m py_compile pocketcosm_midi.py
python3 -m py_compile tests/midi.py
python3 -m py_compile tests/midi-ui.py
git diff --check
test "$(wc -l < presets.txt)" -eq 16
awk 'NF != 30 { exit 1 }' presets.txt
test "$(wc -l < tests/factory-presets.txt)" -eq 16
awk 'NF != 30 { exit 1 }' tests/factory-presets.txt
tests/pd-load.sh
tests/ambient-signal-path.sh
tests/factory-reference-path.sh
tests/event-engine.sh
tests/output-recording.sh
tests/loop-quantize.sh
tests/layer2-quantize.sh
tests/loop-free-length.sh
tests/loop-persistence.sh
tests/layer2-persistence.sh
tests/rendered-layers.sh
tests/layer2-undo.sh
tests/preset-loop-isolation.sh
tests/loop-motion.sh
tests/preset_values.py
tests/ui-v2.py
tests/ui-v2-screenshots.py
tests/ui-v2-operations.py
tests/docs-ui-v2.py
tests/effect-editors.py
tests/effect-parameters.py
tests/control-dsp-contract.py
tests/preset-migration.py
tests/modulation-bounds.py
tests/arp-pattern.py
tests/seq-pattern.py
tests/glide-depth.py
tests/micro-shared.py
tests/step-mask.py
tests/blocks-depth.py
tests/interrupt-depth.py
tests/pattern-depth.py
tests/warp-depth.py
tests/legacy-sounds.py
tests/deep-edit-tools.py
tests/factory-v2.py
tests/legacy-recall.sh
tests/bank_mapping.py
tests/ambient-ui.py
tests/pd_structure.py
tests/stereo-regeneration.py
tests/ambient_scheduler.py
tests/ambient_topology.py
tests/ambient_shimmer.py
tests/ambient_controls.py
tests/ambient-depth.py
tests/ambient-pitch.py
tests/bloom-depth.py
tests/tunnel-depth.py
tests/constellation-depth.py
tests/mosaic-depth.py
tests/hardware_session.py
tests/hardware_clock_soak.py
tests/calibration.py
tests/hardware-device-parser.sh
tests/ambient_tail_gate.py
tests/ambient_capture.py
tests/ambient_energy.py
tests/stereo_detection.py
tests/ambient_render_fixture.py
tests/ambient_render_safety.py
tests/ambient_hold_safety.py
tests/reference-audition.py
tests/factory-reference-fixture.py
tests/listening_reviews.py
tests/motion.py
tests/layers.py
tests/projects.py
tests/project-persistence.sh
tests/project-ui.py
tests/recovery.py
tests/recovery-ui.py
tests/recordings.py
tests/recording-library-ui.py
tests/recording-preview.sh
tests/midi.py
tests/midi-ui.py
tests/cloud-events.sh
tests/transitions.sh
tests/rendered-ambience.sh
tests/rendered-output-stage.sh
tests/rendered-audio.sh
tests/rendered-variants.sh
tests/rendered-micro-variations.sh
tests/rendered-granule-variations.sh
tests/rendered-glitch-variations.sh
tests/rendered-arp-patterns.sh
tests/rendered-seq-patterns.sh
tests/rendered-glide-depth.sh
tests/rendered-micro-shared.sh
tests/rendered-blocks-depth.sh
tests/rendered-interrupt-depth.sh
tests/rendered-pattern-depth.sh
tests/rendered-warp-depth.sh
tests/rendered-warp-pitch.sh
tests/rendered-legacy-reverse.sh
tests/rendered-multidelay-variations.sh
tests/rendered-loop-routes.sh
tests/rendered-presets.sh
tests/rendered-stability.sh
tests/rendered-ambient-core.sh
tests/rendered-ambient-behaviours.sh
tests/rendered-ambient-pitch.sh
tests/rendered-tunnel-depth.sh
tests/rendered-constellation-depth.sh
tests/rendered-mosaic-depth.sh
tests/rendered-factory-v2.sh
