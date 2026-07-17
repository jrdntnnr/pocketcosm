# Pocketcosm touchscreen UX assessment

Date: 2026-07-16
Target: PocketTerm35, 640×480 touch display
Constraint: preserve every existing operation and audio behavior

## Product model

Pocketcosm is a live ambient instrument and pedal, not a desktop DAW. During a
performance the interface should answer four questions immediately:

1. What sound am I playing?
2. What are the two loop layers doing?
3. What is moving or evolving?
4. What can currently be heard at the output?

The primary model is therefore four workspaces: **Play**, **Loop**, **Motion**,
and **Mix**. Projects, recordings, MIDI, setup, help, and Exit are supporting
workflows and belong behind Menu rather than beside performance controls.

## Problems in the previous interface

- Five equally weighted pages mixed performance, editing, storage, MIDI, and
  system operations without communicating priority.
- Dense screens exposed nearly every parameter at once, forcing users to read
  the whole display before acting.
- Similar lamp styling made actions, state, navigation, information, and
  destructive operations look interchangeable.
- Numeric page, tab, and modal flags created inconsistent Back/Cancel behavior.
- Some visible controls and their hit targets came from separate layouts,
  allowing touch behavior to diverge from what was drawn.
- Exit was always prominent while essential output routing was fragmented.
- Small labels and tightly packed rows assumed visual precision inappropriate
  for a 3.5-inch touchscreen.

## Current information architecture

| Workspace | Immediate purpose | Secondary controls |
| --- | --- | --- |
| Play | Select or perform a sound; XY, Time, Space, Tone, Mix, Hold, Capture, Wet Only, Panic | Sounds home, effect builder, presets, and current-sound editor |
| Loop | Select A/B; Record, Play, Overdub, Undo, Reverse, FX Route, Half Speed, Source Only; visible Free/Auto length | Quantize, source, fade, clear, output record |
| Motion | Routes, gesture recording, and scene morphing | MIDI mapping is moved to Menu |
| Mix | See and mute dry input, FX, both layers, and master in one signal-flow view | Per-channel gain, pan, routing, resample, bounce, recording |

Menu contains Library, MIDI, Audio & System, Help, and confirmed Exit. Library
contains sounds/presets, projects, output recordings, and reference sounds.

## Interaction assessment

- Root destinations are always one tap away and retain fixed positions.
- Play supports one-tap previous/next effect changes. Tapping the sound card
  opens a clear choice between editing the current sound, recalling a complete
  preset, building from Bank → Effect → Behavior, and auditioning references.
  Presets are parallel to effect construction because each slot recalls its
  own effect and settings; they are never presented as children of the effect
  currently being browsed.
- Loop transport, selected layer, FREE/AUTO length, and temporary SOURCE ONLY
  monitoring are visible together. Contextual tools no longer compete with
  Record/Play/Overdub.
- Mix exposes five direct mute/monitor actions while each full-width channel
  card opens only that channel's controls.
- Exit now takes three deliberate taps: Menu → Exit → Confirm.
- Back and Cancel follow route ancestry, including both touch keyboards.
- Blank-area taps are consumed by the active v2 route and cannot trigger hidden
  compatibility controls.

## Visual and touch assessment

- Regular targets are at least 52 px high; primary transport controls are
  60–108 px high.
- One shared control definition owns both drawing and hit testing for v2
  controls.
- Selected state uses text and shape/border changes as well as color.
- Red is reserved for recording, destructive operations, panic, and mute-like
  interruption; sound identity keeps the bank colors.
- Full-width cards and restrained spacing provide a clear top-to-bottom reading
  order. Setup and library pages use consistent Back controls and list rows.
- The keyboard uses large keys and text labels; its unsupported backspace glyph
  was replaced with `DEL` during this assessment.

## Post-implementation visual audit

All 31 routes were rendered together at the production 640×480 resolution and
reviewed as one system, not only as isolated geometry. The four root workspaces
now have visibly different jobs:

- **Play** has one dominant gesture surface, four semantic sliders, and four
  immediate state/actions. Sound selection is summarized in one card instead
  of competing with performance controls.
- **Loop** gives Record, Play, and Overdub the strongest hierarchy; editing and
  layer configuration are progressively disclosed through More.
- **Motion** separates route construction, gesture capture, and scene morphing
  into three stable tabs. Routes remains the densest root because four complete
  source/destination/depth assignments must stay simultaneously comparable.
- **Mix** reads as a five-stage signal-flow list. Fast monitor/mute actions stay
  on the list while detailed gain, pan, routing, and recording controls open as
  one-channel views.

The supporting routes are consistently quieter than the performance roots.
Sounds home, the effect builder, global presets, Library, projects, recordings,
MIDI, and Audio & System each present one operation family at a time. The
current-sound editor includes an explicit Save Slot action, so editing a
recalled preset no longer depends on discovering a separate save screen. Its
continuous controls are selected by canonical effect: all 11 editors use the
shared persisted protocol underneath, but display only parameters consumed by
that effect and give them processor-specific names.
Destructive actions are both spatially separated and explicitly named. No
existing operation was removed to obtain the lower density; the complete
relocation is recorded in `UX-FUNCTION-MAP.md`.

The visual review also confirms where further compression would be harmful.
Motion route sublabels, Advanced Sound values, header meters, and listening
review provenance are the smallest information on the display. They are useful
context rather than touch targets, but their physical readability cannot be
inferred from enlarged screenshots. They should be evaluated on the device
before changing type size, abbreviating labels, or adding another navigation
level.

## Remaining risks requiring the physical display

1. Motion Routes is the densest retained performance screen. Its source and
   destination sublabels must be checked at normal viewing distance.
2. Header meter labels and secondary status text are deliberately compact and
   need a readability check under typical lighting.
3. Edge targets—Menu, Back, Done, and footer roots—must be tapped repeatedly to
   detect touchscreen calibration or bezel interference.
4. Slider pickup and XY movement need finger testing; headless tests prove hit
   geometry but not perceived control or accidental drags.
5. Destructive confirmation, keyboard Cancel/DEL/OK, and app Exit need a full
   touch-only walkthrough.

## Verification evidence

- 31 route screenshots at the production 640×480 resolution.
- Automated minimum-size and overlap validation.
- Route ancestry and blank-area isolation tests.
- Touch dispatch tests for every migrated operation family.
- Compatibility tests for ambient controls, banks, layers, motion, MIDI,
  projects, recordings, reference audition, output recording, and recovery.
- Reference listening review is isolated behind the Library route and presents
  one criterion at a time with large explicit Pass/Needs Work targets. Results
  are atomically persisted and no sound is approved from metrics or partial
  answers.

The software structure and full-route visual audit are ready for a physical
touchscreen session. Final UX approval remains open until the five risks above
are exercised on the device.
