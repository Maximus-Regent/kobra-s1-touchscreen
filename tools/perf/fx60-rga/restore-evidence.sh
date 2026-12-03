#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=results/first
ssh -o BatchMode=yes -o ConnectTimeout=7 kobra 'set -e
    python - <<'"'"'PY'"'"'
import fcntl, os
from pathlib import Path
fd = os.open("/tmp", os.O_RDONLY | os.O_DIRECTORY)
try:
    fcntl.flock(fd, fcntl.LOCK_EX)
    lock = Path("/tmp/panel.lock")
    if lock.is_dir() and not any(lock.iterdir()):
        lock.rmdir()
        print("Removed the empty lock directory left by the unavailable rmdir command")
finally:
    os.close(fd)
PY
    date
    grep -E "^MemAvailable:|^Cma" /proc/meminfo
    ps | awk '\''/[K]3SysUi|[p]ython main[.]py|[m]jpg_streamer/ {print $1, $2, $3, $4, $5}'\''
    if test -r /proc/rk_dma_heap/alloc_bitmap; then cat /proc/rk_dma_heap/alloc_bitmap; else echo "CMA allocation bitmap unavailable"; fi
    grep -i rga /proc/interrupts' | tee "$out/resident-cma.log"
