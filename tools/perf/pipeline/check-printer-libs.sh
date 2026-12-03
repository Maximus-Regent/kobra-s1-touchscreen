#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'python -' <<'PY'
import ctypes
import glob
import os
from pathlib import Path

for root in ('/lib', '/usr/lib', '/ac_lib/lib', '/useremain/rinkhals/.current/usr/lib'):
    for prefix in ('libpng', 'libdrm'):
        print(root, prefix, glob.glob(f'{root}/**/{prefix}*.so*', recursive=True))

for comm in Path('/proc').glob('[0-9]*/comm'):
    try:
        if comm.read_text().strip() != 'K3SysUi':
            continue
        paths = []
        for fd in (comm.parent / 'fd').iterdir():
            try:
                target = os.readlink(fd)
            except FileNotFoundError:
                continue
            if target.startswith(('/dev/dri/', '/dev/fb')):
                paths.append(target)
        print('K3SysUi display handles', paths)
    except FileNotFoundError:
        pass

try:
    library = ctypes.CDLL('libdrm.so.2')
    library.drmGetCap.argtypes = (ctypes.c_int, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64))
    fd = os.open('/dev/dri/card0', os.O_RDONLY)
    try:
        for label, capability in (('Dumb buffers', 1), ('Monotonic vblank', 6), ('Async page flip', 7)):
            value = ctypes.c_uint64()
            ret = library.drmGetCap(fd, capability, ctypes.byref(value))
            print(label, ret, value.value)
        print('DRM master on new fd', library.drmIsMaster(fd))
    finally:
        os.close(fd)
except (AttributeError, OSError) as exc:
    print(exc)
PY
