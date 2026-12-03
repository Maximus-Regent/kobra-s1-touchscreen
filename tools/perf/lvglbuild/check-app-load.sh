#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
remote=/useremain/tmp/lvglbuild
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 "${PRINTER_SSH:-kobra}")
diff_status=0
diff -u --label a/main.py --label b/main.py ../baseline/main.py main.py > PATCH.diff || diff_status=$?
test "$diff_status" = 1
patch --dry-run -d ../baseline -p1 < PATCH.diff

"${ssh_cmd[@]}" "set -e; test ! -L '$remote'; test ! -L '$remote/load-check'; mkdir -p '$remote'/load-check/artifacts/tuned/lvgl"
tar -cf - main.py artifacts/tuned/lvgl | "${ssh_cmd[@]}" "tar -xf - -C '$remote'/load-check"
"${ssh_cmd[@]}" "cd '$remote'/load-check && PYTHONDONTWRITEBYTECODE=1 python -" <<'PY' | tee results/app-load.txt
import os
from pathlib import Path
import subprocess
import sys

app = Path.cwd()
stock = Path('/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl').resolve()
package = app / 'artifacts/tuned/lvgl'
lib = 'lvgl-arm-linux-uclibc.so'
marker = 'from moon import Moon, parse_hex'
# Execute the real import path without configuring logging or starting the app.
code = '''
from pathlib import Path
__file__ = str(Path('main.py').resolve())
exec(Path(__file__).read_text().split('from moon import Moon, parse_hex', 1)[0], globals())
print(lv._library_path)
'''
if marker not in (app / 'main.py').read_text():
    raise SystemExit('Could not locate the import section')

def check(label, expected, stock_override='0'):
    env = dict(os.environ, KOBRA_LVGL_STOCK=stock_override)
    path = subprocess.check_output([sys.executable, '-c', code], env=env, text=True).strip()
    if Path(path).resolve() != expected:
        raise SystemExit(f'{label}: got {path}, expected {expected}')
    print(f'{label}: {path}', flush=True)

check('Private package', package / lib)
check('Stock override', stock / lib, '1')
binary = package / lib
backup = package / (lib + '.test-backup')
binary.rename(backup)
try:
    check('Missing private binary', stock / lib)
    binary.write_bytes(b'Test of an invalid ELF')
    check('Invalid private binary', stock / lib)
finally:
    backup.replace(binary)
PY
