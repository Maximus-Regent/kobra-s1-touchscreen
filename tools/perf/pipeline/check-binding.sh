#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'PYTHONDONTWRITEBYTECODE=1 python -' <<'PY'
import ctypes
import sys

sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
import lvgl as lv

print(lv._library_path)
library = ctypes.CDLL(lv._library_path)
for symbol in ('lv_snapshot_take', 'lv_snapshot_take_to_draw_buf', 'lv_image_decoder_open',
               'lv_image_decoder_close', 'lv_image_set_src', 'lv_image_cache_drop',
               'lv_draw_sw_rotate', 'lv_tick_get', 'lv_draw_buf_width_to_stride',
               'lv_evdev_get_fd', 'lodepng_decode_memory'):
    print(symbol, hasattr(lv._lvgl, symbol), hasattr(library, symbol))
for typ in ('lv_evdev_t', 'lv_image_dsc_t', 'lv_image_decoder_dsc_t', 'lv_draw_buf_t'):
    try:
        print(typ, lv.ffi.sizeof(typ), [name for name, _ in lv.ffi.typeof(typ).fields])
    except (TypeError, lv.ffi.error) as exc:
        print(typ, type(exc).__name__)
print('format', lv.COLOR_FORMAT.RGB888.value, lv.COLOR_FORMAT.RGB565.value, lv.COLOR_FORMAT.ARGB8888.value)
PY
