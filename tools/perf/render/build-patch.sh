#!/usr/bin/env bash
set -euo pipefail
track=/home/z/kobra/scratch/perf/render
scratch=$(mktemp -d "$track/.patch-check.XXXXXX")
trap 'rm -r -- "$scratch"' EXIT

export_diff() {
    local file=$1 before=$2 after=$3 context=${4:-3} status
    status=0
    diff -U "$context" --label "a/$file" --label "b/$file" "$before" "$after" >> "$scratch/PATCH.diff" || status=$?
    [[ $status -le 1 ]]
}

# Keep the missing-thumbnail fix in its own patch section so it is easy to
# hand-merge independently of the background-worker changes.
python3 - "$track/../baseline/moon.py" "$track/moon.py" "$scratch/moon-workers.py" <<'PY'
from pathlib import Path
import sys

baseline, candidate, output = map(Path, sys.argv[1:])
before, after = baseline.read_text(), candidate.read_text()
start, end = '    def meta(self, path):\n', '    def _meta_loop(self):\n'
old_meta = before[before.index(start):before.index(end)]
output.write_text(after[:after.index(start)] + old_meta + after[after.index(end):])
PY
export_diff main.py "$track/../baseline/main.py" "$track/main.py"
export_diff moon.py "$track/../baseline/moon.py" "$scratch/moon-workers.py"
export_diff moon.py "$scratch/moon-workers.py" "$track/moon.py" 6
for file in main.py moon.py; do
    cp "$track/../baseline/$file" "$scratch/$file"
done
patch -s -d "$scratch" -p1 < "$scratch/PATCH.diff"
for file in main.py moon.py; do
    cmp "$track/$file" "$scratch/$file"
done
python3 -m py_compile "$scratch/main.py" "$scratch/moon.py"
mv "$scratch/PATCH.diff" "$track/PATCH.diff"
