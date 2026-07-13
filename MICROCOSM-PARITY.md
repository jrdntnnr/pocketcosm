# Pocketcosm and Microcosm: current assessment

The previous claim of 80–85% Microcosm parity was not supported by listening
tests or objective audio measurements. It has been withdrawn.

## Current direction

Pocketcosm is an original open-source memory effect inspired by the same broad
family of granular, looping, glitch, and delay processors. It is not a clone
and should not be described with a parity percentage.

The July 2026 DSP rebuild keeps the PocketTerm UI, MIDI, presets, service, and
phrase looper while replacing the weakest home-grown processing:

- The primary Cloud engine now uses the open-source Mutable Instruments Clouds
  DSP through Mi4Pd's `clds~` external.
- Input remains stereo through the main effects path.
- The former 14x wet-bus boost and repeated hard clipping are removed.
- The EFFECT FOCUS taper is deliberately effect-forward and the output uses
  soft saturation.
- The global pitch voice uses rjlib's established pitch-shift abstraction.

## Still to validate or improve

- Listening tests with the H1n and representative instruments
- Hardware-tuned input trim and output loudness presets (the stereo meters and
  repeatable peak-hold calibration workflow are now implemented)
- Further listening-led refinement of the new clocked Glitch, Arp, Reverse,
  Multi Delay, and Micro Loop patterns
- Broader rendered-audio coverage for variants, looper routes, feedback
  stability, and latency (all engine variants and both looper routes now have
  automated level, clipping, DC, and stereo checks)
- Hardware listening validation of the new true-stereo looper and pitch LFO

Feature counts are not a useful quality metric here. New claims should be
based on repeatable recordings and direct hardware listening tests.
