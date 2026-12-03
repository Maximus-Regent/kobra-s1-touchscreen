#!/bin/bash
set -e
ssh -o ConnectTimeout=5 kobra 'python -' <<'PY'
import ctypes
import ctypes.util
import os
import sys
from pathlib import Path
sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
import lvgl as lv
print('fadvise', hasattr(os, 'posix_fadvise'), 'libz', ctypes.util.find_library('z'))
print('binding COLOR_DEPTH', getattr(lv, 'COLOR_DEPTH', None))
for sym in ('lv_image_cache_drop', 'lv_image_decoder_open', 'lv_image_set_src', 'lv_image_set_blend_mode'):
    print(sym, hasattr(lv._lvgl, sym))
print('lv_image_dsc_t', [name for name, _ in lv.ffi.typeof('lv_image_dsc_t').fields])
print('lv_draw_buf_t', [name for name, _ in lv.ffi.typeof('lv_draw_buf_t').fields])
print('lock', Path('/tmp/panel.lock/owner').read_text().strip() if Path('/tmp/panel.lock/owner').exists() else 'free')
for name in ('/tmp/kobra-ui.pid', '/tmp/kobra-ui-app.pid'):
    path = Path(name)
    if path.exists():
        print(path.name, path.read_text().strip())
for process in Path('/proc').iterdir():
    if not process.name.isdigit():
        continue
    try:
        command = (process / 'cmdline').read_bytes().split(b'\0')
        if b'main.py' in command or b'kobra-ui.sh' in command:
            ppid = next(line for line in (process / 'status').read_text().splitlines() if line.startswith('PPid:'))
            print(process.name, ppid, (process / 'cwd').readlink(), command[:3])
    except OSError:
        pass
PY
