#!/bin/bash
ssh kobra 'python -c "
import importlib
for m in (\"PIL\",\"numpy\",\"zlib\",\"array\",\"ctypes\"):
    try:
        importlib.import_module(m); print(m, \"yes\")
    except Exception as e: print(m, \"no\", e)
"; which convert magick pngtopnm gm 2>/dev/null; ls /ac_lib/lib/third_bin/ | head -40; python -c "import sys; print(sys.version)"'
