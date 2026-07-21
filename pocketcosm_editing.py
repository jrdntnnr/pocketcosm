"""Small, dependency-free helpers for the deep sound editing workflow."""

from __future__ import annotations


_PARAMETER_HELP = {
    "ambient_time": "Sets how far back the retained sound memory can be explored.",
    "ambient_evolution": "Controls how quickly new particles replace and overlap old ones.",
    "ambient_regenerate": "Returns the processed ambience to memory for continuing evolution.",
    "ambient_capture_policy": "Chooses when incoming sound is admitted to retained memory.",
    "ambient_voice_count": "Sets the maximum number of simultaneous ambient particles.",
    "ambient_particle_life": "Scales how long each captured particle remains audible.",
    "ambient_diffusion_depth": "Smears particle edges into a denser, less discrete field.",
    "ambient_damping": "Removes high-frequency energy on each regeneration pass.",
    "ambient_pitch_set": "Selects the interval family used by pitched particles.",
    "ambient_pitch_probability": "Sets how often a particle receives a pitch interval.",
    "ambient_harmonic_level": "Balances generated harmonics against unshifted particles.",
    "ambient_pitch_range": "Limits generated intervals to a safe harmonic range.",
    "bloom_harmonic_interval": "Sets BLOOM's additional rising or falling harmonic voice.",
    "tunnel_cycle_period": "Sets the duration of one complete TUNNEL memory scan.",
    "tunnel_scan_direction": "Moves TUNNEL forward, backward, or holds its scan position.",
    "tunnel_descent_interval": "Sets the lower harmonic interval mixed into TUNNEL.",
    "tunnel_resonance": "Emphasizes the moving spectral band inside TUNNEL feedback.",
    "constellation_particle_rate": "Multiplies CONSTELLATION's particle event rate.",
    "constellation_reverse_chance": "Sets the chance that a particle reads memory backward.",
    "mosaic_fragment_size": "Sets the independent duration of each MOSAIC fragment.",
    "mosaic_position_jitter": "Randomizes fragment position around the current memory scan.",
    "mosaic_reverse_chance": "Sets the chance that a MOSAIC fragment plays backward.",
    "micro_capture_position": "Moves the Micro Loop read point through captured memory.",
    "micro_capture_jitter": "Randomizes each Micro Loop read position around its center.",
    "micro_reverse_chance": "Sets the probability of backward Micro Loop fragments.",
    "micro_pitch_set": "Selects the interval set available to Micro Loop events.",
    "micro_repeat_count": "Sets repeat count independently from regeneration level.",
    "micro_repeat_decay": "Controls level loss from one repeat to the next.",
    "micro_pan": "Positions the repeating event field left or right.",
    "micro_spread": "Separates successive repeat voices across the stereo field.",
    "arp_voice_mix": "Balances the constructed ARP voice against its unshifted source.",
    "arp_gate": "Sets note-on duration independently from ARP step length.",
    "arp_swing": "Delays alternate internal-clock ARP steps without moving clock phase.",
    "seq_rotation": "Offsets the authored SEQ pattern without rewriting its steps.",
    "seq_swing": "Delays alternate internal-clock SEQ steps.",
    "glide_curve": "Bends the pitch movement toward its start or destination.",
    "glide_deviation": "Adds bounded random pitch variation to each glide event.",
    "glide_overlap": "Crossfades adjacent glide windows to hide their boundaries.",
    "glide_stereo_phase": "Offsets left and right glide cycles in time.",
    "blocks_size_jitter": "Varies captured block size around the selected center.",
    "blocks_stereo_offset": "Offsets right-channel blocks from left-channel events.",
    "blocks_reverse_chance": "Sets the probability of backward BLOCKS events.",
    "blocks_pitch_chance": "Sets how often a BLOCKS event is pitch shifted.",
    "blocks_repeat_spacing": "Sets time between repeats independently from block size.",
    "blocks_repeat_decay": "Controls level loss across the repeat burst.",
    "interrupt_gate_depth": "Sets how completely INTERRUPT closes during a gate event.",
    "interrupt_gate_length": "Sets the open portion of each INTERRUPT event.",
    "interrupt_burst_count": "Sets the number of events in an INTERRUPT burst.",
    "interrupt_burst_rate": "Sets spacing between events inside an INTERRUPT burst.",
    "interrupt_probability": "Sets the independent chance that an event interrupts audio.",
    "interrupt_retrigger_policy": "Chooses whether new triggers replace, queue, or ignore bursts.",
    "interrupt_stereo_alternation": "Moves successive interruptions between left and right.",
    "pattern_left_division": "Sets the base clock division for left PATTERN taps.",
    "pattern_right_division": "Sets the base clock division for right PATTERN taps.",
    "pattern_rotation": "Rotates the authored PATTERN mask without rewriting it.",
    "pattern_diffusion": "Smears discrete PATTERN taps into a softer delay field.",
    "pattern_width": "Scales PATTERN tap positions around the stereo center.",
    "pattern_damping": "Removes high frequencies from each PATTERN feedback pass.",
    "warp_pitch_interval": "Sets WARP's destination interval in semitones.",
    "warp_pitch_depth": "Blends unshifted delay motion with the destination interval.",
    "warp_delay_min": "Sets the shortest delay reached by WARP modulation.",
    "warp_delay_max": "Sets the longest delay reached by WARP modulation.",
    "warp_mod_rate": "Sets WARP movement speed independently from regeneration.",
    "warp_mod_depth": "Sets how far WARP travels through its delay range.",
    "warp_mod_waveform": "Selects smooth, stepped, triangular, or random movement.",
    "warp_resonance": "Emphasizes the filtered band inside WARP's delay path.",
    "warp_stereo_phase": "Offsets right-channel modulation from the left channel.",
    "warp_width": "Scales WARP's stereo separation around the center.",
    "warp_damping": "Removes high-frequency energy on each WARP feedback pass.",
    "warp_drive": "Adds bounded saturation before WARP regeneration.",
    "warp_wow": "Adds slow tape-like pitch and timing drift.",
    "warp_flutter": "Adds faster, shallower tape-like timing variation.",
    "warp_makeup": "Trims WARP level after its feedback loop.",
    "reverse_window": "Sets the duration of each overlapping reverse read window.",
    "reverse_read_offset": "Chooses how far behind live input the reverse heads read.",
    "reverse_speed_ratio": "Sets reverse-head speed relative to normal playback.",
    "reverse_direction": "Chooses forward or backward movement through captured memory.",
    "reverse_crossfade": "Shapes overlap between the two reverse read heads.",
    "reverse_envelope": "Adds a swell shape to each reverse window.",
    "reverse_stereo_offset": "Offsets the right reverse head from the left head.",
    "reverse_feedback_send": "Returns reverse output to memory through a protected path.",
}


def parameter_help(bridge_key: str, label: str = "parameter") -> str:
    """Return a short display-safe explanation for every editable control."""
    key = str(bridge_key)
    if key in _PARAMETER_HELP:
        return _PARAMETER_HELP[key]
    if key.endswith("attack"):
        return f"Sets how quickly {label.lower()} fades in."
    if key.endswith("release"):
        return f"Sets how quickly {label.lower()} fades out."
    if key.endswith("swing"):
        return f"Delays alternate {label.lower()} events without resetting clock phase."
    if key.endswith("probability") or key.endswith("chance"):
        return f"Sets how often {label.lower()} is applied to an event."
    if key.endswith("direction"):
        return f"Chooses the playback order used by {label.lower()}."
    if key.endswith("length") or key.endswith("count"):
        return f"Sets the active {label.lower()} amount for this construction."
    if key == "feedback":
        return "Returns processed sound to the effect input for repeating tails."
    if key == "space":
        return "Adds the shared post-effect ambience around this sound."
    if key == "tone":
        return "Sets the shared output filter brightness for this sound."
    if key == "mix":
        return "Balances dry source against the complete processed effect output."
    return f"Adjusts {label.lower()} on the active sound processor."
