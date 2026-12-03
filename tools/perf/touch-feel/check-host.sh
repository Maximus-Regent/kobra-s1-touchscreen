#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
test_python=/home/z/venv-design/bin/python
mkdir -p evidence
PYTHONPATH=app python3 check_model.py
PYTHONPATH=base:/home/z/design-host/pylv "$test_python" host_replay.py --base >evidence/host-before.log
PYTHONPATH=app:/home/z/design-host/pylv "$test_python" host_replay.py >evidence/host-after.log
for arm in before after; do
    sed -n '/^trace,\|^[a-z].*,[0-9],[0-9],[0-9],[0-9]$/p' "evidence/host-$arm.log" >"evidence/host-$arm.csv"
done
python3 - <<'PY'
import csv
from pathlib import Path
for arm in ('before', 'after'):
    rows = list(csv.DictReader(Path(f'evidence/host-{arm}.csv').open()))
    moves = [r for r in rows if r['expected_click'] == '0']
    flings = [r for r in rows if 'fling' in r['trace']]
    print(arm, 'accidental clicks', sum(int(r['actual_click']) for r in moves), '/', len(moves),
          'fling targets', sum(r['actual_page'] == r['requested_page'] for r in flings), '/', len(flings))
PY
