#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
track=$PWD
app=$(realpath "${1:-budget-l11-candidate}")
vendor=$(realpath ../../integ/evidence/arm-scaler)
runtime=$vendor/rinkhals-python
sysroot=/home/z/memory-busybox-sysroot
work=$(mktemp -d /tmp/budget-trim.XXXXXX)
trap 'rm -r -- "$work"' EXIT
truncate -s $((30 * 256 * 1024)) "$work/pixels"
echo 'layout phase qemu_RSS_KiB guest_arena_B guest_mmap_B guest_malloc_used_B guest_top_B'
for iteration in 1 2; do
    for layout in mapped anonymous fragmented; do
        qemu-arm -cpu cortex-a7 -L "$sysroot" \
            -E "LD_LIBRARY_PATH=$runtime/usr/lib:$vendor:$sysroot/lib:/home/z/lvglbuild-work/sysroot/lib" \
            -E "PYTHONPATH=$app" "$runtime/usr/bin/python3.11" -B \
            "$track/check-print-trim.py" "$layout" "$work/pixels"
    done
done
