#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
compiler=arm-linux-gnueabihf-gcc
if ! command -v "$compiler" >/dev/null; then
    sudo -n apt-get install -y gcc-arm-linux-gnueabihf
fi
"$compiler" -O3 -Werror -Wall -Wextra -shared -fPIC -nostdlib -ffreestanding \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard \
    -Wl,-z,defs,--hash-style=both -o fb_rotate.so fb_rotate.c
file fb_rotate.so
arm-linux-gnueabihf-readelf -d fb_rotate.so
