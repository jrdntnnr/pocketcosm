# Pocketcosm Effect Depth Roadmap

Status: active implementation, 2026-07-20

This roadmap covers the musical depth of Pocketcosm's processors. It is
separate from `ROADMAP.md`, which remains the source for hardware validation,
reliability, broad UX, and Microcosm-parity gates.

The objective is not to fill the touchscreen with knobs. Each effect should
have a small performance surface, a truthful Core editor, and optional Rhythm
and Character pages for deeper construction. No existing effect, legacy
preset, looper function, or performance control should be removed.

## Audit summary

Pocketcosm presents 11 canonical effects in four banks, but most of them share
15 legacy continuous state keys. The labels in Advanced Sound are specific;
the underlying parameter model usually is not. Fixed four-way Behaviours add
useful variety, but many musical decisions remain compiled into Pd expressions
and cannot be edited or stored independently.

| Effect | What is genuinely controllable now | Important missing depth |
| --- | --- | --- |
| MOSAIC | memory/fragment proxy, evolution/overlap proxy, regeneration, capture sensitivity, space, tone | Ambient-core behaviours, fragment position and jitter, pitch set, voice count/overlap, stereo spread, reverse chance, repeat decay |
| SEQ | step length, tempo/sync, transpose, activity, repeats, trigger, shared tone/space | Editable steps, pattern length, per-step pitch/on/off/probability, ratchets, direction, swing, reset |
| GLIDE | window, tempo/sync, base pitch, motion, trails, trigger, shared tone/space | Glide range, rate, direction, curve, quantization, overlap/crossfade, stereo phase, random deviation |
| BLOOM | memory, evolution, regenerate, capture sensitivity, space, brightness, wet mix | Behaviour-specific ambient topology, harmonic interval/mix, swell attack/release, diffusion, voice density, stereo width, feedback damping |
| TUNNEL | cycle-depth proxy, drift, sustain, capture sensitivity, chamber, filter, wet mix | Cycle period/depth separation, scan direction, downward interval/mix, resonance, feedback damping, stereo motion, attack/release |
| CONSTELLATION | memory range, movement, tail, attack sensitivity, field size, tone, wet mix | Particle rate and life, voice count, pitch set/range, direction probability, pan spread, diffusion, attack/release |
| BLOCKS | block size, tempo/sync, activity, trigger sensitivity, repeats, shape, shared tone/space | Pattern length, gate envelope, size jitter, repeat count independent of feedback, stereo offset, reverse/pitch probability, swing |
| INTERRUPT | stutter size, tempo/sync, probability, trigger sensitivity, burst proxy, variation, shared tone/space | Gate depth/length, burst count/rate, probability independent of event activity, envelope, stereo alternation, retrigger policy, swing |
| ARP | note length, tempo/sync, root pitch, activity, repeats, shared tone/space; Up/Down/Bounce/Random behaviours | Scale/chord, custom note set, octave range, step count, gate length, swing, per-step pattern, ratchets and note probability |
| PATTERN | tempo/sync, feedback, filter, event size/rate, trigger, shared space/mix; four fixed stereo layouts | Left/right divisions, tap count/levels/pan, editable mask and length, rotation, swing, diffusion, feedback damping, stereo width |
| WARP | rate/sync, regeneration, filter, phrase size, event age, bend shape, shared space/mix; four fixed motions | Pitch interval/depth, delay range, modulation waveform/rate/depth, filter resonance, stereo phase/width, damping, drive, wow/flutter |

The legacy TAPE REVERSE, REVERSE SWELL, REVERSE WARP, CHOP, PING, ARP DOWN,
and ARP RANDOM states remain recallable but do not have equivalent dedicated
editors. Reverse DSP currently exposes only window length, read offset, and
three fixed speed ratios internally. Preserving functionality requires giving
these states a migration path or a truthful compatibility editor.

### Correctness findings

- BLOOM, TUNNEL, CONSTELLATION, and MOSAIC use the protected Ambient Core.
  Their selected Behaviour currently applies a macro, but
  `pc-effect-variation` does not reach the Ambient Core topology. The older
  Clouds or Micro Loop topology that consumes it is muted while the hero core
  is active. Behaviour names must either drive real Ambient Core differences
  or be labelled honestly as starting variations.
- MOSAIC is an Ambient Core profile. Its Advanced Sound Tempo control does not
  drive the ambient scheduler, and Pitch affects a shared dry pitch layer
  rather than selecting the core's pitch set. Its editor needs semantic
  ambient controls.
- ARP's Pitch Voice is the shared `pt-pitch.pd` dry-input voice. The ARP's own
  repeat-and-pitch voices are always fully shifted after their event fires.
  Replace the misleading label with a real ARP voice blend, or present the
  current control explicitly as a parallel source-pitch layer.
- Tone, Space, and Mix are valid audible controls but are mostly shared output
  processing. They should be visibly grouped as Shared Output rather than
  implying a unique implementation in every effect.
- Repeat amount often controls both repeat count/topology and feedback gain.
  These are musically different jobs and should be separated where the DSP
  supports regeneration.

## Phase 0 — Truthful parameter foundation

- [x] Introduce namespaced effect parameters instead of adding more meanings
  to `grain`, `texture`, `density`, and `feedback`.
- [x] Define a versioned parameter schema with type, range, curve, unit,
  default, display label, effect ownership, and modulation safety metadata.
- [x] Add crash-safe preset migration: all existing 30-value presets must load
  identically, while new fields use deterministic defaults.
- [x] Retain per-effect parameter memory when switching effects and behaviours.
- [x] Build Core, Rhythm, Character, and Shared Output editor groups. Show only
  applicable groups, use paging instead of a denser screen, and keep primary
  performance controls one tap away.
- [x] Make every displayed control pass an automated send-to-DSP contract test;
  reject controls that have no consumer on the active signal path.
- [x] Distinguish **Behaviour** (a topology or sequence) from **Variation** (a
  parameter starting point). Do not imply topology when only a macro changes.
- [x] Extend preset, project, recovery, A/B scene, Motion, and MIDI persistence
  to the new parameter schema before adding large numbers of controls.
- [x] Add bounded modulation ranges so Motion and MIDI cannot destabilize
  feedback, delay time, pitch, or event density.

Acceptance gate: old presets null-test or remain within the existing render
tolerance; every new control survives save/restart/recall and measurably changes
the intended active DSP path.

Implementation note, 2026-07-20: schema v1 stores every canonical
effect/behaviour under a unique namespace and retains all 15 legacy sound-base
values as hidden compatibility fields. Visible controls come from the schema;
MOSAIC no longer presents an inactive tempo control, and ARP now has a
dedicated smoothed ARP Voice blend instead of relabelling the shared dry pitch
path. Preset companions, projects,
checksummed recovery, A/B scenes, Motion storage, and effect-aware MIDI pages
round-trip the document without modifying `presets.txt`. Schema, UI, switching,
persistence, recovery, MIDI, Pd load, render-safety, and long-core tests pass.
The editor now uses four 52-pixel touch tabs and shows no more than four
purpose-related controls at once; unavailable groups are identified instead of
filled with generic controls.

Validation closure, 2026-08-23: all sixteen immutable 30-value reference slots
now pass deterministic migration without modifying the source row; legacy
shared controls remain exact, effect-owned additions use schema defaults, and
missing or interrupted companion data falls back without being rewritten.
The complete reference bank remains inside the existing render-safety
tolerance. Every canonical and retained legacy editor control is now checked
from UI metadata through the bridge to a direct consumer in the production Pd
graph, which also exposed and corrected stale consumer declarations and three
ARP controls missing from per-effect memory. Motion no longer advertises
discrete selectors, counters, pattern geometry, self-clock, or event-threshold
controls as continuously smoothed destinations. Its active effect supplies
effect-specific bounds and the final frame is hard-clamped; exhaustive hostile
endpoint runs cover every advertised Motion target and every effect-aware MIDI
destination. Phase 0's software acceptance gate is closed; direct hardware
listening and live CPU observation remain the separate Phase 7 release gate.

## Phase 1 — ARP becomes a musical arpeggiator

- [x] Add scale/chord selection: Chromatic, Major, Minor, Pentatonic, Fifths,
  Octaves, and User.
- [x] Add a custom note set with 4–8 semitone offsets, including an easy reset.
- [x] Add octave range from one to four octaves.
- [x] Make direction independent: Up, Down, Bounce, Random, and As Played.
- [x] Add pattern length/step count from 1–16.
- [x] Add gate length independently from captured note or repeat-window length.
- [x] Add swing for non-MIDI clock and preserve phase when changing it.
- [x] Add a compact per-step editor for note index, on/off, probability, accent,
  and optional ratchet.
- [x] Add an actual ARP voice blend; relabel the existing shared Pitch Voice if
  it is retained.
- [x] Add sequence reset, deterministic random seed, and optional onset reset.
- [x] Store all ARP data in presets/projects and expose high-value controls to
  Motion and MIDI learn.

Acceptance gate: ARP can produce at least four clearly different user-built
patterns without changing Behaviour presets, remains clock-stable, and does not
click when its gate, scale, length, or direction changes.

Implementation note, 2026-07-20: the reusable schema-v1 step document stores
16 complete steps plus User notes, seed, and onset-reset state per ARP
behaviour. A dedicated three-screen, 52-pixel-minimum touch workflow edits the
overview, individual steps, and User chord. Pd reads the authored arrays,
applies deterministic probability/direction, ratchets, scale and octave
mapping, and a four-millisecond gate envelope. Swing delays only odd ARP events
against the unchanged shared clock and is bypassed under MIDI clock. Projects,
checksummed recovery, preset companions, A/B scenes, Motion routes, and MIDI
learn preserve or reach the new controls. Four substantially different
authored patterns render distinctly without clipping or full-scale gate
discontinuities; legacy ARP Down/Random preset routing remains active.

## Phase 2 — Ambient heroes become editable topologies

### Shared Ambient Core

- [x] Route Behaviour into active Ambient Core scheduling, voice, pitch,
  diffusion, and feedback topology rather than only applying parameter macros.
- [x] Expose Capture policy: Always, Onset, Manual, and Hold Existing.
- [x] Expose voice density/count, particle life, attack/release, stereo width,
  diffusion, and retained-spectrum damping.
- [x] Expose pitch set, pitch probability, harmonic level, and safe pitch range.
- [x] Separate regeneration amount from regeneration damping and topology.
- [x] Preserve the simple TIME × EVOLUTION × REGENERATE performance surface;
  deeper parameters belong on paged editors.

### BLOOM

- [x] Add harmonic interval/mix, swell attack/release, bloom density, and spread.
- [x] Make MIST, BLOOM, PULSE, and BACKWASH distinct scheduler/voice/feedback
  behaviours in the active core.

### TUNNEL

- [x] Add cycle period, cycle depth, scan direction, descent interval/mix,
  resonance, damping, and stereo orbit.
- [x] Make DRONE, DESCEND, RESONATE, and INFINITE distinct safe topologies.

### CONSTELLATION

- [x] Add particle rate/life, voice count, pitch set/range, direction chance,
  stereo spread, and diffusion.
- [x] Make FORWARD, REVERSE, ALTERNATE, and RANDOM control the active core's
  read direction and scheduling.

### MOSAIC

- [x] Replace the legacy-style editor with Memory, Fragment Size, Position
  Jitter, Evolution, Regenerate, Pitch Set, Overlap, Reverse Chance, and Spread.
- [x] Remove or repurpose Tempo only after confirming no active-core consumer.
- [x] Make SHARDS, OCTAVES, FIFTHS, and DRIFT alter the active Ambient Core
  pitch/scheduler topology.

Acceptance gate: each hero's four behaviours remain recognizably related but
have measurably different event arcs and stereo/feedback topology; the hero can
evolve for two minutes without requiring Motion automation.

Implementation note, 2026-07-20: schema-v1 Ambient Core effects now expose
eight bounded topology controls on the existing touch-safe editor pages. Capture
policy preserves the former energy/onset union as the default while adding
Onset, Manual, and protected Hold Existing modes. Behaviour reaches the live
scheduler cadence, voice count/life/envelopes/pan, diffusion, harmonic
injection, feedback tap timing, and retained-spectrum damping. The legacy
TIME × EVOLUTION × REGENERATE Play surface is unchanged. The default envelope
math remains level-compatible with the established core; a dedicated render
fixture proves four Mosaic Behaviours are measurably distinct, and one-minute
isolated renders of all four ambient heroes remain stereo, unclipped, active,
and non-repeating. A fifth, touch-safe Pitch page now adds each hero's
established pitch-set default, deterministic per-particle pitch probability,
smoothed harmonic level, and Unison/Fifth/Octave safety range. Both reservoir
voices and stereo harmonic injection obey the range; neutral and fully pitched
offline renders are measurably distinct. These controls round-trip with effect
memory, projects, recovery, A/B scenes, MIDI, and safe continuous Motion routes.
Hero-specific interval, direction, and topology controls are implemented in the
per-hero notes below.

BLOOM now adds a dedicated Hero page with a stored -12 to +12 semitone
harmonic interval, while its shared Pitch page supplies harmonic mix and its
Core/Character pages expose swell envelope, density, spread, diffusion, and
damping. MIST uses a quieter, diffuse reservoir-voice topology, BLOOM retains
the full upward swell, PULSE uses short high-energy particles, and BACKWASH
reverses the authored harmonic interval as well as using its long reverse-feel
feedback arc. Three-way interval renders and all four Behaviour renders are
stereo, unclipped, and measurably distinct.

TUNNEL's Hero page now separates a 2–30 second Cycle Period from the existing
Cycle Depth, adds bipolar Scan Direction, a stored 0 to -24 semitone Descent
Interval, and bounded Resonance. The period drives a deterministic triangular
reservoir scan; direction is interpreted differently by DRONE, DESCEND,
RESONATE, and INFINITE, while their pitch pairs and harmonic emphasis also
differ. A moving band-pass resonance is inserted as a unity-conscious
crossfade inside TUNNEL's feedback return and is bypassed for other heroes.
Neutral, descending, and resonant construction renders plus all four Behaviour
renders are stereo, unclipped, safe, and measurably distinct.

CONSTELLATION now adds a 0.25×–4× Particle Rate and a Random Reverse Chance on
its Hero page; life, count, pitch set/range, spread, and diffusion remain on
their purpose-based pages. The formerly unused second particle-event field now
carries signed playback direction into each reservoir voice. FORWARD and
REVERSE are exact, ALTERNATE follows the event index, and RANDOM uses the stored
probability with deterministic slow-arc variation. Reverse ramps are bounded by
the captured-history length, and RANDOM also uses a dedicated sparse-energy
topology. Three authored density/direction renders and all four Behaviour
renders are stereo, unclipped, and measurably distinct.

MOSAIC now presents the requested Memory, Fragment Size, Position Jitter,
Evolution, Regenerate, Pitch Set, Overlap, Reverse Chance, and Spread across
its purpose pages; the old inactive Tempo control remains absent. Fragment Size
scales particle duration independently, Position Jitter controls scan-offset
motion, and reverse probability uses Behaviour-weighted deterministic events.
A 20% minimum movement floor prevents static regenerative comb build-up while
the UI still presents it as the bottom of the useful range, and bounded
short-fragment energy compensation keeps shards audible. SHARDS, OCTAVES,
FIFTHS, and DRIFT now select distinct harmonic pairs/levels in addition to
their scheduler, envelope, diffusion, and feedback differences. Three authored
fragment renders, all four Behaviour renders, and the 65-second evolution render
are stereo, unclipped, measurably distinct, and free of positive tail growth.

## Phase 3 — Micro Loop construction

### SEQ

- [x] Add 1–16-step length, step enable, per-step pitch, probability, accent,
  ratchet, direction, rotation, swing, and reset.
- [x] Allow direct touch editing without shrinking controls below the existing
  touch target standard.

### GLIDE

- [x] Add glide start/end or span, direction, rate, curve, quantization,
  deviation, overlap/crossfade, and stereo phase.
- [x] Smooth all live time/rate changes and protect repeater bounds.

### Shared Micro Loop

- [x] Expose capture position/jitter, reverse probability, pitch set, repeat
  decay, and stereo pan/spread where they are actually consumed.
- [x] Separate repeat count from feedback and decay.

Acceptance gate: MOSAIC, SEQ, and GLIDE can be reconstructed from controls
rather than relying on hard-coded Pd expressions, while factory behaviours
remain instant starting points.

## Phase 4 — Glitch rhythm construction

### BLOCKS

- [x] Add pattern length/mask, block-size jitter, gate attack/release, stereo
  offset, reverse chance, pitch chance/range, swing, and reset.
- [x] Separate repeat count, repeat spacing, and feedback decay.

### INTERRUPT

- [x] Add gate depth/length, burst count/rate, event probability, retrigger
  policy, stereo alternation, envelope, swing, and reset.
- [x] Separate source-onset sensitivity from clock-event probability.

### Shared Glitch

- [x] Provide a compact 16-step mask editor reusable by BLOCKS, INTERRUPT,
  ARP, SEQ, and PATTERN.
- [x] Add deterministic random seed and a one-tap regenerate/randomize action
  with undo.

Acceptance gate: BLOCKS and INTERRUPT can move from subtle rhythmic editing to
full source replacement without clicks, runaway feedback, or forced dry sound.

## Phase 5 — Multi Delay construction

### PATTERN

- [x] Expose left/right beat divisions, tap count, tap level/pan, pattern
  length/mask, rotation/direction, swing, diffusion, stereo width, and damping.
- [x] Allow topology edits without resetting the shared clock phase.

### WARP

- [x] Expose pitch interval/depth, delay minimum/maximum, modulation
  rate/depth/waveform, filter resonance, stereo phase/width, damping, drive,
  and wow/flutter.
- [x] Keep feedback gain independent from modulation intensity and output
  makeup; preserve the existing safe WARP regeneration bounds.

Acceptance gate: PATTERN supports user-authored rhythmic stereo taps and WARP
can move between stable resonant delay, tape-like drift, and pronounced pitch
warping without a preset change.

Implementation note, 2026-07-21: PATTERN now owns four editable stereo taps,
a reusable 16-step mask, direction/rotation/swing scheduling, diffusion,
width, damping, and phase-preserving topology edits. WARP now owns a stereo
two-head variable-delay pitch engine with four selectable modulation shapes,
independent pitch and delay modulation depth, resonant damping, width,
drive, wow/flutter, and post-feedback makeup. Schema v2 safely migrates v1
WARP state while retaining its hidden legacy base. Dedicated renders prove
four distinct WARP topologies, true +12-semitone operation, click/clipping/DC
safety, and bounded 0.94-regeneration stability.

## Phase 6 — Legacy effect preservation

- [x] Add a Legacy Sounds page so old states are intentionally accessible, not
  only encountered through preset recall.
- [x] Give Tape Reverse a truthful editor: window, read offset, speed ratio,
  direction, crossfade, envelope, stereo offset, and feedback/send amount.
- [x] Map CHOP, PING, ARP DOWN/RANDOM, REVERSE SWELL, and REVERSE WARP either to
  their exact compatibility DSP or to an explicit non-destructive migration.
- [x] Never rewrite a legacy user preset merely because it was auditioned.

Acceptance gate: every legacy preset remains audible, editable, savable, and
identifiable after the new schema ships.

Implementation note, 2026-07-21: Sound Home now includes a two-page,
touch-safe Legacy Sounds browser for CHOP, ARP DOWN, ARP RANDOM, TAPE REVERSE,
REVERSE SWELL, REVERSE WARP, and PING. Each retained engine has a truthful
grouped editor and an effect-aware MIDI surface; reverse adds an editable
stereo dual-head engine with window, read offset, speed/direction, crossfade,
swell envelope, stereo offset, and an independently bounded feedback return.
Projects, recovery, A/B Motion scenes, MIDI, and preset companions preserve
the dedicated controls. A 30-value recall migration derives reverse window
and read offset from the historic grain/delay columns without rewriting the
text preset. Engine-wide renders prove all retained states audible and
distinct; dedicated reverse renders prove the three named constructions,
opposite direction, stereo reach, transition safety, and bounded maximum
feedback.

## Phase 7 — Presets, UX, and validation

- [x] Rebuild factory presets only after the effect controls and topology are
  stable; preserve the current factory set as read-only references.
- [x] Add parameter reset, copy/paste effect, compare, and undo for deep edits.
- [x] Show a concise explanation and current value for unfamiliar controls.
- [x] Add effect-aware MIDI destinations and Motion routes without presenting
  unavailable parameters for the current effect.
- [x] Add render fixtures for every new extreme, topology, pattern length,
  clock source, and feedback path.
- [x] Test transitions for clicks, DC, clipping, tail loss, clock reset, stereo
  collapse, and preset corruption in automated fixtures.
- [ ] Verify live CPU spikes during the direct hardware listening session.
- [ ] Complete direct hardware listening with guitar/line source, percussion,
  sustained material, and full wet output before marking an effect complete.

Implementation note, 2026-07-21: Phase 7 is implementation-complete and at
the direct hardware listening gate. Factory V2 is a separate, versioned,
read-only 16-sound bank covering all eleven canonical effects plus retained
Reverse; the original factory fixture and user bank remain unchanged by
audition. All sixteen sounds pass production-path stereo renders for silence,
DC, clipping, true peak, bounded loudness spread, and preset immutability.
Deep Edit Tools now provide parameter/effect reset, compatible effect and
pattern copy/paste, one-step undo/redo, entry-state compare, and contextual
value help in touch-safe layouts. MIDI and Motion destinations are filtered to
the active canonical or legacy engine; stale Motion routes are safely
retargeted and stale expression assignments are disabled. Existing extreme,
topology, step-length, clock, feedback, transition, long-feedback, stereo,
recovery, project, and corruption fixtures remain in the complete regression
run. The immutable pre-depth reference bank retains a safety-only 20 LU
regression ceiling; the release Factory V2 bank has the tighter 12 LU gate and
measured 7.843 LU in its completion render. The remaining unchecked item is
deliberately the user's direct guitar/line, percussion, sustained-source, and
full-wet listening session, including live CPU observation.

## Recommended build order

1. Phase 0 schema, migration, truthful control contracts, and paged editor.
2. ARP, because its missing musical structure is well-defined and its reusable
   step editor unlocks SEQ, BLOCKS, INTERRUPT, and PATTERN.
3. Ambient hero Behaviour wiring and MOSAIC editor correction.
4. Shared step editor adoption across Micro Loop and Glitch.
5. PATTERN and WARP deep topology controls.
6. Legacy Reverse access and migration.
7. Preset redesign and listening-led tuning.

The roadmap is complete only when controls are both editable and audible. A Pd
receiver, UI slider, or passing structural test alone is not evidence of a
finished effect.
