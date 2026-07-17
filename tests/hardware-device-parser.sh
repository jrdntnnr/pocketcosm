#!/bin/bash
set -euo pipefail

project_dir="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../pocketcosm-audio-devices.sh
source "$project_dir/pocketcosm-audio-devices.sh"

pocket_master='card 3: Master [Pocket Master], device 0: USB Audio [USB Audio]'
result=$(printf '%s\n' "$pocket_master" | pocketcosm_first_capture_pair)
test "$result" = "3 0"

multiple_devices='card 0: HDMI [HDMI Capture], device 0: HDMI [HDMI]
card 7: Interface With Spaces [Interface With Spaces], device 12: USB Audio [USB Audio]'
result=$(printf '%s\n' "$multiple_devices" | pocketcosm_first_capture_pair)
test "$result" = "7 12"

no_capture='**** List of CAPTURE Hardware Devices ****'
result=$(printf '%s\n' "$no_capture" | pocketcosm_first_capture_pair)
test -z "$result"

printf 'ALSA capture-device parser test passed\n'
