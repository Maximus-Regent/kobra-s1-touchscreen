#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
sh -n run_panel.sh
files=(run_panel.sh panel_bench.py turntable_bench.py turntable.py thumb_pixels.py drm_flip.py fbdev_180.py kms_display.py)
tar -cf - "${files[@]}" | ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    set -eu
    cd /tmp/pipeline
    mkdir -p .incoming
    tar -xf - -C .incoming
    sh -n .incoming/run_panel.sh
    if [ "$(cut -d " " -f 1 /tmp/panel.lock/owner 2>/dev/null || true)" != pipeline ]; then
        for file in .incoming/*; do mv "$file" .; done
    fi
'
