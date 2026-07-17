#!/bin/bash

# Parse the first non-HDMI ALSA capture row from `arecord -l` input and emit
# "CARD DEVICE". ALSA card names may contain spaces, so positional fields are
# not stable; the `card N:` and `device N:` markers are.
pocketcosm_first_capture_pair() {
  awk '
    /^card [0-9]+:.*device [0-9]+:/ && $0 !~ /HDMI|Pico/ {
      card = $0
      sub(/^card /, "", card)
      sub(/:.*/, "", card)
      device = $0
      sub(/^.*device /, "", device)
      sub(/:.*/, "", device)
      if (card ~ /^[0-9]+$/ && device ~ /^[0-9]+$/) {
        print card " " device
        exit
      }
    }
  '
}
