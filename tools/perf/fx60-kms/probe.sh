#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
mkdir -p evidence
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra 'grep -q "^fx60-kms " /tmp/panel.lock/owner && mkdir -p /tmp/fx60-kms'
scp -q kms_display.py probe.py kobra:/tmp/fx60-kms/
ssh kobra '
    cd /tmp/fx60-kms
    python probe.py
    for node in /dev/dri/card0 /sys/class/drm/card0-*; do ls -ld "$node"; done
    for path in /sys/kernel/debug/dri/0/summary /sys/kernel/debug/dri/0/state; do
        if [ -r "$path" ]; then cat "$path"; fi
    done
' | tee evidence/inventory.log
arm-linux-gnueabihf-readelf -Ws "${LVGL_WORK:-/home/z/lvglbuild-work}/stock/lvgl-arm-linux-uclibc.so" |
    awk '/lv_linux_(drm|fbdev)/ {print} /GLOBAL.*lv_linux_drm_/ {drm++} END {print "lv_linux_drm API exports:", drm+0}' |
    tee evidence/lvgl-display-symbols.log
