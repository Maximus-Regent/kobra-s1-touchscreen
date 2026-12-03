#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

rga_commit=2b32edcb97b601b25683e2941d888c8515da6d55
heap_commit=00aee4108ab9ee72f21d0b1ab83fb0afd5cac134
rga=https://raw.githubusercontent.com/airockchip/librga/$rga_commit
heap=https://raw.githubusercontent.com/LuckfoxTECH/luckfox-pico/$heap_commit/sysdrv/source/kernel
mkdir -p .reference/include

fetch() {
    local url=$1 target=$2
    curl -fsSL --retry 2 --max-time 20 "$url" -o "$target.tmp"
    mv "$target.tmp" "$target"
}

fetch "$rga/libs/Linux/gcc-uclib-armhf-c/librga.a" .reference/librga.a
fetch "$rga/COPYING" .reference/librga-LICENSE
fetch "$heap/include/uapi/linux/rk-dma-heap.h" .reference/rk-dma-heap.h
for header in rga.h im2d.h im2d_buffer.h im2d_common.h im2d_mpi.h im2d_single.h im2d_task.h im2d_type.h im2d_version.h; do
    fetch "$rga/include/$header" ".reference/include/$header"
done

sha256sum -c <<'SUMS'
810e0a88c72a9f29319c6164d5885f8e6bb4c35aa3518d4a2c6ce1a1042ef8b2  .reference/librga.a
9108a23f7fdf01510bacb2c51d774ee422bc68c214f03c398e8119f36e722afc  .reference/rk-dma-heap.h
SUMS
