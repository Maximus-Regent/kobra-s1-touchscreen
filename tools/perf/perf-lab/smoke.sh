#!/usr/bin/env bash
set -euo pipefail
lab=$(cd -- "$(dirname -- "$0")" && pwd)
repo=$(cd -- "$lab/../../.." && pwd)
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
baseline=${1:-$repo/project/app}
"$lab/run.sh" "$baseline" cold live --no-python --backend callgrind --json "$work/baseline.json"
"$lab/run.sh" "${2:-$repo/scratch/integ/app}" cold --no-python --backend callgrind --json "$work/integration.json"
"$lab/run.sh" "$baseline" live --render-mode full --no-python --backend callgrind --json "$work/full.json"
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys

work = Path(sys.argv[1])
partial = json.loads((work / "baseline.json").read_text())
full = json.loads((work / "full.json").read_text())
assert partial["render_mode"] == "partial"
assert full["render_mode"] == "full"
for result in (partial, full):
    row = result["scenarios"]["live.tick"]
    assert row["flushes"] == len(row["flush_rectangles"]) > 0
    assert row["flushed_pixels"] == sum((x2 - x1 + 1) * (y2 - y1 + 1)
                                        for x1, y1, x2, y2 in row["flush_rectangles"])
assert [0, 0, 799, 479] not in partial["scenarios"]["live.tick"]["flush_rectangles"]
assert all(rect == [0, 0, 799, 479] for rect in full["scenarios"]["live.tick"]["flush_rectangles"])
PY
