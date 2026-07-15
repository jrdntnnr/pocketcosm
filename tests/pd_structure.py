#!/usr/bin/env python3
"""Validate Pd canvas connection indices without launching Pure Data or DSP."""

import pathlib
import re


ROOT = pathlib.Path(__file__).resolve().parent.parent
CONNECT = re.compile(r"^#X connect (\d+) \d+ (\d+) \d+;")
OBJECT_PREFIXES = (
    "#X obj ", "#X msg ", "#X text ", "#X floatatom ",
    "#X symbolatom ", "#X listbox ",
)


def validate(path):
    stack = []
    errors = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("#N canvas "):
            stack.append({"objects": 0, "line": number})
            continue
        if not stack:
            errors.append(f"{path.name}:{number}: content outside a canvas")
            continue
        if line.startswith("#X restore "):
            if len(stack) < 2:
                errors.append(f"{path.name}:{number}: restore without a subcanvas")
            else:
                stack.pop()
                stack[-1]["objects"] += 1
            continue
        match = CONNECT.match(line)
        if match:
            source, destination = map(int, match.groups())
            count = stack[-1]["objects"]
            if source >= count or destination >= count:
                errors.append(
                    f"{path.name}:{number}: connection {source}->{destination} "
                    f"exceeds {count} objects"
                )
            continue
        if line.startswith(OBJECT_PREFIXES):
            stack[-1]["objects"] += 1
    if len(stack) != 1:
        errors.append(f"{path.name}: unbalanced canvas nesting ({len(stack)})")
    return errors


def main():
    errors = []
    for path in sorted(ROOT.glob("*.pd")):
        errors.extend(validate(path))
    if errors:
        raise SystemExit("\n".join(errors))
    print("Pure Data canvas structure test passed")


if __name__ == "__main__":
    main()
