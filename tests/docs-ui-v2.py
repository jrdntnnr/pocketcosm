#!/usr/bin/env python3
"""Keep user-facing instructions aligned with the four-workspace UI."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    references = (ROOT / "FACTORY_SOUNDS.md").read_text(encoding="utf-8")
    assessment = (ROOT / "UX-ASSESSMENT.md").read_text(encoding="utf-8")
    function_map = (ROOT / "UX-FUNCTION-MAP.md").read_text(encoding="utf-8")
    readme_words = " ".join(readme.split())
    reference_words = " ".join(references.split())

    for route in ("Play", "Loop", "Motion", "Mix", "Menu / Library",
                  "Menu / MIDI", "Menu / Audio & System", "Menu / Exit"):
        if route not in readme_words:
            raise AssertionError(f"README lacks current route: {route}")
    if "MENU → LIBRARY → REFERENCE SOUNDS" not in reference_words:
        raise AssertionError("reference listening guide does not use the v2 Library route")
    if "tests/rendered-factory-references.sh infinite-glass" not in references:
        raise AssertionError("reference listening guide omits actual factory-row rendering")
    if "Review Selected" not in references or "Return to User Slot" not in references:
        raise AssertionError("reference guide omits the focused listening workflow")
    for workflow in ("Sounds home", "Advanced Sound", "Save Slot",
                     "Choose Effect", "every slot recalls its own effect",
                     "editor changes with the recalled effect"):
        if workflow not in readme:
            raise AssertionError(f"README lacks the preset editing model: {workflow}")
    if "Bank → Effect → Variation → Preset" in readme:
        raise AssertionError("README still presents global presets as children of an effect")
    for stale in ("Open **EDIT", "Open EDIT", "MOTION / MIDI", "MIX / PRINT",
                  "RECORDINGS Loop tab", "EXIT button in the top-right"):
        if stale in readme_words or stale in reference_words:
            raise AssertionError(f"retired UI instruction remains: {stale}")
    for root in ("Play", "Loop", "Motion", "Mix"):
        if root not in assessment or root.upper() not in function_map:
            raise AssertionError(f"UX evidence does not cover {root}")
    if "Presets are parallel to effect construction" not in assessment:
        raise AssertionError("UX assessment does not explain the complete-preset model")
    print("UI v2 documentation consistency test passed")


if __name__ == "__main__":
    main()
