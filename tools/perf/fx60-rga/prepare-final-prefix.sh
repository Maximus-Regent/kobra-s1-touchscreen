#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
destination=${1:?Provide a fresh private prefix directory}
base=../../integ/sprint-stack/L8-k3pid-nice-viewdeadline-mmu
capture=../instant-nav/PATCH-FRESH-HERO-CAPTURE-INTEG.diff
printf '%s  %s\n' a54ae21e5c87c50a778fcec16f6523e77b2114cddc7dc54c647a8cb77073d746 "$base/SHA256SUMS" \
    29f542c9122fcc558e69ab6db46d1210a29b4a1551504e1483d09ee2551e8c0b "$capture" | sha256sum --check --status
(cd "$base/app" && sha256sum --quiet -c ../SHA256SUMS)
mkdir "$destination"
cp -a "$base"/app/. "$destination/"
patch --batch --fuzz=0 -p1 -d "$destination" < "$capture"
