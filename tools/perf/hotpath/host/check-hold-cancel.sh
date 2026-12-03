#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
for variant in short slide; do
    HOTPATH_LAB_BASE=${HOTPATH_LAB_BASE:-../ab-candidate} \
        HOTPATH_LAB_CANDIDATE=${HOTPATH_LAB_CANDIDATE:-../hold-candidate} \
        HOTPATH_PARTIAL=1 HOTPATH_HOLD_GESTURE=$variant \
        HOTPATH_LAB_OUTPUT=${HOTPATH_CASE_PREFIX:-hold}-$variant.json \
        bash lab-compare.sh hold --repeat 1 --no-python
done
