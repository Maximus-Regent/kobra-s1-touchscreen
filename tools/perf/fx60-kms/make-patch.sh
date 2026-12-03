#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
files=(main.py kms_display.py kms_motion.py kms_pixels.c)
{
    for name in "${files[@]}"; do
        before=pipeline-base/$name
        if [[ ! -f $before ]]; then before=/dev/null; fi
        diff -u --label "a/$name" "$before" --label "b/$name" "$name" || [[ $? == 1 ]]
    done
} > PATCH.diff
mkdir -p build/patch-check
cp pipeline-base/{main.py,kms_display.py} build/patch-check/
rm -f build/patch-check/{kms_motion.py,kms_pixels.c}
patch -d build/patch-check -p1 < PATCH.diff
for name in "${files[@]}"; do cmp "$name" "build/patch-check/$name"; done
