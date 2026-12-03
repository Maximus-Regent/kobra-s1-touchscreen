#!/bin/bash
set -eu
cd "$(dirname "$0")"
grep -E ' [[:space:]]*(lvgl|cffi|pycparser)(\.|$)' importtime.log || :
find ../../rk -maxdepth 4 -type f \( -iname '*lvgl*' -o -name '__init__.py' \) -print | head -45
grep -n -e 'ffi.cdef' -e '\.verify(' -e '\.compile(' -e '\.dlopen(' -e 'import.*_abi' /home/z/design-host/pylv/lvgl/__init__.py | cut -c1-200 | head -12
grep -n -e '\.cdef(' -e '\.verify(' -e '\.compile(' -e 'socket.socket(' -e 'connect(' -e '/dev/dri' -e flock l8-base/*.py | cut -c1-230
command -v python3.11 || :
/home/z/venv-design/bin/python3 -V
