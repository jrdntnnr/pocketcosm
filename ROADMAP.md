# Pocketcosm product roadmap

The project now prioritizes sound quality, stability, usable performance
workflows, and repeatable hardware tests over feature-count comparisons.

## Completed in the July 2026 rebuild

- Pinned and built Mi4Pd `clds~` on the aarch64 Pi 5
- Replaced the homemade Cloud engine with Mutable Instruments Clouds DSP
- Exposed Granular, Stretch, and Spectral Cloud variants
- Preserved stereo input through the main effect path
- Added configurable input trim and explicit hardware-native sample-rate selection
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
- Added all 16 factory presets to rendered regression and matched their
  integrated loudness to a six-LU window with per-preset output trims
- Added six-second 94%-feedback/freeze stability renders and tail-growth checks
- Added estimated 4x inter-sample true-peak checks to the long stability renders
- Added factory-preset value/range coverage and loop-motion continuity checks
- Extended fixed-gain USB-interface input trim to 8x with a 4x UCA222 startup
  setting on the test unit
- Replaced the PLATE label's `rev3~` retuning with rjlib's distinct
  Dattorro-style stereo plate and a click-safe algorithm handoff
- Added isolated room/plate differentiation, stereo, tail, and true-peak
  renders and exercised the plate in high-feedback stability tests
- Extended preset-independent PocketTerm system volume to 4x, moved soft
  peak protection to the true final bus, and configured this unit at 2x
- Added unity/overload output-stage renders with audible-rise, clipping, and
  estimated true-peak assertions
- Isolated effect-preset recall from live loop length, transport modifiers,
  routing, quantization, and monitor state so selecting a preset cannot shorten
  or otherwise rewrite the current phrase
- Reorganized the Perform page into the canonical four banks and 11 named
  effects while retaining compatibility with all existing engine presets
- Validated 60, 40, and 20 ms hardware starts with the USB interface and
  retained 40 ms as the production buffer for additional long-session margin
- Added four-route performance modulation, looping XY gestures, A/B scene
  morphing, CC11 expression assignment, and companion preset persistence

## Next hardware session

1. Connect the selected USB interface and confirm stereo capture enumeration.
2. Record the same dry source and each effect at matched perceived loudness.
3. Reset the Levels peak hold, play the loudest expected source, and set INPUT
   so the display remains in CALIBRATION GOOD without reaching HOT.
4. Check peak, RMS/LUFS, DC offset, clipping, stereo correlation, and noise.
5. Tune input trim, per-engine output trims, feedback limits, and presets by ear.
6. Soak-test the new 40 ms ALSA buffer over a long performance; return to
   80 ms if USB/HDMI clock drift produces crackles.

## Remaining engineering work

- Extend hardware buffer validation from short clean starts to an hours-long
  USB-input/PocketTerm-output clock-drift soak.
- Measure physical round-trip latency rather than relying on configured buffer
  size and clean-start tests.

The long-run harness is now bounded and evidence-producing:
`tests/hardware-clock-soak.sh` requires at least one hour, defaults to two,
captures ALSA stream state before and after, and records short final-bus probes
near the start, midpoint, and end. Each 24-bit stereo probe is checked against
wall-clock duration at the configured hardware rate, while probe-process,
engine, UI, USB/power, memory, thermal, and audio-device failures invalidate
the session. The item remains open until a full run completes on hardware.

Hardware shakedown `20260717-173631` on commit `e19d271` completed 180
seconds with five-second probes at 30, 90, and 155 seconds. All three files
were valid 24-bit stereo at 44.1 kHz; maximum audio-versus-wall duration error
was 9.142 ms and start-to-end error changed by 9.836 ms. Initial and final ALSA
stream snapshots were identical, with no reported USB or audio-device failure.
This validates the harness and bounded recorder path, not the hours-long gate.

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

### Phase 4: calibration and regression (complete)

- [x] Render 48 kHz stereo fixtures for all six base engines
- [x] Extend fixtures to every variant and both looper routes
- [x] Render and safety-check all 16 factory presets
- [x] Measure peak, RMS, DC, clipping, and stereo correlation
- [x] Add stereo channel-separation assertions for PRE/POST loop routes
- [x] Add integrated loudness, six-second feedback/freeze, and tail-growth checks
- [x] Add input/output peak hold and a repeatable USB-input calibration workflow
- [x] Reduce the production hardware buffer from 80 ms to 40 ms after staged trials

### Phase 5: gain range and signal-integrity regression (complete)

- [x] Extend software input trim to 8x for fixed-gain line interfaces
- [x] Set this UCA222 installation to a practical 4x startup gain
- [x] Add estimated 4x inter-sample true-peak checks to stability renders
- [x] Assert factory-preset ranges, engine coverage, modulation, and uniqueness
- [x] Assert that reverse and half-speed loop changes preserve playback phase

### Phase 6: distinct global plate ambience (complete)

- [x] Use rjlib's Dattorro-style stereo plate for the PLATE selection
- [x] Retain the established ROOM, HALL, and SPACE `rev3~` responses
- [x] Crossfade between ambience algorithms over 80 ms at equal power
- [x] Match plate/room fixture loudness and rebalance the affected factory preset
- [x] Assert stereo decorrelation, true peak, differentiation, and tail presence
- [x] Exercise the plate during six-engine high-feedback/freeze stability renders

### Phase 7: protected hardware output gain (complete)

- [x] Keep preset OUTPUT TRIM separate from device SYSTEM VOLUME
- [x] Extend SYSTEM VOLUME to 4x and display it as an explicit multiplier
- [x] Start this PocketTerm at 2x without changing factory preset balances
- [x] Move soft peak protection after output trim, system volume, and fades
- [x] Assert an audible overload-level rise without clipped PCM samples
- [x] Retain factory-preset loudness matching after the final-bus change

### Phase 8: 11-effect behavior rebuild (complete)

#### Phase 8.1: canonical bank presentation (complete)

- [x] Present Micro Loop, Granules, Glitch, and Multi Delay as four banks
- [x] Expose the 11 canonical named effects instead of six implementation modes
- [x] Preserve CHOP, PING, ARP-direction, and Reverse preset compatibility
- [x] Remember the last selected effect in each bank and its edited parameters
- [x] Validate all bank/effect targets and every existing preset mapping

#### Phase 8 completion checklist

- [x] Implement four meaningful variations for each effect
  - [x] Micro Loop: 12 distinct MOSAIC, SEQ, and GLIDE behaviors
  - [x] Granules: 12 HAZE, TUNNEL, and STRUM behaviors
  - [x] Glitch: 12 BLOCKS, INTERRUPT, and ARP behaviors
  - [x] Multi Delay: 8 PATTERN and WARP behaviors
- [x] Keep legacy compatibility behaviors separately defined without allowing
  them to impersonate canonical effect identities
- [x] Build a unified stereo onset/phrase event engine for all four banks
- [x] Add global forward/reverse effect playback
- [x] Standardize Activity, Shape, Repeats, and Subdivision controls
  - [x] Make both XY-pad axes multi-parameter SHAPE and ACTIVITY macros

#### Phase 8.6: unified phrase-event engine (complete)

- [x] Reuse the continuous eight-second stereo memory as a shared event source
- [x] Add two alternating click-safe phrase voices with bounded event stealing
- [x] Combine onset requests with Activity-gated subdivision events
- [x] Feed phrase events into Granules, Glitch/ARP, Multi Delay, and Micro Loop
- [x] Add global FORWARD, REVERSE, ALTERNATE, and RANDOM event directions
- [x] Publish shared duration, age, direction, repeat, and event-count state
- [x] Assert direction order, true stereo, edge continuity, and sustained stability

#### Phase 8.7: canonical identity finalization (complete)

- [x] Make all 11 canonical engine/variant targets exact and unique
- [x] Label CHOP, PING, ARP DOWN/RANDOM, and Reverse states explicitly as legacy
- [x] Preserve all legacy preset values and saved-loop recall without migration
- [x] Keep legacy DSP branches independently audible from their canonical families
- [x] Add rendered numerical distinction checks for every compatibility branch

#### Phase 8.2: Micro Loop variation engine (complete)

- [x] Separate canonical effect identity from its four-way variation state
- [x] Add four large touch targets without reducing the performance controls
- [x] Give all 12 behaviors distinct trigger, fragment, pitch, and repeat logic
- [x] Remember edited controls independently for each Micro Loop variation
- [x] Reset legacy preset recalls to the first variation for deterministic compatibility
- [x] Render and safety-check all 12 behaviors, including output distinction

#### Phase 8.3: Granules variation engine (complete)

- [x] Add four large touch variations to HAZE, TUNNEL, and STRUM
- [x] Give HAZE onset bursts, clocked pulses, and backward memory scanning
- [x] Give TUNNEL descending, resonant, and long-chain scan trajectories
- [x] Give STRUM forward, reverse, alternating, and pseudo-random chains
- [x] Remember edited controls independently for all 12 Granules behaviors
- [x] Preserve first-variation behavior for every legacy Cloud preset
- [x] Render and safety-check all 12 behaviors, including output distinction

#### Phase 8.4: Glitch variation engine (complete)

- [x] Add four large touch variations to BLOCKS, INTERRUPT, and ARP
- [x] Give BLOCKS four trigger grids and fragment-size trajectories
- [x] Give INTERRUPT gated, stuttered, burst, and probabilistic repeats
- [x] Give ARP upward, downward, bouncing, and random pitch paths
- [x] Remember edited controls independently for all 12 Glitch behaviors
- [x] Preserve first-variation behavior for legacy Glitch, CHOP, and ARP presets
- [x] Render and safety-check all 12 behaviors, including output distinction

#### Phase 8.5: Multi Delay variation engine (complete)

- [x] Add four large touch variations to PATTERN and WARP
- [x] Give PATTERN straight, alternating, rotating, and polyrhythmic stereo taps
- [x] Preserve the legacy WARP topology as its deterministic first variation
- [x] Give WARP clocked delay bends, alternating orbits, and drifting motion
- [x] Remember edited controls independently for all 8 Multi Delay behaviors
- [x] Preserve first-variation behavior for legacy Multi Delay, PING, and WARP presets
- [x] Render and safety-check all 8 behaviors, including stereo distinction

### Phase 9: output performance recording (complete)

- [x] Add a large touch-safe RECORD OUTPUT control and elapsed-time/status display
- [x] Capture the exact post-effect, post-monitor, post-master stereo output to WAV
- [x] Create timestamped recordings in a documented user-accessible directory
- [x] Close files safely on stop, app exit, service restart, and storage failure
- [x] Use Pure Data's buffered WAV writer and report creation/free-space errors
- [x] Add exact-bus, 24-bit format, channel separation, and sustained-write tests

### Phase 10: hardware listening and validation (deferred)

- [ ] Confirm stable stereo USB capture and PocketTerm speaker/headphone playback
- [ ] Calibrate input trim, output trim, and system volume from representative sources
- [ ] Record matched dry and processed passes for all 11 canonical effects
- [ ] Listen through all direction modes, phrase densities, loop routes, and monitor mutes
- [ ] Tune effect/preset loudness, event blend, feedback limits, and onset sensitivity by ear
- [ ] Measure physical round-trip latency at the production 40 ms buffer
- [ ] Perform an hours-long USB-input/output clock-drift and recording soak
- [ ] Document the validated interface, sample rate, levels, latency, and known limits

Short-run hardware evidence: controlled session `20260717-171112` on commit
`219c1e2` completed 598 monitored seconds at the production 44.1 kHz / 40 ms
configuration. Across 120 samples it measured 40.3% maximum Pd CPU, 218,896 KB
maximum Pd RSS, 273,008 KB minimum available memory, and 60.6 C maximum CPU
temperature, with no throttle flags, USB/kernel events, or reported audio-device
failure. No source-specific review, output recording, playback confirmation, or
latency measurement occurred, so this is short-run headroom evidence only and
does not close the listening, physical-output, or hours-long drift gates.
The v2 Audio & System screen now restores the repeatable calibration workflow
lost during the UI refactor: a ten-second representative-source peak pass
classifies NO SIGNAL / LOW / GOOD / HOT, targets -12 dBFS within a -18 to -6
dBFS safe window, requires confirmation before applying bounded 0.05x–8x gain,
and atomically journals measured and applied settings. The Phase 10 calibration
item remains open until representative hardware sources are actually measured.

### Phase 11: performance automation and modulation (complete)

- [x] Add four assignable modulation routes with positive or inverted depth
- [x] Add two tempo-synced LFOs, envelope following, and synced random hold
- [x] Target Shape, Activity, Repeats, pitch, feedback, mix, space, tone, grain,
  and memory while retaining bounded parameter ranges
- [x] Record, interpolate, and loop up to 16 seconds of XY-pad movement
- [x] Add A/B capture and continuous scene morphing with click-safe algorithm handoff
- [x] Route MIDI CC11 expression to morph or any available motion destination
- [x] Store routes, clocks, scenes, gestures, and expression assignments with
  each preset in a backward-compatible companion file
- [x] Add headless route, gesture, scene, persistence, and touch-layout tests

### Phase 12: two-layer resampling looper (complete)

- [x] Add a second independent 60-second true-stereo, two-bank phrase looper
- [x] Give each layer record, play, overdub, undo, clear, reverse, half-speed,
  routing, quantization, and automatic bar length
- [x] Add dry-input, processed-return, protected-final-bus, and Layer A record
  sources for Layer B
- [x] Add equal-power A/B crossfade plus independent gain, pan, and mute
- [x] Add one-cycle A-through-effects resampling and A+B-to-B bounce workflows
- [x] Store Layer B audio and controls alongside preset slots in backward-
  compatible companion files
- [x] Render and assert source selection, layer isolation, crossfade, stereo,
  undo, persistence, and bounded print duration

### Phase 13: named sessions and projects (complete)

- [x] Create, rename, duplicate, load, and delete named projects by touch
- [x] Store preset companions, both loop layers, tempo, performance motion,
  gain staging, and MIDI assignments within each project
- [x] Keep paths portable and validate missing, partial, and corrupt projects
- [x] Provide safe import/export archives without rewriting live factory presets

### Phase 14: autosave and crash recovery (complete)

- [x] Atomically journal changed control state and loop references
- [x] Recover the most recent consistent session after power loss or process exit
- [x] Preserve a last-known-good checkpoint when a write is interrupted
- [x] Bound autosave frequency so disk I/O cannot interrupt audio performance

### Phase 15: touchscreen recording library (complete)

- [x] Browse completed output recordings without leaving Pocketcosm
- [x] Preview, stop, rename, and delete recordings with confirmation
- [x] Display duration, date, format, and free storage
- [x] Keep recording and library file operations safe during shutdown

### Phase 16: MIDI learn and expanded mapping (complete)

- [x] Learn CC, note, and pedal assignments from the touchscreen
- [x] Map continuous and momentary controls across effects, motion, layers,
  transport, scenes, output recording, and project actions
- [x] Support polarity, range, pickup, toggle, and momentary behavior
- [x] Persist mappings per project with a recoverable global fallback
- [x] Display incoming MIDI activity and provide conflict/reset controls

No parity percentage should be published without controlled listening tests.

## Ambient master-processor rebuild

Feature breadth is frozen while the sound engine is rebuilt around continuous,
cinematic transformation. Existing looping, projects, recovery, recording, and
MIDI remain available, but do not define completion for these phases.

### Phase 17: multi-voice Ambient Core

- [x] Add a 30–60 second true-stereo rolling reservoir
- [x] Layer six to eight independently enveloped foreground, drifting, and
  sustained voices with 80 ms–6 second fragment times
- [x] Use onset- and energy-aware input capture instead of unconditional replacement
- [x] Route HAZE through the new core while retaining the current WARP processor
- [x] Render the current reference chord followed by at least 60 seconds of autonomous tail

Historical baseline: `tests/rendered-ambient-core.sh` recorded 64.85 seconds from
the old three-second demo source. Its 50–60 second wet-only window measures -49.53 dBFS,
0.29 stereo correlation, and 0.22 similarity to the preceding analysis window,
with no clipping. That render predates the corrected regeneration limiter and
new evolution/topology work, so it no longer closes the current render gate.
The protected writer stops weak regeneration as well as silence from erasing
captured audio, while a short signal-path render verifies every stage from the
PRE-FX input bus to the protected output.
Current ambient render fixtures instead inject a deterministic true-stereo
A2–E3–A3–B3 add9 chord with a bounded three-second envelope through the normal
PRE-FX bus. `tests/ambient_render_fixture.py` rejects the former noise/sine demo
stimulus. The 2026-07-16 BLOOM evidence in
`test-results/renders/21ab38e-20260716-141036` runs 64.9 seconds; its 50–60
second wet-only window measures -59.78 dBFS with 0.07466 stereo correlation,
0.00262 similarity to the preceding late window, and no clipping.
`tests/rendered-ambient-heroes.sh` now defaults to isolated, reduced-priority
execution with explicit per-hero selection, thermal/memory guards, a five-second
cool-down, and persistent commit-tagged evidence. Cross-hero distinction runs
only for an explicitly requested complete set; begin with `bloom` rather than a
five-render batch on the 1 GB Pi.
Reservoir input now combines the sustained energy detector with a retriggerable
1.2-second onset window, retaining the decay after an attack falls back below
the sustained threshold without bypassing CAPTURE or Hold;
`tests/ambient_capture.py` verifies that authority and signal order.
Available scan history now follows time actually written into the protected
reservoir rather than elapsed application time. Voice ages are clamped to that
history while it grows, preventing long-age profiles such as TUNNEL from
requesting unwritten memory and deadlocking before they can establish
regeneration. The current generic Ambient Core regression measures -47.41,
-48.51, and -48.47 dBFS in its 10/30/50-second windows with no clipping.

### Phase 18: protected stereo regeneration and infinite Hold

- [x] Replace the mono global feedback return with cross-coupled stereo regeneration
- [x] Separate processor feedback from ambient REGENERATE
- [x] Put high-pass damping, tone shaping, saturation, and energy control inside the loop
- [x] Make 100% regeneration and latched Hold stable operating states with a panic clear
- [x] Sustain a ten-minute wet-only render without runaway level or stereo collapse

Implementation note: the soak test now records three ten-second windows instead
of a continuous 116 MB WAV, runs without an audio device, and refuses to start
while another Pd process exists. The hardware soak remains deliberately open
after an abrupt Pi reboot during the earlier concurrent-process test.
The Hold runner now also uses reduced priority, start/runtime thermal and memory
guards, persistent commit-tagged logs, and crash-resilient copies of the early
and middle windows as soon as each closes. `tests/ambient_hold_safety.py`
verifies that harness; only a normal exit plus all three analyzed windows can
close the ten-minute gate.
The legacy/WARP path now also returns through a filtered, softly saturated
left/right cross-coupling matrix; `tests/stereo-regeneration.py` verifies that
the old mono return is no longer consumed and that the matrix preserves stereo
independence without adding loop gain.
The Ambient Core limiter now interprets Pd `env~` correctly: 91 is -9 dBFS.
The previous `-9` comparison attenuated almost every regeneration return by
tens of decibels; `tests/ambient_energy.py` locks the corrected unity-below-
threshold transfer curve. All prior ambient renders are therefore historical,
not current stability evidence.
Both saturation stages inside regeneration are normalized to unity small-signal
gain, so they bend peaks without imposing a 10–20% loss on every quiet Hold
pass. The corrected limiter and saturation transfer curves are jointly guarded
by `tests/ambient_energy.py`. Hold now freezes the established reservoir before
weak regeneration can overwrite it, while normal REGENERATE retains a lower
refresh threshold. The completed 2026-07-16 evidence in
`test-results/hold/21ab38e-20260716-142705` measures -29.35 dBFS early, -48.57
dBFS at five minutes, and -44.10 dBFS at ten minutes, with no clipping and
stereo correlations of 0.48654, -0.06872, and 0.18484 respectively.
REGENERATE now spans a curved 5%–99.5% loop gain instead of the former narrow
58%–99.5% interval, giving the XY surface a genuine transition from isolated
returns through connected ambience to near-infinite evolution. Hold remains a
separate 99.9% state. The control-law endpoints and monotonicity share the same
transfer-curve regression test.
The TUNNEL and MOSAIC feedback matrices were reduced from a 1.02 coherent sum
to exactly unity before the protected gain. All four topologies are therefore
contractive even at Hold's 0.999 setting instead of relying on the limiter to
arrest slow growth; `tests/ambient_topology.py` verifies this worst-case bound.

### Phase 19: perceptual evolution

- [x] Add correlated, seeded random walks for scan, duration, pan, diffusion, and pitch
- [x] Give voices independent birth, development, and decay trajectories
- [x] Prefer configurable musical pitch sets over unrestricted random transposition
- [ ] Keep evolving after source silence without exposing a short periodic cycle
- [x] Add EVOLUTION as a semantic macro and persist its deterministic seed

The optional ambient block in `motion-presets.json` preserves the semantic
controls and seed without changing the established 30-value user preset format.
`pt-ambient-arc.pd` adds three shared, seeded trajectories built from
incommensurate multi-minute periods. They continuously reshape scan age, voice
duration, pan, and energy; reseeding now also resets reflected random-walk state
instead of inheriting an unrelated prior trajectory. The control-level bounds,
determinism, seed separation, and absence of a 30–180 second common repeat are
checked by `tests/ambient_scheduler.py`; audible non-repetition remains a
listening/render gate. Scheduler cadence now consumes semantic EVOLUTION
directly, so project, MIDI, motion, and touch changes do not depend on a legacy
Density mirror to reach the engine.

### Phase 20: cinematic regenerative space

- [x] Place stereo diffusion before and inside the regeneration path
- [x] Integrate a long modulated FDN/plate space with frequency-dependent decay
- [x] Add sparse shimmer/downshift injection and attack ducking
- [x] Preserve tails through processor changes and buffered bypass
- [x] Validate mono compatibility, moving stereo energy, and bounded low-frequency buildup

Tail preservation is energy-aware rather than timer-based: changing away from
an Ambient Core hero leaves its DSP running while the measured wet field is
audible, and suspends it only after eight continuous seconds below the tail
threshold. Infinite/Hold remains alive while the hero is selected; changing
away preserves all already-audible voice and space decay without secretly
scheduling the old processor forever. `tests/ambient_tail_gate.py` prevents
regression to either an immediate mute or the former fixed 16-second cutoff.
All level decisions now use linked left/right envelopes rather than a pre-
detection mono sum. Anti-phase or very wide material therefore cannot evade
regeneration limiting, suppress onset/capture, bypass attack ducking, or make an
audible tail appear silent. `tests/stereo_detection.py` guards the wiring and
anti-phase invariant. The current BLOOM reference render reports 3.749 dB mono
loss, 1.476 dB of moving stereo balance, and only 0.00105 of late energy below
120 Hz.

### Phase 21: five hero processors

- [ ] BLOOM: attacks dissolve into swelling harmonic clouds
- [ ] TUNNEL: dark cyclical material becomes an indefinitely evolving drone
- [ ] MOSAIC: recognizable material overlaps at multiple speeds
- [ ] CONSTELLATION: sparse onset fragments drift through a large stereo field
- [ ] WARP: retain and improve the strongest existing pitch/filter delay behavior
- [x] Give each processor a distinct memory/regeneration topology rather than macro-only variants

The four Ambient Core profiles now combine distinct cadence, fragment bounds,
memory-age ranges, musical pitch sets, feedback matrices, filter limits, and
independently modulated left/right long and short regeneration taps. Those tap
times drift on the shared multi-minute arc and remain below the 900 ms topology
memory limit. Pitch injection is also profile-aware: BLOOM rises harmonically,
TUNNEL injects only a restrained downshifted shadow, CONSTELLATION opposes up
and down particles across stereo, and MOSAIC keeps injection low enough to
preserve recognizable material. `tests/ambient_topology.py` and
`tests/ambient_shimmer.py` check those structural identities. The five
sound-character boxes remain open until the profiles pass listening rather
than merely structural distinction.

The corrected 2026-07-16 isolated hero renders are stored at
`test-results/renders/21ab38e-20260716-144706` (BLOOM),
`21ab38e-20260716-145100` (TUNNEL), `21ab38e-20260716-145427` (MOSAIC),
`21ab38e-20260716-145816` (CONSTELLATION), and
`21ab38e-20260716-150355` (WARP). All five pass the automated safety and
cross-hero distinction gates. Profile-aware reservoir protection keeps the
four Ambient Core tails from being overwritten at their different operating
levels. WARP receives a four-times audible-path makeup after, rather than
inside, its legacy regeneration tap; this raises its rendered output by about
12 dB without increasing feedback gain or affecting PATTERN. The eight
Multi Delay variations still pass their rendered safety/distinction test.
WARP develops later than the Ambient Core profiles in the current fixture, so
its attack timing and musical usefulness remain explicit hardware-listening
questions rather than closed automated claims.

The factory-reference path now supplements the generic chord with four
deterministic source-specific fixtures and recalls the exact read-only candidate
rows. It exposed and fixed a TUNNEL startup deadlock caused by requesting more
history than had been written, and a BLOOM configuration that gradually
replaced its chord with high-frequency plate residue. BLOOM now protects its
writer above that floor and uses independently moving, oppositely signed delay
taps whose absolute coefficient sum remains unity. These changes improve the
actual processor behavior; they are not test-only substitutions.

### Phase 22: ambient performance controls

- [x] Center the primary workflow on CAPTURE, TIME, EVOLUTION, REGENERATE,
  SPACE, TONE, and MIX
- [x] Map the XY pad to a dramatic EVOLUTION × REGENERATE performance surface
- [x] Keep advanced routing, motion, and MIDI on secondary pages
- [x] Make wet-only performance, latched Hold, and panic clear immediately accessible
- [x] Keep every primary touchscreen target within the established safe bounds

Every primary control now terminates in the Ambient Core itself rather than
only updating the compatibility engine. In particular, TONE drives separate
smoothed cutoffs for the audible field and its regeneration loop, while
semantic EVOLUTION directly controls scheduler cadence. This integration is
guarded by `tests/ambient_controls.py` in addition to the touchscreen test.

Evidence: `tests/ambient-ui.py` exercises the same 640×480 rectangles and touch
handler used by the device. It verifies semantic faders, the XY surface, Hold,
Capture, Wet Only, Panic, legacy WARP mirroring, and all established safe bounds.

### Phase 23: listening-led factory preset replacement

- [ ] Approve Infinite Glass, Dark Cathedral, Tape Nebula, and Slow Constellation first
- [ ] Expand to 16 presets only after the four reference sounds pass listening
- [ ] Give each preset a documented source type, musical role, and 30–60 second arc
- [ ] Retain WARP quality and keep user presets backward compatible
- [ ] Require hardware listening approval in addition to automated safety measurements

The first four candidates now have source-specific dry/wet audition fixtures,
actual factory-row renders, and explicit 10/30/50-second character reports.
Current evidence is stored under `test-results/factory-renders/` at
`21ab38e-20260716-153315` (Infinite Glass), `21ab38e-20260716-153458` (Dark
Cathedral), `21ab38e-20260716-153620` (Tape Nebula), and
`21ab38e-20260716-153743` (Slow Constellation). All four pass objective safety,
evolution, spatial, character-bound, and cross-reference distinction checks.
They remain candidates until the documented hardware listening protocol passes.
Each candidate now also carries an explicit source, musical role, and four-stage
0–10 / 10–30 / 30–60 / 60+ second listening arc. Reference recall resets a
live timer, and the touchscreen review names the expected milestone at every
point instead of allowing attack-only approval.
The touchscreen now provides a focused Review Selected route with one criterion
at a time, explicit Pass/Needs Work decisions, final-output recording, and
restoration of the pre-audition user slot. Decisions are atomically persisted;
partial reviews, demo-mode passes, and render metrics cannot mark a sound
approved. Every approving criterion must carry provenance from the controlled
hardware launcher, which archives the review snapshot, ALSA stream state,
resource/kernel/application logs, and final-output recordings together.

### Phase 24: function-preserving touchscreen UX/UI refactor

The 640×480 interface must stop presenting every feature at the same visual and
interaction priority. This phase changes navigation, hierarchy, affordances,
and touch ergonomics without removing functions or changing the Pure Data
control protocol, preset format, project format, or audio behavior.

#### Phase 24.1: application shell and navigation

- [x] Replace the five equal global destinations with four performance
  workspaces: PLAY, LOOP, MOTION, and MIX
- [x] Add a persistent compact status header for the current sound, project,
  input/output activity, clipping, Hold/Capture state, and output recording
- [x] Add a full-screen MENU for Library, MIDI, audio/system setup, help, and Exit
- [x] Move Exit out of the permanent performance header and require confirmation
  or a deliberate hold
- [x] Replace numeric page/subpage/modal flags with a route stack that provides
  consistent Back, Cancel, and return-to-performance behavior

#### Phase 24.2: Play and sound selection

- [x] Keep the XY performance surface, TIME, SPACE, TONE, MIX, Hold, Capture,
  Wet Only, and Panic immediately accessible on PLAY
- [x] Replace simultaneous bank/effect/variation rows with a Sounds home that
  separates current-sound editing, global presets, effect construction, and
  references; use Bank → Effect → Behavior only inside the effect builder
- [x] Keep the current sound identity and navigation breadcrumb visible while
  browsing, with one-tap return to PLAY
- [x] Move Grain, Pitch, Pitch Mix, Onset, Texture, Density, reverb style, and
  other detailed controls into a clearly labelled Advanced Sound view
- [x] Replace the generic Advanced Sound parameter grid with distinct editors
  for all 11 canonical effects, omitting controls that do not feed that effect
- [x] Keep demo input, reference audition, tempo subdivision, and MIDI clock
  available without competing with live performance controls

#### Phase 24.3: Loop and unified signal flow

- [x] Make Layer A/B selection, timeline, Record, Play, Overdub, Undo, Reverse,
  FX Route, and Half Speed the primary LOOP workflow
- [x] Put Fade, Clear, quantization, automatic length, and record source in a
  touch-safe contextual layer panel
- [x] Expose FREE/AUTO record length on the primary Loop transport and add a
  reversible SOURCE ONLY monitor solo for clean phrase capture
- [x] Consolidate dry input, FX return, Layer A, Layer B, and master output into
  MIX with understandable gain, pan, mute, route, and monitor state
- [x] Keep input gain, output trim, system volume, bypass, Wet Only, resample,
  bounce, and final-output recording available from MIX or its contextual tools
- [x] Remove button styling from informational or inactive routing labels

#### Phase 24.4: Motion, Library, MIDI, and project tools

- [x] Keep Routes, Gesture, and Scenes together as the creative MOTION workspace
- [x] Move MIDI learn and mapping management to MENU / MIDI instead of treating
  setup as a Motion performance mode
- [x] Group sounds/presets, projects, recordings, and reference sounds under
  MENU / Library with consistent list selection and action sheets
- [x] Preserve all create, load, save, rename, duplicate, import, export,
  preview, refresh, and confirmed-delete operations
- [x] Preserve the touchscreen keyboard while giving it consistent modal Back,
  Cancel, and confirmation behavior

#### Phase 24.5: visual system, touch ergonomics, and verification

- [x] Use distinct visual components for actions, selections, sliders, status,
  navigation, and destructive controls instead of rendering all as lamps
- [x] Reserve red for recording, faults, and destructive actions; reserve bank
  colors for sound identity; never rely on color alone for state
- [x] Use at least 52 px regular touch targets and 60–72 px primary transport
  targets on the physical PocketTerm display, with readable critical labels
- [x] Make one control definition own both rendering and hit testing so visible
  controls and touch activation cannot diverge
- [x] Add headless screenshots for every route, automated target-size/overlap
  audits, navigation-state tests, and touch tests for every preserved operation
- [ ] Verify on-device that common performance tasks require fewer decisions and
  no more taps than the old UI, except deliberate access to advanced/setup tools
- [ ] Complete a real-device touch and readability session before declaring the
  refactor finished

Phase 24 is complete only when every existing UI operation has an explicit new
location, the old state/protocol compatibility tests still pass, all new route
and touch tests pass, and the redesigned screens have been exercised on the
PocketTerm touchscreen. A cosmetic reskin or bounds-only test does not close
this phase.

Software evidence now covers all 31 v2 routes, the shared 52 px touch minimum,
route ancestry, every migrated operation family, and the retained project,
recording, MIDI, motion, recovery, layer, bank, and ambient UI compatibility
tests. Blank-area touches are also isolated from the compatibility-only legacy
pages, so hidden controls cannot receive v2 input. Real-device approval remains
open; hardware cooling is explicitly outside this UX phase's scope.

### Rebuild completion gates

- [ ] A note or chord produces at least one minute of audible non-obvious evolution
- [ ] Infinite mode remains stable and musically active for ten minutes
- [ ] Wet-only output functions as an instrument rather than decorated dry audio
- [ ] Stereo motion remains independent without destructive mono collapse
- [ ] New input integrates without abruptly erasing the established atmosphere
- [ ] Production buffering runs without dropouts and with measured CPU headroom
- [ ] No phase is called sonically complete from waveform metrics alone

Hardware evidence is gathered with `tests/ambient-hardware-session.sh`. The
wrapper uses the production launcher and shared engine lock, rejects current
USB power/undervoltage events, records persistent application/kernel/resource
logs, enforces exactly one Pd process, and stops early on active throttling,
80 C CPU temperature, or critically low available memory. It is a safety
harness, not evidence that the listening gates have passed.

ALSA capture enumeration is shared by the production and controlled launchers
and parses the explicit `card N:` / `device N:` markers rather than unstable
space-delimited fields. The controlled session uses Bash `pipefail`, so a
failed preflight cannot be masked by evidence logging and can never create
hardware-review provenance. Approval sessions also reject uncommitted engine or
harness changes while explicitly allowing the user's mutable `presets.txt`, so
the archived commit identifies the code that was actually heard. The monitor
tracks the UI and Pd engine independently, distinguishes a clean UI exit from
an engine failure, and archives kernel, review, recording, and status evidence
even when a session ends early.

The last successful enumeration identified the Sonicake Pocket Master as
true-stereo 16-bit capture/playback at its sole advertised rate of 44.1 kHz;
the local `config.env` correctly selects 44.1 kHz and a 40 ms Pd buffer. The
controlled launcher now revalidates a real stereo capture stream on every
session and refuses to create approval provenance when no capture interface is
present. Offline regression fixtures remain 48 kHz by design. Playback routing,
levels, latency, and long-session stability remain unapproved hardware gates.
