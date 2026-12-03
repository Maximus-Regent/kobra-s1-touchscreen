"""Compile-time checks for binding constants and the known data export."""

import json
import os
from pathlib import Path
import subprocess
import sys


WORK = Path(os.environ.get('LVGL_WORK', Path.home() / 'lvglbuild-work')).resolve()
mode = sys.argv[1]
dump = json.loads(Path('cffi_dump.json').read_text())
flags = [
    'clang-18', '-target', 'armv7a-unknown-linux-gnueabihf', f'--sysroot={WORK}/sysroot',
    '-mcpu=cortex-a7', '-mfloat-abi=hard', '-fno-short-enums', '-DLV_CONF_INCLUDE_SIMPLE',
    '-nostdlibinc', '-isystem', f'{WORK}/sysroot/usr/include', '-I', f'{WORK}/{mode}',
    '-I', f'{WORK}/lvgl-src', '-x', 'c', '-fsyntax-only', '-ferror-limit=0', '-',
]
lines = ['#include "lvgl.h"', '#include "lvgl_private.h"']
for name, value in dump['consts'].items():
    if name == 'lv_style_const_prop_id_inv':
        # The binding exposes this extern as an int. Assert its initializer value.
        lines.append('_Static_assert(__builtin_types_compatible_p('
                     '__typeof__(&lv_style_const_prop_id_inv), const lv_style_prop_t *), '
                     '"lv_style_const_prop_id_inv type");')
        name = 'LV_STYLE_PROP_INV'
    lines.append(f'_Static_assert(({name}) == ({value}), "{name}");')
subprocess.run(flags, input='\n'.join(lines), text=True, check=True)
print(f'Checked {len(dump["consts"])} constants against the ARM headers')
