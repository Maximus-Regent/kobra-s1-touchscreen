#!/usr/bin/env bash
set -eu
cd /home/z/kobra/scratch/perf/pipeline
printf 'ARM compilers and libdrm headers\n'
compgen -c | sort -u | grep -E '^arm.*-(gcc|ld)$' || true
command -v clang ld.lld zig || true
ls -d ~/kobra/scratch/perf/lvglbuild/* ~/.cache/*arm* /usr/arm-linux-* /usr/include/libdrm 2>/dev/null || true
printf '\nDevice manifest\n'
find /home/z/kobra/project/model3d/device -name '*manifest*' -print
for variant in light_on light_off; do
    find "/home/z/kobra/project/model3d/device/kobra_combo/$variant" -name '*.png' | wc -l
done
printf '\nRead-only printer preflight\n'
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    echo owner; cat /tmp/panel.lock/owner 2>/dev/null || true
    echo memory; free -m
    df -m /tmp /useremain
    echo framebuffer; cat /sys/class/graphics/fb0/virtual_size /sys/class/graphics/fb0/stride /sys/class/graphics/fb0/pan
    echo capabilities; grep Features /proc/cpuinfo; command -v python; command -v timeout
    echo turntable; ls -l /useremain/tmp/pipeline/turntable/*.raw 2>/dev/null || true
    echo state; wget -q -T 5 -O - "http://127.0.0.1:7125/printer/objects/query?print_stats=state"
'
