#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
from pathlib import Path

for path in Path('.').glob('*.py'):
    compile(path.read_bytes(), str(path), 'exec')
PY
bash -n panel_session.sh
sh -n panel_remote.sh
diff -u --label a/main.py --label b/main.py ../baseline/main.py main.py > PATCH.diff || [[ $? == 1 ]]
diff -u --label /dev/null --label b/ui_motion.py /dev/null ui_motion.py >> PATCH.diff || [[ $? == 1 ]]
check=$(mktemp -d ./apply-check.XXXXXX)
cleanup() {
    rm -f "$check/main.py" "$check/ui_motion.py"
    rmdir "$check"
}
trap cleanup EXIT
cp ../baseline/main.py "$check/main.py"
patch -d "$check" -p1 < PATCH.diff
cmp main.py "$check/main.py"
cmp ui_motion.py "$check/ui_motion.py"
