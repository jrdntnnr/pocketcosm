# Pocketcosm DSP roadmap

The project now prioritizes sound quality, stability, and repeatable hardware
tests over feature-count comparisons.

## Completed in the July 2026 rebuild

- Pinned and built Mi4Pd `clds~` on the aarch64 Pi 5
- Replaced the homemade Cloud engine with Mutable Instruments Clouds DSP
- Exposed Granular, Stretch, and Spectral Cloud variants
- Preserved stereo input through the main effect path
- Added configurable input trim and explicit 48 kHz operation
- Removed the global 14x wet makeup gain
- Replaced repeated hard clipping with soft saturation
- Added equal-power dry/wet mixing
- Replaced the global pitch voice with rjlib `e_pitchshift`
- Replaced ARP's ring modulation with repeat-and-pitch sequencing
- Replaced Multi Delay with rjlib's filtered stereo dub delay
- Replaced Micro Loop and Glitch with rjlib chunk repeaters
- Made Reverse use separate left and right rolling memories
- Added reproducible dependency builds and headless load tests
- Fixed slow service shutdowns

## Next hardware session

1. Connect the H1n and confirm it enumerates as a stereo capture device.
2. Record the same dry source and each effect at matched perceived loudness.
3. Check peak, RMS/LUFS, DC offset, clipping, stereo correlation, and noise.
4. Tune input trim, per-engine output trims, feedback limits, and presets by ear.
5. Reduce the 80 ms ALSA buffer in steps while watching for clock drift and
   underruns between USB capture and HDMI playback.

## Remaining engineering work

- Add rendered-audio regression fixtures and threshold checks.
- Persist the selected Clouds playback mode in preset files.
- Give Glitch and ARP explicit rhythmic variant controls instead of parameter
  macros alone.
- Review the phrase looper's overdub gain and stereo record path.
- Add an input calibration screen with peak hold.
- Evaluate a global rjlib plate-reverb option against Clouds' internal reverb.

No parity percentage should be published without controlled listening tests.
