#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_dir"

bash -n build-dsp.sh launch-pocketcosm.sh restore-desktop-audio.sh \
  toggle-pocketcosm.sh tests/pd-load.sh
python3 -m py_compile pocketcosm-ui.py
git diff --check
tests/pd-load.sh
