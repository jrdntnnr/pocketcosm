# Pocketcosm UI v2 function map

This is the migration inventory for the function-preserving 640×480 UX
refactor. It maps every operation from the five-page interface to its v2 route.
DSP messages, state keys, preset companions, project files, and recording files
are unchanged.

## Persistent shell

| Existing operation/status | UI v2 location |
|---|---|
| Current bank, effect, and variation | Persistent header and PLAY sound card |
| Active project | Persistent header |
| BPM | Persistent header |
| Input/output activity and clip | Persistent header |
| Hold, Capture lock, output recording | Persistent header status priority |
| Exit | MENU → EXIT → confirmation |
| Global page navigation | PLAY / LOOP / MOTION / MIX footer |

## Sound and performance

| Existing operation | UI v2 location |
|---|---|
| Sounds workflow choice | PLAY sound card → Sounds home |
| Bank selection | Sounds home → Choose Effect → Bank |
| Effect selection | Sounds home → Choose Effect → Effect |
| Previous/next canonical effect | PLAY sound-card arrow buttons |
| Four behavior variations | Sounds home → Choose Effect → Behavior |
| Preset slots 1–16 and A/B bank | Sounds home → Presets 1–16 |
| Preset recall | Tap a preset slot |
| Edit recalled preset parameters | Presets → Advanced Sound |
| Preset save | Advanced Sound → Save Slot, or Presets → Save Current |
| XY Evolution/Regenerate | PLAY |
| Time, Space, Tone, Mix | PLAY |
| Hold, Capture, Wet Only, Panic | PLAY |
| Effect-specific continuous parameters | Sounds home → Edit Current Sound; controls change for all 11 effects |
| Shared space, tone, mix, tempo, and trigger parameters | Edit Current Sound, only when consumed by that effect |
| Demo input, sync division, reverb style, MIDI clock | Advanced Sound |
| Read-only reference audition | Sounds home → Reference Sounds or MENU → Library → Reference Sounds |
| Listening-led reference review and output evidence | Reference Sounds → Review Selected |

## Phrase layers

| Existing operation | UI v2 location |
|---|---|
| Select Layer A/B | LOOP |
| Timeline, Free/Auto length, record/armed status | LOOP |
| Record, Play, Overdub | LOOP |
| Undo, Reverse, Pre/Post FX, Half Speed | LOOP |
| Temporary dry-source monitor solo | LOOP → Source Only |
| Quantize and automatic bar length | LOOP → More |
| Layer B record source | LOOP → More or MIX → Layer B |
| Fade and hold-to-clear | LOOP → More |
| Record final output | LOOP → More or MIX → Master Output |

## Signal flow and output

| Existing operation | UI v2 location |
|---|---|
| Dry-input monitor and input gain | MIX → Dry Input |
| Effect Mix, Space, Wet Only, bypass | MIX → FX Return |
| Layer A gain, pan, mute, direct monitor | MIX → Layer A |
| Layer A through effects to Layer B | MIX → Layer A → Resample |
| Layer B gain, pan, mute, record source | MIX → Layer B |
| A+B to Layer B | MIX → Layer B → Bounce |
| Output trim and system volume | MIX → Master Output |
| Master mute, bypass, output recording | MIX → Master Output |
| One-tap input, Wet Only, Layer A/B, and master mutes | MIX channel-row quick buttons |
| Detailed meters and guided 10-second input calibration | MENU → Audio & System → meter strip |
| Dry/direct monitoring, bypass, mute | MENU → Audio & System |

Reference listening shows the selected sound's source, role, elapsed audition
time, and current 0–60+ second milestone under **Library → Reference Sounds →
Review**, alongside evidence recording and explicit Pass/Needs Work decisions.

## Motion and external control

| Existing operation | UI v2 location |
|---|---|
| Four source/target/depth routes | MOTION → Routes |
| LFO 1, LFO 2, random divisions | MOTION → Routes |
| Arm/draw/play/clear/restart gesture | MOTION → Gesture |
| Capture A/B, endpoints, scene morph | MOTION → Scenes |
| Expression target | MOTION → Scenes |
| MIDI target selection and paging | MENU → MIDI |
| MIDI Learn, Mode, Range, Invert | MENU → MIDI |
| MIDI conflict resolution/clear | MENU → MIDI |

## Library and files

| Existing operation | UI v2 location |
|---|---|
| Project list, selection, paging | MENU → Library → Projects |
| New, Load, Save, Rename | Projects → Project Actions |
| Duplicate, Export, Import, Delete | Projects → Project Actions |
| Project touch keyboard | New or Rename action |
| Recording list, selection, paging | MENU → Library → Recordings |
| Preview/Stop, Rename, Delete, Refresh | Recordings action row |
| Recording touch keyboard | Rename action |
| Recording duration/date/format | Recording list row |

## Verification ownership

- `pocketcosm_ui_shell.py` owns v2 route state and touch rectangles.
- `tests/ui-v2.py` checks route ancestry, root navigation, rendering, migrated
  interactions, overlaps, safe bounds, and the 52 px regular target minimum.
- Existing project, recording, MIDI, recovery, motion, layer, bank, and ambient
  UI tests remain compatibility gates while their persisted behavior is reused
  by the new views.
- Real-device touch/readability and long-running audio validation remain required
  before Phase 24 and the wider ambient rebuild can be declared complete.
