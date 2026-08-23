#!/usr/bin/env python3
"""Validate onset- and energy-aware protected reservoir capture."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    memory = (ROOT / "pt-ambient-memory.pd").read_text(encoding="utf-8")
    for bus in ("r~ pc-dry-l;", "r~ pc-dry-r;"):
        if bus not in memory:
            raise AssertionError(f"Ambient Core does not capture the complete pre-FX bus: {bus}")
    if "r~ pc-source-l;" in memory or "r~ pc-source-r;" in memory:
        raise AssertionError("Ambient Core still excludes PRE-FX loop material")
    for token in ("env~ 1024;", "r pc-onset;", "delay 1200;",
                  "pt-ambient-capture-policy;",
                  "r pc-freeze;", "r pc-ambient-capture;"):
        if token not in memory:
            raise AssertionError(f"protected capture path is missing: {token}")
    for connection in ("#X connect 7 0 48 0;", "#X connect 47 0 48 1;",
                       "#X connect 48 0 16 1;", "#X connect 48 0 17 1;",
                       "#X connect 11 0 18 1;", "#X connect 15 0 20 1;"):
        if connection not in memory:
            raise AssertionError(f"capture authority/order is broken: {connection}")
    if "#X connect 7 0 16 1;" in memory or "#X connect 7 0 17 1;" in memory:
        raise AssertionError("source capture still bypasses the onset window combiner")
    if "msg 700 180 stop;" not in memory:
        raise AssertionError("repeated onsets cannot retrigger the capture window safely")
    policy = (ROOT / "pt-ambient-capture-policy.pd").read_text(encoding="utf-8")
    if ("r pc-ambient-capture-policy;" not in policy
            or r"if($v3<0.5\,max($v1\,$v2)" not in policy
            or r"if($v3<2.5\,1\,0)" not in policy):
        raise AssertionError("capture policy does not implement Always/Onset/Manual/Hold")
    hold_writer = ("expr if($f3>0\\,if(($f1>55)||($f2>55)\\,1\\,0)\\,"
                   "if(round($f4)==1\\,if(($f1>44)||($f2>44)\\,1\\,0)\\,"
                   "if(round($f4)==2\\,if(($f1>50)||($f2>50)\\,1\\,0)\\,"
                   "if(round($f4)==3\\,if(($f1>42)||($f2>42)\\,1\\,0)\\,"
                   "if(($f1>48)||($f2>48)\\,1\\,0)))));")
    if (hold_writer not in memory or "#X connect 8 0 36 2;" not in memory
            or "r pc-ambient-profile;" not in memory
            or "#X connect 51 0 36 3;" not in memory):
        raise AssertionError("reservoir writer lacks profile-aware normal and Hold protection")
    if "s pc-ambient-write-active;" not in memory or "#X connect 37 0 52 0;" not in memory:
        raise AssertionError("reservoir writer does not publish actual written history")
    print("Ambient onset-aware capture test passed")


if __name__ == "__main__":
    main()
