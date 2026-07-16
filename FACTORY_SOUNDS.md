# Pocketcosm ambient reference sounds

These are listening candidates, not approved factory presets. The first four
slots in `tests/factory-presets.txt` intentionally use wet-only routing so the
processor must carry the performance. Existing `presets.txt` user data is not
rewritten.

Open **MENU → LIBRARY → REFERENCE SOUNDS**, then tap one of the four named
references. The bank is read-only: it does not recall user loops or motion and
cannot overwrite a preset.

Tap **Review Selected** to work through one listening criterion at a time.
Pass and Needs Work are explicit human decisions stored atomically outside the
preset bank; incomplete answers and automated render results never produce an
approval. **Rec Output** captures final-bus evidence without leaving the review.
**Return to User Slot** restores the preset that was active before auditioning.
Reviews entered during normal/demo use remain notes and cannot display Hardware
Approved. The controlled hardware-session launcher supplies a session ID and
archives those decisions, device state, logs, and final-output recordings in
one evidence directory.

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

Render one actual factory candidate at a time, beginning with
`tests/rendered-factory-references.sh infinite-glass`. Unlike the generic hero
fixture, this path recalls the real read-only factory row and pairs it with the
source type in the table. It preserves both the dry source and 65-second wet
render, Pd log, safety metrics, and 10/30/50-second arc report under
`test-results/factory-renders/`. The other names are `dark-cathedral`,
`tape-nebula`, and `slow-constellation`; use `all` only after each individual
candidate completes.

Current objective evidence from 2026-07-16 is stored in
`21ab38e-20260716-153315` (Infinite Glass), `21ab38e-20260716-153458` (Dark
Cathedral), `21ab38e-20260716-153620` (Tape Nebula), and
`21ab38e-20260716-153743` (Slow Constellation). All four pass safety, evolution,
spatial, source-specific arc, and cross-reference distinction checks. This is
not approval: the table's musical claims still require the hardware protocol
above.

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
