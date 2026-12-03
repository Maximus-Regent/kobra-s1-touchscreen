#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=4 kobra 'cd /useremain/tmp/hotpath && python -B -' <<'PY'
import ctypes
from importlib import import_module
from pathlib import Path
import sys

probe = ctypes.CDLL('/useremain/tmp/hotpath/gil_probe.so')
assert not probe.probe_count()
probe.probe_setup.argtypes = [ctypes.c_size_t]
callback_type = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)
called = []
callback = callback_type(lambda _dev, _data: called.append(True))
probe.probe_setup(ctypes.cast(callback, ctypes.c_void_p).value)
probe.probe_read(None, None)
assert called == [True] and probe.probe_count() == 1
print('ARM GIL shim loaded and called back successfully')
for file in ('schedstat', 'sched'):
    proc = Path('/proc/self') / file
    print(file, proc.read_text().splitlines()[:2] if proc.exists() else 'unavailable')
sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
lv = import_module('lvgl')
assert getattr(lv._lvgl, 'lv_indev_set_read_cb') and lv.ffi.typeof('lv_indev_read_cb_t')
print('ARM LVGL read callback ABI verified')
PY
