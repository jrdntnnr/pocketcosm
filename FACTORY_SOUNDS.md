# Pocketcosm ambient reference sounds

These are listening candidates, not approved factory presets. The first four
slots in `tests/factory-presets.txt` intentionally use wet-only routing so the
processor must carry the performance. Existing `presets.txt` user data is not
rewritten.

Open **EDIT → EFFECT PRESETS**, tap **REFERENCE**, then use slots 1–4 or
**AUDITION**. This bank is read-only: it does not recall user loops or motion,
and SAVE remains locked until REFERENCE is switched off.

| Slot | Sound | Processor | Reference source | Musical role | Expected 30–60 second arc |
| ---: | --- | --- | --- | --- | --- |
| 1 | Infinite Glass | BLOOM | One bright major/add9 chord | Harmonic bed and transition wash | The attack dissolves, upper partials emerge in separate stereo positions, and the field continues changing without an obvious repeat. |
| 2 | Dark Cathedral | TUNNEL | Low fifth or sparse baritone notes | Dark drone beneath a performance | Initial pitch identity sinks into a filtered cycle; low-mid energy remains bounded while downshifted shadows slowly exchange sides. |
| 3 | Tape Nebula | MOSAIC | Short melodic phrase or drumless sample | Recognizable but transformed accompaniment | Several speeds overlap, recognizable fragments recur at new depths, and the phrase gradually smears into tape-like space. |
| 4 | Slow Constellation | CONSTELLATION | Sparse piano, guitar, or mallet attacks | Large negative-space texture | Only selected attacks return; fragments appear far apart, travel independently, and leave long connected tails between events. |

## Approval protocol

For each candidate, record the reference source dry and wet-only, listen at
10, 30, and 60 seconds after the source stops, then assess identity retention,
evolution, stereo movement, tonal balance, and whether level changes remain
musical. Infinite/Hold must also be checked after ten minutes. Automated
render metrics are safety evidence only and cannot approve a sound.

Automated ambient renders use the same deterministic stereo A2–E3–A3–B3 add9
fixture for comparable machine evidence. Hardware approval should still use
the source types in the table rather than treating that one chord as a complete
musical evaluation.

Render one processor at a time after preflight, beginning with
`tests/rendered-ambient-heroes.sh bloom`. The script runs Pd without audio-device
access at reduced priority, refuses low-memory or hot starts, cools between
processors, and preserves WAVs, Pd logs, metrics, commit ID, and environmental
readings under `test-results/renders/`. Use the `all` argument only after each
individual processor is known to complete safely.

Only after the one-minute passes succeed, run
`tests/rendered-ambient-hold.sh`. Its reduced-priority ten-minute job monitors
memory and temperature throughout and copies the 10–20 second and 300–310
second windows to persistent storage immediately after they close. A late
reboot therefore retains partial evidence and the Pd log under
`test-results/hold/`; partial files never count as a passing Hold gate.

Run `tests/ambient-hardware-session.sh 600` for the ten-minute pass. It checks
for current-boot USB power events, active firmware throttle flags, temperature,
memory, the engine lock, and an already-running Pd before starting the normal
app. It then enforces exactly one engine, stops on unsafe resource conditions,
and preserves application, kernel, preflight, and resource logs under
`test-results/hardware/` even if the next session begins after a reboot.

The remaining 12 factory slots stay unchanged until all four candidates pass
that protocol on the PocketTerm hardware.
