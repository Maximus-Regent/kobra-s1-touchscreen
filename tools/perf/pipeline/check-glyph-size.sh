#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
binary=$(mktemp results/lvgl-font.XXXXXX)
trap 'rm -f -- "$binary"' EXIT
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    [ ! -d /tmp/panel.lock ] || exit 75
    cat /useremain/rinkhals/.current/opt/rinkhals/ui/lvgl/lvgl-arm-linux-uclibc.so
' > "$binary"
arm-linux-gnueabihf-objdump -d --disassemble=lv_tiny_ttf_create_file "$binary" |
    tee results/stock-lvgl-font-abi.txt
