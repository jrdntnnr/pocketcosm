"""Function-preserving navigation and touch geometry for Pocketcosm UI v2.

This module deliberately contains no DSP, persistence, or UDP behavior.  It is
the single source of truth for the rectangles used to draw and hit-test the new
touch interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


WIDTH = 640
HEIGHT = 480
HEADER_HEIGHT = 56
FOOTER_HEIGHT = 56
CONTENT_BOTTOM = HEIGHT - FOOTER_HEIGHT
ROOT_ROUTES = ("play", "loop", "motion", "mix")
SOUND_ROUTES = (
    "sound_home", "sound_bank", "sound_effect", "sound_variation", "sound_preset",
)
MOTION_ROUTES = ("motion", "motion_gesture", "motion_scenes")


@dataclass(frozen=True)
class TouchControl:
    """One visible control and its exact touch target."""

    key: str
    bounds: tuple[int, int, int, int]
    label: str = ""
    role: str = "action"
    sublabel: str = ""
    payload: Any = None

    @property
    def left(self) -> int:
        return self.bounds[0]

    @property
    def top(self) -> int:
        return self.bounds[1]

    @property
    def width(self) -> int:
        return self.bounds[2]

    @property
    def height(self) -> int:
        return self.bounds[3]

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    def contains(self, position: tuple[int, int]) -> bool:
        x, y = position
        return self.left <= x < self.right and self.top <= y < self.bottom


class RouteStack:
    """Small deterministic navigation stack with four performance roots."""

    def __init__(self, initial: str = "play") -> None:
        if initial not in ROOT_ROUTES:
            raise ValueError(f"invalid initial route: {initial}")
        self._routes = [initial]

    @property
    def current(self) -> str:
        return self._routes[-1]

    @property
    def root(self) -> str:
        return self._routes[0]

    @property
    def routes(self) -> tuple[str, ...]:
        return tuple(self._routes)

    def replace_root(self, route: str) -> None:
        if route not in ROOT_ROUTES:
            raise ValueError(f"invalid root route: {route}")
        self._routes[:] = [route]

    def push(self, route: str) -> None:
        if not route or route in ROOT_ROUTES:
            raise ValueError(f"invalid detail route: {route}")
        if self.current != route:
            self._routes.append(route)

    def back(self) -> bool:
        if len(self._routes) <= 1:
            return False
        self._routes.pop()
        return True

    def return_to_root(self) -> None:
        del self._routes[1:]


def shell_controls() -> tuple[TouchControl, ...]:
    controls = [TouchControl("menu", (4, 2, 52, 52), "MENU", "navigation")]
    width = WIDTH // len(ROOT_ROUTES)
    for index, route in enumerate(ROOT_ROUTES):
        controls.append(TouchControl(
            f"nav_{route}",
            (index * width, HEIGHT - FOOTER_HEIGHT, width, FOOTER_HEIGHT),
            route.upper(),
            "navigation",
            payload=route,
        ))
    return tuple(controls)


def play_controls() -> tuple[TouchControl, ...]:
    controls = [
        TouchControl("sound_previous", (18, 66, 56, 56), "<", "action"),
        TouchControl("sound", (82, 66, 476, 56), "CURRENT SOUND", "selection"),
        TouchControl("sound_next", (566, 66, 56, 56), ">", "action"),
        TouchControl("xy", (18, 132, 330, 222), "", "xy"),
    ]
    labels = ("TIME", "SPACE", "TONE", "MIX")
    for index, label in enumerate(labels):
        controls.append(TouchControl(
            f"macro_{index}", (364, 132 + index * 57, 258, 52), label,
            "slider", payload=index,
        ))
    action_width = 142
    labels = ("HOLD", "CAPTURE", "WET ONLY", "PANIC")
    for index, label in enumerate(labels):
        controls.append(TouchControl(
            f"play_action_{index}", (18 + index * 154, 365, action_width, 52),
            label, "action", payload=index,
        ))
    return tuple(controls)


def browser_header_controls() -> tuple[TouchControl, ...]:
    return (
        TouchControl("browser_back", (8, 2, 84, 52), "BACK", "navigation"),
        TouchControl("browser_done", (548, 2, 84, 52), "DONE", "navigation"),
    )


def menu_controls() -> tuple[TouchControl, ...]:
    labels = (
        ("library", "LIBRARY", "Sounds, presets, projects, and recordings"),
        ("midi_setup", "MIDI", "Learn and manage external controls"),
        ("audio_setup", "AUDIO & SYSTEM", "Levels, monitoring, and device volume"),
        ("help", "HELP", "Controls, signal flow, and safety"),
        ("exit_confirm", "EXIT", "Close Pocketcosm safely"),
    )
    controls = [TouchControl("menu_close", (8, 2, 84, 52), "CLOSE", "navigation")]
    for index, (route, label, sublabel) in enumerate(labels):
        controls.append(TouchControl(
            f"menu_{route}", (18, 70 + index * 68, 604, 60), label,
            "destructive" if route == "exit_confirm" else "navigation",
            sublabel, route,
        ))
    return tuple(controls)


def exit_controls() -> tuple[TouchControl, ...]:
    return (
        TouchControl("exit_cancel", (18, 310, 294, 72), "CANCEL", "navigation"),
        TouchControl("exit_confirm", (328, 310, 294, 72), "EXIT", "destructive"),
    )


def library_controls() -> tuple[TouchControl, ...]:
    labels = (
        ("sound_home", "SOUNDS & PRESETS", "Edit, recall, or build a complete sound"),
        ("projects", "PROJECTS", "Create, restore, archive, and manage sessions"),
        ("recordings", "RECORDINGS", "Preview, rename, and manage final WAV files"),
        ("reference", "REFERENCE SOUNDS", "Read-only listening comparison"),
    )
    controls = [TouchControl("library_back", (8, 2, 84, 52), "BACK", "navigation")]
    for index, (route, label, sublabel) in enumerate(labels):
        controls.append(TouchControl(
            f"library_{route}", (18, 88 + index * 76, 604, 64), label,
            "navigation", sublabel, route,
        ))
    return tuple(controls)


def advanced_sound_controls(slider_count: int = 8) -> tuple[TouchControl, ...]:
    if not 1 <= slider_count <= 8:
        raise ValueError("advanced sound editor supports one to eight sliders")
    controls = list(browser_header_controls())
    for index in range(slider_count):
        column, row = index % 2, index // 2
        bounds = (18 + column * 310, 72 + row * 66, 294, 54)
        if slider_count % 2 and index == slider_count - 1:
            bounds = (18, 72 + row * 66, 604, 54)
        controls.append(TouchControl(
            f"advanced_{index}",
            bounds,
            f"PARAMETER {index + 1}", "slider", payload=index,
        ))
    controls.extend((
        TouchControl("advanced_demo", (18, 344, 140, 60), "DEMO INPUT", "action"),
        TouchControl("advanced_sync", (166, 344, 104, 60), "SYNC", "selection"),
        TouchControl("advanced_verb", (278, 344, 104, 60), "REVERB", "selection"),
        TouchControl("advanced_clock", (390, 344, 104, 60), "MIDI CLK", "action"),
        TouchControl("advanced_save", (502, 344, 120, 60), "SAVE SLOT", "action"),
    ))
    return tuple(controls)


def advanced_sound_group_controls(
        slider_count: int = 3, *, include_builder: bool = False,
        group_count: int = 4, builder_label: str = "BUILD ARP",
) -> tuple[TouchControl, ...]:
    """Touch-safe paged editor with up to six purpose tabs."""
    if not 1 <= slider_count <= 4:
        raise ValueError("advanced sound group supports one to four sliders")
    if not 1 <= group_count <= 6:
        raise ValueError("advanced sound editor supports one to six groups")
    controls = list(browser_header_controls())
    groups = ("CORE", "RHYTHM", "CHARACTER", "SHARED", "PITCH", "HERO")[:group_count]
    tab_width = 143 if group_count == 4 else 114 if group_count == 5 else 94
    for index, label in enumerate(groups):
        controls.append(TouchControl(
            f"advanced_group_{index}",
            (18 + index * (tab_width + 8), 64, tab_width, 52),
            label, "selection", payload=index,
        ))
    for index in range(slider_count):
        column, row = index % 2, index // 2
        bounds = (18 + column * 310, 126 + row * 66, 294, 56)
        if slider_count % 2 and index == slider_count - 1:
            bounds = (18, 126 + row * 66, 604, 56)
        controls.append(TouchControl(
            f"advanced_{index}", bounds,
            f"PARAMETER {index + 1}", "slider", payload=index,
        ))
    if include_builder:
        controls.extend((
            TouchControl("advanced_demo", (18, 344, 92, 60), "DEMO", "action"),
            TouchControl("advanced_builder", (118, 344, 108, 60), builder_label, "navigation"),
            TouchControl("advanced_sync", (234, 344, 88, 60), "SYNC", "selection"),
            TouchControl("advanced_verb", (330, 344, 88, 60), "VERB", "selection"),
            TouchControl("advanced_tools", (426, 344, 88, 60), "TOOLS", "navigation"),
            TouchControl("advanced_save", (522, 344, 100, 60), "SAVE", "action"),
        ))
    else:
        controls.extend((
            TouchControl("advanced_demo", (18, 344, 140, 60), "DEMO INPUT", "action"),
            TouchControl("advanced_sync", (166, 344, 104, 60), "SYNC", "selection"),
            TouchControl("advanced_verb", (278, 344, 104, 60), "REVERB", "selection"),
            TouchControl("advanced_tools", (390, 344, 104, 60), "TOOLS", "navigation"),
            TouchControl("advanced_save", (502, 344, 120, 60), "SAVE SLOT", "action"),
        ))
    return tuple(controls)


def advanced_tool_controls() -> tuple[TouchControl, ...]:
    """Touch-safe edit operations kept off the primary parameter pages."""
    controls = list(browser_header_controls())
    controls.append(TouchControl(
        "tool_parameter", (18, 64, 604, 58), "SELECTED PARAMETER", "status",
    ))
    rows = (
        (("tool_reset_parameter", "RESET PARAM"), ("tool_reset_effect", "RESET EFFECT")),
        (("tool_undo", "UNDO / REDO"), ("tool_copy", "COPY EFFECT")),
        (("tool_paste", "PASTE EFFECT"), ("tool_compare", "COMPARE")),
    )
    for row, pair in enumerate(rows):
        for column, (key, label) in enumerate(pair):
            controls.append(TouchControl(
                key, (18 + column * 310, 130 + row * 66, 294, 58),
                label, "action",
            ))
    controls.append(TouchControl(
        "tool_clock", (18, 328, 604, 58), "MIDI CLOCK", "action",
    ))
    return tuple(controls)


def arp_pattern_controls() -> tuple[TouchControl, ...]:
    """Overview controls for a touch-safe 16-step ARP construction page."""
    controls = list(browser_header_controls())
    settings = (
        ("arp_scale", "SCALE"), ("arp_direction", "DIRECTION"),
        ("arp_length", "LENGTH"), ("arp_octaves", "OCTAVES"),
    )
    for index, (key, label) in enumerate(settings):
        controls.append(TouchControl(
            key, (18 + index * 151, 64, 143, 52), label, "selection",
        ))
    for index in range(16):
        column, row = index % 8, index // 8
        controls.append(TouchControl(
            f"arp_step_{index}", (18 + column * 76, 124 + row * 90, 70, 82),
            str(index + 1), "selection", payload=index,
        ))
    controls.extend((
        TouchControl("arp_gate", (18, 304, 294, 52), "GATE", "slider"),
        TouchControl("arp_voice", (328, 304, 294, 52), "ARP VOICE", "slider"),
        TouchControl("arp_swing", (18, 364, 93, 52), "SWING", "selection"),
        TouchControl("arp_notes", (119, 364, 93, 52), "NOTES", "navigation"),
        TouchControl("arp_onset_reset", (220, 364, 93, 52), "ONSET", "action"),
        TouchControl("arp_reset", (321, 364, 93, 52), "RESET", "action"),
        TouchControl("arp_seed", (422, 364, 93, 52), "SEED", "action"),
        TouchControl("arp_mask", (523, 364, 99, 52), "MASK", "navigation"),
    ))
    return tuple(controls)


def arp_step_controls() -> tuple[TouchControl, ...]:
    """Large targets for editing one selected pattern step."""
    controls = list(browser_header_controls())
    controls.extend((
        TouchControl("arp_step_previous", (18, 64, 84, 56), "<", "navigation"),
        TouchControl("arp_step_status", (110, 64, 420, 56), "STEP", "status"),
        TouchControl("arp_step_next", (538, 64, 84, 56), ">", "navigation"),
    ))
    for index in range(8):
        column, row = index % 4, index // 4
        controls.append(TouchControl(
            f"arp_step_note_{index}", (18 + column * 151, 128 + row * 60, 143, 52),
            f"NOTE {index + 1}", "selection", payload=index,
        ))
    controls.extend((
        TouchControl("arp_step_enabled", (18, 256, 294, 60), "STEP ON", "action"),
        TouchControl("arp_step_accent", (328, 256, 294, 60), "ACCENT", "action"),
        TouchControl("arp_step_probability", (18, 324, 294, 76), "PROBABILITY", "selection"),
        TouchControl("arp_step_ratchet", (328, 324, 294, 76), "RATCHET", "selection"),
    ))
    return tuple(controls)


def arp_note_controls() -> tuple[TouchControl, ...]:
    """Select and tune the four-to-eight notes used by ARP's User scale."""
    controls = list(browser_header_controls())
    for index in range(8):
        column, row = index % 4, index // 4
        controls.append(TouchControl(
            f"arp_user_note_{index}", (18 + column * 151, 72 + row * 76, 143, 68),
            f"NOTE {index + 1}", "selection", payload=index,
        ))
    controls.extend((
        TouchControl("arp_note_down", (18, 236, 143, 72), "-1", "action"),
        TouchControl("arp_note_up", (169, 236, 143, 72), "+1", "action"),
        TouchControl("arp_note_count", (320, 236, 143, 72), "COUNT", "selection"),
        TouchControl("arp_note_reset", (471, 236, 151, 72), "RESET", "action"),
        TouchControl("arp_note_preview", (18, 320, 604, 80), "USER CHORD", "status"),
    ))
    return tuple(controls)


def seq_pattern_controls() -> tuple[TouchControl, ...]:
    """Overview controls for the touch-safe Micro Loop SEQ builder."""
    controls = list(browser_header_controls())
    settings = (
        ("seq_length", "LENGTH"), ("seq_direction", "DIRECTION"),
        ("seq_rotation", "ROTATION"), ("seq_swing", "SWING"),
    )
    for index, (key, label) in enumerate(settings):
        controls.append(TouchControl(
            key, (18 + index * 151, 64, 143, 52), label, "selection",
        ))
    for index in range(16):
        column, row = index % 8, index // 8
        controls.append(TouchControl(
            f"seq_step_{index}", (18 + column * 76, 124 + row * 90, 70, 82),
            str(index + 1), "selection", payload=index,
        ))
    controls.extend((
        TouchControl("seq_step_length", (18, 304, 294, 52), "STEP SIZE", "slider"),
        TouchControl("seq_transpose", (328, 304, 294, 52), "TRANSPOSE", "slider"),
        TouchControl("seq_reset", (18, 364, 143, 52), "RESET", "action"),
        TouchControl("seq_transport_reset", (169, 364, 143, 52), "PLAYHEAD", "action"),
        TouchControl("seq_seed", (320, 364, 143, 52), "NEW SEED", "action"),
        TouchControl("seq_mask", (471, 364, 151, 52), "MASK", "navigation"),
    ))
    return tuple(controls)


def seq_step_controls() -> tuple[TouchControl, ...]:
    """Large direct semitone and articulation targets for one SEQ step."""
    controls = list(browser_header_controls())
    controls.extend((
        TouchControl("seq_step_previous", (18, 64, 84, 56), "<", "navigation"),
        TouchControl("seq_step_status", (110, 64, 420, 56), "STEP", "status"),
        TouchControl("seq_step_next", (538, 64, 84, 56), ">", "navigation"),
    ))
    pitches = (-12, -7, -5, 0, 5, 7, 12, 24)
    for index, pitch in enumerate(pitches):
        column, row = index % 4, index // 4
        controls.append(TouchControl(
            f"seq_step_pitch_{index}",
            (18 + column * 151, 128 + row * 60, 143, 52),
            f"{pitch:+d} st", "selection", payload=pitch,
        ))
    controls.extend((
        TouchControl("seq_step_pitch_down", (18, 248, 143, 60), "-1", "action"),
        TouchControl("seq_step_pitch_up", (169, 248, 143, 60), "+1", "action"),
        TouchControl("seq_step_enabled", (320, 248, 143, 60), "STEP ON", "action"),
        TouchControl("seq_step_accent", (471, 248, 151, 60), "ACCENT", "action"),
        TouchControl("seq_step_probability", (18, 316, 294, 84), "PROBABILITY", "selection"),
        TouchControl("seq_step_ratchet", (328, 316, 294, 84), "RATCHET", "selection"),
    ))
    return tuple(controls)


def step_mask_controls() -> tuple[TouchControl, ...]:
    """Compact mask editor shared by all clocked 16-step effects."""
    controls = list(browser_header_controls())
    top = (
        ("mask_randomize", "REGENERATE"), ("mask_undo", "UNDO"),
        ("mask_reset", "ALL ON"), ("mask_playhead", "RESET"),
    )
    for index, (key, label) in enumerate(top):
        controls.append(TouchControl(
            key, (18 + index * 151, 64, 143, 52), label, "action",
        ))
    for index in range(16):
        column, row = index % 8, index // 8
        controls.append(TouchControl(
            f"mask_step_{index}", (18 + column * 76, 124 + row * 90, 70, 82),
            str(index + 1), "selection", payload=index,
        ))
    bottom = (
        ("mask_all", "ALL"), ("mask_even", "EVEN"),
        ("mask_odd", "ODD"), ("mask_invert", "INVERT"),
    )
    for index, (key, label) in enumerate(bottom):
        controls.append(TouchControl(
            key, (18 + index * 151, 316, 143, 84), label, "action",
        ))
    return tuple(controls)


def loop_controls(layer: int = 0) -> tuple[TouchControl, ...]:
    controls = (
        TouchControl("loop_layer_a", (18, 66, 294, 56), "LAYER A", "selection", payload=0),
        TouchControl("loop_layer_b", (328, 66, 294, 56), "LAYER B", "selection", payload=1),
        TouchControl("loop_progress", (18, 132, 604, 14), "", "status"),
        TouchControl("loop_record", (18, 156, 286, 108), "RECORD", "action"),
        TouchControl("loop_play", (320, 156, 143, 108), "PLAY", "action"),
        TouchControl("loop_overdub", (479, 156, 143, 108), "OVERDUB", "action"),
    )
    quick_labels = ("UNDO", "REVERSE", "FX ROUTE", "1/2 SPEED", "MORE")
    quick = tuple(
        TouchControl(
            f"loop_quick_{index}", (18 + index * 122, 278, 114, 62), label,
            "navigation" if label == "MORE" else "action", payload=index,
        )
        for index, label in enumerate(quick_labels)
    )
    status = TouchControl(
        "loop_status", (18, 352, 430, 64),
        "LAYER B" if layer else "LAYER A", "status",
    )
    source_only = TouchControl(
        "loop_source_only", (460, 352, 162, 64),
        "SOURCE ONLY", "action",
    )
    return controls + quick + (status, source_only)


def loop_tool_controls() -> tuple[TouchControl, ...]:
    controls = list(browser_header_controls())
    labels = (
        ("loop_tool_quantize", "QUANTIZE", "Start and stop boundary"),
        ("loop_tool_bars", "AUTO LENGTH", "Free or 1/2/4/8 bars"),
        ("loop_tool_source", "RECORD SOURCE", "Layer B input source"),
        ("loop_tool_fade", "FADE", "Apply edge fade"),
        ("loop_tool_clear", "CLEAR LAYER", "Hold to erase", "destructive"),
        ("loop_tool_output", "RECORD OUTPUT", "Final stereo WAV"),
    )
    for index, item in enumerate(labels):
        key, label, sublabel, *role = item
        column, row = index % 2, index // 2
        controls.append(TouchControl(
            key, (18 + column * 310, 86 + row * 94, 294, 78), label,
            role[0] if role else "action", sublabel,
        ))
    return tuple(controls)


def mix_controls() -> tuple[TouchControl, ...]:
    labels = (
        ("mix_source", "DRY INPUT", "Input gain and source monitoring", "source_detail"),
        ("mix_fx", "FX RETURN", "Wet mix, space, and Wet Only", "fx_detail"),
        ("mix_layer_a", "LAYER A", "Gain, pan, mute, route, and resample", "layer_a_detail"),
        ("mix_layer_b", "LAYER B", "Gain, pan, mute, source, and bounce", "layer_b_detail"),
        ("mix_master", "MASTER OUTPUT", "Output trim, volume, record, and bypass", "master_detail"),
    )
    controls = []
    quick_labels = ("INPUT", "WET", "MUTE A", "MUTE B", "MUTE")
    for index, (key, label, sublabel, route) in enumerate(labels):
        y = 66 + index * 70
        controls.append(TouchControl(key, (18, y, 516, 62), label,
                                     "navigation", sublabel, route))
        controls.append(TouchControl(f"mix_quick_{index}", (542, y, 80, 62),
                                     quick_labels[index], "action", payload=index))
    return tuple(controls)


def mix_detail_controls(route: str) -> tuple[TouchControl, ...]:
    controls = list(browser_header_controls())
    specs = {
        "source_detail": (
            ("source_input_gain", "INPUT GAIN", "slider"),
            ("source_monitor", "DRY INPUT MONITOR", "action"),
            ("source_demo", "DEMO INPUT", "action"),
            ("source_meter_reset", "RESET PEAK HOLD", "action"),
        ),
        "fx_detail": (
            ("fx_mix", "EFFECT MIX", "slider"),
            ("fx_space", "AMBIENT SPACE", "slider"),
            ("fx_wet_only", "WET ONLY", "action"),
            ("fx_bypass", "BYPASS", "action"),
        ),
        "layer_a_detail": (
            ("layer_a_gain", "LAYER A GAIN", "slider"),
            ("layer_a_pan", "LAYER A PAN", "slider"),
            ("layer_a_mute", "MUTE LAYER A", "action"),
            ("layer_a_monitor", "DIRECT LOOP MONITOR", "action"),
            ("layer_a_resample", "RESAMPLE A THROUGH FX → B", "action"),
        ),
        "layer_b_detail": (
            ("layer_b_gain", "LAYER B GAIN", "slider"),
            ("layer_b_pan", "LAYER B PAN", "slider"),
            ("layer_b_mute", "MUTE LAYER B", "action"),
            ("layer_b_source", "LAYER B RECORD SOURCE", "selection"),
            ("layer_b_bounce", "BOUNCE A + B → B", "action"),
        ),
        "master_detail": (
            ("master_trim", "OUTPUT TRIM", "slider"),
            ("master_volume", "SYSTEM VOLUME", "slider"),
            ("master_record", "RECORD FINAL OUTPUT", "action"),
            ("master_bypass", "BYPASS", "action"),
            ("master_mute", "MASTER MUTE", "action"),
        ),
    }
    if route not in specs:
        raise ValueError(f"invalid mix detail route: {route}")
    items = specs[route]
    if len(items) == 4:
        for index, (key, label, role) in enumerate(items):
            controls.append(TouchControl(
                key, (18, 82 + index * 82, 604, 68), label, role,
            ))
    else:
        for index, (key, label, role) in enumerate(items):
            controls.append(TouchControl(
                key, (18, 70 + index * 69, 604, 60), label, role,
            ))
    return tuple(controls)


def motion_controls(view: int = 0) -> tuple[TouchControl, ...]:
    view = max(0, min(2, int(view)))
    tabs = tuple(
        TouchControl(
            f"motion_tab_{index}", (18 + index * 204, 66, 196, 56), label,
            "selection", payload=index,
        )
        for index, label in enumerate(("ROUTES", "GESTURE", "SCENES"))
    )
    controls = list(tabs)
    if view == 0:
        for index in range(4):
            y = 132 + index * 58
            controls.extend((
                TouchControl(f"motion_source_{index}", (18, y, 130, 52),
                             "SOURCE", "selection", payload=index),
                TouchControl(f"motion_target_{index}", (156, y, 160, 52),
                             "TARGET", "selection", payload=index),
                TouchControl(f"motion_depth_{index}", (324, y, 298, 52),
                             "DEPTH", "slider", payload=index),
            ))
        for index, label in enumerate(("LFO 1", "LFO 2", "RANDOM")):
            controls.append(TouchControl(
                f"motion_clock_{index}", (18 + index * 204, 366, 196, 52),
                label, "selection", payload=index,
            ))
    elif view == 1:
        controls.append(TouchControl("gesture_pad", (18, 132, 414, 220), "", "xy"))
        for index, label in enumerate(("ARM RECORD", "PLAY", "CLEAR", "RESTART")):
            controls.append(TouchControl(
                f"gesture_action_{index}", (446, 132 + index * 58, 176, 52),
                label, "action", payload=index,
            ))
        controls.append(TouchControl("gesture_status", (18, 362, 604, 56), "", "status"))
    else:
        controls.extend((
            TouchControl("scene_capture_a", (18, 136, 178, 64), "CAPTURE A", "action"),
            TouchControl("scene_endpoint_a", (204, 136, 96, 64), "A", "selection"),
            TouchControl("scene_endpoint_b", (308, 136, 96, 64), "B", "selection"),
            TouchControl("scene_capture_b", (412, 136, 210, 64), "CAPTURE B", "action"),
            TouchControl("scene_morph", (18, 214, 604, 66), "SCENE MORPH", "slider"),
            TouchControl("scene_expression", (18, 296, 294, 64), "EXPRESSION", "selection"),
            TouchControl("scene_clear", (328, 296, 294, 64), "CLEAR SCENES", "destructive"),
            TouchControl("scene_status", (18, 374, 604, 44), "", "status"),
        ))
    return tuple(controls)


def midi_controls() -> tuple[TouchControl, ...]:
    controls = [TouchControl("midi_back", (8, 2, 84, 52), "BACK", "navigation")]
    for index in range(4):
        controls.append(TouchControl(
            f"midi_row_{index}", (18, 68 + index * 58, 604, 52),
            "MIDI TARGET", "selection", payload=index,
        ))
    controls.append(TouchControl("midi_page", (18, 302, 604, 52),
                                 "NEXT TARGET PAGE", "navigation"))
    labels = ("LEARN", "MODE", "RANGE", "INVERT", "CLEAR")
    for index, label in enumerate(labels):
        controls.append(TouchControl(
            f"midi_action_{index}", (18 + index * 122, 362, 114, 58),
            label, "action", payload=index,
        ))
    return tuple(controls)


def audio_setup_controls() -> tuple[TouchControl, ...]:
    controls = [
        TouchControl("audio_back", (8, 2, 84, 52), "BACK", "navigation"),
        TouchControl("audio_meters", (18, 70, 604, 58), "LEVEL METERS", "action"),
        TouchControl("audio_input", (18, 140, 604, 58), "INPUT GAIN", "slider"),
        TouchControl("audio_output", (18, 210, 604, 58), "OUTPUT TRIM", "slider"),
        TouchControl("audio_volume", (18, 280, 604, 58), "SYSTEM VOLUME", "slider"),
    ]
    labels = ("DRY INPUT", "DIRECT LOOP", "BYPASS", "MASTER MUTE")
    controls.extend(
        TouchControl(f"audio_action_{index}", (18 + index * 153, 354, 143, 64),
                     label, "action", payload=index)
        for index, label in enumerate(labels)
    )
    return tuple(controls)


def project_controls() -> tuple[TouchControl, ...]:
    controls = [TouchControl("projects_back", (8, 2, 84, 52), "BACK", "navigation")]
    controls.extend(
        TouchControl(f"project_row_{index}", (18, 66 + index * 62, 604, 56),
                     "EMPTY", "selection", payload=index)
        for index in range(4)
    )
    controls.extend((
        TouchControl("project_page", (18, 316, 604, 52), "PROJECT PAGE", "navigation"),
        TouchControl("project_actions", (18, 376, 604, 60), "PROJECT ACTIONS", "navigation"),
    ))
    return tuple(controls)


def project_action_controls() -> tuple[TouchControl, ...]:
    controls = list(browser_header_controls())
    labels = (
        ("project_new", "NEW", "Name and capture"),
        ("project_load", "LOAD", "Restore selected session"),
        ("project_save", "SAVE", "Update active project"),
        ("project_rename", "RENAME", "Touch keyboard"),
        ("project_duplicate", "DUPLICATE", "Create a safe copy"),
        ("project_export", "EXPORT", "Create .pcosm archive"),
        ("project_import", "IMPORT", "Load latest archive"),
        ("project_delete", "DELETE", "Move selected project to trash"),
    )
    for index, (key, label, sublabel) in enumerate(labels):
        column, row = index % 2, index // 2
        controls.append(TouchControl(
            key, (18 + column * 310, 70 + row * 76, 294, 64), label,
            "destructive" if key == "project_delete" else "action", sublabel,
        ))
    return tuple(controls)


def recording_controls() -> tuple[TouchControl, ...]:
    controls = [TouchControl("recordings_back", (8, 2, 84, 52), "BACK", "navigation")]
    controls.extend(
        TouchControl(f"recording_row_{index}", (18, 66 + index * 62, 604, 56),
                     "EMPTY", "selection", payload=index)
        for index in range(4)
    )
    controls.append(TouchControl("recording_page", (18, 316, 604, 52),
                                 "RECORDING PAGE", "navigation"))
    labels = ("PREVIEW", "RENAME", "DELETE", "REFRESH")
    controls.extend(
        TouchControl(f"recording_action_{index}", (18 + index * 153, 376, 143, 60),
                     label, "destructive" if index == 2 else "action", payload=index)
        for index, label in enumerate(labels)
    )
    return tuple(controls)


def reference_controls() -> tuple[TouchControl, ...]:
    controls = [TouchControl("reference_back", (8, 2, 84, 52), "BACK", "navigation")]
    controls.extend(
        TouchControl(f"reference_{index}", (18, 62 + index * 65, 604, 58),
                     f"REFERENCE {index + 1}", "selection", payload=index)
        for index in range(4)
    )
    controls.append(TouchControl("reference_review", (18, 324, 604, 56),
                                 "REVIEW SELECTED", "navigation"))
    controls.append(TouchControl("reference_current", (18, 388, 604, 56),
                                 "RETURN TO USER PRESET", "action"))
    return tuple(controls)


def reference_review_controls() -> tuple[TouchControl, ...]:
    return (
        TouchControl("review_back", (8, 2, 84, 52), "BACK", "navigation"),
        TouchControl("review_previous", (100, 2, 84, 52), "<", "navigation"),
        TouchControl("review_next", (548, 2, 84, 52), ">", "navigation"),
        TouchControl("review_revise", (18, 298, 294, 84), "NEEDS WORK", "destructive"),
        TouchControl("review_pass", (328, 298, 294, 84), "PASS", "action"),
        TouchControl("review_reset", (18, 394, 188, 56), "RESET", "destructive"),
        TouchControl("review_record", (218, 394, 196, 56), "REC OUTPUT", "action"),
        TouchControl("review_done", (426, 394, 196, 56), "DONE", "navigation"),
    )


def sound_home_controls() -> tuple[TouchControl, ...]:
    """Top-level sound choices; presets and effects are parallel workflows."""
    controls = list(browser_header_controls())
    choices = (
        ("sound_edit", "EDIT CURRENT SOUND", "advanced_sound"),
        ("sound_presets", "PRESETS 1–16", "sound_preset"),
        ("sound_effects", "CHOOSE EFFECT", "sound_bank"),
        ("sound_factory", "FACTORY V2 SOUNDS", "factory_sounds"),
        ("sound_legacy", "LEGACY SOUNDS", "legacy_sounds"),
        ("sound_references", "REFERENCE SOUNDS", "reference"),
    )
    for index, (key, label, route) in enumerate(choices):
        controls.append(TouchControl(
            key, (18, 62 + index * 64, 604, 58), label, "navigation",
            payload=route,
        ))
    return tuple(controls)


def factory_sound_controls(page: int, count: int) -> tuple[TouchControl, ...]:
    """Eight-sound page for the immutable Factory V2 bank."""
    page = max(0, int(page))
    start = page * 8
    controls = list(browser_header_controls())
    for offset, index in enumerate(range(start, min(count, start + 8))):
        column, row = offset % 2, offset // 2
        controls.append(TouchControl(
            f"factory_{index}", (18 + column * 310, 64 + row * 66, 294, 58),
            f"FACTORY {index + 1}", "selection", payload=index,
        ))
    controls.extend((
        TouchControl("factory_previous", (18, 328, 294, 58), "PREVIOUS", "navigation"),
        TouchControl("factory_next", (328, 328, 294, 58), "NEXT", "navigation"),
    ))
    return tuple(controls)


def legacy_sound_controls(page: int, count: int) -> tuple[TouchControl, ...]:
    """Four-row, touch-safe browser for the seven retained legacy engines."""
    page = max(0, int(page))
    start = page * 4
    controls = list(browser_header_controls())
    for row, index in enumerate(range(start, min(count, start + 4))):
        controls.append(TouchControl(
            f"legacy_{index}", (18, 64 + row * 66, 604, 58),
            f"LEGACY {index + 1}", "selection", payload=index,
        ))
    controls.extend((
        TouchControl("legacy_previous", (18, 344, 294, 60), "PREVIOUS", "navigation"),
        TouchControl("legacy_next", (328, 344, 294, 60), "NEXT", "navigation"),
    ))
    return tuple(controls)


def sound_browser_controls(
    route: str,
    bank_names: Iterable[str],
    effect_names: Iterable[str] = (),
    variation_names: Iterable[str] = (),
    preset_bank: int = 0,
) -> tuple[TouchControl, ...]:
    if route not in SOUND_ROUTES[1:]:
        raise ValueError(f"invalid sound browser route: {route}")
    controls = list(browser_header_controls())
    if route == "sound_bank":
        for index, label in enumerate(bank_names):
            controls.append(TouchControl(
                f"bank_{index}", (18, 92 + index * 76, 604, 64),
                label, "selection", payload=index,
            ))
    elif route == "sound_effect":
        for index, label in enumerate(effect_names):
            controls.append(TouchControl(
                f"effect_{index}", (18, 118 + index * 82, 604, 68),
                label, "selection", payload=index,
            ))
    elif route == "sound_variation":
        for index, label in enumerate(variation_names):
            controls.append(TouchControl(
                f"variation_{index}", (18, 92 + index * 76, 604, 64),
                label, "selection", payload=index,
            ))
    else:
        controls.append(TouchControl(
            "preset_bank", (18, 82, 604, 54),
            "PRESETS 9–16" if preset_bank else "PRESETS 1–8",
            "selection", payload=preset_bank,
        ))
        gap = 10
        width = (604 - gap * 3) // 4
        for index in range(8):
            row, column = divmod(index, 4)
            slot = preset_bank * 8 + index
            controls.append(TouchControl(
                f"preset_{index}",
                (18 + column * (width + gap), 150 + row * 74, width, 64),
                str(slot + 1), "selection", payload=slot,
            ))
        controls.append(TouchControl(
            "preset_save", (18, 310, 294, 64), "SAVE CURRENT", "action",
        ))
        controls.append(TouchControl(
            "preset_advanced", (328, 310, 294, 64), "ADVANCED SOUND", "navigation",
        ))
    return tuple(controls)


def controls_at(
    controls: Iterable[TouchControl], position: tuple[int, int]
) -> TouchControl | None:
    for control in controls:
        if control.contains(position):
            return control
    return None


def validate_touch_geometry(
    controls: Iterable[TouchControl],
    *,
    minimum_height: int = 52,
    allow_roles: tuple[str, ...] = ("xy", "status"),
) -> list[str]:
    """Return geometry failures for interactive controls."""
    controls = tuple(controls)
    failures: list[str] = []
    for control in controls:
        if control.left < 0 or control.top < 0 or control.right > WIDTH or control.bottom > HEIGHT:
            failures.append(f"{control.key}: outside 640x480")
        if control.role not in allow_roles and control.height < minimum_height:
            failures.append(f"{control.key}: {control.height}px high")
    for index, first in enumerate(controls):
        for second in controls[index + 1:]:
            horizontal = first.left < second.right and second.left < first.right
            vertical = first.top < second.bottom and second.top < first.bottom
            if horizontal and vertical:
                failures.append(f"{first.key}/{second.key}: overlap")
    return failures
