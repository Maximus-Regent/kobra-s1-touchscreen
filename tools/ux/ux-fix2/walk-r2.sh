#!/bin/bash
set -euo pipefail
cd /home/z/kobra
phase=$1
app=$2
out=$PWD/scratch/ux-fix2/shots/$phase/ux2-resume
work=$(mktemp -d /tmp/kobra-ux2-resume.XXXXXX)
mkdir -p "$work/gcodes" "$out"
cp /home/z/design-host/r5/gcodes/*.png "$work/gcodes/"
export WALK_WORK="$work" UX2_EXPECT="$phase" KOBRA_ADAPTIVE_RAM=1 PYTHONDONTWRITEBYTECODE=1
timeout 80 /home/z/venv-design/bin/python -B scratch/ux-fix2/work/walk-r2.py ux2-resume "$out" "$app"
