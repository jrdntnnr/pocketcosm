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
- PLATE now uses rjlib's distinct Dattorro-style stereo reverb rather than
  another parameter set on the same room algorithm.
- Preset output matching and PocketTerm playback volume are now separate, with
  a protected 4x hardware-compensation range at the true final bus.
- The Perform page now presents the same four conceptual banks and 11 named
  effects while retaining legacy preset compatibility underneath.
- MOSAIC, SEQ, and GLIDE now have four independently selectable DSP behaviors
  each, rather than four cosmetic parameter snapshots.
- HAZE, TUNNEL, and STRUM now also have four independent event/scan behaviors
  each, including clocked clouds, backward scans, long chains, and pitch paths.
- BLOCKS, INTERRUPT, and ARP now have four independently remembered rhythmic
  behaviors each, with distinct trigger masks, repeat structures, fragment
  trajectories, probability, and pitch paths.
- PATTERN and WARP now have four independently remembered behaviors each,
  combining distinct stereo beat divisions with rotating taps, clocked
  delay-time bends, and resonant filter motion.
- The complete protected stereo output can now be recorded directly to 24-bit
  WAV with elapsed status, storage checks, and safe stop-before-exit handling.
- A shared two-voice phrase-event engine now continuously reads the recent
  eight-second stereo memory for every canonical bank. It combines onset and
  clock requests with global forward, reverse, alternating, or randomized
  playback and bounded click-safe event stealing before the selected processor.
- All 11 canonical effects now have exact UI identities. Older CHOP, PING,
  ARP-direction, and Reverse presets retain their separate DSP and loop data but
  are visibly marked as legacy rather than aliased to a canonical effect.
- A separate performance-motion layer now combines four assignable routes,
  tempo LFOs, envelope following, random hold, looping XY gestures, A/B scene
  morphing, and assignable CC11 expression control. Motion data follows each
  preset without changing the legacy preset format.

## Still to validate or improve

- Listening tests with the H1n and representative instruments
- Hours-long confirmation of the 40 ms USB-input/PocketTerm buffer (the fixed-
  gain UCA222 now has up to 8x software trim, stereo peak-hold calibration,
  and LUFS-matched factory output trims)
- Further listening-led refinement of the new clocked Glitch, Arp, Reverse,
  Multi Delay, and Micro Loop patterns
- Measured hardware round-trip latency coverage (all engines, variants,
  presets, looper routes, and high-feedback/freeze states now have automated
  level, clipping, DC, loudness, estimated 4x true-peak, growth, and stereo
  checks)
- Hardware listening validation of the new true-stereo looper and pitch LFO

Feature counts are not a useful quality metric here. New claims should be
based on repeatable recordings and direct hardware listening tests.
