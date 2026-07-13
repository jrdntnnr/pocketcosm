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
- Added a shared 16-step tempo/subdivision pattern clock
- Replaced Glitch and ARP parameter-only variants with real rhythmic patterns
- Added MOSAIC/SEQ/GLIDE behavior to Micro Loop and distinct Multi Delay taps
- Made Hold capture and sustain non-Cloud engines as well as Clouds
- Routed PRE FX phrase loops through the active engine
- Added separate source/loop monitor mutes and gain staging controls
- Converted phrase-loop recording, overdubbing, playback, and undo to true stereo
- Added adjustable pitch-LFO depth/rate with touch controls and preset storage
- Replaced the Cloud parameter variants with onset-driven HAZE, TUNNEL, and
  STRUM performance behaviors
- Made empty or failed preset-loop recalls preserve the active phrase
- Added true-stereo input/output meters with resettable peak hold
- Added offline 48 kHz stereo renders and safety measurements for all six
  base engines
- Added phase-preserving loop-motion and preset-state transition envelopes
- Made all 18 engine variants part of rendered-audio regression coverage
- Added PRE/POST-FX looper route renders with stereo-correlation assertions

## Next hardware session

1. Connect the H1n and confirm it enumerates as a stereo capture device.
2. Record the same dry source and each effect at matched perceived loudness.
3. Reset the Levels peak hold, play the loudest expected source, and set INPUT
   so the display remains in CALIBRATION GOOD without reaching HOT.
4. Check peak, RMS/LUFS, DC offset, clipping, stereo correlation, and noise.
5. Tune input trim, per-engine output trims, feedback limits, and presets by ear.
6. Reduce the 80 ms ALSA buffer in steps while watching for clock drift and
   underruns between USB capture and HDMI playback.

## Remaining engineering work

- Add rendered stereo fixtures that verify looper channel separation and
  preset modulation values in CI.
- Extend rendered-audio fixtures from each base engine to every variant,
  looper route, and representative preset.
- Add LUFS and long feedback-run thresholds to the existing peak, RMS, DC,
  clipping, and stereo-correlation checks.
- Evaluate a global rjlib plate-reverb option against Clouds' internal reverb.

## Performance workflow roadmap

Pocketcosm is an effect instrument/pedal, not a dry signal with decorative
processing. The final bus, presets, and looper should therefore make the
transformed return dominant by default while retaining deliberate dry-input,
direct-loop, and true-bypass controls.

### Phase 1: quantized phrase looping (complete)

- [x] FREE, BEAT, and BAR boundaries for record, stop, and overdub
- [x] Optional automatic 1, 2, 4, or 8-bar recording lengths
- [x] Keep reverse and half-speed transitions phase-aligned and click-safe
- [x] Show armed state and clock position clearly on the Loop page

### Phase 2: loops stored with presets (complete)

- [x] Save the active stereo loop alongside each of the 16 preset slots
- [x] Restore loop audio, length, routing, tempo, and modulation on recall
- [x] Validate missing/corrupt loop files without breaking preset recall
- [x] Ramp the final bus around synchronous disk reads and writes

### Phase 3: onset-driven Granules (complete)

- [x] HAZE-style evolving clouds built from recent attacks
- [x] TUNNEL-style cyclical drone fragments
- [x] STRUM-style chains that rhythmically replay recent note onsets
- [x] Map Density to event activity and Texture to ordering/variation

### Phase 4: calibration and regression

- [x] Render 48 kHz stereo fixtures for all six base engines
- [x] Extend fixtures to every variant and both looper routes
- [ ] Add representative full-preset fixtures
- [x] Measure peak, RMS, DC, clipping, and stereo correlation
- [x] Add stereo channel-separation assertions for PRE/POST loop routes
- [ ] Add LUFS and long feedback stability runs
- [x] Add input/output peak hold and a repeatable H1n calibration workflow
- [ ] Reduce the 80 ms hardware buffer after underrun and drift testing

No parity percentage should be published without controlled listening tests.
