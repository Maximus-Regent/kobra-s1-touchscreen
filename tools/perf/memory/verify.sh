#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
base=integ-l4b-base
candidate=integ-l4b-candidate
for script in ./*.sh; do bash -n "$script"; done
for script in acquire-panel.sh panel-session.sh "$candidate/kobra-ui.sh"; do sh -n "$script"; done
python3 -m py_compile ./*.py "$candidate"/{main,moon,heap_trim}.py
patch -s --dry-run -p1 -d "$base" < PATCH-INTEG.diff
patch -s --dry-run -p1 -d files-base < PATCH-FILES-FAST.diff
cmp "$base/kobra-ui.sh" "$candidate/kobra-ui.sh"
PYTHONDONTWRITEBYTECODE=1 python3 check-heap-trim.py "$PWD/$candidate"
PYTHONDONTWRITEBYTECODE=1 python3 check-shared-cache.py "$PWD/$base" --before
PYTHONDONTWRITEBYTECODE=1 python3 check-shared-cache.py "$PWD/$candidate"
parent_score=$(cat /proc/self/oom_score_adj)
(
    echo 250 > /proc/self/oom_score_adj
    exec python3 -c 'from pathlib import Path; assert int(Path("/proc/self/oom_score_adj").read_text()) == 250'
)
test "$parent_score" = "$(cat /proc/self/oom_score_adj)"
for arm in "$base" "$candidate" "$base" "$candidate"; do
    printf '%s ' "$arm"
    PYTHONDONTWRITEBYTECODE=1 python3 check-metadata.py "$PWD/$arm"
done
for arm in files-base files-candidate files-base files-candidate; do
    printf '%s\n' "$arm"
    PYTHONDONTWRITEBYTECODE=1 python3 pixel-pair.py thumb "$PWD/$arm"
done
for arm in "$base" "$candidate" "$candidate" "$base"; do
    printf '%s pipeline thumbnails\n' "$arm"
    PYTHONDONTWRITEBYTECODE=1 /home/z/venv-design/bin/python check-pipeline-thumbs.py "$PWD/$arm"
done
for mode in heap window heap window; do
    printf '%s\n' "$mode"
    python3 pixel-pair.py "$mode" ../pipeline/turntable-assets/argb8888.raw
done
