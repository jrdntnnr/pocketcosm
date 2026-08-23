# Pocketcosm

A lightweight Pure Data granular memory effect for PocketTerm35 / Raspberry Pi 5,
with a dedicated native Pygame touchscreen interface.

Current implementation work is split between the broad [project roadmap](ROADMAP.md)
and the focused [effect-depth roadmap](EFFECT-DEPTH-ROADMAP.md).

## Requirements

- Raspberry Pi OS or Debian on a Raspberry Pi 5
- Pure Data 0.55 or newer
- Python 3 and Pygame 2
- ALSA output
- CMake, a C++ compiler, and Pure Data development headers
- Optional class-compliant USB audio interface for live input

The touchscreen interface uses a 1970s instrument-panel visual design. The
required fonts (Paytone One, Saira Semi Condensed, Share Tech Mono) are bundled
in `fonts/` and loaded relative to the app; no system font install is needed.

## Installation

Clone the project and its pinned DSP dependencies to `/home/pi/pocketcosm`,
then build the Mutable Instruments Clouds external:

```sh
git clone --recursive <repository-url> /home/pi/pocketcosm
cd /home/pi/pocketcosm
sudo apt-get install cmake build-essential puredata-dev
./build-dsp.sh
```

Then install the included user service and desktop launcher:

```sh
mkdir -p ~/.config/systemd/user ~/Desktop
cp deploy/pocketcosm.service ~/.config/systemd/user/
cp deploy/Pocketcosm.desktop ~/Desktop/
chmod +x launch-pocketcosm.sh restore-desktop-audio.sh toggle-pocketcosm.sh \
  ~/Desktop/Pocketcosm.desktop
systemctl --user daemon-reload
```

The supplied service and patches currently target the PocketTerm user and path
`/home/pi/pocketcosm`.

Optional audio and MIDI device overrides can be placed in `config.env`; start
from `config.env.example`. When a USB capture device is found, Demo input is
disabled automatically.

Interface:

- Play: four effect banks—Micro Loop, Granules, Glitch, and Multi Delay—
  retain the existing 11-slot compatibility map. The ambient hero processors
  are BLOOM, TUNNEL, MOSAIC, CONSTELLATION, and WARP. For those sounds, the
  large XY surface is EVOLUTION × REGENERATE and the adjacent controls are
  TIME, SPACE, TONE, and MIX. HOLD latches the evolving field, CAPTURE locks or
  opens the reservoir, WET ONLY removes both direct monitor paths, and PANIC
  clears protected regeneration. Bypass is under Mix / Master and Menu / Audio
  & System so Play remains focused on shaping the ambient output. TONE shapes
  both the audible field and the spectrum retained by its regeneration loop.
- Micro Loop exposes GRID, SKIP, BURST, and SPARSE behaviours for SEQ, plus
  RISE, FALL, PENDULUM, and SCATTER for GLIDE. These change fragment triggers,
  duration, pitch path, and repeat topology. MOSAIC's SHARDS, OCTAVES, FIFTHS,
  and DRIFT now alter the active Ambient Core's event cadence, particle life,
  envelopes, width, diffusion, harmonic injection, and regeneration taps.
- Granules exposes four **Behaviours** per effect: MIST, BLOOM, PULSE, and
  BACKWASH for BLOOM; DRONE, DESCEND, RESONATE, and INFINITE for TUNNEL; and
  FORWARD, REVERSE, ALTERNATE, and RANDOM for CONSTELLATION. In addition to
  distinct starting values, Behaviour now reaches the protected core's live
  scheduler, voice envelope, pitch injection, diffusion, and feedback-tap
  topology; it is no longer routed only to a muted compatibility processor.
  BLOOM's Hero editor adds a stored -12 to +12 semitone harmonic interval;
  BACKWASH reverses that interval, while MIST, BLOOM, and PULSE use distinctly
  diffuse, swelling, and short high-energy reservoir-voice topologies.
  TUNNEL's Hero editor separates cycle period and depth, adds bipolar scan
  direction, a downward interval, and bounded moving resonance. DRONE,
  DESCEND, RESONATE, and INFINITE apply those controls through different read,
  pitch, and feedback paths rather than acting as parameter labels alone.
  CONSTELLATION's Hero editor adds an independent particle-rate multiplier and
  Random reverse probability. FORWARD, REVERSE, ALTERNATE, and RANDOM now set
  signed, history-bounded reservoir playback direction per particle; they no
  longer share a forward-only voice path.
  MOSAIC's Hero editor separates Fragment Size, Position Jitter, and Reverse
  Chance from Memory and Evolution. A safe minimum scan drift prevents static
  regenerative buildup, short fragments receive bounded energy compensation,
  and SHARDS/OCTAVES/FIFTHS/DRIFT choose different harmonic pairs as well as
  scheduler and feedback motion.
- Glitch effects expose four variations each: QUARTERS, SYNCOPATE, TUMBLE, and
  FRACTURE for BLOCKS; GATE, STUTTER, BURST, and CHANCE for INTERRUPT; and
  UPWARD, DOWNWARD, BOUNCE, and RANDOM for ARP. These change trigger masks,
  fragment-size trajectories, repeat counts, probability, and pitch paths.
- Multi Delay exposes STRAIGHT, PINGPONG, CASCADE, and POLY for PATTERN, plus
  CLASSIC, BEND, ORBIT, and MELT for WARP. PATTERN rearranges or rotates stereo
  beat divisions; WARP adds clocked delay-time bends and resonant filter motion.
- The ambient core uses a protected 60-second true-stereo reservoir and eight
  independently enveloped voices. Energy-aware writing prevents silence from
  erasing captured material, while each detected onset opens a retriggerable
  1.2-second window that keeps the attack and its decay together. Seeded
  correlated walks move scan, duration, pan,
  diffusion, pitch set, and voice life. Three shared incommensurate multi-minute
  trajectories create a slower deterministic arc across those walks; stereo
  diffusion, sparse up/down pitch injection, ducked plate space, and
  topology-specific regeneration occur inside the loop.
- Regeneration remains at unity below −9 dBFS and is smoothly reduced only
  above that threshold; the limiter uses Pure Data `env~`'s 0–100 dB scale.
  Soft saturation is normalized at low level so quiet Hold passes are not
  progressively attenuated while peaks still bend safely.
- REGENERATE follows a curved 5%–99.5% range, moving from isolated returns to
  near-infinite continuity; Hold is a separate protected 99.9% state.
  Every hero feedback matrix is unity-sum or lower before that gain, so Hold is
  mathematically contractive even if all direct and delayed paths align.
- Changing processors no longer starts a fixed tail-kill timer. The Ambient
  Core remains active while its measured field is audible and sleeps only
  after eight continuous seconds of silence; PANIC remains the explicit way to
  clear an infinite field.
- Capture, onset, ducking, regeneration limiting, and tail activity use linked
  per-channel envelopes, so wide or anti-phase input cannot disappear inside a
  mono control detector.
- BLOOM favors harmonic swells, TUNNEL uses a dark long-cycle return, MOSAIC
  overlaps recognizable material at several speeds, and CONSTELLATION leaves
  sparse attacks in a large field. WARP retains the established pitch/filter
  delay processor, with semantic controls mirrored to its legacy parameters
  and a filtered, saturated true-stereo regeneration return. Each Ambient Core
  hero also has independently drifting left/right long and short regeneration
  taps rather than sharing one fixed delay layout. BLOOM injects upward
  harmonics, TUNNEL stays downshifted, CONSTELLATION spreads opposing octave
  particles, and MOSAIC keeps pitch injection deliberately restrained.
- Loop: two independent true-stereo phrase layers with record, play, overdub,
  undo, reverse, pre/post routing, half-speed, fade, quantization, and
  hold-to-clear. The main Loop page always shows FREE or automatic bar length;
  SOURCE ONLY temporarily solos the dry input for clean loop capture, then
  restores the previous monitor mix. Mix adds equal-power A/B crossfade, independent gain/pan/mute,
  A-through-effects resampling, A+B bounce, and final-output recording. Loop /
  More retains quick access to layer tools and output recording. Menu / Library
  / Recordings opens the completed-WAV browser with metadata, protected preview,
  touch rename, paging, and confirmed delete-to-trash.
- Sounds & Presets: tap the current sound on Play, or open Menu / Library /
  Sounds & Presets. The Sounds home keeps four different jobs separate: edit
  the current sound, recall one of 16 complete presets, build from an effect,
  or audition read-only references. A preset is not subordinate to the effect
  currently shown in the browser: every slot recalls its own effect, behavior,
  detailed parameters, and companion performance state.
  To edit a preset, recall its slot, tap **Advanced Sound**, change the visible
  parameters, then tap **Save Slot** in the editor. **Save Current** on the
  preset list performs the same overwrite of the active slot. To change the
  slot's effect itself, use **Choose Effect**, select Bank → Effect → Behavior,
  edit the resulting sound, and save it to the active slot.
  Advanced Sound separates parameters into touch-safe **Core**, **Rhythm**,
  **Character**, and **Output** pages; groups unused by the current processor
  are marked instead of being filled with generic controls. The editor changes with the recalled effect:
  BLOOM, TUNNEL, CONSTELLATION, and MOSAIC expose their semantic Memory,
  Evolution, and Regenerate controls plus voice count, particle life,
  attack/release, stereo width, diffusion, and regeneration damping. Capture
  Policy selects **Always** (the legacy energy/onset union), **Onset**,
  **Manual** (controlled by the Play-page Capture amount), or **Hold Existing**
  (no new source writes). A dedicated **Pitch** page selects Octaves, Fifth
  Field, Fourths, Upward, or Downward material; Pitch Chance controls how many
  particles are shifted, Harmonic Level controls the stereo injection, and
  Pitch Range safely limits both paths to Unison, Fifth, or Octave. BLOCKS
  exposes Block Size, Activity, Trigger, and Repeats;
  ARP exposes note length, independent gate, tempo, pattern length, swing,
  root pitch, scale, octave range, direction, activity, repeats, and its own
  voice blend. Tap **Build ARP** for the 16-step pattern editor: each step has
  note slot, on/off, probability, accent, and ratchet controls. The builder
  also edits four-to-eight User chord offsets, sequence reset, deterministic
  random seed, and optional reset-on-attack. WARP exposes rate, regeneration,
  filter, event age, and bend shape. Shared controls appear only where they
  actually feed that effect's signal or event path.
  If a phrase loop exists, SAVE also writes its true-stereo
  audio and restores it with that preset. Recalling a slot with no saved loop,
  or whose loop file is unavailable, leaves the current phrase playing at its
  full recorded length and preserves routing, reverse, half-speed, quantize,
  bar length, and direct-monitor choices. The selected slot's name and recalled
  effect identity remain visible so its intended character is not represented
  by a number alone.
- Menu / Library / Reference Sounds exposes the four pending ambient
  listening candidates without replacing `presets.txt`, user loop audio, or
  motion companions. Tap a named reference to audition it; the bank remains
  read-only. Review Selected opens a one-question-at-a-time listening workflow,
  can record final-output evidence, and restores the pre-audition user slot.
  Each candidate supplies its intended source and role plus a live 0–10,
  10–30, 30–60, and 60+ second milestone, so attack, development, evolution,
  and afterglow are judged as one arc rather than from a short first impression.
- Menu / Library / Projects contains named sessions that capture control state, tempo,
  motion, preset companion files, all preset-loop assets, and both active loop
  layers. The touchscreen browser supports New, Load, Save, Rename, Duplicate,
  Export, Import, and two-tap Delete-to-trash without rewriting `presets.txt`.
- Motion has three touch views for assignable ROUTES, recorded XY GESTURES, and
  A/B SCENES. Four routes can use either tempo-synced LFO,
  input-envelope following, or random sample-and-hold to move Evolution,
  Regenerate, Time, pitch, feedback, mix, space, tone, grain, or memory. Gesture paths
  loop automatically, while scenes continuously morph controls and use the
  click-safe transition envelope when their effect algorithms differ. Menu /
  MIDI learns CCs, notes, and pedals with pickup, range, inversion,
  toggle/momentary modes, activity display, and conflict handling.
- Mix shows dry input, FX return, both loop layers, and master output together,
  with direct monitor/mute controls and per-channel detail pages. Menu / Audio
  & System provides true-stereo meters with peak hold, input gain, output trim,
  final system volume, SOURCE/LOOP monitor mutes, master mute, and buffered
  bypass. Tap the meter panel to reset held peaks. Muting SOURCE or LOOP removes
  only its direct monitor path; it can still feed the active effect for
  wet-output-only monitoring.
- Tap Play, Loop, Motion, or Mix in the footer, or press Tab, to change workspaces
- Open Menu / Exit and confirm to close Pocketcosm safely
- Press F10 to close Pocketcosm
- Press F8 to cycle global phrase-event direction
- Press F9 to start or stop final stereo output recording

Controls:

- Space: hold/release the current effect texture
- 1: demo generator on/off
- 2 / 3 / 4 / 5: Micro Loop / Granules / Glitch / Multi Delay banks
- T: tap tempo
- Q / W: short or long grains
- A / S: lower or higher wet mix
- Z / X: lower or higher feedback
- C / V: lower or higher reverb space
- F / G: darker or brighter tone
- R / O / P: record / overdub / play
- U / Y / Backspace: undo / reverse / clear
- L: switch looper recording between pre- and post-effects
- 6 / 7 / 8 / 9: recall presets
- 0: save the selected preset
- B / N: octave down / up pitch voice
- D / E: lower / higher rhythmic density
- I / K: lower / higher onset sensitivity
- F8: cycle FORWARD, REVERSE, ALTERNATE, and RANDOM phrase playback
- F9: start / stop final 24-bit stereo output recording

Banks and effects:

- Micro Loop: pitched MOSAIC fragments, rearranged SEQ rhythms, and GLIDE runs
- Granules: onset-driven HAZE attack clouds, TUNNEL drone cycles, and STRUM
  replay chains, built on Mutable Instruments Clouds DSP
- Glitch: BLOCKS, probabilistic INTERRUPT, and repeat-and-pitch ARP sequences
- Multi Delay: rhythmic PATTERN and resonant/pitch-shifted WARP tap topologies

The completed bank refactor gives all 11 canonical effects exact identities.
Existing CHOP, PING, ARP-direction, and Reverse preset states remain recallable
with their original DSP and saved loops, but are explicitly labelled LEGACY
instead of silently impersonating INTERRUPT, PATTERN, or canonical ARP.

The Cloud engine uses the original open-source Mutable Instruments Clouds DSP
for stereo granular processing, freeze, pitch, feedback, diffusion, and
reverb. Density controls event activity/chain length and Texture controls
position drift and ordering in its onset-driven behaviors. Reverse retains an
always-listening eight-second stereo memory. The
separate phrase looper is optional. Rhythmic effects share one
tempo/subdivision clock so changing engines does not restart their phase.
HOLD uses Clouds' native freeze in Cloud mode and a sustained micro-sampler in
the other engines. Preset and engine-macro changes use a short output safety
crossfade. Phrase-loop reverse and half-speed changes retain the current
reader phase and use a separate short transition envelope, so they do not
restart or invalidate the phrase.

The ambience selector uses the established `rev3~` network for ROOM, HALL,
and SPACE. PLATE switches to rjlib's Dattorro-style stereo plate with an
80 ms equal-power handoff, so changing algorithms does not hard-cut the wet
return. SPACE remains the wet ambience amount for either algorithm.

The PocketTerm playback endpoint exposes no hardware mixer, so SYSTEM VOLUME
is Pocketcosm's final protected software volume while the app owns ALSA. It
now reaches 4x, is independent of preset OUTPUT TRIM, and starts at 2x on this
unit. A final soft ceiling is applied after every gain and transition stage so
the additional level cannot create full-scale PCM clipping. A
class-compliant USB audio interface is detected automatically at launch and
used for true-stereo input; otherwise enable DEMO. Input gain, output trim,
startup system volume, sample rate, and audio buffering can be set in
`config.env`; see `config.env.example`. The USB-input/PocketTerm combination
is now configured at a validated 40 ms Pd buffer, down from the original 80
ms; use 80 ms as the fallback if a long session develops crackles.

For clock-drift qualification, `tests/hardware-clock-soak.sh` runs the committed
production build for two hours by default (one hour minimum). It captures ALSA
stream state at both ends and writes only three bounded 24-bit final-bus probes
near the start, midpoint, and end. Probe frame counts are compared with wall
time, while the normal resource, USB, power, UI, Pd, and audio-error guards stay
active; this avoids a multi-gigabyte continuous test recording.

Menu / Audio & System provides a repeatable input calibration pass: tap the
meter strip, play the loudest representative source for ten seconds, and the
screen reports NO SIGNAL, LOW, GOOD, or HOT. LOW/HOT results calculate a
bounded correction toward -12 dBFS but require a second tap before changing
INPUT GAIN; applied and unapplied measurements are atomically recorded under
`~/.local/share/pocketcosm/calibration.json`.

The currently connected Sonicake Pocket Master advertises stereo 16-bit
capture and playback at 44.1 kHz only, so this unit's local `config.env` uses
44.1 kHz. The automated offline audio fixtures remain 48 kHz; that render rate
must not be copied over a hardware interface's native-rate requirement.

The UCA222/PCM2902 exposes fixed-gain line capture and no ALSA capture mixer.
Use Pocketcosm INPUT GAIN for software trim: the tested source measured
−14.4 dBFS raw, but required more perceived level through the effects, so the
control now reaches 8× and the UCA222 starts locally at 4×. Use the Audio & System peak
hold to reduce gain if it reports HOT. Software gain can compensate for a
quiet line source, but a microphone, passive guitar, or other high-impedance
source still needs an appropriate preamp or DI to avoid excess noise and
impedance-related tone loss.

## DSP dependencies

- `Mi4Pd/clds~`: Pure Data wrapper around the MIT-licensed Mutable Instruments
  Clouds DSP. Built locally for the PocketTerm's aarch64 Pi 5.
- `rjlib`: portable Pure Data effects library. Pocketcosm uses its stereo
  pitch-shifting building blocks and Dattorro-style plate reverb.

Both dependencies are pinned as Git submodules. Run `git submodule update
--init --recursive` followed by `./build-dsp.sh` after a fresh checkout.

Run the non-hardware regression checks with:

```sh
./tests/check.sh
```

The suite renders every base engine, all 18 legacy engine variants, all 12
Micro Loop behaviors, all 12 Granules behaviors, all 12 Glitch behaviors, all
8 Multi Delay behaviors, all 16 factory presets, both
looper routes, and six-second high-feedback/freeze runs. It checks PCM safety,
output distinction, stereo correlation, DC, peak/RMS, BS.1770-style integrated
loudness, tail growth, and preset loudness spread. Factory preset output trims
are matched to a six-LU window while retaining headroom for sparse textures.

Phrase looper:

- Two independent layers of up to 60 seconds each
- True-stereo PRE/POST-FX recording and playback with two undo banks per layer
- Independent record, overdub, play, undo, reverse, half-speed, fade,
  quantization, automatic bar length, and clear
- FREE/AUTO length is visible beside the transport; SOURCE ONLY is a temporary
  dry-input monitor solo and does not change the selected PRE/POST record route
- Layer B can record INPUT, FX RETURN, the protected FINAL BUS, or raw LAYER A
- Mix provides equal-power A/B crossfade, per-layer gain/pan/mute,
  one-cycle A-through-FX resampling, and A+B-to-B bounce
- PRE FX records the input and feeds loop playback through the active engine;
  POST FX records the effected signal and plays that printed result directly
- Preset SAVE stores the active loop as a stereo WAV in `loops/`; recall
  restores its audio, length, play state, routing, reverse/half-speed state,
  quantization, monitor routing, and output trim. Empty slots preserve the
  active phrase, and a saved phrase replaces it only after its WAV loads
  successfully
- Layer B uses `loops/slot-N-layer2.wav`; its controls are stored in the
  backward-compatible `layer-presets.json` companion without changing the
  established factory preset format
- PRE-FX direct loop monitoring follows EFFECT FOCUS, so the processed loop is
  dominant by default; POST-FX loops remain full-level because they are
  already printed effects

Output recording:

- RECORD FINAL OUTPUT under Mix / Master, or RECORD OUTPUT under Loop / More,
  records the exact final stereo speaker bus after
  effects, monitor routing, output trim, system volume, transition fades, and
  the protected output ceiling
- Files are 24-bit WAVs named `pocketcosm-YYYYMMDD-HHMMSS.wav` under
  `~/Music/Pocketcosm/`; set `POCKETCOSM_RECORDING_DIR` in `config.env` to use
  another path without spaces
- The header and button show elapsed recording time. Recording is stopped and
  the WAV header is closed before normal app exit or service restart
- Recording refuses to start below 64 MiB free and stops below 32 MiB, if the
  storage disappears, or if Pure Data fails to create the file
- Menu / Library / Recordings lists valid WAVs newest-first with duration, date,
  bit depth, channel count, and free storage. PREVIEW passes stereo audio
  through Pocketcosm's normal output trim, system volume, and protection path.
- RENAME uses the on-screen keyboard. DELETE requires a second tap and moves
  the file into `.trash`; rename/delete remain locked while REC OUTPUT is
  writing, and previews stop safely before app shutdown or file operations.

Performance motion:

- ROUTES provides four independent source/destination/depth assignments. Tap a
  source or destination to cycle it, drag DEPTH left for inverted movement or
  right for positive movement, and tap the three clock buttons to change LFO
  and random divisions. Ambient routes include particle life, envelopes,
  width, diffusion, damping, pitch probability, and harmonic level.
- On GESTURE, tap ARM RECORD and draw either on its large pad or return to the
  Play XY pad. Lifting the finger closes and immediately loops up to 16
  seconds of interpolated Evolution/Regenerate movement. PLAY pauses or resumes it;
  RESTART resets its phase.
- On SCENES, set up a sound and CAPTURE A, set up a second sound and CAPTURE B,
  then drag SCENE MORPH. Parameters interpolate continuously; differing effect
  algorithms switch at the center through the existing safety transition.
- Tap EXPRESSION to cycle CC11 assignment between OFF, scene MORPH, and every
  modulation destination.
- SAVE stores routes, clocks, scenes, gesture data, expression assignment,
  ambient controls, deterministic evolution seed, and playback state beside
  the selected preset in `motion-presets.json`. LOAD and
  preset recall restore the companion state without changing the established
  30-value `presets.txt` format.

Projects:

- Open Menu / Library / Projects. NEW and RENAME use the built-in touch keyboard;
  LOAD restores the selected session and SAVE updates it.
- Each project is a portable directory under `/home/pi/pocketcosm/projects/`
  with versioned JSON, relative asset paths, companion files, preset loops,
  and `audio/layer-a.wav` plus `audio/layer-b.wav` for the current live layers.
- EXPORT writes a `.pcosm` archive to `~/Music/Pocketcosm/Projects/`; IMPORT
  safely loads the newest archive in that directory and rejects path traversal.
- DELETE requires a second tap and moves the project into recoverable `.trash`
  storage. Missing active-layer audio is treated as an empty layer; corrupt
  projects are excluded from the browser instead of partially loading.

Autosave and recovery:

- Control, tempo, gain, layer-routing, active-project, and performance-motion
  state is checksummed and atomically journaled after one idle second, with a
  minimum five-second write interval.
- Current A/B loop audio is checkpointed separately and rate-limited; stopping
  a recording or overdub requests an urgent checkpoint without allowing writes
  more often than every two seconds.
- `recovery/autosave.json` and `autosave.previous.json` retain two validated
  generations. Loop WAVs likewise retain a previous known-good generation
  before Pure Data rewrites them.
- Pocketcosm automatically resumes the latest valid session after a clean exit
  and identifies an interrupted-session recovery after a crash or power loss.
  Corrupt/truncated current files fall back to the previous checksum-valid
  state and WAV generation.

MIDI:

- Open Menu / MIDI, select a destination, tap LEARN, then move a CC/pedal or
  press a note. Continuous destinations support absolute or jump-free pickup,
  three ranges, and inversion; switches support toggle or momentary behavior.
- Destinations cover effect controls, gains, layer mixer/transport, scene
  morph/capture, final output recording, and project save/load.
- Tap the status strip to advance through destination pages. CLEAR removes the
  selected assignment; RESOLVE appears when controls share the same event and
  keeps the currently selected assignment.
- Mappings follow named projects. Sessions without a MIDI companion use the
  recoverable global mapping file instead.
- With no custom mappings, the original controls remain active: CC 1 mix,
  2 feedback, 3 grain, 4 space, 5 tone, 6 density, 7 pitch, 8 pitch mix; CC 11
  expression; notes 36-40 record, play, freeze, overdub, and undo; program
  changes 0-3 select modes and 4-7 recall presets.
- MIDI clock continues to set tempo.
- Incoming MIDI is echoed to the MIDI output (Thru)

Launch or stop the app with the `Pocketcosm` desktop icon, or run:

```sh
/home/pi/pocketcosm/toggle-pocketcosm.sh
```

Stopping Pocketcosm restores the normal PipeWire desktop audio services.
