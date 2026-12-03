#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p ../flag-off ../flag-on
cp ../stack-base/*.py ../flag-off/
python3 ../apply_candidate.py ../flag-off
cp ../flag-off/*.py ../flag-on/
python3 - <<'PY'
from pathlib import Path

path = Path('../flag-on/main.py')
source = path.read_text()
setting = "os.environ.get('KOBRA_HOTPATH_TUNING')"
assert source.count(setting) == 1
path.write_text(source.replace(setting, "os.environ.get('KOBRA_HOTPATH_TUNING', '1')"))
PY
unset KOBRA_HOTPATH_TUNING
HOTPATH_PARTIAL=1 HOTPATH_LAB_BASE=../flag-off HOTPATH_LAB_CANDIDATE=../flag-on \
    HOTPATH_LAB_OUTPUT=stack-tuning.json bash lab-compare.sh "$@"
