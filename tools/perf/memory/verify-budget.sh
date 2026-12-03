#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
base=${1:?Pinned integrated baseline app}
candidate=${2:?Patched integrated candidate app}
report=${3:?Output JSONL path}
python=/home/z/venv-design/bin/python
export PYTHONDONTWRITEBYTECODE=1 MALLOC_ARENA_MAX=1
export KOBRA_LVGL_STOCK=1
export PYTHONPATH=/home/z/design-host/pylv
export KOBRA_APP_LOG_PATH=/dev/null
for mode in snapshots thumbnails ace; do
    for arm in "$base" "$candidate" "$candidate" "$base"; do
        "$python" check-budget.py "$arm" "$mode" "$arm/assets/ace"
    done
done > "$report"
"$python" check-budget.py "$candidate" scheduler >> "$report"
python3 - "$report" <<'PY'
import json
from pathlib import Path
import sys

checks = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines() if line.startswith('{')]
assert len(checks) == 12
for mode, phase, checksum in [('snapshots', 'pressure', 'front_digest'),
                              ('thumbnails', 'pressure', 'visible_digest'),
                              ('ace', 'warm', 'digest')]:
    matched = [row for row in checks if row['mode'] == mode]
    assert len({row[phase][checksum] for row in matched}) == 1, (mode, matched)
    for row in matched:
        stage = row['cold_staging' if mode == 'ace' else phase]
        print(mode, row['arm'], stage['memory_kib']['Rss'], stage.get('traced_peak_bytes', ''))
PY
