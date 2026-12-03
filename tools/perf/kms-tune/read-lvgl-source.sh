#!/bin/bash
set -eu
cd "$(dirname "$0")"
stock=../../rk/files_3-rinkhals_opt_rinkhals_ui_lvgl___init__.py
wc -c "$stock" l8-base/main.py base/main.py
awk 'NR <= 105 { print substr($0, 1, 155) }' "$stock"
grep -n -e 'cffi' -e '\.cdef(' -e 'verify' -e 'compile(' -e '\.dlopen(' "$stock" | cut -c1-200 | head -30
sed -n '1,116p' l8-base/heap_trim.py
find /home/z/lvglbuild-work -maxdepth 4 -type f \( -name python3 -o -name python3.11 -o -name 'libpython3.11.so*' \) -print | head -20
