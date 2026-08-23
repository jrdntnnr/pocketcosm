#!/usr/bin/env python3
"""Generate one deterministic Pd render fixture for a Factory V2 sound."""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pocketcosm_effects import effect_name  # noqa: E402
from pocketcosm_factory import (  # noqa: E402
    factory_bridge_values,
    factory_identity,
    factory_pattern,
    factory_preset,
)
from pocketcosm_steps import MaskPatternState, SeqPatternState, StepPatternState  # noqa: E402


def receiver(key):
    if key == "onset":
        return "pc-onset-sensitivity"
    return "pc-" + key.replace("_", "-")


def pattern_values(slot):
    identity = factory_identity(slot)
    pattern = factory_pattern(slot)
    if pattern is None:
        return {}
    if identity == (2, 2):
        return StepPatternState(pattern).bridge_values()
    if identity == (0, 1):
        return SeqPatternState(pattern).bridge_values()
    return MaskPatternState(pattern).bridge_values(effect_name(identity))


def pd_message(values):
    return " ".join(
        f"\\; {receiver(key)} {float(value):.9g}"
        for key, value in values.items()
    )


def fixture(slot, wav):
    preset = factory_preset(slot)
    values = dict(factory_bridge_values(slot))
    values.update(pattern_values(slot))
    deep = pd_message(values)
    wav = str(pathlib.Path(wav).resolve())
    return f"""#N canvas 60 60 940 620 10;
#X obj 20 20 pt-engine;
#X obj 20 70 r~ pc-out-l;
#X obj 160 70 r~ pc-out-r;
#X obj 20 110 writesf~ 2;
#X obj 340 20 loadbang;
#X obj 340 50 delay 100;
#X msg 340 80 \\; pc-demo 1 \\; pc-input-gain 1 \\; pc-output-gain 1 \\; pc-master-volume 1 \\; pc-persistence-gain 1 \\; pc-source-monitor 0 \\; pc-loop-monitor 0 \\; pc-loop-play 0 \\; pc-freeze 0 \\; pc-bypass 0 \\; pc-factory-v2-recall {slot} \\; pd dsp 1;
#X obj 340 120 delay 180;
#X msg 340 150 \\; pc-mode {preset.mode} \\; pc-variant {preset.variant} \\; pc-effect-variation {preset.variation} {deep};
#X obj 340 190 delay 350;
#X msg 340 220 open -bytes 2 {wav} \\, start;
#X obj 600 190 delay 1800;
#X msg 600 220 \\; pc-onset 1;
#X obj 340 270 delay 5350;
#X obj 340 300 t b b;
#X msg 410 330 stop;
#X obj 340 330 delay 100;
#X msg 340 360 \\; pd quit;
#X connect 1 0 3 0;
#X connect 2 0 3 1;
#X connect 4 0 5 0;
#X connect 4 0 7 0;
#X connect 4 0 9 0;
#X connect 4 0 11 0;
#X connect 4 0 13 0;
#X connect 5 0 6 0;
#X connect 7 0 8 0;
#X connect 9 0 10 0;
#X connect 10 0 3 0;
#X connect 11 0 12 0;
#X connect 13 0 14 0;
#X connect 14 1 15 0;
#X connect 14 0 16 0;
#X connect 15 0 3 0;
#X connect 16 0 17 0;
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("slot", type=int)
    parser.add_argument("wav")
    parser.add_argument("patch", type=pathlib.Path)
    args = parser.parse_args()
    if not 0 <= args.slot < 16:
        raise SystemExit("Factory V2 slot must be 0..15")
    args.patch.write_text(fixture(args.slot, args.wav), encoding="utf-8")


if __name__ == "__main__":
    main()
