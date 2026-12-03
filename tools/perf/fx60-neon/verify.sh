#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash make-patch.sh
for script in ./*.sh; do bash -n "$script"; done
python3 - <<'PY'
import ast
from pathlib import Path
for path in Path('.').glob('*.py'):
    ast.parse(path.read_bytes(), filename=str(path))
PY
cc -O3 -Wall -Wextra -Werror -fPIC -shared fx60.c -o build/libfx60-host.so
python3 -B check-rows.py build/libfx60-host.so
cc -O2 -Wall -Wextra -Werror -Dioctl=fx_test_ioctl fx60.c check-scanout.c -o build/check-scanout
build/check-scanout
