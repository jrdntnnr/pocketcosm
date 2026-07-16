#!/usr/bin/env python3
"""Ensure every primary ambient control reaches meaningful DSP behavior."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def require(text, token, label):
    if token not in text:
        raise AssertionError(f"{label} is not connected: {token}")


def main():
    core = (ROOT / "pt-ambient-core.pd").read_text(encoding="utf-8")
    scheduler = (ROOT / "pt-ambient-scheduler.pd").read_text(encoding="utf-8")
    memory = (ROOT / "pt-ambient-memory.pd").read_text(encoding="utf-8")
    output = (ROOT / "pt-output.pd").read_text(encoding="utf-8")
    ui = (ROOT / "pocketcosm-ui.py").read_text(encoding="utf-8")

    require(memory, "r pc-ambient-capture;", "CAPTURE reservoir gate")
    require(scheduler, "r pc-ambient-time;", "TIME voice scheduler")
    require(scheduler, "r pc-ambient-evolution;", "EVOLUTION cadence")
    require(core, "r pc-ambient-regenerate;", "REGENERATE loop gain")
    require(core, "r pc-ambient-space;", "SPACE plate controls")
    require(core, "r pc-tone;", "TONE ambient filter")
    if core.count("*~ 1.8;") != 2:
        raise AssertionError("stereo Ambient Core output makeup is missing")
    require(ui, '("mix", "MIX", 0, 1, TEAL', "MIX performance fader")
    require(output, "r pc-mix;", "MIX equal-power control")
    for connection in ("#X connect 119 0 121 1;", "#X connect 120 0 122 1;",
                       "#X connect 121 0 39 0;", "#X connect 122 0 40 0;",
                       "#X connect 33 0 39 1;", "#X connect 33 0 40 1;"):
        require(output, connection, "MIX ambient wet path")

    # TONE must shape both what the player hears and what is retained. The
    # relevant final low-pass objects are 22/23 and loop low-passes are 46/47.
    for connection in ("#X connect 103 0 22 1;", "#X connect 103 0 23 1;",
                       "#X connect 106 0 46 1;", "#X connect 106 0 47 1;"):
        require(core, connection, "TONE signal path")
    require(core, "min(max($f1*2.35\\,350)\\,16000)", "audible tone range")
    require(core, "min(max($f1*1.45\\,250)\\,12000)", "regeneration tone range")

    # All primary controls must remain visible on the focused performance page.
    ui_tokens = {
        "CAPTURE": '"CAPTURE"', "TIME": '"TIME"',
        "EVOLUTION": '"EVOLUTION →"', "REGENERATE": '"REGENERATE"',
        "SPACE": '"SPACE"', "TONE": '"TONE"', "MIX": '"MIX"',
    }
    for label, token in ui_tokens.items():
        require(ui, token, f"{label} UI")

    print("Ambient primary-control DSP test passed")


if __name__ == "__main__":
    main()
