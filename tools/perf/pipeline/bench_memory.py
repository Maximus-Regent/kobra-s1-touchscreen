"""Abort a printer experiment before consuming the shared memory reserve."""
from pathlib import Path


def require_headroom(extra_kib=0):
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            kib = int(line.split()[1])
            if kib <= 60 * 1024 + extra_kib:
                raise RuntimeError(f'Panel test stopped at {kib / 1024:.1f} MiB MemAvailable')
            return kib
    raise RuntimeError('Cannot check MemAvailable')
