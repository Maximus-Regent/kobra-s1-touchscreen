#!/bin/bash
# Collect read-only printer and stock ABI evidence on the workstation.
set -euo pipefail
cd "$(dirname "$0")"
printer=${PRINTER_SSH:-kobra}
work=${LVGL_WORK:-$HOME/lvglbuild-work}
ui=/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl
lib=lvgl-arm-linux-uclibc.so
mkdir -p "$work/stock" results

ssh -o ConnectTimeout=5 "$printer" 'set -e
    sed "/^Serial[[:space:]]*:/d" /proc/cpuinfo
    uname -m
    nproc
    free -m
    df -k /tmp
    for f in /sys/class/graphics/fb0/bits_per_pixel /sys/class/graphics/fb0/stride \
             /sys/class/graphics/fb0/virtual_size /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq \
             /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor; do
        if [ -r "$f" ]; then printf "%s " "$f"; cat "$f"; fi
    done
    ls -l /useremain/rinkhals/.current/lib/*uClibc*
    cat /tmp/panel.lock/owner 2>/dev/null || true
' > results/printer.txt
for entry in __init__.py "$lib"; do
    ssh "$printer" "cat '$ui/$entry'" > "$work/stock/$entry.tmp"
    mv "$work/stock/$entry.tmp" "$work/stock/$entry"
done
ssh "$printer" 'PYTHONDONTWRITEBYTECODE=1 python -' < abi_table.py > results/cffi-layout.json
readelf -W -h -A -d -p .comment "$work/stock/$lib" > results/stock-elf.txt
strings "$work/stock/$lib" | awk '/^LVGL v?[0-9]|^9\.[0-9]+\.[0-9]+/' >> results/stock-elf.txt
(cd "$work/stock" && sha256sum __init__.py "$lib") > results/stock-sha256.txt
cat results/printer.txt results/stock-sha256.txt
