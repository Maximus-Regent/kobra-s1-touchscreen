#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
baseline=$(realpath ../../integ/stack/L17.2/app)
candidate=$(realpath "${1:-adaptive-r3-candidate}")
vendor=$(realpath ../../integ/evidence/arm-scaler)
runtime=$vendor/rinkhals-python
sysroot=/home/z/memory-busybox-sysroot
image=$(realpath ../../integ/evidence/panel-design-adaptive-l172-retry/stage.7mf1UV/gcodes/grow-000.png)
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT

python=/home/z/venv-design/bin/python
"$python" -B check-r3-pixels.py "$baseline" "$image" > "$work/base"
"$python" -B check-r3-pixels.py "$candidate" "$image" > "$work/r3"
head -n 1 "$work/r3" | diff - "$work/base"
printf '%s\n' 'Host pixel hashes match L17.2'
tail -n 1 "$work/r3"

printf '%s\n' 'ARM/uClibc layout phase RSS_KiB shared_pixel_KiB shared_pixel_VMA_count'
"$python" -B check-r3-uclibc-maps.py host qemu-arm -cpu cortex-a7 -L "$sysroot" \
    -E "LD_LIBRARY_PATH=$runtime/usr/lib:$vendor:$sysroot/lib:/home/z/lvglbuild-work/sysroot/lib" \
    "$runtime/usr/bin/python3.11" -B
