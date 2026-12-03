#!/bin/bash
# Python package dir for the host build: the stock binding (byte-identical) + the x86 .so under the name it loads.
set -e
P=/home/z/design-host/pylv/lvgl
mkdir -p $P
cp /home/z/kobra/scratch/rk/files_3-rinkhals_opt_rinkhals_ui_lvgl___init__.py $P/__init__.py
ln -sfn /home/z/design-host/liblvgl-host.so $P/lvgl-arm-linux-uclibc.so
cd /tmp && /home/z/venv-design/bin/python -c "
import sys; sys.path.insert(0, '/home/z/design-host/pylv')
import lvgl as lv
lv.init()
d = lv.display_create(800, 480)
print('ok', d, lv.ffi.sizeof('lv_image_dsc_t'), lv.ffi.sizeof('lv_area_t'))
"
